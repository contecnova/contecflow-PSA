---
titulo: Invoices and payments
resumen: Invoice hours or milestones, send the invoice and record the money when it arrives.
---
## Before you start

Used by management and project managers. To invoice hours, they must be approved and marked as billable.

## Invoicing a project's hours

Example: Luis's hours this month for Acme Industries.

1. Open [{{nav.invoices}}](app:/invoices) and press {{invoices.new_invoice}}.
2. Choose the {{invoices.project_label}} and the period, and press {{invoices.generate_lines}}. The approved hours that have not yet been invoiced appear.
3. Check the client, its {{invoices.client_vat}}, the {{invoices.tax_rate}} and the {{invoices.due_date_label}}.
4. If the client works with purchase orders, enter theirs in {{invoices.po_reference}}.
5. Press {{invoices.create_invoice}}. It starts in {{invoices.status_draft}}.

![Invoices with their status and due date](captura:facturas-y-cobros-lista)

## Correcting the draft and sending it

1. Press the invoice number and then {{invoices.ficha_editar}}.
2. Correct the descriptions, quantities or prices. You can remove lines or use {{invoices.ficha_anadir_linea}}.
3. Press {{invoices.ficha_guardar}}.
4. Press {{invoices.send}}. It changes to {{invoices.status_sent}} and from then on it cannot be modified. If someone else approves invoices in your company, it cannot be changed while it is waiting for approval either.
5. Press {{invoices.download_pdf}} and get the document to the client.

> [!importante] The {{invoices.send}} button marks the invoice as issued, but it does not send any email.

On an invoice already sent, {{facturas88.enlace_de_pago}} copies the address where the client can pay it by card. Your company needs to have the payment service connected.

## Recording a payment

1. Open the invoice and scroll down to {{cobros.titulo}}.
2. Press {{cobros.registrar}}. The amount shown is what is still to be collected.
3. If you have been paid only part of it, change the amount. Choose the {{cobros.medio}} and copy the bank {{cobros.referencia}}.
4. Press {{cobros.guardar}}. The {{cobros.saldo}} goes down; when it reaches zero, the invoice changes to {{invoices.status_paid}}.

When you check the payment against the bank statement, press {{cobros.conciliar}}. It records who checked it, and it can no longer be removed without undoing it.

> [!consejo] {{invoices.paid}} is the shortcut: it records everything outstanding in one go. Use it only if you do not need the payment detail.

## Invoicing by milestones

It is for projects that are paid in parts: on signing, on delivery, on closing.

1. Open [{{nav.milestone_billing}}](app:/milestone-billing), go to {{pagina_mbill.por_proyecto}} and choose the project.
2. Press {{milestonebilling.nuevo_milestone_2}}. Enter the name, the deadline and the amount, or the percentage of the contract, and press {{pagina_mbill.crear_milestone}}.
3. When the work is done, press {{pagina_mbill.marcar_completado}} and {{milestonebilling.solicitar_aprobacion}}.
4. Someone else presses {{pagina_mbill.aprobar}}. The person who requests it cannot approve it.
5. Press {{pagina_mbill.generar_factura}}. The invoice is left as a draft with the milestone's amount.

![Pending billing milestones](captura:facturas-y-cobros-hitos)

In {{pagina_mbill.dashboard_pendientes}} you have the milestones of all projects that are waiting for something from someone.

Press the name of a milestone to open and correct it. The amount is fixed from the moment approval is requested. Once it is invoiced, you can open its invoice from there.

## Undoing an invoice

| Situation | What to do |
|---|---|
| It is a draft | Correct it, or open it and press {{invoices.ficha_borrar}} |
| It is sent and has no payments | Open it and press {{invoices.ficha_anular}}. Its hours are freed up for another invoice. It cannot be undone |
| It has a wrongly recorded payment | Open it, press {{cobros.quitar}} and, if needed, cancel it |
| It has a genuine payment | It cannot be cancelled: correct it |

## Correcting an invoice

Use this to correct an invoice that has already been sent, whether or not it has been paid. The original is not touched: a credit note takes the amount off.

1. Open the invoice and press {{rectificativas.rectificar}}.
2. Choose the {{rectificativas.motivo}}. If you are going to invoice it again, tick {{rectificativas.volver_a_facturar}}.
3. Press {{rectificativas.crear}}. A draft opens with every amount negative.
4. If you are only correcting part of it, press {{invoices.ficha_editar}}, remove the lines that were right and lower the quantities. Keep the minus sign. With {{rectificativas.volver_a_facturar}}, only the hours and milestones of the lines you correct in full become available again.
5. Press {{invoices.send}}. After that it cannot be changed or cancelled.

Example: you invoiced Acme Industries for 10 hours and it was 8. Correct the invoice and leave the line at **-2** hours.

Anything the client had not paid yet is taken off automatically. If they had already paid, the credit note shows how much is {{devoluciones85.saldo}}. When you make the transfer, press {{devoluciones85.registrar}}.

> [!importante] The program does not send the credit note to the tax authority. Ask your accountant what your country requires.

## Issuing the same invoice at regular intervals

Use it for fixed fees, such as a monthly maintenance charge. If the project already has a monthly retainer, its invoice is created as a draft every month, with its tax and due date, until the project is closed. The tab only appears for people with the invoicing permission.

1. Open [{{nav.invoices}}](app:/invoices) and click the {{facturas_recurrentes.titulo}} tab. Each one shows its client, project, amount, how often it is issued and its next issue date.
2. Click {{facturas_recurrentes.nueva}}.
3. Type the {{facturas_recurrentes.nombre}}, choose the {{facturas_recurrentes.cliente}} and, if you want, the {{facturas_recurrentes.proyecto}}.
4. Enter the {{facturas_recurrentes.importe}}, the {{facturas_recurrentes.moneda}}, the {{facturas_recurrentes.iva}} and, in {{facturas_recurrentes.frecuencia}}, how often it is issued: weekly, monthly, quarterly or yearly.
5. Enter the {{facturas_recurrentes.proxima}} and, if it ends, the {{facturas_recurrentes.fin}}. You can also change the {{facturas_recurrentes.plazo}} and the {{facturas_recurrentes.concepto}}.
6. Click {{common.save}}.

In each row, the pencil edits it. The pause button stops issuing without deleting it, and the play button turns it on again. The bin deletes it: no more invoices will be issued, but the ones already issued stay.

## If something goes wrong

| What you see | What to do |
|---|---|
| No hours appear when generating the lines | They are not approved, not billable, already invoiced or outside the period |
| The payment is not saved | It exceeds what is outstanding, it is zero, or the date is in the future or before the invoice |
| It warns that the period is closed | That invoice's month has already been closed: you can only record payments and correct it with a credit note. For anything else, such as cancelling it or sending a draft from that month, ask for it to be [reopened](app:/settings/cierre-de-periodos) |
| You cannot find the cancel button | The invoice has payments |
