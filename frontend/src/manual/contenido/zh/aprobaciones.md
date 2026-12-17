---
titulo: 批准与驳回
resumen: 对费用、工时、缺勤以及其他等待您确认的事项作出决定，并指定他人代您处理。
---
## 开始之前

这里只显示现在轮到您决定的事项。如果某项申请需要经过多人，会在前面的人处理完之后才轮到您。没有人能批准自己提出的申请。

## 处理一项申请

Luis 提交了一笔打车费用，由 Ana 审核。

1. 打开[审批](app:/approvals)。收件箱中的 {{inbox.tab_approvals}} 选项卡显示的是同一份列表。
2. 点击申请的标题，打开其详情。
3. 在 {{approvals.ficha.que_se_aprueba}} 中核对金额、日期和项目。如需查看更多内容，请点击 {{approvals.ficha.abrir}}。
4. 在 {{approvals.ficha.circuito}} 中查看谁已经决定、还差谁。
5. 如需说明情况，请填写 {{approvals.ficha.nota}}。驳回时必须填写。
6. 点击 {{approvals.approve_action}} 或 {{approvals.reject_action}}。

页面会显示 {{approvals.decision_registered}}，该申请从您的列表中消失。提出申请的人会收到通知。

![等待决定的申请](captura:aprobaciones-lista)

> [!consejo] 您也可以直接在列表中决定，无需打开详情。点击 {{approvals.reject_action}} 时，系统会询问原因。

## 一次批准多项

1. 在 {{approvals.filter_by_entity}} 中选择一种类型，例如只看费用。
2. 勾选您已审核过的申请。
3. 点击列表上方的批准所选按钮。

## 指定他人代您处理

休假之前，请选择由谁代您决定。

1. 点击 {{approvals.fuera_de_la_oficina}}。
2. 在 {{approvals.delegar_en}} 中选择该人员。
3. 在 {{approvals.desde}} 和 {{approvals.hasta}} 中填写日期，然后点击 {{approvals.guardar}}。

这几天里，原本发给您的申请会转给该人员。如果提前回来，请点击 {{approvals.quitar}}。

## 通过邮件处理

如果您的公司启用了此功能，通知邮件中会带有一个链接，无需登录应用即可作出决定。该链接只能使用一次。

## 了解申请为何发给您

每项申请都遵循管理层定义的流程。某个步骤也可能来自公司的规则，例如金额较大时需要第二个人签字。详情页会在相应步骤上注明。

### 查看已作出的决定

{{approvals.tab_historial}} 选项卡中是以往的申请，附有状态和日期。在 {{approvals.historial_de_quien}} 中选择您自己的或所有人的申请。点击其中一条，可以查看由谁决定以及写了什么。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{approvals.no_pending_title}} | 您没有待处理的事项 |
| 详情页打开后没有按钮 | 该步骤不归您处理，或者是您自己提出的申请 |
| {{approvals.ficha.nadie}} | 流程中没有可用的人员。请通知管理员 |
| 缺少您预期的某项申请 | 它还在前面的步骤中，已被其他人处理，或已被撤回 |
