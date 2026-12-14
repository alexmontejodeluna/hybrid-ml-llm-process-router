# Hybrid Confidence-Calibrated ML & LLM Process Router (`hybrid-ml-llm-process-router`)

**[How much headroom should a daily forecast include?](examples/peak_hour/demand_bounds)** · [184 daily capacity decisions](examples/peak_hour/demand_bounds/results/daily.csv) · [Spanish offline viewer](examples/peak_hour/demand_bounds/results/index.html)

On public bike rental counts, choosing the margin against separate coverage targets for working and non-working days cut days over the limit from 19 to 8. Average unused margin increased from 1,174.71 to 1,467.49 trips per day. A local batch check catches a rule that covers 92.39% overall but only 89.60% of working days.

**[¿Queda algo pendiente? · Explore the CRM follow-up demo](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/21a2dde22cda6ae1383b5e565b7f55978d0979fd/examples/crm_followup/index.html)** · [Protocol, results and SQLite example](examples/crm_followup) · [Qwen inference](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49191448125) · [Verified tests](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49191934286)

In 100 synthetic Spanish and English conversations, including the customer reply cut unwanted drafts after cancellation from 18 to 1 out of 20. The model still suggested tasks for 19 of 20 conditional offers. Switch inputs in the viewer or run the SQLite example to test stale approvals.

**[¿Adjuntar el mensaje anterior? · Shared inbox simulator](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/d5426a65c8716ee4732e25835f66a5c2eaccb46f/examples/mail_context/index.html)** · [Study and Python adapter](examples/mail_context) · [240 Qwen responses](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49144881549)

When 60 forwards arrived without the original request, the model always picked a department. The sample application asks for the missing message before invoking the model. Compare both inputs in Spanish and English, starting with case 09.

**[¿A qué hora pondrías el refuerzo? · Call volume simulator](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/a1f71c4a16dec94f41a31d932b21ecba2ca12dbc/examples/peak_hour/index.html)** · [Python, CSV export and limits](examples/peak_hour) · [Verified backtest](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49134676450)

On 40 historical workdays, ridge regression reduced half-hour forecast error by 18.4% versus a weekly schedule, yet its one-hour windows coincided with 379 fewer calls. Compare all 40 days and change the duration.

[**What if the goal is a shorter queue?**](examples/peak_hour/capacity) · [Interactive capacity simulator](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/0fb5f21975bcdcf66e680ef55c6845aa9a64c063/examples/peak_hour/capacity/index.html) · [Test run](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49143562440)

Holding the forecast and support budget constant, a change in scheduling improved 14 days and worsened 9. The larger losses raised simulated mean backlog by 1.15% in the central scenario.

**[Which support tickets would you review at 08:00?](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/79ba3b4d9870b3245dd3129ab05dc9c956685907/examples/morning_queue/index.html)** · [Study and Python code](examples/morning_queue) · [Reproduction run](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49043747190)

With ten review slots, every eligible ticket fit in the original 52-day holdout. In an exploratory 29-day busy period, logistic regression found 249 tickets with no resolution or closure event in the next 24 hours, versus 229 for oldest-first, with 290 picks per method. Change the budget to see how much the ranking matters.

**[Paired Spanish and English evaluation with real Ollama inference](examples/bilingual_eval)** · [Predictions](examples/bilingual_eval/record.json) · [CI evidence](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/48920158767)

