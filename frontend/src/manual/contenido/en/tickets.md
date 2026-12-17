---
titulo: Tickets
resumen: Open, handle and resolve incidents and requests without missing the deadline.
---
## Before you start

Everyone can open and handle tickets. External staff see only their own.

Each ticket has two deadlines, one to respond and one to resolve. They are set by the client's policy, which management configures in [Setting up the Service Desk](manual:admin-service-desk).

## Finding what is yours

1. Open [{{nav.service_desk}}](app:/service-desk). In {{service_desk.tab_queue}} is what is assigned to you.
2. To see other people's, open {{service_desk.tab_all}}. You can filter by priority, status and type, and switch from list to board.
3. Press a ticket. It opens alongside, with its conversation and its deadlines.

![The company's tickets](captura:tickets-lista)

The deadline tells you where to start: {{sd_cfg.sla_ok}}, {{sd_cfg.sla_at_risk}} or {{sd_cfg.sla_breached}}.

The people, the client, the project and the affected equipment shown in the ticket open when you press them. If you copy the page address, whoever opens it will see the same ticket and the same filters.

## Opening a ticket

Example: someone from Acme Industries calls because a report will not load.

1. Press {{service_desk.new_ticket}}.
2. In {{service_desk.ticket_type}}, choose {{service_desk.type_incident}} if something is failing or {{service_desk.type_service_request}} if they are asking for something.
3. Enter the {{service_desk.ticket_title}} and the {{common.description}}: what is happening, since when and who is affected.
4. Choose the {{service_desk.edit_urgency}} and the {{service_desk.edit_impact}}. The screen suggests a priority: press {{createticket.aplicar_sugerida}} if it looks right to you.
5. Choose the {{createticket.cliente}} and the {{sd_cfg.req_contact}}. If the person is not in the list, enter their name and email.
6. Press {{service_desk.ticket_create_btn}}. It appears with its number and its deadlines.

![Window for opening a ticket](captura:tickets-nuevo)

> [!importante] Without the email of the person who asked, the client receives no notifications.

## Handling it

1. Open the ticket and press {{sd_cfg.qa_start}}. Others see that you are on it.
2. Write in the conversation and press {{service_desk.detail_send_comment}}. If the client has an email, it reaches them.
3. To speak only with your team, tick {{service_desk.internal_note}} before sending. The client never sees it.
4. Record how long you spent in {{service_desk.detail_log_time}}, say whether it is {{sd_cfg.time_billable}} and press {{service_desk.detail_add_btn}}. A message tells you whether it has gone onto your timesheet.

To reply faster, {{ticketdetail.respuestas_rapidas}} pastes a ready-made text and {{sd_cfg.ai_suggest}} proposes a draft with AI. Always review it before sending.

### If it does not depend on you

| What is happening | What to do |
|---|---|
| It is someone else's turn | Press {{ticketdetail.reasignar}} and choose them. They get a notification |
| You need a higher level | Press {{sd_cfg.qa_escalate}} |
| You are waiting for the client | Press {{common.edit}} and set the status {{service_desk.status_waiting_client}}. The clock stops |
| You are waiting for a supplier | Set the status {{service_desk.status_pending_third}}. When they reply, press {{sd_cfg.uc_vendor_responded}} |
| You can carry on now | Press {{service_desk.qa_back_to_previous}} |

### Correcting the time

On each entry of yours you can press {{soporte88.tiempo_editar}} or {{soporte88.tiempo_quitar}}. If it says {{soporte88.tiempo_en_partes}}, correct it in [your hours](manual:registrar-horas).

## Resolving and closing it

1. Press {{sd_cfg.qa_resolve}}.
2. Enter {{sd_cfg.qa_resolution}}. Write it for the client: it is the text they receive by email.
3. Press {{sd_cfg.qa_resolve}} again. The ticket becomes {{service_desk.status_resolved}}.
4. When the client accepts it, press {{ticketdetail.cerrar}}.

If the solution could help others, press {{soporte88.convertir_en_articulo}}. A draft is created with the problem and how you fixed it.

## Merging or splitting tickets

- **Two tickets are the same problem:** open the one you want to keep, enter the other's number in {{sd_cfg.m_title}} and press {{sd_cfg.m_do}}. It cannot be undone.
- **One ticket contains two problems:** press {{service_desk.qa_split}}, enter the new one's title and press {{service_desk.split_create_btn}}.
- **You are interested in one that someone else is handling:** press {{sd_cfg.w_follow}} and you will receive its notifications.
- **Two tickets are related, but different:** press {{soporte88.vincular}}, say what connects them and search for the other one. Each will link to the other.

## Approving a request

Some services need approval before they start. If it is your turn to give it, you will see the {{sd_cfg.apr_tab}} tab. Open the ticket and press {{sd_cfg.apr_approve}}, or {{sd_cfg.apr_reject}} with the reason: whoever asked receives it.

## Seeing how support is doing

[{{nav.support_dashboard}}](app:/support-dashboard) brings together open and resolved tickets, the average time and missed deadlines, also by person. In {{sd_mercado.tab_mi_panel}}, inside the Service Desk, you can build your own summary with {{sd_mercado.personalizar}}.

Press a figure, a bar or a person to see the tickets behind it.

## If something goes wrong

| What you see | What to do |
|---|---|
| A ticket pending approval | It cannot be started until the designated person decides |
| The time stays on the ticket and does not go to your hours | Read the reason in the message and record it by hand in [Logging your hours](manual:registrar-horas) |
| The reply suggestion fails | The AI is not available: use a quick reply or write it yourself |
| You do not see the {{service_desk.tab_changes}} or {{service_desk.tab_problems}} tab | They are for company staff, not external staff |
