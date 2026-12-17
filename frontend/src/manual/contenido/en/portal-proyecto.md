---
titulo: Your project
resumen: See how it is going, test what we deliver, sign what needs your approval and ask for changes.
---
## Before you start

Anyone can look. To sign, request changes or see the budget you need a permission, which your contact person gives you. Yours are in [{{portal:profile_title}}](portal:profile), under {{portal:portal_perfil.mi_acceso}}.

## Knowing how it is going

1. Open [{{portal:pv.nav_proyecto}}](portal:proyecto). You will see what is {{portal:pv.roadmap_entregado}}, what is {{portal:pv.roadmap_en_curso}} and what comes {{portal:pv.roadmap_proximo}}.
2. If a delivery has {{portal:pv.ver_demo}}, press it to see it working.
3. Further down are the {{portal:pv.riesgos}}, explained without jargon.
4. If you can see the budget, compare the {{portal:pv.horas_consumidas}} with those planned and look at the {{portal:pv.prevision_al_cierre}}.

![How the project is going](captura:portal-proyecto-en-vivo)

The dates for each milestone and each delivery are in [{{portal:nav_roadmap}}](portal:roadmap).

Press a milestone or a delivery to read what it involves and its dates.

## Testing a delivery

Before treating something as finished, we ask you to test it. Example: Pedro García, from Acme Industries, checks the sales portal.

1. Open [{{portal:nav_uat}}](portal:uat) and press the pending test.
2. Press {{portal:portaladvanced.abrir_entorno}}. It is a copy for testing: it does not affect your real work.
3. Follow each of the {{portal:portaladvanced.casos_de_prueba}} and mark {{portal:pas_tc_passed}} or {{portal:pas_tc_failed}}.
4. If something fails, press {{portal:portaladvanced.reportar_incidencia}} and say what you did and what you expected to see.
5. Write anything else you want to add in {{portal:portaladvanced.notas_para_el_equipo}}.
6. Press {{portal:pas_approve}}. If you have marked any failure, the button becomes {{portal:pas_approve_with_notes}}. If it cannot be accepted like that, press {{portal:aus.rechazar}}.

> [!importante] The marks are saved when you submit the result. If you leave halfway, you will have to enter them again.

The failures you have reported stay in the test, with their status: that way you know which ones are already fixed.

## Signing an approval

Quotes, changes, milestones, minutes and go-live are signed in a single place.

1. Open [{{portal:pv.nav_aprobaciones}}](portal:aprobaciones). In {{portal:pv.pendientes}} is what is waiting for a reply, with its deadline.
2. Press {{portal:pv.aprobar}}.
3. Enter your name and job title, and tick the box by which you agree to sign on behalf of your company.
4. Press {{portal:pv.aprobar_y_firmar}}.

To say no, press {{portal:pv.rechazar}} and explain the reason: the team reads it in order to correct things. Everything decided is kept in {{portal:pv.historial}}, with who signed it and when.

![Pending approvals](captura:portal-proyecto-aprobaciones)

Before signing, press the request to read all of it. In those already decided you will see who signed.

## Asking for something new

1. Open [{{portal:nav_requests}}](portal:requests) and press {{portal:dem_nueva}}.
2. Choose the {{portal:dem_tipo}} and the {{portal:dem_proyecto}}.
3. Enter the {{portal:dem_titulo}} and complete the required fields.
4. Press {{portal:dem_enviar}}. If you are missing some information, press {{portal:dem_guardar_borrador}} and carry on another day.

When you open the request you see what stage it is at. You can comment and attach documents at any time.

| What you see | What to do |
|---|---|
| {{portal:dem_estado_pending_info}} | Press {{portal:dem_aportar_informacion}}, complete what is missing and press {{portal:dem_reenviar}} |
| A step {{portal:dem_paso_pendiente_tuyo}} | It is for you to decide: approve, ask for changes or reject with the reason |
| You no longer need it | Press {{portal:dem_retirar}} |

If you see the {{portal:dem_tab_clasicas}} tab, that is where the usual requests are. When we give them a price and a deadline, press {{portal:portaladvanced.aprobar_presupuesto}} or {{portal:aus.rechazar}}.

## Voting for what you need most

In [{{portal:pv.nav_votaciones}}](portal:votaciones) are your company's requests. Press the vote button on the ones that matter most to you: it helps us prioritise the work. Each person has one vote per request; if you press again, it is removed.

## Meeting the team

1. Open [{{portal:ps.ag.nav}}](portal:reuniones) and the {{portal:ps.ag.pestana_reservar}} tab.
2. Choose {{portal:ps.ag.con_quien}}, {{portal:ps.ag.cuando}} and enter the {{portal:ps.ag.motivo}}.
3. Press {{portal:ps.ag.reservar}}. It stays as {{portal:ps.ag.reserva_solicitada}} until the team accepts it.

In {{portal:ps.ag.pestana_pasadas}} you have what was decided at each meeting and its tasks.

## If something goes wrong

| What you see | What to do |
|---|---|
| You cannot sign an approval | You are missing the permission: ask your contact person |
| {{portal:pas_fr_empty_cannot}} | Have someone at your company who does have it do it |
| {{portal:ps.ag.sin_huecos}} | Choose another person or write via [{{portal:nav_messages}}](portal:messages) |
| The budget does not appear | That is normal if you do not have permission to see it |
