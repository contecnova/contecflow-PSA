---
titulo: Reuniones y calendario
resumen: Graba o trae una reunión, saca el resumen y las tareas, haz el acta y mira tus fechas en el calendario.
---
## Antes de empezar

El asistente escucha la reunión, la escribe y saca el resumen, las decisiones y las acciones. Solo ves las reuniones tuyas. Si vas a grabar, avisa antes a todos los asistentes: es obligatorio.

## Grabar una reunión

Ana y Luis se reúnen con Acme Industries para cerrar el calendario de entregas. Graba Luis.

1. Abre [Reuniones](app:/meetings-ai) y pulsa {{reuniones.grabar}}.
2. Escribe un {{reuniones.campo.titulo}}: «Calendario de entregas de Acme».
3. En {{reuniones.grabador.fuente}}, elige {{reuniones.grabador.microfono}} si estáis en una sala, o {{reuniones.grabador.pestana}} si la reunión es en el navegador.
4. Avisa a todos y marca {{reuniones.grabador.he_avisado}}.
5. Pulsa {{reuniones.grabador.empezar}}.
6. Al acabar, pulsa {{reuniones.grabador.terminar}}.

Sale {{reuniones.grabador.terminada}}. Cuando acaba el análisis, la reunión pasa a {{reuniones.estado.lista}}.

![Las reuniones y sus resúmenes](captura:reuniones-y-calendario-lista)

## Traer una reunión que ya ha pasado

- **Tienes el texto:** pulsa {{reuniones.pegar_transcripcion}}, ponle título, pega lo que se dijo y pulsa {{reuniones.pegar.procesar}}. Sale mejor si cada línea empieza por el nombre de quien habla.
- **Fue en Teams, Zoom o Meet:** pulsa {{reuniones.traer}}, pega el enlace de la reunión y pulsa {{reuniones.importar.traer}}.
- **Aún no ha empezado y quieres que la siga un asistente:** pulsa {{reuniones.invitar_bot}}, pega el enlace y elige cuándo entra.

## Convertir lo acordado en tareas

1. Elige la reunión en la lista y lee el {{reuniones.detalle.resumen}}.
2. En las acciones, elige el {{reuniones.acciones.proyecto_tareas}}.
3. Comprueba el responsable y la fecha de cada acción. La IA puede equivocarse.
4. Pulsa {{reuniones.acciones.crear_tarea}} en las que valgan, o {{reuniones.acciones.crear_todas}}.

Las tareas salen en [Tareas](app:/tasks). Si algo es un problema del cliente, pulsa {{reuniones.acciones.crear_ticket}}.

Si la IA ha escrito mal una acción, pulsa {{reuniones.editar_texto_accion}} y corrígela antes de crear la tarea. Después, la acción enlaza con la tarea o el ticket que ha salido de ella.

## Hacer el acta y buscar lo que se dijo

- {{reuniones.detalle.generar_acta}} crea el acta y la guarda en [Documentos](app:/documents).
- {{reuniones.detalle.enviar_al_cuaderno}} copia el resumen y las acciones en tu cuaderno.
- En {{reuniones.preguntar.titulo}}, escribe «¿Qué fecha se acordó?» y pulsa {{reuniones.preguntar.enviar}}. Responde solo con lo que se dijo.

Cuando el acta ya existe, {{reuniones.abrir_acta}} te lleva a ella.

## Ver tus fechas en el calendario

1. Abre el [Calendario](app:/calendar) con su icono de la barra de arriba.
2. Cambia de mes con las flechas. {{calendar.today}} te devuelve al mes actual.
3. Usa {{calendar.filter_label}} para quedarte con una sola cosa.

Verás {{calendar.type_task}}, {{calendar.type_milestone}}, {{calendar.type_sprint}} y {{calendar.type_absence}}, cada cosa en su día. Una ausencia ocupa todos los días que dura.

![El calendario del mes](captura:reuniones-y-calendario-mes)

> [!consejo] El calendario solo enseña fechas. Para cambiarlas, ve a la tarea, al sprint o a la ausencia.

Pulsa un evento para abrir lo que hay detrás: la tarea, el hito, el sprint o la ausencia. Si un día tiene muchos, pulsa el número que sobra y los verás todos.

## Estar en una videollamada

Las llamadas se empiezan desde el [chat](manual:chat). Dentro tienes {{call.mute}}, {{call.turn_off_camera}}, {{call.share_screen}}, {{call.raise_hand}} y {{call.captions}}. {{call.leave}} te saca solo a ti; {{call.end_for_all}} la cierra para todos.

Si alguien activa el asistente de reuniones, te preguntará. Con {{reuniones.llamada.no_consiento}}, tu voz no se graba.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No puedes empezar a grabar | Falta marcar que has avisado a los asistentes |
| No se oye nada en la grabación | El navegador no tiene permiso para el micrófono. Dáselo y vuelve a grabar |
| La reunión no se analiza | Falta el consentimiento de alguien. Mira sus participantes |
| No puedes invitar al asistente | Tu empresa no lo tiene activado. Graba tú o pega la transcripción |
| {{reuniones.acciones.vacio}} | Crea la tarea a mano en [Tareas](app:/tasks) |
| Borras una reunión por error | No se recupera. Las tareas que ya habías creado se quedan |
