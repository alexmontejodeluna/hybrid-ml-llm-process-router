# Forecasting before the last counts arrive

**Alejandro Montejo de Luna** · [Original experiment](../README.md) · [Results](metrics.json) · [Daily forecasts and cutoffs](issued.csv) · [Spanish viewer](index.html) · [MIT code](../LICENSE)

The planning team has to plan daily capacity before it has all the rental totals. If the last two daily totals are missing, should the team fill the gaps only when it forecasts, recreate those gaps during training too, or move the input window back?

**Decision.** With two extra days of delay, I would run the second option in parallel. On the same 184 dates it reduced days over the limit from **15 to 11** and average unused margin from **1,679.93 to 1,502.65 trips per day**. The aggregate improvement hides a cost. On weekends and holidays the count of misses rose from **4 to 5**. Keep the current decision process in place until the trade-off has been checked against real arrival times and the operational cost of a miss.

**En español.** Los alquileres de Washington D. C. son reales y los retrasos, simulados. Al entrenar con los mismos huecos que aparecen al predecir, el límite cubrió siete días adicionales y dejó de cubrir tres. Para ver las fechas, descarga [index.html](index.html) con «Download raw file», ábrelo sin conexión y elige «2 días». Despliega «Inspeccionar los 10 días que cambian».

## Two pending days, July through December 2012

| Treatment | Mean absolute error | Working days covered | Weekends and holidays covered | Days over limit | Mean unused margin |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fill at forecast time only | 995.09 | 114/125 (91.20%) | 55/59 (93.22%) | 15 | 1,679.93 |
| **Fill during training and forecasting** | **960.84** | **119/125 (95.20%)** | **54/59 (91.53%)** | **11** | **1,502.65** |
| Shift window | 951.12 | 119/125 (95.20%) | 53/59 (89.83%) | 12 | 1,502.86 |

The error measures the point forecast. The coverage test measures its upper limit. The shifted window had the lowest error but missed the 90% coverage target on non-working days. The two fill methods covered 166 dates in common and both missed eight. They differed on ten dates, so the four-day net improvement cannot be interpreted as four isolated fixes.

Error and mean unused margin are in trips per day. A miss means actual trips exceeded the upper limit. Unused margin averages `max(limit − actual, 0)` across **all** dates. Neither measure directly identifies fleet size, lost rentals or staffing costs.

## What was available when

- For target day T and delay g, the last closed date is T − g − 1. At zero delay yesterday is known. At two days of delay the July 1 forecast has counts through June 28. Calendar features for the target are known in advance.
- The [ridge model](../bounds.cjs) refits monthly using only closed labels. All methods for a given gap use the same training dates starting after 28 + g days. The first fit is on the first month boundary after at least 240 days of history. Each daily limit adds the 86th smallest of that method's last 90 **closed** signed errors (actual minus prediction) to its point forecast, floored at zero. This uses the original pooled 94% setting.
- `serve_fill` fits with complete historical features. At forecast time it replaces each pending count with the value exactly one week earlier. `train_fill` recreates those same substitutions in each historical training row. `shift` ends the 28-day count window at the latest close during both training and forecasting. All three keep the target calendar.
- For each delay, score January 1 through the last close available when issuing July 1. Require at least 90% coverage separately for working days and for weekends or holidays. Among qualifying rules select the smallest mean unused margin rounded to two decimals. Ties follow table order. For two delayed days the eligible rules had validation margins of 1,604.16 and 1,596.39.
- Freeze the choice for July–December. Monthly refits and daily calibration continue as counts arrive. The 2,208 forecast rows represent 12 comparisons on the **same 184 dates**.

| Pending days | Last validation close | Selected method | Days over limit in July–December |
| ---: | --- | --- | ---: |
| 0 | June 30 | All tie | 8 |
| 1 | June 29 | Fill during training and forecasting | 8 |
| 2 | June 28 | Fill during training and forecasting | 11 |
| 7 | June 23 | Fill at forecast time only | 12 |

This is a retrospective sensitivity analysis. The original study already examined this period, and its 94% setting was inherited. Treat the results as exploratory. A constant delay is synthetic. The [public rental counts](../data/README.md) do not record actual delivery times, revisions or intermittent failures. Before automating, replay timestamped arrivals on a fresh period, log the cutoff and model choice, and measure misses separately for each group after the totals close.

## Run locally

From `examples/peak_hour/demand_bounds`, use Node.js with built-in modules. The replay and viewer work offline on CPU.

```sh
node --test late/late.test.cjs
node late/experiment.cjs --check
node late/experiment.cjs --out fresh-directory
node late/example.cjs 2012-07-01 2 train_fill | node late/issue.cjs
```

The check regenerates the JSON, CSV and HTML in memory and compares them with the committed files. The export requires a new directory. The last command builds a sample from the public data and pipes only the available inputs to the forecasting process. It returns a point estimate of **6,780** and a limit of **8,245** for July 1 with training and calibration data ending June 28.

### Local batch interface

Pipe one UTF-8 JSON object to `node late/issue.cjs`. Its four fields are required.

| Field | Contract |
| --- | --- |
| `target` | Last date in the calendar, in YYYY-MM-DD format |
| `method` | `serve_fill`, `train_fill` or `shift`, set by the caller |
| `closed` | Chronological rows with `date`, boolean `holiday` and integer `count` from 0 to 1,000,000,000 |
| `calendar` | Pending dates plus the target, with only `date` and boolean `holiday` |

The arrays form one continuous daily sequence. The number of pending days must be 0, 1, 2 or 7. The input is capped at 1 MiB and 4,096 closed dates. The command reconstructs the given delay throughout the history on each call. It has no persistent state and sends no records over the network.

| Exit code | Output | Operational meaning |
| ---: | --- | --- |
| 0 | `SHADOW` | Record the forecast and cutoffs for evaluation only |
| 2 | `REVIEW` | Insufficient history to fit and calibrate |
| 1 | `INVALID` | Reject the input without echoing its contents |

### Independent check

With NumPy from [the parent requirements](../../requirements.txt), run `python3 -m unittest -v test_late`. [The Python test](../test_late.py) fits the model independently with least squares using the hourly roll-up for outcomes and the daily file for holidays. It verifies all point forecasts, limits, dates, subgroup scores and selections. [Node tests](late.test.cjs) make pending totals unreadable during a refit, verify the zero-delay control against the original forecasts, compare paired outcomes by date and exercise the batch interface.

Source data by Hadi Fanaee-T, [UCI Bike Sharing](https://doi.org/10.24432/C5W894), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The replay adds simulated delays, forecasts and derived scores. Code and visualization by **Alejandro Montejo de Luna**.
