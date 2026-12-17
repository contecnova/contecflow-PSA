---
titulo: 数据平台与数据治理
resumen: 从其他工具导入数据，控制谁能查询，并处理数据保护请求。
---
## 开始之前

这两个页面仅限公司管理员使用。

- [数据平台](app:/data-platform)：数据从哪里来。
- [数据治理](app:/data-governance)：谁在使用数据，以及如何保护数据。

## 连接一个工具

你们的商机存放在另一个软件里，希望在报表中看到它们。

1. 打开[数据平台](app:/data-platform)，在 {{etl.titulo}} 中找到该工具。
2. 点击 {{etl.configurar}}。
3. 在 {{etl.entidad}} 中选择您需要的数据并填写各字段。密码和密钥会加密保存，之后不会再显示。
4. 点击 {{common.save}}，然后点击 {{etl.probar}}。返回结果会告诉您是否连接成功，以及将获取多少条记录。
5. 点击 {{etl.activar}}，然后点击 {{etl.sincronizar}}。

卡片上会显示 {{etl.ultimo_sync}} 和 {{etl.registros}}。通过 {{etl.ver_registro}} 可以查看每次加载及其失败情况。

![数据连接器](captura:plataforma-de-datos-conectores)

### 如果您的工具不在列表中

点击 {{etl.nueva_fuente}}。需要对方软件通过互联网提供其数据，并由其技术负责人把地址和密钥交给您。新的数据源默认处于关闭状态：测试成功后再启用。

## 保存数据快照

用于了解两次加载之间发生了哪些变化。

1. 在 {{dataplatform.linaje}} 中选择 {{dataplatform.dataset}}。
2. 点击 {{dataplatform.crear_version}}。
3. 再次加载后，保存第二个版本并点击 {{dataplatform.diff_ultimos_2}}。

系统会告诉您新增了多少行、删除了多少行。

在版本列表中点击某个日期，可以查看当天的数据情况。

## 查看 Microsoft 365 的使用情况

在 {{bio365.titulo}} 中有 {{bio365.tab_informes}} 和 {{bio365.tab_adopcion}}：多少人在使用各个程序，以及每个产品有多少许可证。点击 {{bio365.sincronizar}} 更新数据。连接在[设置](app:/settings/m365-informes)中配置。

{{dataplatform.activar_streaming}} 会在您保持页面打开期间显示实时数据。

## 了解谁查询了什么

1. 打开[数据治理](app:/data-governance)。
2. 在 {{datagovernance.auditoria_de_accesos}} 中查看最近的访问。选择某个人，即可只看其访问记录。

如需更完整的记录，包括姓名、日期和筛选条件，请使用[公司审计](app:/settings/grc)。

## 把数据标记为敏感

1. 在 {{datagovernance.clasificacion_de_campos}} 中填写 {{datagovernance.dataset_id}} 和字段，例如人员的邮箱。
2. 选择 {{datagovernance.nivel_de_sensibilidad}}。
3. 点击 {{datagovernance.clasificar}}。

它会连同级别一起出现在列表中。在 {{datagovernance.linaje_de_datos}} 中，您可以记录某张表的数据来自哪张表：这有助于了解如果修改前者，哪些内容会受影响。

级别可以在同一列表中更改。已保存的视图可以打开，并用 {{datagovernance.renombrar}} 改名。如果开启 {{datagovernance.compartir_con_todos}}，其他人也能看到书签。

## 处理数据保护请求

有人来信要求你们提供其数据，或删除其数据。法律规定的期限为 30 天。

1. 在 {{bigdpr.titulo}} 的 {{bigdpr.tab_solicitudes}} 选项卡中，选择 {{bigdpr.persona_interesada}}；如果对方没有账号，则填写其邮箱。
2. 选择对方的诉求并点击 {{bigdpr.nueva_solicitud}}。请求会连同截止日期一起记录下来。
3. 如果对方要求副本，点击 {{bigdpr.exportar}}，并通过安全方式发送给对方。
4. 如果对方要求删除，点击 {{bigdpr.borrar_pii}} 并确认。
5. 点击 {{bigdpr.resolver}}。

> [!ojo] 删除个人数据无法撤销。操作前，请确认提出请求的人确为本人，并确认不存在必须保留这些数据的法律义务。

在 {{bigdpr.tab_consentimiento}} 中记录每个人同意了什么、撤回了什么。{{bigdpr.tab_mascaras}} 会对不应完整查看某字段的人隐藏该字段。{{bigdpr.tab_estadisticas}} 统计待处理的请求和已逾期的请求。

处理完成时，请填写 {{bigdpr.como_se_resolvio}}：这是您已答复的证明。

## 确认一切正常

1. 在 {{datagovernance.resumen_de_gobernanza}} 中点击 {{datagovernance.ejecutar_checks}}。
2. 阅读 {{datagovernance.kpi_hallazgos}}。

这些检查的限值位于 {{bigovernance.titulo}} 的 {{bigovernance.reglas}} 选项卡：数据最多可以多少小时不更新，以及报表失败多少份后才发出提醒。

在 {{datagovernance.compartir_y_colaborar}} 中保存带名称的仪表板视图、给团队的评论和书签。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{etl.falta_paquete}} | 服务器缺少一个组件。请把这段文字转交给负责维护安装的人 |
| 连接器测试失败 | 阅读原因。几乎总是因为密钥过期或地址填错 |
| {{dataplatform.sin_conectores}} | 请先连接一个工具，再保存版本 |
| {{bio365.sin_datos}} | 点击 {{bio365.sincronizar}} |
| {{datagovernance.error_guardar}} | 检查字段是否为空，然后重试 |
