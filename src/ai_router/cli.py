"""CLI entrypoint: run the reproducible Held-Out benchmark or serve the FastAPI router."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from ai_router.benchmark import run_benchmark
from ai_router.dataset import build_enterprise_dataset
from ai_router.plotting import render_router_dashboard


def cmd_benchmark(out_dir: Path, chart: Path, seed: int) -> int:
    records = build_enterprise_dataset(seed=seed)
    report = run_benchmark(records, seed=seed)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "benchmark_report.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")

    with (out_dir / "strategy_comparison.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "strategy",
                "accuracy_pct",
                "macro_f1",
                "api_cost_per_1k_eur",
                "rework_cost_per_1k_eur",
                "total_cost_per_1k_eur",
                "api_cost_savings_vs_frontier_pct",
                "median_latency_ms",
                "mean_latency_ms",
                "mean_latency_reduction_pct",
                "p95_latency_ms",
                "p95_latency_reduction_pct",
            ]
        )
        for s in report.strategies:
            w.writerow(
                [
                    s.strategy,
                    s.accuracy_pct,
                    s.macro_f1,
                    s.api_cost_per_1k_eur,
                    s.rework_cost_per_1k_eur,
                    s.total_cost_per_1k_eur,
                    s.api_cost_savings_vs_frontier_pct,
                    s.median_latency_ms,
                    s.mean_latency_ms,
                    s.mean_latency_reduction_pct,
                    s.p95_latency_ms,
                    s.p95_latency_reduction_pct,
                ]
            )

    render_router_dashboard(report, chart)

    print(
        f"Hybrid ML/LLM Router Benchmark | total={report.n_total} "
        f"(train={report.n_train}, cal={report.n_calibration}, test={report.n_test}) | seed={seed}"
    )
    print(
        f"  Calibration: T*={report.temperature_star:.2f}, "
        f"ML ECE {report.ml_ece_uncalibrated:.4f} -> {report.ml_ece_calibrated:.4f}, "
        f"tau_ml={report.tau_ml:.2f}, tau_small={report.tau_small:.2f}"
    )
    for s in report.strategies:
        print(
            f"  {s.strategy:<26} Acc={s.accuracy_pct:5.2f}% F1={s.macro_f1:.3f} | "
            f"API=€{s.api_cost_per_1k_eur:5.2f}/1k Total=€{s.total_cost_per_1k_eur:6.2f}/1k | "
            f"Med={s.median_latency_ms:6.1f}ms Mean={s.mean_latency_ms:6.1f}ms p95={s.p95_latency_ms:6.1f}ms | tiers={s.tier_share_pct}"
        )
    print(f"Artifacts written to {out_dir} and {chart}")
    return 0


def cmd_serve(host: str, port: int) -> int:
    import uvicorn

    from ai_router.api import create_app

    uvicorn.run(create_app(), host=host, port=port)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Hybrid Confidence-Calibrated ML/LLM Process Router")
    sub = parser.add_subparsers(dest="cmd")

    b = sub.add_parser("benchmark", help="Run reproducible held-out benchmark (default).")
    b.add_argument("--out-dir", type=Path, default=Path("outputs"))
    b.add_argument("--chart", type=Path, default=Path("assets/hybrid_router_overview.png"))
    b.add_argument("--seed", type=int, default=2026)

    s = sub.add_parser("serve", help="Serve FastAPI router microservice.")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8089)

    args = parser.parse_args(argv)
    if args.cmd == "serve":
        return cmd_serve(args.host, args.port)
    if args.cmd is None:
        return cmd_benchmark(Path("outputs"), Path("assets/hybrid_router_overview.png"), 2026)
    return cmd_benchmark(args.out_dir, args.chart, args.seed)


if __name__ == "__main__":
    raise SystemExit(main())
