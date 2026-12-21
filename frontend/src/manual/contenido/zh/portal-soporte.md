---
titulo: 寻求帮助
resumen: 创建工单，跟踪进展，与真人沟通，并查看是否有故障。
---
## 开始之前

每个问题或请求都是一张工单：有编号，并且所有对话都集中在一起。这样即使处理您的人员变了，也不会丢失任何内容。

| 您需要 | 在哪里 |
|---|---|
| 出了故障，或想提出需求 | [{{portal:nav_support}}](portal:support) |
| 与团队讨论项目 | [{{portal:nav_messages}}](portal:messages) |
| 了解是否存在大范围故障 | [{{portal:pv.nav_estado}}](portal:estado) |
| 询问您的账户、项目或工单 | 右上角的 {{portal:asis.abrir}} 图标 |

## 创建工单

示例：Pedro 的一份报告加载不出来。

1. 打开[{{portal:nav_support}}](portal:support)，点击 {{portal:portaldashboard.abrir_ticket}}。
2. 如果您的需求在 {{portal:portalsupportdesk.servicio_del_catalogo}} 中，请选择它。
3. 在 {{portal:portalsupportdesk.tipo_de_ticket}} 中，出故障选 {{portal:ticket_type_incident}}，提出需求选 {{portal:ticket_type_request}}，有疑问选 {{portal:ticket_type_question}}。
4. 填写 {{portal:portalsupportdesk.titulo}} 和 {{portal:portalsupportdesk.descripcion}}：您在做什么、出现了什么、从什么时候开始。
5. 选择 {{portal:service_desk.edit_urgency}} 和 {{portal:cmdb.impact}}：只影响您一人、您的部门，还是整个公司。
6. 点击 {{portal:portaldashboard.abrir_ticket}}。

工单会连同编号出现在 {{portal:support_tab_tickets}} 中。

![您的工单](captura:portal-soporte-tickets)

您输入时，可能会出现带有解决办法的文章。如果有一篇对您有用，点击 {{portal:sd_cfg.kb_solved}}，就不需要再创建工单了。

> [!consejo] 如果您的工作被卡住了，请在标题中说明，并选择最高的紧急程度。这是我们最先处理的。

## 跟踪工单

1. 在 {{portal:support_tab_tickets}} 中，点击该工单。您会看到由谁负责，以及预计何时解决。
2. 如需补充内容，请在 {{portal:portalsupportdesk.tu_respuesta}} 中填写，并点击 {{portal:clientstabs.enviar_respuesta}}。

| 状态 | 含义 |
|---|---|
| {{portal:st_in_progress}} | 我们正在处理 |
| {{portal:st_pending_client}} | 我们还缺您的一项信息。在您答复之前，我们无法继续 |
| {{portal:sd_cfg.apr_portal_pending}} | 需要有人授权该请求 |
| {{portal:st_resolved}} | 我们认为已经解决：请您确认 |
| {{portal:st_closed}} | 已完成 |

## 当我们告诉您已解决时

1. 打开工单，阅读 {{portal:portalsupportdesk.resolucion_del_equipo}}。
2. 在您的电脑上确认。
3. 如果正常，请对服务从 1 到 5 打分。这样工单就关闭了。
4. 如果仍有问题，请在 {{portal:portalsupportdesk.tu_respuesta}} 中说明并发送：工单会重新打开，我们继续处理。

> [!importante] 已关闭的工单不能再回复。如果问题再次出现，请创建新工单，并写上之前那张的编号。

## 立即与人沟通

有两种方式：

- **{{portal:asis.titulo}}：** 在任何页面都能即时答复，详见下文。
- **{{portal:sdm_chat}}：** 在[{{portal:nav_support}}](portal:support)中点击 {{portal:sdm_hablar_persona}}，团队中会有人接待您。

如果我们通过门户呼叫您，会出现带有 {{portal:governedconversations.aceptar}} 和 {{portal:governedconversations.rechazar}} 的提示。未经您同意，任何通话都不会被录音。

## 查看故障和通知

- 在[{{portal:pv.nav_estado}}](portal:estado)中，可以看到每项服务是否正常运行、{{portal:pv.incidencias_en_curso}} 和 {{portal:pv.mantenimientos_proximos}}。
- 在[{{portal:ps.al.nav}}](portal:alertas)中，我们会通知您影响安全的事项。阅读 {{portal:ps.al.que_hacer}}，照做后点击 {{portal:ps.al.medida_aplicada}}。如果只是提示信息，点击 {{portal:ps.al.marcar_leida}} 即可。

![您的服务状态](captura:portal-soporte-estado)

点击您自己的事件可以打开对应的工单。由其他人提交的事件只显示名称。

## 询问助手

{{portal:asis.titulo}} 位于顶部栏，每个页面都有。它只会使用您公司的数据来回答。

1. 点击 {{portal:asis.abrir}} 图标，右侧会打开一个面板。
2. 输入您的问题，例如：“这个月我们有多少次故障？”、“1234 号工单进展如何？”或“网站项目进展如何？”
3. 答复中会附带显示数据的卡片；如果答案来自知识库，还会列出所依据的文章。
4. 如果它建议办理目录中的事项或创建申请，在您点击 {{portal:sdm_si_pedir}} 或 {{portal:pv.crear_peticion}} 之前不会执行任何操作。如果不需要，请点击 {{portal:sdm_no}}。
5. 用 👍 或 👎 标记答复是否有帮助，这能帮助我们改进。
6. 如果您更想与人沟通，请点击 {{portal:sdm_hablar_persona}}：会打开 {{portal:sdm_chat}}，并带上您已经问过的内容。

切换页面时对话会保留。要开始新的对话，请点击 {{portal:portalaichatwidget.nueva_conversacion}}。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 创建工单的按钮是灰色的 | 缺少标题或描述 |
| {{portal:asis.no_entiendo}} | 请换一种方式提问、点击 {{portal:sdm_hablar_persona}}，或创建一张工单 |
| 找不到同事的工单 | 请向他索取编号：您的列表中只显示您自己的 |
| 您的聊天没有回复 | 请创建一张工单：不会丢失，我们会通过邮件通知您 |
