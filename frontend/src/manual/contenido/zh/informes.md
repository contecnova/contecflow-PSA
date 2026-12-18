---
titulo: 生成报表并导出数据
resumen: 制作图表并保存、通过邮件接收、用官方数字搭建报表，或把数据下载到 Excel。
---
## 开始之前

共有三个页面，请根据需要选择：

| 您需要 | 页面 | 谁能看到 |
|---|---|---|
| 快速出一张图，保存或通过邮件接收 | [报告](app:/reports) | 所有内部人员 |
| 包含多个区块、使用公司官方数字的报表 | [报表生成器](app:/informes) | 所有内部人员；创建和修改仅限管理层和项目经理 |
| 把数据放进电子表格 | [数据导出](app:/exports) | 管理层、项目经理和人力资源 |

如果想用自己的话提问，请前往[向数据提问](manual:preguntar-y-metricas)。

## 制作图表并保存

Ana 想查看某个项目每个月的工时。

1. 打开[报告](app:/reports)。{{reportes_ui.modo_explorador}} 选项卡已默认选中。
2. 在 {{reports.metrica}} 中选择按月统计工时的那一项。
3. 选择 {{reportes_ui.proyecto}}。如需进一步缩小范围，也可以选择 {{reportes_ui.persona_icono}} 或 {{reportes_ui.departamento}}。
4. 选择期间。选择 {{periodo.custom}} 后，自行填写日期并点击 {{periodo.aplicar}}。
5. 点击您喜欢的图表类型图标。更改会立即显示。
6. 在 {{reports.report_name}} 中输入名称，然后点击 {{reportes_ui.guardar}}。

报表会连同当时的期间和筛选条件一起保存在 {{reportes_ui.modo_guardados}} 选项卡中。如需修改，点击 {{reportes_ui.editar}}：报表会按您保存时的样子打开，保存后即更新。已保存的报表属于您个人，其他人看不到。要带走图表，点击“PNG”；要带走数据，点击“CSV”。

![一份工时报表，含指标和筛选条件](captura:informes-explorador)

> [!consejo] 如果不知从何入手，{{reportes_ui.modo_plantillas}} 选项卡里有现成的图表：找到您需要的并点击即可。

## 通过邮件接收报表

管理层、项目经理、团队负责人和人力资源可以这样做。

1. 打开 {{reportes_ui.modo_programados}} 选项卡，点击 {{reportes_ui.nuevo_informe}}。
2. 填写 {{reportes_ui.nombre_req}}，选择 {{reports.metrica_2}} 和 {{reportes_ui.frecuencia}}。
3. 在 {{reports.destinatarios_emails_separados_por_coma}} 中填写邮箱地址。
4. 如果还想要 PDF，请勾选 {{reports.adjuntar_pdf_del_informe_al_email}}。
5. 点击 {{reportes_ui.programar}}。

报表会连同下次发送时间出现在列表中。{{reportes_ui.enviar_ahora}} 会立即发送，{{reportes_ui.pausar}} 会暂停发送但不删除。

要更改日期、{{reportes_ui.hora_de_envio}} 或邮箱地址，请在该报告上点击 {{common.edit}}。如果显示 {{reportes_ui.ultimo_envio_fallo}}，下方会说明原因。

如果定时报告是指标报告，点击{{common.edit}}后还会出现{{reportes_ui.entrega_titulo}}：

- 在{{reportes_ui.entrega_canales}}中勾选发送到哪里：电子邮件、Slack 或 Teams。至少需要选一个。
- 选择{{reportes_ui.entrega_formato}}。
- 使用 Slack 或 Teams 时，粘贴该工具提供的 Webhook 地址。保存后会显示{{reportes_ui.entrega_webhook_puesto}}：不会再次显示。如果该栏留空，则保留已保存的地址。
- 勾选{{reportes_ui.entrega_solo_si_cambia}}，以免重复发送与上一份相同的报告。

## 搭建包含多个数字的报表

[报表生成器](app:/informes)使用公司的指标，每个区块对应一个指标。

1. 点击 {{constructorinformes.nuevo}}。
2. 填写 {{constructorinformes.nombre}}，选择 {{constructorinformes.categoria}} 和 {{constructorinformes.grafico}}。
3. 如果会有更多人使用，请打开 {{constructorinformes.publico}}。关闭时只有您自己能看到。
4. 在第一个区块中选择 {{constructorinformes.metrica}}、{{constructorinformes.periodo}}，如果想看变化趋势，再选择 {{constructorinformes.grano}}。
5. 要加入另一个数字，点击 {{constructorinformes.anadir_bloque}}。箭头可调整顺序。
6. 点击 {{constructorinformes.guardar}}，然后点击 {{constructorinformes.ejecutar}}。

每个区块都会显示图表、表格和 {{analitica.origen_del_dato}}。通过 {{constructorinformes.exportar_pdf}}、{{constructorinformes.exportar_xlsx}} 或 {{constructorinformes.exportar_csv}} 即可带走。

### 修改内置报表

来源为 {{constructorinformes.origen_sistema}} 的报表不能直接改动。打开它并点击 {{constructorinformes.personalizar}}：贵公司将改用修改后的版本。点击 {{constructorinformes.restaurar}} 即可回到原版。

每个区块都可以设置自己的筛选条件，例如某个客户或某个项目，按名称选择。

## 把数据下载到 Excel

1. 打开[数据导出](app:/exports)。
2. 在 {{pagina_exps.exportar_imputaciones}} 中选择期间和 {{exports.format}}。
3. 点击该部分的下载按钮。

文件会保存到您的下载文件夹。管理层和人力资源可获取所有人员的工时，并可勾选 {{pagina_exps.incluir_costes_confidencial}}；项目经理只能获取自己项目的工时。下方的说明会告诉您属于哪种情况。

在 {{pagina_exps.exportar_proyectos}} 中会得到项目列表及其进度和预算。如果公司已设置[集成](manual:admin-integraciones)，{{exports.sincronizar_con_jira}} 会把 Jira 中的问题导入某个项目。

> [!importante] 包含成本或人员姓名的文件属于机密信息。请保存在合适的位置，不再需要时及时删除。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{reports.sin_datos_disponibles}} | 扩大期间或去掉筛选条件 |
| {{reportes_ui.elige_grafico}} | 您在表格视图下点击了“PNG”：请选择一种图表，或使用“CSV” |
| {{reports.plantilla_no_disponible}} | 该数字目前无法计算。请选择其他数字，或通知管理员 |
| 在已保存的报表上点击 {{reportes_ui.editar}} 后，出现的期间或筛选条件不同 | 只会恢复指标和图表类型。再次保存前，请重新选择其余内容 |
| 定时邮件没有收到 | 尚未配置邮件发送：请通知应用管理员 |
| {{constructorinformes.bloque_error}} | 查看区块中的原因。其他区块仍然有效 |
| 看不到 {{reportes_ui.modo_programados}} 选项卡 | 您的角色不能设置定时发送：请向您的负责人申请 |
