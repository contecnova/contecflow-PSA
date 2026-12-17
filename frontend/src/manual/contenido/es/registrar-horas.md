---
titulo: Registrar tus horas
resumen: Apunta el tiempo de cada día y envía la semana para que la aprueben.
---
## Antes de empezar

Solo puedes apuntar horas en proyectos activos en los que estés en el equipo. Si no ves un proyecto en la lista, pide a su responsable que te añada.

## Apuntar las horas de hoy

1. Abre [Tiempo](app:/time). La pestaña {{time_page.tab_log}} ya está elegida.
2. Elige el {{imputa_page.project_label}} y, si tiene, la {{imputa_page.task_label}}.
3. Comprueba la {{imputa_page.date_label}}. Si apuntas algo de otro día, cámbiala.
4. Pulsa uno de los botones de horas o escribe el número en {{imputa_page.horas_a_mano}}. Puedes usar decimales: `2,25` son dos horas y cuarto.
5. Cuenta en {{imputa_page.description_label}} qué has hecho. El cliente puede llegar a leerlo en la factura.
6. Mira {{imputa_page.billable_label}}. Al elegir el proyecto sale encendido si es un proyecto de cliente y apagado si es interno. Cámbialo si este trabajo es una excepción: solo las horas facturables llegan a la factura.
7. Pulsa {{imputa_page.submit}}. La entrada aparece debajo, en {{imputa_page.today_entries}}.

![Horas de Luis en el proyecto, a punto de registrarse](captura:horas-registrar)

> [!consejo] ¿Prefieres no calcular? En la pestaña {{time_page.tab_timer}} pones en marcha un reloj al empezar y lo paras al acabar.

## Enviar la semana

Cuando la semana está completa, envíala para que tu responsable la apruebe.

1. Abre la pestaña {{time_page.tab_week}}.
2. Busca la semana y pulsa {{timesheets.enviar}}. Su estado pasa a {{timesheets.submitted}}.

![La semana, ya enviada](captura:horas-semana)

Pulsa un día de la semana para ver lo que apuntaste en él. Lo que todavía no está aprobado se puede editar o borrar. Si pone {{imputa_page.aprobada}} o {{imputa_page.facturada}}, ya no se cambia.

## Revisar las semanas de tu equipo

**Lo hacen quienes aprueban las horas.** Ana revisa la semana de Luis.

1. En la pestaña {{time_page.tab_week}}, abre los pendientes y pulsa {{timesheets.revisar}} en la fila de Luis.
2. Lee las horas una a una: el día, el proyecto y lo que ha contado.
3. Si está bien, pulsa {{timesheets.approve}}.
4. Si falta algo, explica qué hay que cambiar y pulsa {{timesheets.devolver}}. Luis lo corrige y vuelve a enviarla.

Las semanas ya resueltas también se abren, para ver quién las revisó y cuándo.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| El proyecto no está en la lista | No estás en su equipo o no está activo: habla con su responsable |
| La semana vuelve como {{timesheets.rejected}} | Lee la nota de quien la revisó, corrige las horas y vuelve a enviarla |
| Te has equivocado hoy | Edita o borra la entrada en {{imputa_page.today_entries}} antes de enviar la semana |
