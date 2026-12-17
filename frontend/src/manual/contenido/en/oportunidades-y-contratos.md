---
titulo: Opportunities and contracts
resumen: Follow a sale from first contact, turn it into a project and put the terms in writing.
---
## Before you start

Used by management and project managers. If you want to see the whole sale, through to payment, follow [From opportunity to payment](manual:flujo-oportunidad-a-cobro).

## Recording an opportunity

1. Open [{{nav.pipeline}}](app:/pipeline) and press {{pipeline.new_opportunity}}.
2. Enter the {{pipeline.opportunity_name}} and choose the {{pipeline.cliente_existente}}. If it is new, type its name in {{pipeline.client_name}}.
3. Enter the {{pipeline.value}} and the {{pipeline.probability}}. Multiplied together they give the weighted value, which is the one to look at when forecasting.
4. Choose the {{pipeline.tipo_de_contrato}} and, if you know them, the start date and the {{pipeline.expected_close}}.
5. Press {{pagina_pipe.crear_oportunidad}}. The card appears in the {{pipeline.stage_lead}} column.

![Sales funnel by stage](captura:oportunidades-y-contratos-embudo)

## Moving it forward

1. On the card, choose the new stage in {{pagina_pipe.mover_a_etapa}}.
2. When it reaches {{pipeline.stage_proposal}}, press {{pagina_pipe.ver_detalles_y_gestionar_propuesta}} and, on the record, {{pagina_pipe.generar_propuesta}}.
3. Press {{pagina_pipe.ver_propuesta}} and read it all through before sending it.
4. Once you have got it to the client, press {{pipeline.marcar_como_enviada_al_cliente}}. The date is recorded.

If it is lost, move it to {{pipeline.stage_lost}} instead of deleting it: that way the {{pagina_pipe.win_rate}} tells the truth.

### Recording what you discuss

1. Press the card to open the details and go to {{oportunidad88.actividades}}.
2. Choose whether it was a note, a call, an email or a meeting.
3. Fill in {{oportunidad88.que_ha_pasado}} and press {{oportunidad88.apuntar}}.

That way, whoever carries on with the sale knows where it was left. In {{oportunidad88.plantilla}} you choose which text the proposal is generated with; the texts are prepared in [{{ajustes.s_propuestas}}](app:/settings/propuestas).

## Turning it into a project

1. On the opportunity's record, press {{pagina_pipe.convertir_a_proyecto}} and confirm.
2. Open the new project, add its team and activate it. This is explained in [Projects](manual:proyectos).

The opportunity is marked as won and linked to the project. It can only be done once.

## Adding a contract

1. Open [{{nav.contracts}}](app:/contracts) and press {{contracts.new_contract}}.
2. Enter the name and choose the project and the client.
3. Choose the {{contracts.tipo_de_contrato}} and fill in what each one asks for (it is in the table below).
4. Enter the dates and the {{contracts.condiciones_de_pago}}, and press {{contractspage.crear_contrato}}.

| Type | What to enter |
|---|---|
| {{contractspage.tipo_fixed_price}} | The total amount |
| {{contractspage.tipo_time_material}} | The hourly rate |
| {{contractspage.tipo_retainer}} | The amount for each month |
| {{contractspage.tipo_hourly_bag}} | The included hours and the rate |

![Contracts with their amount and expiry](captura:oportunidades-y-contratos-contratos)

Contracts that are about to end warn you of the days they have left.

### Ordering work within a contract

If the contract is a framework and the work is ordered in parts, use work orders (WOs).

1. Open the contract and press {{contracts.nueva_ot}}.
2. Enter the {{contracts.nombre_de_la_orden}}, the amount, the hours and the dates.
3. Press {{contractspage.crear_ot}}. Change its status as it progresses.

### Changing or deleting a contract

Open it and press {{common.edit}}. The client, the type and the start date can only be changed while it is a draft; after that, cancel it and create another. A work order is corrected the same way, from the contract.

Deleting a contract is for management, and it is only possible if it has no work orders.

## Reviewing a contract with AI

1. Open [{{nav.contracts_ai}}](app:/contracts-ai).
2. Choose {{contractsaipage.modo_texto}} or {{contractsaipage.modo_pdf}} and add the contract.
3. Press {{contractsaipage.analizar}}.

When it finishes you have a summary of the scope, the clauses and the risks. With {{contractsaipage.ver_cita}} you can check which sentence in the contract each point comes from.

> [!ojo] The AI helps you read; it has no legal validity. Before signing, have it reviewed by whoever handles legal matters.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{pagina_pipe.nombre_y_cliente_son_obligatorios}} | Choose a client from the list or type the new one's name |
| {{pipeline.no_se_convierte_perdida}} | If it has come back to life, first move it to an open stage |
| {{contractspage.err_fin_antes_inicio}} | Correct the dates: they are the wrong way round |
| {{contractspage.err_tarifa_tm}} | Enter the rate; without it the hours would have no price |
| The PDF cannot be analysed | It is a scanned image or it is over 10 MB: paste the text |
