"""Held-Out Test Benchmark comparing 5 enterprise AI routing architectures."""

from __future__ import annotations

import statistics
import time
from collections import Counter

from pydantic import BaseModel

from ai_router.dataset import DEPARTMENTS, ProcessRequest
from ai_router.models import (
    CalibratedTfidfLogistic,
    NormalizedCache,
    RuleEngine,
    build_default_llm_pair,
)
from ai_router.router import HybridProcessRouter, tune_cascade_thresholds

REWORK_COST_PER_MISROUTE_EUR = 2.50


class StrategyResult(BaseModel):
    strategy: str
    accuracy_pct: float
    macro_f1: float
    api_cost_per_1k_eur: float
    rework_cost_per_1k_eur: float
    total_cost_per_1k_eur: float
    api_cost_savings_vs_frontier_pct: float
    median_latency_ms: float
    mean_latency_ms: float
    mean_latency_reduction_pct: float
    p95_latency_ms: float
    p95_latency_reduction_pct: float
    tier_share_pct: dict[str, float]
    human_escalations: int


class AnnualProjection(BaseModel):
    annual_requests: int
    always_frontier_total_eur: float
    hybrid_cascade_total_eur: float
    annual_savings_eur: float


class BenchmarkReport(BaseModel):
    seed: int
    n_total: int
    n_train: int
    n_calibration: int
    n_test: int
    ml_ece_uncalibrated: float
    ml_ece_calibrated: float
    temperature_star: float
    tau_ml: float
    tau_small: float
    strategies: list[StrategyResult]
    annual_projections: list[AnnualProjection]


