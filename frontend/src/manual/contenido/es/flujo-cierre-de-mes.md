---
titulo: Cerrar el mes
resumen: Horas completas, aprobadas y facturadas, cobros al día y el mes cerrado para que nadie cambie el pasado.
---
## El ejemplo

Es 1 de diciembre y toca cerrar noviembre. Al terminar, las horas de noviembre estarán aprobadas y facturadas, los cobros apuntados y las cifras ya no se moverán.

| Persona | Papel | Qué hace |
|---|---|---|
| Luis Vega | Desarrollador | Completa y envía sus semanas |
| Ana Torres | Jefa de proyecto | Aprueba, factura, apunta cobros y cierra |
| Dirección | Administra la empresa | Aprueba una reapertura, si hace falta |

El orden importa: cada paso necesita que el anterior esté terminado.

| Cuándo | Qué |
|---|---|
| Último día del mes | Todos envían sus horas y sus gastos |
| Día 1 | Se aprueba |
| Días 2 y 3 | Se factura |
| Día 4 | Se repasan los cobros |
| Día 5 | Se cierra |

Son fechas orientativas. Elegid las vuestras y mantenedlas todos los meses.

## 1. Completar las horas

**Lo hace Luis**, y con él todo el equipo.

1. Abre [Tiempo](app:/time) y la pestaña {{time_page.tab_week}}.
2. Repasa que no falte ningún día de noviembre.
3. En cada semana pendiente, pulsa {{timesheets.enviar}}. Pasa a {{timesheets.submitted}}.

Los gastos de noviembre también se envían ahora: [De un gasto a su reembolso](manual:flujo-gasto-a-reembolso).

## 2. Ver quién falta

**Lo hace Ana.**

1. Abre [Tiempo › Semana](app:/timesheets) y la pestaña {{timesheets.tab_equipo}}.
2. Pon en {{timesheets.equipo_desde}} y {{timesheets.equipo_hasta}} las fechas de noviembre.
3. Filtra por {{timesheets.estado_borrador}}. Son las semanas que nadie ha enviado todavía: avisa a esas personas.

> [!importante] Quien no ha apuntado nada en una semana puede no salir en la lista. Compárala con la gente de tu equipo.

## 3. Aprobar las horas

**Lo hace Ana.** Nadie aprueba las suyas.

1. Abre la pestaña de pendientes y, en la fila de Luis, pulsa {{timesheets.revisar}}.
2. Comprueba que las horas están en su proyecto y que las facturables están marcadas.
3. Pulsa {{timesheets.approve}}. Si algo no cuadra, escribe una nota y pulsa {{timesheets.rechazar}}: Luis la corrige y la vuelve a enviar.
4. Repite hasta que no quede ninguna pendiente de noviembre.

Aprueba también los gastos. Las horas sin aprobar no entran en las facturas.

## 4. Facturar

**Lo hace Ana**, proyecto a proyecto.

1. Abre [{{nav.invoices}}](app:/invoices) y pulsa {{invoices.new_invoice}}.
2. Elige el proyecto, pon el periodo del 1 al 30 de noviembre y pulsa {{invoices.generate_lines}}.
3. Comprueba las líneas, los impuestos y el vencimiento, y pulsa {{invoices.create_invoice}}. Queda en {{invoices.status_draft}}.
4. Cuando esté bien, pulsa {{invoices.send}}, descarga el documento y házselo llegar al cliente.
5. Si hay proyectos que se cobran por partes, abre [{{nav.milestone_billing}}](app:/milestone-billing) y genera la factura de los hitos aprobados.

Está contado con más detalle en [Facturas y cobros](manual:facturas-y-cobros).

> [!consejo] Al terminar, vuelve a pulsar {{invoices.generate_lines}} en cada proyecto para noviembre. Si no sale nada, no te has dejado horas aprobadas sin facturar.

## 5. Poner los cobros al día

**Lo hace Ana**, con el extracto del banco delante.

1. Abre cada factura cobrada y, en {{cobros.titulo}}, pulsa {{cobros.registrar}}.
2. Comprueba el importe y la fecha, copia la {{cobros.referencia}} y pulsa {{cobros.guardar}}.
3. Pulsa {{cobros.conciliar}} en los que ya has visto en el extracto.
4. Mira las que están como {{invoices.status_overdue}} y reclámalas.

## 6. Repasar las cifras

**Lo hace Ana.** Es la última ocasión de corregir sin pedir permiso.

1. Abre [{{nav.profitability}}](app:/profitability) y busca proyectos con un margen raro. Suele ser una tarifa equivocada u horas apuntadas en otro proyecto.
2. Corrige lo que haga falta antes de seguir.

## 7. Cerrar el mes

**Lo hace Ana.** También pueden dirección y RR. HH.

1. Abre [{{ajustes.s_cierre_de_periodos}}](app:/settings/cierre-de-periodos).
2. En {{cierre.cerrar_titulo}}, elige {{cierre.ambito_imputaciones}} en {{cierre.col_ambito}} y noviembre en {{cierre.col_periodo}}.
3. Pulsa {{cierre.cerrar}}. Aparece en {{cierre.cerrados}}, con tu nombre.
4. Repite con {{cierre.ambito_gastos}} y {{cierre.ambito_facturas}}.
5. Si lleváis el reconocimiento de ingresos, cierra también {{cierre.ambito_ingresos}}.

Desde ahora nadie puede añadir, cambiar ni borrar nada de noviembre. Los cobros de sus facturas sí se pueden apuntar.

## Comprueba el resultado

- No queda ninguna semana de noviembre sin aprobar.
- Todas las facturas de noviembre están enviadas.
- Los cobros cuadran con el banco.
- Noviembre sale en {{cierre.cerrados}} para horas, gastos y facturas.

## Preguntas habituales

### Ha aparecido un error con el mes ya cerrado

1. En la fila del mes, pulsa {{cierre.pedir_reapertura}} y explica el {{cierre.motivo}}.
2. Alguien de dirección que no seas tú pulsa {{cierre.aprobar}}.
3. Corrige el error y vuelve a cerrar el mes.

Si nadie contesta en tres días, la petición caduca y hay que hacerla otra vez.

### Luis se olvidó de apuntar un día

Con el mes cerrado no puede. O se reabre, o se deja como está. Por eso conviene avisar a todos antes de cerrar.

### No me deja cerrar

Has elegido un mes que todavía no ha empezado, o ya estaba cerrado: búscalo en {{cierre.cerrados}}. Si eliges el mes en curso, te avisa de que no ha terminado y te pide que lo confirmes: ciérralo solo si de verdad no queda nada por apuntar.

### ¿Hay que cerrarlo todo a la vez?

No. Se puede cerrar primero las horas, para que nadie las toque, y dejar las facturas abiertas unos días más.
