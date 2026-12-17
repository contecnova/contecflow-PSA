---
titulo: Lessons and reviews
resumen: Keep what you have learned and review whether a change or a project turned out as expected.
---
## Before you start

- A **lesson** records something worth repeating or avoiding. Anyone can write one.
- A **PIR** is the review carried out once a change or a project has finished: did it work? It is assigned to you and you get a notice.

## Writing a lesson

On Acme Industries' online shop, the product data arrived late and there was a rush. Luis wants it not to happen again.

1. Open [Lessons](app:/lessons) and press {{lec.nueva}}.
2. Enter the title: “Ask for the client's data before starting”.
3. Choose the type: {{lec.tipo_evitar}} or {{lec.tipo_repetir}}.
4. Describe {{lec.que_paso}} and the {{lec.causa}}. Talk about facts, not who is to blame.
5. In {{lec.recomendacion}}, write what to do next time.
6. Press {{lec.enviar_revision}}. If something is missing, press {{lec.guardar_borrador}}.

The lesson gets a code and becomes {{lec.estado_en_revision}}. When a manager presses {{lec.validar}}, it becomes {{lec.estado_validada}} and is recommended on other similar jobs.

![Lessons learned](captura:lecciones-y-pir-lecciones)

> [!consejo] {{lec.tab_pendientes}} has the closed projects, sprints and incidents that still have no lesson. Press {{lec.capturar}}: part of the data comes already filled in.

## Making use of what is already known

1. Before starting a job, search [Lessons](app:/lessons) by topic.
2. Open one and read the recommendation.
3. Say whether it helped: {{lec.uso_util}}, {{lec.uso_aplicada}} or {{lec.uso_no_aplica}}. You can do it in the lesson itself or wherever it is suggested, and change your mind later. That shows which ones really help.

{{lec.tab_acciones}} has what needs to be done to improve. Tick {{lec.solo_mias}} to see your pending tasks. Open the lesson and press an action to change its owner, date or outcome.

## Filling in a PIR

Two weeks ago Acme's payment gateway was changed. It is Luis's turn to review how it went.

1. Open [PIR reviews](app:/pir). {{pir.mis_pir}} has the ones waiting for you.
2. Open it and answer the {{pir.criterios}} and the {{pir.preguntas}}.
3. Say whether the objectives were met and choose the {{pir.resultado}}.
4. If it is a change, say whether it had to be rolled back. This is required.
5. Write the {{pir.resumen}}: what went well and what did not, in a few lines.
6. If there is something to fix, press {{pir.anadir_accion}}, with an owner and a date.
7. Press {{pir.guardar}} and then {{pir.enviar}}.

The review changes to {{pir.estado_enviado}} and whoever approves it gets a notice.

![Your reviews](captura:lecciones-y-pir-revisiones)

You can also record before-and-after indicators, link the tickets it caused or create a lesson from the same page.

## Approving a PIR

**Done by management, project managers and team leads.**

1. Open the review from {{pir.mis_pir}}.
2. Check that the answers are backed by facts.
3. Press {{pir.aprobar}}. If something is missing, press {{pir.devolver}} and explain what.
4. When the actions are on track, press {{pir.cerrar}}.

> [!importante] If you did or led the work, your company may require someone else to approve it.

Managers also have the {{pir.informes}} tab: it shows how many reviews are done on time and how many changes go well.

To see which closed changes are still waiting for their review, open {{service_desk.tab_changes}} in [{{nav.service_desk}}](app:/service-desk) and press the {{pir.cab_con_pir_pendiente}} figure. The list opens already filtered by date; clear the date checkbox to see earlier ones too.

## If something goes wrong

| What you see | What to do |
|---|---|
| You cannot submit the PIR | A required answer is missing. It is almost always the outcome or the rollback |
| It says {{pir.estado_vencido}} | The date has passed. Do it as soon as you can: it can still be submitted |
| It has been returned to you | Read the comment, complete what it asks for and submit it again |
| You cannot approve it | You took part in the work. Someone else has to do it |
| You cannot find an old lesson | Change the status filter to {{lec.estado_archivada}} |
