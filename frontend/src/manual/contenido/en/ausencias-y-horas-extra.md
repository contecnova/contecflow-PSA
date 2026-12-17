---
titulo: Absences and overtime
resumen: Request holidays and leave, check your balance, declare overtime and decide on your team's requests.
---
## Before you start

The absence types, the days you are entitled to and who approves them are decided by your company. The screen shows you all of that before you send anything.

## Requesting holidays

Luis wants a week off.

1. Open [Absences](app:/absences). Your balances are at the top.
2. Press {{aus.pedir_ausencia}} and choose the {{aus.tipo}}.
3. Enter the first day in {{aus.desde}} and the last in {{aus.hasta}}. If a day is only a half day, tick the matching box.
4. Read {{aus.vista_previa}}: how many days it counts, how many you will have left, whether there is room and who has to approve it.
5. Press {{aus.pedir}}.

The absence appears in {{aus.tab_mias}} as {{aus.estado_pending}}. You will get a notice when it is decided.

![Luis's request, with what will happen](captura:ausencias-y-horas-extra-pedir)

## Requesting a few hours

To go to the doctor you do not need to use the whole day.

1. Press {{aus.pedir_ausencia}} and choose the type.
2. In {{aus.pedir_por}}, choose {{aus.modo_horas}}. It only appears if that type allows it.
3. Enter the {{aus.hora_inicio}} and the {{aus.hora_fin}}, and press {{aus.pedir}}. Hours that fall outside your working schedule do not count.

## Handing in a certificate

Some absences require a document.

1. Press the dates of the absence to open it.
2. Under {{aus.documentos}}, choose the {{aus.tipo_de_documento}}.
3. Press {{aus.adjuntar}} and choose the file.

Health documents can only be opened by people with permission, and a record is kept of who has seen them.

## Changing or cancelling an absence

While it is pending, press {{aus.editar}} to change it. To cancel it, press {{aus.cancelar}} and confirm. This also works if it was already approved, as long as it has not started. Your days go back to your balance.

## Requesting overtime

You can request it before working it or declare it afterwards.

1. Open [Overtime](app:/overtime).
2. Choose the {{hext.fecha}} and the {{hext.tipo}}.
3. Enter the start and end times, or just the number of {{hext.horas}}.
4. In {{hext.compensacion}}, choose how you want to be paid for it from what your company offers.
5. Explain the {{hext.motivo}}.
6. Check the {{hext.vista_previa}} and press {{hext.enviar_peticion}}.

The request appears below, under {{hext.mis_peticiones}}. While it is pending you can edit or cancel it.

![The overtime form](captura:ausencias-y-horas-extra-horas)

Press a request to see where it is and who has decided on it.

## Deciding for your team

**Done by Ana, as manager.**

1. In Absences, open {{aus.tab_aprobar}}. In Overtime, {{hext.tab_aprobar}}.
2. Check the details. For an absence you can see who else is away on those days and whether the team would be short-handed.
3. For overtime, adjust the {{hext.horas_autorizadas}} if you do not authorise all of them.
4. Press {{aus.aprobar}}, or write a note and press {{aus.rechazar}}. The person receives the decision.

To see the whole month, open {{aus.tab_equipo}}. Only managers and HR can see it. Private absences appear without their reason.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{aus.saldo_en_negativo}} | You are requesting more days than you have left. Shorten the dates or talk to HR |
| The button says {{aus.pedir_en_espera}} | There is no room that day. If you press it, you join the queue and it is your turn when someone cancels |
| The request button does not turn on | A required field is missing or a rule prevents it: read the right-hand column |
| {{hext.desactivadas}} | Your company does not use it. Administration or HR switches it on |
| {{hext.no_puedes_revisar}} | Someone else has to decide |
