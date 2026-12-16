---
titulo: De una avería a un ticket resuelto
resumen: Un cliente pide ayuda en el portal, el equipo la resuelve y el cliente la da por buena.
---
## El ejemplo

A Pedro García, de Acme Industries, no le carga el informe de ventas. Lo cuenta en el portal. Vamos a seguir ese ticket desde que lo abre hasta que queda cerrado y valorado.

| Persona | Papel | Qué hace |
|---|---|---|
| Pedro García | Cliente | Abre el ticket, comprueba la solución y la valora |
| Ana Torres | Jefa de proyecto | Reparte el trabajo |
| Sara Lope | Técnica de soporte | Investiga, contesta y lo arregla |

> [!consejo] Puedes seguirlo con los usuarios de la demo. Ten abiertas dos ventanas del navegador, una con el portal y otra con la aplicación, y verás las dos caras a la vez.

## 1. Pedir ayuda

**Lo hace Pedro, en el portal.**

1. Abre {{portal:nav_support}} y pulsa {{portal:portaldashboard.abrir_ticket}}.
2. En {{portal:portalsupportdesk.tipo_de_ticket}}, elige {{portal:ticket_type_incident}}.
3. Escribe de título «No carga el informe de ventas» y cuenta en la descripción qué hacía y qué ha visto.
4. Elige la {{portal:service_desk.edit_urgency}} y pulsa {{portal:portaldashboard.abrir_ticket}}.

El ticket sale en {{portal:support_tab_tickets}} con su número. Si mientras escribía hubiera visto un artículo con la solución, no habría hecho falta abrirlo.

## 2. Dárselo a alguien

**Lo hace Ana.** Si la empresa tiene reparto automático, el ticket ya llega con persona asignada y este paso sobra.

1. Abre [{{nav.service_desk}}](app:/service-desk) y la pestaña {{service_desk.tab_all}}.
2. Busca el ticket de Acme y púlsalo. Comprueba la prioridad y el plazo.
3. Pulsa {{ticketdetail.reasignar}} y elige a Sara.

Sara recibe un aviso y el ticket aparece en su {{service_desk.tab_queue}}.

## 3. Ponerse con ello

**Lo hace Sara.**

1. En {{service_desk.tab_queue}}, abre el ticket y pulsa {{sd_cfg.qa_start}}.
2. Escribe a Pedro: «Estamos mirándolo. ¿Te pasa con todos los meses o solo con noviembre?».
3. Pulsa {{service_desk.detail_send_comment}}. Pedro recibe la pregunta.

> [!importante] Contesta pronto, aunque todavía no tengas la solución. El primer plazo que cuenta es el de responder.

## 4. Esperar al cliente

**Lo hace Sara.** Sin la respuesta de Pedro no puede seguir, así que lo deja dicho en el ticket.

1. Pulsa {{common.edit}} y pon el estado {{service_desk.status_waiting_client}}. El plazo se para.

**Lo hace Pedro.** En el portal, su ticket pone {{portal:st_pending_client}}.

2. Abre el ticket, escribe «Solo con noviembre» en {{portal:portalsupportdesk.tu_respuesta}} y pulsa {{portal:clientstabs.enviar_respuesta}}.

Al contestar, el ticket vuelve solo a {{service_desk.status_in_progress}} y el plazo sigue contando.

## 5. Arreglarlo y contarlo

**Lo hace Sara.**

1. Para comentar el caso con sus compañeros, marca {{service_desk.internal_note}} antes de enviar. Pedro no lo verá.
2. Apunta lo que ha tardado en {{service_desk.detail_log_time}} y pulsa {{service_desk.detail_add_btn}}.
3. Cuando el informe ya carga, pulsa {{sd_cfg.qa_resolve}}.
4. En {{sd_cfg.qa_resolution}}, escribe qué pasaba y qué ha hecho: «Faltaban datos de un día de noviembre. Los hemos cargado y el informe ya se abre».
5. Pulsa otra vez {{sd_cfg.qa_resolve}}. El ticket queda {{service_desk.status_resolved}} y a Pedro le llega la explicación.

## 6. Comprobar la solución

**Lo hace Pedro.**

1. Abre el ticket en el portal y lee la {{portal:portalsupportdesk.resolucion_del_equipo}}.
2. Prueba el informe.
3. Si funciona, elige una nota del 1 al 5. Si no, cuéntalo en {{portal:portalsupportdesk.tu_respuesta}} y el ticket se vuelve a abrir.

## 7. Cerrar y valorar

Al poner Pedro su nota, el ticket se cierra solo. Si Pedro no dice nada, **Sara** comprueba con él que todo va bien y pulsa {{ticketdetail.cerrar}}; él todavía puede valorarlo después.

La nota queda en el ticket y cuenta en las medidas de satisfacción. Un ticket cerrado ya no admite respuestas.

## Comprueba el resultado

- El ticket está {{service_desk.status_closed}} y tiene escrita la solución.
- Los dos plazos, el de responder y el de resolver, se han cumplido.
- El tiempo de Sara está apuntado.
- Pedro ha puesto su nota.

En [{{nav.support_dashboard}}](app:/support-dashboard) puedes ver cómo va el conjunto de los tickets. Lo abre la plantilla, no los externos.

## Preguntas habituales

### Pedro dice que sigue sin funcionar

Cuando Pedro contesta a un ticket resuelto, desde el portal o por correo, vuelve solo a {{service_desk.status_in_progress}}. Si tu empresa ha desactivado la reapertura en los ajustes, cámbialo tú con {{common.edit}}.

### El problema vuelve una semana después

Si el ticket ya está cerrado, Pedro abre otro y pone el número del anterior. Cuando algo se repite, conviene buscar la causa: lo tienes en [Cambios, problemas y conocimiento](manual:cambios-problemas-y-conocimiento).

### ¿Y si Pedro llama por teléfono?

Abre tú el ticket y pon a Pedro como contacto, con su correo. El resto del camino es igual. Está explicado en [Tickets](manual:tickets).

### ¿Quién puede hacer cada paso?

Cualquiera de la plantilla puede atender, resolver y cerrar. Los externos, solo los tickets que les toquen. La nota solo la pone el cliente que abrió el ticket.

### La solución sirve para más gente

Escríbela como artículo. La próxima vez, al cliente le saldrá antes de abrir el ticket.
