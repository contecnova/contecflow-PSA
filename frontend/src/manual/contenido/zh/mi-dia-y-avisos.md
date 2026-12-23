---
titulo: 您的一天与通知
resumen: 查看有哪些待办事项，处理通知，并通过顶部栏查找任何内容。
---
## 开始之前

无需任何准备：每个人只看到自己的工作，以及与自己相关的通知。如果您以 Luis 的身份登录，您会看到 Luis 的任务、工时和费用。

## 查看您的一天进展如何

1. 打开[我的工作台](app:/work-dashboard)。
2. 查看顶部的卡片：未完成和已逾期的任务、本周和本月的工时、审批和费用。
3. 如果有已过期的任务，请点击 {{work_dashboard.action_review_overdue}}。会打开这些任务的列表。
4. 向下滚动到 {{work_dashboard.section_activity_summary}}，查看总共还有哪些待办。

{{work_dashboard.section_hours_trend}} 显示您每个月记录了多少工时。如果您使用[笔记本](manual:cuaderno)，{{work_dashboard.section_notebook}} 会显示您尚未勾选的复选框。

当没有任何待处理的事项时，摘要会显示 {{work_dashboard.all_in_order_title}}。

卡片上的工时是公司的官方数字，与报表中的相同。如果某张卡片显示 {{dashkit.cifra_del_panel}}，表示数字来自面板本身：它是正确的，但不是官方数字。如有疑问，请告知管理层。

![Luis 的工作台，包含任务和工时](captura:mi-dia-y-avisos-panel)

## 处理通知

铃铛上的数字是未读通知的数量。

1. 点击顶部栏的铃铛。
2. 点击通知。会打开引发该通知的内容，例如刚分配给您的任务，同时通知变为已读。
3. 要查看全部通知，请点击 {{campana.ver_todas}}。

您一读完通知，铃铛上的数字就会减少。新通知会自动到达，无需刷新页面。

## 查看收件箱

1. 打开[收件箱](app:/inbox)。
2. 逐个查看各个选项卡。每个选项卡上的数字表示待处理的数量。
3. 在 {{inbox.tab_notifications}} 中选择 {{pagina_notif.sin_leer}}，处理完后点击 {{notifications.mark_all_read}}。

| 选项卡 | 您会看到什么 |
|---|---|
| {{inbox.tab_notifications}} | 分配的任务、截止日期、回复，以及对您所提申请的决定 |
| {{inbox.tab_mentions}} | 有人在其中提到您的评论 |
| {{inbox.tab_approvals}} | 等待您决定的事项。说明见[审批](manual:aprobaciones) |
| {{inbox.tab_processes}} | 轮到您处理的流程步骤 |
| {{inbox.tab_notebook}} | 您笔记中未完成的复选框和标签 |
| {{inbox.tab_pir}} | 您需要填写或批准的评审 |

![收件箱及其选项卡](captura:mi-dia-y-avisos-bandeja)

每条通知都能打开引发它的内容：点击即可。上方的数字也可以点击，列表中只保留对应的通知。

## 被提到时回复

1. 在收件箱中打开 {{inbox.tab_mentions}}。
2. 阅读评论并点击 {{mentions.mark_read}}。
3. 要回复，请打开其所提到的任务或工单，在评论中输入。

如果您想提到某人，请在任何评论中输入 @ 和对方的邮箱：例如 `@ana.torres@example.com`。对方会收到通知。

如果有人在任务或工单中提到您，{{mentions.ver_hilo}} 会直接在此处打开评论。任务或工单的名称可带您进入其详情。

## 搜索任何内容

1. 点击顶部栏的搜索图标，或按 Ctrl + K。
2. 至少输入两个字符：项目名称、任务、工单或人员。
3. 点击结果。只会显示您有权访问的内容。

> [!consejo] 按 `?` 键可以查看所有快捷键。例如，先按 G 再按 T 可打开任务。

## 快速创建

顶部栏的 {{quickcreatemenu.crear_nuevo}} 按钮提供您可以新建的内容：工时、工单、费用等。选择一项，就会打开带有表单的页面。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{work_dashboard.no_hours_data}} | 您还没有记录过工时。请从[登记工时](manual:registrar-horas)开始 |
| 一天结束时没有收到任何通知 | 请在[您的账户](manual:mi-cuenta)中检查您启用了哪些通知 |
| 通知中出现 {{pagina_notif.desconectado}} | 连接已断开。请刷新页面 |
| 收件箱中缺少某个选项卡 | 您的角色不使用应用的这一部分 |
| 搜索找不到某个项目 | 您不在该项目的团队中：请让负责人把您加入 |
