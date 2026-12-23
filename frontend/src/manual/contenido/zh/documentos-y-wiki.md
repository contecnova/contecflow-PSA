---
titulo: 文档、Wiki 与搜索
resumen: 保存并查找带有版本的文件，查阅公司的 Wiki，并在整个平台中搜索。
---
## 开始之前

- **[文档](app:/documents)** 保存文件：合同、手册、会议纪要。
- **[Wiki](app:/wiki)** 保存书面页面：指南、规定、做事的方法。

在这两处，您只能看到自己有权访问的内容。

## 保存文档

Ana 想保存 Acme Industries 门户的使用手册。

1. 打开[文档](app:/documents)，在 {{documentos.pestana_explorador}} 中选择文件夹。
2. 点击 {{documentos.subir}}，然后点击 {{documentos.elegir_fichero}}。
3. 填写清晰的 {{documentos.titulo}}：“Acme 门户手册”。
4. 选择 {{documentos.tipo}}。如果要求更多信息，请补充填写。
5. 如果文档比较敏感，请选择 {{documentos.clasificacion}}。
6. 点击 {{documentos.subir}}。

页面显示 {{documentos.subido}}，文档以第一个版本出现在文件夹中。

![上传文档](captura:documentos-y-wiki-subir)

## 查找文档

1. 在页面的搜索框中输入一个词。它会搜索标题、标签和正文内容。
2. 如果结果很多，请按 {{documentos.tipo}}、{{documentos.clasificacion}} 或 {{documentos.estado}} 筛选。
3. 点击文档即可查看，无需下载。

点击星标可将其保存到 {{documentos.pestana_favoritos}}。要用自己的话提问，请打开 {{documentos.pestana_preguntar}}：答案会注明来自哪份文档。

## 上传新版本

不要再上传一份副本，而是添加新版本。这样所有人看到的都是最新的，旧版本也会保留。

1. 打开文档。如果需要较长时间，请点击 {{documentos.reservar}}，避免其他人同时修改。
2. 进入 {{documentos.pestana_versiones}}，点击 {{documentos.elegir_fichero}}。
3. 在 {{documentos.nota_del_cambio}} 中写明改了什么，然后点击 {{documentos.subir}}。
4. 如果您之前预留了文档，请点击 {{documentos.liberar}}。

新版本会成为 {{documentos.estado_vigente}}。如果该类型的文档需要审批，它会先处于 {{documentos.estado_borrador}} 状态，直到另一个人批准：没有人能批准自己的文档。

## 关联与删除

- 在 {{documentos.pestana_enlaces}} 中点击 {{documentos.nuevo_enlace}}，搜索项目或客户。该文档也会显示在其详情中。
- {{documentos.a_la_papelera}} 会把文档从视图中移除。您可以在 {{documentos.papelera}} 中恢复。

## 阅读和编写 Wiki

1. 打开 [Wiki](app:/wiki)，选择一个空间。
2. 点击目录树中的页面，或搜索一个词。
3. {{wiki.historial}} 显示谁在何时修改过。

![Wiki](captura:documentos-y-wiki-wiki)

**由管理层和项目经理编写。** Ana 创建项目启动指南：

1. 选择空间，点击 {{wiki.nueva_pagina}}。
2. 选择一个模板，或选择 {{wiki.continuar_sin_plantilla}}
3. 填写 {{wiki.page_title}} 和内容。每个段落、列表或标题都是一个块；{{wiki.anadir_bloque}} 可再添加一个。
4. 在 {{wiki.visibility}} 中，如果是内部页面，请保持 {{wiki.vis_solo_equipo}}。
5. 点击 {{wiki.crear_pagina}}。

> [!ojo] {{wiki.vis_portal_cliente}} 会向客户展示该页面，{{wiki.vis_public}} 会向任何人展示。保存之前请务必检查。

如果之前的版本更好，请打开 {{wiki.historial}} 并点击 {{wiki.restaurar}}。当前版本不会丢失。

恢复某个版本之前，请先用 {{wiki.leer_version}} 阅读。在每个页面上都可以写下疑问并点击 {{wiki.comentar}}。空间的名称使用 {{wiki.editar_espacio}} 修改；要删除空间，它必须是空的。

## 在整个平台中搜索

打开[搜索](app:/search)，输入至少两个字符。结果包括项目、任务、客户和工单，从三个字符起还包括文档。使用上方的按钮可以只看某一类。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{documentos.sin_carpetas}} | 您没有任何文件夹的访问权限。请向管理层申请 |
| 无法上传到某个文件夹 | 您对它只有读取权限。请选择其他文件夹，或申请写入权限 |
| “杀毒软件已拦截该文件” | 文件含有有害内容，未保存。请勿转发：请通知支持人员 |
| “防病毒服务当前不可用” | 文件未保存。请几分钟后再试；如仍出现，请通知支持人员 |
| 文档已被预留 | 另一个人正在修改它。请等待，或请对方释放 |
| 下载的文件带有您的名字 | 它是机密文件：这是特意标记的。请勿转发 |
| {{documentos.ia_no_permitida_titulo}} | 内容过于敏感，不能交给 AI。请自己阅读 |
| 看不到 Wiki 的编辑按钮 | 请向项目经理提出修改 |
