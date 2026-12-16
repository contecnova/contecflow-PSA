---
titulo: 我的部门
resumen: 跟踪为您的部门所做的工作，签署轮到您的事项，并提出您的需求。
---
## 开始之前

适用于在公司内部接受服务的人员：销售、财务、运营。在这里，您就像客户一样查看自己的部门。

全体员工都可以进入，但无需注册：您的单位来自您的人事档案。外部人员没有此页面。

## 查看整体进展

1. 打开[{{nav.mi_departamento}}](app:/mi-departamento)。如果您属于多个单位，请在 {{internos.col_unidad}} 中选择其一。
2. 在 {{internos.tab_resumen}} 中查看四个数字：{{internos.hitos_pendientes}}、{{internos.uat_pendientes}}、{{internos.tickets_abiertos}} 和 {{internos.sla_en_plazo}}。
3. 要看详情，打开 {{internos.tab_proyectos}} 或 {{internos.tab_tickets}}。点击任意一行即可查看其详情。

![部门概要](captura:mi-departamento-resumen)

## 签署交付

当项目到达重要节点时，您的部门要表明是否认可。{{internos.firmar}} 按钮只会向有权限的人显示，通常是负责人。

1. 打开 {{internos.tab_hitos}}，在该交付上点击 {{internos.firmar}}。
2. 如果想留下说明，请写一条备注。
3. 点击 {{internos.aprobar}} 或 {{internos.rechazar}}。

该交付不再处于待办状态，团队可以看到。

## 签署测试

由单位负责人或其关键用户签署，即代表你们的那个人。

1. 打开 {{internos.tab_uat}}，点击该测试。
2. 阅读 {{internos.ficha_casos}}：需要执行哪些 {{internos.ficha_pasos}}，以及 {{internos.ficha_esperado}} 是什么。
3. 真正进行测试，然后点击 {{internos.firmar}}。
4. 填写备注，并选择 {{internos.uat_superada}} 或 {{internos.uat_fallida}}。

> [!importante] 如果有问题，请在备注中说明您做了什么、发生了什么。如果只写“不能用”，团队还得回头再问您。

## 申请项目或服务

示例：销售部门需要一份新报表。

1. 打开 {{internos.tab_peticiones}}，点击 {{internos.pedir}}。
2. 在 {{internos.col_tipo}} 中，如果需要建设某个东西，选择 {{internos.pedir_proyecto}}。如果是常规事项，选择 {{internos.pedir_servicio}}，或点击 {{internos.abrir_catalogo}}。
3. 填写 {{internos.titulo}} 和 {{internos.descripcion}}：您想解决什么问题，对谁有帮助。
4. 如果知道，填写 {{internos.presupuesto_estimado}} 和日期。
5. 点击 {{internos.enviar}}。

申请会保留在列表中，您可以直接在那里看到进展。

## 查看成本

{{internos.tab_coste}} 选项卡只有单位负责人和负责其财务的人可见。选择 {{internos.anio}}，并将 {{internos.coste_total}} 与预算对比。在 {{internos.tab_cargos}} 中是每月分摊到您单位的费用。

如果某笔结算您对不上，请联系负责[内部客户](manual:clientes-internos)的人。

## 说说您对服务的看法

1. 在 {{internos.tab_resumen}} 中，向下找到 {{internos.tu_opinion}}，点击 {{internos.valorar}}。
2. 选择 {{internos.tipo_encuesta}}，填写 {{internos.puntuacion}}，并写一条 {{internos.comentario}}。
3. 点击 {{internos.enviar}}。

每月可以回答一次。可以看到结果和评论，但看不到您的姓名。

## 查看交付的成果是否有用

{{internos.tab_adopcion}} 汇总了为您的员工计划的培训，以及 {{internos.beneficios}}：开始时承诺的内容，以及实际实现的内容。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{internos.portal_sin_unidad}} | 请人力资源检查您档案中的部门 |
| 没有 {{internos.firmar}} 按钮 | 交付由您所在单位的负责人签署；测试还可由关键用户签署 |
| {{internos.sin_proyectos}} | 目前没有为你们进行的事项 |
| 看不到 {{internos.tab_coste}} | 仅限负责人和负责财务的人 |
