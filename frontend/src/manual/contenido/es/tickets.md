---
titulo: Tickets
resumen: Abre, atiende y resuelve incidencias y peticiones sin que se pase el plazo.
---
## Antes de empezar

Todo el mundo puede abrir y atender tickets. Los externos solo ven los suyos.

Cada ticket lleva dos plazos, el de responder y el de resolver. Los pone la política del cliente, que configura dirección en [Configurar el Service Desk](manual:admin-service-desk).

## Encontrar lo que te toca

1. Abre [{{nav.service_desk}}](app:/service-desk). En {{service_desk.tab_queue}} está lo que tienes asignado.
2. Para ver lo de los demás, abre {{service_desk.tab_all}}. Puedes filtrar por prioridad, estado y tipo, y cambiar de lista a tablero.
3. Pulsa un ticket. Se abre al lado, con su conversación y sus plazos.

![Tickets de la empresa](captura:tickets-lista)

El plazo te dice por dónde empezar: {{sd_cfg.sla_ok}}, {{sd_cfg.sla_at_risk}} o {{sd_cfg.sla_breached}}.

Las personas, el cliente, el proyecto y el equipo afectado que salen en el ticket se abren al pulsarlos. Si copias la dirección de la página, quien la abra verá el mismo ticket y los mismos filtros.

## Abrir un ticket

Ejemplo: te llaman de Acme Industries porque no les carga un informe.

1. Pulsa {{service_desk.new_ticket}}.
2. En {{service_desk.ticket_type}}, elige {{service_desk.type_incident}} si algo falla o {{service_desk.type_service_request}} si piden algo.
3. Escribe el {{service_desk.ticket_title}} y la {{common.description}}: qué pasa, desde cuándo y a quién afecta.
4. Elige la {{service_desk.edit_urgency}} y el {{service_desk.edit_impact}}. La pantalla te sugiere una prioridad: pulsa {{createticket.aplicar_sugerida}} si te parece bien.
5. Elige el {{createticket.cliente}} y el {{sd_cfg.req_contact}}. Si la persona no está en la lista, escribe su nombre y su correo.
6. Pulsa {{service_desk.ticket_create_btn}}. Aparece con su número y sus plazos.

![Ventana para abrir un ticket](captura:tickets-nuevo)

> [!importante] Sin el correo de quien lo pide, el cliente no recibe ningún aviso.

## Atenderlo

1. Abre el ticket y pulsa {{sd_cfg.qa_start}}. Los demás ven que ya te ocupas tú.
2. Escribe en la conversación y pulsa {{service_desk.detail_send_comment}}. Si el cliente tiene correo, le llega.
3. Para hablar solo con tu equipo, marca {{service_desk.internal_note}} antes de enviar. El cliente no la ve nunca.
4. Apunta lo que has tardado en {{service_desk.detail_log_time}}, di si es {{sd_cfg.time_billable}} y pulsa {{service_desk.detail_add_btn}}. Un mensaje te dice si ha pasado a tu hoja de horas.

Para contestar antes, {{ticketdetail.respuestas_rapidas}} pega un texto ya preparado y {{sd_cfg.ai_suggest}} propone un borrador con IA. Repásalo siempre antes de mandarlo.

### Si no depende de ti

| Qué pasa | Qué hacer |
|---|---|
| Le toca a otra persona | Pulsa {{ticketdetail.reasignar}} y elígela. Recibe un aviso |
| Necesitas más nivel | Pulsa {{sd_cfg.qa_escalate}} |
| Esperas al cliente | Pulsa {{common.edit}} y pon el estado {{service_desk.status_waiting_client}}. El plazo se para |
| Esperas a un proveedor | Pon el estado {{service_desk.status_pending_third}}. Cuando conteste, pulsa {{sd_cfg.uc_vendor_responded}} |
| Ya puedes seguir | Pulsa {{service_desk.qa_back_to_previous}} |

### Corregir el tiempo

En cada apunte tuyo puedes pulsar {{soporte88.tiempo_editar}} o {{soporte88.tiempo_quitar}}. Si pone {{soporte88.tiempo_en_partes}}, corrígelo en [tus horas](manual:registrar-horas).

## Resolverlo y cerrarlo

1. Pulsa {{sd_cfg.qa_resolve}}.
2. Escribe {{sd_cfg.qa_resolution}}. Hazlo para el cliente: es el texto que recibe por correo.
3. Pulsa otra vez {{sd_cfg.qa_resolve}}. El ticket queda {{service_desk.status_resolved}}.
4. Cuando el cliente lo dé por bueno, pulsa {{ticketdetail.cerrar}}.

Si la solución puede servir a otros, pulsa {{soporte88.convertir_en_articulo}}. Se crea un borrador con el problema y cómo lo arreglaste.

## Juntar o separar tickets

- **Dos tickets son el mismo problema:** abre el que quieres conservar, escribe el número del otro en {{sd_cfg.m_title}} y pulsa {{sd_cfg.m_do}}. No se puede deshacer.
- **Un ticket trae dos problemas:** pulsa {{service_desk.qa_split}}, escribe el título del nuevo y pulsa {{service_desk.split_create_btn}}.
- **Te interesa uno que lleva otra persona:** pulsa {{sd_cfg.w_follow}} y recibirás sus avisos.
- **Dos tickets tienen relación, pero son distintos:** pulsa {{soporte88.vincular}}, di qué los une y busca el otro. Cada uno enlazará con el otro.

## Aprobar una petición

Algunos servicios necesitan un visto bueno antes de empezar. Si te toca darlo, verás la pestaña {{sd_cfg.apr_tab}}. Abre el ticket y pulsa {{sd_cfg.apr_approve}}, o {{sd_cfg.apr_reject}} con el motivo: lo recibe quien lo pidió.

## Ver cómo va el soporte

[{{nav.support_dashboard}}](app:/support-dashboard) reúne los tickets abiertos y resueltos, el tiempo medio y los plazos incumplidos, también por persona. En {{sd_mercado.tab_mi_panel}}, dentro del Service Desk, puedes montar tu propio resumen con {{sd_mercado.personalizar}}.

Pulsa una cifra, una barra o una persona para ver los tickets que hay detrás.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| Un ticket pendiente de aprobación | No se puede empezar hasta que la persona indicada decida |
| El tiempo se queda en el ticket y no pasa a tus horas | Lee el motivo del mensaje y apúntalo a mano en [Registrar horas](manual:registrar-horas) |
| La sugerencia de respuesta falla | La IA no está disponible: usa una respuesta rápida o escríbela tú |
| No ves la pestaña {{service_desk.tab_changes}} ni {{service_desk.tab_problems}} | Son para la gente de la empresa, no para externos |
