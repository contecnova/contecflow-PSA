---
titulo: Getting help
resumen: Open a ticket, follow its progress, talk to a person and check whether there is an outage.
---
## Before you start

Each problem or request is a ticket: it has a number and its whole conversation in one place. That way nothing gets lost, even if the person helping you changes.

| What you need | Where |
|---|---|
| Something is failing or you want to ask for something | [{{portal:nav_support}}](portal:support) |
| Talk about the project with the team | [{{portal:nav_messages}}](portal:messages) |
| Find out whether there is a general outage | [{{portal:pv.nav_estado}}](portal:estado) |
| Ask about your account, your projects or your tickets | The {{portal:asis.abrir}} icon, top right |

## Opening a ticket

Example: a report will not load for Pedro.

1. Open [{{portal:nav_support}}](portal:support) and press {{portal:portaldashboard.abrir_ticket}}.
2. If what you are asking for is in {{portal:portalsupportdesk.servicio_del_catalogo}}, choose it.
3. In {{portal:portalsupportdesk.tipo_de_ticket}}, choose {{portal:ticket_type_incident}} if something is failing, {{portal:ticket_type_request}} if you are asking for something or {{portal:ticket_type_question}} if it is a query.
4. Enter the {{portal:portalsupportdesk.titulo}} and the {{portal:portalsupportdesk.descripcion}}: what you were doing, what came up and since when.
5. Choose the {{portal:service_desk.edit_urgency}} and the {{portal:cmdb.impact}}: whether it is happening only to you, to your department or to the whole company.
6. Press {{portal:portaldashboard.abrir_ticket}}.

The ticket appears in {{portal:support_tab_tickets}} with its number.

![Your tickets](captura:portal-soporte-tickets)

While you type, articles with the solution may appear. If one works for you, press {{portal:sd_cfg.kb_solved}} and there will be no need to open anything.

> [!consejo] If your work is stopped, say so in the title and choose the highest urgency. It is the first thing we look at.

## Following a ticket

1. In {{portal:support_tab_tickets}}, press the ticket. You will see who is handling it and when the solution is expected.
2. To add something, write in {{portal:portalsupportdesk.tu_respuesta}} and press {{portal:clientstabs.enviar_respuesta}}.

| Status | What it means |
|---|---|
| {{portal:st_in_progress}} | We are working on it |
| {{portal:st_pending_client}} | We are missing some information from you. Until you reply we cannot continue |
| {{portal:sd_cfg.apr_portal_pending}} | Someone has to authorise the request |
| {{portal:st_resolved}} | We think it is fixed: check it |
| {{portal:st_closed}} | Finished |

## When we tell you it is resolved

1. Open the ticket and read the {{portal:portalsupportdesk.resolucion_del_equipo}}.
2. Check it on your computer.
3. If it works, rate the service from 1 to 5. With that, the ticket is closed.
4. If it is still failing, say so in {{portal:portalsupportdesk.tu_respuesta}} and send it: the ticket is reopened and we pick it up again.

> [!importante] A closed ticket no longer accepts replies. If the problem comes back, open another one and put in the number of the previous one.

## Talking to someone now

You have two ways:

- **{{portal:asis.titulo}}:** replies instantly from any page. It is explained below.
- **{{portal:sdm_chat}}:** in [{{portal:nav_support}}](portal:support), press {{portal:sdm_hablar_persona}} and someone from the team will help you.

If we call you through the portal, the notice appears with {{portal:governedconversations.aceptar}} and {{portal:governedconversations.rechazar}}. No call is recorded unless you say yes.

## Seeing outages and alerts

- In [{{portal:pv.nav_estado}}](portal:estado) you can see whether each service is working, the {{portal:pv.incidencias_en_curso}} and the {{portal:pv.mantenimientos_proximos}}.
- In [{{portal:ps.al.nav}}](portal:alertas) we alert you to anything that affects your security. Read {{portal:ps.al.que_hacer}}, do it and press {{portal:ps.al.medida_aplicada}}. If it is only informational, {{portal:ps.al.marcar_leida}} is enough.

![Status of your services](captura:portal-soporte-estado)

Press an incident of yours to open its ticket. Those opened by someone else are only shown by name.

## Asking the assistant

The {{portal:asis.titulo}} is in the top bar, on every page. It answers using only your company's data.

1. Press the {{portal:asis.abrir}} icon. A panel opens on the right.
2. Write your question, for example: “how many incidents did we have this month?”, “how is ticket 1234 going?” or “how is the website project going?”.
3. The answer comes with cards showing the data and, if it comes from the knowledge base, the articles it is based on.
4. If it offers to order something from the catalogue or create a request, it does nothing until you press {{portal:sdm_si_pedir}} or {{portal:pv.crear_peticion}}. If you do not want it, press {{portal:sdm_no}}.
5. Mark the answer with 👍 or 👎 to say whether it helped. It helps us improve it.
6. If you would rather talk to a person, press {{portal:sdm_hablar_persona}}: the {{portal:sdm_chat}} opens with what you have already asked.

The conversation stays when you move to another page. To start a new one, press {{portal:portalaichatwidget.nueva_conversacion}}.

## If something goes wrong

| What you see | What to do |
|---|---|
| The button to open the ticket is greyed out | The title or the description is missing |
| {{portal:asis.no_entiendo}} | Ask it another way, press {{portal:sdm_hablar_persona}} or open a ticket |
| You cannot find a colleague's ticket | Ask them for the number: your list shows your own |
| Your chat gets no reply | Open a ticket: it is not lost and we will notify you by email |
