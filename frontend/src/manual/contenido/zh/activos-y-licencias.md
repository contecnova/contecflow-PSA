---
titulo: 资产与许可证
resumen: 管理公司采购的设备和许可证、分配给谁，以及何时续订。
---
## 开始之前

清单由管理层和项目经理负责。人员的入职和离职也由人力资源办理；团队负责人可以跟进归还和套件。

如果您想查看分配给自己的内容，请见[您的设备与许可证](manual:mis-equipos)。

## 登记采购的内容

1. 打开[{{nav.alm}}](app:/alm)。
2. 对于设备，进入 {{alm.tab_assets}}，点击 {{alm.action_add_asset}}。填写名称、{{alm.assets_label_serial}}、{{alm.assets_label_tag}}、价格和 {{alm.assets_label_warranty_end}}。
3. 对于软件，进入 {{alm.tab_licenses}}，点击 {{alm.action_register_license}}。填写产品、购买的席位数、{{alm.contracts_label_annual_cost}} 和 {{alm.licenses_label_expiry_date}}。
4. 保存。现在即可分配。

![许可证和资产](captura:activos-y-licencias-resumen)

供应商和合同的登记方式相同，分别在 {{alm.tab_vendors}} 和 {{alm.tab_contracts}} 中。请务必填写续订日期：提醒由它生成。

点击任意一项可以打开其详情。合同会显示其许可证和文件；供应商会显示您向其采购的全部内容以及电话和邮箱。在那里可以用 {{common.edit}} 更正。

## 分配设备或许可证

示例：给 Luis Vega 一台笔记本。

1. 点击设备打开其档案，然后点击 {{alm.action_assign}}。如果需要归还，点击 {{alm.action_lend}} 并填写日期。
2. 选择 Luis，并填写 {{alm.reason}}。
3. 勾选 {{alm.delivery_act}}，让他签字确认已收到。
4. 确认。设备变为 {{alm.asset_status_in_use}}，Luis 会在自己的设备中看到它。

许可证的分配方式相同，在列表中其所在行操作。分配的席位不能超过购买的数量。

### 归还或损坏时

在设备档案中：

| 情况 | 点击什么 |
|---|---|
| 归还 | {{alm.action_return}}。记录归还时的状态 |
| 送去维修 | {{alm.action_repair_sent}}，回来后点击 {{alm.action_repair_done}} |
| 不能再用了 | {{alm.action_retired}} |
| 找不到了 | {{alm.action_lost}} 或 {{alm.action_stolen}} |

在 {{alm.group_tab_holders}} 中可以一并查看：分配、借用、待签字的交付单，以及每个人持有过的物品。

## 把钱花在刀刃上

1. 在 {{alm.tab_usage}} 中，查看哪些许可证未使用或利用不足。
2. 在 {{alm.tab_renewals}} 中，在提前通知期结束之前点击 {{alm.decision_take}}：保留、减少或取消。取消时必须说明原因。
3. 在 {{alm.tab_reconciliation}} 中，点击 {{alm.invoice_new}}，把对方向您收取的金额与合同对比。如果不一致但属正确，由另一个人点击 {{alm.invoice_accept}}。

## 准备入职套件

套件是某人入职时领取的物品清单：例如笔记本、邮箱和设计工具。

1. 打开[{{nav.alm_onboarding_offboarding}}](app:/alm/altas-y-bajas)，进入 {{almint.tab_kits}}，点击 {{almint.nuevo_kit}}。由管理层和人力资源创建。
2. 填写名称，通过 {{almint.anadir_licencia}} 和 {{almint.anadir_equipo}} 添加项目，然后保存。
3. 有应得该套件的人入职时，其套件会出现在 {{almint.tab_propuestas}} 中。去掉不需要的内容，然后点击 {{almint.confirmar_kit}}。

每一行中的设备、人员、工单和采购，点击即可打开。

## 办理离职人员

1. 在 {{almint.tab_bajas}} 中，点击 {{almint.programar_baja}}。
2. 选择人员和 {{almint.col_fecha_baja}}，然后再次点击 {{almint.programar_baja}}。当天会停用其账户、释放其许可证，并要求其归还设备。
3. 每归还一件设备，进入 {{almint.tab_devoluciones}} 并点击 {{almint.registrar_recepcion}}。如果对方不会归还，点击 {{almint.dar_por_perdido}} 并填写原因。

![已安排的离职和归还](captura:activos-y-licencias-bajas)

> [!ojo] 如果计划有变，请在日期之前撤销离职。之后就无法撤销了。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{alm.err_sin_asientos}} | 释放一个未使用的席位，或扩充许可证 |
| {{alm.err_prestamo_sin_devolucion}} | 填写日期，或改为分配而不是借出 |
| {{alm.assign_pending_approval}} | 需要有人批准交付：请等待其答复 |
| {{almint.confirmada_con_pendientes}} | 该人员已不再入职，但还有物品未收回：请在归还中查看 |
| 无法接受发票上的差异 | 由您登记：需要由另一个人处理 |
