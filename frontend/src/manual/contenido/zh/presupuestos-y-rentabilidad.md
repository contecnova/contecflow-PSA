---
titulo: 预算与盈利能力
resumen: 规划您要花多少钱，与实际对比，并弄清哪些项目在赚钱。
---
## 开始之前

由管理层和项目经理使用。成本来自已登记的工时和费用：如果大家不记录，利润率看起来就会比实际更好。

| 您想了解 | 打开 |
|---|---|
| 公司本期情况如何 | [{{nav.finance_dashboard}}](app:/finance-dashboard) |
| 每个项目赚多少 | [{{nav.profitability}}](app:/profitability) |
| 是否按计划执行 | [{{nav.budgets}}](app:/budgets) |
| 每个月应确认多少收入 | [{{nav.revenue}}](app:/revenue) |
| 团队能否再承接一个项目 | [{{nav.scenarios}}](app:/scenarios) |

## 查看哪些项目在赚钱

1. 打开[{{nav.profitability}}](app:/profitability)，保持 {{rentabilidad_ui.proyectos_activos}}。
2. 找到处于 {{rentabilidad_ui.riesgo_alto}} 的项目，点击 {{rentabilidad_ui.detalle}}。
3. 对比 {{rentabilidad_ui.ingresos}} 和 {{rentabilidad_ui.coste}}。下方的 {{profitability.por_persona}} 会说明工时花在了哪里。
4. 查看 {{rentabilidad_ui.margen_final}}：如果情况不变，这就是项目结束时的利润率。

![项目的盈利能力](captura:presupuestos-y-rentabilidad-margen)

收入取决于项目的收费方式：

| 收费方式 | 计入的收入 |
|---|---|
| 按工时 | 可计费工时乘以费率 |
| 固定价格 | 合同金额按任务进度计算；项目已完成时计入全部金额 |
| 每月固定费用 | 每个月的费用，无论是否已开票 |

> [!consejo] 对于固定价格项目，请及时更新任务：如果进度滞后，项目看起来会像在亏损。

要找出利润最低的客户，请在 {{rentabilidad_ui.evo_desglose}} 中选择 {{rentabilidad_ui.evo_por_cliente}}。

每个项目的名称都是指向其详情的链接。在[{{nav.finance_dashboard}}](app:/finance-dashboard)中，条形图会带您前往客户或商机。

## 编制预算

示例：Acme Industries 一个项目的预算。

1. 打开[{{nav.budgets}}](app:/budgets)，点击 {{pres.nuevo}}。
2. 在 {{pres.ambito}} 中，选择 {{pres.ambito_proyecto}}，然后选择项目。如果项目还不存在，选择 {{pres.ambito_proyecto_previsto}}。
3. 填写名称和日期，然后点击 {{pres.crear}}。
4. 在 {{pres.tab_partidas}} 中，添加每一项支出和收入：说明计算方式，填写金额，然后点击 {{pres.anadir}}。合计会自动更新。
5. 点击 {{pres.enviar}}。

![本年度的预算](captura:presupuestos-y-rentabilidad-presupuestos)

为了不从零开始，在 {{pres.empezar_de}} 中，您可以基于模板开始，或复制另一份预算并按百分比调整。

### 批准预算

审批人打开预算并点击 {{pres.aprobar}}。如需驳回，必须填写原因。已批准的预算会被冻结：如需修改，请点击 {{pres.nueva_version}}。

### 跟踪预算

1. 打开已批准的预算，进入 {{pres.tab_seguimiento}}：按月对比计划与实际。
2. 在 {{pres.tab_control}} 中，您还能看到已承诺的金额，即已下单但尚未开票的部分。
3. 要在各明细之间调拨资金，请在 {{pres.tab_pedidos}} 中申请调拨。

{{pres.tab_cuadro}} 汇总了所有预算：红色表示已经超支或即将超支。

### 更正预算

在草稿或被驳回状态下，{{presup88.editar_cabecera}} 可以修改名称、日期和备注。预算模板和预算编制活动也可以打开和编辑，不会影响已创建的预算。

## 试算再接一个项目会怎样

1. 打开[{{nav.scenarios}}](app:/scenarios)，点击 {{scenarios.nuevo_escenario}}。
2. 填写名称，并选择要模拟的周。
3. 添加您想承接的项目，填写其工时和日期，然后点击 {{scenarios.anadir_proyecto}}。
4. 点击 {{scenarios.crear_escenario}}，打开它，再点击 {{scenarios.calcular}}。

系统会告诉您是否 {{scenarios.viable}}，以及哪几周会过载。不会改变任何真实项目。

要更改模拟，请点击 {{common.edit}}：可以添加或移除项目。保存后结果会被清除，需要重新计算。

## 按月分配收入

供负责会计工作的人使用：每笔收入在赚取的月份确认，而不是在收款的月份。

1. 打开[{{nav.revenue}}](app:/revenue)，选择 {{revenue_page.ejercicio}}。
2. 确认每个项目在 {{revenue_page.tab_contratos}} 中都有其合同。由商机转换而来的项目会自动创建。
3. 点击 {{revenue_page.ejecutar_reconocimiento}}，并查看 {{revenue_page.tab_entradas}}。
4. 当该月无误后，点击 {{revenue.cerrar_periodo}}。

> [!ojo] 已关账的月份不能改动。如需更正，必须申请重新开启，并由另一个人批准。

收入合同可以打开和更正。当您交付了合同中承诺的内容时，请勾选 {{ingresos88.obligacion_cumplida}}；如果不填写日期，则使用当天日期。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{profitability.sin_detalle_por_persona}} | 没有人在该项目上登记工时 |
| {{pagina_findash.margen_real_incompleto}} | 缺少某些人员的成本：由管理层补全 |
| 刚登记的工时没有出现在实际数中 | 一分钟后重新打开该页面 |
| 筛选条件旁显示“计算于 …（…前）” | 这些数字来自每隔几分钟重新计算的摘要：之后的更改尚未包含在内。稍后重新打开该页面 |
| 无法修改已批准的预算 | 请创建新版本 |
| {{revenue_page.sin_mes_terminado}} | 请等该月结束，或选择其他会计年度 |
| {{pres.sin_areas}} | 管理层需要先创建区域 |
