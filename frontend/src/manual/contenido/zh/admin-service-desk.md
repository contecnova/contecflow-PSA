---
titulo: 配置服务台
resumen: 可以申请什么、多长时间内必须响应、谁接收每张工单，以及应用会自动做什么。
---
## 开始之前

- 大部分设置由管理层修改。日历和流程设计器，项目经理也可以修改。
- 项目经理、团队负责人和人力资源可以创建快捷回复。标准变更模型由负责服务台的人维护。

要让服务台运转起来，需要依次完成四件事：日历、期限、处理组和目录。

## 第一步：期限的计时时间

周五下午的工单不应该在周六到期。

1. 打开[{{ajustes.s_sla_calendars}}](app:/settings/sla-calendars)并点击 {{slacalendars.nuevo_calendario}}。
2. 填写名称、时区、{{sla_calendars_page.inicio_jornada}} 和 {{sla_calendars_page.fin_jornada}}。
3. 勾选 {{slacalendars.dias_laborables}}，并保持开启 {{sla_calendars_page.cuenta_festivos_empresa}}。
4. 点击 {{sla_calendars_page.crear_calendario}}。在 {{sla_calendars_page.festivos}} 中添加缺少的节假日。

用 {{sla_calendars_page.verificar_fecha}} 进行检查：输入一个节假日，系统会显示 {{sla_calendars_page.no_laborable}}。

## 期限与分派

其余设置在[{{ajustes.s_sd}}](app:/settings/sd)中，按选项卡划分。

### 设定期限

1. 在 {{sd_cfg.cfg_tab_sla}} 中点击 {{sd_cfg.cfg_sla_new}}。
2. 为每种优先级填写响应和解决所需的小时数，并选择日历。
3. 勾选 {{service_desk.sla_default_policy}} 并点击 {{common.save}}。

新工单创建时就带有截止日期；已经打开的工单保留原有的日期。如果某位客户约定了不同的期限，请再创建一条策略并使用 {{sd_cfg.sla_assign}}。

![期限策略](captura:admin-service-desk-plazos)

### 创建处理组并分派

1. 在 {{sd_cfg.cfg_tab_groups}} 中点击 {{sd_cfg.cfg_group_new}}，并用 {{sd_cfg.cfg_add_member}} 添加成员。
2. 在 {{sd_cfg.cfg_tab_routing}} 中点击 {{service_desk.routing_new_title}}。
3. 设置条件，例如关键词“工资”，并设置操作 {{queueandrouting.act_assign_group}}：人力资源。
4. 点击 {{queueandrouting.crear_regla}}。下一张含该关键词的工单会直接进入该处理组。

### 搭建目录

1. 在 {{sd_cfg.cfg_tab_catalog}} 中创建一个类别，并在其中点击 {{sd_cfg.cfg_svc_new}}：“新笔记本电脑”。
2. 设置优先级和小时数。如果客户可以申请，请勾选 {{sd_cfg.svc_visible}}。
3. 如果需要有人授权，请勾选 {{service_desk.svc_requires_approval}} 并选择由谁授权。
4. 在 {{sd_cfg.ff_tasks}} 中写出各个步骤：采购、配置、交付。全部完成后，申请会自动关闭。

### 自动开通服务

让服务在被用于工单时自动完成一些操作。

1. 在{{sd_cfg.cfg_tab_catalog}}中，点击该服务所在行的{{sd_cfg.aprov_boton}}。
2. 打开{{sd_cfg.aprov_activo}}。勾选{{sd_cfg.aprov_avisar}}后，工单历史会留下记录。
3. 在{{sd_cfg.aprov_pasos}}中，于{{sd_cfg.aprov_nuevo_paso}}里选择类型并点击{{sd_cfg.aprov_anadir}}。这里可以填写三种类型：评论（{{sd_cfg.aprov_comentario}}）、状态变更（{{sd_cfg.aprov_estado}}）以及分配小组，小组按名称从列表中选择（{{sd_cfg.aprov_grupo}}）。
4. 步骤按列表顺序执行。垃圾桶可删除某一步。
5. 点击{{common.save}}。

来自外部系统的步骤不在这里编辑：它们按名称显示并原样保留，或被删除。它们的设置在对应的集成中。

如需对来自该服务的工单手动执行，打开工单详情并点击{{sd_cfg.aprov_ejecutar}}：执行前会列出将要运行的步骤，完成后会显示成功和失败的步骤数。

## 其他选项卡的内容

| 选项卡 | 用途 |
|---|---|
| {{sd_mercado.tab_sla_reglas}} | 按服务、类型或客户设置不同期限，以及每个处理组完成自己那部分的时间 |
| {{sd_mercado.tab_ciclos}} | 某类工单的自定义状态 |
| {{sd_mercado.tab_canales}} | 查看邮件、聊天或电话是否就绪 |
| {{sd_cfg.tab_escalation}} | 工单卡住时发出提醒或提高优先级 |
| {{sd_cfg.tab_notifications}} | 修改客户和技术人员收到的文字，每种语言单独设置 |
| {{sd_cfg.tab_mail}} | 把发给支持的邮件转为工单。{{sd_cfg.mail_test}} 会告诉您是否正常 |
| {{sd_cfg.tab_monitoring}} | 让你们服务器的警报自动创建故障 |
| {{sd_cfg.tab_oncall}} | 谁在值班，以及何时 |
| {{sd_cfg.tab_status_page}} | 公开页面，客户可在此查看一切是否正常 |
| {{sd_cfg.cfg_tab_templates}} | 已预先填好数据的工单 |
| {{sd_cfg.cfg_tab_canned}} | 回复时重复使用的文字 |
| {{service_desk.tab_announcements}} | 向技术人员和客户通知维护安排 |

