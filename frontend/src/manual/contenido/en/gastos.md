---
titulo: Your expenses
resumen: Record an expense, attach the receipt, submit it for approval and follow its status until you are paid.
---
## Before you start

Have the receipt to hand, as a photo or a PDF. If the expense belongs to a project, check that you are on its team.

## Recording an expense

Luis paid €37.50 for a taxi to go and see Acme Industries.

1. Open [Expenses](app:/expenses) and press {{expenses.nuevo_gasto}}.
2. Write what it is in {{expenses.descripcion}}: “Taxi to Acme”.
3. Choose the {{expenses.category}} and the {{expenses.proyecto}}.
4. Enter the {{expenses.importe_obligatorio}} and the {{expenses.fecha_del_gasto}}.
5. If it is going to be charged to the client, tick {{expenses.gasto_facturable_al_cliente}}.
6. Press {{expenses.crear_gasto}}.

The expense appears in {{expenses.tab_mis}} as {{expenses.st_draft}}. Nobody else has seen it yet.

![Luis's expense, before saving it](captura:gastos-nuevo)

> [!consejo] With {{expenses.subir_recibo}}, the AI reads the photo of the receipt and fills in the fields. Check them before saving.

## Attaching the receipt

1. In the list, press the expense description.
2. Under {{gas.justificantes}}, choose the document type and press {{gas.adjuntar}}.
3. Look at the {{gas.politicas}} section: it says whether it meets your company's rules or what it lacks.

If the expense belongs to several projects, split it right there, in {{gas.reparto}}. The percentages have to add up to 100.

## Submitting it for approval

1. On the expense's row, press {{expenses.enviar}}.
2. Read who is going to approve it and whether anything is missing.
3. Press {{gas.enviar_ahora}}.

The expense changes to {{expenses.st_submitted}}. When someone decides, you will get a notice.

| Status | What it means |
|---|---|
| {{expenses.st_draft}} | You can change or delete it |
| {{expenses.st_submitted}} | Waiting for a decision. With {{expenses.retirar}} you get it back to correct it |
| {{expenses.st_approved}} | Accepted, pending payment to you |
| {{expenses.st_rejected}} | Not accepted. The reason appears on the expense |
| {{expenses.st_reimbursed}} | You have already been paid |

## Correcting a rejected expense

1. Read the reason on the row.
2. Press {{expenses.editar}}, correct whatever is needed and press {{expenses.guardar_cambios}}. The expense goes back to {{expenses.st_draft}}.
3. If the receipt was missing, attach it now.
4. Press {{expenses.enviar}} again.

## Recording mileage or a trip

- **Your own car:** enter the {{gas.km}} and leave the amount empty. It is calculated automatically with your company's rate.
- **Meal with several people:** enter how many of you there were in {{gas.asistentes}}, counting yourself.
- **Trip with several expenses:** enter the same name in {{gas.viaje}} on all of them. That way they are checked together.

## Approving the team's expenses

**Done by management, project managers and HR.**

1. Open the {{expenses.tab_pendientes}} tab and press {{expenses.revisar}}.
2. Check the amount and the receipt.
3. Press {{expenses.approve}}. To send it back, write the reason first and press {{expenses.rechazar}}.

Once it has been paid, in the {{expenses.tab_equipo}} tab press {{expenses.reembolsar}}. The full journey is in [From an expense to its reimbursement](manual:flujo-gasto-a-reembolso).

## Taking your expenses to Excel

Press {{expenses.exportar_excel}}. You download your own expenses. Management, project managers, team leads and HR download those of the whole company.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{gas.veredicto_faltan}} | Open the expense, attach the document it asks for or explain the reason in the notes |
| {{gas.veredicto_bloqueo}} | The expense breaks one of your company's rules. Read which one and talk to your manager |
| You cannot enter the amount | You have entered kilometres: it is calculated automatically. Delete them if it is not a car expense |
| You cannot change an expense | It has already been submitted. Press {{expenses.retirar}} on it and correct it |
| You cannot approve an expense of your own | Nobody approves their own: someone else has to do it |
