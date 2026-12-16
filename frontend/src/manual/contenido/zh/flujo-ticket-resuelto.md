---
titulo: 从故障到工单解决
resumen: 客户在门户中求助，团队解决问题，客户确认满意。
---
## 示例

Acme Industries 的 Pedro García 打不开销售报表。他在门户中说明了情况。我们将跟踪这张工单，从他创建开始，直到关闭并完成评价。

| 人员 | 角色 | 工作内容 |
|---|---|---|
| Pedro García | 客户 | 创建工单，确认解决方案并评价 |
| Ana Torres | 项目经理 | 分派工作 |
| Sara Lope | 支持技术员 | 调查、回复并解决问题 |

> [!consejo] 您可以使用演示用户跟着操作。同时打开两个浏览器窗口，一个是门户，一个是应用，这样就能同时看到双方的视角。

## 1. 寻求帮助

**由 Pedro 在门户中操作。**

1. 打开 {{portal:nav_support}}，点击 {{portal:portaldashboard.abrir_ticket}}。
2. 在 {{portal:portalsupportdesk.tipo_de_ticket}} 中，选择 {{portal:ticket_type_incident}}。
3. 标题填写“销售报表无法加载”，并在描述中说明他当时在做什么、看到了什么。
4. 选择 {{portal:service_desk.edit_urgency}}，然后点击 {{portal:portaldashboard.abrir_ticket}}。

工单会连同编号出现在 {{portal:support_tab_tickets}} 中。如果他在输入时看到了带有解决办法的文章，就不需要创建工单了。

## 2. 分派给某个人

**由 Ana 操作。** 如果公司启用了自动分派，工单到达时已指定负责人，则可跳过此步。

1. 打开[{{nav.service_desk}}](app:/service-desk)，进入 {{service_desk.tab_all}} 选项卡。
2. 找到 Acme 的工单并点击。检查优先级和时限。
3. 点击 {{ticketdetail.reasignar}}，选择 Sara。

Sara 会收到通知，该工单会出现在她的 {{service_desk.tab_queue}} 中。

## 3. 着手处理

**由 Sara 操作。**

1. 在 {{service_desk.tab_queue}} 中，打开该工单并点击 {{sd_cfg.qa_start}}。
2. 给 Pedro 写：“我们正在查看。这个问题是所有月份都有，还是只有 11 月？”
3. 点击 {{service_desk.detail_send_comment}}。Pedro 会收到该问题。

> [!importante] 即使还没有解决方案，也请尽快答复。最先计算的时限是响应时限。

## 4. 等待客户

**由 Sara 操作。** 没有 Pedro 的答复，她无法继续，所以在工单中说明这一点。

1. 点击 {{common.edit}}，将状态设为 {{service_desk.status_waiting_client}}。时限暂停。

**由 Pedro 操作。** 在门户中，他的工单显示 {{portal:st_pending_client}}。

2. 打开工单，在 {{portal:portalsupportdesk.tu_respuesta}} 中填写“只有 11 月”，然后点击 {{portal:clientstabs.enviar_respuesta}}。

他一回复，工单会自动回到 {{service_desk.status_in_progress}}，时限继续计算。

## 5. 解决并说明

**由 Sara 操作。**

1. 如果想与同事讨论该案例，发送前请勾选 {{service_desk.internal_note}}。Pedro 看不到。
2. 在 {{service_desk.detail_log_time}} 中记录她花费的时间，然后点击 {{service_desk.detail_add_btn}}。
3. 报表可以正常加载后，点击 {{sd_cfg.qa_resolve}}。
4. 在 {{sd_cfg.qa_resolution}} 中，写明发生了什么以及她做了什么：“缺少 11 月某一天的数据。我们已经加载，报表现在可以打开了。”
5. 再次点击 {{sd_cfg.qa_resolve}}。工单变为 {{service_desk.status_resolved}}，Pedro 会收到这段说明。

## 6. 确认解决方案

**由 Pedro 操作。**

1. 在门户中打开工单，阅读 {{portal:portalsupportdesk.resolucion_del_equipo}}。
2. 试一下报表。
3. 如果正常，选择 1 到 5 分。如果不正常，请在 {{portal:portalsupportdesk.tu_respuesta}} 中说明，工单会重新打开。

## 7. 关闭并评价

Pedro 打分后，工单会自动关闭。如果 Pedro 没有表示，**Sara** 会与他确认一切正常，然后点击 {{ticketdetail.cerrar}}；他之后仍然可以评价。

评分会保存在工单中，并计入满意度指标。已关闭的工单不能再回复。

## 检查结果

- 工单已 {{service_desk.status_closed}}，并写明了解决方案。
- 响应和解决两个时限均已满足。
- Sara 的工时已登记。
- Pedro 已给出评分。

在[{{nav.support_dashboard}}](app:/support-dashboard)中，您可以看到全部工单的整体情况。该页面由公司员工打开，外部人员不能。

## 常见问题

### Pedro 说仍然不能用

当 Pedro 回复一张已解决的工单时，无论通过门户还是邮件，工单都会自动回到 {{service_desk.status_in_progress}}。如果贵公司在设置中关闭了重新打开功能，请由您通过 {{common.edit}} 更改。

### 一周后问题又出现了

如果工单已经关闭，Pedro 需要创建另一张，并写上之前那张的编号。当某个问题反复出现时，应当查找原因：见[变更、问题与知识](manual:cambios-problemas-y-conocimiento)。

### 如果 Pedro 打电话来呢？

由您创建工单，并把 Pedro 设为联系人，填写其邮箱。其余流程相同。详见[工单](manual:tickets)。

### 每一步由谁来做？

公司员工中任何人都可以处理、解决和关闭。外部人员只能处理分配给他们的工单。评分只能由创建工单的客户给出。

### 这个解决方案对更多人有用

把它写成一篇文章。下次，客户在创建工单之前就能看到。
