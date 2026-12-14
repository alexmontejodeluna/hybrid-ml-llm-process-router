# How much headroom should a daily forecast include?

**Alejandro Montejo de Luna** · Local CPU replay · [Daily results](results/daily.csv) · [All 24 settings](results/candidates.json) · [Offline viewer in Spanish](results/index.html) · [MIT code](LICENSE) · [CC BY 4.0 data](data/README.md)

[Verified replay and NumPy cross-check](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49204855954) · [Download the chart as a PNG](charts/rental-limits.png) · [Chart description](charts/README.md)

A planning team wants a daily upper limit that covers at least 90% of working days **and** 90% of weekends and holidays. Raising it costs headroom. How much would the team have to reserve?

In the July–December 2012 replay, **19 of 184 days** exceeded the baseline and **8** exceeded the selected limit. The price was an increase in average unused margin from **1,174.71 to 1,467.49 trips per day**. I would trial the higher limit in shadow mode if both groups have a service commitment. If slack is expensive, the original rule has a lower 90% quantile loss.

**En español.** El modelo estima los alquileres diarios del sistema de bicicletas de Washington D. C. El margen elegido cubrió 122 de 125 laborables y 54 de 59 días de fin de semana o festivos. Para ver qué días fallan, descarga [el HTML](results/index.html) y ábrelo sin conexión. Prueba «Margen por tipo de día». La cobertura conjunta parece suficiente, pero falla en laborables.

![Of 184 daily limits, 165 covered rentals under both rules. The higher quantile covered 11 additional days and still fell short on eight.](results/limits.svg)

## What if yesterday's totals are missing?

[Replay delayed feeds](late/README.md) · [Download the offline comparison in Spanish](late/index.html)

With two days of simulated reporting delay, filling missing counts during both training and forecasting reduced days above the limit from **15 to 11** compared with filling only at forecast time. Weekend and holiday misses rose from **4 to 5**. The [daily trace](late/issued.csv) records the last available observation, training cutoff and calibration window for each forecast.

## What changed

Each row uses the same dates and observed rentals. Coverage is the proportion of days with observed trips at or below the limit. All rows except the weekly mean use the same ridge predictions. Margins change, the model underlying that comparison stays the same.

| Rule | Days over | Coverage | Working | Weekend or holiday | Mean unused | Loss at 90% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed 2011 margin | 23 | 87.50% | 88.80% | 84.75% | 1,062.41 | 146.62 |
| Rolling, pooled 90% | 19 | 89.67% | 92.00% | 84.75% | 1,174.71 | 147.47 |
| Rolling by day type 90% | 14 | 92.39% | **89.60%** | 98.31% | 1,288.84 | 151.16 |
| Relative 90% | 19 | 89.67% | 91.20% | 86.44% | 1,132.98 | 151.23 |
| Relative by day type 90% | 16 | 91.30% | 88.80% | 96.61% | 1,281.80 | 158.45 |
| Prior seven-day mean, relative 90% | 25 | 86.41% | 86.40% | 86.44% | 1,300.02 | 178.00 |
| **Selected rolling, pooled 94%** | **8** | **95.65%** | **97.60%** | **91.53%** | **1,467.49** | **161.01** |

Mean unused = mean of max(limit − actual, 0), in trips per day. Pinball loss at 90% = 0.9 × mean shortfall + 0.1 × mean unused. This scoring rule is a modelling choice. There are no euro savings, staffing estimates or claims about unserved trips. A bike can serve multiple trips.

## Reproduce locally

Run these commands from this directory with Node.js 24. The JavaScript replay uses built-in modules, no package installation, GPU, API key or network access.

```sh
node --test bounds.test.cjs
node run.cjs --check
node run.cjs --out my-new-run
node example.cjs chosen | node gate.cjs
```

The second command regenerates and checks all five files under [results](results), including the figure and standalone HTML. The optional third command requires a new directory. Open its index.html to change rules, inspect misses and export the chart as PNG. [The parent CI](../../../.github/workflows/peak-hour.yml) discovers [test_bounds.py](test_bounds.py) with unittest. It also refits the main predictions independently with NumPy least squares and tests process exit codes.

