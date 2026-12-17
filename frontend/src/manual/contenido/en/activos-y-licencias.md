---
titulo: Assets and licences
resumen: Keep track of the equipment and licences the company buys, who they are given to and when they renew.
---
## Before you start

The inventory is run by management and project managers. HR also handles people joining and leaving; team leads can follow returns and kits.

If what you are looking for is what is assigned to you, it is in [Your equipment and licences](manual:mis-equipos).

## Recording what is bought

1. Open [{{nav.alm}}](app:/alm).
2. For a piece of equipment, go to {{alm.tab_assets}} and press {{alm.action_add_asset}}. Enter the name, the {{alm.assets_label_serial}}, the {{alm.assets_label_tag}}, the price and the {{alm.assets_label_warranty_end}}.
3. For a program, go to {{alm.tab_licenses}} and press {{alm.action_register_license}}. Enter the product, the seats bought, the {{alm.contracts_label_annual_cost}} and the {{alm.licenses_label_expiry_date}}.
4. Save it. It can now be assigned.

![Licences and assets](captura:activos-y-licencias-resumen)

Vendors and contracts are recorded the same way, in {{alm.tab_vendors}} and {{alm.tab_contracts}}. Always enter the renewal date: the alerts come from it.

Press any of them to open its details. The contract shows its licences and its document; the supplier, everything you buy from them, with their phone and email. From there you correct it with {{common.edit}}.

## Handing over equipment or a licence

Example: a laptop for Luis Vega.

1. Press the equipment to open its record and press {{alm.action_assign}}. If it has to be returned, press {{alm.action_lend}} and enter the date.
2. Choose Luis and enter the {{alm.reason}}.
3. Tick {{alm.delivery_act}} so that he signs that he has received it.
4. Confirm. The equipment changes to {{alm.asset_status_in_use}} and Luis sees it among his own.

Licences are assigned the same way, from their row in the list. You cannot hand out more seats than were bought.

### When it comes back or breaks

From the equipment's record:

| What happens | What to press |
|---|---|
| It is returned | {{alm.action_return}}. Note the condition it arrives in |
| It goes to the repair shop | {{alm.action_repair_sent}} and, when it comes back, {{alm.action_repair_done}} |
| It is no longer usable | {{alm.action_retired}} |
| It cannot be found | {{alm.action_lost}} or {{alm.action_stolen}} |

In {{alm.group_tab_holders}} you have it all together: assignments, loans, delivery records awaiting signature and what each person has had.

## Spending just enough

1. In {{alm.tab_usage}}, see which licences are unused or underused.
2. In {{alm.tab_renewals}}, press {{alm.decision_take}} before the notice period ends: keep, reduce or cancel. To cancel you have to give the reason.
3. In {{alm.tab_reconciliation}}, press {{alm.invoice_new}} and compare what you are charged with what the contract says. If it does not match and that is correct, someone else presses {{alm.invoice_accept}}.

## Preparing welcome kits

A kit is the list of what someone receives when they arrive: for example, a laptop, email and design tools.

1. Open [{{nav.alm_onboarding_offboarding}}](app:/alm/altas-y-bajas), go to {{almint.tab_kits}} and press {{almint.nuevo_kit}}. Management and HR create them.
2. Give it a name, add items with {{almint.anadir_licencia}} and {{almint.anadir_equipo}}, and save it.
3. When someone it applies to joins, their kit will appear in {{almint.tab_propuestas}}. Remove what they do not need and press {{almint.confirmar_kit}}.

The equipment, the person, the ticket and the purchase in each row open when you press them.

## Offboarding someone who is leaving

1. In {{almint.tab_bajas}}, press {{almint.programar_baja}}.
2. Choose the person and the {{almint.col_fecha_baja}}, and press {{almint.programar_baja}} again. On that day their account is deactivated, their licences are released and they are asked for their equipment.
3. When they hand in each item, go to {{almint.tab_devoluciones}} and press {{almint.registrar_recepcion}}. If they are not going to return it, press {{almint.dar_por_perdido}} and enter the reason.

![Scheduled offboardings and returns](captura:activos-y-licencias-bajas)

> [!ojo] If they change their plans, cancel the offboarding before the date. After that it is no longer possible.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{alm.err_sin_asientos}} | Free up a seat that is not being used or extend the licence |
| {{alm.err_prestamo_sin_devolucion}} | Enter the date, or assign it instead of lending it |
| {{alm.assign_pending_approval}} | Someone has to approve the handover: wait for their reply |
| {{almint.confirmada_con_pendientes}} | The person is no longer joining, but something is still to be collected: look in the returns |
| You cannot accept a difference on an invoice | You recorded it: it is up to someone else |
