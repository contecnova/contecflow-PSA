---
titulo: Client accounts
resumen: If you work at the client's site, keep your accounts here: what is installed, the value you deliver and your trips.
---
## Before you start

This screen is for people who work inside a client and are responsible for the solution working there. You only see the accounts assigned to you. Project managers and management can see them all with {{fde.ver_todas}}.

## Seeing how your account is doing

Luis looks after the Acme Industries account.

1. Open [My accounts](app:/fde). Each client is a card.
2. Look at what is urgent: open incidents, pending tests and the next milestone.
3. Press {{fde.ver_salud}} to find out where the score comes from and whether it is improving or getting worse.

![The Acme account](captura:cuentas-en-cliente-cuentas)

## Recording what is installed

1. Open {{fde.pestana_despliegues}} and press {{fde.nuevo_despliegue}}.
2. Enter the name, where it is installed and the {{fde.version}}.
3. In {{fde.runbook}}, explain how it is started, stopped and checked.
4. Press {{fde.guardar}}.

When you update it, change the version. The previous one stays in its history.

> [!ojo] Never write passwords. Put only where they are stored.

## Showing the value you deliver

1. Open {{fde.pestana_valor}}, choose the account and press {{fde.nuevo_resultado}}.
2. Enter the {{fde.indicador}}: “Hours a week spent copying orders”.
3. Enter the {{fde.valor_partida}} (20), the {{fde.objetivo}} (2) and the date.
4. If the client can see it, tick {{fde.publicar_en_portal}}. Save.
5. Each month, press {{fde.anotar_medicion}} and enter the real figure.

Progress is calculated automatically.

## Telling the client

All of this is in {{fde.pestana_portal}}, with the account chosen:

- **Monthly report:** choose the month, press {{pve.preparar_borrador}}, correct the {{pve.texto_del_informe}} and check the {{pve.vista_previa}}. When you publish it, the client sees it in their portal and receives it by email.
- **An approval:** press {{pve.pedir_aprobacion}}, explain what you are asking for and set a deadline. The client's answer appears in the same list.
- **A scheduled outage:** press {{pve.anunciar_mantenimiento}} and enter when it starts and when it ends.

## Taking the client's requests to the product

1. Open {{fde.pestana_campo}} and press {{fde.nueva_peticion}}.
2. Write what the client needs and why. Save.

If several clients ask for the same thing, a project manager brings the requests together and presses {{fde.decidir}}. You will see the decision on your request.

## Organising your visits

1. Open {{fde.pestana_agenda}} and press {{fde.nueva_estancia}}.
2. Choose the account, the dates and the {{fde.modalidad}}. Save.
3. Copy the visit code.
4. In [Expenses](app:/expenses), put it in {{gas.viaje}} on every expense from that visit.

That way, when you open the visit, you see how much the trip has cost.

![The month's visits](captura:cuentas-en-cliente-agenda)

## The other tabs

| Tab | What it is for |
|---|---|
| {{fde.pestana_datos}} | Following, phase by phase, the loading of the client's data |
| {{fde.pestana_activos}} | Reusing what has already been done for others |
| {{fde.pestana_carrera}} | Seeing what you still have to learn |
| {{fde.pestana_asignaciones}} | Deciding who looks after each account. Management and project managers only |

In {{fde.pestana_datos}}, each data source is corrected with {{common.edit}}. In {{fde.pestana_campo}}, the same goes for what the client needs.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{fde.sin_cuentas}} | Ask your project manager to assign you to a client |
| {{fde.elige_cuenta}} | Choose the client in the list at the top |
| You cannot correct a report | It is already published and that month cannot be prepared again. If it has an error, withdraw it and write to the client. That is why you should check the preview before publishing |
| The trip does not add up an expense | The trip code does not match. Copy it exactly into the expense |
| You cannot find an old deployment | Tick {{fde.ver_retirados}} |
