---
titulo: Organigrama, objetivos y evaluaciones
resumen: Quién depende de quién, qué quiere conseguir el equipo y cómo se evalúa el trabajo de cada persona.
---
## Antes de empezar

El organigrama y los objetivos los abren dirección, jefes de proyecto y RR. HH. Las evaluaciones, toda la plantilla: cada persona ve las suyas. Dentro, no todos pueden lo mismo:

| Tarea | Quién |
|---|---|
| Cambiar el puesto o el responsable de alguien | Dirección |
| Crear y editar objetivos | Dirección, jefes de proyecto y RR. HH. |
| Crear ciclos de evaluación y campañas 360° | Dirección y RR. HH. |
| Rellenar una evaluación | La persona a la que se le ha asignado |

## Saber quién aprueba a quién

1. Abre [{{nav.org_chart}}](app:/org-chart). El {{pagina_orgc.arbol_jerarquico}} enseña de quién depende cada persona.
2. Abre {{pagina_orgc.cadenas_de_aprobacion}} y busca a Luis Vega.

Se ve su {{pagina_orgc.aprobador_directo}} y a quién pasa la solicitud si no responde a tiempo. Vale para gastos, ausencias y partes de horas.

### Cambiar el responsable

1. Como dirección, pulsa {{pagina_orgc.editar}} junto a la persona.
2. Cambia {{pagina_orgc.reporta_a_aprobador_directo}} y, si hace falta, el cargo o el departamento.
3. Pulsa {{orgchart.guardar_posicion}}. La persona se coloca bajo su nuevo responsable.

## Marcar un objetivo y medirlo

Un objetivo dice qué se quiere conseguir; sus resultados clave (KR), cómo se sabrá que se ha conseguido.

1. Abre [{{nav.okrs}}](app:/okrs) y pulsa {{okrs.new_objective}}.
2. Escribe el {{okrs.titulo}}: «Que los clientes renueven». Elige el {{pagina_okr.responsable}}, el {{okrs.periodo}} y el año.
3. Pulsa {{pagina_okr.crear_objetivo}}.
4. En el objetivo, pulsa {{okrs.add_kr}}. Describe el resultado, elige el {{pagina_okr.tipo}}, pon la {{pagina_okr.meta}} y vuelve a pulsar {{okrs.add_kr}}.

![Objetivos con sus resultados clave](captura:objetivos-y-evaluaciones-okr)

### Apuntar el avance

1. En el resultado clave, pulsa {{pagina_okr.actualizar}}.
2. Escribe el valor de hoy y una nota con lo que ha cambiado.
3. Pulsa {{pagina_okr.guardar}}. El avance del objetivo se recalcula solo.

Solo puede hacerlo el responsable del resultado o del objetivo, dirección y los jefes de proyecto.

Si la meta estaba mal puesta, pulsa {{pagina_okr.editar_kr}} y corrígela: no hay que borrar el resultado.

## Rellenar una evaluación que te han asignado

1. Abre [{{nav.performance_reviews}}](app:/performance-reviews) y la pestaña {{pagina_perf.mis_evaluaciones}}.
2. Pulsa {{performancereviews.rellenar_evaluacion}} en la tarjeta de la persona.
3. Responde. Si no acabas, pulsa {{pagina_perf.guardar_borrador}} y sigue otro día.
4. Con todas las obligatorias respondidas, pulsa {{performancereviews.enviar_evaluacion}}. La tarjeta desaparece de tus pendientes.

## Ver cómo te han evaluado

1. Abre [{{nav.performance_reviews}}](app:/performance-reviews) y la pestaña {{pagina_perf.ciclos}}.
2. Despliega el ciclo. Verás la nota de tu responsable y la tuya propia.
3. Las de tus compañeros y tu equipo son anónimas: abre la campaña 360° del ciclo para ver el resultado agrupado.

En {{pagina_perf.mis_evaluaciones}}, {{performancereviews.ver_evolucion}} compara tus resultados de un ciclo a otro.

## Organizar un ciclo de evaluación

**Lo hace RR. HH.**

1. En {{pagina_perf.ciclos}}, pulsa {{performancereviews.nuevo_ciclo}}.
2. Ponle nombre y fechas, y elige la plantilla de preguntas: la de por defecto, la de otro ciclo o una vacía.
3. Pulsa {{pagina_perf.crear_ciclo}} y despliégalo para repasar las preguntas. Es el momento: al activarlo ya no se pueden cambiar.
4. Pulsa {{pagina_perf.activar}}.
5. Pulsa {{pagina_perf.asignar}}, elige a la persona evaluada, el tipo (autoevaluación, par, responsable o ascendente) y quién la evalúa.
6. Cuando esté todo enviado, pulsa {{pagina_perf.cerrar_ciclo}}.

![Ciclos de evaluación](captura:objetivos-y-evaluaciones-ciclos)

> [!importante] Al cerrar el ciclo, lo que esté sin enviar ya no se puede rellenar. Antes, usa {{pagina_perf.disparar_recordatorios_ahora}} en {{pagina_perf.panel_hr}}.

### Opinión de varias personas (360°)

1. Despliega un ciclo activo y pulsa {{performancereviews.nueva_campana}}.
2. Elige a la persona y marca quién opina: ella misma, su responsable, sus compañeros y su equipo.
3. Pulsa {{performancereviews.crear_campana_360}}. A cada cual le llega su evaluación.

Si un grupo tiene menos respuestas que el {{performancereviews.umbral_de_anonimizacion}}, sus comentarios no se enseñan, para que nadie quede señalado.

Con {{pagina_perf.editar_ciclo}} cambias el nombre y las fechas. Una evaluación de 360° se da por terminada con {{pagina_perf.cerrar_campana}}: desde ese momento no admite más respuestas.

## Hacer tu plan de desarrollo

1. En {{pagina_perf.mi_plan}}, pulsa {{performancereviews.nuevo_plan}}.
2. Escribe el título, la {{pagina_perf.fecha_objetivo}} y los primeros objetivos, y pulsa {{pagina_perf.crear_plan}}.
3. Abre el plan cuando avances y cambia el estado de cada objetivo.

Si tu plan cambia, pulsa {{pagina_perf.editar_plan}}. El texto de cada objetivo también se puede corregir.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No ves los botones para crear o cerrar ciclos | Solo los usan dirección y RR. HH. |
| {{orgchart.sin_aprobador_configurado}} | Esa persona no tiene responsable: sus solicitudes se quedarán esperando. Pide a dirección que se lo asigne |
| No puedes elegir evaluador para un tipo | Falta el responsable, el equipo o la gente a su cargo en el organigrama |
| No puedes guardar el avance de un KR | No eres su responsable: pídeselo a quien aparece en la tarjeta |
