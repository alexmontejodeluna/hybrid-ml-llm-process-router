# ¿Cuándo se forma la cola?

[**Probar el simulador**](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/0fb5f21975bcdcf66e680ef55c6845aa9a64c063/examples/peak_hour/capacity/index.html) · [Prueba reproducible](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49143562440) · [Protocolo previo al cálculo de colas](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/blob/742ea69cc483d9d0f36f5b86e83140dba51214dc/examples/peak_hour/capacity/PROTOCOL.md) · [Código Python](replay.py)

Solo hay una hora de refuerzo. Con la misma previsión de llamadas, cambié la regla para elegirla. Una opción busca la hora de mayor volumen. La otra simula los 27 inicios posibles y elige la que deja menos llamadas pendientes a lo largo del día.

**La segunda regla mejoró la cola media en 14 jornadas, empató en 17 y empeoró en 9. Aun así, la cola media subió un 1,15 %.** En los días buenos bajó en 16,9 llamadas de media. En los malos subió en 59,7. Contar victorias dio una impresión equivocada de la magnitud del efecto.

## Prueba dos fechas

En la [demo](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/0fb5f21975bcdcf66e680ef55c6845aa9a64c063/examples/peak_hour/capacity/index.html), mantén la capacidad al 100 % y alterna entre *Mayor mejora* y *Mayor empeoramiento*.

| Jornada de 2003 | Hora por volumen | Hora por cola prevista | Diferencia en pendientes medios |
|---|---|---|---:|
| 29 de agosto | 10:30–11:30 | 07:00–08:00 | −30,0 |
| 20 de octubre | 09:30–10:30 | 07:30–08:30 | +96,4 |

El 20 de octubre entraron 395 y 761 llamadas en los dos bloques elegidos por la previsión de cola. La capacidad simulada ya era de 536 y 826. No quedaba trabajo pendiente al comienzo de esos bloques. El refuerzo temprano se desaprovechó y no pudo trasladarse a las 09:30, cuando la cola ya había empezado a crecer.

## Sensibilidad a la capacidad

El 100 % es el promedio histórico de entradas **de cada media hora** en las 124 jornadas de ajuste, redondeado al entero más próximo. Se aplica el mismo perfil de capacidad los cinco días laborables. Para las otras dos pruebas se escala esa media antes de redondear. El refuerzo siempre añade hasta 60 llamadas de capacidad por bloque durante dos bloques consecutivos.

| Capacidad simulada | Cola media al elegir por volumen | Cola media al elegir por cola | Cambio | Días mejores / iguales / peores |
|---:|---:|---:|---:|---:|
| 95 % | 1113,1 | 1115,9 | +0,25 % | 21 / 10 / 9 |
| 100 % | 653,4 | 660,9 | +1,15 % | 14 / 17 / 9 |
| 105 % | 357,3 | 362,9 | +1,56 % | 9 / 24 / 7 |

Las dos columnas usan las mismas previsiones ridge. El simulador incluye un perfil semanal, la opción sin refuerzo y la cola al terminar la jornada. En el escenario central, el perfil semanal con la regla de volumen obtiene **653,1** pendientes de media, muy cerca de los **653,4** de ridge con esa misma regla. Con estos datos conservaría la alternativa sencilla y mediría el nivel de servicio antes de plantear un cambio.

## Qué se observa y qué se simula

- **Demanda histórica.** El [estudio de previsión](../README.md) procesa la serie pública [bank_calls de Jonathan Weinberg](https://pkg.robjhyndman.com/fpp3/reference/bank_calls.html). Se reutilizan las últimas 40 jornadas ya examinadas para estudiar el volumen. Este análisis exploratorio no aporta un segundo conjunto de prueba independiente.
- **Decisión anticipada.** Las previsiones solo incorporan jornadas terminadas. Se fijan los horarios antes de consultar las entradas observadas de la jornada. Se comparan con los horarios del estudio original para detectar cambios accidentales.
- **Cola simulada.** Cada media hora se calcula `máximo(0, pendientes anteriores + entradas − capacidad − refuerzo)`. El día empieza con cero pendientes. La capacidad sobrante caduca y el último recuento se hace a las 21:00.
- **Medición.** Se promedian los 1.120 recuentos de cierre. La misma llamada puede figurar en varios recuentos. Faltan duración, dotación, abandonos y reintentos para estimar la espera de los clientes. Las cifras no son resultados de un despliegue.

## Reproducción

Para explorar todos los datos sin instalar nada, guarda [index.html](index.html) y ábrelo en tu navegador. No se envían datos a ningún servicio desde el cálculo.

Para reconstruir la prueba, usa Python 3.12 y Node.js. Desde `examples/peak_hour`, prepara la serie como indica la [guía del estudio](../README.md#reproducción-local). Después ejecuta lo siguiente.

```sh
python -m pip install -r requirements.txt
python -m unittest -v capacity.test_replay
python -m capacity.replay
node capacity/check.cjs
```

El comando de Python contrasta todas las jornadas y la página generada con la versión publicada. Para reconstruir el HTML tras un cambio intencional en [la plantilla](view.html.in), usa `python -m capacity.replay --build`. El [control de JavaScript](check.cjs) ejecuta el código del simulador, comprueba los 120 casos diarios y compara los totales de las cinco estrategias con Python.

## English summary

Holding the forecast and one-hour support budget constant, choosing the shift with the lowest predicted backlog improved 14 days and worsened 9. The 9 losses were large enough to increase mean simulated backlog by 1.15% across 40 days. The [interactive replay](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/0fb5f21975bcdcf66e680ef55c6845aa9a64c063/examples/peak_hour/capacity/index.html) separates recorded arrivals from hypothetical capacity and shows both the daily and closing backlog.
