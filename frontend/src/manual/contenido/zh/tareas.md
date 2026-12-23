---
titulo: 您的任务
resumen: 找到您要做的事，随着进展移动每项任务，并与团队讨论。
---
## 开始之前

您可以看到自己参与的项目中的任务。任务由负责人创建：管理层、项目经理和团队负责人。其他人可以对任务发表评论，并推进和修改分配给自己的任务。

## 只看自己的任务

1. 打开[任务](app:/tasks)。会显示看板，每个状态一列。
2. 在 {{tasks.all_assignees}} 列表中选择您的姓名。
3. 如果您负责多个项目，请在 {{tasks.all_projects}} 中选择一个。

筛选条件保存在页面地址中：如果您复制该地址并在另一天打开，看到的内容相同。

![任务看板](captura:tareas-tablero)

## 推进任务

Luis 要开始一项处于 {{tasks.status_todo}} 的任务。

1. 把卡片拖到 {{tasks.status_in_progress}} 列并松开。
2. 完成后，根据您团队的工作方式，把它拖到 {{tasks.status_review}} 或 {{tasks.status_done}}。

卡片会留在新的列中。该变更会记录在任务的 {{tasks.tab_historial}} 选项卡中。

如果您移动的是已关闭的任务，系统会要求填写 {{tasks.motivo}}。请填写：团队会在历史记录中看到。

## 查看详情并评论

1. 点击卡片，其详情会在一侧打开。
2. 在 {{tasks.tab_details}} 中有描述、日期，以及预计和实际工时。
3. 打开 {{tasks.tab_comments}}，输入消息并点击 {{tasks.send_comment}}。要提醒某人，请输入 @ 和其邮箱。

实际工时会根据您在[登记工时](manual:registrar-horas)中记录的内容自动生成。

详情中还会说明任务属于哪个项目、史诗和冲刺。使用 {{common.edit}} 可以修改 {{tasks.fase}} 和 {{tasks.avance_pct}}。如果评论写错了，请在您的消息上点击 {{tasks.editar_comentario}}。

## 报告您被阻塞

1. 在详情中点击 {{common.edit}}。
2. 将 {{common.status}} 改为 {{tasks.status_blocked}}。
3. 在 {{tasks.blocked_reason}} 中说明是什么阻碍了您。
4. 点击 {{tasks.save_changes}}。

该任务会在看板上被标记，并附上原因。

## 创建任务

**由 Ana 操作。**

1. 点击 {{tasks.new_task}}。
2. 填写标题并选择项目。这是两项必填内容。
3. 选择 {{common.priority}}，并在 {{tasks.assignee}} 中选择 Luis。
4. 填写 {{tasks.estimated_hours}} 和 {{tasks.due_date}}。
5. 点击 {{tasks.create_task_btn}}。

任务连同编号出现在看板上，Luis 会收到通知。

![即将创建的新任务](captura:tareas-nueva)

> [!consejo] 在筛选中选定项目后，点击某一列的 {{tasks.kanban_alta_rapida}}，只需输入标题就能创建任务。

## 一次修改多项任务

1. 切换到 {{tasks.vista_lista}} 视图，勾选任务。
2. 在出现的栏中，选择新的状态、优先级或负责人。
3. 点击 {{tasks.bulk_apply}}。会有消息说明有多少项已更改。

## 查看工作的其他方式

| 视图 | 用途 |
|---|---|
| {{tasks.vista_lista}} | 按标题、状态、优先级、人员或预计工时排序；向下滚动时每次加载 50 个任务 |
| {{planificador.vista_table}} | 直接在单元格中编辑 |
| {{planificador.vista_timeline}} | 以条形显示任务，从开始到结束 |
| {{planificador.vista_calendar}} | 查看每天有什么到期 |
| {{planificador.vista_workload}} | 了解谁工作量有余，谁忙不过来 |

在后四种视图中，您可以通过 {{planificador.guardar_vista}} 保存筛选条件，以免重复设置。

在任何一种视图中，点击任务即可打开。使用 {{planificador.renombrar_vista}} 可以更改您自己视图的名称。管理层和项目经理可以将其标记为 {{planificador.compartir_vista}}。

## 让任务自动重复

适用于总会回来的工作，例如每周一检查备份。只有内部人员能看到：公司外部的人没有这个标签页。

1. 打开[任务](app:/tasks)，点击标签页{{tareas_recurrentes.pestana}}。列表显示会重复的内容，包括{{tareas_recurrentes.col_cada}}、{{tareas_recurrentes.col_desde}}、{{tareas_recurrentes.col_hasta}}、{{tareas_recurrentes.col_proxima}}、项目和负责人。
2. 如果只想看某个项目，在{{tasks.all_projects}}中选择它。
3. 点击{{tareas_recurrentes.nueva}}。选择{{tareas_recurrentes.campo_proyecto}}，填写{{tareas_recurrentes.campo_titulo}}，再选择{{tareas_recurrentes.campo_frecuencia}}：每天、每周、每月或每 N 天。选择最后一种时，填写{{tareas_recurrentes.campo_intervalo}}。
4. 填写{{tareas_recurrentes.campo_desde}}，如果有结束时间，再填写{{tareas_recurrentes.campo_hasta}}。如果只在某几天生效，在{{tareas_recurrentes.campo_dias_semana}}中勾选。
5. 需要时，可选择{{tareas_recurrentes.campo_prioridad}}、{{tareas_recurrentes.campo_responsable}}、{{tareas_recurrentes.campo_plazo}}（任务在每次重复后的这几天到期）、{{tareas_recurrentes.campo_horas}}和{{tareas_recurrentes.campo_puntos}}。
6. 点击{{common.save}}。

每到时间，任务会自动出现在看板上。要暂停而不删除，编辑它并关闭{{tareas_recurrentes.campo_activa}}：它会显示为{{tareas_recurrentes.pausada}}。

创建、编辑和删除只限有管理权限的人；其他人只能看到列表。删除一条规则后，它已创建的任务会保留。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 没有 {{tasks.new_task}} 按钮 | 您的角色不能创建任务：请向项目负责人申请 |
| {{tasks.error_mover}} | 您不能修改该任务，或网络连接中断。请重试，如果仍然不行，请联系项目负责人 |
| {{common.no_results}} | 设置了筛选条件。请点击 {{tasks.limpiar_filtros_rapidos}}，或清空各个列表 |
| 提示还有任务未显示 | 任务太多：请按项目或按人员筛选 |
