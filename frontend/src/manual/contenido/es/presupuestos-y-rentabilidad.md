---
titulo: Presupuestos y rentabilidad
resumen: Planifica lo que vas a gastar, compáralo con lo real y averigua qué proyectos ganan dinero.
---
## Antes de empezar

Lo usan dirección y los jefes de proyecto. Los costes salen de las horas registradas y de los gastos: si la gente no apunta, el margen parece mejor de lo que es.

| Quieres saber | Abre |
|---|---|
| Cómo va la empresa este periodo | [{{nav.finance_dashboard}}](app:/finance-dashboard) |
| Cuánto gana cada proyecto | [{{nav.profitability}}](app:/profitability) |
| Si se cumple lo planificado | [{{nav.budgets}}](app:/budgets) |
| Cuánto ingreso corresponde a cada mes | [{{nav.revenue}}](app:/revenue) |
| Si el equipo aguanta otro proyecto | [{{nav.scenarios}}](app:/scenarios) |

## Ver qué proyectos ganan dinero

1. Abre [{{nav.profitability}}](app:/profitability) y deja {{rentabilidad_ui.proyectos_activos}}.
2. Busca los que están en {{rentabilidad_ui.riesgo_alto}} y pulsa {{rentabilidad_ui.detalle}}.
3. Compara {{rentabilidad_ui.ingresos}} y {{rentabilidad_ui.coste}}. Debajo, {{profitability.por_persona}} dice dónde se han ido las horas.
4. Mira {{rentabilidad_ui.margen_final}}: es el margen con el que acabará el proyecto si sigue igual.

![Rentabilidad de los proyectos](captura:presupuestos-y-rentabilidad-margen)

El ingreso depende de cómo se cobra el proyecto:

| Cómo se cobra | Qué ingreso cuenta |
|---|---|
| Por horas | Las horas facturables por su tarifa |
| A precio cerrado | El importe del contrato según el avance de las tareas. Si está completado, entero |
| Con cuota mensual | La cuota de cada mes, esté facturada o no |

> [!consejo] En los proyectos a precio cerrado, ten las tareas al día: si el avance está atrasado, parecerá que pierden dinero.

Para encontrar al cliente menos rentable, elige {{rentabilidad_ui.evo_por_cliente}} en {{rentabilidad_ui.evo_desglose}}.

El nombre de cada proyecto es un enlace a su ficha. En el [{{nav.finance_dashboard}}](app:/finance-dashboard), las barras llevan al cliente o a las oportunidades.

## Hacer un presupuesto

Ejemplo: el presupuesto de un proyecto de Acme Industries.

1. Abre [{{nav.budgets}}](app:/budgets) y pulsa {{pres.nuevo}}.
2. En {{pres.ambito}}, elige {{pres.ambito_proyecto}} y, después, el proyecto. Si todavía no existe, elige {{pres.ambito_proyecto_previsto}}.
3. Ponle nombre y fechas, y pulsa {{pres.crear}}.
4. En {{pres.tab_partidas}}, añade cada gasto y cada ingreso: di cómo se calcula, pon el importe y pulsa {{pres.anadir}}. El total se actualiza solo.
5. Pulsa {{pres.enviar}}.

![Presupuestos del ejercicio](captura:presupuestos-y-rentabilidad-presupuestos)

Para no empezar de cero, en {{pres.empezar_de}} puedes partir de una plantilla o copiar otro presupuesto con un ajuste en porcentaje.

### Aprobarlo

Quien lo aprueba abre el presupuesto y pulsa {{pres.aprobar}}. Para rechazarlo tiene que escribir el motivo. Lo aprobado queda congelado: si hay que cambiarlo, pulsa {{pres.nueva_version}}.

### Seguirlo

1. Abre el presupuesto aprobado y ve a {{pres.tab_seguimiento}}: compara mes a mes lo planificado con lo real.
2. En {{pres.tab_control}} ves también lo comprometido, que es lo pedido y aún no facturado.
3. Para mover dinero entre partidas, pide un traspaso en {{pres.tab_pedidos}}.

El {{pres.tab_cuadro}} reúne todos: en rojo, los que ya se han pasado o van camino de pasarse.

### Corregirlo

Mientras esté en borrador o rechazado, {{presup88.editar_cabecera}} cambia su nombre, sus fechas y sus notas. Las plantillas y las campañas de presupuestos también se abren y se editan, sin afectar a los presupuestos ya creados.

## Probar qué pasaría con otro proyecto

1. Abre [{{nav.scenarios}}](app:/scenarios) y pulsa {{scenarios.nuevo_escenario}}.
2. Ponle nombre y elige las semanas que quieres simular.
3. Añade el proyecto que te gustaría coger, con sus horas y sus fechas, y pulsa {{scenarios.anadir_proyecto}}.
4. Pulsa {{scenarios.crear_escenario}}, ábrelo y pulsa {{scenarios.calcular}}.

Te dice si es {{scenarios.viable}} y qué semanas se sobrecargan. No cambia nada de los proyectos reales.

Para cambiar la simulación, pulsa {{common.edit}}: puedes añadir o quitar proyectos. Al guardar se borra el resultado y hay que volver a calcularlo.

## Repartir los ingresos por meses

Es para quien lleva la contabilidad: reconoce cada ingreso en el mes en que se gana, no en el que se cobra.

1. Abre [{{nav.revenue}}](app:/revenue) y elige el {{revenue_page.ejercicio}}.
2. Comprueba que cada proyecto tiene su contrato en {{revenue_page.tab_contratos}}. Las ventas convertidas en proyecto lo crean solas.
3. Pulsa {{revenue_page.ejecutar_reconocimiento}} y revisa las {{revenue_page.tab_entradas}}.
4. Cuando el mes esté bien, pulsa {{revenue.cerrar_periodo}}.

> [!ojo] Un mes cerrado no se toca. Para corregirlo hay que pedir la reapertura, y la aprueba otra persona.

Los contratos de ingresos se abren y se corrigen. Cuando entregues lo que prometiste en uno, marca {{ingresos88.obligacion_cumplida}}; si no pones fecha, vale la de hoy.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{profitability.sin_detalle_por_persona}} | Nadie ha registrado horas en el proyecto |
| {{pagina_findash.margen_real_incompleto}} | Faltan costes de algunas personas: los completa dirección |
| Las horas que acabas de apuntar no salen en el real | Vuelve a abrir la pantalla en un minuto |
| Junto a los filtros pone «Calculado el … (hace …)» | Las cifras salen de un resumen que se rehace cada pocos minutos: lo que cambió después aún no está. Vuelve a abrir la pantalla más tarde |
| No puedes cambiar un presupuesto aprobado | Crea una versión nueva |
| {{revenue_page.sin_mes_terminado}} | Espera a que acabe el mes o elige otro ejercicio |
| {{pres.sin_areas}} | Dirección tiene que crear las áreas antes |
