---
titulo: Tu día y tus avisos
resumen: Mira qué tienes pendiente, atiende tus avisos y encuentra cualquier cosa desde la barra de arriba.
---
## Antes de empezar

No hace falta preparar nada: cada persona ve su propio trabajo y solo los avisos que le tocan. Si entras como Luis, verás las tareas, las horas y los gastos de Luis.

## Ver cómo llevas el día

1. Abre [Mi panel de trabajo](app:/work-dashboard).
2. Mira las tarjetas de arriba: tareas abiertas y vencidas, horas de la semana y del mes, aprobaciones y gastos.
3. Si tienes tareas pasadas de fecha, pulsa {{work_dashboard.action_review_overdue}}. Se abre la lista con esas tareas.
4. Baja hasta {{work_dashboard.section_activity_summary}} para ver qué queda pendiente en total.

En {{work_dashboard.section_hours_trend}} se ve cuántas horas has apuntado cada mes. Si usas el [cuaderno](manual:cuaderno), en {{work_dashboard.section_notebook}} salen las casillas que aún no has marcado.

Cuando no queda nada por atender, el resumen dice {{work_dashboard.all_in_order_title}}.

Las horas de las tarjetas son la cifra oficial de la empresa, la misma que en los informes. Si una tarjeta dice {{dashkit.cifra_del_panel}}, la cifra sale del propio panel: es correcta, pero no es la oficial. Avisa a dirección si te extraña.

![El panel de Luis, con sus tareas y sus horas](captura:mi-dia-y-avisos-panel)

## Atender un aviso

El número de la campana son los avisos sin leer.

1. Pulsa la campana de la barra de arriba.
2. Pulsa el aviso. Se abre lo que lo ha causado, por ejemplo la tarea que te acaban de asignar, y el aviso queda leído.
3. Para verlos todos, pulsa {{campana.ver_todas}}.

La campana baja su número en cuanto lees un aviso. Los avisos nuevos llegan solos, sin recargar la página.

## Repasar la bandeja de entrada

1. Abre la [Bandeja de entrada](app:/inbox).
2. Recorre las pestañas. El número de cada una dice cuánto tienes pendiente.
3. En {{inbox.tab_notifications}}, elige {{pagina_notif.sin_leer}} y pulsa {{notifications.mark_all_read}} cuando hayas terminado.

| Pestaña | Qué encuentras |
|---|---|
| {{inbox.tab_notifications}} | Tareas asignadas, plazos, respuestas y decisiones sobre lo que has pedido |
| {{inbox.tab_mentions}} | Los comentarios en los que alguien te nombra |
| {{inbox.tab_approvals}} | Lo que espera tu decisión. Está explicado en [Aprobaciones](manual:aprobaciones) |
| {{inbox.tab_processes}} | Los pasos de procesos que te tocan |
| {{inbox.tab_notebook}} | Las casillas pendientes y las etiquetas de tus notas |
| {{inbox.tab_pir}} | Las revisiones que tienes que rellenar o aprobar |

![La bandeja de entrada, con sus pestañas](captura:mi-dia-y-avisos-bandeja)

Cada aviso abre lo que lo ha causado: púlsalo. Las cifras de arriba también se pulsan y dejan en la lista solo esos avisos.

## Responder cuando te mencionan

1. En la bandeja, abre {{inbox.tab_mentions}}.
2. Lee el comentario y pulsa {{mentions.mark_read}}.
3. Para contestar, abre la tarea o el ticket del que habla y escribe en sus comentarios.

Para mencionar tú a alguien, escribe @ y su correo en cualquier comentario: por ejemplo, `@ana.torres@example.com`. Le llegará un aviso.

Si te nombran en una tarea o en un ticket, {{mentions.ver_hilo}} abre los comentarios ahí mismo. El nombre de la tarea o del ticket lleva a su ficha.

## Buscar cualquier cosa

1. Pulsa el icono de búsqueda de la barra o las teclas Ctrl + K.
2. Escribe al menos dos letras: el nombre de un proyecto, una tarea, un ticket o una persona.
3. Pulsa el resultado. Solo salen cosas a las que tienes acceso.

> [!consejo] Pulsa la tecla `?` para ver todos los atajos. Por ejemplo, G y después T abre las tareas.

## Crear algo rápido

El botón {{quickcreatemenu.crear_nuevo}} de la barra ofrece lo que puedes dar de alta: horas, un ticket, un gasto… Elige una opción y se abre su pantalla con el formulario.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{work_dashboard.no_hours_data}} | Todavía no has apuntado horas. Empieza por [Registrar tus horas](manual:registrar-horas) |
| Al final del día no te llega ningún aviso | Revisa qué avisos tienes activados en [Tu cuenta](manual:mi-cuenta) |
| {{pagina_notif.desconectado}} en las notificaciones | Se ha cortado la conexión. Recarga la página |
| Falta una pestaña en la bandeja | Tu papel no usa esa parte de la aplicación |
| La búsqueda no encuentra un proyecto | No estás en su equipo: pide a su responsable que te añada |
