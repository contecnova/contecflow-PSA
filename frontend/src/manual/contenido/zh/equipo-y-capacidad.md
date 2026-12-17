---
titulo: 团队与容量
resumen: 谁有空、谁负荷过重，以及如何分配未来几周的工作。
---
## 开始之前

每个页面回答一个问题：

| 页面 | 用途 | 谁可以打开 |
|---|---|---|
| [{{nav.team_dashboard}}](app:/team-dashboard) | 一眼查看人员、缺勤、目标和培训 | 管理层、项目经理、团队负责人和人力资源 |
| [{{nav.resources}}](app:/resources) | 查找人员并查看其负载、预留人员、登记外部人员 | 管理层、项目经理和人力资源 |
| [{{nav.resource_planning}}](app:/resources/planning) | 按任务计算负载、预警并分摊过载 | 管理层、项目经理、团队负责人和人力资源 |
| [{{nav.capacity}}](app:/capacity) | 通过拖拽按周分配工时 | 管理层、项目经理和人力资源 |

每个人的容量来自其每周工作时间，已批准的缺勤会减少容量。如果数据对不上，请先检查其档案和缺勤记录。

## 查看谁有空、谁负荷重

1. 打开[{{nav.resources}}](app:/resources)。在 {{resources_page.tab_equipo}} 中，每张卡片显示一个人的负载、每周工时和所在项目。
2. 在 {{resources.buscar_por_nombre_cargo_o_departamento}} 中输入姓名、职位或部门，或从列表中选择一个部门。
3. 打开 {{resources_page.tab_heatmap}}。每人一行，每周一列：某一周负载越重，颜色越深。
4. 在 {{resourceheatmap.filtro_estado}} 中选择 {{resourceheatmap.solo_sobrecargados}}，只看需要帮助的人；或选择 {{resourceheatmap.infrautilizados}}，看看谁有空档。

![每人每周负载的热力图](captura:equipo-y-capacidad-mapa)

{{resources_page.tab_burnout}} 选项卡会提醒您：谁已经连续数周负载过重。刚修改过分配时，请点击 {{resources_page.recalcular}}。

在此页面或其他页面点击某人的姓名，可以打开其资料：职位、本周负荷、项目和技能。{{fichas.ver_tareas}} 会带您查看其手头的工作。

## 预留某个人

示例：Ana 为一个项目每天预留 Luis 4 小时。

1. 在 {{resources_page.tab_heatmap}} 中，点击 {{resourceheatmap.nueva_reserva}}。如果点击某人的单元格，其姓名和对应的周会自动填好。
2. 选择 Luis Vega 和项目。
3. 在 {{alm.type}} 中，如果确定就选 {{resourceheatmap.hard_confirmado}}，如果还取决于其他因素就选 {{resourceheatmap.soft_tentativo}}。
4. 在 {{resourceheatmap.h_dia}} 中填 4，并填写开始和结束日期。
5. 点击 {{resourceheatmap.crear_reserva}}。Luis 在这些周的负载会上升。

要取消预留，点击 {{resourceheatmap.ver_reservas}}，再点击该预留上的 {{resourceheatmap.eliminar_reserva}}。

> [!importante] 超出当周容量的已确认预留无法保存。暂定预留可以保存：用来记录意向。

## 找到合适的人

1. 在[{{nav.resources}}](app:/resources)中，打开 {{resources_page.tab_smartmatch}}。
2. 在 {{resources_page.skills_requeridos}} 中选择一项技能并点击 {{resources_page.anadir}}。需要几项就重复几次。
3. 如需更精确，可填写角色、{{resources_page.horas_necesarias}} 和日期。
4. 点击 {{resources_page.buscar_recursos}}。

系统会按匹配度对人员排序，并显示其空闲工时和所缺技能。技能由每个人自己在[培训与技能](manual:formacion-y-habilidades)中记录。

## 按周分配工时

1. 打开[{{nav.capacity}}](app:/capacity)，选择 {{capacity.horizonte}}。
2. 点击某人某周的空单元格，或点击 {{capacity.nueva_asignacion}}。
3. 选择 {{capacity.proyecto}} 和 {{capacity.horas_planificadas}}，然后点击 {{capacity.asignar}}。该排产会出现在单元格中。
4. 要把它换到其他周或其他人，把它拖到另一个单元格。

![按人员和周的排产](captura:equipo-y-capacidad-semanas)

要更正工时或项目，请点击该分配：会打开 {{capacity.editar_asignacion}}。在已有分配的单元格中也可以再添加一个。

## 分摊项目的过载

由管理层和项目经理操作。

1. 打开[{{nav.resource_planning}}](app:/resources/planning)，进入 {{planificador.pestana_nivelacion}} 选项卡。
2. 选择项目。表格会建议推迟哪些任务，并列出调整前后的日期。
3. 勾选您认可的任务并应用所选项，或点击 {{planificador.aplicar_todo}}。

只会移动有浮动时间的任务：项目不会因此推迟结束。在您应用之前，不会有任何变化。

## 登记外部人员

由管理层和项目经理操作。供应商必须已在[供应商](manual:proveedores)中存在并处于启用状态。

1. 在[{{nav.resources}}](app:/resources)中，点击 {{externos.nuevo_externo}}。
2. 选择 {{externos.proveedor}}，填写 {{externos.nombre}}，并选择 {{externos.responsable_interno}}。
3. 如果对方需要登录应用登记工时，请打开 {{externos.con_acceso}}。
4. 点击 {{externos.dar_de_alta}}。

有访问权限时，会显示其用户名和一个 {{externos.contrasena_temporal}}。请当场复制：密码不会再次显示。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 找不到编辑某人的按钮 | 只有管理层可以在此页面修改职位、容量和费率 |
| 预留提示这些日期已有预留 | 该人员已被预留到这个项目：请修改已有的那条 |
| 排产提示缺勤冲突 | 该周有已批准的缺勤：请选择其他周或其他人 |
| {{planificador.nivelacion_sin_margen}} | 把任务重新分配给其他人，或与客户商议日期 |
| {{externos.sin_proveedores}} | 请先创建供应商，或将其启用 |
