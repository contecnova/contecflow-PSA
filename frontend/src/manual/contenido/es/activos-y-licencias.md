---
titulo: Activos y licencias
resumen: Controla los equipos y las licencias que compra la empresa, a quién se entregan y cuándo se renuevan.
---
## Antes de empezar

El inventario lo llevan dirección y los jefes de proyecto. Las altas y bajas de personas las gestiona también RR. HH.; los jefes de equipo pueden seguir las devoluciones y los kits.

Si lo que buscas es lo que tienes tú asignado, está en [Mis equipos](manual:mis-equipos).

## Apuntar lo que se compra

1. Abre [{{nav.alm}}](app:/alm).
2. Para un equipo, ve a {{alm.tab_assets}} y pulsa {{alm.action_add_asset}}. Pon el nombre, el {{alm.assets_label_serial}}, la {{alm.assets_label_tag}}, el precio y el {{alm.assets_label_warranty_end}}.
3. Para un programa, ve a {{alm.tab_licenses}} y pulsa {{alm.action_register_license}}. Pon el producto, los puestos comprados, el {{alm.contracts_label_annual_cost}} y la {{alm.licenses_label_expiry_date}}.
4. Guárdalo. Ya se puede asignar.

![Licencias y activos](captura:activos-y-licencias-resumen)

Los proveedores y los contratos se apuntan igual, en {{alm.tab_vendors}} y {{alm.tab_contracts}}. Pon siempre la fecha de renovación: de ella salen los avisos.

Pulsa cualquiera para abrir su ficha. El contrato enseña sus licencias y su documento; el proveedor, todo lo que le compras, con su teléfono y su correo. Desde ahí se corrige con {{common.edit}}.

## Entregar un equipo o una licencia

Ejemplo: un portátil para Luis Vega.

1. Pulsa el equipo para abrir su ficha y pulsa {{alm.action_assign}}. Si lo tiene que devolver, pulsa {{alm.action_lend}} y pon la fecha.
2. Elige a Luis y escribe el {{alm.reason}}.
3. Marca {{alm.delivery_act}} para que firme que lo ha recibido.
4. Confirma. El equipo pasa a {{alm.asset_status_in_use}} y Luis lo ve entre los suyos.

Las licencias se asignan igual, desde su fila en la lista. No se pueden entregar más puestos de los comprados.

### Cuando vuelve o se estropea

Desde la ficha del equipo:

| Qué pasa | Qué pulsar |
|---|---|
| Lo devuelven | {{alm.action_return}}. Anota en qué estado llega |
| Va al taller | {{alm.action_repair_sent}} y, al volver, {{alm.action_repair_done}} |
| Ya no sirve | {{alm.action_retired}} |
| No aparece | {{alm.action_lost}} o {{alm.action_stolen}} |

En {{alm.group_tab_holders}} tienes todo junto: las asignaciones, los préstamos, las actas por firmar y lo que ha tenido cada persona.

## Gastar lo justo

1. En {{alm.tab_usage}}, mira qué licencias están sin uso o infrautilizadas.
2. En {{alm.tab_renewals}}, pulsa {{alm.decision_take}} antes de que acabe el preaviso: mantener, reducir o cancelar. Para cancelar hay que dar el motivo.
3. En {{alm.tab_reconciliation}}, pulsa {{alm.invoice_new}} y compara lo que te cobran con lo que dice el contrato. Si no cuadra y es correcto, otra persona pulsa {{alm.invoice_accept}}.

## Preparar los kits de bienvenida

Un kit es la lista de lo que recibe alguien al llegar: por ejemplo, portátil, correo y herramientas de diseño.

1. Abre [{{nav.alm_onboarding_offboarding}}](app:/alm/altas-y-bajas), ve a {{almint.tab_kits}} y pulsa {{almint.nuevo_kit}}. Lo crean dirección y RR. HH.
2. Ponle nombre, añade elementos con {{almint.anadir_licencia}} y {{almint.anadir_equipo}}, y guárdalo.
3. Cuando entre alguien a quien le corresponda, su kit aparecerá en {{almint.tab_propuestas}}. Quita lo que no necesite y pulsa {{almint.confirmar_kit}}.

El equipo, la persona, el ticket y la compra de cada fila se abren al pulsarlos.

## Dar de baja a alguien que se va

1. En {{almint.tab_bajas}}, pulsa {{almint.programar_baja}}.
2. Elige la persona y la {{almint.col_fecha_baja}}, y pulsa otra vez {{almint.programar_baja}}. Ese día se desactiva su cuenta, se liberan sus licencias y se le piden los equipos.
3. Cuando entregue cada equipo, ve a {{almint.tab_devoluciones}} y pulsa {{almint.registrar_recepcion}}. Si no lo va a devolver, pulsa {{almint.dar_por_perdido}} y escribe el motivo.

![Bajas programadas y devoluciones](captura:activos-y-licencias-bajas)

> [!ojo] Si cambia de planes, anula la baja antes de la fecha. Después ya no se puede.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{alm.err_sin_asientos}} | Libera un puesto que no se use o amplía la licencia |
| {{alm.err_prestamo_sin_devolucion}} | Pon la fecha, o asígnalo en vez de prestarlo |
| {{alm.assign_pending_approval}} | Alguien tiene que aprobar la entrega: espera su respuesta |
| {{almint.confirmada_con_pendientes}} | La persona ya no entra, pero falta recoger algo: míralo en las devoluciones |
| No puedes aceptar una diferencia en una factura | La registraste tú: le toca a otra persona |
