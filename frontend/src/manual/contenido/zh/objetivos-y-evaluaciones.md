---
titulo: 组织结构图、目标与评估
resumen: 谁向谁汇报，团队想要达成什么，以及如何评估每个人的工作。
---
## 开始之前

组织结构图和目标可由管理层、项目经理和人力资源打开。评估对全体员工开放：每个人只看到自己的。进入之后，权限并不相同：

| 任务 | 谁可以做 |
|---|---|
| 更改某人的职位或负责人 | 管理层 |
| 创建和编辑目标 | 管理层、项目经理和人力资源 |
| 创建评估周期和 360° 评估活动 | 管理层和人力资源 |
| 填写评估 | 被分配到该评估的人 |

## 了解谁审批谁

1. 打开[{{nav.org_chart}}](app:/org-chart)。{{pagina_orgc.arbol_jerarquico}} 显示每个人向谁汇报。
2. 打开 {{pagina_orgc.cadenas_de_aprobacion}}，找到 Luis Vega。

您会看到他的 {{pagina_orgc.aprobador_directo}}，以及如果对方未及时回复，申请会转给谁。适用于费用、缺勤和工时表。

### 更改负责人

1. 以管理层身份，点击该人员旁边的 {{pagina_orgc.editar}}。
2. 修改 {{pagina_orgc.reporta_a_aprobador_directo}}，必要时修改职位或部门。
3. 点击 {{orgchart.guardar_posicion}}。该人员会被安排到新负责人名下。

## 设定目标并衡量

目标说明想要达成什么；关键结果（KR）说明如何判断已经达成。

1. 打开[{{nav.okrs}}](app:/okrs)，点击 {{okrs.new_objective}}。
2. 填写 {{okrs.titulo}}：“让客户续约”。选择 {{pagina_okr.responsable}}、{{okrs.periodo}} 和年份。
3. 点击 {{pagina_okr.crear_objetivo}}。
4. 在该目标中，点击 {{okrs.add_kr}}。描述结果，选择 {{pagina_okr.tipo}}，填写 {{pagina_okr.meta}}，然后再次点击 {{okrs.add_kr}}。

![带有关键结果的目标](captura:objetivos-y-evaluaciones-okr)

### 记录进展

1. 在关键结果上，点击 {{pagina_okr.actualizar}}。
2. 填写今天的数值，并写一条说明有什么变化。
3. 点击 {{pagina_okr.guardar}}。目标的进度会自动重新计算。

只有该关键结果或目标的负责人、管理层和项目经理可以操作。

如果目标值设置有误，请点击 {{pagina_okr.editar_kr}} 进行更正：无需删除该结果。

## 填写分配给您的评估

1. 打开[{{nav.performance_reviews}}](app:/performance-reviews)，进入 {{pagina_perf.mis_evaluaciones}} 选项卡。
2. 在该人员的卡片上点击 {{performancereviews.rellenar_evaluacion}}。
3. 作答。如果没有答完，点击 {{pagina_perf.guardar_borrador}}，改天继续。
4. 所有必答题都回答后，点击 {{performancereviews.enviar_evaluacion}}。该卡片会从您的待办中消失。

## 查看您的评估结果

1. 打开[{{nav.performance_reviews}}](app:/performance-reviews)，进入 {{pagina_perf.ciclos}} 选项卡。
2. 展开该周期。您会看到负责人的评分和您自己的评分。
3. 同事和下属的评价是匿名的：打开该周期的 360° 评估活动，查看汇总后的结果。

在 {{pagina_perf.mis_evaluaciones}} 中，{{performancereviews.ver_evolucion}} 会对比您在不同周期的结果。

## 组织评估周期

**由人力资源操作。**

1. 在 {{pagina_perf.ciclos}} 中，点击 {{performancereviews.nuevo_ciclo}}。
2. 填写名称和日期，并选择问题模板：默认模板、其他周期的模板，或空白模板。
3. 点击 {{pagina_perf.crear_ciclo}}，并展开它检查问题。现在正是时候：激活之后就不能再修改了。
4. 点击 {{pagina_perf.activar}}。
5. 点击 {{pagina_perf.asignar}}，选择被评估人、类型（自评、同级、上级或下级），以及评估人。
6. 全部提交后，点击 {{pagina_perf.cerrar_ciclo}}。

![评估周期](captura:objetivos-y-evaluaciones-ciclos)

> [!importante] 关闭周期后，未提交的内容就不能再填写了。关闭之前，请先在 {{pagina_perf.panel_hr}} 中使用 {{pagina_perf.disparar_recordatorios_ahora}}。

### 多人意见（360°）

1. 展开一个进行中的周期，点击 {{performancereviews.nueva_campana}}。
2. 选择人员，并勾选由谁来评价：本人、其负责人、同事和下属。
3. 点击 {{performancereviews.crear_campana_360}}。每个人都会收到自己的评估。

如果某一组的回复数少于 {{performancereviews.umbral_de_anonimizacion}}，则不显示其评论，以免有人被认出。

使用 {{pagina_perf.editar_ciclo}} 可以修改名称和日期。360° 评估通过 {{pagina_perf.cerrar_campana}} 结束：此后不再接受新的答复。

## 制定您的发展计划

1. 在 {{pagina_perf.mi_plan}} 中，点击 {{performancereviews.nuevo_plan}}。
2. 填写标题、{{pagina_perf.fecha_objetivo}} 和最初的几项目标，然后点击 {{pagina_perf.crear_plan}}。
3. 有进展时打开该计划，并更改每项目标的状态。

如果您的计划有变化，请点击 {{pagina_perf.editar_plan}}。每个目标的文字也可以更正。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 看不到创建或关闭周期的按钮 | 只有管理层和人力资源可以使用 |
| {{orgchart.sin_aprobador_configurado}} | 该人员没有负责人：其申请会一直等待。请管理层为其指定 |
| 无法为某个类型选择评估人 | 组织结构图中缺少其负责人、团队或下属 |
| 无法保存某个 KR 的进展 | 您不是该 KR 的负责人：请联系卡片上显示的人 |
