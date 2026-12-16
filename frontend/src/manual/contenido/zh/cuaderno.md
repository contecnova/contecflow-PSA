---
titulo: 我的笔记本
resumen: 记录私人笔记，将其转为任务，与想分享的人共享，并恢复已删除的内容。
---
## 开始之前

笔记本是您自己的。除非您分享，否则其他人都看不到，管理层也不例外。它的组织方式和纸质笔记本一样：笔记本、分区和页面。

## 写下第一页

Luis 想保存 Acme Industries 项目的笔记。

1. 打开[我的笔记本](app:/notebook)，点击 {{cuaderno.nuevo_cuaderno}}。命名为“Acme”。
2. 打开笔记本菜单，点击 {{cuaderno.nueva_seccion}}，命名为“会议”。
3. 在分区菜单中点击 {{cuaderno.nueva_pagina}}，或选择一个模板。
4. 填写 {{cuaderno.titulo_pagina}}，然后开始书写。

没有保存按钮。显示 {{cuaderno.guardado}} 时，内容就已经安全了。

![Luis 的笔记本](captura:cuaderno-paginas)

通过顶部工具栏可以添加标题、加粗、列表、表格和 {{cuaderno.casillas}}。此外还可以：

- {{cuaderno.adjuntar}}，保存文档或照片。
- {{cuaderno.dibujar}}，手绘示意图。
- 先点 {{cuaderno.voz_grabar}}，再点 {{cuaderno.voz_parar}}，进行语音听写。

> [!consejo] 输入 # 和任务编号，或输入 @ 和某人的姓名。笔记会与其关联，并显示其状态。

## 把笔记变成工作

会议上，Luis 记下了“把手册发给 Acme”。他想把它变成一个任务。

1. 选中这段文字，或把光标放在它的复选框上。
2. 点击 {{cuaderno.a_accion}}。
3. 选择要创建的内容。只会出现您可以使用的选项。
4. 检查 {{cuaderno.accion_titulo_campo}}，并选择 {{cuaderno.accion_proyecto_obligatorio}}。
5. 点击 {{cuaderno.accion_crear}}。

笔记中会出现指向该任务的链接，其状态保持最新。您所有页面中未完成的复选框都集中在 {{cuaderno.tareas_y_etiquetas}} 中。

## 向 AI 求助

1. 打开页面，点击 {{cuaderno.ia}}。
2. 选择 {{cuaderno.ia_resumir}}、{{cuaderno.ia_tareas}} 或其他选项。
3. 阅读结果。如果有用，点击 {{cuaderno.ia_insertar}}。

## 与同事共享

Luis 希望 Ana 能补充他的笔记。

1. 在笔记本菜单中点击 {{cuaderno.compartir_cuaderno}}。
2. 在 {{cuaderno.compartir_con}} 中选择 Ana。
3. 选择共享 {{cuaderno.cuaderno_entero}}，还是只共享某个分区。
4. 在 {{cuaderno.permiso}} 中选择 {{cuaderno.permiso_read}} 或 {{cuaderno.permiso_edit}}。
5. 点击 {{cuaderno.compartir}}。

Ana 的笔记本中会出现它，并标记为 {{cuaderno.compartido}}。如果她可以编辑，你们两人可以同时书写。要取消共享，请点击 {{cuaderno.dejar_de_compartir}}。

## 不离开当前页面就记点东西

点击顶部栏的 {{cuaderno.notas_rapidas}} 图标，写下内容，然后继续手头的工作。笔记会保存在您的笔记本中；点击 {{cuaderno.abrir_en_cuaderno}} 即可跳转过去。

## 整理、导出与恢复

- 在每个页面的菜单中，{{cuaderno.nueva_subpagina}}、{{cuaderno.subir}} 和 {{cuaderno.bajar}} 可以把页面放到您想要的位置。
- 在分区或笔记本的菜单中，{{cuaderno.exportar_pdf}} 会下载一份副本。
- 您删除的内容会进入 {{cuaderno.papelera}}。打开它并点击 {{cuaderno.restaurar}} 即可恢复。

默认情况下，您的笔记不会出现在全局搜索中。如果想在那里搜到它们，请在笔记本菜单的 {{cuaderno.indice_de_busqueda}} 中修改。只有您自己能搜到。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 提示没有网络连接 | 继续书写即可。内容保存在您的设备上，网络恢复后会自动发送。请不要关闭浏览器 |
| 某一页出现了两份副本 | 它在别处同时被修改了。请合并两份，并删除多余的一份 |
| {{cuaderno.solo_lectura}} | 他人只共享给您阅读。请向所有者申请编辑权限 |
| {{cuaderno.compartir_desactivado}} | 这是贵公司的规定。请使用 [Wiki](app:/wiki) 或[文档](app:/documents) |
| 链接上出现 {{cuaderno.chip_sin_acceso}} | 您无权查看该任务或文档。笔记本身不受影响 |
