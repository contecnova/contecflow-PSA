---
titulo: 客户现场账户
resumen: 如果您在客户现场工作，请在这里管理您的账户、已部署的内容、您带来的价值以及出差安排。
---
## 开始之前

此页面面向在客户内部工作、并负责让解决方案在那里正常运行的人员。您只能看到分配给您的账户。项目经理和管理层可以通过 {{fde.ver_todas}} 查看全部账户。

## 查看您账户的情况

Luis 负责 Acme Industries 的账户。

1. 打开[我的客户账户](app:/fde)。每个客户是一张卡片。
2. 查看紧急事项：未关闭的事件、待处理的测试以及下一个里程碑。
3. 点击 {{fde.ver_salud}}，了解评分的来源，以及它是在好转还是在恶化。

![Acme 的账户](captura:cuentas-en-cliente-cuentas)

## 记录已部署的内容

1. 打开 {{fde.pestana_despliegues}}，点击 {{fde.nuevo_despliegue}}。
2. 填写名称、部署位置和 {{fde.version}}。
3. 在 {{fde.runbook}} 中说明如何启动、停止和检查。
4. 点击 {{fde.guardar}}。

更新时，请修改版本号。旧版本会保留在历史记录中。

> [!ojo] 切勿填写密码。只需写明密码保存在哪里。

## 证明您带来的价值

1. 打开 {{fde.pestana_valor}}，选择账户，点击 {{fde.nuevo_resultado}}。
2. 填写 {{fde.indicador}}：“每周手工录入订单的小时数”。
3. 填写 {{fde.valor_partida}}（20）、{{fde.objetivo}}（2）和日期。
4. 如果客户可以查看，请勾选 {{fde.publicar_en_portal}}。保存。
5. 每个月点击 {{fde.anotar_medicion}}，填写实际数据。

进展会自动计算。

## 向客户汇报

这些内容都在 {{fde.pestana_portal}} 中，需先选定账户：

- **月度报告：** 选择月份，点击 {{pve.preparar_borrador}}，修改 {{pve.texto_del_informe}}，并检查 {{pve.vista_previa}}。发布后，客户会在其门户中看到，并通过邮件收到。
- **一项审批：** 点击 {{pve.pedir_aprobacion}}，说明您的请求并设定截止日期。客户的答复会显示在同一份列表中。
- **计划内停机：** 点击 {{pve.anunciar_mantenimiento}}，填写开始和结束时间。

## 把客户的需求带回产品

1. 打开 {{fde.pestana_campo}}，点击 {{fde.nueva_peticion}}。
2. 写明客户需要什么以及原因。保存。

如果多个客户提出相同的需求，项目经理会合并这些请求并点击 {{fde.decidir}}。您会在自己的请求中看到决定。

## 安排您的拜访

1. 打开 {{fde.pestana_agenda}}，点击 {{fde.nueva_estancia}}。
2. 选择账户、日期和 {{fde.modalidad}}。保存。
3. 复制驻场代码。
4. 在[费用](app:/expenses)中，把它填入该次拜访每笔费用的 {{gas.viaje}} 中。

这样，打开该驻场记录时，您就能看到这次出差花了多少钱。

![本月的拜访](captura:cuentas-en-cliente-agenda)

## 其余选项卡

| 选项卡 | 用途 |
|---|---|
| {{fde.pestana_datos}} | 分阶段跟踪客户数据的导入 |
| {{fde.pestana_activos}} | 复用已为其他客户做过的成果 |
| {{fde.pestana_carrera}} | 查看您还需要学习什么 |
| {{fde.pestana_asignaciones}} | 决定每个账户由谁负责。仅限管理层和项目经理 |

在 {{fde.pestana_datos}} 中，每个数据源都可以用 {{common.edit}} 更正。在 {{fde.pestana_campo}} 中，客户的需求也可以同样更正。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{fde.sin_cuentas}} | 请让您的项目经理把您分配给某个客户 |
| {{fde.elige_cuenta}} | 在上方列表中选择客户 |
| 无法修改报告 | 报告已发布，该月份不能再次准备。如果有错误，请撤回并联系客户。因此，发布之前请务必检查预览 |
| 出差没有计入某笔费用 | 出差代码不一致。请原样复制到费用中 |
| 找不到较早的部署 | 勾选 {{fde.ver_retirados}} |
