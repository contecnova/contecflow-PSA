---
titulo: Configurar el Service Desk
resumen: Qué se puede pedir, en cuánto tiempo hay que responder, quién recibe cada ticket y qué hace sola la aplicación.
---
## Antes de empezar

- Casi todo lo cambia dirección. Los calendarios y el diseñador de flujos, también los jefes de proyecto.
- Jefes de proyecto, jefes de equipo y RR. HH. pueden crear respuestas rápidas. Los modelos de cambio estándar los lleva quien gestiona el Service Desk.

Para ponerlo en marcha hacen falta cuatro cosas, en este orden: calendario, plazos, grupos y catálogo.

## Primero: el horario en que cuenta el plazo

Un ticket del viernes por la tarde no debe vencer el sábado.

1. Abre [{{ajustes.s_sla_calendars}}](app:/settings/sla-calendars) y pulsa {{slacalendars.nuevo_calendario}}.
2. Pon el nombre, la zona horaria, el {{sla_calendars_page.inicio_jornada}} y el {{sla_calendars_page.fin_jornada}}.
3. Marca los {{slacalendars.dias_laborables}} y deja puesto {{sla_calendars_page.cuenta_festivos_empresa}}.
4. Pulsa {{sla_calendars_page.crear_calendario}}. En {{sla_calendars_page.festivos}} añades los que falten.

Compruébalo con {{sla_calendars_page.verificar_fecha}}: escribe un festivo y dirá {{sla_calendars_page.no_laborable}}.

## Los plazos y el reparto

Lo demás está en [{{ajustes.s_sd}}](app:/settings/sd), por pestañas.

### Fijar los plazos

1. En {{sd_cfg.cfg_tab_sla}}, pulsa {{sd_cfg.cfg_sla_new}}.
2. Escribe las horas para responder y para resolver de cada prioridad, y elige el calendario.
3. Marca {{service_desk.sla_default_policy}} y pulsa {{common.save}}.

Los tickets nuevos salen ya con su fecha límite; los que estaban abiertos conservan la suya. Si un cliente ha contratado otros plazos, crea otra política y usa {{sd_cfg.sla_assign}}.

![Las políticas de plazos](captura:admin-service-desk-plazos)

### Crear los grupos y repartir

1. En {{sd_cfg.cfg_tab_groups}}, pulsa {{sd_cfg.cfg_group_new}} y añade a su gente con {{sd_cfg.cfg_add_member}}.
2. En {{sd_cfg.cfg_tab_routing}}, pulsa {{service_desk.routing_new_title}}.
3. Pon la condición, por ejemplo la palabra «nómina», y la acción {{queueandrouting.act_assign_group}}: RR. HH.
4. Pulsa {{queueandrouting.crear_regla}}. El próximo ticket con esa palabra va directo al grupo.

### Montar el catálogo

1. En {{sd_cfg.cfg_tab_catalog}}, crea una categoría y, dentro, pulsa {{sd_cfg.cfg_svc_new}}: «Portátil nuevo».
2. Pon su prioridad y sus horas. Marca {{sd_cfg.svc_visible}} si lo pueden pedir los clientes.
3. Si alguien debe autorizarlo, marca {{service_desk.svc_requires_approval}} y elige quién.
4. En {{sd_cfg.ff_tasks}}, escribe los pasos: comprar, preparar, entregar. Cuando estén todos hechos, la petición se cierra sola.

### Aprovisionar un servicio solo

Para que un servicio haga cosas solo cuando se lanza sobre un ticket.

1. En {{sd_cfg.cfg_tab_catalog}}, pulsa {{sd_cfg.aprov_boton}} en la fila del servicio.
2. Enciende {{sd_cfg.aprov_activo}}. Con {{sd_cfg.aprov_avisar}}, el historial del ticket deja constancia.
3. En {{sd_cfg.aprov_pasos}}, elige un tipo en {{sd_cfg.aprov_nuevo_paso}} y pulsa {{sd_cfg.aprov_anadir}}. Se rellenan aquí tres tipos: un comentario ({{sd_cfg.aprov_comentario}}), un cambio de estado ({{sd_cfg.aprov_estado}}) y asignar un grupo, que eliges de la lista por su nombre ({{sd_cfg.aprov_grupo}}).
4. Los pasos se hacen en el orden de la lista. La papelera quita uno.
5. Pulsa {{common.save}}.

Los pasos de sistemas externos no se editan aquí: se ven por su nombre y se conservan tal cual, o se quitan. Su configuración está en la integración.

Para lanzarlo a mano sobre un ticket que viene de ese servicio, abre su ficha y pulsa {{sd_cfg.aprov_ejecutar}}: te dice qué pasos se harán antes de ejecutarlos y, al acabar, cuántos salieron bien y cuántos con error.

## Qué hay en las demás pestañas

| Pestaña | Para qué |
|---|---|
| {{sd_mercado.tab_sla_reglas}} | Plazos distintos según servicio, tipo o cliente, y cuánto tiempo tiene cada grupo para su parte |
| {{sd_mercado.tab_ciclos}} | Estados propios para un tipo de ticket |
| {{sd_mercado.tab_canales}} | Ver si el correo, el chat o el teléfono están listos |
| {{sd_cfg.tab_escalation}} | Avisar o subir la prioridad si un ticket se atasca |
| {{sd_cfg.tab_notifications}} | Cambiar los textos que reciben clientes y técnicos, en cada idioma |
| {{sd_cfg.tab_mail}} | Que los correos a soporte se conviertan en tickets. {{sd_cfg.mail_test}} dice si funciona |
| {{sd_cfg.tab_monitoring}} | Que las alertas de vuestros servidores abran incidencias |
| {{sd_cfg.tab_oncall}} | Quién está de guardia y cuándo |
| {{sd_cfg.tab_status_page}} | La página pública donde los clientes ven si todo funciona |
| {{sd_cfg.cfg_tab_templates}} | Tickets con los datos ya rellenos |
| {{sd_cfg.cfg_tab_canned}} | Textos que se repiten al contestar |
| {{service_desk.tab_announcements}} | Avisar de un mantenimiento a técnicos y clientes |

