---
titulo: Setting up the Service Desk
resumen: What can be requested, how quickly you must respond, who receives each ticket and what the application does on its own.
---
## Before you start

- Management changes almost everything. Calendars and the workflow designer, project managers too.
- Project managers, team leads and HR can create canned replies. Standard change models are handled by whoever manages the Service Desk.

To get it running you need four things, in this order: calendar, deadlines, groups and catalogue.

## First: the hours in which the deadline counts

A ticket from Friday afternoon shouldn't expire on Saturday.

1. Open [{{ajustes.s_sla_calendars}}](app:/settings/sla-calendars) and press {{slacalendars.nuevo_calendario}}.
2. Enter the name, the time zone, the {{sla_calendars_page.inicio_jornada}} and the {{sla_calendars_page.fin_jornada}}.
3. Tick the {{slacalendars.dias_laborables}} and leave {{sla_calendars_page.cuenta_festivos_empresa}} on.
4. Press {{sla_calendars_page.crear_calendario}}. Under {{sla_calendars_page.festivos}} you add any that are missing.

Check it with {{sla_calendars_page.verificar_fecha}}: type a holiday and it will say {{sla_calendars_page.no_laborable}}.

## Deadlines and assignment

The rest is in [{{ajustes.s_sd}}](app:/settings/sd), in tabs.

### Setting the deadlines

1. In {{sd_cfg.cfg_tab_sla}}, press {{sd_cfg.cfg_sla_new}}.
2. Type the hours to respond and to resolve for each priority, and choose the calendar.
3. Tick {{service_desk.sla_default_policy}} and press {{common.save}}.

New tickets now come with their due date; those already open keep theirs. If a client has contracted other deadlines, create another policy and use {{sd_cfg.sla_assign}}.

![The deadline policies](captura:admin-service-desk-plazos)

### Creating the groups and assigning

1. In {{sd_cfg.cfg_tab_groups}}, press {{sd_cfg.cfg_group_new}} and add its people with {{sd_cfg.cfg_add_member}}.
2. In {{sd_cfg.cfg_tab_routing}}, press {{service_desk.routing_new_title}}.
3. Set the condition, for example the word "nómina" (payroll), and the action {{queueandrouting.act_assign_group}}: HR.
4. Press {{queueandrouting.crear_regla}}. The next ticket with that word goes straight to the group.

### Building the catalogue

1. In {{sd_cfg.cfg_tab_catalog}}, create a category and, inside it, press {{sd_cfg.cfg_svc_new}}: "New laptop".
2. Set its priority and its hours. Tick {{sd_cfg.svc_visible}} if clients can request it.
3. If someone must authorise it, tick {{service_desk.svc_requires_approval}} and choose who.
4. In {{sd_cfg.ff_tasks}}, write the steps: buy, prepare, deliver. When all are done, the request closes by itself.

### Provisioning a service automatically

So that a service does things on its own when it is launched on a ticket.

1. In {{sd_cfg.cfg_tab_catalog}}, click {{sd_cfg.aprov_boton}} on the service's row.
2. Turn on {{sd_cfg.aprov_activo}}. With {{sd_cfg.aprov_avisar}}, the ticket history keeps a record.
3. In {{sd_cfg.aprov_pasos}}, choose a type in {{sd_cfg.aprov_nuevo_paso}} and click {{sd_cfg.aprov_anadir}}. Three types are filled in here: a comment ({{sd_cfg.aprov_comentario}}), a status change ({{sd_cfg.aprov_estado}}) and assigning a group, which you choose from the list by name ({{sd_cfg.aprov_grupo}}).
4. The steps run in the order of the list. The bin removes one.
5. Click {{common.save}}.

Steps from external systems are not edited here: they are shown by name and kept as they are, or removed. Their settings are in the integration.

To run it by hand on a ticket that comes from that service, open the ticket and click {{sd_cfg.aprov_ejecutar}}: it tells you which steps will run before running them and, when it finishes, how many succeeded and how many failed.

## What's in the other tabs

| Tab | What it is for |
|---|---|
| {{sd_mercado.tab_sla_reglas}} | Different deadlines by service, type or client, and how long each group has for its part |
| {{sd_mercado.tab_ciclos}} | Custom statuses for a type of ticket |
| {{sd_mercado.tab_canales}} | Seeing whether email, chat or phone are ready |
| {{sd_cfg.tab_escalation}} | Warning or raising the priority if a ticket gets stuck |
| {{sd_cfg.tab_notifications}} | Changing the texts that clients and technicians receive, in each language |
| {{sd_cfg.tab_mail}} | Turning emails to support into tickets. {{sd_cfg.mail_test}} tells you whether it works |
| {{sd_cfg.tab_monitoring}} | Having your servers' alerts open incidents |
| {{sd_cfg.tab_oncall}} | Who is on call and when |
| {{sd_cfg.tab_status_page}} | The public page where clients see whether everything is working |
| {{sd_cfg.cfg_tab_templates}} | Tickets with the data already filled in |
| {{sd_cfg.cfg_tab_canned}} | Texts that are repeated when replying |
| {{service_desk.tab_announcements}} | Announcing maintenance to technicians and clients |

