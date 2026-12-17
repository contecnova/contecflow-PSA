---
titulo: 配置客户门户
resumen: 用于接收无账号人员请求的表单、客户可见的翻译，以及聊天规则。
---
## 开始之前

| 部分 | 谁可以操作 |
|---|---|
| 公开表单 | 管理层和项目经理 |
| 门户翻译和聊天 | 管理层 |

这里设定规则。为客户开通访问权限、发布通知和回复，见[管理门户](manual:gestionar-el-portal)。

## {{ajustes.s_public_forms}}：接收没有账号的人提出的请求

示例：贵公司网站上的支持表单。每次提交都会创建一张工单。

1. 打开[{{ajustes.s_public_forms}}](app:/settings/public-forms)并点击 {{public_forms.new_form}}。
2. 填写 {{public_forms.name_label}}：“技术支持”。
3. 在 {{public_forms.type_label}} 中选择 {{public_forms.type_ticket}}。
4. 选择 {{public_forms.default_priority_label}}，并填写 {{public_forms.default_category_label}}。
5. 在 {{public_forms.success_message_label}} 中填写提交者将看到的内容：“谢谢。我们今天就会回复您”。
6. 如果还需要询问其他内容，请在 {{public_forms.extra_fields_label}} 中添加，例如“合同编号”。
7. 保持勾选 {{public_forms.active_form_label}}，并点击 {{public_forms.create_form}}。

表单会以 {{public_forms.status_active}} 状态出现在列表中。

![公开表单列表](captura:admin-portal-formularios)

### 让它创建任务而不是工单

在 {{public_forms.type_label}} 中选择 {{public_forms.type_task}}。您必须说明在哪个项目中创建：这是必填项。例如，可让 Acme 直接向 Ana 的项目提出网站改进需求。

### 分享

1. 点击 {{public_forms.copy_link}}，通过邮件发送链接。
2. 或者点击 {{public_forms.copy_widget}}，交给负责您网站的人：表单会显示在页面内。

请您先自己打开并提交一次测试。[工单](app:/service-desk)中应出现一张新工单。

### 查看收到的内容

点击表单的 {{public_forms.submissions}} 数字。在 {{public_forms.submissions_title}} 中可以看到日期、提交人、主题以及创建的工单。

> [!importante] 删除表单后，其链接会立即失效。如果只是想暂停一段时间，请编辑它并取消勾选 {{public_forms.active_form_label}}。

点击某次提交，可以阅读全部回答，并打开由此创建的工单或任务。

## {{ajustes.s_portal_translations}}：审核客户看到的内容

通知和目录会自动翻译成门户的各种语言。在无人审核期间，客户看到的版本会标注为机器翻译。建议审核重要内容。

1. 打开[{{ajustes.s_portal_translations}}](app:/settings/portal-translations)。
2. 保持筛选为 {{traduccion_admin.portal_filtro_pendientes}}。
3. 找到相关内容，例如通知“周六计划停机”，并点击 {{traduccion_admin.portal_revisar}}。
4. 阅读每种语言，并修改需要更正的地方。
5. 发布该版本，如果不合格则拒绝。

该通知不再出现在待处理中，客户会看到以其语言发布的文字。如果您修改了原文，译文会作为已过期重新回到列表。

如需让某个产品名称永远不被翻译，请把它加入[AI 与语言](manual:admin-ia-e-idiomas)中的术语表。

## {{ajustes.s_portal_chat}}：聊天中可以做什么

示例：不让您的团队向客户发起视频通话，并且附件不超过 10 MB。

1. 打开[{{ajustes.s_portal_chat}}](app:/settings/portal-chat)。
2. 关闭视频通话的设置。在该设置上点击 {{common.save}}。
3. 在附件最大大小中填写 10。点击 {{common.save}}。

更改立即生效，无需重启。如果清空某项设置，它会恢复为出厂值。

| 您调整的内容 | 会改变什么 |
|---|---|
| 通话和视频通话 | 团队是否可以呼叫客户。客户永远不能发起通话 |
| 附件 | 是否允许、允许哪些文件类型以及大小上限 |
| 编辑或删除期限 | 已发送的消息可在多少分钟内更正 |
| 铃声 | 响铃多少秒后视为未接 |
| 录音和转录 | 是否可以录音、保存多久，以及客户看到的提示 |

> [!ojo] 在允许录制通话之前，请咨询负责数据保护的人，并写好客户将看到的提示。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 表单链接无法使用 | 确认它处于 {{public_forms.status_active}} 状态 |
| {{public_forms.save_error}} | 如果它创建任务，请选择项目：这是必填项 |
| {{traduccion_admin.portal_desactivado}} | 在[翻译](app:/settings/traduccion)中将其开启 |
| {{traduccion_admin.portal_revision_vacia}} | 全部已审核。把筛选改为 {{traduccion_admin.portal_filtro_todo}} 可查看已发布的内容 |
| 不允许设置更大的附件大小 | 平台有最大限制。请负责服务器的人调高 |
