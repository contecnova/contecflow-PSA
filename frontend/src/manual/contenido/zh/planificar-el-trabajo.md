---
titulo: 规划工作
resumen: 把项目拆分为史诗和冲刺，为任务排序，放到甘特图中，并检查能否按时完成。
---
## 开始之前

整个团队都可以查看规划。修改规划的是管理层和项目经理；团队负责人可以负责冲刺。[任务](manual:tareas)必须已经存在：在这里只是为它们排序。

| 用途 | 位置 |
|---|---|
| 把任务归入大的模块 | [史诗](app:/epics) |
| 决定接下来几周做什么 | [冲刺](app:/sprints) |
| 查看日期并调整工作 | [甘特图](app:/gantt) |
| 说明先后顺序 | [依赖](app:/dependencies) |

在所有这些页面中，第一步都是选择项目。

## 把项目拆分为史诗

Ana 在规划 Acme Industries 的网店。

1. 打开[史诗](app:/epics)，选择项目，点击 {{epics.new_epic}}。
2. 填写 {{epics.title_label}}：“产品目录”。
3. 填写 {{epics.start_date}} 和 {{epics.end_date}}，然后保存。
4. 点击该史诗，通过 {{epics.enlazar}} 为其添加任务。

史诗的进度来自其已完成的任务。{{epics.roadmap}} 按时间显示所有史诗。

点击史诗的名称，可以阅读完整内容、编辑并打开其任务。

## 准备并启动冲刺

冲刺是一个短周期，通常为两周，有一项明确的工作。

1. 打开[冲刺](app:/sprints)，选择项目，点击 {{sprints.nuevo_sprint}}。
2. 填写名称、目标和日期，然后点击 {{sprints.crear_sprint}}。
3. 在 {{sprints.backlog}} 中勾选要纳入的任务，并点击冲刺按钮。
4. 点击 {{sprints.iniciar_sprint}}。

冲刺变为 {{sprints.status_active}}，其任务会出现在 {{sprints.board}} 中。

![冲刺看板](captura:planificar-el-trabajo-sprint)

**Luis** 在这里移动自己的任务：点击卡片上的三个点，选择状态。

结束时，Ana 点击 {{sprints.cerrar_sprint}}。{{sprints.velocity}} 显示团队每个冲刺能完成多少：据此避免下一个冲刺排得过满。

> [!consejo] 在 [AI冲刺计划](app:/sprint-planning)中，AI 会建议能放入哪些任务。在您点击 {{sprint_planning.accept_btn}} 之前，不会改动任何内容。

如果目标或日期有变化，请使用 {{common.edit}}。已结束的冲刺也可以打开，查看其任务和关闭时的回顾内容。

要调整冲刺中任务的顺序，请打开它的详情。在任务列表中，每个任务都有两个箭头，一个向上、一个向下（上移和下移）。点击它们即可把任务提前或延后。第一个任务不能再上移，最后一个不能再下移。只有你有权修改该冲刺时才会出现。

## 说明先后顺序

没有产品目录，就无法测试支付网关。

1. 打开[依赖](app:/dependencies)，选择项目，点击 {{dependencies.nueva_dependencia}}。
2. 在 {{dependencies.from_task}} 中选择先做的任务：产品目录。
3. 在 {{dependencies.to_task}} 中选择等待的任务：支付网关。
4. 类型保持 {{pagina_deps.bloquea_fin_inicio}}，然后点击 {{pagina_deps.crear_dependencia}}。

要更改类型或等待天数，请使用 {{dependencies.editar_dependencia}}。

## 把任务放到时间线上

1. 打开[甘特图](app:/gantt)，选择项目。
2. 拖动条形图可以修改日期。松开鼠标时自动保存。
3. 点击 {{pagina_gantt.auto_planificar}}，系统会计算所有任务的日期。应用之前会先显示变更。
4. 在 {{planificador.pestana_plan}} 中查看 {{planificador.fin_previsto}}。该列表中的任务，一旦延误，就会拖延整个项目。

![项目的甘特图](captura:planificar-el-trabajo-gantt)

> [!importante] 移动一项任务不会移动依赖它的任务。请重新规划，以重新调整它们。

点击任务的名称或条形，无需离开计划即可打开。

## 保存规划以便对比

1. 在甘特图中打开 {{planificador.pestana_lineas_base}}。
2. 填写名称“与 Acme 签署的计划”，然后点击 {{planificador.congelar_plan}}。

之后，{{planificador.comparar}} 会告诉您每项任务偏移了多少。[史诗甘特图](app:/epic-gantt)提供同样的视图，但按模块显示：适合向管理层展示。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 无法拖动条形图 | 请选择一个项目。如果仍然不行，说明您只有查看权限 |
| 某项任务没有条形图 | 它没有日期。请为其设置日期，或重新规划 |
| 提示依赖中存在循环 | 两项任务互相等待。请删除其中一条 |
| {{sprints.no_hay_sprint_activo}} | 冲刺已创建但尚未启动。请点击 {{sprints.iniciar_sprint}} |
| 速度为空 | 您还没有关闭任何冲刺 |
