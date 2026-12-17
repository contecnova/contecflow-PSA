---
titulo: Cartera y propuestas de proyecto
resumen: Mira la empresa de un vistazo, agrupa proyectos y decide qué ideas se convierten en proyecto.
---
## Antes de empezar

- El [Panel ejecutivo](app:/executive) y la [Cartera de proyectos](app:/portfolio) los ven dirección y jefes de proyecto.
- Proponer un proyecto puede cualquiera del personal interno. Decidir y convertir, dirección y jefes de proyecto.

## Mirar la empresa de un vistazo

El [Panel ejecutivo](app:/executive) responde a tres preguntas:

| Pregunta | Dónde mirar |
|---|---|
| ¿Cuánto estamos gastando y trabajando este mes? | {{bi.kpi_coste}} y {{bi.kpi_horas}} |
| ¿Ganamos dinero y qué viene? | {{bi.kpi_margen}} y {{bi.kpi_pipeline}} |
| ¿Qué proyectos necesitan atención? | {{bi.kpi_proyectos}} y la tabla {{bi.estado_de_proyectos}}. Pulsa el nombre de un proyecto para ver su análisis |

En la tabla, compara {{bi.col_presupuesto}} con {{bi.col_avance}}. Un proyecto que lleva el 80 % del dinero y el 40 % del trabajo va mal, aunque su estado diga otra cosa.

{{narrativecard.resumen_ejecutivo_ia}} lo cuenta en unas frases. Lo escribe la inteligencia artificial: comprueba las cifras antes de citarlas.

![El panel ejecutivo](captura:cartera-panel)

## Agrupar proyectos en una cartera

Ana lleva tres proyectos de Acme Industries y quiere verlos juntos.

1. Abre [Cartera de proyectos](app:/portfolio) y pulsa {{portfolio.new_portfolio}}.
2. Escribe el nombre: «Acme Industries 2027».
3. Elige el {{portfolio_ui.estado}} y, si lo sabes, el presupuesto total y las fechas.
4. Pulsa {{portfolio_ui.crear_cartera}}.
5. En su tarjeta, pulsa {{portfolio_ui.ver_panel}}.
6. Pulsa {{portfolio.anadir_proyecto}}, busca un proyecto y elígelo. Repite con los otros dos.

El panel suma el presupuesto y lo gastado, cuenta los proyectos {{portfolio_ui.rag_red}} y enseña los {{portfolio.hitos_proximos}}. Quitar un proyecto de la cartera no le hace nada al proyecto.

## Proponer un proyecto nuevo

Sara tiene una idea: un portal interno de formación.

1. Abre [Propuestas de cartera](app:/portfolio/intake) y pulsa {{cartera.nueva_propuesta}}.
2. Escribe el {{cartera.campo_titulo}} y la {{cartera.campo_descripcion}}: qué problema resuelve y para quién.
3. Pon el {{cartera.campo_presupuesto}}, las {{cartera.campo_horas}}, el {{cartera.campo_inicio}} y el {{cartera.campo_fin}}.
4. Con {{cartera.anadir_rol}} indica qué perfiles hacen falta y cuántas horas.
5. Puntúa cada criterio de 0 a 10. Fíjate en los que dicen «{{cartera.inverso}}», como el riesgo: ahí, un número alto resta.
6. Pulsa {{cartera.guardar}}. Queda en {{cartera.estado_draft}}.
7. Cuando esté lista, pulsa {{cartera.enviar_a_fase}}.

La propuesta pasa a {{cartera.estado_in_review}} y le llega a quien decide. La puntuación sale sola, según el peso que la empresa da a cada criterio.

Pulsa el título para leerla entera. Puedes editarla mientras sea un borrador o la hayan rechazado.

## Decidir una propuesta

**Lo hace Ana o dirección**, nunca quien la propuso.

1. Pulsa el título de la propuesta. Se abre la comparación entre las horas que pide cada perfil y las que el equipo tiene libres. La columna {{cartera.col_hueco}} dice lo que falta.
2. Si pone {{cartera.en_bandeja}}, decídela en [Aprobaciones](app:/approvals).
3. Si no, pulsa {{cartera.aprobar_fase}} o {{cartera.rechazar}}. Al rechazar, escribe el motivo: quien la propuso podrá corregirla y volver a enviarla.
4. Superadas todas las fases, pulsa {{cartera.convertir}}.

Aparece {{cartera.ver_proyecto}} en la fila: el proyecto ya existe, con el nombre y el presupuesto de la propuesta. Sigue en [Proyectos](manual:proyectos).

Los criterios, sus pesos y las fases se cambian en [Ajustes](manual:admin-proyectos).

Al convertirla puedes cambiar el {{cartera.nombre_del_proyecto}} y elegir al {{cartera.jefe_de_proyecto}}.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{bi.no_hay_datos_para_el_periodo_seleccionado}} | Aún no hay proyectos ni horas con los que calcular |
| {{portfolio.no_projects}} | Añade proyectos a la cartera para ver sus cifras |
| No puedes aprobar tu propuesta | Es así a propósito: la decide otra persona |
| No te deja enviar la propuesta | Lee el mensaje. Lo habitual es que no llegue a la puntuación mínima de la fase |
| {{cartera.sin_roles}} | Edita la propuesta y añade los perfiles para poder comparar con la capacidad |
