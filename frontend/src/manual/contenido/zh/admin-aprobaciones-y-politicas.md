---
titulo: 审批与政策
resumen: 决定谁来批准每件事、有哪些限额，以及有人绕过限额时会怎样。
---
## 开始之前

由管理层操作。共有三个部分，请不要混淆：

| 部分 | 回答的问题 |
|---|---|
| [{{ajustes.s_approval_workflows}}](app:/settings/approval-workflows) | 谁来批准，按什么顺序？ |
| [{{ajustes.s_policies}}](app:/settings/policies) | 规则是什么？限额、证明材料、提醒 |
| [{{ajustes.s_demanda}}](app:/settings/demanda) | 一项新申请从想法到决定，要走哪条路径？ |

这里是设计页面。如需批准您待处理的事项，请前往[审批](manual:aprobaciones)。

## 创建审批流程

费用先由其负责人批准，然后由 Ana 批准。

1. 打开[{{ajustes.s_approval_workflows}}](app:/settings/approval-workflows)并点击 {{approvals.new_workflow}}。
2. 填写名称“费用两步审批”，并在 {{approvals.entity_type}} 中选择费用。
3. 勾选 {{approvals.default_flow_label}} 并点击 {{approvals.create_workflow}}。
4. 流程会打开。点击 {{approvals.add_step}}。在 {{approvals.approver_type}} 中选择 {{approvals.approver_manager}}：即申请人的负责人。
5. 用 {{approvals.approver_user}} 再添加一步，并选择 Ana。
6. 在每一步中，说明等待多少小时，以及 {{approvals.on_timeout}} 怎么办。稳妥的做法是 {{approvals.timeout_escalate}}。
7. 返回列表。点击 {{approvals.validar}}，没问题后点击 {{approvals.publicar}}。

会显示 {{approvals.flujo_publicado}}。下一笔费用将经过这两步。

![审批流程](captura:admin-aprobaciones-y-politicas-flujos)

> [!ojo] 涉及金钱时不要使用 {{approvals.timeout_auto_approve}}：它会在没有任何人查看的情况下就批准。

### 使用前先检查

在 {{approvals.tab_simulador}} 中，选择费用、部门和金额，然后点击 {{approvals.simular_flujo}}。您会看到适用哪个流程、由谁批准以及可能耗时多久。

### 本页的其他内容

| 选项卡 | 用途 |
|---|---|
| {{approvals.tab_plantillas}} | 现成的流程：点击 {{approvals.usar_plantilla}} 并进行调整 |
| {{approvals.tab_grupos}} | 创建一个组，例如财务委员会，只需其中一人批准即可 |
| {{approvals.tab_cuellos}} | 哪个步骤拖慢了所有人 |
| {{approvals.tab_carga}} | 谁身上的审批太多 |
| {{approvals.tab_matriz}} | 哪些有流程，哪些没有 |

要修改已在使用的流程，请点击 {{approvals.clonar_version}}，编辑副本并发布。

流程的名称和说明使用 {{approvals.editar_flujo}} 更正，无需新建版本。在 {{approvals.tab_plantillas}} 中，{{approvals.ver_pasos}} 可以在使用前显示其步骤。

## 设定规则

从 25 € 起，费用必须附带凭证。

1. 打开[{{ajustes.s_policies}}](app:/settings/policies)。在 {{pol.dominio}} 中选择 {{pol.dominio_gastos}}。
2. 点击 {{pol.nueva_politica}} 并为它命名。
3. 在 {{pol.tab_definicion}} 中说明适用于谁。留空则适用于全公司。
4. 在 {{pol.tab_reglas}} 中点击 {{pol.anadir_regla}}。
5. 在 {{pol.si_se_cumple}} 中添加条件：金额大于 25。
6. 在 {{pol.entonces}} 中点击 {{pol.anadir_resultado}} 并选择 {{pol.res_require_attachment}}。
7. 点击 {{pol.guardar_borrador}}。

此时它还不对任何人生效。

### 测试并发布

1. 在 {{pol.tab_simulador}} 中点击 {{pol.simular}}。它会复核最近的费用，并告诉您哪些会受到影响。
2. 如果结果符合预期，点击 {{pol.publicar}} 并确认。

从此刻起，提交 30 € 费用却不附照片的人会看到缺少凭证的提示。要修改它，点击 {{pol.nueva_version}}。要撤销它，点击 {{pol.desactivar}}。在 {{pol.tab_historial}} 中可以看到每个版本由谁发布。

### 规则能做什么

| 结果 | 会发生什么 |
|---|---|
| {{pol.res_auto_approve}} | 自动批准 |
| {{pol.res_warn}} | 允许继续，并附带提醒 |
| {{pol.res_require_justification}} | 要求说明原因 |
| {{pol.res_add_approval_levels}} | 在流程中增加一位审批人 |
| {{pol.res_block}} | 不允许提交 |

> [!consejo] {{pol.cargar_ejemplos}} 提供真实的规则，包含按城市划分的补贴标准。它们以草稿形式导入：发布前请核对金额。

### 随地点变化的金额

在 {{pol.tab_tablas}} 中，创建一张包含各国家和城市补贴标准的表，可以手动填写，也可以用 {{pol.importar}}。在规则中选择该表，而不是固定数字。

## 定义申请的流转路径

当有人申请一个项目或一项变更时，需要先研究，才能说同意。

1. 打开[{{ajustes.s_demanda}}](app:/settings/demanda)。开始时，先从 {{demanda.cfg_biblioteca}} 中安装一个。
2. 打开它并查看 {{demanda.cfg_fases}}：每个阶段由谁决定、在多少小时内决定，以及批准或拒绝后流向哪里。
3. 保持勾选 {{demanda.cfg_no_solicitante}}。
4. 在 {{demanda.cfg_campos}} 中设置需要填写的内容。在 {{demanda.cfg_cierre}} 中设置批准时创建什么。
5. 在 {{demanda.cfg_simulador}} 中测试，然后点击 {{demanda.cfg_guardar_flujo}}。
6. 在 {{demanda.cfg_tipos}} 中创建类型，选择该流程，并说明可以在哪里提出申请。

该类型会在创建[申请](manual:solicitudes)时出现。已在进行中的申请按其开始时的路径走完。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 流程无效 | 提示信息会说明缺少什么：几乎总是某一步没有审批人 |
| 某笔费用走了另一个流程 | 在 {{approvals.tab_simulador}} 中测试。可能还有另一个被设为默认 |
| 规则没有任何作用 | 仍是草稿，或未启用，或不适用于该人员 |
| 某条规则拦住了不该拦的人 | 把他加入 {{pol.excepciones}} 并发布新版本 |
| 没有人能决定某一步 | 该人员已离职或该组为空：请更换审批人 |
