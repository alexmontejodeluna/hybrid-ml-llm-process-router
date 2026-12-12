# Do routing decisions survive a change of language?

**30 synthetic requests, two languages, five departments.** Each Spanish ticket has an English counterpart asking for the same action. Six pairs per department cover both straightforward tasks and requests that mention another team. The task is to identify who owns the next action. See [the full set and labels](tickets.csv).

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
ollama pull qwen2.5:1.5b
python evaluate.py --live
```

[Inspect the implementation](evaluate.py) · [See the public workflow](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/workflows/bilingual-routing.yml)

## Limits

This is a small, deliberately paired stress test. The English-trained vocabulary gives the baseline a known language mismatch. The labels were written for this exercise. They have not been adjudicated by an independent team. Correct routing is only one dimension of deployment quality. Validate representative employee requests, changes in wording, error severity, privacy, latency and resource consumption before automating assignments.
