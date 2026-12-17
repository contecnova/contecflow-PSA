---
titulo: 变更、风险与交付物
resumen: 记录可能出问题的地方，办理客户提出的变更，交付成果，并分配职责。
---
## 开始之前

**由管理层和项目经理操作。** 团队其他成员只能查看 [RACI 矩阵](app:/raci)。在所有这些页面中，第一步都是选择项目。

## 记录风险

风险是尚未发生的事情。Ana 担心 Acme Industries 迟迟不提供产品数据。

1. 打开[风险](app:/risks)，选择项目，点击 {{risks.new_risk}}。
2. 填写标题：“Acme 交付数据延迟”。
3. 选择概率和影响，系统据此得出风险等级。
4. 指定一位 {{risks.form.owner}}：负责盯着这件事的人。
5. 在 {{risks.form.mitigation_plan}} 中写明为避免风险准备怎么做。
6. 点击 {{risks.form.create}}。

![风险登记册](captura:cambios-riesgos-y-entregables-riesgos)

该风险会连同等级显示在 {{risks.tabs.register}} 中。{{risks.tabs.matrix}} 按严重程度排列风险：先处理右上角的。风险不再可能发生时，请编辑并将其改为 {{risks.options.status_closed}}。

点击某个风险可以阅读完整内容并进行编辑。数字和矩阵中的单元格可以筛选列表；要重新查看全部，请点击 {{risks_page.quitar_filtro}}。

## 办理变更

Acme 要求网店支持分期付款。合同中没有这一项，所以需要作出决定。

1. 打开[变更控制](app:/changes)，选择项目，点击 {{changes.nueva_cr}}。
2. 写明提出了什么要求以及原因。
3. 填写费用、增加的天数以及范围上的变化。
4. 点击 {{changes.create_cr}}。变更处于 {{changes.status_draft}} 状态。
5. 检查后点击 {{changes.send}}。

**现在由另一个人决定**，因为没有人能批准自己提出的变更：

1. 在 {{changes.tab_pending}} 中点击 {{changes.review}}。
2. 阅读费用和天数。
3. 点击 {{changes.approve}}。若要拒绝，请先写明原因，再点击 {{changes.reject}}。

变更完成后，点击 {{changes.implement}}。

如果贵公司的变更需要投票，请在 {{changes.tab_cab}} 中投票。投票本身不等于决定：需要有人来结束投票。

投票之前，请先点击该变更：其详情会显示成本、测试计划以及出现问题时如何回退。

已批准的变更可以安排到维护窗口中，即专门留出的实施时间：点击 {{changes.programar}} 并选择窗口。窗口由管理层使用 {{changes.nueva_ventana}} 创建。如果某个窗口已安排变更，则可以编辑，但不能删除。

## 向客户交付成果

交付物是你们承诺过的东西，例如手册或某个版本。

1. 打开[交付物](app:/deliverables)，选择项目，点击 {{deliverables.new_deliverable}}。
2. 填写名称、{{deliverables.fecha_planificada}} 和 {{deliverables.responsable}}。
3. 在 {{deliverables.criterios_de_aceptacion}} 中写清楚何时视为合格。
4. 点击 {{deliverables.crear_entregable}}。
5. 交付时，将其状态改为 {{deliverables.estado_delivered}}。

随后由另一个人点击 {{deliverables.aceptar}}，或点击 {{deliverables.rechazar}} 并写明原因。交付人不能自己验收。

![项目的交付物](captura:cambios-riesgos-y-entregables-entregables)

{{deliverables.tab_vista_global}} 中包含所有项目的交付物。请在这里查看哪些已经延期。

点击交付物的名称即可打开。如果在 {{deliverables.documento_url}} 中粘贴其地址，项目中的任何人都可以通过 {{deliverables.abrir_documento}} 阅读。

## 分配职责

RACI 矩阵说明项目的每一部分由谁负责什么：

| 字母 | 对应的人 |
|---|---|
| R，{{raci_ui.rol_r}} | 做具体工作 |
| A，{{raci_ui.rol_a}} | 给予认可并对结果负责 |
| C，{{raci_ui.rol_c}} | 事先提出意见 |
| I，{{raci_ui.rol_i}} | 获知结果 |

1. 打开 [RACI 矩阵](app:/raci)，选择项目，点击 {{raci.anadir_entrada}}。
2. 填写 {{raci.nombre_del_elemento}}：“用户手册”。
3. 选择 {{raci_ui.persona}} 及其 {{raci_ui.rol_raci}}，然后保存。
4. 对其他人重复此操作，元素名称保持一致。

> [!consejo] 每一行只放一个 A。页面允许放多个，但如果两个人都负责，就等于没有人负责。

如果某人的字母发生变化，请点击该字母并选择新的：无需将其移除。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 什么都无法创建 | 请先选择一个项目 |
| 无法批准某项变更 | 变更是您提出的。需要由其他人决定 |
| {{deliverables.sod_lo_entregaste_tu}} | 请另一位项目经理来验收 |
| 无法删除某项变更 | 它已被批准或已完成：将保留作为记录 |
| 已关闭的风险不见了 | 在所有项目的视图中不显示。请选择它所属的项目 |
| 同一个人在矩阵中出现在两行 | 元素名称不完全一致。删除其中一行并重新添加 |
