---
titulo: De la oportunidad al cobro
resumen: El recorrido completo de una venta, con un ejemplo que puedes repetir en la demo.
---
## El ejemplo

Acme Industries quiere un portal de ventas. Lo van a pagar por horas, a 80 € la hora. Vamos a llevar esa venta desde el primer contacto hasta que el dinero está cobrado.

| Persona | Papel | Qué hace |
|---|---|---|
| Ana Torres | Jefa de proyecto | Vende, monta el proyecto, aprueba las horas, factura y apunta el cobro |
| Luis Vega | Desarrollador | Hace el trabajo y registra sus horas |

> [!consejo] Puedes seguirlo con los usuarios de la demo. Cambia el nombre del proyecto para reconocer el tuyo.

## 1. Apuntar la oportunidad

**Lo hace Ana.**

1. Abre [Pipeline](app:/pipeline) y pulsa {{pipeline.new_opportunity}}.
2. Escribe el {{pipeline.opportunity_name}}: «Portal de ventas B2B».
3. Elige Acme Industries en {{pipeline.cliente_existente}}. Si el cliente es nuevo, deja esa lista como está y escribe su nombre en {{pipeline.client_name}}.
4. Rellena {{pipeline.value}} (12000) y {{pipeline.probability}} (60).
5. Elige {{pipeline.contrato_time_material}} en {{pipeline.tipo_de_contrato}} y pon 80 en {{pipeline.tarifa_hora}}.
6. Pulsa {{pagina_pipe.crear_oportunidad}}.

![La oportunidad, lista para crearse](captura:oportunidad-nueva)

La oportunidad sale en la primera columna del embudo, con su código. Según avance la venta, muévela de etapa desde su tarjeta.

![La oportunidad en el embudo de ventas](captura:oportunidad-embudo)

## 2. Ganarla y crear el proyecto

Cuando el cliente dice que sí, no hay que volver a escribir nada: la oportunidad se convierte en proyecto.

1. En la tarjeta, pulsa el icono del ojo para abrir la ficha.
2. Pulsa {{pagina_pipe.convertir_a_proyecto}} y confirma.

La oportunidad pasa a {{pipeline.stage_won}} y la ficha enseña el código del proyecto nuevo. Solo se puede convertir una vez.

![La ficha, con el proyecto ya creado](captura:oportunidad-convertida)

## 3. Montar el equipo y activar el proyecto

1. Abre [Proyectos](app:/projects) y pulsa el nombre del proyecto.
2. En {{proyectos_ui.tab_equipo}}, pulsa {{proyectos_ui.anadir_miembro}}, elige a Luis Vega y pulsa {{proyectos_ui.confirmar_asignacion}}.
3. Pulsa {{proyectos_ui.editar_proyecto}}, cambia el {{proyectos_ui.col_estado}} a {{proyectos_ui.estado_active}} y pulsa {{projects.btn_save}}.

![Luis, a punto de entrar en el equipo](captura:proyecto-equipo)

> [!importante] Sin estos dos pasos Luis no podrá registrar horas: el proyecto nace en planificación y sin equipo.

## 4. Dar de alta el contrato

1. Abre [Contratos](app:/contracts) y pulsa {{contracts.new_contract}}.
2. Escribe el nombre y elige el proyecto y el cliente.
3. Deja el tipo en tiempo y material, pon el {{contractspage.campo_estado}} en activo y escribe la tarifa: 80.
4. Pulsa {{contractspage.crear_contrato}}. Las fechas son opcionales; puedes añadirlas más tarde.

![El contrato por horas](captura:contrato-nuevo)

## 5. Registrar las horas

**Lo hace Luis.** Apunta 2 horas en el proyecto y envía la semana. Está explicado paso a paso en [Registrar tus horas](manual:registrar-horas).

## 6. Aprobar las horas

**Lo hace Ana.** Las horas no se facturan hasta que alguien distinto de quien las hizo las aprueba.

1. Abre [Tiempo › Semana](app:/timesheets) y la pestaña de pendientes.
2. En la fila de Luis, pulsa {{timesheets.revisar}}.
3. Comprueba las horas y pulsa {{timesheets.approve}}. Si algo no cuadra, escribe una nota y pulsa {{timesheets.rechazar}}: a Luis le vuelve la semana para corregirla.

![Revisar la semana de Luis](captura:horas-revisar)

## 7. Hacer y enviar la factura

1. Abre [Facturas](app:/invoices) y pulsa {{invoices.new_invoice}}.
2. Elige el proyecto y el periodo, y pulsa {{invoices.generate_lines}}. Salen las horas aprobadas que aún no se han facturado, con su tarifa.
3. Comprueba el cliente, los impuestos y las fechas, y pulsa {{invoices.create_invoice}}. La factura queda en {{invoices.status_draft}}: todavía se puede corregir.
4. Cuando esté bien, pulsa {{invoices.send}} en su fila. Pasa a {{invoices.status_sent}} y ya no se puede cambiar.

![La factura con las horas de Luis](captura:factura-nueva)

> [!consejo] Unas horas no se pueden facturar dos veces: si vuelves a generar líneas para el mismo periodo, ya no aparecen.

## 8. Apuntar el cobro

1. Pulsa el número de la factura para abrirla.
2. En {{cobros.titulo}}, pulsa {{cobros.registrar}}. El importe propuesto es lo que falta por cobrar; cámbialo si te han pagado solo una parte.
3. Elige el {{cobros.medio}}, escribe la {{cobros.referencia}} del banco y pulsa {{cobros.guardar}}.

Con todo cobrado, la factura pasa a {{invoices.status_paid}}. Si fue solo una parte, sigue pendiente por el resto.

![Apuntar el cobro](captura:factura-cobro)

## Comprueba el resultado

- La oportunidad está ganada y enlazada con su proyecto.
- Las horas de Luis están aprobadas y facturadas.
- La factura está pagada y el pendiente de cobro es cero.

## Preguntas habituales

### No salen horas al generar la factura

Casi siempre es porque no están aprobadas, porque no se marcaron como facturables o porque el periodo no las incluye.

### ¿Quién puede hacer cada paso?

La venta, el contrato y la factura, quien tiene acceso a finanzas: dirección y jefes de proyecto. Las horas las registra cada persona, y nadie aprueba las suyas.
