---
titulo: 商机与合同
resumen: 从首次接触开始跟进一笔销售，将其转为项目，并把条件落实到书面。
---
## 开始之前

由管理层和项目经理使用。如果想看完整的销售过程直到收款，请参阅[从商机到收款](manual:flujo-oportunidad-a-cobro)。

## 登记商机

1. 打开[{{nav.pipeline}}](app:/pipeline)，点击 {{pipeline.new_opportunity}}。
2. 填写 {{pipeline.opportunity_name}}，并选择 {{pipeline.cliente_existente}}。如果是新客户，在 {{pipeline.client_name}} 中填写其名称。
3. 填写 {{pipeline.value}} 和 {{pipeline.probability}}。两者相乘得到加权金额，做预测时应该看这个数字。
4. 选择 {{pipeline.tipo_de_contrato}}，如果知道，再填写开始日期和 {{pipeline.expected_close}}。
5. 点击 {{pagina_pipe.crear_oportunidad}}。卡片会出现在 {{pipeline.stage_lead}} 列中。

![按阶段划分的销售漏斗](captura:oportunidades-y-contratos-embudo)

## 推进商机

1. 在卡片上，通过 {{pagina_pipe.mover_a_etapa}} 选择新的阶段。
2. 到达 {{pipeline.stage_proposal}} 时，点击 {{pagina_pipe.ver_detalles_y_gestionar_propuesta}}，然后在详情中点击 {{pagina_pipe.generar_propuesta}}。
3. 点击 {{pagina_pipe.ver_propuesta}}，在发出之前通读一遍。
4. 把它交给客户后，点击 {{pipeline.marcar_como_enviada_al_cliente}}。系统会记录日期。

如果丢单，请把它移到 {{pipeline.stage_lost}}，而不是删除：这样 {{pagina_pipe.win_rate}} 才真实。

### 记录沟通情况

1. 点击卡片打开详情，进入 {{oportunidad88.actividades}}。
2. 选择是备注、电话、邮件还是会议。
3. 填写 {{oportunidad88.que_ha_pasado}}，然后点击 {{oportunidad88.apuntar}}。

这样，后续跟进销售的人就知道进展到了哪里。在 {{oportunidad88.plantilla}} 中选择用哪份文本生成方案；这些文本在[{{ajustes.s_propuestas}}](app:/settings/propuestas)中准备。

## 转为项目

1. 在商机详情中，点击 {{pagina_pipe.convertir_a_proyecto}} 并确认。
2. 打开新项目，配置团队并激活。具体说明见[项目](manual:proyectos)。

商机会变为已赢得，并与该项目关联。只能操作一次。

## 登记合同

1. 打开[{{nav.contracts}}](app:/contracts)，点击 {{contracts.new_contract}}。
2. 填写名称，并选择项目和客户。
3. 选择 {{contracts.tipo_de_contrato}}，并填写各类型所需的内容（见下表）。
4. 填写日期和 {{contracts.condiciones_de_pago}}，然后点击 {{contractspage.crear_contrato}}。

| 类型 | 需要填写什么 |
|---|---|
| {{contractspage.tipo_fixed_price}} | 总金额 |
| {{contractspage.tipo_time_material}} | 每小时费率 |
| {{contractspage.tipo_retainer}} | 每月金额 |
| {{contractspage.tipo_hourly_bag}} | 包含的工时和费率 |

![合同及其金额和到期日](captura:oportunidades-y-contratos-contratos)

即将到期的合同会提醒您还剩多少天。

### 在合同内下达工作

如果合同是框架合同，工作分批委托，请使用工单（OT）。

1. 打开合同，点击 {{contracts.nueva_ot}}。
2. 填写 {{contracts.nombre_de_la_orden}}、金额、工时和日期。
3. 点击 {{contractspage.crear_ot}}。随着进展更改其状态。

### 修改或删除合同

打开合同并点击 {{common.edit}}。客户、类型和开始日期只能在草稿状态下修改；之后请取消该合同并新建一份。工作订单也以同样方式在合同中更正。

删除合同由管理层负责，并且只有在没有工作订单时才能删除。

## 用 AI 审阅合同

1. 打开[{{nav.contracts_ai}}](app:/contracts-ai)。
2. 选择 {{contractsaipage.modo_texto}} 或 {{contractsaipage.modo_pdf}}，并添加合同。
3. 点击 {{contractsaipage.analizar}}。

完成后，您会得到范围、条款和风险的摘要。使用 {{contractsaipage.ver_cita}}，可以核对每一项内容出自合同中的哪句话。

> [!ojo] AI 帮助您阅读，但不具备法律效力。签署之前，请让负责法务的人审阅。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{pagina_pipe.nombre_y_cliente_son_obligatorios}} | 从列表中选择一个客户，或填写新客户的名称 |
| {{pipeline.no_se_convierte_perdida}} | 如果它重新有了希望，请先把它移到一个进行中的阶段 |
| {{contractspage.err_fin_antes_inicio}} | 请更正日期：开始和结束填反了 |
| {{contractspage.err_tarifa_tm}} | 请填写费率；没有费率，工时就没有价格 |
| 无法分析 PDF | 它是扫描图片，或超过 10 MB：请粘贴文本 |
