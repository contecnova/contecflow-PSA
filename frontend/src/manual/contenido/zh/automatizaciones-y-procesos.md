---
titulo: 自动化与流程
resumen: 让应用自动提醒并执行操作，并按步骤推进公司的各类事务。
---
## 开始之前

| | 自动化 | 流程 |
|---|---|---|
| 是什么 | 一条规则：如果发生这个，就做那个 | 涉及多个步骤和多人的事务 |
| 示例 | 发票发送后，通知 Carlos | 登记供应商：申请、审查、审批 |
| 谁能看到 | 管理层、项目经理、团队负责人和人力资源 | 所有内部人员 |
| 谁能创建 | 同上 | 管理层和项目经理 |

## 创建自动化

Ana 希望在发票发送时让 Carlos 得到通知。

1. 打开[自动化](app:/automations)并点击 {{automations.new_rule_btn}}。
2. 填写 {{automations.rule_name_lbl}}：“发票发送提醒”。
3. 在 {{automations.trigger_lbl}} 中选择由什么启动它：发送一张发票。
4. 如果只想处理部分情况，点击 {{automations.add_condition}} 并填写 {{automations.field_lbl}}、{{automations.operator_lbl}} 和 {{automations.value_lbl}}。例如，只处理超过 5,000 € 的发票。
5. 在 {{automations.action_lbl}} 中选择通知某人，并指明是谁。
6. 点击 {{automations.create_rule_btn}}。

规则会出现在列表中，处于启用状态。

![自动化规则](captura:automatizaciones-y-procesos-reglas)

### 先测试再放心使用

在规则上点击 {{automations.try_btn}}。它会告诉您将会做什么，但不会发送或更改任何内容。之后，在 {{automations.history_btn}} 中可以看到它每次真正触发的情况以及是否失败。

> [!consejo] {{automations.templates_btn}} 提供现成的规则。选择一条，改成您需要的样子并保存。

### 在固定时间重复执行

选择定时触发器，并在 {{automations.cron_preset}} 中设定频率。{{automations.next_run}} 会确认何时执行。可能会晚几分钟。

通过 {{automations.pause_btn}} 可以暂停规则而不删除。

### 组合条件

使用 {{automations.anadir_grupo}} 可以将多个条件组合在一起：例如金额超过 5,000 欧元，**并且**客户是 Acme **或** Globex。编辑规则时可以更改每个组。

## 在流程中完成您的步骤

Luis 需要审查一个供应商的登记。

1. 打开[BPM 流程](app:/bpm)，进入 {{bpm.ejecucion}} 视图。轮到您处理的事项在 {{bpm.mi_bandeja}} 中。
2. 点击步骤名称，查看要求以及其他人已做了什么。
3. 点击 {{bpm.completar}}。如果是审批，按钮为 {{bpm.decidir}}。
4. 填写所需内容。如果有多条路径，请在 {{bpm.elige_salida}} 中选择一条。
5. 确认。

会显示 {{bpm.paso_completado}}，事务转给下一个人。

## 启动流程

**由管理层和项目经理操作。**

1. 在 {{bpm.catalogo}} 中找到该流程并点击 {{bpm.ver_diagrama}}。请读一遍：每个方框就是一个步骤。
2. 点击 {{bpm.iniciar}}。
3. 如果流程需要数据，请逐行填写：`importe=500`。

它会出现在 {{bpm.instancias}} 中。打开它即可查看进展。在这里您可以把某个步骤 {{bpm.reasignar}} 给其他人，或 {{bpm.cancelar_instancia}}，后者无法撤销。

许多流程会自动启动：例如审批流程，在有人提出申请时就会启动。

## 绘制新流程

1. 点击 {{bpm.nuevo_proceso}}，填写名称、类别、负责人和期限，然后点击 {{bpm.crear_y_disenar}}。
2. 把组件拖到画布上：一个起点、每个步骤一个方框和一个终点。用箭头连接它们。
3. 点击每个方框，在 {{bpm.props_asignar_a}}（指定某个人）或 {{bpm.props_grupos}}（指定某个角色，任何有权限的人都可以接手）中指明由谁完成。如果是审批，请勾选。
4. 点击 {{bpm.guardar_diseno}}。
5. 点击 {{bpm.probar}}：它会走一遍图，但不会真正执行任何操作，并告诉您能否走到终点。
6. 在 {{bpm.versiones}} 中点击 {{bpm.publicar}}。新的事务将使用该版本；已在进行中的事务继续使用原来的版本。

来自其他页面的流程，例如审批或服务台的流程，在这里只能查看。{{bpm_flujos.abrir_editor}} 会带您前往修改它们的地方。

### 找出卡在哪里

在 {{bpm.metricas}} 中查看 {{bpm.cuellos_de_botella}} 和 {{bpm.instancias_atascadas}}。如果某个步骤总是在等待，请为它安排更多人，或将其取消。

### 更改信息或从副本开始

{{bpm.editar_datos}} 可以更改名称、负责人或期限，而不改动流程图。{{bpm.duplicar}} 会创建另一个相同的流程，供您调整。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{automations.simulation_off}} | 请管理员将其开启 |
| 规则没有触发 | 确认规则已启用且条件满足。定时规则需要几分钟 |
| 规则显示 {{automations.exec_status_error}} | 阅读执行结果。如果它向其他工具发送消息，可能需要先[连接该工具](manual:admin-integraciones) |
| {{bpm.no_ejecutable_titulo}} | 列表会说明缺少什么：通常是缺少起点，或有方框没有出口箭头 |
| {{bpm.bandeja_vacia}} | 您没有待办步骤。审批在[审批](app:/approvals)中 |
| 某个步骤出现 {{bpm.leyenda_incidente}} | 按提示信息修正问题并点击 {{bpm.reintentar}} |
