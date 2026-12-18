---
titulo: 内部聊天
resumen: 与个人、群组或频道交流，分享文件，关联工作，并发起通话。
---
## 开始之前

聊天用于与同事交流。有两种打开方式：顶部栏的聊天图标，适合快速交流；以及功能齐全的[聊天](app:/chat)页面。两处的消息是同一份。

只有会话中的成员才能阅读该会话。

## 给某个人发消息

Luis 想向 Ana 询问 Acme Industries 的交付情况。

1. 打开[聊天](app:/chat)，点击 {{chat.nueva_conversacion}}。
2. 选择 {{chat.tab_direct}}，按姓名搜索 Ana。
3. 勾选她，点击 {{chat.create}}。
4. 在下方输入消息，点击 {{chat.send}}。

该会话会保留在左侧栏中。如果你们之前聊过，直接在那里打开即可。

![Luis 的会话](captura:chat-conversaciones)

## 与多人交流

请根据用途选择：

| 类型 | 用途 |
|---|---|
| {{chat.tab_group}} | 少数几个人围绕一个话题。由您决定谁加入 |
| {{chat.tab_channel}} | 整个团队，长期使用 |

1. 点击 {{chat.nueva_conversacion}}，选择 {{chat.tab_group}} 或 {{chat.tab_channel}}。
2. 创建群组时，搜索并勾选成员。创建频道时，填写 {{chat.name}}，并选择 {{chat.team}} 和 {{chat.type}}。
3. 点击 {{chat.create}}。

![发起会话](captura:chat-nueva)

要退出群组，请打开 {{chat.mas_acciones}} 并点击 {{chat.leave_group}}。使用 {{chat.mute}} 则留在群里，但不再收到通知。

频道的名称、主题和说明使用 {{chat.editar_canal}} 修改。

## 提醒某人并发送文件

- 输入 **@** 和姓名。即使对方关闭了聊天，也会收到通知。
- 点击 {{chat.attach_file}}，或把文件拖到会话中。
- 要回复某条具体消息而不让会话变得杂乱，请使用 {{chat.reply_in_thread}}。

## 留住重要内容

将鼠标移到某条消息上，打开其操作菜单：

- {{chat.pin}} 会把消息固定在会话信息中，所有人都能看到。
- {{chat.save}} 只为您自己保存。
- {{chat.link_task}}、{{chat.link_ticket}}、{{chat.link_deliverable}} 和 {{chat.link_risk}} 会把消息与所讨论的工作关联起来。
- {{chat.edit}} 和 {{chat.delete}} 用于修改自己的消息。

要查找较早的内容，请点击 {{chat.search_messages}}，输入至少两个字符。

点击已置顶或已保存的消息，可以跳转到它在对话中的位置。不再需要时，请使用 {{chat.desfijar}} 或 {{chat.quitar_guardado}}。

## 发起通话

1. 打开会话。
2. 点击 {{chat.llamada_de_voz}} 或 {{chat.video_call}}。通话会在另一个窗口中打开。

其他人会在铃铛中收到通知，会话中会出现 {{chat.card_call_started}}。他们点击通知或 {{chat.card_call_join}} 即可加入。挂断后，该消息会变为 {{chat.card_call_ended}}。

> [!consejo] 将会话设为静音的人不会收到通知，但可以通过这条消息加入。

通话中的按钮说明见[会议与日历](manual:reuniones-y-calendario)。

## 选择何时被提醒

点击顶部栏的图标打开聊天，进入其偏好设置。您可以选择接收所有通知、只接收提及或都不接收，也可以设置夜间免打扰。声音也在这里关闭。

## 修改团队，输入的内容不会丢失

修改团队：

1. 在[聊天](app:/chat)的会话列表中，于{{chat.nav_teams}}下找到该团队。
2. 点击名称旁边的铅笔（{{chat.editar_equipo}}）。
3. 修改{{chat.equipo_nombre}}或{{chat.equipo_descripcion}}。勾选{{chat.equipo_privado}}后，只有成员能看到它。
4. 点击{{common.save}}。

你输入但未发送的内容，会在你停顿片刻后自动保存。每个会话都有自己的草稿：切换会话或关闭窗口后，回来时内容还在原处。发送消息后，草稿即消失。如果出现{{chat.borrador_no_guardado}}，请在离开前先复制文字。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 通话窗口没有打开 | 浏览器拦截了它。请允许弹出窗口，然后再点击一次 |
| {{chat.file_blocked_av}} | 杀毒软件拦截了该文件。请不要反复尝试：通知技术支持 |
| {{chat.file_blocked_dlp}} | 文件包含贵公司不允许通过此处分享的数据 |
| 消息发不出去 | 检查网络连接。您输入的内容还在：再次点击 {{chat.send}} |
| 找不到某个人 | 对方可能已停用，或者是客户。与客户的沟通请通过门户进行 |
