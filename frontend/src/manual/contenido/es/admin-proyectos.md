---
titulo: Configurar los proyectos
resumen: Catálogos, plantillas, tipos de tarea, estados, campos propios, permisos, entrada a la cartera y revisión tras la puesta en marcha.
---
## Antes de empezar

Lo hacen dirección y los jefes de proyecto. La revisión posterior a la implantación, solo dirección.

No hace falta configurarlo todo para empezar: con los catálogos y una plantilla ya se puede trabajar.

## {{ajustes.s_catalogos}}: las listas de los desplegables

Ana quiere distinguir los proyectos de auditoría energética.

1. Abre [{{ajustes.s_catalogos}}](app:/settings/catalogos) y busca la lista de tipos de proyecto.
2. Escribe el nombre y pulsa {{settings.anadir}}.

El tipo ya sale al crear un proyecto y en los filtros. Aquí están también los sectores de cliente y las categorías de gasto. Los valores marcados {{catalogos_ajustes.del_sistema}} no se tocan.

En {{catalogos_ajustes.project_statuses}} y {{catalogos_ajustes.task_statuses}} cambias el nombre, el color y el orden, pero no puedes añadir estados nuevos. {{catalogos_ajustes.volver_al_original}} deshace el cambio.

## {{ajustes.s_project_templates}}: no empezar de cero

Si haces varias veces el mismo tipo de proyecto, guarda su esqueleto.

1. Abre [{{ajustes.s_project_templates}}](app:/settings/project-templates) y pulsa {{plantillas_ui.crear_desde_cero}}.
2. Escribe {{plantillas_ui.nombre_req}}, el tipo, las {{plantillas_ui.semanas}} y las {{plantillas_ui.horas}}.
3. Pulsa {{plantillas_ui.anadir_fase}} y, dentro de cada una, {{plantillas_ui.anadir_tarea}}. Di qué competencia hace falta.
4. Añade con {{plantillas_ui.anadir_riesgo}} lo que suele ir mal, y con {{plantillas_ui.anadir_entregable}} lo que se entrega.
5. Pulsa {{plantillas_ui.crear_plantilla}}.

Para usarla: {{project_templates.create_from_template}}, escribe el nombre, elige cliente y fecha, y pulsa {{project_templates.create_project}}. El proyecto nace con todo dentro.

![Las plantillas de proyecto](captura:admin-proyectos-plantillas)

Pulsa una plantilla para verla entera, corregirla o borrarla. Los proyectos que ya nacieron de ella no cambian.

## {{ajustes.s_issue_types}}

Distinguir una mejora de un fallo, y pedir datos distintos en cada caso.

1. Abre [{{ajustes.s_issue_types}}](app:/settings/issue-types) y elige el proyecto.
2. Si está vacío, pulsa {{issue_types.init_standard}}: crea los habituales.
3. Para uno propio, {{issue_types.new_type}}. Escribe el nombre y marca los campos obligatorios. Lo que hay en {{uikit.avanzado}} se rellena solo.
4. Pulsa {{issue_types.create_type}}.

Se puede elegir ya al crear tareas en ese proyecto, y solo en ese.

## {{ajustes.s_project_workflows}}: por dónde pasa una tarea

Ejemplo: el cliente tiene que ver el trabajo antes de darlo por hecho.

1. Abre [{{ajustes.s_project_workflows}}](app:/settings/project-workflows) y elige el proyecto.
2. Si no tiene, pulsa {{workflows.workflow_scrum_estandar}} para partir de algo hecho.
3. Crea el estado «Revisión cliente» con {{workflows.crear_estado}}.
4. Crea las flechas con {{workflows.crear_transicion}}: de «En progreso» a «Revisión cliente», y de ahí al final.
5. Si alguien concreto debe dar el paso, elígelo en {{workflows.solo_puede_ejecutarla_este_rol}}.

En las tareas solo se ofrecen los cambios que hayas dibujado. Cada proyecto necesita un estado inicial y uno final.

> [!ojo] {{workflows.restablecer}} borra todos los estados propios del proyecto y vuelve a los de serie. Antes de borrar un estado, mueve sus tareas a otro.

