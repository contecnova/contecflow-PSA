---
titulo: Equipo y capacidad
resumen: Quién está libre, quién va sobrecargado y cómo repartir el trabajo de las próximas semanas.
---
## Antes de empezar

Cada pantalla responde a una pregunta:

| Pantalla | Para qué | Quién la abre |
|---|---|---|
| [{{nav.team_dashboard}}](app:/team-dashboard) | Ver de un vistazo personas, ausencias, objetivos y formación | Dirección, jefes de proyecto, jefes de equipo y RR. HH. |
| [{{nav.resources}}](app:/resources) | Buscar personas y ver su carga, reservarlas y dar de alta externos | Dirección, jefes de proyecto y RR. HH. |
| [{{nav.resource_planning}}](app:/resources/planning) | Carga según las tareas, alertas y reparto de la sobrecarga | Dirección, jefes de proyecto, jefes de equipo y RR. HH. |
| [{{nav.capacity}}](app:/capacity) | Asignar horas por semana arrastrando | Dirección, jefes de proyecto y RR. HH. |

La capacidad de cada persona sale de su jornada semanal, y las ausencias aprobadas la reducen. Si un dato no cuadra, revisa primero su ficha y sus ausencias.

## Ver quién está libre y quién va cargado

1. Abre [{{nav.resources}}](app:/resources). En {{resources_page.tab_equipo}} cada tarjeta enseña la carga, las horas por semana y los proyectos de una persona.
2. Escribe un nombre, un cargo o un departamento en {{resources.buscar_por_nombre_cargo_o_departamento}} o elige un departamento en la lista.
3. Abre {{resources_page.tab_heatmap}}. Hay una fila por persona y una columna por semana: cuanto más cargada está la semana, más se marca.
4. En {{resourceheatmap.filtro_estado}} elige {{resourceheatmap.solo_sobrecargados}} para quedarte con las personas que necesitan ayuda, o {{resourceheatmap.infrautilizados}} para ver quién tiene hueco.

![Mapa de calor con la carga de cada persona por semana](captura:equipo-y-capacidad-mapa)

La pestaña {{resources_page.tab_burnout}} avisa de quien lleva varias semanas seguidas con demasiada carga. Pulsa {{resources_page.recalcular}} si acabas de cambiar asignaciones.

Pulsa el nombre de una persona, en esta o en otra pantalla, para abrir su ficha: su puesto, su carga de la semana, sus proyectos y sus habilidades. {{fichas.ver_tareas}} te lleva a lo que tiene entre manos.

## Reservar a una persona

Ejemplo: Ana reserva a Luis 4 horas al día para un proyecto.

1. En {{resources_page.tab_heatmap}}, pulsa {{resourceheatmap.nueva_reserva}}. Si pulsas la casilla de una persona, su nombre y la semana ya vienen puestos.
2. Elige a Luis Vega y el proyecto.
3. En {{alm.type}}, elige {{resourceheatmap.hard_confirmado}} si es seguro o {{resourceheatmap.soft_tentativo}} si todavía depende de algo.
4. Pon 4 en {{resourceheatmap.h_dia}} y las fechas de inicio y fin.
5. Pulsa {{resourceheatmap.crear_reserva}}. La carga de Luis sube en esas semanas.

Para quitarla, pulsa {{resourceheatmap.ver_reservas}} y {{resourceheatmap.eliminar_reserva}} en la suya.

> [!importante] Una reserva confirmada que supera la capacidad de la semana no se guarda. Una tentativa sí: sirve para dejar anotada la intención.

## Encontrar a la persona adecuada

1. En [{{nav.resources}}](app:/resources), abre {{resources_page.tab_smartmatch}}.
2. Elige una habilidad en {{resources_page.skills_requeridos}} y pulsa {{resources_page.anadir}}. Repite con las que hagan falta.
3. Si quieres afinar, rellena el rol, {{resources_page.horas_necesarias}} y las fechas.
4. Pulsa {{resources_page.buscar_recursos}}.

Salen las personas ordenadas por encaje, con sus horas libres y las habilidades que les faltan. Las habilidades las apunta cada cual en [Formación y habilidades](manual:formacion-y-habilidades).

## Asignar horas por semana

1. Abre [{{nav.capacity}}](app:/capacity) y elige el {{capacity.horizonte}}.
2. Pulsa la casilla vacía de la persona y la semana, o {{capacity.nueva_asignacion}}.
3. Elige el {{capacity.proyecto}} y las {{capacity.horas_planificadas}}, y pulsa {{capacity.asignar}}. La asignación aparece en la casilla.
4. Para cambiarla de semana o de persona, arrástrala a otra casilla.

![Asignaciones por persona y semana](captura:equipo-y-capacidad-semanas)

Para corregir las horas o el proyecto, pulsa la asignación: se abre {{capacity.editar_asignacion}}. En una casilla ocupada también puedes añadir otra.

## Repartir la sobrecarga de un proyecto

Lo hacen dirección y los jefes de proyecto.

1. Abre [{{nav.resource_planning}}](app:/resources/planning) y la pestaña {{planificador.pestana_nivelacion}}.
2. Elige el proyecto. La tabla propone qué tareas retrasar, con sus fechas de antes y de después.
3. Marca las que te convenzan y aplica las marcadas, o pulsa {{planificador.aplicar_todo}}.

Solo se mueven tareas que tienen margen: el proyecto no termina más tarde. Nada cambia hasta que lo aplicas.

## Dar de alta a un externo

Lo hacen dirección y los jefes de proyecto. El proveedor tiene que existir y estar activo en [Proveedores](manual:proveedores).

1. En [{{nav.resources}}](app:/resources), pulsa {{externos.nuevo_externo}}.
2. Elige el {{externos.proveedor}}, escribe el {{externos.nombre}} y elige el {{externos.responsable_interno}}.
3. Activa {{externos.con_acceso}} si va a entrar en la aplicación a registrar sus horas.
4. Pulsa {{externos.dar_de_alta}}.

Con acceso, se muestran su usuario y una {{externos.contrasena_temporal}}. Cópialos en ese momento: la contraseña no se vuelve a enseñar.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No encuentras el botón para editar a una persona | Solo dirección cambia cargo, capacidad y tarifa desde esta pantalla |
| La reserva dice que ya hay una en esas fechas | La persona ya está reservada para ese proyecto: cambia la que existe |
| La asignación avisa de un conflicto de ausencia | Esa semana tiene una ausencia aprobada: elige otra semana u otra persona |
| {{planificador.nivelacion_sin_margen}} | Reasigna tareas a otra persona o habla de las fechas con el cliente |
| {{externos.sin_proveedores}} | Da de alta antes al proveedor, o actívalo |
