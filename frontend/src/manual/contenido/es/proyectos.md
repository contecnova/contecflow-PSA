---
titulo: Proyectos
resumen: Encuentra tus proyectos, crea uno nuevo, monta el equipo y sigue cómo va desde su ficha.
---
## Antes de empezar

Ves los proyectos en los que participas. Los crean y los cambian dirección y jefes de proyecto; los demás los consultan y trabajan en ellos.

## Encontrar un proyecto

1. Abre [Proyectos](app:/projects).
2. Escribe parte del nombre o del código en el buscador, o filtra por estado y por tipo.
3. Cambia entre {{proyectos_ui.vista_tarjetas}} y {{proyectos_ui.vista_lista}} con los iconos de arriba.
4. Pulsa {{proyectos_ui.ver}} para abrir la ficha.

![Los proyectos de Ana](captura:proyectos-lista)

Cada proyecto en marcha enseña su riesgo («Riesgo alto», «Riesgo bajo»…), el que se le pone al crearlo o editarlo. Los cerrados, completados o cancelados no lo enseñan, y las cifras {{proyectos_ui.stat_en_riesgo}} y {{proyectos_ui.stat_sobre_presupuesto}} solo cuentan los que siguen en marcha. Las cifras de arriba cuentan todos los proyectos del filtro, no solo los que se ven: la lista los trae de 50 en 50 y, al bajar hasta el final, salen los siguientes (o pulsa {{uikit.cargar_mas}}). En la ficha, junto al riesgo, sale la previsión de desvío que calcula el modelo con las horas y el plan.

## Crear un proyecto

Acme Industries ha encargado una tienda en línea. **Lo hace Ana.**

1. En [Proyectos](app:/projects), pulsa {{proyectos_ui.nuevo_proyecto}}.
2. Escribe el nombre, «Tienda en línea de Acme», y elige el tipo.
3. Elige el {{proyectos_ui.cliente}} y deja el estado en {{proyectos_ui.estado_planning}}.
4. Pon el presupuesto, la {{proyectos_ui.fecha_inicio}} y la {{proyectos_ui.fecha_fin_planificada}}.
5. Pulsa {{proyectos_ui.crear_proyecto_btn}}.

El proyecto sale en la lista con su código.

![Los datos de un proyecto nuevo](captura:proyectos-nuevo)

> [!consejo] Si se parece a otro, cambia la vista a {{proyectos_ui.vista_plantillas}} y créalo desde una plantilla. Nace con sus fases y sus tareas.

## Montar el equipo y activarlo

1. Pulsa el nombre del proyecto. Se abre una ventana.
2. En {{proyectos_ui.tab_equipo}}, pulsa {{proyectos_ui.anadir_miembro}}.
3. Elige a Luis Vega, su {{proyectos_ui.rol}} y qué parte de su tiempo dedica.
4. Pulsa {{proyectos_ui.confirmar_asignacion}}.
5. En la tarjeta, pulsa el estado y cámbialo a {{proyectos_ui.estado_active}}.

Desde ese momento Luis ve el proyecto y puede registrar horas en él.

Si alguien cambia de papel o de dedicación, edítalo en la lista del equipo: no hay que quitarlo y volver a ponerlo. Ahí mismo apuntas desde cuándo y hasta cuándo está.

## Seguir cómo va

La ficha reúne todo lo del proyecto en pestañas:

| Pestaña | Qué encuentras |
|---|---|
| {{project_detail.tab_overview}} | Avance, fechas, presupuesto y equipo |
| {{project_detail.tab_tasks}} | Las tareas en una tabla. Pulsa una casilla para cambiarla |
| {{planificador.tab_gantt}} | Las tareas en el tiempo |
| {{planificador.tab_finanzas}} | Ingresos, costes y margen |
| {{planificador.tab_evm}} | Si el gasto y el avance van a la par |
| {{planificador.tab_hitos}} | Los hitos y lo que se cobra con cada uno |
| {{project_detail.tab_documents}} | Los documentos del proyecto |

Las tres de dinero solo las ven dirección y jefes de proyecto.

Cambiar los datos del proyecto es cosa de dirección y jefes de proyecto. Para tocar el nombre, el cliente, el jefe de proyecto, las fechas o el presupuesto, ve a {{project_detail.tab_overview}}, pulsa {{project_detail.edit_button}} y después {{project_detail.save_changes}}.

Las fases se crean con {{proyectos_ui.anadir_fase}} y los riesgos se abren y se editan en la misma ficha. El cliente, el jefe de proyecto y cada persona del equipo son enlaces: púlsalos para ver sus datos.

## Contestar a lo que pide el cliente

Los clientes pueden pedir mejoras desde su portal. **Lo hace Ana.**

1. Pulsa el nombre del proyecto y abre la pestaña {{proyectos_ui.tab_solicitudes}}.
2. Pulsa {{proyectos_ui.responder}}.
3. Pon el coste, las horas, las semanas y un mensaje, y guarda.

El cliente lo lee en su portal y decide.

## Ver todos a la vez

**Para dirección y jefes de proyecto.** El [Panel de proyectos](app:/projects-dashboard) cuenta cuántos hay en cada estado, cuántos van a tiempo y cuáles son los {{projects_dashboard.section_critical_projects}}: los que se pasan de plazo o de presupuesto. Empieza el día por esos.

Las cifras y los estados se pulsan: cada uno abre la lista de esos proyectos, y cada proyecto, su ficha.

## Cerrar un proyecto

1. Comprueba que no quedan horas por aprobar ni por facturar.
2. Cambia el estado a {{proyectos_ui.estado_completed}} y, cuando todo esté cobrado, a {{proyectos_ui.estado_closed}}.
3. Apunta lo aprendido: está en [Lecciones y revisiones](manual:lecciones-y-pir).

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No encuentras tu proyecto | Quita los filtros. Si sigue sin salir, pide que te añadan al equipo |
| Luis no puede registrar horas | El proyecto no está activo, o Luis no está en el equipo |
| {{project_detail.save_error}} | No tienes permiso para cambiarlo. Pídeselo a su jefe de proyecto |
| No deja crearlo | Falta el nombre o el tipo, o la fecha de fin es anterior a la de inicio |
