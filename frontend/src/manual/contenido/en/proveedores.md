---
titulo: Suppliers and subcontractors
resumen: Add the people who work for you from outside and keep track of their contracts, hours and invoices.
---
## Before you start

Suppliers are managed by management and project managers. Team leads and HR can view them.

What you can do with a supplier depends on how they work with you:

| Mode | What it means |
|---|---|
| {{proveedores.modo_staff_augmentation}} | Their people work inside your team |
| {{proveedores.modo_outsourcing}} | You commission a job at a fixed price and they organise themselves |
| {{proveedores.modo_managed_services}} | They provide an ongoing service, with response times |

## Adding a supplier

1. Open [{{nav.subcontractors}}](app:/subcontractors) and press {{subcontractors.nuevo_subcontratista}}.
2. Choose {{proveedores.alta_freelance}} if it is a single person or {{proveedores.alta_empresa}} if it provides people or services.
3. Fill in the name, email, {{subcontractors.nif_vat}} and currency. If it is a company, tick its {{proveedores.modos}}.
4. Press {{subcontractors.crear_subcontratista}} or, if it is a person, {{proveedores.crear_freelance}}.

![Supplier list](captura:proveedores-lista)

### Adding their people

1. Open the supplier and the {{subcontractors.kpi_personas}} tab.
2. Press {{subcontractors.new_person}} and fill in their details, with their {{externos.responsable_interno}}: the person at your company who answers for them.
3. Turn on {{externos.con_acceso}} if they will log their hours in the application. What they will be able to see is covered in [Working as an external](manual:trabajar-como-externo).

## Agreeing the price

1. In {{proveedores.tab_contratos}}, press {{proveedores.nuevo_contrato}} or start from a template with {{proveedores.desde_plantilla}}.
2. Enter the title, type and dates, and save it.
3. Press {{proveedores.nueva_linea}} for each price: per hour, per month, per unit.
4. Press {{proveedores.activar}}.

Without an active contract, what they will invoice you cannot be calculated.

If you pay a person by the hour, record what they cost and what you charge for them in {{prov88.tarifas_por_hora}}, with {{prov88.nueva_tarifa}}. A rate already used by an assignment cannot be deleted.

## Putting them to work

### In your team

1. In {{subcontractors.kpi_asignaciones}}, press {{subcontractors.nueva_asignacion}}.
2. Choose the project, the {{externos.persona}} and the dates, and press {{subcontractors.crear_asignacion}}.
3. If the person has no access, record their hours yourself in {{subcontractors.tab_horas}} with {{subcontractors.registrar_horas}}.

### At a fixed price

1. In {{proveedores.tab_paquetes}}, press {{proveedores.nuevo_paquete}}.
2. Describe the work, choose the project and enter the {{proveedores.precio_cerrado}} and the {{proveedores.criterios_aceptacion}}. The clearer they are, the fewer arguments at the end.
3. Press {{common.save}} and then {{proveedores.paso_start}}.
4. When it is {{proveedores.paquete_estado_delivered}}, check it and press {{proveedores.paso_accept}} or {{proveedores.paso_reject}}. Whatever is accepted goes into the next invoice forecast.

### Correcting what was recorded

- **The dates or price of an assignment:** {{common.edit}}.
- **Hours entered wrongly:** {{prov88.editar_parte}}. Those already invoiced do not change.
- **A usage entry:** {{prov88.editar_consumo}}, if its period is not closed.

Press the name of a package to see its scope, tasks and dates.

## Checking and paying their invoice

1. In {{proveedores.tab_consumo}}, choose the contract and the month's dates. The {{proveedores.prevision}} tells you how much they should charge you.
2. Press {{proveedores.cerrar_periodo}}. That figure is saved in {{proveedores.estados_de_cuenta}}.
3. When the invoice arrives, press {{subcontractors.registrar_factura}} and copy the number, date and amount.
4. On the statement, press {{proveedores.conciliar}} and choose the invoice.
5. If it matches, press {{subcontractors.approve}}. If not, press {{proveedores.disputar}} and enter the reason.
6. When you make the transfer, press {{subcontractors.marcar_pagada}}. It is done by a different person from the one who approved.

### Paying it in parts or rejecting it

Open the invoice from the list.

- **Partial payment:** press {{pagos88.registrar}} and enter only what you have paid. The rest is still outstanding.
- **It is wrong:** press {{prov88.rechazar}} and register the correct one. The amount cannot be edited, because it is the one on their document.
- **You rejected it by mistake:** press {{prov88.reabrir}}.

## Keeping their paperwork in order

In {{proveedores.tab_cumplimiento}} you keep their insurance and certificates with the date they expire, their risk assessment and which systems they access. The supplier list warns you about the {{proveedores.kpi_documentos}} and the {{proveedores.kpi_revisiones}}.

> [!importante] When the relationship ends, press {{proveedores.dar_de_baja}} on that tab.

## Letting them upload their own reports

In {{proveedores.tab_cumplimiento}}, scroll down to {{proveedores.portal_del_proveedor}} and give their contact {{proveedores.acceso_al_portal}}. They will see their packages and submit their reports with no emails in between, as described in [Supplier portal](manual:portal-del-proveedor).

Until you have reviewed a report, the supplier can correct or withdraw it. Once you review it, it is fixed.

## If something goes wrong

| What you see | What to do |
|---|---|
| You cannot create an assignment | Add the person first: you always assign a specific individual |
| {{externos.nadie_sin_acceso}} | All their people have access: they log their own hours |
| {{proveedores.conciliado_fuera}} | The invoice and the forecast are not alike: go over the hours and prices before approving it |
| You cannot mark it as paid | You approved it: ask someone else |
| You do not see the add or edit buttons | Your profile is view-only: ask a project manager |
