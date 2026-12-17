---
titulo: Setting up finance
resumen: Rates, each person's cost, currencies, month close, supplier contracts and allocation between internal units.
---
## Before you start

| Section | Who |
|---|---|
| Rates and suppliers | Management and project managers |
| People's cost | Management and HR. Nobody else sees it |
| Period close | Management, project managers and HR; reopening is approved by management |
| Currencies and internal clients | Management |

Profitability comes from two numbers: what you charge per hour (rate) and what it costs you (cost). If one is missing, the margin won't be true.

## {{ajustes.s_rates}}: what you charge

1. Open [{{ajustes.s_rates}}](app:/settings/rates) and press {{ratecards.nueva_tabla_de_tarifas}}.
2. Type the name, "Tarifas 2027" (Rates 2027), and under {{tarifas_ui.aplicar_a}} choose whether it goes by profile, department or client.
3. Tick {{ratecards.tabla_por_defecto_se_usa_cuando_no}} if it is the general one. Press {{tarifas_ui.crear_tabla}}.
4. Open it and press {{ratecards.nueva_tarifa}}: profile "Consultor" (Consultant), selling price 80, internal cost 45, and from when it applies.
5. Press {{tarifas_ui.anadir}}. The margin of that rate is shown.

Hours from that date are valued with it. To raise prices in January, {{ratecards.duplicar_con_escalado}} creates a copy with the percentage you say; don't change the old one, because it explains what has already been invoiced.

![The rate cards](captura:admin-finanzas-tarifas)

To change the name or what it applies to, press {{tarifas_ui.editar_tabla}}. If a client or a project has a special price, add it with {{tarifas_ui.nueva_excepcion}}: it takes precedence over the table.

## {{ajustes.s_user_costs}}: what it costs you

1. Open [{{ajustes.s_user_costs}}](app:/settings/user-costs). If there are no countries, press {{usercosts.cargar_predefinidos}}.
2. Find the person. If it says {{usercosts.falta}}, they have no cost.
3. Press {{usercosts.nueva_version}} and choose the {{usercosts.pais_region}}: taxes and yearly hours are filled in.
4. Type the {{usercosts.salario_bruto_anual}} and the date from which it applies.
5. Check the {{usercosts.coste_por_hora}} and press {{usercosts.guardar_version}}.

When there is a pay rise, create another version: past months keep their cost. {{usercosts.override_pais}} is for when your percentages aren't the built-in ones.

> [!importante] This is salary data. Every change is recorded with who made it.

If you made a mistake in a version, edit it or use {{usercosts.borrar_version}}. When you delete it, the previous one covers its dates.

## {{ajustes.s_divisas}}: invoicing in another currency

The application uses the European Central Bank's official rates, each amount with the rate of its date.

1. Open [{{ajustes.s_divisas}}](app:/settings/divisas).
2. Press {{divisas.actualizar_ahora}} to bring in today's.
3. If you are going to load old invoices, enter the date in {{divisas.cargar_desde}} and press {{divisas.cargar_historico}}.

In the table below you look up a currency's rate on a given day. If the data gets old, a warning appears.

The ones you entered by hand are corrected and deleted in the [{{nav.finance_dashboard}}](app:/finance-dashboard). The official ones cannot be deleted.

## {{ajustes.s_cierre_de_periodos}}: so nobody changes the past

When you have handed in November's accounts, close it.

1. Open [{{ajustes.s_cierre_de_periodos}}](app:/settings/cierre-de-periodos).
2. Under {{cierre.cerrar_titulo}}, choose the month and what you are closing: hours, expenses, invoices or revenue.
3. Press {{cierre.cerrar}}.

It appears under {{cierre.cerrados}}. From then on nobody can add, change or delete anything in that month; for an invoice, only the payment can be noted.

### Reopening a month

1. Press {{cierre.pedir_reapertura}} and explain the {{cierre.motivo}}.
2. Someone in management, other than the requester, presses {{cierre.aprobar}}.
3. Correct what is needed and close the month again.

## {{ajustes.s_proveedores}}: faster contracts

In [{{ajustes.s_proveedores}}](app:/settings/proveedores):

- {{proveedores.plantillas}}: press {{proveedores.nueva_plantilla}} and set the minimums, the caps and the price lines. When a contract is created, they are copied.
- Service types and billing units: what appears in the dropdowns. Add "Per device" if a supplier charges you that way.
- {{proveedores.umbrales}}: how much difference you accept between what was agreed and what was invoiced, and how many days ahead it warns of an expiring document. Management changes them.

Existing contracts don't change. How they are used: [Suppliers](manual:proveedores).

## {{ajustes.s_clientes_internos}}: sharing common costs

Example: email costs €2,000 a month and three departments use it.

1. Open [{{ajustes.s_clientes_internos}}](app:/settings/clientes-internos) and create a shared service.
2. Type the name and the {{internos.importe_mensual}}.
3. Choose the {{internos.criterio}}: {{internos.criterio_usuarios}} splits according to each unit's people; {{internos.criterio_fijo}} lets you type it, and it has to add up to 100.
4. Press {{common.save}} and then {{internos.vista_previa}} to see how much falls to each one.

The month's charges will include it. More in [Internal clients](manual:clientes-internos). The accounting ledger account on this screen is only needed if you pass the charges to your accounting program.

## {{ajustes.s_propuestas}}: the text of your offers

Used by management and project managers.

1. Open [{{ajustes.s_propuestas}}](app:/settings/propuestas) and press {{oportunidad88.nueva_plantilla}}.
2. Give it a name, "Maintenance offer", and write the {{oportunidad88.texto}}.
3. Below are the details that fill in on their own, such as the client or the amount. Copy them where you want them to appear.
4. Press {{common.save}}.

You choose it in the details of each opportunity. Changing it does not affect proposals already generated.

## If something doesn't work

| What you see | What to do |
|---|---|
| A project's margin is sky-high | There are people with no cost: look for {{usercosts.falta}} |
| The price of some hours isn't what you expected | Check which table applies: the client's overrides the general one. Check the dates too |
| Someone can't log hours for a month | It is closed. Ask to reopen it if it is really needed |
| You can't approve your own reopening | Someone else has to do it |
| {{divisas.aviso_sin_tipos}} | Press {{divisas.cargar_historico}}. An internet connection is needed |
