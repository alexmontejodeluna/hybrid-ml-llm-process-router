"""FastAPI production microservice exposing the Hybrid Calibrated Cascade Router."""

from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel, Field

from ai_router.dataset import build_enterprise_dataset
from ai_router.models import (
    CalibratedTfidfLogistic,
    NormalizedCache,
    OpenAICompatibleLLMBackend,
    RuleEngine,
    build_default_llm_pair,
)
from ai_router.router import HybridProcessRouter, tune_cascade_thresholds


class RouteRequest(BaseModel):
    text: str = Field(min_length=3)
    high_risk: bool = False
    use_cache: bool = True


class RouteResponse(BaseModel):
    request_id: str
    department: str
    tier_used: str
    confidence: float
    escalated_to_human: bool
    api_cost_eur: float
    latency_ms: float
    cached: bool


def build_trained_router(seed: int = 2026) -> HybridProcessRouter:
    records = build_enterprise_dataset(seed=seed)
    train_set = [r for r in records if r.split == "train"]
    cal_set = [r for r in records if r.split == "calibration"]

    rules = RuleEngine()
    ml_model = CalibratedTfidfLogistic()
    ml_model.fit(train_set, cal_set)

    small_llm, frontier_llm = build_default_llm_pair(seed=seed)
    if os.environ.get("ROUTER_FRONTIER_URL"):
        frontier_llm = OpenAICompatibleLLMBackend(
            name="frontier_llm",
            base_url=os.environ["ROUTER_FRONTIER_URL"],
            api_key=os.environ.get("ROUTER_FRONTIER_API_KEY", ""),
            model=os.environ.get("ROUTER_FRONTIER_MODEL", "gpt-4o"),
            cost_per_req_eur=0.0085,
        )

    tau_ml, tau_small = tune_cascade_thresholds(cal_set, rules, ml_model, small_llm, frontier_llm)
    return HybridProcessRouter(
        cache=NormalizedCache(),
        rules=rules,
        ml_model=ml_model,
        small_llm=small_llm,
        frontier_llm=frontier_llm,
        tau_ml=tau_ml,
        tau_small=tau_small,
    )


def create_app(router: HybridProcessRouter | None = None) -> FastAPI:
    app_router = router or build_trained_router()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield

    app = FastAPI(title="Hybrid ML/LLM Process Router API", version="0.1.0", lifespan=lifespan)
    app.state.router = app_router

    @app.get("/healthz")
    def healthz() -> dict:
        return {
            "status": "ok",
            "tau_ml": app.state.router.tau_ml,
            "tau_small": app.state.router.tau_small,
            "temperature": app.state.router.ml_model.temperature,
        }

    @app.post("/v1/route", response_model=RouteResponse)
    def route_request(payload: RouteRequest) -> RouteResponse:
        dec = app.state.router.route(
            payload.text,
            high_risk=payload.high_risk,
            use_cache=payload.use_cache,
        )
        return RouteResponse(
            request_id=str(uuid.uuid4()),
            department=dec.department,
            tier_used=dec.tier_used,
            confidence=dec.confidence,
            escalated_to_human=dec.escalated_to_human,
            api_cost_eur=dec.api_cost_eur,
            latency_ms=dec.latency_ms,
            cached=dec.cached,
        )

    @app.get("/v1/metrics")
    def get_metrics() -> dict:
        return app.state.router.metrics_snapshot()

    @app.post("/v1/cache/clear")
    def clear_cache() -> dict:
        app.state.router.cache.clear()
        return {"ok": True}

    return app
