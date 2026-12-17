---
titulo: 预测未来几周
resumen: 提前发现没有余量的周，在日历上预留人员，并让 AI 建议该分配给谁。
---
## 开始之前

[{{nav.resource_forecast}}](app:/resource-forecast)和[{{nav.resource_scheduler}}](app:/resource-scheduler)面向管理层、项目经理和团队负责人。[{{nav.semantic_engine}}](app:/semantic-engine)可由管理层、项目经理和人力资源打开。

要让数字有意义，每个人的档案中都需要填写每周容量，并且已有预留或分配。具体说明见[团队与容量](manual:equipo-y-capacidad)。

## 了解哪几周比较紧张

1. 打开[{{nav.resource_forecast}}](app:/resource-forecast)。
2. 查看顶部的 {{prevision_recursos_ui.kpi_semanas_riesgo}} 和 {{prevision_recursos_ui.kpi_personas_saturadas}}：如果两者都是零，就没有紧急情况。
3. 选择要查看的周数，必要时选择一个 {{prevision_recursos_ui.departamento}}。
4. 在 {{prevision_recursos_ui.vista_heatmap}} 中，找出处于 {{prevision_recursos_ui.estado_overloaded}} 的单元格。
5. 点击人员姓名。下方会展开每周的详情，列出占用其工时的项目。

![未来几周的负载预测](captura:prevision-de-personas-mapa)

{{prevision_recursos_ui.vista_resumen}} 视图把整个团队汇总成每周一根柱条。适合用来判断一个新项目能否排进下个月。

点击某一周或超负荷人数的数字，只保留需要帮助的人员。明细中的项目点击即可打开。

## 在日历上预留

示例：Ana 为一个项目预留 Luis 两周。

1. 打开[{{nav.resource_scheduler}}](app:/resource-scheduler)。{{resource_scheduler.scheduler_mode}} 选项卡已默认选中。
2. 在 Luis 所在行，点击第一周，拖到第二周后松开。会打开 {{resource_scheduler.new_booking}}。
3. 选择 {{resource_scheduler.project}}，并在 {{resource_scheduler.hours_per_day}} 中填 4。
4. 在 {{resource_scheduler.type}} 中，如果尚待确认就保持 {{resource_scheduler.tentative}}，或选择 {{resource_scheduler.confirmed}}。
5. 点击 {{resource_scheduler.create}}。该预留会以项目颜色的条形显示。

![显示每个人预留情况的可视化排程](captura:prevision-de-personas-planificador)

### 修改预留

- **调整日期：** 拖动条形。按整周移动。
- **修改工时、项目或类型：** 点击条形，修改后点击 {{resource_scheduler.save}}。
- **删除：** 点击条形，再点击 {{agenda_recursos_ui.eliminar}}，然后确认。

### 从项目入手

如果您手上有一个还没有人的项目，请使用 {{resource_scheduler.assign_mode}} 选项卡。把一个人从列表拖到项目所在行：系统会准备一个为期四周的预留，您可以在创建前修改。

## 向 AI 征求建议

[{{nav.semantic_engine}}](app:/semantic-engine)会把一张工单或一个任务，与每个人的能力和负载进行比对。

### 试试它会分配给谁

1. 打开 {{semanticengine.tab_probar}} 选项卡。
2. 选择 {{semanticengine.ticket}} 或 {{semanticengine.tarea}}。
3. 填写 {{semanticengine.titulo}}，如果可以，再写一段描述：越具体，结果越准。
4. 点击 {{semanticengine.sugerir_asignacion}}。

系统会给出建议人选、{{semanticengine.confianza}} 和 {{semanticengine.top_candidatos}}。此测试不会分配任何内容。

### 教它判断得更准

1. 在 {{semanticengine.tab_perfiles}} 中，确认每个人都有档案。如果缺少，管理层或人力资源可以用 {{semanticengine.auto_generar_perfiles}} 一次性全部创建。
2. 如果某个档案内容太少，管理层或人力资源点击 {{semanticengine.editar}}，并在 {{semanticengine.texto_del_perfil}} 中写明这个人会做什么。
3. 在 {{bucle_ia.cola}} 中，查看把握最小的建议：如果判断正确，点击 {{bucle_ia.confirmar}}；否则点击 {{bucle_ia.corregir}}，说明合适的人选是谁。

> [!consejo] 更正十个存疑案例，比写很长的档案更有效。

何时自动分配、何时先询问，由管理员在[设置](app:/settings/ia-asignacion)中决定。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{resource_scheduler.create_error}} | 要么该人员在这个项目和这些日期已有预留，要么超出了其容量。请修改，或改为暂定 |
| 移动条形后它又回到原位 | 新日期放不下：请减少工时，或选择其他周 |
| {{resourceforecast.sin_datos_de_prevision}} | 请检查所选部门，以及人员是否已填写每周容量 |
| {{semanticengine.sin_candidato}} | 没有人符合这段文字：请补充细节，或完善档案 |
| 某人旁边显示 {{semanticengine.sin_embedding}} | 请管理层或人力资源点击 {{semanticengine.reconstruir_embeddings}} |
