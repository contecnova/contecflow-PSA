---
titulo: 您的费用
resumen: 记录费用，附上凭证，提交审批，并跟踪其状态直到您拿到报销。
---
## 开始之前

请准备好收据，照片或 PDF 均可。如果费用属于某个项目，请确认您在该项目的团队中。

## 记录费用

Luis 花了 37.50 € 打车去见 Acme Industries。

1. 打开[费用](app:/expenses)，点击 {{expenses.nuevo_gasto}}。
2. 在 {{expenses.descripcion}} 中写明是什么：“去 Acme 的出租车”。
3. 选择 {{expenses.category}} 和 {{expenses.proyecto}}。
4. 填写 {{expenses.importe_obligatorio}} 和 {{expenses.fecha_del_gasto}}。
5. 如果要向客户收取，请勾选 {{expenses.gasto_facturable_al_cliente}}。
6. 点击 {{expenses.crear_gasto}}。

该费用以 {{expenses.st_draft}} 状态显示在 {{expenses.tab_mis}} 中。目前还没有其他人看到。

![Luis 的费用，保存之前](captura:gastos-nuevo)

> [!consejo] 使用 {{expenses.subir_recibo}}，AI 会读取收据照片并自动填写各字段。保存之前请检查。

## 附上凭证

1. 在列表中点击费用的描述。
2. 在 {{gas.justificantes}} 中选择文档类型，点击 {{gas.adjuntar}}。
3. 查看 {{gas.politicas}} 部分：它会说明该费用是否符合公司规定，或还缺什么。

如果费用属于多个项目，请直接在 {{gas.reparto}} 中分摊。百分比之和必须为 100。

## 提交审批

1. 在费用所在行点击 {{expenses.enviar}}。
2. 阅读由谁审批，以及是否还缺少什么。
3. 点击 {{gas.enviar_ahora}}。

费用变为 {{expenses.st_submitted}}。有人作出决定后，您会收到通知。

| 状态 | 含义 |
|---|---|
| {{expenses.st_draft}} | 您可以修改或删除 |
| {{expenses.st_submitted}} | 等待决定。使用 {{expenses.retirar}} 可以取回并更正 |
| {{expenses.st_approved}} | 已接受，等待付款 |
| {{expenses.st_rejected}} | 未被接受。原因显示在费用中 |
| {{expenses.st_reimbursed}} | 款项已付给您 |

## 更正被驳回的费用

1. 在该行中阅读原因。
2. 点击 {{expenses.editar}}，更正需要改的地方，然后点击 {{expenses.guardar_cambios}}。费用回到 {{expenses.st_draft}}。
3. 如果之前缺少凭证，现在补上。
4. 再次点击 {{expenses.enviar}}。

## 记录里程或出差

- **自驾：** 填写 {{gas.km}}，金额留空。系统会按公司的费率自动计算。
- **多人用餐：** 在 {{gas.asistentes}} 中填写你们一共几个人，包括您自己。
- **包含多笔费用的出差：** 在所有费用的 {{gas.viaje}} 中填写相同的名称。这样它们会一起核对。

## 批准团队的费用

**由管理层、项目经理和人力资源操作。**

1. 打开 {{expenses.tab_pendientes}} 选项卡，点击 {{expenses.revisar}}。
2. 核对金额和凭证。
3. 点击 {{expenses.approve}}。若要退回，请先写明原因，再点击 {{expenses.rechazar}}。

付款完成后，在 {{expenses.tab_equipo}} 选项卡中点击 {{expenses.reembolsar}}。完整流程见[从费用到报销](manual:flujo-gasto-a-reembolso)。

## 把费用导出到 Excel

点击 {{expenses.exportar_excel}}。您会下载自己的费用。管理层、项目经理、团队负责人和人力资源可以下载全公司的费用。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{gas.veredicto_faltan}} | 打开该费用，附上要求的文档，或在备注中说明原因 |
| {{gas.veredicto_bloqueo}} | 该费用不符合公司的某项规定。请阅读是哪一项，并联系您的负责人 |
| 无法填写金额 | 您填写了里程：金额会自动计算。如果不是自驾费用，请删除里程 |
| 无法修改某笔费用 | 它已经提交。点击 {{expenses.retirar}} 后再更正 |
| 无法批准自己的费用 | 没有人能批准自己的：需要由其他人操作 |
