# Do routing decisions survive a change of language?

**30 synthetic requests, two languages, five departments.** Each Spanish ticket has an English counterpart asking for the same action. Six pairs per department cover both straightforward tasks and requests that mention another team. The task is to identify who owns the next action. See [the full set and labels](tickets.csv).

## Resultados en español

En 30 pares de solicitudes sintéticas se comparó un clasificador entrenado en inglés con Qwen y una combinación de ambos. Las dos últimas opciones acertaron 57 de 60. La combinación habría ahorrado nueve llamadas al modelo, **todas en inglés**. Para un equipo que opera en español, conviene medir el beneficio por idioma antes de elegir una arquitectura.

## Recorded run

[GitHub Actions evidence](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/48920158767) · [All 60 predictions and model digest](record.json) · [Error analysis](inspect_errors.py)

| Ticket language | ML correct | Qwen correct | Hybrid correct | Qwen calls under hybrid policy |
| --- | ---: | ---: | ---: | ---: |
| Spanish | 7/30 | 29/30 | 29/30 | 30/30 |
| English | 23/30 | 28/30 | 28/30 | 21/30 |
| Total | 30/60 | 57/60 | 57/60 | 51/60 |

The original repository benchmark uses simulated language models and a different English test distribution. Here the 60 Ollama calls were real. The 51 calls are a counterfactual count under the fixed gate. This is not a measured cost saving. Each pair is a single underlying request, so there are 30 independent scenarios at most.

### Equal scores, different mistakes

| Ticket | Language | Expected | Qwen | Hybrid | ML score |
| --- | --- | --- | --- | --- | ---: |
| 14 | en | legal_compliance | procurement | legal_compliance | 0.9584 |
| 15 | es | finance_ap | procurement | procurement | 0.2343 |
| 17 | en | it_ops | procurement | procurement | 0.4460 |
| 24 | en | it_ops | it_ops | procurement | 0.8012 |

Ticket 14 asks who can approve a data processing agreement after choosing a vendor. The classical model corrected Qwen's mistake. Ticket 24 asks for the ERP connector to be restarted after a failed sync. ML routed it to purchasing with a score of 0.8012, just above the gate, overriding a correct IT suggestion. The two effects cancel in aggregate.

Both systems sent tickets 15 (Spanish) and 17 (English) to procurement even though the next action was to post an invoice or restore a backup. These cases are useful regression tests for requests with an already resolved dependency.

### Sensitivity to the gate

| ML cutoff | ES model calls | EN model calls | Correct out of 60 |
| ---: | ---: | ---: | ---: |
| 0.50 | 30 | 7 | 54 |
| 0.65 | 30 | 14 | 56 |
| 0.75 | 30 | 20 | 57 |
| 0.80 | 30 | 21 | 57 |
| 0.85 | 30 | 26 | 58 |
| 0.90 | 30 | 28 | 58 |
| 0.95 | 30 | 29 | 58 |

This sweep was run **after** the fixed 0.80 evaluation. Treat it as exploratory. Choosing a threshold on these results and quoting its score as independent validation would overstate the evidence. A next experiment would compare a Spanish-trained baseline, add representative local phrasing and choose the gate on a separate calibration set using error severity and the cost of review.

## Design

- Fit the repository's 600-feature TF-IDF logistic classifier on 900 synthetic English requests. Calibrate on 300 separate English requests using seed 2026.
- Compare that baseline with Qwen 2.5 1.5B via Ollama and a fixed routing rule. The rule keeps ML predictions at or above 0.80 and uses Qwen for the rest.
- Call Qwen on all 60 texts to measure its standalone performance. The hybrid result reuses those same predictions. Its call count is the number of cases that would cross the gate.
- Use only the ticket text, one fixed English instruction and the list of departments in each model request. The gold label, paired text and ticket ID are excluded. Fail the live run if a response is invalid.

## Run locally

From this directory, install NumPy 2.3.5 in a Python 3.12 environment. The unit tests and default run need no model. The live evaluation needs Ollama running locally with its model downloaded.

```sh
python -m pip install numpy==2.3.5
python -m unittest -v
python evaluate.py
python evaluate.py --replay
python inspect_errors.py
ollama pull qwen2.5:1.5b
python evaluate.py --live
```

[Inspect the implementation](evaluate.py) · [See the public workflow](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/workflows/bilingual-routing.yml)

## Limits

This is a small, deliberately paired stress test. The English-trained vocabulary gives the baseline a known language mismatch. The labels were written for this exercise. They have not been adjudicated by an independent team. Correct routing is only one dimension of deployment quality. Validate representative employee requests, changes in wording, error severity, privacy, latency and resource consumption before automating assignments.
