---
titulo: From a fault to a resolved ticket
resumen: A client asks for help in the portal, the team resolves it and the client accepts it.
---
## The example

Pedro García, at Acme Industries, cannot get the sales report to load. He reports it in the portal. We will follow that ticket from the moment he opens it until it is closed and rated.

| Person | Role | What they do |
|---|---|---|
| Pedro García | Client | Opens the ticket, checks the solution and rates it |
| Ana Torres | Project manager | Shares out the work |
| Sara Lope | Support technician | Investigates, replies and fixes it |

> [!consejo] You can follow along with the demo users. Keep two browser windows open, one with the portal and one with the application, and you will see both sides at once.

## 1. Ask for help

**Done by Pedro, in the portal.**

1. Open {{portal:nav_support}} and press {{portal:portaldashboard.abrir_ticket}}.
2. In {{portal:portalsupportdesk.tipo_de_ticket}}, choose {{portal:ticket_type_incident}}.
3. Enter “The sales report will not load” as the title and say in the description what he was doing and what he saw.
4. Choose the {{portal:service_desk.edit_urgency}} and press {{portal:portaldashboard.abrir_ticket}}.

The ticket appears in {{portal:support_tab_tickets}} with its number. If, while typing, he had seen an article with the solution, there would have been no need to open one.

## 2. Hand it to someone

**Done by Ana.** If the company has automatic assignment, the ticket arrives with a person already assigned and this step is not needed.

1. Open [{{nav.service_desk}}](app:/service-desk) and the {{service_desk.tab_all}} tab.
2. Find the Acme ticket and press it. Check the priority and the deadline.
3. Press {{ticketdetail.reasignar}} and choose Sara.

Sara receives a notification and the ticket appears in her {{service_desk.tab_queue}}.

## 3. Get started on it

**Done by Sara.**

1. In {{service_desk.tab_queue}}, open the ticket and press {{sd_cfg.qa_start}}.
2. Write to Pedro: “We are looking into it. Does it happen with every month or only with November?”.
3. Press {{service_desk.detail_send_comment}}. Pedro receives the question.

> [!importante] Reply quickly, even if you do not have the solution yet. The first deadline that counts is the one to respond.

## 4. Wait for the client

**Done by Sara.** She cannot go on without Pedro's reply, so she says so in the ticket.

1. Press {{common.edit}} and set the status {{service_desk.status_waiting_client}}. The clock stops.

**Done by Pedro.** In the portal, his ticket says {{portal:st_pending_client}}.

2. Open the ticket, write “Only with November” in {{portal:portalsupportdesk.tu_respuesta}} and press {{portal:clientstabs.enviar_respuesta}}.

When he replies, the ticket goes back to {{service_desk.status_in_progress}} by itself and the clock starts counting again.

## 5. Fix it and explain it

**Done by Sara.**

1. To discuss the case with her colleagues, tick {{service_desk.internal_note}} before sending. Pedro will not see it.
2. Record how long she spent in {{service_desk.detail_log_time}} and press {{service_desk.detail_add_btn}}.
3. Once the report loads, press {{sd_cfg.qa_resolve}}.
4. In {{sd_cfg.qa_resolution}}, write what was happening and what she did: “One day's data for November was missing. We have loaded it and the report now opens”.
5. Press {{sd_cfg.qa_resolve}} again. The ticket becomes {{service_desk.status_resolved}} and Pedro receives the explanation.

## 6. Check the solution

**Done by Pedro.**

1. Open the ticket in the portal and read the {{portal:portalsupportdesk.resolucion_del_equipo}}.
2. Try the report.
3. If it works, choose a score from 1 to 5. If not, say so in {{portal:portalsupportdesk.tu_respuesta}} and the ticket is reopened.

## 7. Close and rate

When Pedro gives his score, the ticket closes by itself. If Pedro says nothing, **Sara** checks with him that all is well and presses {{ticketdetail.cerrar}}; he can still rate it afterwards.

The score stays on the ticket and counts towards the satisfaction measures. A closed ticket no longer accepts replies.

## Check the result

- The ticket is {{service_desk.status_closed}} and has the solution written on it.
- Both deadlines, the one to respond and the one to resolve, have been met.
- Sara's time has been recorded.
- Pedro has given his score.

In [{{nav.support_dashboard}}](app:/support-dashboard) you can see how all the tickets are doing. It is opened by employees, not external staff.

## Common questions

### Pedro says it still does not work

When Pedro replies to a resolved ticket, from the portal or by email, it goes back to {{service_desk.status_in_progress}} by itself. If your company has turned off reopening in the settings, change it yourself with {{common.edit}}.

### The problem comes back a week later

If the ticket is already closed, Pedro opens another and puts in the number of the previous one. When something recurs, it is worth looking for the cause: you have that in [Changes, problems and knowledge](manual:cambios-problemas-y-conocimiento).

### And if Pedro phones?

You open the ticket and put Pedro down as the contact, with his email. The rest of the path is the same. It is explained in [Tickets](manual:tickets).

### Who can do each step?

Any employee can handle, resolve and close. External staff, only the tickets assigned to them. The score is given only by the client who opened the ticket.

### The solution is useful to more people

Write it up as an article. Next time, the client will see it before opening a ticket.
