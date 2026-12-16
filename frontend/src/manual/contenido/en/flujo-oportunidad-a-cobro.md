---
titulo: From opportunity to payment
resumen: A sale from start to finish, with an example you can repeat in the demo.
---
## The example

Acme Industries wants a sales portal. They will pay by the hour, at €80 an hour. We will take that sale from the first contact to the moment the money is in.

| Person | Role | What they do |
|---|---|---|
| Ana Torres | Project manager | Sells, sets up the project, approves the hours, invoices and records the payment |
| Luis Vega | Developer | Does the work and logs the hours |

> [!consejo] You can follow along with the demo users. Change the project name so you can recognise yours.

## 1. Record the opportunity

**Done by Ana.**

1. Open [Pipeline](app:/pipeline) and press {{pipeline.new_opportunity}}.
2. Enter the {{pipeline.opportunity_name}}: “B2B sales portal”.
3. Choose Acme Industries in {{pipeline.cliente_existente}}. If the client is new, leave that list as it is and type the name in {{pipeline.client_name}}.
4. Fill in {{pipeline.value}} (12000) and {{pipeline.probability}} (60).
5. Choose {{pipeline.contrato_time_material}} in {{pipeline.tipo_de_contrato}} and enter 80 in {{pipeline.tarifa_hora}}.
6. Press {{pagina_pipe.crear_oportunidad}}.

![The opportunity, ready to be created](captura:oportunidad-nueva)

The opportunity appears in the first column of the funnel with its code. As the sale progresses, change its stage from its card.

![The opportunity in the sales funnel](captura:oportunidad-embudo)

## 2. Win it and create the project

When the client says yes there is nothing to type again: the opportunity becomes a project.

1. On the card, press the eye icon to open the details.
2. Press {{pagina_pipe.convertir_a_proyecto}} and confirm.

The opportunity moves to {{pipeline.stage_won}} and the details show the code of the new project. It can only be converted once.

![The details, with the project already created](captura:oportunidad-convertida)

## 3. Set up the team and activate the project

1. Open [Projects](app:/projects) and press the project name.
2. In {{proyectos_ui.tab_equipo}}, press {{proyectos_ui.anadir_miembro}}, choose Luis Vega and press {{proyectos_ui.confirmar_asignacion}}.
3. Press {{proyectos_ui.editar_proyecto}}, change the {{proyectos_ui.col_estado}} to {{proyectos_ui.estado_active}} and press {{projects.btn_save}}.

![Luis, about to join the team](captura:proyecto-equipo)

> [!importante] Without these two steps Luis cannot log hours: the project starts in planning and with no team.

## 4. Register the contract

1. Open [Contracts](app:/contracts) and press {{contracts.new_contract}}.
2. Enter the name and choose the project and the client.
3. Leave the type as time and material, set the {{contractspage.campo_estado}} to active and enter the rate: 80.
4. Press {{contractspage.crear_contrato}}. The dates are optional; you can add them later.

![The hourly contract](captura:contrato-nuevo)

## 5. Log the hours

**Done by Luis.** He logs 2 hours on the project and submits the week. It is explained step by step in [Logging your hours](manual:registrar-horas).

## 6. Approve the hours

**Done by Ana.** Hours are not invoiced until someone other than the person who worked them approves them.

1. Open [Time › Week](app:/timesheets) and the pending tab.
2. On Luis's row, press {{timesheets.revisar}}.
3. Check the hours and press {{timesheets.approve}}. If something is wrong, write a note and press {{timesheets.rechazar}}: the week goes back to Luis to be corrected.

![Reviewing Luis's week](captura:horas-revisar)

## 7. Create and send the invoice

1. Open [Invoices](app:/invoices) and press {{invoices.new_invoice}}.
2. Choose the project and the period, and press {{invoices.generate_lines}}. You get the approved hours that have not been invoiced yet, with their rate.
3. Check the client, the taxes and the dates, and press {{invoices.create_invoice}}. The invoice stays in {{invoices.status_draft}}: it can still be corrected.
4. When it is right, press {{invoices.send}} on its row. It changes to {{invoices.status_sent}} and can no longer be edited.

![The invoice with Luis's hours](captura:factura-nueva)

> [!consejo] Hours cannot be invoiced twice: if you generate lines for the same period again, they no longer appear.

## 8. Record the payment

1. Press the invoice number to open it.
2. In {{cobros.titulo}}, press {{cobros.registrar}}. The suggested amount is what is still owed; change it if you have only been paid part of it.
3. Choose the {{cobros.medio}}, enter the bank {{cobros.referencia}} and press {{cobros.guardar}}.

Once everything is paid, the invoice changes to {{invoices.status_paid}}. If it was only part, the rest remains outstanding.

![Recording the payment](captura:factura-cobro)

## Check the result

- The opportunity is won and linked to its project.
- Luis's hours are approved and invoiced.
- The invoice is paid and nothing is outstanding.

## Common questions

### No hours appear when I generate the invoice

It is almost always because they have not been approved, were not marked as billable, or fall outside the period.

### Who can do each step?

The sale, the contract and the invoice: anyone with access to finance, that is, management and project managers. Everyone logs their own hours, and nobody approves their own.
