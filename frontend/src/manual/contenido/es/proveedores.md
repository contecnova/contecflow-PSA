---
titulo: Proveedores y subcontratistas
resumen: Da de alta a quien trabaja para ti desde fuera y controla sus contratos, sus horas y sus facturas.
---
## Antes de empezar

Gestionan proveedores dirección y los jefes de proyecto. Los jefes de equipo y RR. HH. pueden consultarlos.

Lo que puedes hacer con un proveedor depende de cómo trabaja contigo:

| Modo | Qué significa |
|---|---|
| {{proveedores.modo_staff_augmentation}} | Sus personas trabajan dentro de tu equipo |
| {{proveedores.modo_outsourcing}} | Le encargas un trabajo a precio cerrado y él se organiza |
| {{proveedores.modo_managed_services}} | Te presta un servicio continuo, con sus plazos de respuesta |

## Dar de alta un proveedor

1. Abre [{{nav.subcontractors}}](app:/subcontractors) y pulsa {{subcontractors.nuevo_subcontratista}}.
2. Elige {{proveedores.alta_freelance}} si es una sola persona o {{proveedores.alta_empresa}} si aporta gente o servicios.
3. Rellena el nombre, el correo, el {{subcontractors.nif_vat}} y la moneda. Si es una empresa, marca sus {{proveedores.modos}}.
4. Pulsa {{subcontractors.crear_subcontratista}} o, si es una persona, {{proveedores.crear_freelance}}.

![Lista de proveedores](captura:proveedores-lista)

### Añadir a sus personas

1. Abre el proveedor y la pestaña {{subcontractors.kpi_personas}}.
2. Pulsa {{subcontractors.new_person}} y rellena sus datos, con su {{externos.responsable_interno}}: la persona de tu empresa que responde por ella.
3. Activa {{externos.con_acceso}} si va a registrar sus horas en la aplicación. Qué podrá ver está en [Trabajar como externo](manual:trabajar-como-externo).

## Acordar el precio

1. En {{proveedores.tab_contratos}}, pulsa {{proveedores.nuevo_contrato}} o parte de una plantilla con {{proveedores.desde_plantilla}}.
2. Pon el título, el tipo y las fechas, y guárdalo.
3. Pulsa {{proveedores.nueva_linea}} para cada precio: por hora, por mes, por unidad.
4. Pulsa {{proveedores.activar}}.

Sin un contrato activo no se puede calcular lo que te va a facturar.

Si a una persona le pagas por hora, apunta cuánto cuesta y cuánto cobras por ella en {{prov88.tarifas_por_hora}}, con {{prov88.nueva_tarifa}}. Una tarifa que ya usa alguna asignación no se puede borrar.

## Ponerle a trabajar

### En tu equipo

1. En {{subcontractors.kpi_asignaciones}}, pulsa {{subcontractors.nueva_asignacion}}.
2. Elige el proyecto, la {{externos.persona}} y las fechas, y pulsa {{subcontractors.crear_asignacion}}.
3. Si la persona no tiene acceso, apunta tú sus horas en {{subcontractors.tab_horas}} con {{subcontractors.registrar_horas}}.

### A precio cerrado

1. En {{proveedores.tab_paquetes}}, pulsa {{proveedores.nuevo_paquete}}.
2. Describe el trabajo, elige el proyecto y pon el {{proveedores.precio_cerrado}} y los {{proveedores.criterios_aceptacion}}. Cuanto más claros, menos discusiones al final.
3. Pulsa {{common.save}} y después {{proveedores.paso_start}}.
4. Cuando esté {{proveedores.paquete_estado_delivered}}, compruébalo y pulsa {{proveedores.paso_accept}} o {{proveedores.paso_reject}}. Lo aceptado entra en la siguiente previsión de factura.

### Corregir lo apuntado

- **Las fechas o el precio de una asignación:** {{common.edit}}.
- **Unas horas mal puestas:** {{prov88.editar_parte}}. Las que ya están facturadas no cambian.
- **Un consumo:** {{prov88.editar_consumo}}, si su periodo no está cerrado.

Pulsa el nombre de un paquete para ver su alcance, sus tareas y sus fechas.

## Comprobar y pagar su factura

1. En {{proveedores.tab_consumo}}, elige el contrato y las fechas del mes. La {{proveedores.prevision}} dice cuánto debería cobrarte.
2. Pulsa {{proveedores.cerrar_periodo}}. Esa cifra queda guardada en {{proveedores.estados_de_cuenta}}.
3. Cuando llegue la factura, pulsa {{subcontractors.registrar_factura}} y copia el número, la fecha y el importe.
4. En el estado de cuenta, pulsa {{proveedores.conciliar}} y elige la factura.
5. Si cuadra, pulsa {{subcontractors.approve}}. Si no, {{proveedores.disputar}} y escribe el motivo.
6. Al hacer la transferencia, pulsa {{subcontractors.marcar_pagada}}. Lo hace una persona distinta de la que aprobó.

### Pagarla en partes o rechazarla

Abre la factura desde la lista.

- **Pago parcial:** pulsa {{pagos88.registrar}} y pon solo lo que has pagado. Lo que falta sigue pendiente.
- **Está mal:** pulsa {{prov88.rechazar}} y registra la correcta. El importe no se edita, porque es el de su documento.
- **La rechazaste por error:** pulsa {{prov88.reabrir}}.

## Tener sus papeles en regla

En {{proveedores.tab_cumplimiento}} guardas sus seguros y certificados con la fecha en que caducan, su evaluación de riesgo y a qué sistemas entra. La lista de proveedores avisa de los {{proveedores.kpi_documentos}} y de las {{proveedores.kpi_revisiones}}.

> [!importante] Al terminar la relación, pulsa {{proveedores.dar_de_baja}} en esa pestaña.

## Que suba sus informes él mismo

En {{proveedores.tab_cumplimiento}}, baja hasta {{proveedores.portal_del_proveedor}} y da {{proveedores.acceso_al_portal}} a su interlocutor. Verá sus paquetes y enviará sus informes sin correos de por medio, como se cuenta en [Portal del proveedor](manual:portal-del-proveedor).

Mientras no hayas revisado un informe, el proveedor puede corregirlo o retirarlo. Cuando lo revisas, queda fijo.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No puedes crear una asignación | Da de alta antes a la persona: siempre se asigna a alguien concreto |
| {{externos.nadie_sin_acceso}} | Todas sus personas tienen acceso: registran ellas sus horas |
| {{proveedores.conciliado_fuera}} | La factura y la previsión no se parecen: repasa horas y precios antes de aprobarla |
| No puedes marcarla como pagada | La aprobaste tú: pídeselo a otra persona |
| No ves los botones de alta ni de edición | Tu perfil solo consulta: pídeselo a un jefe de proyecto |
