---
titulo: 发票与收款
resumen: 按工时或里程碑开票，发送发票，并在款项到账时登记。
---
## 开始之前

由管理层和项目经理使用。要对工时开票，这些工时必须已审批并标记为可计费。

## 为项目的工时开票

示例：Luis 本月为 Acme Industries 完成的工时。

1. 打开[{{nav.invoices}}](app:/invoices)，点击 {{invoices.new_invoice}}。
2. 选择 {{invoices.project_label}} 和期间，然后点击 {{invoices.generate_lines}}。系统会列出尚未开票的已审批工时。
3. 核对客户、其 {{invoices.client_vat}}、{{invoices.tax_rate}} 和 {{invoices.due_date_label}}。
4. 如果客户使用订单，请把其订单号填在 {{invoices.po_reference}}。
5. 点击 {{invoices.create_invoice}}。发票初始状态为 {{invoices.status_draft}}。

![带有状态和到期日的发票](captura:facturas-y-cobros-lista)

## 更正草稿并发送

1. 点击发票编号，然后点击 {{invoices.ficha_editar}}。
2. 更正项目名称、数量或价格。可以删除行，或使用 {{invoices.ficha_anadir_linea}}。
3. 点击 {{invoices.ficha_guardar}}。
4. 点击 {{invoices.send}}。状态变为 {{invoices.status_sent}}，此后不能再修改。如果贵公司的发票需要他人审批，在等待审批期间也不能修改。
5. 点击 {{invoices.download_pdf}}，并把文件交给客户。

> [!importante] {{invoices.send}} 按钮只是把发票标记为已开具，并不会发送任何邮件。

对于已发送的发票，{{facturas88.enlace_de_pago}} 会复制客户可以用银行卡付款的地址。您的公司需要已连接收款服务。

## 登记收款

1. 打开发票，向下找到 {{cobros.titulo}}。
2. 点击 {{cobros.registrar}}。显示的金额是尚未收到的款项。
3. 如果对方只付了一部分，请修改金额。选择 {{cobros.medio}}，并抄下银行的 {{cobros.referencia}}。
4. 点击 {{cobros.guardar}}。{{cobros.saldo}} 会减少；降到零时，发票变为 {{invoices.status_paid}}。

在银行对账单上核实收款后，点击 {{cobros.conciliar}}。系统会记录是谁核实的，若不先撤销就不能删除。

> [!consejo] {{invoices.paid}} 是快捷方式：一次登记全部待收款。只在您不需要付款明细时使用。

## 按里程碑开票

适用于分阶段收款的项目：签约时、交付时、结项时。

1. 打开[{{nav.milestone_billing}}](app:/milestone-billing)，进入 {{pagina_mbill.por_proyecto}}，选择项目。
2. 点击 {{milestonebilling.nuevo_milestone_2}}。填写名称、截止日期和金额，或合同的百分比，然后点击 {{pagina_mbill.crear_milestone}}。
3. 工作完成后，点击 {{pagina_mbill.marcar_completado}} 和 {{milestonebilling.solicitar_aprobacion}}。
4. 由另一个人点击 {{pagina_mbill.aprobar}}。提出申请的人不能自己批准。
5. 点击 {{pagina_mbill.generar_factura}}。发票以草稿形式生成，金额为该里程碑的金额。

![待开票的里程碑](captura:facturas-y-cobros-hitos)

在 {{pagina_mbill.dashboard_pendientes}} 中，您可以看到所有项目中正在等待某人处理的里程碑。

点击里程碑的名称可以打开并更正。一旦申请审批，金额就不能再改。开票之后，可以从那里直接打开对应的发票。

## 撤销发票

| 情况 | 处理方法 |
|---|---|
| 处于草稿 | 更正它，或打开后点击 {{invoices.ficha_borrar}} |
| 已发送且没有收款 | 打开后点击 {{invoices.ficha_anular}}。其工时会释放，可用于其他发票。无法撤销 |
| 有一笔登记错误的收款 | 打开后点击 {{cobros.quitar}}，必要时再作废 |
| 有一笔真实的收款 | 无法作废：请更正该发票 |

## 更正发票

用于更正已发送的发票，无论是否已收款。原发票保持不变，另开一张红字发票来抵减。

1. 打开发票，点击 {{rectificativas.rectificar}}。
2. 选择{{rectificativas.motivo}}。如果要重新开票，请勾选 {{rectificativas.volver_a_facturar}}。
3. 点击 {{rectificativas.crear}}。系统会打开一张草稿，所有金额均为负数。
4. 如果只更正一部分，点击 {{invoices.ficha_editar}}，删除正确的明细行，并减少数量。请保留负号。勾选 {{rectificativas.volver_a_facturar}} 时，只有整行更正的工时和里程碑才会重新变为可开票。
5. 点击 {{invoices.send}}。之后不能再修改或作废。

示例：您给 Acme Industries 开了 10 小时，实际是 8 小时。更正该发票，将明细行保留为 **-2** 小时。

客户尚未支付的部分会自动抵减。如果客户已付款，红字发票会显示{{devoluciones85.saldo}}的金额。转账后，点击 {{devoluciones85.registrar}}。

> [!importante] 系统不会将红字发票发送给税务机关。请向您的会计师确认所在国家的要求。

## 定期开具同一张发票

适用于固定费用，例如每月的维护费。如果项目本身就是每月固定费用，系统每月会自动生成其发票草稿，包含税额和到期日，直到项目关闭。只有拥有开票权限的人才能看到这个标签页。

1. 打开[{{nav.invoices}}](app:/invoices)，点击标签页{{facturas_recurrentes.titulo}}。每一条都显示客户、项目、金额、开具周期和下次开具日期。
2. 点击{{facturas_recurrentes.nueva}}。
3. 填写{{facturas_recurrentes.nombre}}，选择{{facturas_recurrentes.cliente}}，需要时再选择{{facturas_recurrentes.proyecto}}。
4. 填写{{facturas_recurrentes.importe}}、{{facturas_recurrentes.moneda}}、{{facturas_recurrentes.iva}}，并在{{facturas_recurrentes.frecuencia}}中选择开具周期：每周、每月、每季度或每年。
5. 填写{{facturas_recurrentes.proxima}}，如果有结束时间，再填写{{facturas_recurrentes.fin}}。还可以修改{{facturas_recurrentes.plazo}}和{{facturas_recurrentes.concepto}}。
6. 点击{{common.save}}。

在每一行中，铅笔用于编辑。暂停按钮会停止开具但不删除，播放按钮会重新启用。垃圾桶用于删除：之后不再开具发票，但已开具的发票会保留。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 生成明细行时没有工时 | 工时未审批、不可计费、已开过票，或不在该期间内 |
| 收款保存不了 | 超过了待收金额、为零，或日期晚于今天或早于发票日期 |
| 提示期间已关闭 | 该发票所在月份已结账：只能登记收款或开具红字发票。其他操作（例如作废，或发送该月的草稿）请申请[重新开启](app:/settings/cierre-de-periodos) |
| 找不到作废按钮 | 该发票有收款 |