On 30 synthetic pairs, Qwen and a fixed ML/LLM gate each routed 57/60 correctly. The gate would have avoided nine model calls, all in English. See the [four disagreements with the reference labels](examples/bilingual_eval#equal-scores-different-mistakes). The original simulated benchmark follows below.

![Hybrid ML/LLM Router Benchmark](assets/hybrid_router_overview.png)

## Why This Architecture Matters

Most enterprise AI prototypes default to sending **100% of operational requests to an expensive Frontier LLM**. In production, that burns API budget on structured tags and recurring queries while saddling users with ~1.3s median and ~2.4s p95 latency—yet replacing LLMs with a naive Bag-of-Words ML model fails silently on complex, cross-functional requests (`84.0%` accuracy).

**`hybrid-ml-llm-process-router`** implements a production confidence-calibrated 5-tier cascade so **Rules, Classical ML, Small LLMs, Frontier LLMs, and Human-in-the-Loop Escalation** are used strictly when each tier adds measurable value:

```text
Incoming Request
   │
   ├─► Tier 0: Normalized Cache (TTL)          ──► Hit?  ──► Return immediately (€0, ~0.1 ms)
   │
   ├─► Tier 1: Deterministic Business Rules    ──► Tag?  ──► Return immediately (€0, ~0.1 ms)
   │
   ├─► Tier 2: Temperature-Calibrated TF-IDF   ──► p ≥ τ_ml? ──► Return cleanly (€0, ~0.5 ms)
   │           (Pure-NumPy Logistic, T* fit)
   │
   ├─► Tier 3: Small LLM (Fast / Low-Cost)     ──► Low risk & p ≥ τ_small? ──► Return (€0.45/1k, ~266 ms)
   │
   └─► Tier 4: Frontier LLM (Deep Reasoning)   ──► High-risk & p < τ_hitl? ──► Escalate to Human Queue
                                               └─► Else return verified decision (€8.50/1k, ~1.3 s)
```

---

## Verified Held-Out Benchmark Results (`seed=2026`, `n_test=300`)

Evaluated strictly on the unseen Held-Out Test split (`Train=900 / Calibration=300 / Test=300`, **zero cross-split text leakage**, deterministic SHA-256 simulation, `rework_penalty=€2.50/error`):

- **Calibration Impact:** Temperature Scaling (`T* = 0.35` fitted solely on Calibration split) cut ML Expected Calibration Error (ECE) by **75.8%** (`0.1158 → 0.0280`), with Maximum-Margin Calibration Midpoints selecting `τ_ml = 0.82` and `τ_small = 0.82`.
- **Hybrid Cascade Traffic Split:** `18.3%` Cache · `20.0%` Rules · `32.7%` Calibrated ML (`71.0%` handled at **€0 API cost**) · `6.3%` Small LLM · `22.7%` Frontier LLM (`12` high-risk uncertain tickets flagged for Human Review).

| Architecture | Accuracy | Macro F1 | API Cost / 1k | Rework / 1k | Total Cost / 1k | Median Lat. | Mean Lat. | p95 Lat. |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `rules_only` | `36.00%` | `0.344` | `€0.00` | `€1,600.00` | `€1,600.00` | `0.1 ms` | `0.1 ms` | `0.1 ms` |
| `classical_ml_only` | `84.00%` | `0.840` | `€0.00` | `€400.00` | `€400.00` | `0.4 ms` | `0.4 ms` | `0.4 ms` |
| `always_small_llm` | `87.67%` | `0.878` | `€0.45` | `€308.33` | `€308.78` | `266.0 ms` | `289.0 ms` | `500.5 ms` |
| `always_frontier_llm` | `98.67%` | `0.987` | `€8.50` | `€33.33` | `€41.83` | `1,323.3 ms` | `1,416.6 ms` | `2,367.3 ms` |
| **`hybrid_calibrated_cascade`** | **`99.00%`** | **`0.990`** | **`€1.99` (`−76.6%`)** | **`€25.00`** | **`€26.99` (`−35.5%`)** | **`0.45 ms` (`−99.97%`)** | **`358.2 ms` (`−74.7%`)** | **`1,854.3 ms` (`−21.7%`)** |

### Multi-Seed Stability Check (Independent Held-Out Runs)

| Seed | Calibrated `(τ_ml, τ_small)` | Frontier Acc | Hybrid Acc | Hybrid API Savings | Total Cost Reduction | Hybrid Mean Latency |
| --- | --- | --- | --- | --- | --- | --- |
| `2026` | `(0.82, 0.82)` | `98.67%` | **`99.00%`** | **`−76.6%`** | **`−35.5%`** (`€41.83 → €26.99`) | **`358.2 ms`** (`−74.7%`) |
| `7` | `(0.84, 0.81)` | `97.33%` | **`98.33%`** | **`−77.6%`** | **`−42.0%`** (`€75.17 → €43.57`) | **`358.6 ms`** (`−75.6%`) |
| `42` | `(0.82, 0.81)` | `98.33%` | **`99.00%`** | **`−79.4%`** | **`−46.7%`** (`€50.17 → €26.75`) | **`319.4 ms`** (`−77.8%`) |

---

## Two Production Engineering Lessons Observed During Evaluation

1. **Why Maximum-Margin Thresholds Beat Naive Grid Search on Small Calibration Sets:**  
   During development, a raw-cost grid search over `(τ_ml, τ_small)` on `n=300` calibration tickets broke ties toward lower thresholds to save ~€0.30 of API spend—causing unseen held-out accuracy to slip behind Frontier and wiping out net savings due to the €2.50 misroute rework penalty. Switching to **Maximum-Margin Calibration Midpoints** (`0.5 * (max(cal_error_conf) + q25(cal_correct_conf))`) generalized cleanly across all 3 seeds (`+0.33 pp` to `+1.00 pp` over Frontier alone).
2. **Queueing-Math Reality (`Median` & `Mean` vs. `p95` Latency):**  
   Because **71.0%** of traffic resolves in Tier 0–2 (`€0`, `<1 ms`), median latency drops **99.97%** (`1,323 ms → 0.45 ms`) and mean latency drops **74.7%** (`1,417 ms → 358 ms`). Meanwhile, `p95` remains bounded by Frontier latency (`1,854 ms`) whenever `>5%` of genuinely ambiguous cases require deep Frontier reasoning—a textbook queueing property often misreported in AI benchmarks.

---

## Honest Limitations

- **Synthetic Operations Corpus:** The 1,500-request benchmark uses synthetic cross-departmental enterprise tickets (`clear_rule`, `standard_ml`, and split-disjoint `ambiguous_complex`) rather than proprietary production logs. Treat benchmark numbers as architectural regression baselines and recalibrate `T*`, `τ_ml`, and `τ_small` on real historical tickets before rollout.
- **Offline Parameterized LLM Profiles:** Benchmark latency and accuracy curves use deterministic SHA-256-seeded LLM profiles (`€0.00045` Small vs. `€0.0085` Frontier); swap in live endpoints via `ROUTER_FRONTIER_URL` / `OpenAICompatibleLLMBackend` for production deployments.

---

## Quickstart

### 1. Run Reproducible Benchmark & Generate Dashboard

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m ai_router.cli benchmark --out-dir outputs --chart assets/hybrid_router_overview.png
.venv\Scripts\python.exe -m pytest -v
```

### 2. Serve the FastAPI Microservice

```bash
.venv\Scripts\python.exe -m ai_router.cli serve --host 127.0.0.1 --port 8089
```

Example live request & cache check:

```bash
curl -X POST http://127.0.0.1:8089/v1/route \
  -H "Content-Type: application/json" \
  -d "{\"text\": \"[SSO-RESET] Unlock Okta MFA session for WK-10421.\", \"high_risk\": false}"

curl http://127.0.0.1:8089/v1/metrics
```

Optional OpenAI-compatible live Frontier tier:

```bash
set ROUTER_FRONTIER_URL=https://your-provider/v1
set ROUTER_FRONTIER_API_KEY=...
set ROUTER_FRONTIER_MODEL=gpt-4o
.venv\Scripts\python.exe -m ai_router.cli serve
```

### Docker

```bash
docker build -t hybrid-ml-llm-router .
docker run --rm -p 8089:8089 hybrid-ml-llm-router
```

---

## Repository Structure

```text
hybrid-ml-llm-process-router/
├── src/ai_router/
│   ├── dataset.py     # Stratified Train/Cal/Test splits with cross-functional complex regimes
│   ├── models.py      # Cache, Rules, Temperature-Calibrated TF-IDF Logistic, LLM backends
│   ├── router.py      # 5-tier cascade + Maximum-Margin Calibration Midpoint optimizer
│   ├── benchmark.py   # 5-architecture evaluation + rework/annualized cost modeling
│   ├── api.py         # FastAPI endpoints (/healthz, /v1/route, /v1/metrics, /v1/cache/clear)
│   ├── plotting.py    # 4-panel executive Pareto & cost dashboard
│   └── cli.py         # `benchmark` and `serve` CLI commands
├── tests/
│   └── test_router.py # Stratification, calibration, FastAPI API & benchmark assertions
└── assets/
    └── hybrid_router_overview.png
```

## Author

**Alejandro Montejo de Luna** — AI Specialist | Data Analytics | Cybersecurity  
MIT License — see [LICENSE](LICENSE).
