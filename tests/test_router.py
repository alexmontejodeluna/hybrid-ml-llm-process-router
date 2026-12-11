"""Automated pytest suite verifying dataset splits, calibration, FastAPI API & benchmark assertions."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from ai_router.api import create_app
from ai_router.cli import main as cli_main
from ai_router.dataset import DEPARTMENTS, build_enterprise_dataset, normalize_text
from ai_router.models import CalibratedTfidfLogistic, RuleEngine, build_default_llm_pair
from ai_router.router import tune_cascade_thresholds


def test_dataset_strict_stratification_and_zero_cross_split_leakage() -> None:
    records = build_enterprise_dataset(seed=2026, total_size=1500)
    train = [r for r in records if r.split == "train"]
    cal = [r for r in records if r.split == "calibration"]
    test = [r for r in records if r.split == "test"]
    assert len(train) == 900 and len(cal) == 300 and len(test) == 300

    train_cal_texts = {normalize_text(r.text) for r in train + cal}
    test_texts = {normalize_text(r.text) for r in test}
    assert train_cal_texts.isdisjoint(test_texts)

    for split_records in (train, cal, test):
        depts = {r.department for r in split_records}
        assert depts == set(DEPARTMENTS)


def test_calibration_and_threshold_tuning() -> None:
    records = build_enterprise_dataset(seed=2026, total_size=1500)
    train = [r for r in records if r.split == "train"]
    cal = [r for r in records if r.split == "calibration"]

    ml = CalibratedTfidfLogistic()
    ml.fit(train, cal)
    assert 0.3 <= ml.temperature <= 3.0
    probs = ml.predict_proba([r.text for r in cal[:10]])
    assert probs.shape == (10, len(DEPARTMENTS))
    assert all(abs(float(row.sum()) - 1.0) < 1e-6 for row in probs)

    small_llm, frontier_llm = build_default_llm_pair(seed=2026)
    tau_ml, tau_small = tune_cascade_thresholds(cal, RuleEngine(), ml, small_llm, frontier_llm)
    assert 0.50 <= tau_ml <= 0.95
    assert 0.65 <= tau_small <= 0.95


def test_fastapi_routing_cache_and_metrics() -> None:
    client = TestClient(create_app())
    assert client.get("/healthz").status_code == 200

    # Clear structured tag hits Tier 1 (rules)
    r1 = client.post("/v1/route", json={"text": "[SSO-RESET] Unlock Okta MFA session for WK-10421."})
    assert r1.status_code == 200, r1.text
    b1 = r1.json()
    assert b1["department"] == "it_ops"
    assert b1["tier_used"] == "rules"
    assert b1["api_cost_eur"] == 0.0
    assert b1["cached"] is False

    # Identical request hits Tier 0 (cache)
    r2 = client.post("/v1/route", json={"text": "  [sso-reset]   Unlock Okta MFA session for WK-10421. "})
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["department"] == "it_ops"
    assert b2["tier_used"] == "cache"
    assert b2["cached"] is True

    m = client.get("/v1/metrics").json()
    assert m["total_requests"] == 2
    assert m["cache_hits"] == 1
    assert m["tier_counts"]["rules"] == 1
    assert m["tier_counts"]["cache"] == 1


def test_benchmark_cli_end_to_end(tmp_path: Path) -> None:
    out_dir = tmp_path / "outputs"
    chart_path = tmp_path / "hybrid_router.png"
    assert cli_main(["benchmark", "--out-dir", str(out_dir), "--chart", str(chart_path)]) == 0

    report = json.loads((out_dir / "benchmark_report.json").read_text(encoding="utf-8"))
    by_name = {s["strategy"]: s for s in report["strategies"]}
    frontier = by_name["always_frontier_llm"]
    hybrid = by_name["hybrid_calibrated_cascade"]
    rules_only = by_name["rules_only"]
    ml_only = by_name["classical_ml_only"]

    assert hybrid["api_cost_savings_vs_frontier_pct"] >= 65.0
    assert hybrid["mean_latency_reduction_pct"] >= 60.0
    assert hybrid["median_latency_ms"] < 5.0
    assert hybrid["accuracy_pct"] >= frontier["accuracy_pct"] - 1.5
    assert hybrid["total_cost_per_1k_eur"] < frontier["total_cost_per_1k_eur"]
    assert hybrid["accuracy_pct"] > rules_only["accuracy_pct"]
    assert hybrid["accuracy_pct"] > ml_only["accuracy_pct"]
    assert hybrid["tier_share_pct"].get("frontier_llm", 0) > 0
    assert hybrid["tier_share_pct"].get("classical_ml", 0) > 0
    assert chart_path.exists() and chart_path.stat().st_size > 40_000