### Connect a batch job

[gate.cjs](gate.cjs) takes one JSON object on standard input. Supply ISO dates in order, one row for every day in the declared range. The holiday flag must come from the operator's calendar. The following short **synthetic** example returns REVIEW for insufficient history.

```json
{"from":"2026-12-01","through":"2026-12-01","days":[{"date":"2026-12-01","holiday":false,"actual":4200,"limit":4400}]}
```

- Exit 0 / PASS when each group contains at least 20 days and each covers at least 90%. The sample floor is an operational guardrail, not a confidence guarantee.
- Exit 2 / REVIEW when either group misses the target or lacks enough observations. Try `node example.cjs byDay | node gate.cjs` to see an aggregate pass with a subgroup failure.
- Exit 1 / INVALID for malformed dates, missing or duplicate days, or invalid counts. Quarantine that batch before making a capacity decision.

The adapter emits only aggregate diagnostics. Keep the issued limits and issue timestamps in your own system before outcomes arrive. The adapter cannot prove provenance or detect a dishonest holiday flag. Route reviews to operations and retain the previous policy until a human approves a change. No deployment is triggered.

## Time boundaries and selection

1. **2011 history.** After 28 warm-up days, fit ridge with penalty 1 and an unpenalised intercept. Features are prior 7- and 28-day averages, lags 1 and 7 (all in thousands), annual sine and cosine, holiday and weekday indicators. Neither same-day weather nor the count components enter the model. Forecasts assume the previous daily count is available at close.
2. **September–December 2011.** Start forecasting after the August close and collect 122 out-of-sample errors. Refit on all earlier eligible days at each month boundary throughout the replay. Each observation joins the error history after forecasting it.
3. **January–June 2012.** Compare six rules at ranks 90%, 92%, 94% and 95%. Use order statistic ceil((n + 1) × q) of signed errors. The fixed rule keeps the first 122 errors. Rolling rules use the previous 90 calendar days, optionally restricted to the same day type. Relative variants divide errors by the predicted volume, then rescale by today's forecast. Round the upper limit up to whole trips. Among rules meeting 90% in both groups choose the smallest mean unused margin, rounded to two decimals. The selected pooled 94% rule reached 91.20% and 92.98% in validation.
4. **July–December 2012.** Keep the selection fixed while coefficients and error histories update using prior closes. [Metrics](results/metrics.json) include month-by-month results. The chosen column of the daily CSV is blank before July. The other margin columns show the 90% settings.

This is an exploratory historical replay. I examined full-year results while developing the comparison. The code selects using the first half only, but the second half is not an untouched prospective test. Serial dependence, changing models and seasonal shifts preclude a distribution-free coverage claim. In July only 8 of 10 non-working days were covered. A real pilot should check fresh dates, late labels, local holidays and the cost of unused headroom.

## Tests beyond individual columns

The [public UCI Bike Sharing dataset](https://doi.org/10.24432/C5W894) by Hadi Fanaee-T records **observed** rentals. [Source and terms](data/README.md) · [Daily cross-check](data/from_hours.csv).

- The parser checks dates, weekday, holiday, working status, consecutive days and casual + registered = total. The 17,379 hourly records aggregate to the same counts for each group on all 731 days. There are 76 days with fewer than 24 hourly rows. No hours are imputed. These are two resolutions of the same source.
- To rebuild the bundled check, extract hour.csv from the linked UCI archive and run `node run.cjs --hours /path/to/hour.csv`. The compact file holds the date, working flag, observed hourly row count and three summed rental counts.
- In a **synthetic stress test only**, rotate the three rental counts together by one day within 2012. All marginal distributions and daily addition identities survive. Yet the difference between non-working and working days in the casual share of trips falls from **17.74 to 8.82 percentage points**. The original hourly totals catch the alignment error. All reported forecast results use the unmodified public series.

Implementation and chart © 2026 Alejandro Montejo de Luna.