Each tab is saved separately and applies to whatever happens from then on.

In {{sd_cfg.tab_status_page}}, open a service to say how an outage is going: choose the {{sd_cfg.sp_fase}}, write the text and press {{sd_cfg.sp_publicar_novedad}}. Templates you switched off come back with {{sd_cfg.ver_inactivas}} and {{sd_cfg.reactivar}}. An on-call shift cannot be edited: remove it and add another.

### Changing the fields of the ticket form

This is done by whoever administers the Service desk.

1. In the form to create a ticket, click {{createticket.wizard_campos}}.
2. The current fields appear at the top. Change each one's label and tick {{createticket.campo_obligatorio}} if it must be filled in. In a drop-down, change the {{createticket.opciones_campo}}, separated by commas. The bin removes the field.
3. With {{createticket.contexto_cmdb}} and {{createticket.contexto_cliente}} you choose what data is suggested when creating the ticket.
4. If you want, write the {{createticket.motivo_cambio}} and click {{common.save}}.

Every time you save, a version is kept, which you can restore further down in the same wizard. The type of each field cannot be changed.

## What happens on its own

### {{ajustes.s_sd_workflows}}

For chaining steps: notify, wait, ask for approval. Press {{ajustes.abrir}} in [this section](app:/settings/sd-workflows), draw the route and publish it. Until then it does nothing.

### {{ajustes.s_sd_agente}}

It reads new tickets and proposes what to do. It needs [artificial intelligence](manual:admin-ia-e-idiomas).

1. Open [{{ajustes.s_sd_agente}}](app:/settings/sd-agente) and turn it on.
2. Leave it in the mode that only proposes for a few weeks and see whether it gets it right.
3. Only then switch to the mode that acts on its own, with a high {{sd_mercado.umbral_resolver}}, such as 0.9.

In {{sd_mercado.agente_titulo}} → {{sd_mercado.agente_playbooks}}, click a playbook's name to see which words and categories trigger it, up to which priority it acts and its steps. Built-in ones can only be viewed; your own are edited by whoever administers the service desk.

### {{ajustes.s_sd_autorresolucion}}

It answers questions that were already resolved before. In [this section](app:/settings/sd-autorresolucion) you decide how sure it must be to answer on its own, how long the client has to say it didn't help and after how many hours it closes. The confidence to resolve has to be higher than the one to suggest.

### {{ajustes.s_sd_voz}}

In [this section](app:/settings/sd-voz) you type the phone {{sd.voice.greeting}}, the {{sd.voice.dtmf_menu}} ("press 1 for incidents") and the words it uses to recognise the reason. Press {{voiceagent.guardar_configuracion}}: the next call already uses it.

## {{ajustes.s_sd_cambios_estandar}}

Routine changes that don't need to go through the committee every time, such as renewing a certificate.

1. Open [{{ajustes.s_sd_cambios_estandar}}](app:/settings/sd-cambios-estandar) and press {{cambios_estandar.proponer}}.
2. Type the {{cambios_estandar.procedimiento}}, how to undo it and the {{cambios_estandar.riesgo_maximo}}.
3. Say which teams or services it can be applied to and press {{cambios_estandar.guardar}}.
4. The committee approves it with {{cambios_estandar.aprobar}}.

From then on it can be chosen when opening a change. If you edit the procedure, it has to be approved again.

## {{ajustes.s_cmdb_software}}

Where security-flaw notices come from and how many days there are to fix them.

1. Open [{{ajustes.s_cmdb_software}}](app:/settings/cmdb-software) and activate a source under {{sw.cfg_fuentes}}.
2. Press {{sw.cfg_probar}}.
3. Under {{sw.cfg_plazos}}, set the days for each severity. Under {{sw.cfg_ticket_desde}}, from which one a ticket is opened.
4. Press {{common.save}}.

## If something doesn't work

| What you see | What to do |
|---|---|
| A ticket with no due date | There is no default policy: tick one |
| A ticket goes to the wrong group | Rules are checked in order: put the most specific one first |
| No email comes in | Press {{sd_cfg.mail_test}} and check {{sd_cfg.mail_log}} |
| The agent does nothing | It needs to be turned on, or there is no artificial intelligence provider |
| {{cambios_estandar.caducado}} | Review the model and approve it again |