## {{ajustes.s_custom_fields}}: datos que faltan

En [{{ajustes.s_custom_fields}}](app:/settings/custom-fields) hay dos pestañas:

- {{ajustes.campos_por_proyecto}}: elige el proyecto y pulsa {{customfields.nuevo_campo}}. Por ejemplo, «Gravedad» con las opciones alta, media y baja.
- {{ajustes.campos_globales}}: pulsa {{settings.anadir_campo_personalizado}} y elige la {{settings_sections.entidad}}. Por ejemplo, «Fecha de renovación» en todos los clientes.

El campo sale en la ficha en cuanto guardas. Si lo marcas obligatorio, no se podrá guardar una tarea sin él. Al borrar un campo se pierde lo que se había escrito.

Un campo ya creado se puede cambiar: su nombre, su {{settings_sections.valor_por_defecto}} y, si es una lista, sus {{settings_sections.opciones_del_selector}}, una por línea.

## {{ajustes.s_project_permissions}}: quién entra en cada proyecto

Luis no es del proyecto, pero tiene que seguir cómo va.

1. Abre [{{ajustes.s_project_permissions}}](app:/settings/project-permissions) y elige el proyecto.
2. Pulsa {{projectpermissions.anadir_acceso}} y elige a Luis.
3. Elige el nivel y pulsa {{permisos_proyecto_ui.conceder_acceso}}.

| Nivel | Qué puede |
|---|---|
| {{permisos_proyecto_ui.nivel_none}} | Nada: ni siquiera encuentra el proyecto, aunque su rol lo permita |
| {{permisos_proyecto_ui.nivel_viewer}} | Ver tareas y avance, sin dinero |
| {{permisos_proyecto_ui.nivel_member}} | Registrar horas y llevar sus tareas |
| {{permisos_proyecto_ui.nivel_manager}} | Editar el proyecto y ver las finanzas |
| {{permisos_proyecto_ui.nivel_owner}} | Todo, también borrarlo |

Lo que decidas aquí manda sobre el rol de la persona. {{permisos_proyecto_ui.revocar}} lo quita. A dirección no se le puede cerrar ningún proyecto.

## {{ajustes.s_cartera}}: qué propuestas pasan

1. Abre [{{ajustes.s_cartera}}](app:/settings/cartera).
2. En {{cartera.criterios}}, pon a cada uno su {{cartera.col_peso}}. Si el retorno importa el doble que la urgencia, ponle el doble. {{cartera.inverso}} es para lo que resta, como el riesgo.
3. En {{cartera.fases}}, pon el {{cartera.col_minimo}} de puntos para avanzar y, si hace falta, quién lo aprueba.
4. Guarda. Las propuestas se puntúan con los pesos nuevos.

Cómo se usa: [Cartera de proyectos](manual:cartera).

Para cambiar un criterio o una fase que ya existe, pulsa el lápiz de su fila.

## {{ajustes.s_pir}}

Mirar, unas semanas después, si lo que se puso en marcha funcionó. Lo configura dirección en [este apartado](app:/settings/pir).

1. Pon los {{pir.cfg_dias_proyecto}} y los {{pir.cfg_dias_cambio}}. Treinta días es un buen comienzo.
2. Marca en qué casos es obligatoria.
3. Deja encendido {{pir.cfg_segregacion}}: nadie se pone nota a sí mismo.
4. Pulsa {{pir.guardar}}.

Con {{pir.cfg_nueva_plantilla}} cambias las preguntas para un tipo de proyecto. Las revisiones ya programadas conservan las suyas. Cómo se hace una: [Lecciones y revisiones](manual:lecciones-y-pir).

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{issue_types.no_types}} | Pulsa {{issue_types.init_standard}} |
| Una tarea no se puede mover a un estado | Falta la flecha entre los dos, o es solo para otro rol |
| El cambio no sale en otro proyecto | Tipos y estados son de cada proyecto: repítelo allí |
| Alguien ve más de lo que debería | Es de dirección, o tiene un nivel propio en ese proyecto |
