---
titulo: 配置项目
resumen: 目录、模板、任务类型、状态、自定义字段、权限、项目组合申请入口，以及上线后的评审。
---
## 开始之前

由管理层和项目经理操作。上线后评审仅限管理层。

无需把所有内容都配置好才能开始：有了目录和一个模板，就已经可以工作。

## {{ajustes.s_catalogos}}：下拉列表中的选项

Ana 想把能源审计项目单独区分出来。

1. 打开[{{ajustes.s_catalogos}}](app:/settings/catalogos)，找到项目类型列表。
2. 填写名称并点击 {{settings.anadir}}。

该类型会出现在创建项目时和筛选条件中。这里还有客户行业和费用类别。标有 {{catalogos_ajustes.del_sistema}} 的值不能更改。

在 {{catalogos_ajustes.project_statuses}} 和 {{catalogos_ajustes.task_statuses}} 中，您可以更改名称、颜色和顺序，但不能添加新状态。{{catalogos_ajustes.volver_al_original}} 可以撤销更改。

## {{ajustes.s_project_templates}}：不必从零开始

如果您经常做同一类项目，请把它的框架保存下来。

1. 打开[{{ajustes.s_project_templates}}](app:/settings/project-templates)并点击 {{plantillas_ui.crear_desde_cero}}。
2. 填写 {{plantillas_ui.nombre_req}}、类型、{{plantillas_ui.semanas}} 和 {{plantillas_ui.horas}}。
3. 点击 {{plantillas_ui.anadir_fase}}，并在每个阶段内点击 {{plantillas_ui.anadir_tarea}}。说明需要什么技能。
4. 用 {{plantillas_ui.anadir_riesgo}} 添加通常会出问题的地方，用 {{plantillas_ui.anadir_entregable}} 添加需要交付的内容。
5. 点击 {{plantillas_ui.crear_plantilla}}。

使用时：点击 {{project_templates.create_from_template}}，填写名称，选择客户和日期，然后点击 {{project_templates.create_project}}。项目创建后，所有内容都已就位。

![项目模板](captura:admin-proyectos-plantillas)

点击某个模板，可以查看全部内容、更正或删除。已由该模板创建的项目不会改变。

## {{ajustes.s_issue_types}}

区分改进与缺陷，并在不同情况下收集不同的数据。

1. 打开[{{ajustes.s_issue_types}}](app:/settings/issue-types)并选择项目。
2. 如果为空，点击 {{issue_types.init_standard}}：系统会创建常用类型。
3. 如需自定义类型，点击 {{issue_types.new_type}}。填写名称并勾选必填字段。{{uikit.avanzado}} 中的内容会自动填写。
4. 点击 {{issue_types.create_type}}。

在该项目中创建任务时即可选用，且仅限该项目。

## {{ajustes.s_project_workflows}}：任务经过哪些环节

示例：客户需要先看过工作成果，才能视为完成。

1. 打开[{{ajustes.s_project_workflows}}](app:/settings/project-workflows)并选择项目。
2. 如果还没有，点击 {{workflows.workflow_scrum_estandar}}，从现成的内容开始。
3. 用 {{workflows.crear_estado}} 创建“客户评审”状态。
4. 用 {{workflows.crear_transicion}} 创建箭头：从“进行中”到“客户评审”，再从它到终点。
5. 如果必须由特定的人来执行这一步，请在 {{workflows.solo_puede_ejecutarla_este_rol}} 中选择。

任务中只会提供您画出来的那些变更。每个项目都需要一个起始状态和一个结束状态。

> [!ojo] {{workflows.restablecer}} 会删除项目中所有自定义状态，并恢复为默认状态。删除某个状态之前，请先把其中的任务移到其他状态。

## {{ajustes.s_custom_fields}}：补充缺少的数据

在[{{ajustes.s_custom_fields}}](app:/settings/custom-fields)中有两个选项卡：

- {{ajustes.campos_por_proyecto}}：选择项目并点击 {{customfields.nuevo_campo}}。例如“严重程度”，选项为高、中、低。
- {{ajustes.campos_globales}}：点击 {{settings.anadir_campo_personalizado}} 并选择 {{settings_sections.entidad}}。例如，在所有客户上添加“续约日期”。

保存后，该字段立即出现在详情页中。如果您将其设为必填，缺少它就无法保存任务。删除字段会丢失已填写的内容。

已创建的字段可以修改：名称、{{settings_sections.valor_por_defecto}}，如果是列表，还可以修改其 {{settings_sections.opciones_del_selector}}，每行一个。

## {{ajustes.s_project_permissions}}：谁能进入每个项目

Luis 不属于该项目，但需要跟踪其进展。

1. 打开[{{ajustes.s_project_permissions}}](app:/settings/project-permissions)并选择项目。
2. 点击 {{projectpermissions.anadir_acceso}} 并选择 Luis。
3. 选择级别并点击 {{permisos_proyecto_ui.conceder_acceso}}。

| 级别 | 可以做什么 |
|---|---|
| {{permisos_proyecto_ui.nivel_none}} | 什么都不能做：即使其角色允许，也找不到该项目 |
| {{permisos_proyecto_ui.nivel_viewer}} | 查看任务和进度，看不到金额 |
| {{permisos_proyecto_ui.nivel_member}} | 登记工时并处理自己的任务 |
| {{permisos_proyecto_ui.nivel_manager}} | 编辑项目并查看财务 |
| {{permisos_proyecto_ui.nivel_owner}} | 所有操作，包括删除项目 |

您在这里的决定优先于此人的角色。{{permisos_proyecto_ui.revocar}} 会撤销权限。无法对管理层关闭任何项目。

## {{ajustes.s_cartera}}：哪些提案能通过

1. 打开[{{ajustes.s_cartera}}](app:/settings/cartera)。
2. 在 {{cartera.criterios}} 中为每一项设置 {{cartera.col_peso}}。如果回报的重要性是紧迫性的两倍，就把它的权重设为两倍。{{cartera.inverso}} 用于会扣分的项目，例如风险。
3. 在 {{cartera.fases}} 中设置晋级所需的 {{cartera.col_minimo}}，必要时指定由谁批准。
4. 保存。提案将按新的权重打分。

使用方法见：[项目组合](manual:cartera)。

要更改已有的标准或阶段，请点击该行的铅笔图标。

## {{ajustes.s_pir}}

在上线数周之后，检查当初启动的内容是否奏效。由管理层在[此处](app:/settings/pir)配置。

1. 填写 {{pir.cfg_dias_proyecto}} 和 {{pir.cfg_dias_cambio}}。三十天是个不错的起点。
2. 勾选哪些情况下必须进行评审。
3. 保持开启 {{pir.cfg_segregacion}}：没有人能给自己打分。
4. 点击 {{pir.guardar}}。

通过 {{pir.cfg_nueva_plantilla}} 可以更改某类项目的问题。已安排好的评审保留其原有的问题。如何开展评审，见：[经验教训与评审](manual:lecciones-y-pir)。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{issue_types.no_types}} | 点击 {{issue_types.init_standard}} |
| 任务无法移到某个状态 | 两个状态之间缺少箭头，或者该操作仅限其他角色 |
| 更改没有出现在另一个项目中 | 类型和状态属于各自的项目：请在那里重复设置 |
| 有人看到的内容超出了应有范围 | 他属于管理层，或在该项目中拥有自己的级别 |
