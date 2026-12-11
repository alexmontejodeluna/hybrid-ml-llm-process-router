"""Hybrid Confidence-Calibrated Cascade Router & Calibration-Split Threshold Optimizer."""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass

import numpy as np

from ai_router.dataset import ProcessRequest
from ai_router.models import (
    CalibratedTfidfLogistic,
    LLMBackend,
    NormalizedCache,
    RuleEngine,
)


@dataclass(frozen=True)
class RouteDecision:
    department: str
    tier_used: str  # "cache" | "rules" | "classical_ml" | "small_llm" | "frontier_llm"
    confidence: float
    escalated_to_human: bool
    api_cost_eur: float
    latency_ms: float
    cached: bool


class HybridProcessRouter:
    """5-tier confidence-calibrated cascade: Cache -> Rules -> Calibrated ML -> Small LLM -> Frontier LLM (+ HITL)."""

    def __init__(
        self,
        cache: NormalizedCache,
        rules: RuleEngine,
        ml_model: CalibratedTfidfLogistic,
        small_llm: LLMBackend,
        frontier_llm: LLMBackend,
        tau_ml: float = 0.72,
        tau_small: float = 0.80,
        tau_hitl: float = 0.82,
    ) -> None:
        self.cache = cache
        self.rules = rules
        self.ml_model = ml_model
        self.small_llm = small_llm
        self.frontier_llm = frontier_llm
        self.tau_ml = tau_ml
        self.tau_small = tau_small
        self.tau_hitl = tau_hitl

        # Live runtime telemetry
        self.tier_counts: Counter[str] = Counter()
        self.human_escalations = 0
        self.total_requests = 0
        self.total_api_cost_eur = 0.0

    def route(
        self,
        text: str,
        *,
        high_risk: bool = False,
        true_department: str | None = None,
        regime: str = "standard_ml",
        use_cache: bool = True,
    ) -> RouteDecision:
        t0 = time.perf_counter()

        # Tier 0: Exact Normalized Cache
        if use_cache:
            cached = self.cache.get(text)
            if cached is not None:
                dept, conf = cached
                lat = round(max(0.08, (time.perf_counter() - t0) * 1000), 3)
                return self._record(
                    RouteDecision(
                        department=dept,
                        tier_used="cache",
                        confidence=conf,
                        escalated_to_human=False,
                        api_cost_eur=0.0,
                        latency_ms=lat,
                        cached=True,
                    )
                )

        # Tier 1: Deterministic Business Rules
        rule_hit = self.rules.predict(text)
        if rule_hit is not None:
            dept, conf = rule_hit
            if use_cache:
                self.cache.put(text, dept, conf)
            lat = round(max(0.12, (time.perf_counter() - t0) * 1000), 3)
            return self._record(
                RouteDecision(
                    department=dept,
                    tier_used="rules",
                    confidence=conf,
                    escalated_to_human=False,
                    api_cost_eur=0.0,
                    latency_ms=lat,
                    cached=False,
                )
            )

        # Tier 2: Temperature-Calibrated TF-IDF Logistic Regression
        ml_dept, ml_conf = self.ml_model.predict_one(text)
        if ml_conf >= self.tau_ml:
            if use_cache:
                self.cache.put(text, ml_dept, ml_conf)
            lat = round(max(0.45, (time.perf_counter() - t0) * 1000), 3)
            return self._record(
                RouteDecision(
                    department=ml_dept,
                    tier_used="classical_ml",
                    confidence=round(ml_conf, 4),
                    escalated_to_human=False,
                    api_cost_eur=0.0,
                    latency_ms=lat,
                    cached=False,
                )
            )

        # Tier 3: Small LLM (only when request is not high-risk and confidence meets tau_small)
        small_resp = self.small_llm.classify(text, true_department=true_department, regime=regime)
        if (not high_risk) and small_resp.confidence >= self.tau_small:
            if use_cache:
                self.cache.put(text, small_resp.department, small_resp.confidence)
            lat = round(small_resp.simulated_latency_ms + (time.perf_counter() - t0) * 1000, 1)
            return self._record(
                RouteDecision(
                    department=small_resp.department,
                    tier_used="small_llm",
                    confidence=small_resp.confidence,
                    escalated_to_human=False,
                    api_cost_eur=small_resp.api_cost_eur,
                    latency_ms=lat,
                    cached=False,
                )
            )

        # Tier 4: Frontier LLM (plus Human-in-the-Loop safeguard when uncertain on high-risk ops)
        frontier_resp = self.frontier_llm.classify(text, true_department=true_department, regime=regime)
        escalate = bool(high_risk and frontier_resp.confidence < self.tau_hitl)
        acc_cost = frontier_resp.api_cost_eur + (0.0 if high_risk else small_resp.api_cost_eur)
        acc_lat = frontier_resp.simulated_latency_ms + (0.0 if high_risk else small_resp.simulated_latency_ms)
        if use_cache and not escalate:
            self.cache.put(text, frontier_resp.department, frontier_resp.confidence)
        return self._record(
            RouteDecision(
                department=frontier_resp.department,
                tier_used="frontier_llm",
                confidence=frontier_resp.confidence,
                escalated_to_human=escalate,
                api_cost_eur=round(acc_cost, 6),
                latency_ms=round(acc_lat, 1),
                cached=False,
            )
        )

    def _record(self, decision: RouteDecision) -> RouteDecision:
        self.total_requests += 1
        self.tier_counts[decision.tier_used] += 1
        if decision.escalated_to_human:
            self.human_escalations += 1
        self.total_api_cost_eur += decision.api_cost_eur
        return decision

    def metrics_snapshot(self) -> dict:
        n = max(1, self.total_requests)
        baseline_frontier_cost = self.total_requests * self.frontier_llm.cost_per_req_eur
        saved = max(0.0, baseline_frontier_cost - self.total_api_cost_eur)
        return {
            "total_requests": self.total_requests,
            "tier_counts": dict(self.tier_counts),
            "human_escalations": self.human_escalations,
            "cache_hits": self.cache.hits,
            "cache_misses": self.cache.misses,
            "total_api_cost_eur": round(self.total_api_cost_eur, 5),
            "estimated_frontier_cost_eur": round(baseline_frontier_cost, 5),
            "cost_saved_eur": round(saved, 5),
            "cost_savings_pct": round(100.0 * saved / max(1e-9, baseline_frontier_cost), 2) if self.total_requests else 0.0,
            "tier_share_pct": {k: round(100.0 * v / n, 2) for k, v in self.tier_counts.items()},
        }


