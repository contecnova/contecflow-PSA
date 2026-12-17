---
titulo: Automations and processes
resumen: Have the application notify and act on its own, and run the company's procedures step by step.
---
## Before you start

| | Automation | Process |
|---|---|---|
| What it is | A rule: if this happens, do that | A procedure with several steps and people |
| Example | When an invoice is sent, notify Carlos | Onboarding a supplier: request, review, approval |
| Who sees it | Management, project managers, team leads and HR | All internal staff |
| Who creates it | The same | Management and project managers |

## Creating an automation

Ana wants Carlos to find out when an invoice is sent.

1. Open [Automations](app:/automations) and press {{automations.new_rule_btn}}.
2. Type the {{automations.rule_name_lbl}}: "Notify of sent invoices".
3. In {{automations.trigger_lbl}}, choose what sets it off: an invoice being sent.
4. If you only want some cases, press {{automations.add_condition}} and fill in {{automations.field_lbl}}, {{automations.operator_lbl}} and {{automations.value_lbl}}. For example, only those over €5,000.
5. In {{automations.action_lbl}}, choose to notify a person and say who.
6. Press {{automations.create_rule_btn}}.

The rule appears in the list, active.

![The automation rules](captura:automatizaciones-y-procesos-reglas)

### Testing it before you rely on it

Press {{automations.try_btn}} on the rule. It tells you what it would do, without sending or changing anything. Afterwards, under {{automations.history_btn}}, you will see each time it really fired and whether it failed.

> [!consejo] {{automations.templates_btn}} brings ready-made rules. Choose one, change what you need and save it.

### Repeating something at a fixed time

Choose the scheduled trigger and, in {{automations.cron_preset}}, how often. {{automations.next_run}} confirms when it is due. It may be a few minutes late.

With {{automations.pause_btn}} you stop it without deleting it.

### Combining conditions

With {{automations.anadir_grupo}} you put several together: for example, that the amount is over €5,000 **and** the client is Acme **or** Globex. When you edit the rule you can change each group.

## Doing your step in a process

Luis has to review a supplier's onboarding.

1. Open [BPM Processes](app:/bpm), {{bpm.ejecucion}} view. What is yours is in {{bpm.mi_bandeja}}.
2. Press the step's name to see what is asked and what the others have done.
3. Press {{bpm.completar}}. If it is an approval, the button is {{bpm.decidir}}.
4. Fill in what it asks. If there are several paths, choose one in {{bpm.elige_salida}}.
5. Confirm.

You see {{bpm.paso_completado}} and the procedure passes to the next person.

## Starting a process

**Management and project managers do this.**

1. In {{bpm.catalogo}}, find the process and press {{bpm.ver_diagrama}}. Read it: each box is a step.
2. Press {{bpm.iniciar}}.
3. If the process needs data, type it, one per line: `importe=500`.

It appears in {{bpm.instancias}}. Open it to see where it is. From there you can {{bpm.reasignar}} a step to another person, or {{bpm.cancelar_instancia}}, which can't be undone.

Many processes start on their own: the approval ones, for example, when someone asks for something.

## Drawing a new process

1. Press {{bpm.nuevo_proceso}}, type the name, category, owner and deadline, and press {{bpm.crear_y_disenar}}.
2. Drag the pieces onto the drawing: a start, a box per step and an end. Join them with arrows.
3. Press each box and say who does it in {{bpm.props_asignar_a}} (a specific person) or in {{bpm.props_grupos}} (a role, and whoever can takes it). If it is an approval, mark it.
4. Press {{bpm.guardar_diseno}}.
5. Press {{bpm.probar}}: it walks through the drawing without doing anything for real and tells you whether it reaches the end.
6. In {{bpm.versiones}}, press {{bpm.publicar}}. New procedures will use that version; those already under way continue with theirs.

Processes that come from another screen, such as approvals or Service Desk ones, are only viewed here. {{bpm_flujos.abrir_editor}} takes you to where they are changed.

### Finding where it gets stuck

In {{bpm.metricas}}, look at {{bpm.cuellos_de_botella}} and {{bpm.instancias_atascadas}}. If a step always waits, put more people on it or remove it.

### Changing the details or starting from a copy

{{bpm.editar_datos}} changes the name, the owner or the deadline without touching the drawing. {{bpm.duplicar}} creates another identical process, for you to adapt.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{automations.simulation_off}} | Ask whoever administers to turn them on |
| The rule doesn't fire | Check that it is active and that its conditions are met. Calendar ones take a few minutes |
| The rule shows {{automations.exec_status_error}} | Read the result. If it sends messages to another tool, it may need to be [connected](manual:admin-integraciones) |
| {{bpm.no_ejecutable_titulo}} | The list says what is missing: usually a start or a box with no outgoing arrow |
| {{bpm.bandeja_vacia}} | You have no pending steps. Approvals are in [Approvals](app:/approvals) |
| {{bpm.leyenda_incidente}} on a step | Fix what the message says and press {{bpm.reintentar}} |