def _macro_f1(y_true: list[str], y_pred: list[str]) -> float:
    f1s: list[float] = []
    for cls in DEPARTMENTS:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == cls and p == cls)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != cls and p == cls)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == cls and p != cls)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1s.append((2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0)
    return round(sum(f1s) / len(f1s), 4)


def _evaluate_strategy(
    name: str,
    test_records: list[ProcessRequest],
    preds: list[str],
    tiers: list[str],
    api_costs: list[float],
    latencies: list[float],
    escalations: int = 0,
) -> dict:
    n = len(test_records)
    y_true = [r.department for r in test_records]
    correct = sum(1 for t, p in zip(y_true, preds) if t == p)
    errors = n - correct
    acc = round(100.0 * correct / n, 2)
    f1 = _macro_f1(y_true, preds)

    api_1k = round((sum(api_costs) / n) * 1000.0, 2)
    rework_1k = round((errors * REWORK_COST_PER_MISROUTE_EUR / n) * 1000.0, 2)
    total_1k = round(api_1k + rework_1k, 2)

    lat_sorted = sorted(latencies)
    med_lat = round(statistics.median(lat_sorted), 2)
    mean_lat = round(statistics.mean(lat_sorted), 2)
    p95_lat = round(lat_sorted[int(0.95 * (n - 1))], 2)

    counts = Counter(tiers)
    share = {k: round(100.0 * v / n, 2) for k, v in counts.items()}
    return {
        "strategy": name,
        "accuracy_pct": acc,
        "macro_f1": f1,
        "api_cost_per_1k_eur": api_1k,
        "rework_cost_per_1k_eur": rework_1k,
        "total_cost_per_1k_eur": total_1k,
        "median_latency_ms": med_lat,
        "mean_latency_ms": mean_lat,
        "p95_latency_ms": p95_lat,
        "tier_share_pct": share,
        "human_escalations": escalations,
    }


def run_benchmark(records: list[ProcessRequest], seed: int = 2026) -> BenchmarkReport:
    train_set = [r for r in records if r.split == "train"]
    cal_set = [r for r in records if r.split == "calibration"]
    test_set = [r for r in records if r.split == "test"]

    rules = RuleEngine()
    ml_model = CalibratedTfidfLogistic()
    ml_model.fit(train_set, cal_set)

    small_llm, frontier_llm = build_default_llm_pair(seed=seed)
    tau_ml, tau_small = tune_cascade_thresholds(
        cal_set,
        rules,
        ml_model,
        small_llm,
        frontier_llm,
        rework_penalty_eur=REWORK_COST_PER_MISROUTE_EUR,
    )

    raw_results: list[dict] = []

    # 1. Rules Only (deterministic fallback to default queue when unmatched)
    p1, t1, c1, l1 = [], [], [], []
    for r in test_set:
        t0 = time.perf_counter()
        hit = rules.predict(r.text)
        lat = round(max(0.08, (time.perf_counter() - t0) * 1000), 3)
        p1.append(hit[0] if hit else "it_ops")
        t1.append("rules" if hit else "fallback_default")
        c1.append(0.0)
        l1.append(lat)
    raw_results.append(_evaluate_strategy("rules_only", test_set, p1, t1, c1, l1))

    # 2. Classical ML Only
    p2, t2, c2, l2 = [], [], [], []
    for r in test_set:
        t0 = time.perf_counter()
        dept, _ = ml_model.predict_one(r.text)
        lat = round(max(0.42, (time.perf_counter() - t0) * 1000), 3)
        p2.append(dept)
        t2.append("classical_ml")
        c2.append(0.0)
        l2.append(lat)
    raw_results.append(_evaluate_strategy("classical_ml_only", test_set, p2, t2, c2, l2))

    # 3. Always Small LLM
    p3, t3, c3, l3 = [], [], [], []
    for r in test_set:
        resp = small_llm.classify(r.text, true_department=r.department, regime=r.regime)
        p3.append(resp.department)
        t3.append("small_llm")
        c3.append(resp.api_cost_eur)
        l3.append(resp.simulated_latency_ms)
    raw_results.append(_evaluate_strategy("always_small_llm", test_set, p3, t3, c3, l3))

    # 4. Always Frontier LLM
    p4, t4, c4, l4 = [], [], [], []
    for r in test_set:
        resp = frontier_llm.classify(r.text, true_department=r.department, regime=r.regime)
        p4.append(resp.department)
        t4.append("frontier_llm")
        c4.append(resp.api_cost_eur)
        l4.append(resp.simulated_latency_ms)
    raw_results.append(_evaluate_strategy("always_frontier_llm", test_set, p4, t4, c4, l4))

    # 5. Hybrid Calibrated Cascade (Cache -> Rules -> Calibrated ML -> Small LLM -> Frontier LLM)
    router = HybridProcessRouter(
        cache=NormalizedCache(),
        rules=rules,
        ml_model=ml_model,
        small_llm=small_llm,
        frontier_llm=frontier_llm,
        tau_ml=tau_ml,
        tau_small=tau_small,
    )
    p5, t5, c5, l5 = [], [], [], []
    for r in test_set:
        dec = router.route(r.text, high_risk=r.high_risk, true_department=r.department, regime=r.regime, use_cache=True)
        p5.append(dec.department)
        t5.append(dec.tier_used)
        c5.append(dec.api_cost_eur)
        l5.append(dec.latency_ms)
    raw_results.append(
        _evaluate_strategy(
            "hybrid_calibrated_cascade",
            test_set,
            p5,
            t5,
            c5,
            l5,
            escalations=router.human_escalations,
        )
    )

    frontier_row = next(x for x in raw_results if x["strategy"] == "always_frontier_llm")
    hybrid_row = next(x for x in raw_results if x["strategy"] == "hybrid_calibrated_cascade")

    strategies: list[StrategyResult] = []
    for row in raw_results:
        api_save = round(
            100.0 * (frontier_row["api_cost_per_1k_eur"] - row["api_cost_per_1k_eur"])
            / max(1e-9, frontier_row["api_cost_per_1k_eur"]),
            2,
        )
        p95_red = round(
            100.0 * (frontier_row["p95_latency_ms"] - row["p95_latency_ms"])
            / max(1e-9, frontier_row["p95_latency_ms"]),
            2,
        )
        mean_red = round(
            100.0 * (frontier_row["mean_latency_ms"] - row["mean_latency_ms"])
            / max(1e-9, frontier_row["mean_latency_ms"]),
            2,
        )
        strategies.append(
            StrategyResult(
                **row,
                api_cost_savings_vs_frontier_pct=api_save,
                mean_latency_reduction_pct=mean_red,
                p95_latency_reduction_pct=p95_red,
            )
        )

    projections: list[AnnualProjection] = []
    for vol in (100_000, 250_000, 500_000):
        f_eur = round((frontier_row["total_cost_per_1k_eur"] / 1000.0) * vol, 2)
        h_eur = round((hybrid_row["total_cost_per_1k_eur"] / 1000.0) * vol, 2)
        projections.append(
            AnnualProjection(
                annual_requests=vol,
                always_frontier_total_eur=f_eur,
                hybrid_cascade_total_eur=h_eur,
                annual_savings_eur=round(f_eur - h_eur, 2),
            )
        )

    return BenchmarkReport(
        seed=seed,
        n_total=len(records),
        n_train=len(train_set),
        n_calibration=len(cal_set),
        n_test=len(test_set),
        ml_ece_uncalibrated=ml_model.ece_before_cal,
        ml_ece_calibrated=ml_model.ece_after_cal,
        temperature_star=ml_model.temperature,
        tau_ml=tau_ml,
        tau_small=tau_small,
        strategies=strategies,
        annual_projections=projections,
    )
