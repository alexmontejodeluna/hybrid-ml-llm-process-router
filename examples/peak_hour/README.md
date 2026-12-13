# ¿A qué hora pondrías el refuerzo? · Peak hour planning

Una centralita dispone de una hora de apoyo al día. ¿Aporta algo cambiarla con un modelo que aprende de las llamadas anteriores? Se simula esa decisión con la serie pública [bank_calls, de Jonathan Weinberg](https://pkg.robjhyndman.com/fpp3/reference/bank_calls.html) y el [archivo de datos que publica Rob J. Hyndman](https://robjhyndman.com/data/callcenter.txt).

## Protocolo previo al cálculo de los resultados

- **Ventana de decisión.** Al terminar la última jornada registrada, elegir una hora seguida para la próxima fecha disponible. Los inicios van de 07:00 a 20:00, en saltos de media hora. Si hay empate, gana el inicio más temprano. El calendario de fechas se supone conocido.
- **Datos.** Las 164 jornadas llevan fecha. Conservar su orden y los días ausentes, sin imputar ceros. Agregar los cinco minutos en medias horas completas, de 07:00 a 21:00. Excluir el último intervalo de cinco minutos, que no completa otra media hora.
- **Corte temporal.** Reservar las 40 jornadas finales para la evaluación. Usar las 124 iniciales para fijar los perfiles y entrenar una regresión ridge. Sin ajustar parámetros en el bloque final. Se permiten observaciones de jornadas anteriores de la evaluación una vez terminadas.
- **Comparación.** Una hora fija para todos los días, una por día de la semana, la mediana de las cuatro últimas fechas del mismo día de la semana y un modelo ridge con calendario e historial. La referencia principal para decidir si merece la pena usar aprendizaje automático es el horario semanal fijo.
- **Métrica operativa principal.** Sumar las llamadas observadas dentro de las ventanas elegidas. Confrontar la diferencia frente al horario semanal con el número de días en que se propone una hora distinta. La mejor hora vista al final de cada día se incluye solo como techo retrospectivo.
- **Métricas secundarias.** Error absoluto medio por media hora, días a favor y en contra, y sensibilidad a refuerzos de 30 y 90 minutos. El volumen observado durante el refuerzo no indica cuántas llamadas se atenderían de más. Faltan duración, dotación inicial y tiempos de espera.
