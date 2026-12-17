---
titulo: Meetings and calendar
resumen: Record or bring in a meeting, get the summary and the tasks, make the minutes and see your dates in the calendar.
---
## Before you start

The assistant listens to the meeting, writes it out and extracts the summary, the decisions and the actions. You only see your own meetings. If you are going to record, tell all the attendees first: it is mandatory.

## Recording a meeting

Ana and Luis meet Acme Industries to settle the delivery schedule. Luis records.

1. Open [Meeting Assistant](app:/meetings-ai) and press {{reuniones.grabar}}.
2. Enter a {{reuniones.campo.titulo}}: “Acme delivery schedule”.
3. In {{reuniones.grabador.fuente}}, choose {{reuniones.grabador.microfono}} if you are in a room, or {{reuniones.grabador.pestana}} if the meeting is in the browser.
4. Tell everyone and tick {{reuniones.grabador.he_avisado}}.
5. Press {{reuniones.grabador.empezar}}.
6. When it ends, press {{reuniones.grabador.terminar}}.

{{reuniones.grabador.terminada}} appears. When the analysis is done, the meeting changes to {{reuniones.estado.lista}}.

![The meetings and their summaries](captura:reuniones-y-calendario-lista)

## Bringing in a meeting that has already happened

- **You have the text:** press {{reuniones.pegar_transcripcion}}, give it a title, paste what was said and press {{reuniones.pegar.procesar}}. It works better if each line starts with the name of the person speaking.
- **It was on Teams, Zoom or Meet:** press {{reuniones.traer}}, paste the meeting link and press {{reuniones.importar.traer}}.
- **It has not started yet and you want an assistant to follow it:** press {{reuniones.invitar_bot}}, paste the link and choose when it joins.

## Turning what was agreed into tasks

1. Choose the meeting in the list and read the {{reuniones.detalle.resumen}}.
2. In the actions, choose the {{reuniones.acciones.proyecto_tareas}}.
3. Check the owner and the date of each action. The AI can make mistakes.
4. Press {{reuniones.acciones.crear_tarea}} on the ones that are right, or {{reuniones.acciones.crear_todas}}.

The tasks appear in [Tasks](app:/tasks). If something is a client's problem, press {{reuniones.acciones.crear_ticket}}.

If the AI has worded an action badly, press {{reuniones.editar_texto_accion}} and correct it before creating the task. Afterwards, the action links to the task or ticket that came out of it.

## Making the minutes and searching what was said

- {{reuniones.detalle.generar_acta}} creates the minutes and saves them in [Documents](app:/documents).
- {{reuniones.detalle.enviar_al_cuaderno}} copies the summary and the actions into your notebook.
- In {{reuniones.preguntar.titulo}}, type “What date was agreed?” and press {{reuniones.preguntar.enviar}}. It answers only with what was said.

Once the minutes exist, {{reuniones.abrir_acta}} takes you to them.

## Seeing your dates in the calendar

1. Open the [Calendar](app:/calendar) with its icon in the top bar.
2. Change month with the arrows. {{calendar.today}} takes you back to the current month.
3. Use {{calendar.filter_label}} to keep just one thing.

You will see {{calendar.type_task}}, {{calendar.type_milestone}}, {{calendar.type_sprint}} and {{calendar.type_absence}}, each on its day. An absence takes up every day it lasts.

![The month's calendar](captura:reuniones-y-calendario-mes)

> [!consejo] The calendar only shows dates. To change them, go to the task, the sprint or the absence.

Press an event to open what is behind it: the task, the milestone, the sprint or the absence. If a day has many, press the number of extra ones and you will see them all.

## Being on a video call

Calls are started from [chat](manual:chat). Inside you have {{call.mute}}, {{call.turn_off_camera}}, {{call.share_screen}}, {{call.raise_hand}} and {{call.captions}}. {{call.leave}} takes only you out; {{call.end_for_all}} closes it for everyone.

If someone switches on the meeting assistant, it will ask you. With {{reuniones.llamada.no_consiento}}, your voice is not recorded.

## If something goes wrong

| What you see | What to do |
|---|---|
| You cannot start recording | You have not ticked that you told the attendees |
| Nothing can be heard in the recording | The browser does not have permission for the microphone. Give it and record again |
| The meeting is not analysed | Someone's consent is missing. Look at its participants |
| You cannot invite the assistant | Your company does not have it switched on. Record yourself or paste the transcript |
| {{reuniones.acciones.vacio}} | Create the task by hand in [Tasks](app:/tasks) |
| You delete a meeting by mistake | It cannot be recovered. The tasks you had already created stay |
