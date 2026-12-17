---
titulo: Demand requests
resumen: Ask your company for something using its form, follow which phase it is in and decide the requests that are yours.
---
## Before you start

A request is something someone has to study before it is done: an improvement, a purchase, an access or a project idea. Each type has its own form and phases, and management prepares them in [Settings › Demand flows](app:/settings/demanda).

For a fault or a question, it is better to open a ticket in the [Service Desk](app:/service-desk).

## Asking for something

Luis wants to propose that Acme Industries' orders go into the system by themselves.

1. Open [Demand](app:/demand) and press {{demanda.nueva_solicitud}}.
2. Choose the {{demanda.tipo}}. The form changes according to what you choose.
3. Enter a {{demanda.campo_titulo}} that makes sense on its own: “Automate Acme's orders”.
4. If it asks {{demanda.sobre_que}}, choose it: a project, a service or nothing in particular.
5. Fill in the fields with an asterisk.
6. Press {{demanda.enviar}}.

The notice {{demanda.enviada}} appears and your request shows up in {{demanda.mis_solicitudes}} with its code.

![The form for a new request](captura:solicitudes-nueva)

> [!consejo] If you are missing something, press {{demanda.guardar_borrador}}. Nobody sees it until you submit it.

## Following your request

1. In {{demanda.mis_solicitudes}}, press the code or the title.
2. Look at {{demanda.fases}}: the {{demanda.fase_actual}} is highlighted and says who has to decide.
3. In {{demanda.tab_comentarios}} you can ask questions or add information.

| Status | What it means |
|---|---|
| {{demanda.estado_draft}} | You have not submitted it yet |
| {{demanda.estado_in_progress}} | It is going through its phases |
| {{demanda.estado_pending_info}} | You have been asked for something: it is your turn |
| {{demanda.estado_approved}} | The answer was yes |
| {{demanda.estado_rejected}} | The answer was no. The reason is written down |
| {{demanda.estado_done}} | Approved and under way |

If you no longer need it, open it, press {{demanda.retirar}} and write the reason. You can only withdraw your own.

The figures at the top filter the list when you press them.

## Replying when you are asked for information

1. Open the request in {{demanda.estado_pending_info}} status and read what you are asked.
2. Complete the {{demanda.tab_ficha}} and press {{demanda.guardar_ficha}}, or reply in {{demanda.tab_comentarios}} with {{demanda.enviar_comentario}}.

## Deciding a request

Ana has to study Luis's request.

1. In [Demand](app:/demand), tick {{demanda.pendientes_para_mi}} to see only those waiting for your decision.
2. Open it and read the {{demanda.tab_ficha}}. If your phase asks for data, fill it in and press {{demanda.guardar_ficha}}.
3. Decide with the phase's buttons:

| Button | What it is for |
|---|---|
| {{demanda.dec_approve}} or {{demanda.dec_complete}} | It moves to the next phase |
| {{demanda.dec_request_info}} | You send it back to whoever asked so they clarify something |
| {{demanda.dec_return}} | It goes back to an earlier phase |
| {{demanda.dec_hold}} | You leave it stopped for now |
| {{demanda.dec_reject}} | It ends here |

To reject, return or request information, you have to write a {{demanda.justificacion}}. When you finish, {{demanda.decision_registrada}} appears and the request is no longer among your pending items.

> [!importante] Nobody decides what they have asked for. If the request is yours, someone else has to do it.

## Putting it into action

**Done by management and project managers.** With the request approved, the {{demanda.tab_ejecutar}} tab turns it into work: a new project or whatever its flow allows. If the flow already takes it somewhere when it is approved, such as the portfolio, there is nothing more to do and the tab does not let you repeat it. There is a complete example in [From an idea to a project](manual:flujo-idea-a-proyecto).

Whatever has been created shows as a link in the request: press it to open the project or the task.

## If something goes wrong

| What you see | What to do |
|---|---|
| No request type appears | Management has not prepared them yet. Ask them |
| {{demanda.faltan_para_enviar}} | Look for the fields with an asterisk. Meanwhile, you can save the draft |
| You get no buttons to decide | That phase is not yours, or the request is yours |
| {{demanda.sin_solicitudes}} and you know there are some | Remove the status, phase and type filters |
