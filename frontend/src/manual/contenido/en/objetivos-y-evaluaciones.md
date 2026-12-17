---
titulo: Org chart, objectives and reviews
resumen: Who reports to whom, what the team wants to achieve and how each person's work is evaluated.
---
## Before you start

The org chart and objectives are open to management, project managers and HR. Reviews are open to all staff: each person sees their own. Inside, not everyone can do the same things:

| Task | Who |
|---|---|
| Change someone's job title or manager | Management |
| Create and edit objectives | Management, project managers and HR |
| Create review cycles and 360° campaigns | Management and HR |
| Fill in a review | The person it has been assigned to |

## Knowing who approves whom

1. Open [{{nav.org_chart}}](app:/org-chart). The {{pagina_orgc.arbol_jerarquico}} shows who each person reports to.
2. Open {{pagina_orgc.cadenas_de_aprobacion}} and look for Luis Vega.

You can see their {{pagina_orgc.aprobador_directo}} and who the request goes to if they do not reply in time. It applies to expenses, absences and timesheets.

### Changing the manager

1. As management, press {{pagina_orgc.editar}} next to the person.
2. Change {{pagina_orgc.reporta_a_aprobador_directo}} and, if needed, the job title or department.
3. Press {{orgchart.guardar_posicion}}. The person is placed under their new manager.

## Setting an objective and measuring it

An objective says what you want to achieve; its key results (KRs) say how you will know you have achieved it.

1. Open [{{nav.okrs}}](app:/okrs) and press {{okrs.new_objective}}.
2. Enter the {{okrs.titulo}}: “Get clients to renew”. Choose the {{pagina_okr.responsable}}, the {{okrs.periodo}} and the year.
3. Press {{pagina_okr.crear_objetivo}}.
4. On the objective, press {{okrs.add_kr}}. Describe the result, choose the {{pagina_okr.tipo}}, enter the {{pagina_okr.meta}} and press {{okrs.add_kr}} again.

![Objectives with their key results](captura:objetivos-y-evaluaciones-okr)

### Recording progress

1. On the key result, press {{pagina_okr.actualizar}}.
2. Enter today's value and a note about what has changed.
3. Press {{pagina_okr.guardar}}. The objective's progress is recalculated automatically.

Only the owner of the result or of the objective, management and project managers can do this.

If the target was set wrongly, press {{pagina_okr.editar_kr}} and correct it: there is no need to delete the result.

## Filling in a review assigned to you

1. Open [{{nav.performance_reviews}}](app:/performance-reviews) and the {{pagina_perf.mis_evaluaciones}} tab.
2. Press {{performancereviews.rellenar_evaluacion}} on the person's card.
3. Answer the questions. If you do not finish, press {{pagina_perf.guardar_borrador}} and carry on another day.
4. Once all the required ones are answered, press {{performancereviews.enviar_evaluacion}}. The card disappears from your pending list.

## Seeing how you have been evaluated

1. Open [{{nav.performance_reviews}}](app:/performance-reviews) and the {{pagina_perf.ciclos}} tab.
2. Expand the cycle. You will see your manager's score and your own.
3. Those from your peers and your team are anonymous: open the cycle's 360° campaign to see the grouped result.

In {{pagina_perf.mis_evaluaciones}}, {{performancereviews.ver_evolucion}} compares your results from one cycle to the next.

## Organizing a review cycle

**Done by HR.**

1. In {{pagina_perf.ciclos}}, press {{performancereviews.nuevo_ciclo}}.
2. Give it a name and dates, and choose the question template: the default one, one from another cycle or a blank one.
3. Press {{pagina_perf.crear_ciclo}} and expand it to go over the questions. Now is the time: once it is activated they can no longer be changed.
4. Press {{pagina_perf.activar}}.
5. Press {{pagina_perf.asignar}}, choose the person being evaluated, the type (self-review, peer, manager or upward) and who evaluates them.
6. When everything has been submitted, press {{pagina_perf.cerrar_ciclo}}.

![Review cycles](captura:objetivos-y-evaluaciones-ciclos)

> [!importante] When the cycle is closed, anything not yet submitted can no longer be filled in. Before that, use {{pagina_perf.disparar_recordatorios_ahora}} in the {{pagina_perf.panel_hr}}.

### Opinions from several people (360°)

1. Expand an active cycle and press {{performancereviews.nueva_campana}}.
2. Choose the person and tick who gives an opinion: themselves, their manager, their peers and their team.
3. Press {{performancereviews.crear_campana_360}}. Each person receives their review.

If a group has fewer responses than the {{performancereviews.umbral_de_anonimizacion}}, its comments are not shown, so that nobody is singled out.

With {{pagina_perf.editar_ciclo}} you change the name and the dates. A 360° review is finished with {{pagina_perf.cerrar_campana}}: from then on it accepts no more answers.

## Making your development plan

1. In {{pagina_perf.mi_plan}}, press {{performancereviews.nuevo_plan}}.
2. Enter the title, the {{pagina_perf.fecha_objetivo}} and the first objectives, and press {{pagina_perf.crear_plan}}.
3. Open the plan as you make progress and change the status of each objective.

If your plan changes, press {{pagina_perf.editar_plan}}. You can also correct the text of each goal.

## If something goes wrong

| What you see | What to do |
|---|---|
| You do not see the buttons to create or close cycles | Only management and HR use them |
| {{orgchart.sin_aprobador_configurado}} | That person has no manager: their requests will be left waiting. Ask management to assign one |
| You cannot choose an evaluator for a type | The manager, the team or the direct reports are missing in the org chart |
| You cannot save a KR's progress | You are not its owner: ask the person shown on the card |
