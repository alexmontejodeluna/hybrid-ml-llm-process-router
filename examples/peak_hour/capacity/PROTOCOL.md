# Protocolo de la simulación de capacidad

¿Cuándo conviene activar una hora de refuerzo si la capacidad disponible también cambia a lo largo del día?

Esta extensión es **exploratoria**. Las 40 jornadas ya se estudiaron para el volumen de llamadas. Fijo las reglas siguientes antes de calcular los resultados sobre colas. El periodo se reutiliza y no constituye una nueva validación independiente.

- **Demanda.** Reutilizar las 28 medias horas de 07:00 a 21:00, las 124 jornadas iniciales para el ajuste y las 40 finales para la evaluación del [estudio original](../README.md). Usar el perfil semanal y la regresión ridge existentes. Solo entran al historial días ya terminados.
- **Capacidad hipotética.** Usar el promedio de llamadas de cada media hora en las 124 jornadas de ajuste, común a todos los días de la semana. Multiplicar por 100 % en el escenario central y por 95 % o 105 % para estudiar la sensibilidad. Redondear al entero más próximo, con los empates hacia arriba. El refuerzo permite atender hasta 60 llamadas adicionales por media hora durante dos bloques consecutivos. Las plazas sin usar se pierden.
- **Cola.** Iniciar cada jornada con cero pendientes. Al final de cada bloque, conservar el exceso de la cola anterior más las nuevas entradas sobre la capacidad disponible, con mínimo cero. El ejercicio termina a las 21:00. No se simulan abandonos, nuevas llamadas de un mismo cliente ni traslados al día siguiente.
- **Decisión.** Para cada previsión, comparar el inicio con mayor volumen previsto en dos bloques y el que minimiza la suma de pendientes previstos en los 28 cierres. En caso de empate, priorizar el mayor volumen en la franja y después el primer inicio. Mostrar también el escenario sin refuerzo.
- **Comparación principal.** Con la misma previsión ridge y la misma hora de apoyo, comparar la media de llamadas pendientes en los 1.120 cierres al elegir por volumen o por cola. Informar de las jornadas con mejora, empate y empeoramiento, además de la cola media a las 21:00. Contrastar con ambas decisiones tomadas a partir del perfil semanal.
- **Límite.** Esta métrica mide la cola que resulta del supuesto de capacidad. No identifica tiempos reales de espera, plantilla necesaria, ahorros ni llamadas únicas recuperadas.
