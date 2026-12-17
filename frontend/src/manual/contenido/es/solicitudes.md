---
titulo: Solicitudes de demanda
resumen: Pide algo a tu empresa con su formulario, sigue en qué fase está y decide las solicitudes que te tocan.
---
## Antes de empezar

Una solicitud es una petición que alguien tiene que estudiar antes de hacerse: una mejora, una compra, un acceso o una idea de proyecto. Cada tipo tiene su formulario y sus fases, y los prepara dirección en [Ajustes › Flujos de demanda](app:/settings/demanda).

Para una avería o una duda, abre mejor un ticket en el [Service Desk](app:/service-desk).

## Pedir algo

Luis quiere proponer que los pedidos de Acme Industries entren solos en el sistema.

1. Abre [Solicitudes](app:/demand) y pulsa {{demanda.nueva_solicitud}}.
2. Elige el {{demanda.tipo}}. El formulario cambia según lo que elijas.
3. Escribe un {{demanda.campo_titulo}} que se entienda solo: «Automatizar los pedidos de Acme».
4. Si te pregunta {{demanda.sobre_que}}, elígelo: un proyecto, un servicio o nada en concreto.
5. Rellena los campos con asterisco.
6. Pulsa {{demanda.enviar}}.

Sale el aviso {{demanda.enviada}} y tu petición aparece en {{demanda.mis_solicitudes}} con su código.

![El formulario de una solicitud nueva](captura:solicitudes-nueva)

> [!consejo] Si te falta un dato, pulsa {{demanda.guardar_borrador}}. Nadie la ve hasta que la envías.

## Seguir tu solicitud

1. En {{demanda.mis_solicitudes}}, pulsa el código o el título.
2. Mira {{demanda.fases}}: la {{demanda.fase_actual}} sale destacada y dice quién tiene que decidir.
3. En {{demanda.tab_comentarios}} puedes preguntar o añadir información.

| Estado | Qué significa |
|---|---|
| {{demanda.estado_draft}} | Aún no la has enviado |
| {{demanda.estado_in_progress}} | Está pasando por sus fases |
| {{demanda.estado_pending_info}} | Te han pedido algo: te toca a ti |
| {{demanda.estado_approved}} | Le han dicho que sí |
| {{demanda.estado_rejected}} | Le han dicho que no. El motivo queda escrito |
| {{demanda.estado_done}} | Aprobada y puesta en marcha |

Si ya no la necesitas, ábrela, pulsa {{demanda.retirar}} y escribe el motivo. Solo puedes retirar las tuyas.

Las cifras de arriba filtran la lista al pulsarlas.

## Contestar cuando te piden información

1. Abre la solicitud en estado {{demanda.estado_pending_info}} y lee qué te piden.
2. Completa la {{demanda.tab_ficha}} y pulsa {{demanda.guardar_ficha}}, o contesta en {{demanda.tab_comentarios}} con {{demanda.enviar_comentario}}.

## Decidir una solicitud

Ana tiene que estudiar la petición de Luis.

1. En [Solicitudes](app:/demand), marca {{demanda.pendientes_para_mi}} para ver solo las que esperan tu decisión.
2. Ábrela y lee la {{demanda.tab_ficha}}. Si tu fase te pide datos, rellénalos y pulsa {{demanda.guardar_ficha}}.
3. Decide con los botones de la fase:

| Botón | Para qué |
|---|---|
| {{demanda.dec_approve}} o {{demanda.dec_complete}} | Pasa a la fase siguiente |
| {{demanda.dec_request_info}} | Se la devuelves a quien la pidió para que aclare algo |
| {{demanda.dec_return}} | Vuelve a una fase anterior |
| {{demanda.dec_hold}} | La dejas parada por ahora |
| {{demanda.dec_reject}} | Se acaba aquí |

Para rechazar, devolver o pedir información hay que escribir una {{demanda.justificacion}}. Al acabar sale {{demanda.decision_registrada}} y la solicitud deja de estar entre tus pendientes.

> [!importante] Nadie decide lo que ha pedido. Si la solicitud es tuya, tiene que hacerlo otra persona.

## Ponerla en marcha

**Lo hacen dirección y jefes de proyecto.** Con la solicitud aprobada, la pestaña {{demanda.tab_ejecutar}} la convierte en trabajo: un proyecto nuevo o lo que permita su flujo. Si el flujo ya la lleva a algún sitio al aprobarse, como a la cartera, no hay que hacer nada más y la pestaña no deja repetirlo. Tienes un ejemplo completo en [De una idea a un proyecto](manual:flujo-idea-a-proyecto).

Lo que se haya creado sale como enlace en la solicitud: púlsalo para abrir el proyecto o la tarea.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No aparece ningún tipo de solicitud | Dirección aún no los ha preparado. Pídeselo |
| {{demanda.faltan_para_enviar}} | Busca los campos con asterisco. Mientras, puedes guardar el borrador |
| No te salen botones para decidir | No te toca a ti esa fase, o la solicitud es tuya |
| {{demanda.sin_solicitudes}} y sabes que las hay | Quita los filtros de estado, fase y tipo |