每个选项卡单独保存，并适用于此后发生的事务。

在 {{sd_cfg.tab_status_page}} 中打开某项服务，可以说明故障的进展：选择 {{sd_cfg.sp_fase}}，填写内容，然后点击 {{sd_cfg.sp_publicar_novedad}}。已停用的模板可通过 {{sd_cfg.ver_inactivas}} 和 {{sd_cfg.reactivar}} 恢复。值班班次不能编辑：请删除后重新添加。

### 修改工单创建表单的字段

由管理服务台的人员操作。

1. 在创建工单的表单中，点击{{createticket.wizard_campos}}。
2. 顶部显示当前的字段。修改每个字段的标签，如果必须填写，就勾选{{createticket.campo_obligatorio}}。对于下拉列表，修改{{createticket.opciones_campo}}，用逗号分隔。垃圾桶可删除该字段。
3. 通过{{createticket.contexto_cmdb}}和{{createticket.contexto_cliente}}，选择创建工单时建议哪些数据。
4. 需要时填写{{createticket.motivo_cambio}}，然后点击{{common.save}}。

每次保存都会留下一个版本，可以在同一向导的下方恢复。字段的类型不能更改。

## 自动执行的内容

### {{ajustes.s_sd_workflows}}

用于串联多个步骤：通知、等待、请求审批。在[此处](app:/settings/sd-workflows)点击 {{ajustes.abrir}}，绘制流程并发布。在此之前它不会生效。

### {{ajustes.s_sd_agente}}

读取新工单并提出处理建议。需要[人工智能](manual:admin-ia-e-idiomas)。

1. 打开[{{ajustes.s_sd_agente}}](app:/settings/sd-agente)并将其开启。
2. 在几周内保持只提出建议的模式，观察它是否准确。
3. 之后再切换到自动执行模式，并将 {{sd_mercado.umbral_resolver}} 设得较高，例如 0.9。

在 {{sd_mercado.agente_titulo}} → {{sd_mercado.agente_playbooks}} 中点击剧本名称，可查看触发它的关键词和类别、它处理的最高优先级以及它的步骤。内置剧本只能查看；自定义剧本由服务台管理员编辑。

### {{ajustes.s_sd_autorresolucion}}

回答以前已经解决过的问题。在[此处](app:/settings/sd-autorresolucion)，您可以决定它需要多大把握才能自行回答、客户有多长时间可以表示没有帮助，以及多少小时后关闭。自行解决的置信度必须高于给出建议的置信度。

### {{ajustes.s_sd_voz}}

在[此处](app:/settings/sd-voz)填写电话的 {{sd.voice.greeting}}、{{sd.voice.dtmf_menu}}（“按 1 报告故障”），以及用于识别来电原因的词语。点击 {{voiceagent.guardar_configuracion}}：下一通电话就会使用它。

## {{ajustes.s_sd_cambios_estandar}}

无需每次都经过委员会审批的例行变更，例如更新证书。

1. 打开[{{ajustes.s_sd_cambios_estandar}}](app:/settings/sd-cambios-estandar)并点击 {{cambios_estandar.proponer}}。
2. 填写 {{cambios_estandar.procedimiento}}、如何回退，以及 {{cambios_estandar.riesgo_maximo}}。
3. 说明可应用于哪些团队或服务，并点击 {{cambios_estandar.guardar}}。
4. 由委员会通过 {{cambios_estandar.aprobar}} 批准。

此后，在创建变更时即可选用。如果您修改了步骤，需要重新批准。

## {{ajustes.s_cmdb_software}}

安全漏洞通告来自哪里，以及有多少天时间进行修复。

1. 打开[{{ajustes.s_cmdb_software}}](app:/settings/cmdb-software)，在 {{sw.cfg_fuentes}} 中启用一个来源。
2. 点击 {{sw.cfg_probar}}。
3. 在 {{sw.cfg_plazos}} 中为每种严重程度设置天数。在 {{sw.cfg_ticket_desde}} 中设置从哪一级起创建工单。
4. 点击 {{common.save}}。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 工单没有截止日期 | 没有默认策略：请勾选一条 |
| 工单进入了错误的处理组 | 规则按顺序匹配：把更具体的规则放在前面 |
| 没有任何邮件进入 | 点击 {{sd_cfg.mail_test}} 并查看 {{sd_cfg.mail_log}} |
| 代理不做任何操作 | 尚未开启，或没有人工智能提供商 |
| {{cambios_estandar.caducado}} | 复查该模型并重新批准 |
