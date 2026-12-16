---
titulo: 从费用到报销
resumen: Luis 自掏腰包打车，Ana 批准，Luis 拿回钱。完整流程，逐步说明。
---
## 示例

Luis Vega 打车去了 Acme Industries 的办公室，花了 37.50 €。他希望公司把这笔钱还给他。他的项目经理 Ana Torres 需要批准。

| 人员 | 角色 | 工作内容 |
|---|---|---|
| Luis Vega | 开发人员 | 记录费用，附上收据并提交 |
| Ana Torres | 项目经理 | 核对费用、批准，并标记已付款 |

> [!consejo] 您可以使用演示用户跟着操作。请填写一个您认得出的描述，以便找到自己的那一笔。

## 1. 记录费用

**由 Luis 操作。**

1. 打开[费用](app:/expenses)，点击 {{expenses.nuevo_gasto}}。
2. 在 {{expenses.descripcion}} 中填写“去 Acme 的出租车”。
3. 选择 {{expenses.category}}，以及 Acme 的 {{expenses.proyecto}}。
4. 在 {{expenses.importe_obligatorio}} 中填写 37.50，并核对 {{expenses.fecha_del_gasto}}。
5. 如果这笔打车费最终由客户承担，请勾选 {{expenses.gasto_facturable_al_cliente}}。
6. 点击 {{expenses.crear_gasto}}。

该费用以 {{expenses.st_draft}} 状态显示在 {{expenses.tab_mis}} 中。在提交之前，它只是一条备忘。

## 2. 附上收据

**由 Luis 操作。** 没有凭证，很多公司不会付款。

1. 点击费用的描述将其打开。
2. 在 {{gas.justificantes}} 中选择文档类型，点击 {{gas.adjuntar}}，然后选择收据的照片或 PDF。
3. 阅读 {{gas.politicas}}。如果显示 {{gas.veredicto_faltan}}，会说明还缺哪份文档或哪项说明。

## 3. 提交

**由 Luis 操作。**

1. 在费用所在行点击 {{expenses.enviar}}。
2. 发送之前，查看 {{gas.quien_aprueba}}。您可以由此知道要等谁。
3. 点击 {{gas.enviar_ahora}}。

费用变为 {{expenses.st_submitted}}。如果 Luis 现在发现有错，可以点击 {{expenses.retirar}}，更正后再次提交。

## 4. 批准

**由 Ana 操作。** 她会收到通知。在哪里作出决定，取决于贵公司如何审批费用。

**如果公司设有费用审批流程：**

1. 打开[审批](app:/approvals)，点击该申请的标题。
2. 核对金额、项目以及是否附有凭证。
3. 如有需要，填写备注，然后点击 {{approvals.approve_action}}。

当需要多人审批时，费用会转给下一个人。只有最后一个人决定后，才算批准。

**如果没有：**

1. 打开[费用](app:/expenses)，进入 {{expenses.tab_pendientes}} 选项卡。
2. 在 Luis 的费用上点击 {{expenses.revisar}}。
3. 核对金额和收据，然后点击 {{expenses.approve}}。

两种情况下，费用都变为 {{expenses.st_approved}}，Luis 会收到通知。

> [!importante] 没有人能批准或标记自己的费用为已付款，Ana 和管理层也不例外。Ana 的费用由其他人决定。

## 5. 如果 Ana 驳回

假设收据看不清。Ana 写下原因“看不清金额”，然后点击 {{expenses.rechazar}}。

**现在轮到 Luis：**

1. 打开[费用](app:/expenses)。该费用处于 {{expenses.st_rejected}} 状态，并显示原因。
2. 点击 {{expenses.editar}}，更正需要改的地方，然后点击 {{expenses.guardar_cambios}}。费用回到 {{expenses.st_draft}}。
3. 附上一张清晰的收据。
4. 再次点击 {{expenses.enviar}}。Ana 会再次收到。

## 6. 付款并标记为已报销

**由 Ana 操作。** 管理层和人力资源也可以操作。款项通过常规渠道支付，例如转账或工资。Contecflow 不转移资金：它只记录已经完成。

1. 打开[费用](app:/expenses)，进入 {{expenses.tab_equipo}} 选项卡。
2. 找到 Luis 的费用。它必须处于 {{expenses.st_approved}} 状态。
3. 付款完成后，点击 {{expenses.reembolsar}}。

费用变为 {{expenses.st_reimbursed}}。至此流程结束。

## 检查结果

- Luis 在 {{expenses.tab_mis}} 中看到该费用为 {{expenses.st_reimbursed}}。
- 费用详情中保留着收据以及谁作出决定的信息。
- Ana 的待处理列表中不再有它。
- 该成本计入 Acme 项目。如果它是可计费的，可以向客户收取。

## 常见问题

### 我提交了费用，但没有进展

打开该费用，查看现在轮到谁。如果那个人在休假，可能已委托了审批；如果没有，请自己提醒对方。

### 为什么 Ana 不能在“费用”中批准？

因为贵公司设有审批流程，或者该费用超过了限额，需要更多人参与。这种情况下，要在[审批](app:/approvals)中决定。

### 谁来决定审批流程？

管理层，在[设置 › 审批流](app:/settings/approval-workflows)中。那里规定有多少人审批，以及从多少金额起适用。

### 批准时出现预算错误

项目没有足够的预算来支付这笔费用。请先联系项目负责人，再重试。

### 我同一次出差有好几笔费用

在 {{gas.viaje}} 中给它们填写相同的名称。每笔费用仍单独提交。其余内容见[您的费用](manual:gastos)。
