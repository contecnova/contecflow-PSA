---
titulo: Planificar el trabajo
resumen: Divide un proyecto en épicas y sprints, ordena las tareas, colócalas en el Gantt y comprueba si llegas a tiempo.
---
## Antes de empezar

Todo el equipo puede ver la planificación. La cambian dirección y jefes de proyecto; los jefes de equipo pueden llevar los sprints. Las [tareas](manual:tareas) tienen que existir: aquí se ordenan.

| Para qué | Dónde |
|---|---|
| Agrupar tareas en bloques grandes | [Épicas](app:/epics) |
| Decidir qué se hace en las próximas semanas | [Sprints](app:/sprints) |
| Ver las fechas y mover el trabajo | [Gantt](app:/gantt) |
| Decir qué va antes de qué | [Dependencias](app:/dependencies) |

En todas, lo primero es elegir el proyecto.

## Dividir el proyecto en épicas

Ana planifica la tienda en línea de Acme Industries.

1. Abre [Épicas](app:/epics), elige el proyecto y pulsa {{epics.new_epic}}.
2. Escribe el {{epics.title_label}}: «Catálogo de productos».
3. Pon la {{epics.start_date}} y la {{epics.end_date}}, y guarda.
4. Pulsa la épica y, con {{epics.enlazar}}, añádele sus tareas.

El avance de la épica sale de sus tareas hechas. En {{epics.roadmap}} se ven todas en el tiempo.

Pulsa el nombre de una épica para leerla entera, editarla y abrir sus tareas.

## Preparar y empezar un sprint

Un sprint es un periodo corto, casi siempre de dos semanas, con un trabajo cerrado.

1. Abre [Sprints](app:/sprints), elige el proyecto y pulsa {{sprints.nuevo_sprint}}.
2. Escribe el nombre, el objetivo y las fechas, y pulsa {{sprints.crear_sprint}}.
3. En {{sprints.backlog}}, marca las tareas que entran y pulsa el botón del sprint.
4. Pulsa {{sprints.iniciar_sprint}}.

El sprint pasa a {{sprints.status_active}} y sus tareas salen en el {{sprints.board}}.

![El tablero del sprint](captura:planificar-el-trabajo-sprint)

**Luis** mueve sus tareas desde ahí: pulsa los tres puntos de la tarjeta y elige el estado.

Al acabar, Ana pulsa {{sprints.cerrar_sprint}}. En {{sprints.velocity}} se ve cuánto hace el equipo en cada sprint: úsalo para no llenar demasiado el siguiente.

> [!consejo] En [IA de planificación de sprint](app:/sprint-planning), la IA propone qué tareas caben. No cambia nada hasta que pulsas {{sprint_planning.accept_btn}}.

Si cambian el objetivo o las fechas, usa {{common.edit}}. Los sprints terminados también se abren, con sus tareas y lo que se comentó al cerrarlos.

Para cambiar el orden de las tareas de un sprint, abre su ficha. En la lista de tareas, cada una lleva dos flechas, una hacia arriba y otra hacia abajo (Subir y Bajar). Púlsalas para ponerla antes o después. La primera no puede subir ni la última bajar. Solo salen si puedes cambiar el sprint.

## Decir qué va antes de qué

La pasarela de pago no se puede probar sin el catálogo.

1. Abre [Dependencias](app:/dependencies), elige el proyecto y pulsa {{dependencies.nueva_dependencia}}.
2. En {{dependencies.from_task}}, elige la que va primero: el catálogo.
3. En {{dependencies.to_task}}, elige la que espera: la pasarela.
4. Deja el tipo en {{pagina_deps.bloquea_fin_inicio}} y pulsa {{pagina_deps.crear_dependencia}}.

Para cambiar el tipo o los días de espera, usa {{dependencies.editar_dependencia}}.

## Colocar las tareas en el tiempo

1. Abre el [Gantt](app:/gantt) y elige el proyecto.
2. Arrastra una barra para cambiar sus fechas. Se guardan al soltarla.
3. Pulsa {{pagina_gantt.auto_planificar}} para que calcule las fechas de todas. Enseña los cambios antes de aplicarlos.
4. En {{planificador.pestana_plan}}, mira el {{planificador.fin_previsto}}. Las tareas de esa lista son las que retrasan el proyecto si se retrasan ellas.

![El Gantt del proyecto](captura:planificar-el-trabajo-gantt)

> [!importante] Mover una tarea no mueve las que dependen de ella. Vuelve a planificar para recolocarlas.

Pulsa el nombre o la barra de una tarea para abrirla sin salir del plan.

## Guardar el plan para comparar

1. En el Gantt, abre {{planificador.pestana_lineas_base}}.
2. Escribe un nombre, «Plan firmado con Acme», y pulsa {{planificador.congelar_plan}}.

Más adelante, {{planificador.comparar}} te dirá cuánto se ha movido cada tarea. El [Gantt de épicas](app:/epic-gantt) da la misma vista, pero por bloques: sirve para enseñarla a dirección.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No puedes arrastrar las barras | Elige un proyecto. Si sigue igual, solo puedes consultarlo |
| Una tarea no tiene barra | No tiene fechas. Pónselas o planifica de nuevo |
| Avisa de un ciclo en las dependencias | Dos tareas se esperan la una a la otra. Borra una de las dos |
| {{sprints.no_hay_sprint_activo}} | Está creado pero no iniciado. Pulsa {{sprints.iniciar_sprint}} |
| La velocidad sale vacía | Aún no has cerrado ningún sprint |
