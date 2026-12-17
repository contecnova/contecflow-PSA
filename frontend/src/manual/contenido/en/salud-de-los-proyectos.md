---
titulo: Monitoring project health
resumen: Spot projects that are going over cost or schedule in time, and understand what each chart means.
---
## Before you start

These screens are seen by management and project managers. [Alerts](app:/alerts) are also seen by HR.

The numbers come from day-to-day work. If nobody logs hours or moves tasks, the project will look healthy without being so. Also check that it has a budget and dates.

| You ask yourself | Go to |
|---|---|
| Are we going to overspend or run late? | [EVM — Earned Value](app:/evm) |
| Which project might go wrong? | [Project risk](app:/risk-scores) |
| At what pace is the team working? | [Burnup & Velocity](app:/sprint-charts) |
| Where do tasks get stuck? | [Cumulative flow](app:/cumulative-flow) |
| What will happen in the coming months? | [Predictions](app:/predictions) |
| What do I need to deal with today? | [Alerts](app:/alerts) |

## Knowing whether a project is on track for money and schedule

Earned value compares the work finished with what it has cost and with what should be done by now.

1. Open [EVM — Earned Value](app:/evm). There is one row per active project.
2. Look at two columns:
   - **CPI**, the money. Below 1, every euro spent yields less than a euro of work.
   - **SPI**, the schedule. Below 1, you are behind.
3. Press the project to see the detail. Compare {{pagina_evm.avance_real}} with {{pagina_evm.tiempo_transcurrido}}.
4. In {{evm.prevision_final}}, see how much it will cost if everything stays the same.

Example: a €10,000 project with a CPI of 0.80 will end up costing about €12,500.

![The earned value of active projects](captura:salud-de-los-proyectos-evm)

> [!consejo] Look at the trend, not a single day. A newly started project can give odd values for weeks.

The figures at the top keep only the projects that are going badly in the list. From the detail you open the project itself.

## Finding the projects with the most risk

1. Open [Project risk](app:/risk-scores), {{risk_scores_page.tab_senales}} tab.
2. Filter by the highest level.
3. Press a project. You see where it comes from: {{riskscores.riesgo_de_cronograma}}, {{riskscores.riesgo_de_presupuesto}}, {{riskscores.riesgo_de_alcance}} or {{riskscores.riesgo_de_recursos}}, with a recommendation.

{{risk_scores_page.recalcular_todo}} brings the figures up to date. The {{risk_scores_page.tab_ml}} tab learns from your closed projects: first you have to press {{risk_scores_page.entrenar_ahora}}, and with few closed projects it will tell you it can't.

## Seeing the team's pace

1. Open [Burnup & Velocity](app:/sprint-charts) and choose the {{sprint_charts_page.proyecto}}.
2. {{sprintcharts.velocity_ultimos_sprints}} tells you how much the team finishes in each sprint. Use it to avoid committing to more in the next one.
3. Choose a sprint to see its progress. If the {{sprint_charts_page.scope_total_serie}} line goes up, work was added midway.

## Finding the bottleneck

1. Open [Cumulative flow](app:/cumulative-flow) and choose the project and the {{cumulative_flow.period}}.
2. Look for the band that widens: it is the status where tasks pile up. If it is review, there aren't enough people reviewing.

If you see {{cumulative_flow.no_history}}, press {{cumulative_flow.snapshot_today}}. Each snapshot adds one day to the chart.

## Dealing with alerts

1. Open [Alerts](app:/alerts). Start with the {{alerts.severity_critical}} ones.
2. Press {{alerts.view_source}} to go to the project or task.
3. Fix the cause and press {{alerts.resolve}}. If you only want to stop seeing it as new, press {{alerts.mark_as_read}}.

### Creating your own alert

1. Open the {{alerts.tab_smart}} tab.
2. Type the {{smartalerts.nombre_de_la_regla}} and choose {{smartalerts.metrica}}, {{smartalerts.condicion}} and {{smartalerts.severidad}}. If the condition is going over a figure, type it in {{smartalerts.umbral}}.
3. Press {{smartalerts.crear}}. {{smartalerts.evaluar_ahora}} checks it right away.

If you have none, {{smartalerts.cargar_por_defecto}} sets up the usual ones. The limits of the operational alerts, such as extra hours or budget, are changed in [Settings](manual:admin-sistema).

To see what has already been fixed, choose {{alerts.resueltas}}. If an alert of yours goes off too often, press {{common.edit}} and change the limit. The metric and the condition cannot be changed: for that, create another one.

## Looking ahead

In [Predictions](app:/predictions):

- {{prediccion_bi.prevision_titulo}}: choose the {{prediccion_bi.metrica}} and the {{prediccion_bi.periodos}} and press {{prediccion_bi.calcular}}. Note the distance between {{prediccion_bi.serie_minimo}} and {{prediccion_bi.serie_maximo}}: the bigger it is, the less certain the forecast.
- {{prediccion_bi.anomalias_titulo}}: looks for odd values, such as a month with double the cost.
- {{prediccion_bi.abandono_titulo}}: choose a client and look at the {{prediccion_bi.factores}}.

## A project's analytical detail

It shows {{bi.current_margin}}, {{bi.revenues}} and {{bi.cost}}, the hours per week and those of each member. Choose a person to see their trend against the team average. {{bi.csv_members}}, {{bi.csv_trend}} and {{bi.dashboard_pdf}} take it to a file.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{evm.sin_proyectos_activos_con_datos_suficientes}} | Set a budget and dates on the projects and log hours |
| {{sprintcharts.sin_datos_de_velocidad}} | No sprint has been completed yet |
| {{riskscores.sin_datos_de_riesgo}} | Press {{risk_scores_page.recalcular_todo}} |
| {{alerts.no_alerts}} | There is nothing to deal with |
