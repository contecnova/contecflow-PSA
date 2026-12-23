---
titulo: 向数据提问与指标
resumen: 用自己的话提问，核实每个数字的来源，并决定哪些是官方数字。
---
## 开始之前

- 所有内部人员都可以提问。每个人只会得到自己有权查看的数据的回答。
- 创建指标和向引擎传授术语：管理层和项目经理。认证指标：管理层。

## 提出问题

Carlos 想知道上个月每个项目用了多少工时。

1. 打开[向数据提问](app:/preguntar)。
2. 在 {{analitica.campo_pregunta}} 中输入：“上个月每个项目登记了多少工时？”您也可以点击某个 {{analitica.ejemplos}}。
3. 点击 {{analitica.enviar}}。
4. 如果问题有多种理解方式，请选择其中一种，或在 {{analitica.aclarar_escribe}} 中写明，再点击 {{analitica.aclarar_preguntar}}。点击 {{analitica.aclarar_contesta_igual}} 则按最可能的理解作答。

结果包括一句话、一张图表和 {{analitica.tabla_resultado}} 表格。对话保留在左侧，可随时继续。

![提问页面，含示例](captura:preguntar-y-metricas-pregunta)

## 判断数字是否可信

在把数字带到会议上之前，请查看三项内容：

- {{analitica.metrica_certificada}}：这是公司的官方数字。如果没有显示，说明这是一次有效的计算，但没有人将其确认为官方数字。
- {{analitica.origen_del_dato}} 和 {{analitica.como_se_calculo}}：统计了什么，以及数据更新到哪一天。
- {{analitica.ver_recibo}}：保存了该数字的获取过程，以防有人提出质疑。

然后用 {{analitica.valorar_bien}} 或 {{analitica.valorar_mal}} 进行评价。如果有问题，请说明您期望的结果：这有助于纠正引擎。

## 弄清数字为什么变了

1. 在回答中点击 {{analitica.explicar_boton}}。
2. 填写 {{analitica.explicar_periodo_a}} 和 {{analitica.explicar_periodo_b}} 的日期。
3. 在 {{analitica.explicar_dimension}} 中选择按什么来分摊变化，例如项目。
4. 点击 {{analitica.explicar_calcular}}。

您会看到总差额和 {{analitica.explicar_aporte}} 列：即每个项目分别贡献了多少。

## 创建指标

指标是一个有唯一定义的数字。它能确保“可计费工时”在所有地方含义一致。

1. 打开[指标](app:/metricas)并点击 {{analitica.metrica_nueva}}。
2. 填写 {{analitica.clave}}（之后不能更改）、{{analitica.categoria}} 和 {{analitica.tipo}}。
3. 选择 {{analitica.entidad_base}}：即数据来自哪里。
4. 在 {{analitica.expresion}} 中写入计算公式，例如 `SUM(horas)`。
5. 点击 {{analitica.guardar}}。指标处于 {{analitica.estado_borrador}} 状态。
6. 打开它，点击 {{analitica.ensayar}}，确认结果符合预期。

### 认证指标

由管理层认证，且不能由创建者本人认证。在指标详情中点击 {{analitica.certificar}} 并确认：它就成为问答和报表中的官方数字。如果有人修改了它，它会退回草稿状态，需要重新试运行并认证。{{analitica.retirar}} 会让它停止使用。contecflow 自带的指标已由产品认证（详情中 {{analitica.certificada}} 显示「产品」）；如果企业修改其中之一，它会退回草稿并按同样的步骤处理。

## 教应用理解你们的说法

在[语义层](app:/metricas/catalogo)中可以看到引擎对你们数据的了解。其中最有用的是术语表。

1. 打开 {{analitica.tab_glosario}} 选项卡并点击 {{analitica.termino_nuevo}}。
2. 填写 {{analitica.termino}}、{{analitica.definicion}}，并在 {{analitica.alias}} 中填写其他说法。
3. 选择它所指向的 {{analitica.metrica}}，然后点击 {{analitica.guardar}}。

用这个别名提一个问题：回答会使用您选择的指标。

其他选项卡：

| 选项卡 | 用途 |
|---|---|
| {{analitica.tab_entidades}} | 为数据起清晰的名称，并标记敏感数据 |
| {{analitica.tab_relaciones}} | 说明两类数据如何关联 |
| {{analitica.tab_almacen}} | 查看数据最近一次加载的时间，并请求重新加载 |
| {{analitica.tab_ejemplos}} | 查看已保存为范例的问题，并停用不再适用的 |

> [!ojo] 把数据标记为较低敏感度，会让更多人看到它。因此只有负责认证的人才能这样做。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{analitica.respuesta_vacia}} | 在这些条件下，没有您能查看的数据。请更改期间，或询问您的负责人 |
| {{analitica.respuesta_rechazada}} | 您询问的内容不在您的查看范围内，例如利润率。请阅读原因 |
| {{analitica.numero_fragil}} | 它基于的数据很少：不要只凭它做决定 |
| {{analitica.d9_autor}} | 请管理层的另一位同事来认证 |
| {{analitica.d9_ensayo}} | 点击 {{analitica.ensayar}} 后再试一次 |
| 耗时太长 | 点击 {{analitica.detener}}，并改问更短的期间 |
