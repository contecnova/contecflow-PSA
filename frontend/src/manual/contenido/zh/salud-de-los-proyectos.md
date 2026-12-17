---
titulo: 监控项目健康状况
resumen: 及时发现成本或工期超支的项目，并读懂每张图表的含义。
---
## 开始之前

这些页面由管理层和项目经理查看。[警报](app:/alerts)页面人力资源也可以查看。

数据来自日常工作。如果没有人登记工时、也没有人推进任务，项目看起来会很健康，其实并不然。同时请确认项目已设置预算和日期。

| 您想了解 | 前往 |
|---|---|
| 我们会超支或延期吗？ | [EVM — 挣值](app:/evm) |
| 哪个项目可能出问题？ | [项目风险](app:/risk-scores) |
| 团队的工作节奏如何？ | [Burnup与速度](app:/sprint-charts) |
| 任务卡在哪里？ | [累计流](app:/cumulative-flow) |
| 接下来几个月会怎样？ | [预测](app:/predictions) |
| 今天我需要处理什么？ | [警报](app:/alerts) |

## 判断项目在成本和工期上是否正常

挣值把已完成的工作与实际花费以及应完成的进度进行对比。

1. 打开[EVM — 挣值](app:/evm)。每个进行中的项目占一行。
2. 查看两列：
   - **CPI**，看成本。低于 1 表示每花一欧元，得到的工作价值不足一欧元。
   - **SPI**，看工期。低于 1 表示进度落后。
3. 点击项目查看详情。对比 {{pagina_evm.avance_real}} 与 {{pagina_evm.tiempo_transcurrido}}。
4. 在 {{evm.prevision_final}} 中查看：如果一切照旧，最终将花费多少。

示例：一个 10,000 € 的项目，CPI 为 0.80，最终大约会花费 12,500 €。

![进行中项目的挣值](captura:salud-de-los-proyectos-evm)

> [!consejo] 请看趋势，不要只看某一天。刚开始的项目可能连续几周出现异常数值。

点击上方的数字，列表中只保留情况不佳的项目。在明细中可以打开项目本身。

## 找出风险最高的项目

1. 打开[项目风险](app:/risk-scores)，进入 {{risk_scores_page.tab_senales}} 选项卡。
2. 按最高等级筛选。
3. 点击某个项目。您会看到风险来源：{{riskscores.riesgo_de_cronograma}}、{{riskscores.riesgo_de_presupuesto}}、{{riskscores.riesgo_de_alcance}} 或 {{riskscores.riesgo_de_recursos}}，并附有建议。

{{risk_scores_page.recalcular_todo}} 会更新数据。{{risk_scores_page.tab_ml}} 选项卡会从你们已关闭的项目中学习：必须先点击 {{risk_scores_page.entrenar_ahora}}，如果已关闭的项目太少，系统会提示无法完成。

## 查看团队节奏

1. 打开[Burnup与速度](app:/sprint-charts)并选择 {{sprint_charts_page.proyecto}}。
2. {{sprintcharts.velocity_ultimos_sprints}} 显示团队在每个冲刺中完成多少工作。据此避免在下一个冲刺中承诺过多。
3. 选择一个冲刺查看其进展。如果 {{sprint_charts_page.scope_total_serie}} 线上升，说明工作在途中被追加了。

## 找出瓶颈

1. 打开[累计流](app:/cumulative-flow)，选择项目和 {{cumulative_flow.period}}。
2. 找到变宽的色带：那就是任务堆积的状态。如果是评审状态，说明评审人手不足。

如果显示 {{cumulative_flow.no_history}}，请点击 {{cumulative_flow.snapshot_today}}。每次快照会为图表增加一天。

## 处理警报

1. 打开[警报](app:/alerts)。先从 {{alerts.severity_critical}} 级别的开始。
2. 点击 {{alerts.view_source}} 前往项目或任务。
3. 排除原因后点击 {{alerts.resolve}}。如果只是不想再把它当作新警报，点击 {{alerts.mark_as_read}}。

### 创建自己的警报

1. 打开 {{alerts.tab_smart}} 选项卡。
2. 填写 {{smartalerts.nombre_de_la_regla}}，并选择 {{smartalerts.metrica}}、{{smartalerts.condicion}} 和 {{smartalerts.severidad}}。如果条件是超过某个数值，请在 {{smartalerts.umbral}} 中填写。
3. 点击 {{smartalerts.crear}}。{{smartalerts.evaluar_ahora}} 会立即检查该规则。

如果您还没有任何规则，{{smartalerts.cargar_por_defecto}} 会加入常用规则。运营类警报的限值，例如超额工时或预算，可在[设置](manual:admin-sistema)中修改。

要查看已处理的内容，请选择 {{alerts.resueltas}}。如果您的某个警报触发过于频繁，请点击 {{common.edit}} 并更改限值。指标和条件不能更改：如有需要，请另建一个。

## 展望未来

在[预测](app:/predictions)中：

- {{prediccion_bi.prevision_titulo}}：选择 {{prediccion_bi.metrica}} 和 {{prediccion_bi.periodos}}，然后点击 {{prediccion_bi.calcular}}。请留意 {{prediccion_bi.serie_minimo}} 与 {{prediccion_bi.serie_maximo}} 之间的距离：距离越大，预测越不确定。
- {{prediccion_bi.anomalias_titulo}}：查找异常值，例如某个月成本翻倍。
- {{prediccion_bi.abandono_titulo}}：选择一位客户，查看 {{prediccion_bi.factores}}。

## 项目的分析详情

页面显示 {{bi.current_margin}}、{{bi.revenues}} 和 {{bi.cost}}、每周工时以及每位成员的工时。选择一个人，可查看其趋势与团队平均水平的对比。{{bi.csv_members}}、{{bi.csv_trend}} 和 {{bi.dashboard_pdf}} 可把内容导出为文件。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{evm.sin_proyectos_activos_con_datos_suficientes}} | 为项目设置预算和日期，并登记工时 |
| {{sprintcharts.sin_datos_de_velocidad}} | 目前还没有已完成的冲刺 |
| {{riskscores.sin_datos_de_riesgo}} | 点击 {{risk_scores_page.recalcular_todo}} |
| {{alerts.no_alerts}} | 没有需要处理的事项 |
