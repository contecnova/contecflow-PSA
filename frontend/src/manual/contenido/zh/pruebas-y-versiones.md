---
titulo: 测试与版本
resumen: 在交付之前测试工作成果，说明每个版本有哪些变化，并查看已发布的内容。
---
## 开始之前

整个团队都可以查看测试和更新日志。测试用例由负责人创建并标记结果。[Git](app:/git) 仅限管理层和项目经理使用。

## 准备测试

交付网店之前，Ana 写下哪些功能必须正常，Acme Industries 才会验收。

1. 打开 [UAT](app:/uat)，选择项目。
2. 点击 {{uat.nuevo_caso}}。
3. 填写一个说明测试内容的标题：“银行卡支付”。
4. 在 {{uat.tarea_vinculada}} 中选择促成该功能的任务。
5. 在 {{uat.pasos_para_ejecutar_el_test}} 中写下步骤，每行一步。
6. 在 {{uat.resultado_esperado_req}} 中写明应该发生什么：“显示订单确认，并收到邮件”。
7. 点击 {{uat.crear_caso}}。

该用例会以 {{uat.estado_pending}} 状态出现在列表中。

![项目的测试用例](captura:pruebas-y-versiones-casos)

> [!consejo] 请为不了解产品的人来写步骤。如果任何人都看得懂，客户也能看懂。

## 执行测试

1. 严格按照用例中写的步骤操作。
2. 如果一切顺利，点击 {{uat.pasar}}。
3. 如果不顺利，点击 {{uat.fallar}}。然后编辑该用例，并在 {{uat.resultado_obtenido_rellenar_al_ejecutar}} 中说明发生了什么。
4. 如果暂时还无法测试，请编辑该用例，将其设为 {{uat.estado_blocked}}。

顶部会显示每种状态下各有多少。出现失败时，请创建一个[任务](app:/tasks)来修复，完成后重新测试。

## 向客户展示

1. 选定项目后，点击 {{uat.exportar_para_cliente}}。
2. 阅读文字，点击 {{uat.copiar_texto}}。
3. 把它粘贴到邮件或文档中。

## 说明每个版本的变化

[更新日志](app:/changelog)用客户能看懂的语言说明每个版本带来了什么。**由管理层、项目经理、团队负责人和人力资源操作。**

**让系统自动生成：**

1. 选择项目，点击 {{changelog.generate}}。
2. 在 {{changelog.period_weeks}} 中填写想要汇总的周数。
3. 填写版本号，例如“2.1”，然后再次点击 {{changelog.generate}}。

系统会列出该期间内完成的任务，并标明各自的类型。它们会立即保存，所以请检查。

**手动添加：** 点击 {{changelog.add_entry}}，选择类型，填写标题并保存。

**要阅读完整说明，** 请点击标题。**要修改，** 请点击铅笔图标。

| 类型 | 使用场景 |
|---|---|
| {{changelog.type_feature}} | 以前不存在的新功能 |
| {{changelog.type_improvement}} | 原有功能，现在表现更好 |
| {{changelog.type_bugfix}} | 修复了一个错误 |
| {{changelog.type_breaking}} | 客户在更新之前必须做某些操作 |

## 查看已发布的内容

[Git](app:/git) 汇集了代码仓库中的工作：

- 第一个选项卡是代码变更提议，显示是谁提的，以及是否已合并。
- 第二个选项卡是部署：发布了什么、发布到哪里，以及是否顺利。

如果 {{git_integration.kpi_deploys_ko}} 不为零，请点击该卡片查看是哪些部署，并在宣布版本之前先询问团队。

点击任意一行可查看全部信息，并在代码仓库中打开该变更。

> [!importante] 要让变更与其任务一起显示，开发人员必须把任务编号写在分支名称或标题中。如果忘记了，请打开该行，在 {{git_integration.codigo_de_la_tarea}} 中填写编号，然后点击 {{git_integration.enlazar}}。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{uat.selecciona_un_proyecto_2}} | 在上方列表中选择项目 |
| 标记测试时出错 | 只有负责人可以操作。请告知您的项目经理 |
| {{uat.sin_casos_filtro}} | 重新显示所有状态 |
| 生成后没有任何条目 | 这几周内没有已完成的任务。请扩大时间范围 |
| {{git_integration.empty_prs_title}} | 没有连接任何仓库。请点击 {{git_integration.conectar_repositorios}} 并按步骤操作 |
