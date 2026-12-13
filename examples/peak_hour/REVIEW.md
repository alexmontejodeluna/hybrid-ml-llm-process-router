# Del CSV al cuadrante de turnos

[Estudio de demanda](README.md) · [Simulador](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/a1f71c4a16dec94f41a31d932b21ecba2ca12dbc/examples/peak_hour/index.html) · [Importador](review.py) · [Pruebas](test_review.py)

El viernes 29 de agosto de 2003 el horario semanal reservaba el refuerzo de **10:00 a 11:00**. El modelo proponía retrasarlo 30 minutos. Si el turno ya está aprobado, ¿qué debería hacer el importador? En este ejemplo deja una propuesta pendiente y conserva el horario original.

El ejercicio reproduce 40 decisiones históricas, cada una tomada con la información disponible antes de esa jornada. El CSV las agrupa para probar la integración. No supone que las 40 predicciones estuvieran disponibles el primer día.

## Prueba rápida

Con Python 3.12, desde `examples/peak_hour`, basta con ejecutar `python review.py demo`. Usa SQLite en memoria y la biblioteca estándar. Para simular otras duraciones, prueba `python review.py --minutes 30 demo` o `python review.py --minutes 90 demo`.

| Carga del modelo frente al horario semanal de 60 minutos | Sin cambios | Propuestas nuevas | Ya registradas | Turnos modificados |
|---|---:|---:|---:|---:|
| Primera | 24 | 16 | 0 | 0 |
| Repetición del mismo fichero | 24 | 0 | 16 | 0 |

## Reproducir con el CSV del navegador

1. En el simulador, elige **60 min**, selecciona **Modelo ridge** y descarga el CSV. Guarda el archivo en esta carpeta.
2. En un directorio de trabajo de prueba, crea un cuadrante local con el horario semanal de referencia e importa dos veces el mismo archivo. El segundo envío representa un reintento tras perder la confirmación del primero.

```sh
python review.py --db turnos.sqlite stage refuerzo_ridge_60min.csv
python review.py --db turnos.sqlite stage refuerzo_ridge_60min.csv
python review.py --db turnos.sqlite list
```

3. La última columna contiene el identificador de cada propuesta. Para decidir sobre una fecha, sustituye `ID` por el identificador completo y elige una de las dos acciones. Puedes volver a consultar el listado después.

```sh
python review.py --db turnos.sqlite approve ID
python review.py --db turnos.sqlite reject ID
```

Cada aprobación modifica un solo turno e incrementa su versión. Repetirla devuelve el estado guardado. Un rechazo se conserva al volver a importar el mismo fichero. Si el horario cambió entretanto, la propuesta queda marcada como `stale` y hay que revisarla de nuevo sobre la versión actual. Para probar otra duración, usa otra base y especifica `--minutes 30` o `--minutes 90` antes de `stage`.

## Qué protege la integración

- **Contrato de entrada.** Se admiten solo fecha, inicio, fin y método. Las 40 filas deben coincidir con una exportación válida del laboratorio, incluso si vienen desordenadas. Un día repetido, columnas adicionales o una elección retrospectiva invalidan todo el lote.
- **Reintentos.** La clave de cada propuesta combina la fecha, la versión, el horario anterior, el propuesto y el método. La base impide duplicar esa clave.
- **Concurrencia.** La lectura del turno y la aprobación se realizan en la misma transacción de escritura. Cada cambio comprueba versión y horas. Otra propuesta sobre la misma versión queda obsoleta al aprobar la primera.
- **Separación de datos.** Las tablas solo necesitan información sobre franjas y decisiones. El importador no almacena llamadas, identificadores de cliente ni nombres del personal.

Es un ejemplo local acotado a la serie pública y al calendario del estudio. Los identificadores distinguen propuestas y carecen de valor como credenciales. Una integración empresarial necesitaría conectar un sistema de turnos real, autenticar al responsable, verificar sus permisos y registrar la autoría de cada decisión. Las pruebas usan el exportador Python del estudio y se ejecutan con `python -m unittest -v test_review` tras instalar `requirements.txt`.
