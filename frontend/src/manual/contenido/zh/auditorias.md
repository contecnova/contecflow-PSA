---
titulo: 组织审核
resumen: 创建审核，审阅执行人发现的问题，纠正失误并关闭审核。还可以为周期性审核制定计划。
---
## 开始之前

| 您想要 | 谁可以 |
|---|---|
| 查看并执行分配给您的审核 | 所有内部人员 |
| 创建、计划、审阅和关闭 | 管理层、项目经理和团队负责人 |
| 设计表单 | 管理层和项目经理 |
| 登记区域、层级和规则 | 管理层 |

如果分配给您的是执行任务，请直接前往[现场执行审核](manual:auditar-en-campo)。

> [!importante] 任何人都不能审核自己的工作。执行审核的人不能关闭它，纠正失误的人不能自行宣布关闭，执行措施的人不能自己核实是否有效。

## 创建审核

Ana 想检查仓库的整洁情况，并把任务交给 Diego。

1. 打开[审核](app:/auditorias)并点击 {{aud.nueva}}。
2. 选择 {{aud.tipo}}。{{aud.plantilla}} 会自动带出；如果有更合适的，可以更换。
3. 填写 {{aud.titulo_col}}：“仓库整洁情况，12 月”。
4. 选择 {{aud.ambito}}（即区域）、{{aud.auditor}}（Diego）和 {{aud.auditado}}（负责该区域的人）。
5. 填写 {{aud.fecha_prevista}}，然后点击 {{aud.crear}}。

审核会连同编号一起出现，Diego 可在 {{aud.bandeja}} 中看到它。

![审核列表](captura:auditorias-lista)

如果日期、地点或人员有变化，请打开该审核并点击 {{common.edit}}。在开始之前都可以修改。

## 审阅并关闭

**由 Ana 操作**，在 Diego 提交之后。

1. 打开审核，阅读答案、照片和备注。
2. 点击 {{aud.revisar}}。每个不合格的答案都会建议生成一个发现项。
3. 保留应保留的发现项，调整其 {{aud.clasificacion}}，然后点击 {{aud.revisar}}。
4. 如果您看到了表单中没有问到的问题，点击 {{aud.hallazgo_nuevo}}。
5. 点击 {{aud.cerrar}}，选择 {{aud.conclusion}} 并填写 {{aud.resultado}}。

审核变为 {{aud.estado_cerrada}}。通过 {{aud.informe_pdf}} 可带走报告。存在未关闭的严重不符合项时，不能以 {{aud.conclusion_favorable}} 关闭。

## 纠正已发现的问题

1. 打开 {{aud.hallazgos_y_acciones}} 选项卡。
2. 在发现项上点击 {{aud.accion_nueva}}。
3. 查找原因：在 {{aud.metodo}} 中选择，例如五个为什么。
4. 填写 {{aud.plan}}，选择 {{aud.responsable}} 和 {{aud.fecha_limite}}，然后点击 {{aud.crear}}。对方会收到一项任务。
5. 完成后，点击 {{aud.marcar_hecha}}。
6. 另一个人核实是否有效，并点击 {{aud.verificar_eficaz}} 或 {{aud.verificar_no_eficaz}}。
7. 点击 {{aud.marcar_corregido}}，然后由另一个人点击 {{aud.cerrar_hallazgo}}。

通过 {{aud.destino}}，发现项可以转入某个项目的风险登记册，或保存为改进想法。

点击某个发现项或措施，可以查看其完整过程并进行更正。已关闭的发现项和已验证的措施不能再编辑：它们属于记录的一部分。

## 为周期性审核制定计划

1. 打开 {{aud.planificacion}} › {{aud.pl_planes}} 并点击 {{aud.pl_nuevo_plan}}。
2. 填写名称，选择 {{aud.tipo}}、{{aud.pl_ambitos}} 和 {{aud.pl_auditores}}。
3. 选择 {{aud.pl_frecuencia}}，并点击 {{aud.pl_ver_fechas}} 进行核对。
4. 点击 {{aud.pl_guardar}}。{{aud.pl_generar}} 会立即创建首批审核，无需等到明天。

在 {{aud.pl_calendario}} 中可按月或按周查看，并通过 {{aud.pl_reprogramar}} 更改日期。{{aud.pl_cumplimiento}} 显示有多少审核按时完成。如需把一年的计划汇总，请先在 {{aud.pl_programas}} 中创建一个方案：处于草稿状态时不会生成任何内容。

## 设计表单

1. 在[审核表单](app:/auditorias/formularios)中点击 {{frm.nueva}}，填写键和名称并创建。最快的办法是打开一个相近的表单并点击 {{frm.duplicar}}。
2. 打开草稿。点击 {{frm.anadir_seccion}} 和 {{frm.anadir_pregunta}}。
3. 对每个问题，决定是否 {{frm.obligatoria}}、是否 {{frm.critica}}（不合格时，即使得分很高结果也为红色），以及要求提供哪些 {{frm.evidencia}}。
4. 在 {{frm.vista_previa}} 中查看效果，然后点击 {{frm.guardar}}。
5. 点击 {{frm.publicar}}。此后该版本不能再更改：要修正，请创建 {{frm.version_nueva}}。

{{frm.desde_norma}} 会为标准中的每项控制生成一个问题。在 {{frm.bancos}} 中保存问题以便重复使用。

## 准备区域和规则

**由管理层操作**，只需做一次。

- {{aud.amb_titulo}}：为每个办公地点、工厂或产线点击 {{aud.amb_nuevo}}。然后点击 {{aud.amb_imprimir_qr}}，把标签贴在现场：执行审核的人以此证明自己到过现场。
- {{aud.lpa}}：按管理层级进行的简短审核。每个层级规定由谁审核、多久一次，以及不执行时通知谁。
- {{aud.escalado}}：通过 {{aud.esc_nueva_regla}} 决定通知谁，以及多少小时之后通知。在 {{aud.reglas_empresa}} 中设定核实措施前需要等待的天数，以及是否必须签名。

## 审核供应商和客户

在 {{aud.ext_pestana}} 中，{{aud.ext_asignar}} 可一次向多家公司发送表单；对方在其门户中作答，您像处理其他审核一样进行审阅。如果有不符之处，{{aud.in_situ}} 会创建访问任务。管理层可通过 {{aud.ext_conceder}} 向外部审核员开放访问权限：链接会过期，也可通过 {{aud.ext_revocar}} 中止。

## 查看整体进展

{{aud.panel}} 选项卡汇总平均得分、逾期项、未关闭的发现项以及重复出现的失误。请先看 {{aud.nc_repetidas}}：如果某个问题再次出现，说明原因没有被解决。

统计数字可以点击，会打开对应内容的列表。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 没有 {{aud.cerrar}} | 该审核是您自己执行的，或者还需要先审阅 |
| {{aud.falta_firma_auditado}} | 请该人员在详情页中签名 |
| 无法核实措施 | 查看措施旁显示的日期：需要等待几天 |
| {{frm.guarda_antes}} | 点击 {{frm.guardar}} 后再次发布 |
| 计划不生成审核 | 确认计划已启用，且其方案不再是草稿 |
