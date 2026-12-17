---
titulo: Oportunidades y contratos
resumen: Sigue una venta desde el primer contacto, conviértela en proyecto y deja por escrito las condiciones.
---
## Antes de empezar

Lo usan dirección y los jefes de proyecto. Si quieres ver la venta entera, hasta el cobro, sigue [De la oportunidad al cobro](manual:flujo-oportunidad-a-cobro).

## Apuntar una oportunidad

1. Abre [{{nav.pipeline}}](app:/pipeline) y pulsa {{pipeline.new_opportunity}}.
2. Escribe el {{pipeline.opportunity_name}} y elige el {{pipeline.cliente_existente}}. Si es nuevo, escribe su nombre en {{pipeline.client_name}}.
3. Pon el {{pipeline.value}} y la {{pipeline.probability}}. Multiplicados dan el valor ponderado, que es el que conviene mirar al hacer previsiones.
4. Elige el {{pipeline.tipo_de_contrato}} y, si los sabes, la fecha de inicio y el {{pipeline.expected_close}}.
5. Pulsa {{pagina_pipe.crear_oportunidad}}. La tarjeta sale en la columna {{pipeline.stage_lead}}.

![Embudo de ventas por etapas](captura:oportunidades-y-contratos-embudo)

## Hacerla avanzar

1. En la tarjeta, elige la etapa nueva en {{pagina_pipe.mover_a_etapa}}.
2. Al llegar a {{pipeline.stage_proposal}}, pulsa {{pagina_pipe.ver_detalles_y_gestionar_propuesta}} y, en la ficha, {{pagina_pipe.generar_propuesta}}.
3. Pulsa {{pagina_pipe.ver_propuesta}} y revísala entera antes de mandarla.
4. Cuando se la hayas hecho llegar al cliente, pulsa {{pipeline.marcar_como_enviada_al_cliente}}. Queda la fecha.

Si se pierde, muévela a {{pipeline.stage_lost}} en lugar de borrarla: así la {{pagina_pipe.win_rate}} dice la verdad.

### Apuntar lo que vas hablando

1. Pulsa la tarjeta para abrir la ficha y ve a {{oportunidad88.actividades}}.
2. Elige si ha sido una nota, una llamada, un correo o una reunión.
3. Cuenta {{oportunidad88.que_ha_pasado}} y pulsa {{oportunidad88.apuntar}}.

Así, quien siga con la venta sabe dónde quedó. En {{oportunidad88.plantilla}} eliges con qué texto se genera la propuesta; se preparan en [{{ajustes.s_propuestas}}](app:/settings/propuestas).

## Convertirla en proyecto

1. En la ficha de la oportunidad, pulsa {{pagina_pipe.convertir_a_proyecto}} y confirma.
2. Abre el proyecto nuevo, pon a su equipo y actívalo. Se explica en [Proyectos](manual:proyectos).

La oportunidad queda ganada y enlazada con el proyecto. Solo se puede hacer una vez.

## Dar de alta un contrato

1. Abre [{{nav.contracts}}](app:/contracts) y pulsa {{contracts.new_contract}}.
2. Escribe el nombre y elige el proyecto y el cliente.
3. Elige el {{contracts.tipo_de_contrato}} y rellena lo que pide cada uno (está en la tabla de abajo).
4. Pon las fechas y las {{contracts.condiciones_de_pago}}, y pulsa {{contractspage.crear_contrato}}.

| Tipo | Qué hay que poner |
|---|---|
| {{contractspage.tipo_fixed_price}} | El importe total |
| {{contractspage.tipo_time_material}} | La tarifa por hora |
| {{contractspage.tipo_retainer}} | El importe de cada mes |
| {{contractspage.tipo_hourly_bag}} | Las horas incluidas y la tarifa |

![Contratos con su importe y su vencimiento](captura:oportunidades-y-contratos-contratos)

Los contratos que están a punto de acabar avisan de los días que les quedan.

### Pedir trabajo dentro de un contrato

Si el contrato es un marco y el trabajo se encarga por partes, usa órdenes de trabajo (OT).

1. Abre el contrato y pulsa {{contracts.nueva_ot}}.
2. Escribe el {{contracts.nombre_de_la_orden}}, el importe, las horas y las fechas.
3. Pulsa {{contractspage.crear_ot}}. Cambia su estado según avance.

### Cambiar o eliminar un contrato

Ábrelo y pulsa {{common.edit}}. El cliente, el tipo y la fecha de inicio solo se cambian mientras es un borrador; después, cancélalo y crea otro. Una orden de trabajo se corrige igual, desde el contrato.

Eliminar un contrato es cosa de dirección, y solo se puede si no tiene órdenes de trabajo.

## Revisar un contrato con IA

1. Abre [{{nav.contracts_ai}}](app:/contracts-ai).
2. Elige {{contractsaipage.modo_texto}} o {{contractsaipage.modo_pdf}} y añade el contrato.
3. Pulsa {{contractsaipage.analizar}}.

Al terminar tienes un resumen del alcance, las cláusulas y los riesgos. Con {{contractsaipage.ver_cita}} compruebas de qué frase del contrato sale cada cosa.

> [!ojo] La IA ayuda a leer, no da validez legal. Antes de firmar, que lo revise quien lleve lo jurídico.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{pagina_pipe.nombre_y_cliente_son_obligatorios}} | Elige un cliente de la lista o escribe el nombre del nuevo |
| {{pipeline.no_se_convierte_perdida}} | Si ha vuelto a la vida, muévela antes a una etapa abierta |
| {{contractspage.err_fin_antes_inicio}} | Corrige las fechas: están al revés |
| {{contractspage.err_tarifa_tm}} | Escribe la tarifa; sin ella las horas no tendrían precio |
| El PDF no se puede analizar | Es una imagen escaneada o pesa más de 10 MB: pega el texto |
