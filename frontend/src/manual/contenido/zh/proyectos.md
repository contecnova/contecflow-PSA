---
titulo: 项目
resumen: 找到您的项目，创建新项目，组建团队，并在项目详情中跟踪进展。
---
## 开始之前

您可以看到自己参与的项目。项目由管理层和项目经理创建和修改；其他人则查看并在其中工作。

## 查找项目

1. 打开[项目](app:/projects)。
2. 在搜索框中输入名称或编号的一部分，或按状态和类型筛选。
3. 使用上方的图标，在 {{proyectos_ui.vista_tarjetas}} 和 {{proyectos_ui.vista_lista}} 之间切换。
4. 点击 {{proyectos_ui.ver}} 打开项目详情。

![Ana 的项目](captura:proyectos-lista)

每个进行中的项目都会显示其风险（“高风险”“低风险”……），即创建或编辑时设定的风险。已关闭、已完成或已取消的项目不显示风险，{{proyectos_ui.stat_en_riesgo}} 和 {{proyectos_ui.stat_sobre_presupuesto}} 两个数字也只统计仍在进行中的项目。上方的数字统计筛选条件下的全部项目，而不仅是屏幕上显示的项目：列表每次加载 50 个，滚动到底部时会显示后续项目（或点击 {{uikit.cargar_mas}}）。在项目详情中，风险旁边会显示模型根据工时和计划计算出的超支预测。

## 创建项目

Acme Industries 委托了一个网店项目。**由 Ana 操作。**

1. 在[项目](app:/projects)中点击 {{proyectos_ui.nuevo_proyecto}}。
2. 填写名称“Acme 网店”，并选择类型。
3. 选择 {{proyectos_ui.cliente}}，状态保持 {{proyectos_ui.estado_planning}}。
4. 填写预算、{{proyectos_ui.fecha_inicio}} 和 {{proyectos_ui.fecha_fin_planificada}}。
5. 点击 {{proyectos_ui.crear_proyecto_btn}}。

项目会连同编号出现在列表中。

![新项目的数据](captura:proyectos-nuevo)

> [!consejo] 如果与某个项目相似，请把视图切换到 {{proyectos_ui.vista_plantillas}}，并从模板创建。新项目会带有现成的阶段和任务。

## 组建团队并激活

1. 点击项目名称，会打开一个窗口。
2. 在 {{proyectos_ui.tab_equipo}} 中点击 {{proyectos_ui.anadir_miembro}}。
3. 选择 Luis Vega、其 {{proyectos_ui.rol}}，以及他投入的时间比例。
4. 点击 {{proyectos_ui.confirmar_asignacion}}。
5. 在卡片上点击状态，将其改为 {{proyectos_ui.estado_active}}。

从这一刻起，Luis 就能看到该项目，并可以在其中登记工时。

如果某人的角色或投入比例发生变化，请在团队列表中直接编辑：无需移除后再添加。也可以在那里登记其参与项目的起止日期。

## 跟踪进展

项目详情用选项卡汇集了项目的所有内容：

| 选项卡 | 您会看到什么 |
|---|---|
| {{project_detail.tab_overview}} | 进度、日期、预算和团队 |
| {{project_detail.tab_tasks}} | 表格形式的任务。点击复选框即可更改 |
| {{planificador.tab_gantt}} | 时间线上的任务 |
| {{planificador.tab_finanzas}} | 收入、成本和利润率 |
| {{planificador.tab_evm}} | 支出与进度是否同步 |
| {{planificador.tab_hitos}} | 里程碑以及每个里程碑对应的收款 |
| {{project_detail.tab_documents}} | 项目的文档 |

涉及资金的三个选项卡只有管理层和项目经理能看到。

修改项目数据由管理层和项目经理负责。要修改名称、客户、项目经理、日期或预算，请进入 {{project_detail.tab_overview}}，点击 {{project_detail.edit_button}}，然后点击 {{project_detail.save_changes}}。

使用 {{proyectos_ui.anadir_fase}} 创建阶段，风险也可以在同一页面打开和编辑。客户、项目经理和每位团队成员都是链接：点击即可查看其信息。

## 答复客户的请求

客户可以通过其门户提出改进需求。**由 Ana 操作。**

1. 点击项目名称，打开 {{proyectos_ui.tab_solicitudes}} 选项卡。
2. 点击 {{proyectos_ui.responder}}。
3. 填写费用、工时、周数和一条留言，然后保存。

客户会在其门户中阅读并作出决定。

## 一次查看全部

**面向管理层和项目经理。** [项目看板](app:/projects-dashboard)统计每种状态下有多少项目、多少按时进行，以及哪些是 {{projects_dashboard.section_critical_projects}}：即超期或超预算的项目。每天先从这些开始。

数字和状态都可以点击：每一项会打开对应的项目列表，每个项目会打开其详情。

## 关闭项目

1. 确认没有待审批或待开票的工时。
2. 将状态改为 {{proyectos_ui.estado_completed}}，待所有款项收齐后，再改为 {{proyectos_ui.estado_closed}}。
3. 记录所学到的经验：见[经验教训与评审](manual:lecciones-y-pir)。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 找不到您的项目 | 清除筛选条件。如果仍然没有，请让别人把您加入团队 |
| Luis 无法登记工时 | 项目未激活，或 Luis 不在团队中 |
| {{project_detail.save_error}} | 您无权修改。请向项目经理申请 |
| 无法创建 | 缺少名称或类型，或结束日期早于开始日期 |
