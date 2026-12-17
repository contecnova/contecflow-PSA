---
titulo: 工单
resumen: 创建、处理并解决事件和请求，不超出时限。
---
## 开始之前

所有人都可以创建和处理工单。外部人员只能看到自己的工单。

每张工单有两个时限：响应时限和解决时限。它们由客户的策略设定，由管理层在[配置服务台](manual:admin-service-desk)中配置。

## 找到轮到您处理的工单

1. 打开[{{nav.service_desk}}](app:/service-desk)。在 {{service_desk.tab_queue}} 中是分配给您的工单。
2. 要查看其他人的工单，打开 {{service_desk.tab_all}}。您可以按优先级、状态和类型筛选，并在列表和看板之间切换。
3. 点击一张工单。它会在旁边打开，显示其对话和时限。

![公司的工单](captura:tickets-lista)

时限会告诉您从哪张开始：{{sd_cfg.sla_ok}}、{{sd_cfg.sla_at_risk}} 或 {{sd_cfg.sla_breached}}。

工单中显示的人员、客户、项目和受影响的设备，点击即可打开。如果复制页面地址，打开它的人会看到同一工单和相同的筛选条件。

## 创建工单

示例：Acme Industries 打来电话，说有一份报告加载不出来。

1. 点击 {{service_desk.new_ticket}}。
2. 在 {{service_desk.ticket_type}} 中，如果是出故障，选择 {{service_desk.type_incident}}；如果是提出需求，选择 {{service_desk.type_service_request}}。
3. 填写 {{service_desk.ticket_title}} 和 {{common.description}}：发生了什么、从什么时候开始、影响到谁。
4. 选择 {{service_desk.edit_urgency}} 和 {{service_desk.edit_impact}}。页面会建议一个优先级：如果合适，点击 {{createticket.aplicar_sugerida}}。
5. 选择 {{createticket.cliente}} 和 {{sd_cfg.req_contact}}。如果该人员不在列表中，请填写其姓名和邮箱。
6. 点击 {{service_desk.ticket_create_btn}}。工单会连同编号和时限一起出现。

![创建工单的窗口](captura:tickets-nuevo)

> [!importante] 如果没有提出请求者的邮箱，客户就不会收到任何通知。

## 处理工单

1. 打开工单，点击 {{sd_cfg.qa_start}}。其他人会看到已经由您处理。
2. 在对话中输入内容，点击 {{service_desk.detail_send_comment}}。如果客户有邮箱，会收到邮件。
3. 如果只想与团队内部交流，发送前请勾选 {{service_desk.internal_note}}。客户永远看不到。
4. 在 {{service_desk.detail_log_time}} 中记录您花费的时间，说明是否 {{sd_cfg.time_billable}}，然后点击 {{service_desk.detail_add_btn}}。会有一条消息告诉您是否已进入您的工时表。

为了更快回复，{{ticketdetail.respuestas_rapidas}} 会粘贴现成的文本，{{sd_cfg.ai_suggest}} 会用 AI 给出草稿。发送前请务必检查。

### 如果不由您负责

| 情况 | 处理方法 |
|---|---|
| 轮到其他人处理 | 点击 {{ticketdetail.reasignar}} 并选择对方。对方会收到通知 |
| 需要更高级别的支持 | 点击 {{sd_cfg.qa_escalate}} |
| 等待客户 | 点击 {{common.edit}}，将状态设为 {{service_desk.status_waiting_client}}。时限暂停 |
| 等待供应商 | 将状态设为 {{service_desk.status_pending_third}}。对方答复后，点击 {{sd_cfg.uc_vendor_responded}} |
| 可以继续了 | 点击 {{service_desk.qa_back_to_previous}} |

### 更正时间

在您自己的每条记录上，可以点击 {{soporte88.tiempo_editar}} 或 {{soporte88.tiempo_quitar}}。如果显示 {{soporte88.tiempo_en_partes}}，请在[您的工时](manual:registrar-horas)中更正。

## 解决并关闭

1. 点击 {{sd_cfg.qa_resolve}}。
2. 填写 {{sd_cfg.qa_resolution}}。请站在客户的角度写：这是他们通过邮件收到的文字。
3. 再次点击 {{sd_cfg.qa_resolve}}。工单变为 {{service_desk.status_resolved}}。
4. 客户确认无误后，点击 {{ticketdetail.cerrar}}。

如果解决方案对他人也有帮助，请点击 {{soporte88.convertir_en_articulo}}。系统会创建一份草稿，包含问题和您的解决方法。

## 合并或拆分工单

- **两张工单是同一个问题：** 打开您想保留的那张，在 {{sd_cfg.m_title}} 中填写另一张的编号，然后点击 {{sd_cfg.m_do}}。无法撤销。
- **一张工单包含两个问题：** 点击 {{service_desk.qa_split}}，填写新工单的标题，然后点击 {{service_desk.split_create_btn}}。
- **您关心别人负责的某张工单：** 点击 {{sd_cfg.w_follow}}，您就会收到它的通知。
- **两个工单有关联，但并不相同：** 点击 {{soporte88.vincular}}，说明二者的关系并搜索另一个工单。它们会相互链接。

## 批准请求

有些服务需要先获得批准才能开始。如果轮到您批准，您会看到 {{sd_cfg.apr_tab}} 选项卡。打开工单，点击 {{sd_cfg.apr_approve}}；或者点击 {{sd_cfg.apr_reject}} 并填写原因：提出请求的人会收到。

## 查看支持工作的进展

[{{nav.support_dashboard}}](app:/support-dashboard)汇总了未解决和已解决的工单、平均时间和超时情况，也可按人员查看。在服务台的 {{sd_mercado.tab_mi_panel}} 中，您可以通过 {{sd_mercado.personalizar}} 搭建自己的概览。

点击某个数字、条形或人员，可以查看对应的工单。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 工单正在等待批准 | 在指定的人作出决定之前，无法开始 |
| 工时留在工单里，没有进入您的工时表 | 阅读消息中的原因，并在[登记工时](manual:registrar-horas)中手动记录 |
| 回复建议失败 | AI 当前不可用：请使用快捷回复，或自己撰写 |
| 看不到 {{service_desk.tab_changes}} 和 {{service_desk.tab_problems}} 选项卡 | 它们仅供公司内部人员使用，外部人员看不到 |
