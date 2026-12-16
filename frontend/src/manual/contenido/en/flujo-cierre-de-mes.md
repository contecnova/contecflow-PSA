---
titulo: Closing the month
resumen: Hours complete, approved and invoiced, payments up to date and the month closed so that nobody changes the past.
---
## The example

It is 1 December and it is time to close November. When you finish, November's hours will be approved and invoiced, the payments recorded and the figures will no longer move.

| Person | Role | What they do |
|---|---|---|
| Luis Vega | Developer | Completes and submits his weeks |
| Ana Torres | Project manager | Approves, invoices, records payments and closes |
| Management | Administers the company | Approves a reopening, if needed |

The order matters: each step needs the previous one to be finished.

| When | What |
|---|---|
| Last day of the month | Everyone submits their hours and expenses |
| Day 1 | Approval |
| Days 2 and 3 | Invoicing |
| Day 4 | Payments are reviewed |
| Day 5 | Closing |

These dates are only a guide. Choose your own and keep to them every month.

## 1. Complete the hours

**Done by Luis**, and with him the whole team.

1. Open [Time](app:/time) and the {{time_page.tab_week}} tab.
2. Check that no day of November is missing.
3. On each pending week, press {{timesheets.enviar}}. It changes to {{timesheets.submitted}}.

November's expenses are also submitted now: [From an expense to its reimbursement](manual:flujo-gasto-a-reembolso).

## 2. See who is missing

**Done by Ana.**

1. Open [Time › Week](app:/timesheets) and the {{timesheets.tab_equipo}} tab.
2. Enter the dates for November in {{timesheets.equipo_desde}} and {{timesheets.equipo_hasta}}.
3. Filter by {{timesheets.estado_borrador}}. These are the weeks nobody has submitted yet: notify those people.

> [!importante] Someone who has logged nothing in a week may not appear in the list. Compare it against the people on your team.

## 3. Approve the hours

**Done by Ana.** Nobody approves their own.

1. Open the pending tab and, on Luis's row, press {{timesheets.revisar}}.
2. Check that the hours are on his project and that the billable ones are marked.
3. Press {{timesheets.approve}}. If something does not add up, write a note and press {{timesheets.rechazar}}: Luis corrects it and submits it again.
4. Repeat until nothing is left pending for November.

Approve the expenses too. Hours that are not approved do not go onto invoices.

## 4. Invoice

**Done by Ana**, project by project.

1. Open [{{nav.invoices}}](app:/invoices) and press {{invoices.new_invoice}}.
2. Choose the project, enter the period from 1 to 30 November and press {{invoices.generate_lines}}.
3. Check the lines, the taxes and the due date, and press {{invoices.create_invoice}}. It stays in {{invoices.status_draft}}.
4. When it is right, press {{invoices.send}}, download the document and get it to the client.
5. If any projects are paid in parts, open [{{nav.milestone_billing}}](app:/milestone-billing) and generate the invoice for the approved milestones.

It is covered in more detail in [Invoices and payments](manual:facturas-y-cobros).

> [!consejo] When you finish, press {{invoices.generate_lines}} again on each project for November. If nothing appears, you have not left any approved hours uninvoiced.

## 5. Bring the payments up to date

**Done by Ana**, with the bank statement in front of her.

1. Open each invoice that has been paid and, in {{cobros.titulo}}, press {{cobros.registrar}}.
2. Check the amount and the date, copy the {{cobros.referencia}} and press {{cobros.guardar}}.
3. Press {{cobros.conciliar}} on those you have already seen on the statement.
4. Look at the ones marked {{invoices.status_overdue}} and chase them.

## 6. Review the figures

**Done by Ana.** It is the last chance to correct things without asking permission.

1. Open [{{nav.profitability}}](app:/profitability) and look for projects with an odd margin. It is usually a wrong rate or hours logged on another project.
2. Correct whatever is needed before going on.

## 7. Close the month

**Done by Ana.** Management and HR can also do it.

1. Open [{{ajustes.s_cierre_de_periodos}}](app:/settings/cierre-de-periodos).
2. In {{cierre.cerrar_titulo}}, choose {{cierre.ambito_imputaciones}} in {{cierre.col_ambito}} and November in {{cierre.col_periodo}}.
3. Press {{cierre.cerrar}}. It appears in {{cierre.cerrados}}, with your name.
4. Repeat with {{cierre.ambito_gastos}} and {{cierre.ambito_facturas}}.
5. If you handle revenue recognition, also close {{cierre.ambito_ingresos}}.

From now on nobody can add, change or delete anything from November. Payments on its invoices can still be recorded.

## Check the result

- No week of November is left unapproved.
- All of November's invoices have been sent.
- Payments match the bank.
- November appears in {{cierre.cerrados}} for hours, expenses and invoices.

## Common questions

### An error has turned up with the month already closed

1. On the month's row, press {{cierre.pedir_reapertura}} and explain the {{cierre.motivo}}.
2. Someone in management other than you presses {{cierre.aprobar}}.
3. Correct the error and close the month again.

If nobody replies within three days, the request expires and has to be made again.

### Luis forgot to log a day

With the month closed he cannot. Either it is reopened, or it is left as it is. That is why it is worth warning everyone before closing.

### It will not let me close

You have chosen a month that has not started yet, or it was already closed: look for it in {{cierre.cerrados}}. If you choose the current month, it warns you that it has not finished and asks you to confirm: close it only if there is really nothing left to log.

### Does everything have to be closed at once?

No. You can close the hours first, so nobody touches them, and leave the invoices open a few days more.
