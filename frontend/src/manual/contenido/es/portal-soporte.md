---
titulo: Pedir ayuda
resumen: Abre un ticket, sigue cómo va, habla con una persona y consulta si hay alguna avería.
---
## Antes de empezar

Cada problema o petición es un ticket: tiene un número y toda su conversación junta. Así no se pierde nada, aunque cambie la persona que te atiende.

| Lo que necesitas | Dónde |
|---|---|
| Algo falla o quieres pedir algo | [{{portal:nav_support}}](portal:support) |
| Hablar del proyecto con el equipo | [{{portal:nav_messages}}](portal:messages) |
| Saber si hay una avería general | [{{portal:pv.nav_estado}}](portal:estado) |
| Preguntar por tu cuenta, tus proyectos o tus tickets | El icono {{portal:asis.abrir}}, arriba a la derecha |

## Abrir un ticket

Ejemplo: a Pedro no le carga un informe.

1. Abre [{{portal:nav_support}}](portal:support) y pulsa {{portal:portaldashboard.abrir_ticket}}.
2. Si lo que pides está en {{portal:portalsupportdesk.servicio_del_catalogo}}, elígelo.
3. En {{portal:portalsupportdesk.tipo_de_ticket}}, elige {{portal:ticket_type_incident}} si algo falla, {{portal:ticket_type_request}} si pides algo o {{portal:ticket_type_question}} si es una duda.
4. Escribe el {{portal:portalsupportdesk.titulo}} y la {{portal:portalsupportdesk.descripcion}}: qué hacías, qué ha salido y desde cuándo.
5. Elige la {{portal:service_desk.edit_urgency}} y el {{portal:cmdb.impact}}: si te pasa solo a ti, a tu departamento o a toda la empresa.
6. Pulsa {{portal:portaldashboard.abrir_ticket}}.

El ticket aparece en {{portal:support_tab_tickets}} con su número.

![Tus tickets](captura:portal-soporte-tickets)

Mientras escribes pueden salir artículos con la solución. Si uno te sirve, pulsa {{portal:sd_cfg.kb_solved}} y no hará falta abrir nada.

> [!consejo] Si tu trabajo está parado, dilo en el título y elige la urgencia más alta. Es lo primero que miramos.

## Seguir un ticket

1. En {{portal:support_tab_tickets}}, pulsa el ticket. Verás quién lo lleva y para cuándo se espera la solución.
2. Para añadir algo, escribe en {{portal:portalsupportdesk.tu_respuesta}} y pulsa {{portal:clientstabs.enviar_respuesta}}.

| Estado | Qué significa |
|---|---|
| {{portal:st_in_progress}} | Estamos con ello |
| {{portal:st_pending_client}} | Nos falta un dato tuyo. Hasta que contestes no podemos seguir |
| {{portal:sd_cfg.apr_portal_pending}} | Alguien tiene que autorizar la petición |
| {{portal:st_resolved}} | Creemos que está arreglado: compruébalo |
| {{portal:st_closed}} | Terminado |

## Cuando te decimos que está resuelto

1. Abre el ticket y lee la {{portal:portalsupportdesk.resolucion_del_equipo}}.
2. Compruébalo en tu ordenador.
3. Si funciona, puntúa la atención del 1 al 5. Con eso el ticket queda cerrado.
4. Si sigue fallando, cuéntalo en {{portal:portalsupportdesk.tu_respuesta}} y envíalo: el ticket se vuelve a abrir y lo retomamos.

> [!importante] Un ticket cerrado ya no admite respuestas. Si el problema vuelve, abre otro y pon el número del anterior.

## Hablar con alguien ahora

Tienes dos formas:

- **{{portal:asis.titulo}}:** contesta al momento desde cualquier página. Lo explicamos abajo.
- **{{portal:sdm_chat}}:** en [{{portal:nav_support}}](portal:support), pulsa {{portal:sdm_hablar_persona}} y te atenderá alguien del equipo.

Si te llamamos por el portal, saldrá el aviso con {{portal:governedconversations.aceptar}} y {{portal:governedconversations.rechazar}}. Ninguna llamada se graba sin que tú digas que sí.

## Ver averías y avisos

- En [{{portal:pv.nav_estado}}](portal:estado) se ve si cada servicio funciona, las {{portal:pv.incidencias_en_curso}} y los {{portal:pv.mantenimientos_proximos}}.
- En [{{portal:ps.al.nav}}](portal:alertas) te avisamos de lo que afecta a tu seguridad. Lee {{portal:ps.al.que_hacer}}, hazlo y pulsa {{portal:ps.al.medida_aplicada}}. Si solo es informativa, basta con {{portal:ps.al.marcar_leida}}.

![Estado de tus servicios](captura:portal-soporte-estado)

Pulsa una incidencia tuya para abrir su ticket. Las que ha abierto otra persona solo se ven por el nombre.

## Preguntar al asistente

El {{portal:asis.titulo}} está en la barra de arriba, en todas las páginas. Contesta solo con los datos de tu empresa.

1. Pulsa el icono {{portal:asis.abrir}}. Se abre un panel a la derecha.
2. Escribe tu pregunta, por ejemplo: «¿cuántas incidencias tuvimos este mes?», «¿cómo va el ticket 1234?» o «¿cómo va el proyecto de la web?».
3. La respuesta trae fichas con los datos y, si viene de la base de conocimiento, los artículos en que se apoya.
4. Si te propone pedir algo del catálogo o crear una petición, no hace nada hasta que pulses {{portal:sdm_si_pedir}} o {{portal:pv.crear_peticion}}. Si no lo quieres, pulsa {{portal:sdm_no}}.
5. Marca con 👍 o 👎 si la respuesta te ha servido. Nos ayuda a mejorarla.
6. Si prefieres a una persona, pulsa {{portal:sdm_hablar_persona}}: se abre el {{portal:sdm_chat}} con lo que ya has preguntado.

La conversación se mantiene aunque cambies de página. Para empezar otra, pulsa {{portal:portalaichatwidget.nueva_conversacion}}.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| El botón de abrir el ticket está apagado | Faltan el título o la descripción |
| {{portal:asis.no_entiendo}} | Pregúntalo de otra manera, pulsa {{portal:sdm_hablar_persona}} o abre un ticket |
| No encuentras el ticket de un compañero | Pídele el número: en tu lista salen los tuyos |
| Tu chat no tiene respuesta | Abre un ticket: no se pierde y te avisamos por correo |
