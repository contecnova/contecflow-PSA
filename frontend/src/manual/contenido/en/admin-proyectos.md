---
titulo: Setting up projects
resumen: Catalogues, templates, task types, statuses, custom fields, permissions, portfolio intake and post-implementation review.
---
## Before you start

Management and project managers do this. The post-implementation review, only management.

You don't need to set everything up to start: with the catalogues and a template you can already work.

## {{ajustes.s_catalogos}}: the dropdown lists

Ana wants to tell energy-audit projects apart.

1. Open [{{ajustes.s_catalogos}}](app:/settings/catalogos) and find the list of project types.
2. Type the name and press {{settings.anadir}}.

The type now appears when creating a project and in filters. Client sectors and expense categories are here too. Values marked {{catalogos_ajustes.del_sistema}} can't be changed.

In {{catalogos_ajustes.project_statuses}} and {{catalogos_ajustes.task_statuses}} you change the name, the colour and the order, but you cannot add new statuses. {{catalogos_ajustes.volver_al_original}} undoes the change.

## {{ajustes.s_project_templates}}: not starting from scratch

If you do the same kind of project several times, keep its skeleton.

1. Open [{{ajustes.s_project_templates}}](app:/settings/project-templates) and press {{plantillas_ui.crear_desde_cero}}.
2. Type {{plantillas_ui.nombre_req}}, the type, the {{plantillas_ui.semanas}} and the {{plantillas_ui.horas}}.
3. Press {{plantillas_ui.anadir_fase}} and, inside each one, {{plantillas_ui.anadir_tarea}}. Say which skill is needed.
4. With {{plantillas_ui.anadir_riesgo}} add what usually goes wrong, and with {{plantillas_ui.anadir_entregable}} what is delivered.
5. Press {{plantillas_ui.crear_plantilla}}.

To use it: {{project_templates.create_from_template}}, type the name, choose the client and date, and press {{project_templates.create_project}}. The project starts with everything in it.

![The project templates](captura:admin-proyectos-plantillas)

Press a template to see all of it, correct it or delete it. Projects already created from it do not change.

## {{ajustes.s_issue_types}}

Telling an improvement from a bug, and asking for different data in each case.

1. Open [{{ajustes.s_issue_types}}](app:/settings/issue-types) and choose the project.
2. If it is empty, press {{issue_types.init_standard}}: it creates the usual ones.
3. For your own, {{issue_types.new_type}}. Type the name and tick the required fields. What is under {{uikit.avanzado}} fills in by itself.
4. Press {{issue_types.create_type}}.

It can now be chosen when creating tasks in that project, and only in that one.

## {{ajustes.s_project_workflows}}: where a task passes through

Example: the client has to see the work before it is considered done.

1. Open [{{ajustes.s_project_workflows}}](app:/settings/project-workflows) and choose the project.
2. If it has none, press {{workflows.workflow_scrum_estandar}} to start from something ready-made.
3. Create the status "Revisión cliente" (Client review) with {{workflows.crear_estado}}.
4. Create the arrows with {{workflows.crear_transicion}}: from "En progreso" (In progress) to "Revisión cliente", and from there to the end.
5. If a specific person must take the step, choose it in {{workflows.solo_puede_ejecutarla_este_rol}}.

Tasks offer only the changes you have drawn. Each project needs one start status and one end status.

> [!ojo] {{workflows.restablecer}} deletes all the project's own statuses and goes back to the built-in ones. Before deleting a status, move its tasks to another.

## {{ajustes.s_custom_fields}}: missing data

In [{{ajustes.s_custom_fields}}](app:/settings/custom-fields) there are two tabs:

- {{ajustes.campos_por_proyecto}}: choose the project and press {{customfields.nuevo_campo}}. For example, "Severity" with the options high, medium and low.
- {{ajustes.campos_globales}}: press {{settings.anadir_campo_personalizado}} and choose the {{settings_sections.entidad}}. For example, "Renewal date" on all clients.

The field appears on the record as soon as you save. If you mark it required, a task can't be saved without it. Deleting a field loses what had been written in it.

A field already created can be changed: its name, its {{settings_sections.valor_por_defecto}} and, if it is a list, its {{settings_sections.opciones_del_selector}}, one per line.

## {{ajustes.s_project_permissions}}: who gets into each project

Luis isn't on the project, but needs to follow how it is going.

1. Open [{{ajustes.s_project_permissions}}](app:/settings/project-permissions) and choose the project.
2. Press {{projectpermissions.anadir_acceso}} and choose Luis.
3. Choose the level and press {{permisos_proyecto_ui.conceder_acceso}}.

| Level | What they can do |
|---|---|
| {{permisos_proyecto_ui.nivel_none}} | Nothing: they can't even find the project, even if their role allows it |
| {{permisos_proyecto_ui.nivel_viewer}} | See tasks and progress, without money |
| {{permisos_proyecto_ui.nivel_member}} | Log hours and manage their tasks |
| {{permisos_proyecto_ui.nivel_manager}} | Edit the project and see the finances |
| {{permisos_proyecto_ui.nivel_owner}} | Everything, including deleting it |

What you decide here overrides the person's role. {{permisos_proyecto_ui.revocar}} removes it. No project can be closed off to management.

## {{ajustes.s_cartera}}: which proposals go through

1. Open [{{ajustes.s_cartera}}](app:/settings/cartera).
2. Under {{cartera.criterios}}, give each one its {{cartera.col_peso}}. If return matters twice as much as urgency, give it double. {{cartera.inverso}} is for what subtracts, such as risk.
3. Under {{cartera.fases}}, set the {{cartera.col_minimo}} points to advance and, if needed, who approves.
4. Save. Proposals are scored with the new weights.

How it is used: [Project portfolio](manual:cartera).

To change an existing criterion or phase, press the pencil on its row.

## {{ajustes.s_pir}}

Checking, a few weeks later, whether what went live worked. Management sets it up in [this section](app:/settings/pir).

1. Set the {{pir.cfg_dias_proyecto}} and the {{pir.cfg_dias_cambio}}. Thirty days is a good start.
2. Tick the cases where it is mandatory.
3. Leave {{pir.cfg_segregacion}} on: nobody marks their own work.
4. Press {{pir.guardar}}.

With {{pir.cfg_nueva_plantilla}} you change the questions for a type of project. Reviews already scheduled keep theirs. How to do one: [Lessons and reviews](manual:lecciones-y-pir).

## If something doesn't work

| What you see | What to do |
|---|---|
| {{issue_types.no_types}} | Press {{issue_types.init_standard}} |
| A task can't be moved to a status | The arrow between the two is missing, or it is only for another role |
| The change doesn't show in another project | Types and statuses belong to each project: repeat it there |
| Someone sees more than they should | They are management, or have their own level in that project |