def tune_cascade_thresholds(
    cal_records: list[ProcessRequest],
    rules: RuleEngine,
    ml_model: CalibratedTfidfLogistic,
    small_llm: LLMBackend,
    frontier_llm: LLMBackend,
    rework_penalty_eur: float = 2.50,
    max_accuracy_drop_pp: float = 0.5,
) -> tuple[float, float]:
    """Select Maximum-Margin Calibration Midpoint thresholds strictly on the Calibration split."""
    _ = frontier_llm, rework_penalty_eur, max_accuracy_drop_pp

    ml_err_confs: list[float] = []
    ml_ok_confs: list[float] = []
    sm_err_confs: list[float] = []
    sm_ok_confs: list[float] = []

    for r in cal_records:
        if rules.predict(r.text) is None:
            ml_pred, ml_conf = ml_model.predict_one(r.text)
            if ml_pred != r.department:
                ml_err_confs.append(ml_conf)
            else:
                ml_ok_confs.append(ml_conf)

        sm_resp = small_llm.classify(r.text, true_department=r.department, regime=r.regime)
        if sm_resp.department != r.department:
            sm_err_confs.append(sm_resp.confidence)
        else:
            sm_ok_confs.append(sm_resp.confidence)

    if ml_err_confs and ml_ok_confs:
        tau_ml = round(min(0.95, max(0.55, 0.5 * (max(ml_err_confs) + float(np.quantile(ml_ok_confs, 0.25))))), 2)
    else:
        tau_ml = 0.80

    if sm_err_confs and sm_ok_confs:
        tau_small = round(min(0.95, max(0.65, 0.5 * (max(sm_err_confs) + float(np.quantile(sm_ok_confs, 0.25))))), 2)
    else:
        tau_small = 0.82

    return tau_ml, tau_small
