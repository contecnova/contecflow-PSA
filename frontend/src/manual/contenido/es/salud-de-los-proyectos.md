---
titulo: Vigilar la salud de los proyectos
resumen: Detecta a tiempo los proyectos que se pasan de coste o de plazo, y entiende qué significa cada gráfico.
---
## Antes de empezar

Estas pantallas las ven dirección y jefes de proyecto. Las [Alertas](app:/alerts), también RR. HH.

Los números salen del trabajo de cada día. Si nadie registra horas ni mueve tareas, el proyecto parecerá sano sin estarlo. Comprueba también que tiene presupuesto y fechas.

| Te preguntas | Ve a |
|---|---|
| ¿Vamos a pasarnos de dinero o de plazo? | [Valor ganado](app:/evm) |
| ¿Qué proyecto puede torcerse? | [Riesgo del proyecto](app:/risk-scores) |
| ¿A qué ritmo trabaja el equipo? | [Burnup y velocidad](app:/sprint-charts) |
| ¿Dónde se atascan las tareas? | [Flujo acumulado](app:/cumulative-flow) |
| ¿Qué pasará los próximos meses? | [Predicciones](app:/predictions) |
| ¿Qué tengo que atender hoy? | [Alertas](app:/alerts) |

## Saber si un proyecto va bien de dinero y de plazo

El valor ganado compara el trabajo terminado con lo que ha costado y con lo que debería estar hecho.

1. Abre [Valor ganado](app:/evm). Sale una fila por proyecto activo.
2. Mira dos columnas:
   - **CPI**, el dinero. Por debajo de 1, cada euro gastado rinde menos de un euro de trabajo.
   - **SPI**, el plazo. Por debajo de 1, vais retrasados.
3. Pulsa el proyecto para ver el detalle. Compara {{pagina_evm.avance_real}} con {{pagina_evm.tiempo_transcurrido}}.
4. En {{evm.prevision_final}} mira cuánto costará si todo sigue igual.

Ejemplo: un proyecto de 10.000 € con CPI 0,80 acabará costando unos 12.500 €.

![El valor ganado de los proyectos activos](captura:salud-de-los-proyectos-evm)

> [!consejo] Mira la tendencia, no un día suelto. Un proyecto recién empezado puede dar valores raros durante semanas.

Las cifras de arriba dejan en la lista solo los proyectos que van mal. Desde el detalle abres la ficha del proyecto.

## Encontrar los proyectos con más riesgo

1. Abre [Riesgo del proyecto](app:/risk-scores), pestaña {{risk_scores_page.tab_senales}}.
2. Filtra por el nivel más alto.
3. Pulsa un proyecto. Ves de dónde viene: {{riskscores.riesgo_de_cronograma}}, {{riskscores.riesgo_de_presupuesto}}, {{riskscores.riesgo_de_alcance}} o {{riskscores.riesgo_de_recursos}}, con una recomendación.

{{risk_scores_page.recalcular_todo}} pone las cifras al día. La pestaña {{risk_scores_page.tab_ml}} aprende de vuestros proyectos cerrados: antes hay que pulsar {{risk_scores_page.entrenar_ahora}}, y con pocos proyectos cerrados te dirá que no puede.

## Ver el ritmo del equipo

1. Abre [Burnup y velocidad](app:/sprint-charts) y elige el {{sprint_charts_page.proyecto}}.
2. {{sprintcharts.velocity_ultimos_sprints}} dice cuánto termina el equipo en cada sprint. Úsalo para no comprometer más en el siguiente.
3. Elige un sprint para ver su progreso. Si la línea {{sprint_charts_page.scope_total_serie}} sube, se ha añadido trabajo a medio camino.

## Encontrar el atasco

1. Abre [Flujo acumulado](app:/cumulative-flow) y elige el proyecto y el {{cumulative_flow.period}}.
2. Busca la franja que se ensancha: es el estado donde se acumulan las tareas. Si es el de revisión, falta gente revisando.

Si sale {{cumulative_flow.no_history}}, pulsa {{cumulative_flow.snapshot_today}}. Cada captura añade un día al gráfico.

## Atender las alertas

1. Abre [Alertas](app:/alerts). Empieza por las de nivel {{alerts.severity_critical}}.
2. Pulsa {{alerts.view_source}} para ir al proyecto o a la tarea.
3. Arregla la causa y pulsa {{alerts.resolve}}. Si solo quieres dejar de verla como nueva, pulsa {{alerts.mark_as_read}}.

### Crear tu propia alerta

1. Abre la pestaña {{alerts.tab_smart}}.
2. Escribe el {{smartalerts.nombre_de_la_regla}} y elige {{smartalerts.metrica}}, {{smartalerts.condicion}} y {{smartalerts.severidad}}. Si la condición es pasar de una cifra, escríbela en {{smartalerts.umbral}}.
3. Pulsa {{smartalerts.crear}}. {{smartalerts.evaluar_ahora}} la comprueba al momento.

Si no tienes ninguna, {{smartalerts.cargar_por_defecto}} pone las habituales. Los límites de las alertas operativas, como las horas de más o el presupuesto, se cambian en [Ajustes](manual:admin-sistema).

Para ver lo que ya se arregló, elige {{alerts.resueltas}}. Si una alerta tuya salta demasiado, pulsa {{common.edit}} y cambia el límite. La métrica y la condición no se cambian: para eso, crea otra.

## Mirar hacia delante

En [Predicciones](app:/predictions):

- {{prediccion_bi.prevision_titulo}}: elige la {{prediccion_bi.metrica}} y los {{prediccion_bi.periodos}} y pulsa {{prediccion_bi.calcular}}. Fíjate en la distancia entre {{prediccion_bi.serie_minimo}} y {{prediccion_bi.serie_maximo}}: cuanto mayor, menos segura es.
- {{prediccion_bi.anomalias_titulo}}: busca valores raros, como un mes con el doble de coste.
- {{prediccion_bi.abandono_titulo}}: elige un cliente y mira los {{prediccion_bi.factores}}.

## El detalle analítico de un proyecto

Enseña {{bi.current_margin}}, {{bi.revenues}} y {{bi.cost}}, las horas por semana y las de cada miembro. Elige una persona para ver su tendencia frente a la media del equipo. {{bi.csv_members}}, {{bi.csv_trend}} y {{bi.dashboard_pdf}} se lo llevan a un fichero.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{evm.sin_proyectos_activos_con_datos_suficientes}} | Pon presupuesto y fechas a los proyectos y registra horas |
| {{sprintcharts.sin_datos_de_velocidad}} | Todavía no hay ningún sprint completado |
| {{riskscores.sin_datos_de_riesgo}} | Pulsa {{risk_scores_page.recalcular_todo}} |
| {{alerts.no_alerts}} | No hay nada que atender |
