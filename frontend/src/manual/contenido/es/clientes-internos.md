---
titulo: Clientes internos
resumen: Trata a los departamentos de tu empresa como clientes, con su coste, su presupuesto y sus cargos.
---
## Antes de empezar

Lo usan dirección y los jefes de proyecto. Emitir, anular y exportar cargos es solo de dirección.

Una unidad interna es un departamento, un área o una empresa del grupo que recibe trabajo de tu equipo. Su gente sigue sus proyectos y sus peticiones en [Mi departamento](manual:mi-departamento).

## Dar de alta una unidad

1. Abre [{{nav.clients}}](app:/clients) y pulsa {{clients.new_client}}.
2. En {{internos.campo_tipo}}, elige {{internos.tipo_interno}}.
3. Escribe el nombre y elige el {{internos.campo_departamento}}, el {{internos.campo_centro_coste}} y el {{internos.campo_responsable}}. Con esos datos se sabe qué personas son de la unidad.
4. Elige el {{internos.campo_modo}} (está en la tabla de abajo) y el {{internos.campo_metodo}}.
5. Pulsa {{internos.crear_unidad}}.

| Modo | Qué pasa con el coste |
|---|---|
| {{internos.modo_showback}} | Se le enseña a la unidad, sin cobrárselo |
| {{internos.modo_chargeback}} | Se le carga cada mes en contabilidad |
| {{internos.modo_intercompania}} | Es un cargo entre empresas del grupo |

> [!importante] Si vas a cargar el coste, rellena la {{internos.campo_cuenta_erp}}: sin ella los cargos no se pueden exportar.

## Ver cuánto cuesta cada unidad

1. Abre [{{nav.internal_clients}}](app:/internal-clients). El {{internos.tab_cuadro}} compara presupuesto y gasto real de todas.
2. Cambia el {{internos.anio}} si quieres mirar atrás.
3. Pulsa una unidad para abrir su ficha: sus personas, en qué se ha ido el dinero, sus aplicaciones y si el soporte llega a tiempo.

![Coste y presupuesto de las unidades internas](captura:clientes-internos-cuadro)

### Corregir quién es de la unidad

Las personas salen solas de su departamento, área o centro de coste. Si alguien tiene además un papel especial (por ejemplo, quien firma las entregas), elígelo en {{internos.persona}} y {{internos.designacion}}, y pulsa {{internos.designar}}.

En la ficha, cada coste de un proyecto enlaza con él.

## Pasar el cargo del mes

1. En {{internos.tab_cargos}}, pulsa {{internos.generar_borrador}}.
2. Elige la unidad y el mes, y pulsa {{internos.generar}}.
3. Abre el cargo y revisa sus {{internos.lineas}}.
4. Dirección pulsa {{internos.accion_issue}}. El cargo recibe su número.

Si avisa de {{internos.excede_presupuesto}}, queda {{internos.cargo_estado_por_aprobar}}: tiene que decidirlo, con una nota, una persona distinta de la que lo generó.

![Cargos internos por unidad y mes](captura:clientes-internos-cargos)

### Llevarlo a contabilidad

1. Pulsa {{internos.exportar_legible}} y comprueba el fichero. Esto no cambia nada.
2. Pulsa {{internos.exportar_csv}} para descargar el que se carga en contabilidad. Los cargos pasan a {{internos.cargo_estado_exportado}}.

## Medir si el proyecto ha merecido la pena

1. En {{internos.tab_beneficios}}, elige el proyecto.
2. Pulsa {{internos.nuevo_beneficio}}. Escribe qué mejora, la {{internos.linea_base}} (cómo estaba antes), el {{internos.objetivo}} y quién responde de conseguirlo.
3. Pulsa {{common.save}}. Cuando haya datos, edítalo y rellena el valor {{internos.real}}: la {{internos.consecucion}} se calcula sola.

El uso se trabaja aparte: en la ficha de la unidad, {{internos.adopcion}} recoge las acciones previstas y a cuánta gente han llegado.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{internos.sin_unidades}} | Da de alta la unidad desde Clientes, con el tipo interno |
| {{internos.sin_personas}} | Completa el departamento, el área o el centro de coste de la unidad y de las fichas de la gente |
| {{internos.sin_lineas}} en el borrador | Ese mes no hay costes a nombre de la unidad: comprueba que sus proyectos la tienen como cliente |
| No puedes aprobar el cargo | Lo generaste tú: le toca a otra persona |
| Un cargo no se exporta | Falta la {{internos.campo_cuenta_erp}} en la unidad |
