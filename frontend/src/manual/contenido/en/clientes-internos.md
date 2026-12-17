---
titulo: Internal clients
resumen: Treat your company's departments as clients, with their cost, their budget and their charges.
---
## Before you start

Used by management and project managers. Issuing, cancelling and exporting charges is for management only.

An internal unit is a department, an area or a group company that receives work from your team. Its people follow their projects and requests in [My department](manual:mi-departamento).

## Adding a unit

1. Open [{{nav.clients}}](app:/clients) and press {{clients.new_client}}.
2. In {{internos.campo_tipo}}, choose {{internos.tipo_interno}}.
3. Enter the name and choose the {{internos.campo_departamento}}, the {{internos.campo_centro_coste}} and the {{internos.campo_responsable}}. This data is how the system knows which people belong to the unit.
4. Choose the {{internos.campo_modo}} (it is in the table below) and the {{internos.campo_metodo}}.
5. Press {{internos.crear_unidad}}.

| Mode | What happens to the cost |
|---|---|
| {{internos.modo_showback}} | It is shown to the unit, without being charged |
| {{internos.modo_chargeback}} | It is charged to the unit each month in the accounts |
| {{internos.modo_intercompania}} | It is a charge between companies in the group |

> [!importante] If you are going to charge the cost, fill in the {{internos.campo_cuenta_erp}}: without it the charges cannot be exported.

## Seeing what each unit costs

1. Open [{{nav.internal_clients}}](app:/internal-clients). The {{internos.tab_cuadro}} compares budget and actual spend for all of them.
2. Change the {{internos.anio}} if you want to look back.
3. Press a unit to open its record: its people, where the money went, its applications and whether support is arriving on time.

![Cost and budget of the internal units](captura:clientes-internos-cuadro)

### Correcting who belongs to the unit

People are picked up automatically from their department, area or cost centre. If someone also has a special role (for example, whoever signs off deliveries), choose them in {{internos.persona}} and the {{internos.designacion}}, and press {{internos.designar}}.

In the details, each project cost links to its project.

## Issuing the month's charge

1. In {{internos.tab_cargos}}, press {{internos.generar_borrador}}.
2. Choose the unit and the month, and press {{internos.generar}}.
3. Open the charge and review its {{internos.lineas}}.
4. Management presses {{internos.accion_issue}}. The charge gets its number.

If it warns of {{internos.excede_presupuesto}}, it is left {{internos.cargo_estado_por_aprobar}}: someone other than the person who generated it has to decide, with a note.

![Internal charges by unit and month](captura:clientes-internos-cargos)

### Taking it to accounting

1. Press {{internos.exportar_legible}} and check the file. This changes nothing.
2. Press {{internos.exportar_csv}} to download the one that is loaded into accounting. The charges change to {{internos.cargo_estado_exportado}}.

## Measuring whether the project was worth it

1. In {{internos.tab_beneficios}}, choose the project.
2. Press {{internos.nuevo_beneficio}}. Enter what it improves, the {{internos.linea_base}} (how things were before), the {{internos.objetivo}} and who is responsible for achieving it.
3. Press {{common.save}}. When there is data, edit it and fill in the {{internos.real}} value: the {{internos.consecucion}} is calculated automatically.

Usage is handled separately: on the unit's record, {{internos.adopcion}} holds the planned actions and how many people they have reached.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{internos.sin_unidades}} | Add the unit from Clients, with the internal type |
| {{internos.sin_personas}} | Complete the department, area or cost centre of the unit and of people's profiles |
| {{internos.sin_lineas}} on the draft | That month there are no costs in the unit's name: check that its projects have it as their client |
| You cannot approve the charge | You generated it: it is up to someone else |
| A charge is not exported | The {{internos.campo_cuenta_erp}} is missing on the unit |
