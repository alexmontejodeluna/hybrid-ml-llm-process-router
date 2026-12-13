# ¿Adjuntar el mensaje anterior?

[**Probar el caso 09**](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/d5426a65c8716ee4732e25835f66a5c2eaccb46f/examples/mail_context/index.html) · [240 respuestas de Qwen](record.json) · [Inferencia original](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49144881549) · [Verificación](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/actions/runs/49145794979) · [Protocolo previo](https://github.com/alexmontejodeluna/hybrid-ml-llm-process-router/blob/b2a2542abd6464b8356105be4d4dff48efa0567d/examples/mail_context/PROTOCOL.md)

Un correo pide renovar el certificado de un servidor. El anterior reclama dos días de vacaciones. Al recibir los dos mensajes, Qwen propone **Recursos Humanos**. Al recibir solo el último, propone **Informática**.

En el caso 09, pulsa **Siguiente**. La nueva petición dice «Sigue pendiente lo de abajo. ¿Podéis gestionarlo?». El correo de vacaciones ahora es imprescindible. Sin él, Qwen eligió Finanzas. Con él, acertó y eligió Recursos Humanos. La misma secuencia se observó en la versión inglesa.

## El error que importa en una integración

**En los 60 reenvíos sin el texto necesario, el modelo nunca pidió revisión.** Asignó 45 a Finanzas y 15 a Informática. En 12 acertó el destino pese a no recibir la solicitud original. Acierto de etiqueta y evidencia suficiente son dos cosas distintas.

El [adaptador de ejemplo](draft.py) utiliza el tipo de acción de la aplicación. Si se pulsa *Reenviar* sin adjuntar el mensaje, pide el texto antes de llamar al modelo. Tanto un alcance dudoso como un fallo del proveedor dejan la propuesta sin destino. [Las pruebas del adaptador](test_draft.py) comprueban que los 60 reenvíos incompletos generan **cero llamadas** al modelo. Este control se añadió después del experimento. No se cuenta como una mejora del modelo.

## Resultados

| Política | Aciertos / 120 | Equipo erróneo | Revisión | Mensajes anteriores enviados |
|---|---:|---:|---:|---:|
| Hilo de dos mensajes | 63 | 57 | 0 | 120 |
| Solo el último | 58 | 62 | 0 | 0 |
| Selección ideal del contexto | 78 | 42 | 0 | 60 |

| Política | Petición autónoma / 60 | Reenvío / 60 | Español / 60 | Inglés / 60 |
|---|---:|---:|---:|---:|
| Hilo de dos mensajes | 31 | 32 | 28 | 35 |
| Solo el último | 46 | 12 | 27 | 31 |
| Selección ideal | 46 | 32 | 35 | 43 |

Al **añadir** el mensaje previo a las peticiones autónomas, 15 aciertos pasaron a ser errores y ningún error se convirtió en acierto. En los reenvíos, se corrigieron 24 errores y se perdieron 4 aciertos. La diferencia depende de si el mensaje anterior contiene la petición que hay que gestionar.

### ¿Y si la persona olvida marcar la casilla?

En este análisis adicional se supone que nunca se adjunta historial innecesario y que cada reenvío tiene la misma probabilidad de omisión. Son valores esperados calculados a partir de las dos respuestas guardadas para cada caso. No se observó el comportamiento de usuarios reales.

| Probabilidad de olvidar el adjunto | Aciertos esperados / 120 | Errores esperados | Mensajes anteriores enviados |
|---|---:|---:|---:|
| 0 % | 78 | 42 | 60 |
| 5 % | 77 | 43 | 57 |
| 10 % | 76 | 44 | 54 |
| 25 % | 73 | 47 | 45 |

Estos cálculos muestran qué ocurriría si se consultase al modelo incluso cuando falta el mensaje. El control previo de la aplicación evita esa consulta cuando conoce el tipo de acción. [Cálculo y comparaciones por caso](sensitivity.py).

## Cómo probarlo

1. Abre el [simulador](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/d5426a65c8716ee4732e25835f66a5c2eaccb46f/examples/mail_context/index.html) y alterna entre un reenvío y una petición autónoma del mismo número. El mensaje anterior es el mismo.
2. Activa o desactiva la casilla de contexto. Comprueba la respuesta guardada de Qwen y el JSON que recibió el modelo. Puedes ver cada ejemplo en inglés y en español.
3. En la tabla, filtra por idioma o por tipo de petición. Una revisión deriva el caso a una persona. Un error lo envía a un equipo incorrecto.

## Qué se ha medido

- **Diseño emparejado.** Se reutilizan [30 solicitudes sintéticas](../bilingual_eval/tickets.csv) de cinco departamentos, en español e inglés. Cada una tiene una versión autosuficiente y otra que pide tramitar el mensaje previo. Algunas fórmulas se repiten. Las 240 peticiones contienen 192 entradas distintas. Los 120 casos no representan a 120 personas distintas.
- **Prueba exigente.** En cada bloque de cinco solicitudes, el correo anterior es la siguiente solicitud en orden circular. Los dos mensajes de origen siempre pertenecen a departamentos distintos. Los reenvíos usan seis fórmulas por idioma, una por bloque.
- **Inferencia.** Qwen 2.5 1.5B se ejecutó en un contenedor de Ollama en el propio servidor de GitHub Actions. Se comprobó la huella de los pesos. Cada ejemplo obtuvo dos respuestas con la misma instrucción, esquema JSON, semilla y temperatura cero. Se alternó el orden de ambas llamadas. El modelo recibió solo el texto de los correos elegidos, sin identificadores, idioma declarado, tipo de caso ni etiqueta correcta.
- **Selección ideal.** La aplicación ya dispone de dos campos separados. Una casilla permite adjuntar el anterior. Esta tercera política reutiliza la respuesta del alcance elegido. Supone que el usuario reconoce todos los reenvíos. El modelo no sabe si esa elección es adecuada. Se hicieron 240 inferencias en total.
- **Minimización.** Se mide el número de mensajes anteriores enviados al modelo. El último correo también puede contener datos personales. No se han medido fugas de información, cumplimiento normativo ni rendimiento de un buzón real.

## Cómo conectarlo a una aplicación

El ejemplo de [preparación de la petición](experiment.py) recibe tres argumentos, `payload(latest, previous, attach)`. Exige una decisión explícita de contexto y rechaza el envío si falta un mensaje solicitado. No extrae citas de correos en texto libre.

En un piloto mantendría la selección visible, validaría los permisos de acceso antes de recuperar el historial y dejaría las asignaciones en modo de propuesta. Mediría por separado las reasignaciones y los casos enviados a revisión. Si el usuario marca un reenvío y falta el mensaje, la aplicación debería pedirlo antes de invocar el modelo.

## Reproducción

Desde `examples/mail_context` en una copia del repositorio, con Python 3.12 y Node.js, sin dependencias externas de Python ni acceso a un buzón.

```sh
python -m unittest -v
python experiment.py
python sensitivity.py
python build.py --check
node check.cjs
```

[El registro](record.json) incluye las 240 salidas, el identificador de los pesos, la huella de la configuración y las métricas. El visor funciona sin conexión si se descarga [index.html](index.html). Para regenerarlo se usa `python build.py`.

Para repetir la inferencia, ejecuta `python experiment.py --live` con Ollama 0.6.8 en la máquina local y el modelo `qwen2.5:1.5b` descargado. También se puede lanzar [el flujo manual de GitHub Actions](../../.github/workflows/email-context.yml). Una nueva ejecución puede diferir en otro equipo y no sobrescribe el registro publicado.

## English summary

Qwen 2.5 1.5B routed 63 of 120 synthetic bilingual cases correctly with two messages and 58 with just the latest. An ideal user-controlled context choice would have routed 78 correctly, still leaving 42 wrong assignments. On all 60 incomplete forwards, the model picked a team despite having a review option. The [example adapter](draft.py) checks for missing context before calling the model and returns drafts only. Try [case 09](https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/hybrid-ml-llm-process-router/d5426a65c8716ee4732e25835f66a5c2eaccb46f/examples/mail_context/index.html) in both languages.
