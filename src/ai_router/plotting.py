"""4-panel executive Matplotlib dashboard for the Hybrid ML/LLM Process Router benchmark."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from ai_router.benchmark import BenchmarkReport

_DISPLAY_NAMES = {
    "rules_only": "Rules Only",
    "classical_ml_only": "Classical ML",
    "always_small_llm": "Small LLM",
    "always_frontier_llm": "Frontier LLM",
    "hybrid_calibrated_cascade": "Hybrid Cascade",
}

_COLORS = {
    "rules_only": "#94A3B8",
    "classical_ml_only": "#0284C7",
    "always_small_llm": "#F59E0B",
    "always_frontier_llm": "#DC2626",
    "hybrid_calibrated_cascade": "#059669",
}


def render_router_dashboard(report: BenchmarkReport, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.edgecolor": "#334155",
            "axes.linewidth": 0.9,
            "grid.color": "#CBD5E1",
            "grid.linestyle": "--",
            "grid.alpha": 0.6,
        }
    )

    fig, axes = plt.subplots(2, 2, figsize=(15.5, 10.0), dpi=160)
    fig.patch.set_facecolor("#F8FAFC")

    frontier = next(s for s in report.strategies if s.strategy == "always_frontier_llm")
    hybrid = next(s for s in report.strategies if s.strategy == "hybrid_calibrated_cascade")

    fig.suptitle(
        "Hybrid Confidence-Calibrated ML / LLM Router: Cost, Latency & Accuracy Pareto Optimization",
        fontsize=14.6,
        fontweight="bold",
        color="#0F172A",
        y=0.976,
    )
    fig.text(
        0.5,
        0.938,
        (
            f"Held-Out Test (n={report.n_test}, Calibrated T*={report.temperature_star:.2f}, "
            f"ECE {report.ml_ece_uncalibrated:.3f}→{report.ml_ece_calibrated:.3f})  |  "
            f"Accuracy: Hybrid {hybrid.accuracy_pct:.1f}% vs Frontier {frontier.accuracy_pct:.1f}%  |  "
            f"API Cost: −{hybrid.api_cost_savings_vs_frontier_pct:.1f}%  |  "
            f"Mean Latency: −{hybrid.mean_latency_reduction_pct:.1f}% (Median {frontier.median_latency_ms:,.0f}ms → {hybrid.median_latency_ms:.1f}ms)"
        ),
        ha="center",
        fontsize=9.8,
        fontweight="bold",
        color="#334155",
    )

    # Panel 1: Pareto — Accuracy (%) vs API Cost per 1,000 Requests (€)
    ax1 = axes[0, 0]
    ax1.set_facecolor("#FFFFFF")
    offsets = {
        "rules_only": (0.45, -2.5),
        "classical_ml_only": (0.55, -9.5),
        "always_small_llm": (0.75, 3.2),
        "always_frontier_llm": (-2.45, -7.0),
        "hybrid_calibrated_cascade": (0.55, -2.0),
    }
    for s in report.strategies:
        size = 240 if s.strategy == "hybrid_calibrated_cascade" else 140
        marker = "*" if s.strategy == "hybrid_calibrated_cascade" else "o"
        ax1.scatter(
            s.api_cost_per_1k_eur,
            s.accuracy_pct,
            s=size,
            marker=marker,
            color=_COLORS[s.strategy],
            edgecolors="#0F172A",
            linewidth=1.1,
            zorder=5,
        )
        dx, dy = offsets[s.strategy]
        ax1.annotate(
            f"{_DISPLAY_NAMES[s.strategy]}\n({s.accuracy_pct:.1f}%, €{s.api_cost_per_1k_eur:.2f})",
            xy=(s.api_cost_per_1k_eur, s.accuracy_pct),
            xytext=(s.api_cost_per_1k_eur + dx, s.accuracy_pct + dy),
            fontsize=8.0,
            fontweight="bold" if s.strategy == "hybrid_calibrated_cascade" else "normal",
            color="#0F172A",
            arrowprops={"arrowstyle": "-", "color": "#94A3B8", "lw": 0.8},
        )
    ax1.set_xlim(-0.6, frontier.api_cost_per_1k_eur + 1.8)
    ax1.set_ylim(25, 106)
    ax1.set_xlabel("API Cost per 1,000 Requests (€ — Lower is Better)", fontsize=9.2, color="#334155")
    ax1.set_ylabel("Routing Accuracy (%)", fontsize=9.2, color="#334155")
    ax1.set_title("1. Accuracy vs. API Cost Pareto Frontier", fontsize=11.3, fontweight="bold", color="#0F172A", pad=8)
    ax1.grid(True)

    # Panel 2: Mean vs p95 Latency (ms)
    ax2 = axes[0, 1]
    ax2.set_facecolor("#FFFFFF")
    x2 = np.arange(len(report.strategies))
    w = 0.36
    means = [s.mean_latency_ms for s in report.strategies]
    p95s = [s.p95_latency_ms for s in report.strategies]
    b_mean = ax2.bar(x2 - w / 2, means, w, color="#0284C7", edgecolor="#1E293B", linewidth=0.6, label="Mean Latency (ms)")
    b_p95 = ax2.bar(x2 + w / 2, p95s, w, color="#DC2626", alpha=0.85, edgecolor="#1E293B", linewidth=0.6, label="p95 Latency (ms)")
    for bars in (b_mean, b_p95):
        for bar in bars:
            val = bar.get_height()
            lbl = f"{val:.0f}" if val >= 10 else f"{val:.1f}"
            ax2.text(bar.get_x() + bar.get_width() / 2, val + max(p95s) * 0.018, lbl, ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax2.set_xticks(x2)
    ax2.set_xticklabels([_DISPLAY_NAMES[s.strategy].replace(" ", "\n") for s in report.strategies], fontsize=8.3, fontweight="bold")
    ax2.set_ylim(0, max(p95s) * 1.18)
    ax2.set_ylabel("Latency (ms — Lower is Faster)", fontsize=9.2, color="#334155")
    ax2.set_title("2. Latency Comparison Across Architectures (Mean & p95)", fontsize=11.3, fontweight="bold", color="#0F172A", pad=8)
    ax2.grid(True, axis="y")
    ax2.legend(loc="upper left", fontsize=8.2)

    # Panel 3: Traffic Split inside Hybrid Cascade
    ax3 = axes[1, 0]
    ax3.set_facecolor("#FFFFFF")
    tier_order = [
        ("cache", "Tier 0: Normalized Cache (€0)", "#0EA5E9"),
        ("rules", "Tier 1: Deterministic Rules (€0)", "#10B981"),
        ("classical_ml", f"Tier 2: Calibrated ML (≥{report.tau_ml:.2f}, €0)", "#059669"),
        ("small_llm", f"Tier 3: Small LLM (≥{report.tau_small:.2f})", "#F59E0B"),
        ("frontier_llm", "Tier 4: Frontier LLM (Complex / Risk)", "#DC2626"),
    ]
    t_rev = list(reversed(tier_order))
    y3 = np.arange(len(t_rev))
    vals3 = [hybrid.tier_share_pct.get(k, 0.0) for k, _, _ in t_rev]
    cols3 = [c for _, _, c in t_rev]
    bars3 = ax3.barh(y3, vals3, color=cols3, height=0.56, edgecolor="#1E293B", linewidth=0.6)
    for bar, v in zip(bars3, vals3):
        ax3.text(bar.get_width() + 1.0, bar.get_y() + bar.get_height() / 2, f"{v:.1f}%", va="center", ha="left", fontsize=8.8, fontweight="bold")
    ax3.set_yticks(y3)
    ax3.set_yticklabels([lbl for _, lbl, _ in t_rev], fontsize=8.3, fontweight="bold")
    ax3.set_xlim(0, max(vals3) * 1.25 if max(vals3) > 0 else 50)
    ax3.set_xlabel("Share of Held-Out Traffic Handled (%)", fontsize=9.2, color="#334155")
    ax3.set_title(
        f"3. Hybrid Cascade Traffic Routing (Human Escalations: {hybrid.human_escalations})",
        fontsize=11.3,
        fontweight="bold",
        color="#0F172A",
        pad=8,
    )
    ax3.grid(True, axis="x")

    # Panel 4: Annual Total Cost (API + Misroute Rework Penalty)
    ax4 = axes[1, 1]
    ax4.set_facecolor("#FFFFFF")
    vols = [f"{p.annual_requests // 1000}k req/yr" for p in report.annual_projections]
    x4 = np.arange(len(vols))
    w4 = 0.34
    f_eur = [p.always_frontier_total_eur for p in report.annual_projections]
    h_eur = [p.hybrid_cascade_total_eur for p in report.annual_projections]
    b4_f = ax4.bar(x4 - w4 / 2, f_eur, w4, color="#DC2626", alpha=0.85, edgecolor="#1E293B", linewidth=0.6, label="Always Frontier LLM")
    b4_h = ax4.bar(x4 + w4 / 2, h_eur, w4, color="#059669", edgecolor="#1E293B", linewidth=0.6, label="Hybrid Calibrated Cascade")
    for bf, bh, proj in zip(b4_f, b4_h, report.annual_projections):
        ax4.text(bf.get_x() + bf.get_width() / 2, bf.get_height() + max(f_eur) * 0.015, f"€{proj.always_frontier_total_eur:,.0f}", ha="center", va="bottom", fontsize=7.9, fontweight="bold")
        ax4.text(bh.get_x() + bh.get_width() / 2, bh.get_height() + max(f_eur) * 0.015, f"€{proj.hybrid_cascade_total_eur:,.0f}\n(−€{proj.annual_savings_eur:,.0f})", ha="center", va="bottom", fontsize=7.6, fontweight="bold", color="#047857")
    ax4.set_xticks(x4)
    ax4.set_xticklabels(vols, fontsize=9.0, fontweight="bold")
    ax4.set_ylim(0, max(f_eur) * 1.24)
    ax4.set_ylabel("Annual Total Cost: API + Rework (€ / yr)", fontsize=9.2, color="#334155")
    ax4.set_title("4. Annualized Total Cost Impact (API + €2.50 Misroute Rework)", fontsize=11.3, fontweight="bold", color="#0F172A", pad=8)
    ax4.grid(True, axis="y")
    ax4.legend(loc="upper left", fontsize=8.3)

    plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.92])
    fig.savefig(out_path, dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_path
