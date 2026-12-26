---
titulo: Facturas y cobros
resumen: Factura las horas o los hitos, envía la factura y apunta el dinero cuando llega.
---
## Antes de empezar

Lo usan dirección y los jefes de proyecto. Para facturar horas, tienen que estar aprobadas y marcadas como facturables.

## Facturar las horas de un proyecto

Ejemplo: las horas de Luis de este mes para Acme Industries.

1. Abre [{{nav.invoices}}](app:/invoices) y pulsa {{invoices.new_invoice}}.
2. Elige el {{invoices.project_label}} y el periodo, y pulsa {{invoices.generate_lines}}. Salen las horas aprobadas que aún no se han facturado.
3. Comprueba el cliente, su {{invoices.client_vat}}, el {{invoices.tax_rate}} y la {{invoices.due_date_label}}.
4. Si el cliente trabaja con pedidos, escribe el suyo en {{invoices.po_reference}}.
5. Pulsa {{invoices.create_invoice}}. Nace en {{invoices.status_draft}}.

![Facturas con su estado y su vencimiento](captura:facturas-y-cobros-lista)

## Corregir el borrador y enviarlo

1. Pulsa el número de la factura y después {{invoices.ficha_editar}}.
2. Corrige los conceptos, las cantidades o los precios. Puedes quitar líneas o usar {{invoices.ficha_anadir_linea}}.
3. Pulsa {{invoices.ficha_guardar}}.
4. Pulsa {{invoices.send}}. Pasa a {{invoices.status_sent}} y desde ese momento no se puede modificar. Si en tu empresa otra persona aprueba las facturas, tampoco se puede cambiar mientras espera su aprobación.
5. Pulsa {{invoices.download_pdf}} y hazle llegar el documento al cliente.

> [!importante] El botón {{invoices.send}} da la factura por emitida, pero no manda ningún correo.

En una factura ya enviada, {{facturas88.enlace_de_pago}} copia la dirección donde el cliente puede pagarla con tarjeta. Hace falta que tu empresa tenga conectado el servicio de cobro.

## Apuntar un cobro

1. Abre la factura y baja hasta {{cobros.titulo}}.
2. Pulsa {{cobros.registrar}}. El importe que aparece es lo que falta por cobrar.
3. Si te han pagado una parte, cambia el importe. Elige el {{cobros.medio}} y copia la {{cobros.referencia}} del banco.
4. Pulsa {{cobros.guardar}}. El {{cobros.saldo}} baja; cuando llega a cero, la factura pasa a {{invoices.status_paid}}.

Al comprobar el cobro en el extracto, pulsa {{cobros.conciliar}}. Queda quién lo comprobó y ya no se puede quitar sin deshacerlo.

> [!consejo] {{invoices.paid}} es el atajo: apunta de una vez todo lo pendiente. Úsalo solo si no necesitas el detalle del pago.

## Facturar por hitos

Sirve para los proyectos que se cobran por partes: al firmar, al entregar, al cerrar.

1. Abre [{{nav.milestone_billing}}](app:/milestone-billing), ve a {{pagina_mbill.por_proyecto}} y elige el proyecto.
2. Pulsa {{milestonebilling.nuevo_milestone_2}}. Escribe el nombre, la fecha límite y el importe, o el porcentaje del contrato, y pulsa {{pagina_mbill.crear_milestone}}.
3. Cuando el trabajo esté hecho, pulsa {{pagina_mbill.marcar_completado}} y {{milestonebilling.solicitar_aprobacion}}.
4. Otra persona pulsa {{pagina_mbill.aprobar}}. Quien lo pide no puede aprobarlo.
5. Pulsa {{pagina_mbill.generar_factura}}. La factura queda en borrador con el importe del hito.

![Hitos de facturación pendientes](captura:facturas-y-cobros-hitos)

En {{pagina_mbill.dashboard_pendientes}} tienes los hitos de todos los proyectos que esperan algo de alguien.

Pulsa el nombre de un hito para abrirlo y corregirlo. El importe se queda fijo desde que se pide la aprobación. Cuando ya está facturado, desde ahí mismo abres su factura.

