---
titulo: Projects
resumen: Find your projects, create a new one, set up the team and follow how it is going from its page.
---
## Before you start

You see the projects you take part in. Management and project managers create and change them; everyone else views them and works on them.

## Finding a project

1. Open [Projects](app:/projects).
2. Type part of the name or the code in the search box, or filter by status and by type.
3. Switch between {{proyectos_ui.vista_tarjetas}} and {{proyectos_ui.vista_lista}} with the icons at the top.
4. Press {{proyectos_ui.ver}} to open the page.

![Ana's projects](captura:proyectos-lista)

Each ongoing project shows its risk ("High risk", "Low risk"…), the one set when it is created or edited. Closed, completed or cancelled projects don't show it, and the {{proyectos_ui.stat_en_riesgo}} and {{proyectos_ui.stat_sobre_presupuesto}} figures only count those still ongoing. The figures at the top count every project in the filter, not just the ones on screen: the list brings them 50 at a time and, when you scroll to the end, the next ones appear (or press {{uikit.cargar_mas}}). In the project card, next to the risk, you see the overrun forecast the model works out from the hours and the plan.

## Creating a project

Acme Industries has commissioned an online shop. **Done by Ana.**

1. In [Projects](app:/projects), press {{proyectos_ui.nuevo_proyecto}}.
2. Enter the name, “Acme online shop”, and choose the type.
3. Choose the {{proyectos_ui.cliente}} and leave the status at {{proyectos_ui.estado_planning}}.
4. Enter the budget, the {{proyectos_ui.fecha_inicio}} and the {{proyectos_ui.fecha_fin_planificada}}.
5. Press {{proyectos_ui.crear_proyecto_btn}}.

The project appears in the list with its code.

![The details of a new project](captura:proyectos-nuevo)

> [!consejo] If it is similar to another, switch the view to {{proyectos_ui.vista_plantillas}} and create it from a template. It starts with its phases and its tasks.

## Setting up the team and activating it

1. Press the project name. A window opens.
2. In {{proyectos_ui.tab_equipo}}, press {{proyectos_ui.anadir_miembro}}.
3. Choose Luis Vega, his {{proyectos_ui.rol}} and what share of his time he devotes.
4. Press {{proyectos_ui.confirmar_asignacion}}.
5. On the card, press the status and change it to {{proyectos_ui.estado_active}}.

From that moment Luis sees the project and can log hours on it.

If someone's role or dedication changes, edit it in the team list: there is no need to remove them and add them again. That is also where you record from when and until when they are on the project.

## Following how it is going

The project page gathers everything about it in tabs:

| Tab | What you find |
|---|---|
| {{project_detail.tab_overview}} | Progress, dates, budget and team |
| {{project_detail.tab_tasks}} | The tasks in a table. Press a box to change it |
| {{planificador.tab_gantt}} | The tasks over time |
| {{planificador.tab_finanzas}} | Income, costs and margin |
| {{planificador.tab_evm}} | Whether spending and progress are in step |
| {{planificador.tab_hitos}} | The milestones and what is billed with each |
| {{project_detail.tab_documents}} | The project's documents |

Only management and project managers see the three money tabs.

Changing the project's details is for management and project managers. To change the name, the client, the project manager, the dates or the budget, go to {{project_detail.tab_overview}}, press {{project_detail.edit_button}} and then {{project_detail.save_changes}}.

Phases are created with {{proyectos_ui.anadir_fase}}, and risks are opened and edited in the same place. The client, the project manager and each team member are links: press them to see their details.

## Replying to what the client asks for

Clients can ask for improvements from their portal. **Done by Ana.**

1. Press the project name and open the {{proyectos_ui.tab_solicitudes}} tab.
2. Press {{proyectos_ui.responder}}.
3. Enter the cost, the hours, the weeks and a message, and save.

The client reads it in their portal and decides.

## Seeing them all at once

**For management and project managers.** The [Projects dashboard](app:/projects-dashboard) counts how many there are in each status, how many are on time and which are the {{projects_dashboard.section_critical_projects}}: the ones that overrun their deadline or budget. Start the day with those.

The figures and statuses can be pressed: each one opens the list of those projects, and each project opens its details.

## Closing a project

1. Check that there are no hours left to approve or to invoice.
2. Change the status to {{proyectos_ui.estado_completed}} and, when everything has been paid, to {{proyectos_ui.estado_closed}}.
3. Record what you learned: it is in [Lessons and reviews](manual:lecciones-y-pir).

## If something goes wrong

| What you see | What to do |
|---|---|
| You cannot find your project | Remove the filters. If it still does not appear, ask to be added to the team |
| Luis cannot log hours | The project is not active, or Luis is not on the team |
| {{project_detail.save_error}} | You do not have permission to change it. Ask its project manager |
| It will not let you create it | The name or the type is missing, or the end date is earlier than the start date |
