---
titulo: Your day and your alerts
resumen: See what you have pending, deal with your alerts and find anything from the top bar.
---
## Before you start

There is nothing to prepare: each person sees their own work and only the alerts meant for them. If you sign in as Luis, you will see Luis's tasks, hours and expenses.

## Seeing how your day is going

1. Open [My work dashboard](app:/work-dashboard).
2. Look at the cards at the top: open and overdue tasks, hours for the week and the month, approvals and expenses.
3. If you have tasks past their date, press {{work_dashboard.action_review_overdue}}. The list opens with those tasks.
4. Scroll down to {{work_dashboard.section_activity_summary}} to see what is pending in total.

{{work_dashboard.section_hours_trend}} shows how many hours you have logged each month. If you use the [notebook](manual:cuaderno), {{work_dashboard.section_notebook}} shows the checkboxes you have not ticked yet.

When nothing is left to deal with, the summary says {{work_dashboard.all_in_order_title}}.

The hours on the cards are the company's official figure, the same as in the reports. If a card says {{dashkit.cifra_del_panel}}, the figure comes from the dashboard itself: it is correct, but it is not the official one. Tell management if it looks odd.

![Luis's dashboard, with his tasks and hours](captura:mi-dia-y-avisos-panel)

## Dealing with an alert

The number on the bell is your unread alerts.

1. Press the bell in the top bar.
2. Press the alert. What caused it opens, for example the task you have just been assigned, and the alert is marked as read.
3. To see them all, press {{campana.ver_todas}}.

The bell's number goes down as soon as you read an alert. New alerts arrive by themselves, without reloading the page.

## Going through the inbox

1. Open the [Inbox](app:/inbox).
2. Go through the tabs. The number on each says how much you have pending.
3. In {{inbox.tab_notifications}}, choose {{pagina_notif.sin_leer}} and press {{notifications.mark_all_read}} when you have finished.

| Tab | What you find |
|---|---|
| {{inbox.tab_notifications}} | Assigned tasks, deadlines, replies and decisions on what you have asked for |
| {{inbox.tab_mentions}} | The comments in which someone names you |
| {{inbox.tab_approvals}} | What is waiting for your decision. It is explained in [Approve and reject](manual:aprobaciones) |
| {{inbox.tab_processes}} | The process steps that are yours |
| {{inbox.tab_notebook}} | The pending checkboxes and tags in your notes |
| {{inbox.tab_pir}} | The reviews you have to fill in or approve |

![The inbox, with its tabs](captura:mi-dia-y-avisos-bandeja)

Every notification opens what caused it: press it. You can also press the figures at the top to keep only those notifications in the list.

## Replying when you are mentioned

1. In the inbox, open {{inbox.tab_mentions}}.
2. Read the comment and press {{mentions.mark_read}}.
3. To reply, open the task or ticket it talks about and write in its comments.

To mention someone yourself, type @ and their email in any comment: for example, `@ana.torres@example.com`. They will get an alert.

If you are mentioned in a task or a ticket, {{mentions.ver_hilo}} opens the comments right there. The name of the task or ticket takes you to its details.

## Searching for anything

1. Press the search icon in the bar or the keys Ctrl + K.
2. Type at least two letters: the name of a project, a task, a ticket or a person.
3. Press the result. Only things you have access to appear.

> [!consejo] Press the `?` key to see all the shortcuts. For example, G and then T opens tasks.

## Creating something quickly

The {{quickcreatemenu.crear_nuevo}} button in the bar offers what you can add: hours, a ticket, an expense… Choose an option and its screen opens with the form.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{work_dashboard.no_hours_data}} | You have not logged any hours yet. Start with [Logging your hours](manual:registrar-horas) |
| No alert reaches you at the end of the day | Check which alerts you have switched on in [Your account](manual:mi-cuenta) |
| {{pagina_notif.desconectado}} in the notifications | The connection has been cut. Reload the page |
| A tab is missing in the inbox | Your role does not use that part of the application |
| The search does not find a project | You are not on its team: ask its manager to add you |
