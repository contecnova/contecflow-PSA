---
titulo: Changes, problems and knowledge
resumen: Plan changes with their approval, find the cause of what keeps happening and write down how to fix it.
---
## Before you start

Everything is in tabs of [{{nav.service_desk}}](app:/service-desk). The whole company can view it, but not everyone can do the same things:

| You want to | Tab | Who can |
|---|---|---|
| Change something in a system | {{service_desk.tab_changes}} | Management records and moves it; the change board votes |
| Report a serious outage | {{service_desk.tab_mi}} | Management, project managers, team leads and HR |
| Find the cause of a recurring failure | {{service_desk.tab_problems}} | Management |
| Explain how to fix something | {{service_desk.tab_kb}} | Anyone in the company writes; whoever reviews publishes |

## Recording a change

Example: upgrading Acme Industries' server on a Saturday.

1. In {{service_desk.tab_changes}}, press {{changemanagement.nuevo_change_request_2}}.
2. Enter the title and choose the {{changemanagement.tipo_de_cambio}} and the {{changemanagement.riesgo}}. If it is standard, also choose its model from the catalogue.
3. Enter the {{changemanagement.inicio_planificado}}, the {{changemanagement.fin_planificado}} and how long the service will be down.
4. Fill in the {{changemanagement.plan_de_implementacion}}, the {{changemanagement.plan_de_pruebas}} and the {{changemanagement.plan_de_rollback}}: how you go back if it goes wrong.
5. Tick the {{sd_cfg.chg_affected_cis}} and press {{changemanagement.crear_change_request}}.

![Change requests](captura:cambios-problemas-y-conocimiento-cambios)

Before setting the date, look at the {{sd_cfg.chg_calendar}} and the {{sd_cfg.chg_blackouts}}: while a freeze lasts, only emergency changes are scheduled.

## Taking it through to the end

1. In the list, press {{changemanagement.act_enviar_revision}} and then {{changemanagement.act_enviar_cab}}.
2. Each member of the board opens the change and, in {{sd_cfg.chg_cab}}, presses {{sd_cfg.chg_vote_yes}} or {{sd_cfg.chg_vote_no}}. To vote against, you have to enter the reason.
3. Once it is approved, press {{changemanagement.act_programar}}.
4. On the day of the change, press {{changemanagement.act_iniciar}} and, when finished, {{changemanagement.act_implementado}}.
5. Check that everything works and press {{changemanagement.act_cerrar_exito}} or {{changemanagement.act_cerrar_fallo}}.

If in the end it is not done, management opens the change and presses {{soporte88.cancelar_cambio}}. It is not deleted: it stays on record as cancelled.

## Declaring a major incident

It is for when something important has gone down and people need to be mobilised right away.

1. In {{service_desk.tab_mi}}, press {{service_desk.mi_declare_btn}}.
2. Enter the {{service_desk.mi_title_lbl}}, the {{service_desk.mi_severity_lbl}} and the {{service_desk.mi_impact_lbl}}: who it affects and what they cannot do.
3. Save it. Whoever is on call is notified and it is under way, with the person leading it.

### Following it until it is fixed

Press the incident to see its impact, who is handling it and its tickets. Management corrects it and, when it is over, presses {{soporte88.mi_resolver}} and explains what happened. If the failure comes back, {{soporte88.mi_reabrir}}.

## Investigating a problem

An incident is a failure; a problem is the cause of several. If three clients complain about the same thing, open one.

1. In {{service_desk.tab_problems}}, press {{itsmknowledge.nuevo_problema}}, describe what keeps recurring and press {{itsmknowledge.crear_problema}}.
2. Press {{sd_mercado.gestionar}} and, in {{sd_mercado.prob_incidentes}}, link the affected tickets.
3. Press {{itsmknowledge.rca}} and follow the wizard, which keeps asking questions until it reaches the origin.
4. If you know the cause but do not have the fix yet, write the temporary workaround and press {{itsmknowledge.promover_ke}}.

The problem moves to {{service_desk.tab_kedb}}: whoever handles another identical ticket will know how to get by. It cannot be moved without a temporary workaround. If you correct the problem later, it is corrected there too.

The whole company can see problems, whether or not someone is in charge of them. Do not write passwords or private data.

If you linked a ticket that had nothing to do with it, press {{soporte88.desvincular}}. The ticket stays where it was.

## Writing an article

1. In {{service_desk.tab_kb}}, press {{itsmknowledge.nuevo_articulo}}.
2. Write a title with the words someone searching for it would use, and the content, step by step.
3. Tick {{itsmknowledge.visible_en_el_portal_cliente}} if it is also useful to clients, and press {{itsmknowledge.crear_articulo}}.
4. Press {{sd_cfg.kb_submit}}. The reviewer is notified and presses {{sd_cfg.kb_publish}} or {{sd_cfg.kb_return}}, explaining what needs changing.

![Knowledge base](captura:cambios-problemas-y-conocimiento-articulos)

Public articles are suggested to clients when they are about to open a ticket. Each time one answers their question, the article gains one avoided ticket.

### Knowing what is still to be written

In {{itsmknowledge.vista_calidad}} are the {{itsmknowledge.sin_respuesta}}: what someone searched for and did not find. Press {{itsmknowledge.responder}} if you know how to answer them, or {{itsmknowledge.descartar}}.

### Going back to an earlier version

Open the article and press {{soporte88.versiones}}. Read the one you are looking for and press {{soporte88.recuperar}}. The current one is not lost: it stays in the list.

## If something goes wrong

| What you see | What to do |
|---|---|
| You do not see the button to create a change or a problem | Only management records them: pass the details to them |
| {{changemanagement.sin_modelos_estandar}} | It will have to go through the board, like any other change |
| You cannot vote on a change | You are not on that change's board, or you have already voted |
| You do not see the button to publish an article | It is published by whoever reviews and, if the company requires review, never by the author |
| Your article has gone back to draft | Read the reviewer's note, correct it and send it again |
