# La cola de las 08:00 · Priorización de incidencias

**[Probar el simulador](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/79ba3b4d9870b3245dd3129ab05dc9c956685907/examples/morning_queue/index.html)** · [Datos por día](results.json) · [Pruebas y reentrenamiento](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49043747190) · [Plan inicial](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/tree/aec78e5bc8b415bc902f60a7fe46ad8b4c98a769/examples/morning_queue)

Prueba **Serie completa** con diez revisiones. Después cambia a **Tramo continuo** y compara el 6 y el 9 de mayo. El mismo modelo gana un día y pierde el otro.

## Resultados con un máximo de diez revisiones por mañana

A las 08:00, un equipo puede revisar hasta diez incidencias de prioridad 3. Buscamos las que pasarían las próximas 24 horas sin registrar un evento de resolución o cierre. Es una reconstrucción histórica con datos públicos anonimizados. La capacidad de diez es una hipótesis de trabajo.

| Periodo de prueba | Días con cola | Candidatas | Selección por método | Sin resolución ni cierre en 24 h en toda la cola | Aciertos por antigüedad | Por reasignaciones | Por modelo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Serie completa · 14 oct 2016 – 15 feb 2017 | 52 | 107 | 107 | 85 | 85 | 85 | 85 |
| Tramo continuo · 4 may – 1 jun 2016 | 29 | 2.354 | 290 | 1.756 | 229 | 217 | 249 |

**El primer resultado es un empate.** En la prueba original había entre una y siete incidencias aptas por mañana. Todas cabían en la revisión. Ordenarlas con un modelo no cambiaba qué casos recibían atención.

**El segundo análisis es exploratorio.** Al inspeccionar el volumen diario, antes de ajustar el modelo, elegí el tramo más largo sin días vacíos. En sus 29 días de prueba la cola variaba entre 13 y 136 casos. La regresión logística identificó 249 de los 1.756 casos de interés. Eso equivale al 85,9 % de los 290 seleccionados y al 14,2 % de todos los que pasaron 24 horas sin resolución ni cierre. La regla de antigüedad alcanzó el 79,0 % de precisión en la selección. La diferencia fue de 20 casos, con el mismo límite diario.

El modelo superó a la antigüedad en 13 días, empató en 12 y quedó por debajo en 4. El 6 de mayo detectó 10 frente a 6. El 9 de mayo detectó 3 frente a 5. Cambia el límite o pulsa esas fechas en la demo para ver los tres métodos.

## Cómo llevarlo a un proceso de soporte

1. **Comprobar el volumen.** Si todos los casos caben en la revisión, mantener la cola habitual. El registro no permite explicar por qué baja el volumen. Conviene verificar que la extracción esté completa.
2. **Probar en paralelo.** Leer las transiciones disponibles a las 08:00 desde un histórico de solo lectura. Mantener el tratamiento habitual de las incidencias urgentes. Mostrar la sugerencia al responsable del turno sin cambiar la asignación automática.
3. **Medir la intervención.** Comparar la revisión guiada y la regla habitual con capacidad equivalente y asignación aleatoria de turnos comparables. Medir tiempo hasta resolución, reaperturas, carga y esperas del resto de la cola. Mantener la regla anterior disponible si falta información.

Una incidencia que seguirá pendiente no es necesariamente una incidencia que una revisión pueda desbloquear. Esta evaluación no mide tiempo ahorrado, cumplimiento de SLA, productividad individual ni el efecto causal de intervenir.

## Reproduce the experiment

From this directory with Python 3.12 and Node.js 18+:

```sh
# Offline checks, no additional Python packages needed
python -m unittest -v
python check_dashboard.py

# Rebuild the cohorts and train both models from the UCI archive
python -m pip install -r requirements.txt
python evaluate.py
```

[Open the standalone HTML](index.html) locally to use the simulator without a server. The linked web preview uses HTMLPreview and a pinned GitHub commit. The simulator counts recorded outcomes for any daily capacity from 1 to 30. It runs locally in the browser, with no inference calls or external scripts in the HTML.

- [queue_data.py](queue_data.py) downloads the original archive in memory. An unzipped `incident_event_log.csv` in this directory also works. The evaluation verifies the SHA-256 of the CSV. Keep the original data local.
- [evaluate.py](evaluate.py) fits a new model on each chronological training window. It checks the complete replay against [results.json](results.json). Each test day includes cohort size, total positives, and a binary string for up to 30 ranked positions per rule. A one denotes no resolution or closure transition in the following 24 hours. No ticket, staff or requester identifiers are published.
- [test_queue.py](test_queue.py) checks cutoff boundaries, future events, scope, label availability and review capacity. [check_dashboard.py](check_dashboard.py) compares 2,490 JavaScript and Python summaries across both periods, all days and all capacities.

### Design and limitations

- 141,712 audit events for 24,918 distinct incidents. The first 08:00 checkpoint at or after opening is the only decision per incident. Events are ordered by update time, then modification count. Only the prefix through that checkpoint is used. The observation window is (08:00 the previous day, 08:00 today] for openings and (08:00 today, 08:00 tomorrow] for outcomes. Times use the clock in the original log.
- Keep active P3 tickets in New or Active status. Exclusions, in filter order, were 85 without a visible event, 13,810 outside actionable states, 655 outside P3 and two inconsistent opening histories. This leaves 10,366 cases. Log completeness, the meaning of timestamps and retrospective field updates require validation before any deployment.
- Original plan: first 121 of 173 nonempty days for training (10,259 tickets), last 52 for testing. Secondary period: 29 February through 1 June 2016, 94 consecutive nonempty days. Fit on 65 days (7,872 tickets), evaluate on 29. These historical windows overlap and are not independent validation cohorts. Each model sees only training days whose 24-hour label windows have ended by its first test cutoff.
- The two rules sort by age or by number of transfers with age as tie-breaker. The model ranks by a regularised logistic regression score, with age breaking ties. Remaining ties follow input order. Numeric inputs are age and inactivity in days, plus log-transformed transfer and update counts. Group, category, channel, state and weekday use a training-only one-hot vocabulary. Ticket IDs are used only for grouping. No caller, agent, free text, final timestamps or SLA field enters the model.
- The daily budget is a ceiling. Unused slots do not carry over. The two periods cannot be pooled. Testing at a different provider or time is necessary to assess transferability.

### Attribution

Amaral, C., Fantinato, M. & Peres, S. (2018). [Incident management process enriched event log](https://doi.org/10.24432/C57S4H). UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original anonymised ServiceNow history was grouped, filtered and transformed into new snapshots and daily ranked outcome summaries. No raw tickets are included.
