---
titulo: 变更、问题与知识
resumen: 在获得批准后规划变更，查找反复出现问题的原因，并把修复方法写下来。
---
## 开始之前

这些功能都在[{{nav.service_desk}}](app:/service-desk)的选项卡中。全公司都可以查看，但每个人能做的事不同：

| 您想要 | 选项卡 | 谁可以 |
|---|---|---|
| 修改某个系统 | {{service_desk.tab_changes}} | 由管理层登记和流转；变更委员会投票 |
| 报告严重故障 | {{service_desk.tab_mi}} | 管理层、项目经理、团队负责人和人力资源 |
| 查找反复出现的故障的原因 | {{service_desk.tab_problems}} | 管理层 |
| 说明某个问题如何解决 | {{service_desk.tab_kb}} | 公司内任何人都可以撰写；由审核人发布 |

## 登记变更

示例：周六升级 Acme Industries 的服务器。

1. 在 {{service_desk.tab_changes}} 中，点击 {{changemanagement.nuevo_change_request_2}}。
2. 填写标题，并选择 {{changemanagement.tipo_de_cambio}} 和 {{changemanagement.riesgo}}。如果是标准变更，还要从目录中选择其模型。
3. 填写 {{changemanagement.inicio_planificado}}、{{changemanagement.fin_planificado}}，以及服务将中断多长时间。
4. 填写 {{changemanagement.plan_de_implementacion}}、{{changemanagement.plan_de_pruebas}} 和 {{changemanagement.plan_de_rollback}}：如果出了问题，如何退回。
5. 勾选 {{sd_cfg.chg_affected_cis}}，然后点击 {{changemanagement.crear_change_request}}。

![变更申请](captura:cambios-problemas-y-conocimiento-cambios)

在确定日期之前，请查看 {{sd_cfg.chg_calendar}} 和 {{sd_cfg.chg_blackouts}}：冻结期间只能安排紧急变更。

## 推进到完成

1. 在列表中，点击 {{changemanagement.act_enviar_revision}}，然后点击 {{changemanagement.act_enviar_cab}}。
2. 委员会的每位成员打开该变更，在 {{sd_cfg.chg_cab}} 中点击 {{sd_cfg.chg_vote_yes}} 或 {{sd_cfg.chg_vote_no}}。投反对票必须填写原因。
3. 获批后，点击 {{changemanagement.act_programar}}。
4. 变更当天，点击 {{changemanagement.act_iniciar}}，完成后点击 {{changemanagement.act_implementado}}。
5. 确认一切正常后，点击 {{changemanagement.act_cerrar_exito}} 或 {{changemanagement.act_cerrar_fallo}}。

如果最终不实施，由管理层打开该变更并点击 {{soporte88.cancelar_cambio}}。变更不会被删除：会保留已取消的记录。

## 宣告重大事件

适用于重要系统宕机、需要立即调动人员的情况。

1. 在 {{service_desk.tab_mi}} 中，点击 {{service_desk.mi_declare_btn}}。
2. 填写 {{service_desk.mi_title_lbl}}、{{service_desk.mi_severity_lbl}} 和 {{service_desk.mi_impact_lbl}}：影响到谁，以及他们无法做什么。
3. 保存。系统会通知值班人员，事件随即启动，并指定负责人。

### 跟进直至修复

点击该事件，可以查看其影响、负责人和相关工单。由管理层进行更正，结束时点击 {{soporte88.mi_resolver}} 并说明发生了什么。如果故障再次出现，请点击 {{soporte88.mi_reabrir}}。

## 调查问题

事件是一次故障；问题是多次故障的原因。如果三个客户抱怨同一件事，就创建一个问题。

1. 在 {{service_desk.tab_problems}} 中，点击 {{itsmknowledge.nuevo_problema}}，描述反复出现的现象，然后点击 {{itsmknowledge.crear_problema}}。
2. 点击 {{sd_mercado.gestionar}}，在 {{sd_mercado.prob_incidentes}} 中关联受影响的工单。
3. 点击 {{itsmknowledge.rca}}，并按照向导操作，它会一步步提问，直到找到根源。
4. 如果您知道原因但还没有修复方案，请写下临时解决办法，然后点击 {{itsmknowledge.promover_ke}}。

该问题会进入 {{service_desk.tab_kedb}}：处理同类工单的人就知道如何应急。没有临时解决办法就无法转入。如果您之后更正该问题，那里的内容也会一并更正。

无论是否有负责人，全公司都能看到问题。请勿填写密码或私人数据。

如果关联了无关的工单，请点击 {{soporte88.desvincular}}。该工单仍会保留在原处。

## 撰写文章

1. 在 {{service_desk.tab_kb}} 中，点击 {{itsmknowledge.nuevo_articulo}}。
2. 用搜索者会使用的词语写标题，并逐步写出内容。
3. 如果客户也能用到，请勾选 {{itsmknowledge.visible_en_el_portal_cliente}}，然后点击 {{itsmknowledge.crear_articulo}}。
4. 点击 {{sd_cfg.kb_submit}}。审核人会收到通知，并点击 {{sd_cfg.kb_publish}} 或 {{sd_cfg.kb_return}}，并说明需要修改什么。

![知识库](captura:cambios-problemas-y-conocimiento-articulos)

公开文章会在客户创建工单时推荐给他们。每当一篇文章解决了他们的疑问，该文章就记为避免了一张工单。

### 了解还缺哪些文章

在 {{itsmknowledge.vista_calidad}} 中有 {{itsmknowledge.sin_respuesta}}：有人搜索过但没找到的内容。如果您知道答案，点击 {{itsmknowledge.responder}}，或点击 {{itsmknowledge.descartar}}。

### 恢复到以前的版本

打开文章并点击 {{soporte88.versiones}}。阅读您要找的版本，然后点击 {{soporte88.recuperar}}。当前版本不会丢失：会保留在列表中。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 看不到创建变更或问题的按钮 | 只有管理层可以登记：请把信息交给他们 |
| {{changemanagement.sin_modelos_estandar}} | 它将和其他变更一样，需要经过委员会 |
| 无法对变更投票 | 您不在该变更的委员会中，或已经投过票 |
| 看不到发布文章的按钮 | 由审核人发布；如果公司要求审核，撰写者本人永远不能发布 |
| 您的文章退回成了草稿 | 阅读审核备注，修改后重新提交 |
