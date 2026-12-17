---
titulo: 供应商与分包商
resumen: 登记为您从外部工作的人员，并管理其合同、工时和发票。
---
## 开始之前

供应商由管理层和项目经理管理。团队负责人和人力资源可以查看。

您能对供应商做什么，取决于对方与您合作的方式：

| 模式 | 含义 |
|---|---|
| {{proveedores.modo_staff_augmentation}} | 其人员在您的团队内工作 |
| {{proveedores.modo_outsourcing}} | 您以固定价格委托一项工作，由对方自行组织 |
| {{proveedores.modo_managed_services}} | 对方为您提供持续服务，并有响应时限 |

## 创建供应商

1. 打开[{{nav.subcontractors}}](app:/subcontractors)，点击 {{subcontractors.nuevo_subcontratista}}。
2. 如果是单个人，选择 {{proveedores.alta_freelance}}；如果提供人员或服务，选择 {{proveedores.alta_empresa}}。
3. 填写名称、邮箱、{{subcontractors.nif_vat}} 和币种。如果是公司，勾选其 {{proveedores.modos}}。
4. 点击 {{subcontractors.crear_subcontratista}}；如果是个人，点击 {{proveedores.crear_freelance}}。

![供应商列表](captura:proveedores-lista)

### 添加其人员

1. 打开供应商，进入 {{subcontractors.kpi_personas}} 选项卡。
2. 点击 {{subcontractors.new_person}}，填写其信息和 {{externos.responsable_interno}}：即贵公司中对其负责的人。
3. 如果对方要在应用中登记工时，请打开 {{externos.con_acceso}}。对方能看到什么，见[以外部人员身份工作](manual:trabajar-como-externo)。

## 约定价格

1. 在 {{proveedores.tab_contratos}} 中，点击 {{proveedores.nuevo_contrato}}，或用 {{proveedores.desde_plantilla}} 基于模板创建。
2. 填写标题、类型和日期，然后保存。
3. 为每一种价格点击 {{proveedores.nueva_linea}}：按小时、按月、按件。
4. 点击 {{proveedores.activar}}。

没有已启用的合同，就无法计算对方会向您开多少账单。

如果您按小时向某人付费，请在 {{prov88.tarifas_por_hora}} 中用 {{prov88.nueva_tarifa}} 登记其成本和收费标准。已被分派使用的费率不能删除。

## 让对方开始工作

### 在您的团队内

1. 在 {{subcontractors.kpi_asignaciones}} 中，点击 {{subcontractors.nueva_asignacion}}。
2. 选择项目、{{externos.persona}} 和日期，然后点击 {{subcontractors.crear_asignacion}}。
3. 如果该人员没有访问权限，由您在 {{subcontractors.tab_horas}} 中通过 {{subcontractors.registrar_horas}} 为其登记工时。

### 固定价格

1. 在 {{proveedores.tab_paquetes}} 中，点击 {{proveedores.nuevo_paquete}}。
2. 描述工作，选择项目，并填写 {{proveedores.precio_cerrado}} 和 {{proveedores.criterios_aceptacion}}。越清晰，最后的争议越少。
3. 点击 {{common.save}}，然后点击 {{proveedores.paso_start}}。
4. 当状态为 {{proveedores.paquete_estado_delivered}} 时，检查并点击 {{proveedores.paso_accept}} 或 {{proveedores.paso_reject}}。已验收的内容会进入下一次发票预测。

### 更正已登记的内容

- **分派的日期或价格：** {{common.edit}}。
- **填错的工时：** {{prov88.editar_parte}}。已开票的工时不能更改。
- **用量记录：** {{prov88.editar_consumo}}，前提是其周期尚未关闭。

点击工作包的名称，可以查看其范围、任务和日期。

## 核对并支付其发票

1. 在 {{proveedores.tab_consumo}} 中，选择合同和当月日期。{{proveedores.prevision}} 会告诉您对方应向您收取多少。
2. 点击 {{proveedores.cerrar_periodo}}。该数字会保存在 {{proveedores.estados_de_cuenta}} 中。
3. 发票到达后，点击 {{subcontractors.registrar_factura}}，并抄入编号、日期和金额。
4. 在对账单中，点击 {{proveedores.conciliar}} 并选择该发票。
5. 如果吻合，点击 {{subcontractors.approve}}。如果不吻合，点击 {{proveedores.disputar}} 并填写原因。
6. 转账后，点击 {{subcontractors.marcar_pagada}}。必须由与审批人不同的人来操作。

### 分次付款或拒收

从列表中打开发票。

- **部分付款：** 点击 {{pagos88.registrar}}，只填写您已支付的金额。其余部分仍为待付。
- **发票有误：** 点击 {{prov88.rechazar}}，然后登记正确的发票。金额不能编辑，因为它是对方单据上的金额。
- **误拒：** 点击 {{prov88.reabrir}}。

## 保持其文件齐全

在 {{proveedores.tab_cumplimiento}} 中，您可以保存其保险和证书及到期日期、风险评估，以及其可访问的系统。供应商列表会提醒您 {{proveedores.kpi_documentos}} 和 {{proveedores.kpi_revisiones}}。

> [!importante] 合作结束时，请在该选项卡中点击 {{proveedores.dar_de_baja}}。

## 让对方自己上传报告

在 {{proveedores.tab_cumplimiento}} 中，向下找到 {{proveedores.portal_del_proveedor}}，为其对接人开通 {{proveedores.acceso_al_portal}}。对方将看到自己的工作包，并无需邮件往来就能提交报告，详见[供应商门户](manual:portal-del-proveedor)。

在您审阅报告之前，供应商可以更正或撤回。您审阅之后，报告即固定不变。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 无法创建派工 | 请先创建该人员：派工总是针对具体的某个人 |
| {{externos.nadie_sin_acceso}} | 其所有人员都有访问权限：由他们自己登记工时 |
| {{proveedores.conciliado_fuera}} | 发票与预测相差较大：批准之前请复核工时和价格 |
| 无法标记为已付 | 该发票由您批准：请另一个人来操作 |
| 看不到创建或编辑按钮 | 您的角色只能查看：请联系项目经理 |
