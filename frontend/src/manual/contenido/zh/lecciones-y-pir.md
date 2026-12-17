---
titulo: 经验教训与评审
resumen: 保存你们学到的东西，并评审某次变更或某个项目是否如预期那样完成。
---
## 开始之前

- **经验教训**记录值得重复或避免的事情。任何人都可以撰写。
- **PIR**（实施后评审）是在变更或项目结束后进行的评审：它有效吗？评审会分配给您，并向您发出通知。

## 撰写经验教训

在 Acme Industries 的网店项目中，产品数据来得太晚，只能赶工。Luis 希望这种事不再发生。

1. 打开[经验教训](app:/lessons)，点击 {{lec.nueva}}。
2. 填写标题：“开工前先索取客户数据”。
3. 选择类型：{{lec.tipo_evitar}} 或 {{lec.tipo_repetir}}。
4. 说明 {{lec.que_paso}} 和 {{lec.causa}}。只谈事实，不谈谁的过错。
5. 在 {{lec.recomendacion}} 中写明下次应该怎么做。
6. 点击 {{lec.enviar_revision}}。如果缺少某些内容，请点击 {{lec.guardar_borrador}}。

经验教训会获得一个编号，并处于 {{lec.estado_en_revision}} 状态。当负责人点击 {{lec.validar}} 后，它变为 {{lec.estado_validada}}，并会在其他类似的工作中被推荐。

![已总结的经验教训](captura:lecciones-y-pir-lecciones)

> [!consejo] {{lec.tab_pendientes}} 中列出了已关闭但还没有经验教训的项目、冲刺和事件。点击 {{lec.capturar}}：部分数据已经预先填好。

## 利用已有的经验

1. 开始一项工作之前，按主题在[经验教训](app:/lessons)中搜索。
2. 打开它，阅读建议。
3. 说明它是否对您有帮助：{{lec.uso_util}}、{{lec.uso_aplicada}} 或 {{lec.uso_no_aplica}}。您可以在经验教训页面中或系统推荐它的地方投票，之后也可以更改。这样就能知道哪些经验真正有用。

{{lec.tab_acciones}} 中是为了改进需要做的事。勾选 {{lec.solo_mias}} 可查看您待办的任务。打开经验教训并点击某项措施，即可修改负责人、日期或结果。

## 填写 PIR

两周前，Acme 的支付网关被更换了。轮到 Luis 评审实施情况如何。

1. 打开[实施后评审](app:/pir)。在 {{pir.mis_pir}} 中是等您处理的评审。
2. 打开评审，回答 {{pir.criterios}} 和 {{pir.preguntas}}。
3. 说明目标是否达成，并选择 {{pir.resultado}}。
4. 如果是变更，请说明是否需要回退。此项为必填。
5. 填写 {{pir.resumen}}：哪些顺利、哪些不顺，几行即可。
6. 如果有需要修复的事项，请点击 {{pir.anadir_accion}}，并指定负责人和日期。
7. 点击 {{pir.guardar}}，然后点击 {{pir.enviar}}。

评审变为 {{pir.estado_enviado}}，审批人会收到通知。

![您的评审](captura:lecciones-y-pir-revisiones)

您还可以记录前后对比的指标、关联其引发的工单，或直接在同一页面中创建一条经验教训。

## 批准 PIR

**由管理层、项目经理和团队负责人操作。**

1. 从 {{pir.mis_pir}} 中打开评审。
2. 确认回答是以事实为依据的。
3. 点击 {{pir.aprobar}}。如果缺少内容，请点击 {{pir.devolver}} 并说明缺什么。
4. 当各项行动已步入正轨时，点击 {{pir.cerrar}}。

> [!importante] 如果您做过或负责过这项工作，贵公司可能要求由其他人来批准。

负责人还有 {{pir.informes}} 选项卡：它显示有多少评审按时完成，以及有多少变更实施成功。

要查看哪些已关闭的变更仍未评审，请在[{{nav.service_desk}}](app:/service-desk)中打开 {{service_desk.tab_changes}}，然后点击数字 {{pir.cab_con_pir_pendiente}}。打开的列表已按日期筛选；取消勾选日期复选框，即可同时查看更早的变更。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 无法提交 PIR | 缺少某项必填回答。通常是结果或回退情况 |
| 显示 {{pir.estado_vencido}} | 已过期限。请尽快完成：仍然可以提交 |
| 评审被退回 | 阅读评论，补全所要求的内容后重新提交 |
| 无法批准 | 您参与过这项工作。需要由其他人处理 |
| 找不到较早的经验教训 | 将状态筛选条件改为 {{lec.estado_archivada}} |
