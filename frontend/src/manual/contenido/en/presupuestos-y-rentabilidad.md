---
titulo: Budgets and profitability
resumen: Plan what you will spend, compare it with the actuals and find out which projects make money.
---
## Before you start

Used by management and project managers. Costs come from logged hours and expenses: if people do not record them, the margin looks better than it is.

| You want to know | Open |
|---|---|
| How the company is doing this period | [{{nav.finance_dashboard}}](app:/finance-dashboard) |
| How much each project earns | [{{nav.profitability}}](app:/profitability) |
| Whether the plan is being met | [{{nav.budgets}}](app:/budgets) |
| How much revenue belongs to each month | [{{nav.revenue}}](app:/revenue) |
| Whether the team can take on another project | [{{nav.scenarios}}](app:/scenarios) |

## Seeing which projects make money

1. Open [{{nav.profitability}}](app:/profitability) and leave {{rentabilidad_ui.proyectos_activos}} selected.
2. Look for the ones marked {{rentabilidad_ui.riesgo_alto}} and press {{rentabilidad_ui.detalle}}.
3. Compare {{rentabilidad_ui.ingresos}} and {{rentabilidad_ui.coste}}. Below, {{profitability.por_persona}} tells you where the hours went.
4. Look at {{rentabilidad_ui.margen_final}}: it is the margin the project will end with if it carries on as it is.

![Project profitability](captura:presupuestos-y-rentabilidad-margen)

The revenue depends on how the project is charged:

| How it is charged | What revenue counts |
|---|---|
| By the hour | The billable hours at their rate |
| Fixed price | The contract amount according to the progress of the tasks. If it is completed, all of it |
| Monthly retainer | Each month's fee, whether or not it has been invoiced |

> [!consejo] In fixed-price projects, keep the tasks up to date: if progress lags behind, they will seem to be losing money.

To find the least profitable client, choose {{rentabilidad_ui.evo_por_cliente}} in {{rentabilidad_ui.evo_desglose}}.

The name of each project is a link to its details. In the [{{nav.finance_dashboard}}](app:/finance-dashboard), the bars take you to the client or to the opportunities.

## Drawing up a budget

Example: the budget for a project for Acme Industries.

1. Open [{{nav.budgets}}](app:/budgets) and press {{pres.nuevo}}.
2. In {{pres.ambito}}, choose {{pres.ambito_proyecto}} and then the project. If it does not exist yet, choose {{pres.ambito_proyecto_previsto}}.
3. Give it a name and dates, and press {{pres.crear}}.
4. In {{pres.tab_partidas}}, add each cost and each income: say how it is calculated, enter the amount and press {{pres.anadir}}. The total updates by itself.
5. Press {{pres.enviar}}.

![Budgets for the fiscal year](captura:presupuestos-y-rentabilidad-presupuestos)

So as not to start from scratch, in {{pres.empezar_de}} you can start from a template or copy another budget with a percentage adjustment.

### Approving it

The approver opens the budget and presses {{pres.aprobar}}. To reject it, they must enter the reason. Once approved it is frozen: if it has to be changed, press {{pres.nueva_version}}.

### Tracking it

1. Open the approved budget and go to {{pres.tab_seguimiento}}: it compares the plan with the actuals month by month.
2. In {{pres.tab_control}} you also see what is committed, which is what has been ordered and not yet invoiced.
3. To move money between lines, request a transfer in {{pres.tab_pedidos}}.

The {{pres.tab_cuadro}} brings them all together: in red, those that have already overspent or are on their way to doing so.

### Correcting it

While it is a draft or rejected, {{presup88.editar_cabecera}} changes its name, dates and notes. Budget templates and campaigns can be opened and edited too, without affecting budgets already created.

## Testing what would happen with another project

1. Open [{{nav.scenarios}}](app:/scenarios) and press {{scenarios.nuevo_escenario}}.
2. Give it a name and choose the weeks you want to simulate.
3. Add the project you would like to take on, with its hours and dates, and press {{scenarios.anadir_proyecto}}.
4. Press {{scenarios.crear_escenario}}, open it and press {{scenarios.calcular}}.

It tells you whether it is {{scenarios.viable}} and which weeks become overloaded. It changes nothing in the real projects.

To change the simulation, press {{common.edit}}: you can add or remove projects. Saving deletes the result, and you have to calculate it again.

## Spreading revenue across months

It is for whoever keeps the accounts: it recognises each item of revenue in the month it is earned, not the month it is collected.

1. Open [{{nav.revenue}}](app:/revenue) and choose the {{revenue_page.ejercicio}}.
2. Check that each project has its contract in {{revenue_page.tab_contratos}}. Sales converted into projects create it automatically.
3. Press {{revenue_page.ejecutar_reconocimiento}} and review the {{revenue_page.tab_entradas}}.
4. When the month is right, press {{revenue.cerrar_periodo}}.

> [!ojo] A closed month is not touched. To correct it you have to request reopening, and someone else approves it.

Revenue contracts can be opened and corrected. When you deliver what you promised in one, mark {{ingresos88.obligacion_cumplida}}; if you do not enter a date, today's is used.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{profitability.sin_detalle_por_persona}} | Nobody has logged hours on the project |
| {{pagina_findash.margen_real_incompleto}} | Costs are missing for some people: management completes them |
| Hours you have just logged are missing from the actuals | Open the screen again in a minute |
| Next to the filters it says “Calculated on … (… ago)” | The figures come from a summary that is rebuilt every few minutes: later changes are not in it yet. Open the screen again later |
| You cannot change an approved budget | Create a new version |
| {{revenue_page.sin_mes_terminado}} | Wait for the month to end or choose another fiscal year |
| {{pres.sin_areas}} | Management has to create the areas first |
