---
titulo: Supplier portal
resumen: Send reports and evidence, see what you have been commissioned to do and check how much you will be paid.
---
## Before you start

This is the suppliers' screen. It is used by each company's contact person and it only shows what belongs to theirs.

Access is given by your manager inside the company. If on signing in you read {{proveedores.portal_sin_acceso}}, ask them.

Open [{{nav.supplier_portal}}](app:/supplier-portal). These are its tabs:

| Tab | What it is for |
|---|---|
| {{proveedores.informes}} | Send reports and see whether they have been reviewed |
| {{proveedores.tab_paquetes}} | The jobs you have been commissioned to do |
| {{proveedores.tab_servicios}} | The services you provide and whether you meet the deadlines |
| {{proveedores.consumo}} | How much of your contract has been used so far |
| {{proveedores.estados_de_cuenta}} | The closed summary for each period |
| {{demanda.mis_solicitudes}} | What you have asked for |
| {{aud.ext_autoevaluaciones}} | The questionnaires you are asked to fill in |

## Sending a report

Example: you report on how the development you have been commissioned to do is going.

1. In {{proveedores.informes}}, press {{proveedores.portal_subir_informe}}.
2. Choose the {{proveedores.tipo_de_informe}}. What it is for is explained below.
3. Choose the work package or service you are talking about.
4. Enter the {{proveedores.desde}} and {{proveedores.hasta}} dates and, if it is a progress report, the {{proveedores.avance_pct}}.
5. Write the {{proveedores.resumen}}. If you see any danger to the delivery, say so in {{proveedores.riesgos}}.
6. Add the files in {{proveedores.evidencias}}, or paste an address in {{proveedores.evidencia_enlace}}.
7. Press {{proveedores.portal_enviar}}. The report appears as {{proveedores.informe_estado_submitted}}.

When it is read, it will change to {{proveedores.informe_estado_reviewed}}. If they leave you a comment, you will see it in {{proveedores.notas_revision}}.

### Which type should I choose

| Type | When |
|---|---|
| {{proveedores.informe_tipo_progress}} | You report on how a commissioned job is going |
| {{proveedores.informe_tipo_periodic}} | You summarise a service's month |
| {{proveedores.informe_tipo_service_log}} | You detail what you have done: interventions, changes, on-call duty |
| {{proveedores.informe_tipo_sla_evidence}} | You show that you have met the deadlines |

### Correcting a report already sent

Until someone has reviewed it, press {{prov88.corregir}} to change it or {{prov88.retirar}} to remove it. After that it is no longer possible: send another one.

## Seeing what you have been commissioned to do

In {{proveedores.tab_paquetes}}, each job shows its status and its {{proveedores.criterios_aceptacion}}. Read them before delivering: it is what they are going to check.

You do not mark the work as accepted; the project manager does. If they mark it as {{proveedores.paquete_estado_rejected}}, you will see the reason.

## Checking whether you meet the deadlines

1. Open {{proveedores.tab_servicios}}.
2. On the service, press {{proveedores.ver_sla}}.
3. See how many tickets you have resolved and what share you answered and resolved on time.

> [!importante] If your contract provides for it, missing the deadlines deducts money and beating them adds it. You will see it as {{proveedores.creditos}} and {{proveedores.bonus}} in the usage.

## Knowing how much you will be paid

1. Open {{proveedores.consumo}} and choose the dates. In {{proveedores.esperado}} you have what is calculated for that period.
2. When the company closes the period, it appears in {{proveedores.estados_de_cuenta}}.
3. Compare that amount with your invoice. If there is a {{externos.col_diferencia}}, talk to your manager before sending another one.

## Answering a questionnaire

1. Open {{aud.ext_autoevaluaciones}} and press the one you have pending.
2. Answer and add the evidence it asks for.
3. Submit it. From that moment it can no longer be changed.

## If something goes wrong

| What you see | What to do |
|---|---|
| The send button is greyed out | The summary is missing, or you have not chosen the job or the service |
| {{proveedores.portal_solo_lectura}} | Ask your manager what is missing, for example an expired document |
| {{proveedores.sin_paquetes}} | You have no jobs commissioned for now |
| {{proveedores.portal_sin_consumo}} | Change the dates; if it is still empty, your contract is not active |
| {{proveedores.sin_estados}} | No period has been closed yet |
