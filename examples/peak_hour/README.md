# ¿A qué hora pondrías el refuerzo?

[**Probar el simulador**](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/a1f71c4a16dec94f41a31d932b21ecba2ca12dbc/examples/peak_hour/index.html) · [Simular colas y capacidad](capacity) · [Revisar turnos en SQLite](REVIEW.md) · [Código en Python](forecast.py) · [Resultados por jornada](results.json) · [Ejecución en GitHub Actions](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49134676450) · [Protocolo previo](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/tree/b1e5aa6ea60c14e3f6a5799c4a7b3c6b2173399f/examples/peak_hour)

Una centralita tiene una hora de apoyo al día. Puede mantener un horario semanal o mover el refuerzo cada mañana según la previsión. **¿Cuántas llamadas entran durante la hora elegida?**

En 40 jornadas de prueba, el modelo redujo un **18,4 %** el error absoluto medio frente al perfil semanal. Sin embargo, coincidieron **379 llamadas menos** con las franjas que eligió (−0,28 %). Con esta evidencia mantendría un horario estable. La diferencia es pequeña y el estudio solo incluye un centro y un periodo.

## Por qué las dos métricas cuentan historias distintas

El error medio da el mismo peso a cada una de las 1.120 medias horas. Para decidir cuándo pedir ayuda solo importa qué dos medias horas consecutivas suman más. Acertar mejor la demanda de la tarde puede reducir el error sin cambiar la elección de las diez de la mañana.

| Previsión usada para elegir la hora | Error absoluto medio por media hora | Llamadas en las 40 franjas | Diferencia frente al plan semanal |
|---|---:|---:|---:|
| Perfil medio de todos los días, siempre de 10:00 a 11:00 | 100,56 | 133.844 | +322 |
| Media por día de la semana, referencia | 79,33 | 133.522 | 0 |
| Mediana de las cuatro fechas anteriores del mismo día de la semana | 79,50 | 132.739 | −783 |
| Regresión ridge con calendario e historial | **64,74** | 133.143 | −379 |
| Mejor hora una vez conocida la demanda, solo para comparar | — | 135.678 | +2.156 |

Incluso con información perfecta, la mejora máxima frente al plan semanal habría sido del **1,61 %**. Esta cota supone una única hora continua y comienzos cada 30 minutos. No se puede utilizar al planificar.

### Dos días que se pueden comprobar en el simulador

El modelo y el plan semanal coincidieron 24 días. En los otros 16, el modelo eligió una hora con más llamadas en 7 ocasiones y con menos en 9. Estas son las dos mayores diferencias en cada sentido.

| Día de 2003 | Plan semanal | Modelo | Diferencia |
|---|---|---|---:|
| Martes 7 de octubre | 09:30–10:30 · 3.068 | 10:00–11:00 · 3.166 | +98 |
| Viernes 26 de septiembre | 10:00–11:00 · 3.480 | 10:30–11:30 · 3.351 | −129 |

Cambia la duración en el [simulador](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/a1f71c4a16dec94f41a31d932b21ecba2ca12dbc/examples/peak_hour/index.html). Frente al perfil semanal, la diferencia del modelo es de −205 llamadas con 30 minutos y −68 con 90 minutos. Las tres duraciones reutilizan las mismas 40 fechas.

## Cómo se hizo la prueba

1. **Datos históricos.** La serie [bank_calls de Jonathan Weinberg](https://pkg.robjhyndman.com/fpp3/reference/bank_calls.html) recoge llamadas a un banco norteamericano en 2003. Se comprueban las fechas, las horas, los 27.716 recuentos de cinco minutos y la huella SHA-256 de la tabla tras normalizar los espacios. Se agrupan 28 medias horas de 07:00 a 21:00. Se descarta el último intervalo de cinco minutos de cada día y se dejan fuera las fechas sin observaciones.
2. **Entrenamiento.** Las 124 primeras jornadas, hasta el 27 de agosto, fijan las medias, el escalado y los coeficientes del modelo. La regresión usa una penalización L2 de 100, indicadores de calendario y hora, volúmenes recientes y tendencias. Para generar una fila de entrenamiento se exigen cuatro fechas anteriores del mismo día de la semana.
3. **Prueba cronológica.** Para cada una de las últimas 40 jornadas, del 28 de agosto al 24 de octubre, se conoce la fecha de servicio. Solo se incorporan al historial días ya terminados. Se elige la mayor suma prevista entre 27 ventanas posibles de una hora. En caso de empate, se toma la primera. El modelo no se vuelve a ajustar.
4. **Salida para planificación.** El CSV contiene fecha, inicio y fin en hora local y método. Incluye únicamente los horarios simulados para las fechas históricas. Se excluyen los volúmenes observados y la mejor hora retrospectiva.

**Límite operativo.** La hora adicional es un supuesto del ejercicio. Se cuentan llamadas entrantes durante la franja. Para estimar cuántas se atenderían de más o cuánto bajaría la espera, harían falta datos de duración, agentes disponibles y colas. Antes de cambiar turnos en otro centro repetiría la prueba allí y mediría el nivel de servicio.

### Qué pasa al importar las propuestas

El [ejemplo de integración con SQLite](REVIEW.md) compara el CSV del modelo con el cuadrante semanal. De 40 franjas de una hora, 24 coinciden y 16 requieren revisión. Repetir el envío no duplica propuestas. Para probarlo sin instalar dependencias, ejecuta `python review.py demo` desde esta carpeta.

## Reproducción local

Desde `examples/peak_hour`, con Python 3.12 y Node.js para las comprobaciones del simulador, ejecuta lo siguiente con un nombre de CSV que todavía no exista.

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python forecast.py --csv refuerzo.csv --method weekday --minutes 60
node check.cjs
```

[El lector](source.py) usa primero el archivo local `callcenter.txt`. Si falta, intenta descargar el [original publicado por Rob J. Hyndman](https://robjhyndman.com/data/callcenter.txt). Si el servidor devuelve HTML, se puede reconstruir la misma tabla con R base desde la copia de `fpp3`, como en la ejecución automatizada.

```sh
curl -fLsS https://raw.githubusercontent.com/cran/fpp3/master/data/bank_calls.rda -o bank_calls.rda
Rscript --vanilla convert.R
python forecast.py --csv refuerzo.csv --method weekday --minutes 60
node check.cjs
```

La comparación con [results.json](results.json) abarca todas las fechas y decisiones. [check.cjs](check.cjs) verifica las 120 vistas diarias y las 480 filas de CSV de los cuatro métodos. Para consultar el simulador sin conexión basta con guardar y abrir [index.html](index.html). Las cifras están incluidas en el archivo.

## English summary

A one-hour support shift is scheduled before each workday. Across 40 held-out dates, ridge regression cut half-hour forecast MAE by 18.4% versus a weekday profile. Its selected hours coincided with 379 fewer inbound calls. Even perfect hindsight would have added only 1.61% over that weekly schedule. The [interactive replay](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/a1f71c4a16dec94f41a31d932b21ecba2ca12dbc/examples/peak_hour/index.html) lets you compare three shift lengths and export the historical schedule. Measuring service outcomes would require staffing, waiting times and call durations.
