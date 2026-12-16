---
titulo: 从创意到项目
resumen: 有人提出创意，经过研究、批准，最终变成有团队的项目。
---
## 示例

Luis Vega 发现团队每天早上都要手工录入 Acme Industries 的订单。他认为可以实现自动化，每周节省 20 小时。我们将带着这个创意，从提案一直走到一个正在运行的项目。

| 人员 | 角色 | 工作内容 |
|---|---|---|
| Luis Vega | 开发人员 | 提出创意并说明其用途 |
| Ana Torres | 项目经理 | 研究它、估算成本，随后组建项目 |
| 管理层 | 项目组合委员会 | 决定是否实施 |

> [!importante] 开始之前，管理员需要在[设置 › 需求流程](app:/settings/demanda)中安装“Iniciativa de cartera con business case”（带商业论证的组合倡议）模板。只需做一次。如果贵公司使用其他流程，阶段名称会不同，但整体过程相似。

## 1. 提出创意

**由 Luis 操作。**

1. 打开[需求](app:/demand)，点击 {{demanda.nueva_solicitud}}。
2. 在 {{demanda.tipo}} 中选择“Iniciativa de cartera”（组合倡议）。
3. 填写 {{demanda.campo_titulo}}：“订单自动化”。
4. 在“描述”中说明现状：“我们每天早上手工录入订单”。
5. 在“商业论证”中说明为什么值得做：“每周节省 20 小时，并避免错误”。
6. 点击 {{demanda.enviar}}。

页面显示 {{demanda.enviada}}。Luis 在 {{demanda.mis_solicitudes}} 中看到它处于 {{demanda.estado_in_progress}} 状态。预算和工时可以留空：由研究它的人来估算。

## 2. 研究

**由 Ana 操作。** 这是“评估”阶段。

1. 打开[需求](app:/demand)，勾选 {{demanda.pendientes_para_mi}}。
2. 打开 Luis 的创意，阅读 {{demanda.tab_ficha}}。
3. 如果有不明白的地方，点击 {{demanda.dec_request_info}} 并写下问题。它会退回给 Luis 回答。
4. 在“预算”中填写 15000，在“预估工时”中填写 200。
5. 点击 {{demanda.guardar_ficha}}。
6. 点击 {{demanda.dec_complete}}。

需求进入下一阶段“项目组合委员会”。没有预算和工时，无法完成此阶段。

## 3. 在委员会上作出决定

**由管理层操作。**

1. 从[需求](app:/demand)中打开该需求。
2. 阅读 {{demanda.resumen_ejecutivo}}，它把重点汇总在一页上。
3. 如果委员会改天开会，请在 {{demanda.tab_comite}} 选项卡中通过 {{demanda.agendar_comite}} 设定日期。
4. 作出决定后，点击 {{demanda.dec_approve}}。

如果答案是否定的，请点击 {{demanda.dec_reject}} 并写明原因：Luis 会看到。如果是“暂缓”，请点击 {{demanda.dec_hold}}。

决定通过后，需求变为 {{demanda.estado_approved}}，同时无需任何人操作，系统会自动创建一份已批准的组合提案，包含 Ana 填写的预算和工时。

## 4. 转为项目

**由 Ana 操作。**

1. 打开[项目组合申请](app:/portfolio/intake)。
2. 找到“订单自动化”。它处于 {{cartera.estado_approved}} 状态。
3. 点击 {{cartera.convertir}}。

页面显示 {{cartera.convertida}}，提案变为 {{cartera.estado_converted}}。之后，通过 {{cartera.ver_proyecto}} 可以查看结果。

> [!ojo] 需求中还有一个 {{demanda.tab_ejecutar}} 选项卡，也可以创建项目。在这个流程中请不要使用它：否则您会得到两个相同的项目。

## 5. 组建团队并激活

**由 Ana 操作。** 项目创建时处于规划阶段，且没有团队。

1. 打开[项目](app:/projects)，点击项目名称。
2. 在 {{proyectos_ui.tab_equipo}} 中点击 {{proyectos_ui.anadir_miembro}}。
3. 选择 Luis Vega，填写其角色和投入比例，然后点击 {{proyectos_ui.confirmar_asignacion}}。
4. 点击 {{proyectos_ui.editar_proyecto}}，将 {{proyectos_ui.col_estado}} 改为 {{proyectos_ui.estado_active}}。
5. 检查日期并点击 {{projects.btn_save}}。

Luis 现在能在自己的列表中看到该项目，并可以在其中登记工时。

## 检查结果

- Luis 的需求处于 {{demanda.estado_approved}} 状态，并显示各阶段以及每个阶段由谁决定。
- 提案处于 {{cartera.estado_converted}} 状态，并链接到项目。
- 项目的预算为 15,000 €，团队中有 Luis，并处于 {{proyectos_ui.estado_active}} 状态。

接下来是分配工作。见[规划工作](manual:planificar-el-trabajo)。

## 常见问题

### 在类型中找不到“Iniciativa de cartera”

说明还没有安装模板。由管理员在[设置 › 需求流程](app:/settings/demanda)中安装。

### Ana 无法完成该阶段

大多是因为缺少预算或工时，或者填了但没有点击 {{demanda.guardar_ficha}}。

### Ana 能决定自己提出的创意吗？

不能。提出申请的人不能自己决定。会由另一位负责项目的人来研究。

### 可以不经过需求直接创建提案吗？

可以。在[项目组合申请](app:/portfolio/intake)中使用 {{cartera.nueva_propuesta}}。当创意本来就产生于项目办公室内部时，这很常见。

### 如果创意只是对现有项目的改进呢？

那就不需要新项目。请提出变更：见[变更、风险与交付物](manual:cambios-riesgos-y-entregables)。
