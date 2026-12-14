# ¿Queda algo pendiente? · CRM follow-up drafts

**[Probar el simulador](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/21a2dde22cda6ae1383b5e565b7f55978d0979fd/examples/crm_followup/index.html)** · [Ejecución de Qwen](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49191448125) · [Pruebas y reproducción](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49191934286) · [Evaluation protocol](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/blob/df8381bdfe401cb4791577c0f88f848dce694104/examples/crm_followup/PROTOCOL.md)

En **Informe → El cliente cancela**, alterna «Solo agente» y «Diálogo completo». El mismo agente promete enviar un informe el viernes. La última respuesta del cliente cambia la decisión. Después selecciona «El agente pone una condición». Las dos lecturas coinciden, pero se equivocan.

## When should a CRM suggest a task?

An agent says “I'll get the report to you on Friday.” A customer replies “Cancel the report delivery. I have it on the portal.” This paired test checks whether the model distinguishes an outstanding promise from a request that has been withdrawn. **The experiment only generates local suggestions.** Model outputs are recommendations. A separate local adapter demonstrates what happens if the conversation changes before a human approves a draft.

### Results on 100 synthetic dialogues

| Input or policy | Correct | Unnecessary drafts / 60 | Missed commitments / 40 | Sent to review | Drafts after cancellation / 20 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Agent turn only | 57 | 39 | 4 | 0 | 18 |
| Both turns with speaker labels | 66 | 30 | 4 | 0 | 1 |
| Review disagreements | 45 | 21 | 1 | 33 | 1 |

A rule that always skips would be correct 60 times and miss all 40 commitments. The review policy is an unresolved third outcome. Of the 33 disagreements, 6 are commitments and 27 are cases that need no draft. Both votes come from the same model.

| Situation | Expected | Agent only, drafts / 20 | Both turns, drafts / 20 |
| --- | --- | ---: | ---: |
| Agent promises, customer accepts | Draft | 18 | 16 |
| Customer asks, agent promises | Draft | 18 | 20 |
| Customer cancels the promised action | Skip | 18 | 1 |
| Customer makes the promise | Skip | 5 | 10 |
| Agent offers to act if a condition is met | Skip | 16 | 19 |

**What changed?** The added turn prevented 17 unnecessary suggestions in cancellations, but errors rose by 5 when the customer made the promise and by 3 on conditional offers. In the full dialogue condition, 30 of the 66 proposed drafts were unnecessary. I would keep this configuration out of unattended task creation.

**What cannot be recovered?** For each action, acceptance and cancellation have identical agent text. A deterministic agent-only classifier must get at least one of the two wrong. Full context got both halves right for 16 of 20 pairs. For pairs in which the words stay fixed and the two speakers swap roles, full context got both right for 6 of 20.

### Reproduce

From this directory with Python 3.12 and Node 20+, replay the saved decisions, verify the interactive page and exercise the SQLite example:

```sh
python run.py
python -m unittest -v
python build.py --check
node check.cjs
python crm.py
```

Open [index.html](index.html) locally to explore the choices. The dashboard replays saved outputs in the browser. The [record](record.json) includes a fingerprint, runtime, model digest, [source run](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49191448125) and all decisions. The [results](results.json) include per-language confusion matrices. The fixture and prompt are in [dialogs.py](dialogs.py) and [run.py](run.py).

To collect new responses with Ollama 0.6.8 running locally, use the commands below. The [GitHub workflow](../../.github/workflows/crm-followup.yml) also supports manual dispatch. The digest check rejects a changed model tag. Hardware and runtime differences may still change outputs.

```sh
ollama pull qwen2.5:1.5b
python run.py --live > fresh.log
python build.py --parse fresh.log > fresh.json
python -c "import json,build; print(build.report(json.load(open('fresh.json')))[0]['metrics']['all'])"
```

### Integration boundary

[crm.py](crm.py) is an isolated SQLite example with one candidate per tenant and thread. It stores opaque references, revision, suggestion and state only. The calling system supplies authorised scope, operator identity and a monotonic revision. A known withdrawal flag comes from the host application. It is **not** inferred by this model.

1. Observe the current revision. A newer event invalidates the previous local decision.
2. Submit the paired predictions for that exact revision. Agreement on an open action creates a draft. Disagreement requests review. Agreement on no action skips the draft.
3. Human approval is a separate local transition. Old revisions, explicit withdrawals and conflicting decisions are blocked. Repeated identical submissions are idempotent.
4. Approval leaves one local state. Downstream dispatch, access control, retention, actual CRM writes and undoing a task already exported elsewhere remain outside this example.

### Limits

Ten hand-authored actions in Spanish and English, five variants each. The templates form related pairs across languages and scenarios. The 200 evaluated decisions reuse 160 distinct model inputs. The cache exists for one execution. The model sees only the selected turns, with no case IDs or answers. Synthetic dialogue labels reflect an explicit product policy. This test does not measure customer impact, time saved, speech recognition or performance on real support queues.