Cada pestaña se guarda por separado y se aplica a lo que ocurra desde entonces.

En {{sd_cfg.tab_status_page}}, abre un servicio para contar cómo va una avería: elige la {{sd_cfg.sp_fase}}, escribe el texto y pulsa {{sd_cfg.sp_publicar_novedad}}. Las plantillas que apagaste vuelven con {{sd_cfg.ver_inactivas}} y {{sd_cfg.reactivar}}. Un turno de guardia no se edita: quítalo y pon otro.

### Cambiar los campos del alta de ticket

Lo hace quien administra el Service desk.

1. En el formulario para crear un ticket, pulsa {{createticket.wizard_campos}}.
2. Arriba salen los campos actuales. Cambia la etiqueta de cada uno y marca {{createticket.campo_obligatorio}} si hay que rellenarlo. En un desplegable, cambia las {{createticket.opciones_campo}}, separadas por comas. La papelera quita el campo.
3. Con {{createticket.contexto_cmdb}} y {{createticket.contexto_cliente}} eliges qué datos se sugieren al crear el ticket.
4. Si quieres, escribe el {{createticket.motivo_cambio}} y pulsa {{common.save}}.

Cada vez que guardas queda una versión, que puedes restaurar más abajo en el mismo asistente. El tipo de cada campo no se cambia.

## Lo que se hace solo

### {{ajustes.s_sd_workflows}}

Para encadenar pasos: avisar, esperar, pedir aprobación. Pulsa {{ajustes.abrir}} en [este apartado](app:/settings/sd-workflows), dibuja el recorrido y publícalo. Hasta entonces no actúa.

### {{ajustes.s_sd_agente}}

Lee los tickets nuevos y propone qué hacer. Necesita [inteligencia artificial](manual:admin-ia-e-idiomas).

1. Abre [{{ajustes.s_sd_agente}}](app:/settings/sd-agente) y enciéndelo.
2. Déjalo en el modo que solo propone durante unas semanas y mira si acierta.
3. Solo entonces cambia al modo que actúa solo, con una {{sd_mercado.umbral_resolver}} alta, como 0,9.

En {{sd_mercado.agente_titulo}} → {{sd_mercado.agente_playbooks}} pulsa el nombre de un playbook para ver qué palabras y categorías lo activan, hasta qué prioridad actúa y sus pasos. Los de serie solo se ven; los propios los edita quien administra el service desk.

### {{ajustes.s_sd_autorresolucion}}

Contesta dudas ya resueltas antes. En [este apartado](app:/settings/sd-autorresolucion) decides cuánta seguridad necesita para responder sola, cuánto tiene el cliente para decir que no le sirvió y a las cuántas horas se cierra. La confianza para resolver tiene que ser mayor que la de sugerir.

### {{ajustes.s_sd_voz}}

En [este apartado](app:/settings/sd-voz) escribes el {{sd.voice.greeting}} del teléfono, el {{sd.voice.dtmf_menu}} («pulse 1 para incidencias») y las palabras con que reconoce el motivo. Pulsa {{voiceagent.guardar_configuracion}}: la siguiente llamada ya lo usa.

## {{ajustes.s_sd_cambios_estandar}}

Cambios rutinarios que no necesitan pasar por el comité cada vez, como renovar un certificado.

1. Abre [{{ajustes.s_sd_cambios_estandar}}](app:/settings/sd-cambios-estandar) y pulsa {{cambios_estandar.proponer}}.
2. Escribe el {{cambios_estandar.procedimiento}}, cómo deshacerlo y el {{cambios_estandar.riesgo_maximo}}.
3. Di a qué equipos o servicios se puede aplicar y pulsa {{cambios_estandar.guardar}}.
4. El comité lo aprueba con {{cambios_estandar.aprobar}}.

Desde entonces se puede elegir al abrir un cambio. Si editas el procedimiento, hay que aprobarlo otra vez.

## {{ajustes.s_cmdb_software}}

De dónde salen los avisos de fallos de seguridad y cuántos días hay para corregirlos.

1. Abre [{{ajustes.s_cmdb_software}}](app:/settings/cmdb-software) y activa una fuente en {{sw.cfg_fuentes}}.
2. Pulsa {{sw.cfg_probar}}.
3. En {{sw.cfg_plazos}}, pon los días de cada gravedad. En {{sw.cfg_ticket_desde}}, desde cuál se abre un ticket.
4. Pulsa {{common.save}}.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| Un ticket sin fecha límite | No hay política por defecto: marca una |
| Un ticket va al grupo equivocado | Las reglas se miran por orden: pon antes la más concreta |
| No entra ningún correo | Pulsa {{sd_cfg.mail_test}} y revisa {{sd_cfg.mail_log}} |
| El agente no hace nada | Falta encenderlo, o no hay proveedor de inteligencia artificial |
| {{cambios_estandar.caducado}} | Revisa el modelo y vuelve a aprobarlo |
