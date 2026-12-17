---
titulo: 项目组合与项目提案
resumen: 一眼看清公司全貌，把项目归入组合，并决定哪些想法转为项目。
---
## 开始之前

- [高管仪表盘](app:/executive)和[项目组合](app:/portfolio)由管理层和项目经理查看。
- 任何内部人员都可以提出项目。决定和转换由管理层和项目经理负责。

## 一眼看清公司全貌

[高管仪表盘](app:/executive)回答三个问题：

| 问题 | 看哪里 |
|---|---|
| 本月我们花了多少钱、做了多少工作？ | {{bi.kpi_coste}} 和 {{bi.kpi_horas}} |
| 我们赚钱吗，接下来有什么？ | {{bi.kpi_margen}} 和 {{bi.kpi_pipeline}} |
| 哪些项目需要关注？ | {{bi.kpi_proyectos}} 和 {{bi.estado_de_proyectos}} 表格。点击项目名称可查看其分析 |

在表格中，把 {{bi.col_presupuesto}} 和 {{bi.col_avance}} 对比。一个花掉了 80% 的钱却只完成 40% 工作的项目就是出了问题，即使它的状态显示正常。

{{narrativecard.resumen_ejecutivo_ia}} 用几句话概括这些内容。它由人工智能撰写：引用数字之前请先核对。

![高管仪表盘](captura:cartera-panel)

## 把项目归入项目组合

Ana 负责 Acme Industries 的三个项目，想把它们放在一起查看。

1. 打开[项目组合](app:/portfolio)并点击 {{portfolio.new_portfolio}}。
2. 填写名称：“Acme Industries 2027”。
3. 选择 {{portfolio_ui.estado}}，如果知道，再填写总预算和日期。
4. 点击 {{portfolio_ui.crear_cartera}}。
5. 在其卡片上点击 {{portfolio_ui.ver_panel}}。
6. 点击 {{portfolio.anadir_proyecto}}，搜索并选择一个项目。其余两个项目重复此操作。

仪表板会汇总预算和已花费金额，统计 {{portfolio_ui.rag_red}} 的项目数量，并显示 {{portfolio.hitos_proximos}}。把项目从组合中移除，不会对项目本身产生任何影响。

## 提出新项目

Sara 有一个想法：建设内部培训门户。

1. 打开[项目组合申请](app:/portfolio/intake)并点击 {{cartera.nueva_propuesta}}。
2. 填写 {{cartera.campo_titulo}} 和 {{cartera.campo_descripcion}}：它解决什么问题、为谁解决。
3. 填写 {{cartera.campo_presupuesto}}、{{cartera.campo_horas}}、{{cartera.campo_inicio}} 和 {{cartera.campo_fin}}。
4. 通过 {{cartera.anadir_rol}} 说明需要哪些角色以及各需要多少工时。
5. 为每项标准打 0 到 10 分。请留意标有“{{cartera.inverso}}”的标准，例如风险：这类标准分数越高，得分越低。
6. 点击 {{cartera.guardar}}。提案处于 {{cartera.estado_draft}} 状态。
7. 准备好后，点击 {{cartera.enviar_a_fase}}。

提案变为 {{cartera.estado_in_review}} 状态，并发送给决策人。总分会根据公司为各项标准设定的权重自动算出。

点击标题可以阅读全文。在草稿状态或被驳回后，您可以编辑。

## 决定提案

**由 Ana 或管理层操作**，提案人本人不能决定。

1. 点击提案标题。会打开对比页面，对比各角色要求的工时与团队可用工时。{{cartera.col_hueco}} 列显示缺少多少。
2. 如果显示 {{cartera.en_bandeja}}，请在[审批](app:/approvals)中处理。
3. 否则，点击 {{cartera.aprobar_fase}} 或 {{cartera.rechazar}}。拒绝时请填写原因：提案人可以据此修改并重新提交。
4. 通过所有阶段后，点击 {{cartera.convertir}}。

该行会出现 {{cartera.ver_proyecto}}：项目已经创建，名称和预算沿用提案中的内容。后续请继续阅读[项目](manual:proyectos)。

评分标准、权重和阶段可在[设置](manual:admin-proyectos)中修改。

转换时，您可以更改 {{cartera.nombre_del_proyecto}} 并选择 {{cartera.jefe_de_proyecto}}。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{bi.no_hay_datos_para_el_periodo_seleccionado}} | 目前还没有可用于计算的项目和工时 |
| {{portfolio.no_projects}} | 请向项目组合中添加项目，以查看其数字 |
| 无法批准自己的提案 | 这是有意设计的：提案由其他人决定 |
| 无法提交提案 | 请阅读提示信息。常见原因是未达到该阶段的最低分 |
| {{cartera.sin_roles}} | 编辑提案并添加角色，才能与产能进行对比 |
