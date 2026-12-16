---
titulo: From an expense to its reimbursement
resumen: Luis pays for a taxi out of his own pocket, Ana approves it and Luis gets the money back. The whole journey, step by step.
---
## The example

Luis Vega took a taxi to the Acme Industries office and paid €37.50. He wants the company to pay him back. Ana Torres, his project manager, has to give the go-ahead.

| Person | Role | What they do |
|---|---|---|
| Luis Vega | Developer | Records the expense, attaches the receipt and submits it |
| Ana Torres | Project manager | Checks the expense, approves it and marks it as paid |

> [!consejo] You can follow along with the demo users. Enter a description you will recognise so you can find yours.

## 1. Recording the expense

**Done by Luis.**

1. Open [Expenses](app:/expenses) and press {{expenses.nuevo_gasto}}.
2. In {{expenses.descripcion}}, write “Taxi to Acme”.
3. Choose the {{expenses.category}} and the Acme {{expenses.proyecto}}.
4. Enter 37.50 in {{expenses.importe_obligatorio}} and check the {{expenses.fecha_del_gasto}}.
5. If the client ends up paying for the taxi, tick {{expenses.gasto_facturable_al_cliente}}.
6. Press {{expenses.crear_gasto}}.

The expense appears in {{expenses.tab_mis}} as {{expenses.st_draft}}. Until it is submitted, it is only a note.

## 2. Attaching the receipt

**Done by Luis.** Without proof of purchase, many companies do not pay.

1. Press the expense description to open it.
2. Under {{gas.justificantes}}, choose the document type, press {{gas.adjuntar}} and pick the photo or PDF of the receipt.
3. Read {{gas.politicas}}. If it says {{gas.veredicto_faltan}}, it tells you which document or explanation is missing.

## 3. Submitting it

**Done by Luis.**

1. On the expense's row, press {{expenses.enviar}}.
2. Before sending it, look at {{gas.quien_aprueba}}. There you will know who to wait for.
3. Press {{gas.enviar_ahora}}.

The expense changes to {{expenses.st_submitted}}. If Luis now sees a mistake, he can press {{expenses.retirar}}, correct it and submit it again.

## 4. Approving it

**Done by Ana.** She gets a notice. Where she decides depends on how her company approves expenses.

**If the company has an expense approval route:**

1. Open [Approvals](app:/approvals) and press the request title.
2. Check the amount, the project and whether it has a receipt.
3. If you like, write a note, and press {{approvals.approve_action}}.

When several people are needed, the expense moves on to the next one. It is only approved when the last one decides.

**If it does not:**

1. Open [Expenses](app:/expenses) and the {{expenses.tab_pendientes}} tab.
2. On Luis's expense, press {{expenses.revisar}}.
3. Check the amount and the receipt, and press {{expenses.approve}}.

In both cases the expense becomes {{expenses.st_approved}} and Luis gets a notice.

> [!importante] Nobody approves or marks as paid an expense of their own, not even Ana or management. Ana's are decided by someone else.

## 5. If Ana rejects it

Imagine the receipt cannot be read. Ana writes the reason, “The amount is not visible”, and presses {{expenses.rechazar}}.

**Now it is Luis's turn:**

1. Open [Expenses](app:/expenses). The expense is {{expenses.st_rejected}} and shows the reason.
2. Press {{expenses.editar}}, correct whatever is needed and press {{expenses.guardar_cambios}}. The expense goes back to {{expenses.st_draft}}.
3. Attach a receipt that can be read.
4. Press {{expenses.enviar}} again. Ana receives it again.

## 6. Paying it and marking it as reimbursed

**Done by Ana.** Management and HR can also do it. The money is paid through the usual channel, for example a transfer or payroll. Contecflow does not move money: it records that it has been done.

1. Open [Expenses](app:/expenses) and the {{expenses.tab_equipo}} tab.
2. Find Luis's expense. It has to be {{expenses.st_approved}}.
3. When the payment is made, press {{expenses.reembolsar}}.

The expense changes to {{expenses.st_reimbursed}}. That is the end of its journey.

## Check the result

- Luis sees the expense in {{expenses.tab_mis}} as {{expenses.st_reimbursed}}.
- On the expense's page, the receipt and the details of who decided are still there.
- It no longer appears among Ana's pending items.
- The cost counts in the Acme project. If it was billable, it can be charged to the client.

## Common questions

### I submitted the expense and it is not moving

Open the expense and see whose turn it is. If that person is on holiday, they may have delegated their approvals; if not, tell them yourself.

### Why can't Ana approve it from Expenses?

Because her company has an approval route, or because the expense is over a limit and needs more people. In that case it is decided in [Approvals](app:/approvals).

### Who decides the route?

Management, in [Settings › Approval flows](app:/settings/approval-workflows). That is where it says how many people approve and from what amount.

### Approving gives a budget error

The project does not have enough budget for that expense. Talk to whoever runs it before trying again.

### I have several expenses from the same trip

Give them the same name in {{gas.viaje}}. Each one is submitted separately. The rest is in [Your expenses](manual:gastos).
