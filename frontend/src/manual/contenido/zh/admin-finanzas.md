---
titulo: 配置财务
resumen: 费率、每个人的成本、币种、月份关账、供应商合同，以及在内部单位之间的分摊。
---
## 开始之前

| 部分 | 谁可以操作 |
|---|---|
| 费率与供应商 | 管理层和项目经理 |
| 人员成本 | 管理层和人力资源。其他人看不到 |
| 期间关账 | 管理层、项目经理和人力资源；重新开放由管理层批准 |
| 币种和内部客户 | 管理层 |

盈利能力由两个数字得出：您每小时收取的金额（费率）和每小时的成本（成本）。缺少任何一个，利润率都不准确。

## {{ajustes.s_rates}}：您收取的金额

1. 打开[{{ajustes.s_rates}}](app:/settings/rates)并点击 {{ratecards.nueva_tabla_de_tarifas}}。
2. 填写名称“2027 年费率”，并在 {{tarifas_ui.aplicar_a}} 中选择按职位、部门还是客户。
3. 如果是通用费率表，请勾选 {{ratecards.tabla_por_defecto_se_usa_cuando_no}}。点击 {{tarifas_ui.crear_tabla}}。
4. 打开它并点击 {{ratecards.nueva_tarifa}}：职位“顾问”，销售价 80，内部成本 45，以及生效起始日期。
5. 点击 {{tarifas_ui.anadir}}。可以看到该费率的利润率。

自该日期起的工时将按它计价。如果想在一月份涨价，{{ratecards.duplicar_con_escalado}} 会按您指定的百分比创建一份副本；不要改动旧的，因为它解释了已开票的内容。

![费率表](captura:admin-finanzas-tarifas)

要更改名称或适用范围，请点击 {{tarifas_ui.editar_tabla}}。如果某个客户或项目有特殊价格，请用 {{tarifas_ui.nueva_excepcion}} 添加：它优先于费率表。

## {{ajustes.s_user_costs}}：您的成本

1. 打开[{{ajustes.s_user_costs}}](app:/settings/user-costs)。如果没有任何国家，点击 {{usercosts.cargar_predefinidos}}。
2. 找到该人员。如果显示 {{usercosts.falta}}，说明他没有成本。
3. 点击 {{usercosts.nueva_version}} 并选择 {{usercosts.pais_region}}：税费和年工时会自动填写。
4. 填写 {{usercosts.salario_bruto_anual}} 和生效起始日期。
5. 核对 {{usercosts.coste_por_hora}} 并点击 {{usercosts.guardar_version}}。

遇到加薪时，请另建一个版本：过去月份保留原有成本。如果您的百分比与默认值不同，请使用 {{usercosts.override_pais}}。

> [!importante] 这些是薪资数据。每次更改都会记录操作人。

如果某个版本有误，请编辑它或使用 {{usercosts.borrar_version}}。删除后，前一个版本会覆盖其日期范围。

## {{ajustes.s_divisas}}：用其他币种开票

应用使用欧洲央行的官方汇率，每笔金额按其当日汇率计算。

1. 打开[{{ajustes.s_divisas}}](app:/settings/divisas)。
2. 点击 {{divisas.actualizar_ahora}} 获取今天的汇率。
3. 如果要录入旧发票，请在 {{divisas.cargar_desde}} 中填写日期并点击 {{divisas.cargar_historico}}。

在下方的表格中，可以查询某种货币在某一天的汇率。如果数据过旧，会出现提醒。

您手动录入的汇率可以在[{{nav.finance_dashboard}}](app:/finance-dashboard)中更正和删除。官方汇率不能删除。

## {{ajustes.s_cierre_de_periodos}}：不让任何人改动过去

在您提交完 11 月的账目之后，请将其关账。

1. 打开[{{ajustes.s_cierre_de_periodos}}](app:/settings/cierre-de-periodos)。
2. 在 {{cierre.cerrar_titulo}} 中选择月份，以及要关闭的内容：工时、费用、发票或收入。
3. 点击 {{cierre.cerrar}}。

它会出现在 {{cierre.cerrados}} 中。从此刻起，任何人都不能在该月份添加、修改或删除任何内容；对发票只能登记收款。

### 重新开放某个月份

1. 点击 {{cierre.pedir_reapertura}} 并说明 {{cierre.motivo}}。
2. 由管理层中的另一位（不是申请人）点击 {{cierre.aprobar}}。
3. 修正所需内容，然后再次关闭该月份。

## {{ajustes.s_proveedores}}：更快地签合同

在[{{ajustes.s_proveedores}}](app:/settings/proveedores)中：

- {{proveedores.plantillas}}：点击 {{proveedores.nueva_plantilla}}，并设定好最低额、上限和价格行。创建合同时会复制这些内容。
- 服务类型和计费单位：即下拉列表中显示的内容。如果某个供应商按此方式收费，请添加“按设备”。
- {{proveedores.umbrales}}：您能接受约定金额与开票金额之间多大的差异，以及在文档到期前多少天提醒。由管理层修改。

已有的合同不会改变。使用方法见：[供应商](manual:proveedores)。

## {{ajustes.s_clientes_internos}}：分摊公共费用

示例：邮件服务每月花费 2,000 €，由三个部门使用。

1. 打开[{{ajustes.s_clientes_internos}}](app:/settings/clientes-internos)并创建一个共享服务。
2. 填写名称和 {{internos.importe_mensual}}。
3. 选择 {{internos.criterio}}：{{internos.criterio_usuarios}} 按各单位的人数分摊；{{internos.criterio_fijo}} 由您自行填写，且合计必须为 100。
4. 点击 {{common.save}}，然后点击 {{internos.vista_previa}} 查看每个单位应分摊多少。

当月的费用分摊会包含它。更多内容见[内部客户](manual:clientes-internos)。仅当您要把费用分摊导入你们的会计软件时，才需要填写此页面中的会计科目。

## {{ajustes.s_propuestas}}：贵公司报价方案的文本

由管理层和项目经理使用。

1. 打开[{{ajustes.s_propuestas}}](app:/settings/propuestas)，点击 {{oportunidad88.nueva_plantilla}}。
2. 填写名称，例如“维护服务报价”，并编写 {{oportunidad88.texto}}。
3. 下方列出可自动填入的数据，例如客户或金额。请将它们复制到希望显示的位置。
4. 点击 {{common.save}}。

在每个商机的详情中选择模板。修改模板不会影响已生成的方案。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 某个项目的利润率高得离谱 | 有人没有设置成本：查找 {{usercosts.falta}} |
| 某些工时的价格不符合预期 | 查看适用的是哪张表：客户专属表优先于通用表。同时检查日期 |
| 有人无法登记某个月的工时 | 该月已关账。如确有需要，请申请重新开放 |
| 无法批准自己的重新开放申请 | 必须由另一个人来批准 |
| {{divisas.aviso_sin_tipos}} | 点击 {{divisas.cargar_historico}}。需要联网 |
