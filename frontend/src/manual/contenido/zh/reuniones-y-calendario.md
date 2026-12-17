---
titulo: 会议与日历
resumen: 录制或导入会议，生成摘要和任务，整理会议纪要，并在日历中查看您的日期。
---
## 开始之前

助手会旁听会议、将其转为文字，并提取摘要、决定和行动事项。您只能看到自己的会议。如果要录音，请事先告知所有参会者：这是强制要求。

## 录制会议

Ana 和 Luis 与 Acme Industries 开会，确定交付日程。由 Luis 录制。

1. 打开[会议](app:/meetings-ai)，点击 {{reuniones.grabar}}。
2. 填写 {{reuniones.campo.titulo}}：“Acme 交付日程”。
3. 在 {{reuniones.grabador.fuente}} 中，如果你们在会议室里，请选择 {{reuniones.grabador.microfono}}；如果会议在浏览器中进行，请选择 {{reuniones.grabador.pestana}}。
4. 通知所有人，并勾选 {{reuniones.grabador.he_avisado}}。
5. 点击 {{reuniones.grabador.empezar}}。
6. 结束时，点击 {{reuniones.grabador.terminar}}。

页面显示 {{reuniones.grabador.terminada}}。分析完成后，会议变为 {{reuniones.estado.lista}}。

![会议及其摘要](captura:reuniones-y-calendario-lista)

## 导入已经开过的会议

- **您有文字记录：** 点击 {{reuniones.pegar_transcripcion}}，填写标题，粘贴发言内容，然后点击 {{reuniones.pegar.procesar}}。如果每行都以发言人的姓名开头，效果更好。
- **会议在 Teams、Zoom 或 Meet 上进行：** 点击 {{reuniones.traer}}，粘贴会议链接，然后点击 {{reuniones.importar.traer}}。
- **会议尚未开始，您希望由助手跟随：** 点击 {{reuniones.invitar_bot}}，粘贴链接，并选择何时加入。

## 把达成的共识变成任务

1. 在列表中选择会议，阅读 {{reuniones.detalle.resumen}}。
2. 在行动事项中选择 {{reuniones.acciones.proyecto_tareas}}。
3. 核对每项行动的负责人和日期。AI 可能出错。
4. 对没问题的事项点击 {{reuniones.acciones.crear_tarea}}，或点击 {{reuniones.acciones.crear_todas}}。

任务会出现在[任务](app:/tasks)中。如果某件事是客户的问题，请点击 {{reuniones.acciones.crear_ticket}}。

如果 AI 写错了某个行动项，请在创建任务之前点击 {{reuniones.editar_texto_accion}} 进行更正。之后，行动项会链接到由它生成的任务或工单。

## 整理会议纪要并查找所说内容

- {{reuniones.detalle.generar_acta}} 会生成会议纪要，并保存到[文档](app:/documents)中。
- {{reuniones.detalle.enviar_al_cuaderno}} 会把摘要和行动事项复制到您的笔记本中。
- 在 {{reuniones.preguntar.titulo}} 中输入“约定的日期是什么时候？”，然后点击 {{reuniones.preguntar.enviar}}。答案只依据会议中所说的内容。

会议纪要生成后，{{reuniones.abrir_acta}} 可带您前往查看。

## 在日历中查看您的日期

1. 通过顶部栏的图标打开[日历](app:/calendar)。
2. 用箭头切换月份。{{calendar.today}} 会带您回到当前月份。
3. 使用 {{calendar.filter_label}} 只看某一类内容。

您会看到 {{calendar.type_task}}、{{calendar.type_milestone}}、{{calendar.type_sprint}} 和 {{calendar.type_absence}}，各自显示在对应的日期上。缺勤会占据其持续的每一天。

![本月日历](captura:reuniones-y-calendario-mes)

> [!consejo] 日历只显示日期。要修改日期，请前往相应的任务、冲刺或缺勤。

点击某个事件可以打开其对应内容：任务、里程碑、冲刺或缺勤。如果某一天事件很多，点击多出的数量即可查看全部。

## 参加视频通话

通话从[聊天](manual:chat)中发起。通话中您可以使用 {{call.mute}}、{{call.turn_off_camera}}、{{call.share_screen}}、{{call.raise_hand}} 和 {{call.captions}}。{{call.leave}} 只让您自己退出；{{call.end_for_all}} 为所有人结束通话。

如果有人启用了会议助手，它会先征求您的同意。点击 {{reuniones.llamada.no_consiento}} 后，您的声音不会被录制。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 无法开始录制 | 您还没有勾选已通知参会者 |
| 录音中听不到任何声音 | 浏览器没有麦克风权限。请授予权限后重新录制 |
| 会议没有被分析 | 缺少某人的同意。请查看参会人员 |
| 无法邀请助手 | 贵公司没有启用该功能。请自己录制，或粘贴文字记录 |
| {{reuniones.acciones.vacio}} | 请在[任务](app:/tasks)中手动创建任务 |
| 误删了某次会议 | 无法恢复。您已创建的任务会保留 |