## Deshacer una factura

| Situación | Qué hacer |
|---|---|
| Está en borrador | Corrígela, o ábrela y pulsa {{invoices.ficha_borrar}} |
| Está enviada y sin cobros | Ábrela y pulsa {{invoices.ficha_anular}}. Sus horas quedan libres para otra factura. No se puede deshacer |
| Tiene un cobro mal apuntado | Ábrela, pulsa {{cobros.quitar}} y, si hace falta, anúlala |
| Tiene un cobro de verdad | No se puede anular: rectifícala |

## Rectificar una factura

Sirve para corregir una factura ya enviada, esté cobrada o no. La original no se toca: se hace otra que la descuenta.

1. Abre la factura y pulsa {{rectificativas.rectificar}}.
2. Elige el {{rectificativas.motivo}}. Si vas a hacer la factura de nuevo, marca {{rectificativas.volver_a_facturar}}.
3. Pulsa {{rectificativas.crear}}. Se abre un borrador con todo en negativo.
4. Si solo corriges una parte, pulsa {{invoices.ficha_editar}}, quita las líneas que estaban bien y baja las cantidades. Deja el signo menos. Con {{rectificativas.volver_a_facturar}} solo quedan libres las horas y los hitos de las líneas que rectifiques enteras.
5. Pulsa {{invoices.send}}. Ya no se podrá cambiar ni anular.

Ejemplo: a Acme Industries le facturaste 10 horas y eran 8. Rectifica la factura y deja la línea en **-2** horas.

Lo que el cliente aún no había pagado se descuenta solo. Si ya había pagado, la rectificativa dice cuánto falta en {{devoluciones85.saldo}}. Cuando le hagas la transferencia, pulsa {{devoluciones85.registrar}}.

> [!importante] El programa no envía la rectificativa a Hacienda. Pregunta a tu asesoría qué necesita tu país.

## Emitir la misma factura cada cierto tiempo

Sirve para cuotas fijas, como un mantenimiento mensual. Si el proyecto ya es de cuota mensual, su factura se crea sola en borrador cada mes, con su impuesto y su vencimiento, hasta que el proyecto se cierra. La pestaña solo sale a quien tiene el permiso de facturación.

1. Abre [{{nav.invoices}}](app:/invoices) y pulsa la pestaña {{facturas_recurrentes.titulo}}. Sale cada una con su cliente, proyecto, importe, cada cuánto y próxima emisión.
2. Pulsa {{facturas_recurrentes.nueva}}.
3. Escribe el {{facturas_recurrentes.nombre}}, elige el {{facturas_recurrentes.cliente}} y, si quieres, el {{facturas_recurrentes.proyecto}}.
4. Pon el {{facturas_recurrentes.importe}}, la {{facturas_recurrentes.moneda}}, el {{facturas_recurrentes.iva}} y cada cuánto se emite en {{facturas_recurrentes.frecuencia}}: semanal, mensual, trimestral o anual.
5. Pon la {{facturas_recurrentes.proxima}} y, si termina, la {{facturas_recurrentes.fin}}. También puedes cambiar el {{facturas_recurrentes.plazo}} y el {{facturas_recurrentes.concepto}}.
6. Pulsa {{common.save}}.

En cada fila, el lápiz la edita. El botón de pausa deja de emitir sin borrarla y el de play la vuelve a activar. La papelera la borra: no se emitirán más facturas, pero las que ya se emitieron se quedan.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No salen horas al generar las líneas | No están aprobadas, no son facturables, ya están facturadas o caen fuera del periodo |
| El cobro no se guarda | Supera lo pendiente, es cero o la fecha es futura o anterior a la factura |
| Avisa de que el periodo está cerrado | El mes de esa factura ya se cerró: solo puedes apuntar cobros y rectificarla. Para lo demás, como anularla o enviar un borrador de ese mes, pide su [reapertura](app:/settings/cierre-de-periodos) |
| No encuentras el botón para anular | La factura tiene cobros |
