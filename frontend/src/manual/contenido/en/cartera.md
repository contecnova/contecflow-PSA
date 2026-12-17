---
titulo: Portfolio and project proposals
resumen: See the company at a glance, group projects and decide which ideas become projects.
---
## Before you start

- The [Executive Dashboard](app:/executive) and the [Project portfolio](app:/portfolio) are seen by management and project managers.
- Anyone on internal staff can propose a project. Deciding and converting: management and project managers.

## Seeing the company at a glance

The [Executive Dashboard](app:/executive) answers three questions:

| Question | Where to look |
|---|---|
| How much are we spending and working this month? | {{bi.kpi_coste}} and {{bi.kpi_horas}} |
| Are we making money and what is coming? | {{bi.kpi_margen}} and {{bi.kpi_pipeline}} |
| Which projects need attention? | {{bi.kpi_proyectos}} and the {{bi.estado_de_proyectos}} table. Press a project's name to see its analysis |

In the table, compare {{bi.col_presupuesto}} with {{bi.col_avance}}. A project that has used 80% of the money and 40% of the work is going badly, whatever its status says.

{{narrativecard.resumen_ejecutivo_ia}} tells it in a few sentences. It is written by artificial intelligence: check the figures before quoting them.

![The executive dashboard](captura:cartera-panel)

## Grouping projects into a portfolio

Ana runs three Acme Industries projects and wants to see them together.

1. Open [Project portfolio](app:/portfolio) and press {{portfolio.new_portfolio}}.
2. Type the name: "Acme Industries 2027".
3. Choose the {{portfolio_ui.estado}} and, if you know them, the total budget and dates.
4. Press {{portfolio_ui.crear_cartera}}.
5. On its card, press {{portfolio_ui.ver_panel}}.
6. Press {{portfolio.anadir_proyecto}}, search for a project and choose it. Repeat with the other two.

The dashboard adds up the budget and the amount spent, counts the {{portfolio_ui.rag_red}} projects and shows the {{portfolio.hitos_proximos}}. Removing a project from the portfolio does nothing to the project.

## Proposing a new project

Sara has an idea: an internal training portal.

1. Open [Portfolio intake](app:/portfolio/intake) and press {{cartera.nueva_propuesta}}.
2. Type the {{cartera.campo_titulo}} and the {{cartera.campo_descripcion}}: what problem it solves and for whom.
3. Enter the {{cartera.campo_presupuesto}}, the {{cartera.campo_horas}}, the {{cartera.campo_inicio}} and the {{cartera.campo_fin}}.
4. With {{cartera.anadir_rol}}, say which profiles are needed and how many hours.
5. Score each criterion from 0 to 10. Watch the ones that say "{{cartera.inverso}}", such as risk: there, a high number subtracts.
6. Press {{cartera.guardar}}. It stays as {{cartera.estado_draft}}.
7. When it is ready, press {{cartera.enviar_a_fase}}.

The proposal moves to {{cartera.estado_in_review}} and reaches whoever decides. The score is worked out automatically, according to the weight the company gives each criterion.

Press the title to read all of it. You can edit it while it is a draft or after it has been rejected.

## Deciding on a proposal

**Ana or management does this**, never the person who proposed it.

1. Press the proposal's title. A comparison opens between the hours each profile asks for and the hours the team has free. The {{cartera.col_hueco}} column tells you what is missing.
2. If it says {{cartera.en_bandeja}}, decide it in [Approvals](app:/approvals).
3. If not, press {{cartera.aprobar_fase}} or {{cartera.rechazar}}. When rejecting, write the reason: the proposer can correct it and submit it again.
4. Once all the gates are passed, press {{cartera.convertir}}.

{{cartera.ver_proyecto}} appears in the row: the project now exists, with the proposal's name and budget. Continue in [Projects](manual:proyectos).

The criteria, their weights and the gates are changed in [Settings](manual:admin-proyectos).

When converting it you can change the {{cartera.nombre_del_proyecto}} and choose the {{cartera.jefe_de_proyecto}}.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{bi.no_hay_datos_para_el_periodo_seleccionado}} | There are no projects or hours to calculate from yet |
| {{portfolio.no_projects}} | Add projects to the portfolio to see their figures |
| You can't approve your own proposal | That is on purpose: someone else decides it |
| It won't let you submit the proposal | Read the message. Usually it doesn't reach the gate's minimum score |
| {{cartera.sin_roles}} | Edit the proposal and add the profiles so it can be compared with capacity |
