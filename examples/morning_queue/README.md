# ¿Qué incidencias revisar a las ocho?

At 08:00, pick up to **10** newly opened, actionable P3 support tickets for an additional human review. Keep normal urgent routes unchanged. Compare oldest-first and most transfers first against logistic regression. The outcome is absence of a Resolved or Closed event in the next 24 hours. An extra review is a simulated decision. Its causal effect on resolution time is unknown.

The plan fixes a chronological 70/30 split of days with an eligible queue and a primary budget of ten reviews per day. Use a given ticket once. A ticket must have opened in the preceding 24 hours and be active and in New or Active status at the cutoff. The final resolution date, caller and agent identifiers are excluded from model inputs. Times refer to the log clock.

Run `python -m unittest -v` and `python queue_data.py` from this folder to audit the cohort. The script downloads the original archive into memory, or accepts the uncompressed CSV placed next to the script. Keep the CSV local.

**Source.** Amaral, C., Fantinato, M. & Peres, S. (2018). [Incident management process enriched event log](https://doi.org/10.24432/C57S4H), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The example groups events by ticket, builds timestamped decision snapshots and calculates new outcome labels. No raw tickets are republished.
