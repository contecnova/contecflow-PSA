---
titulo: 连接其他工具
resumen: 邮件、签名、许可证、Microsoft 365、Git、Jira、单点登录、Webhook、编程智能体和数据导入。
---
## 开始之前

| 部分 | 谁可以操作 |
|---|---|
| Git、Jira、开发者门户和数据导入 | 管理层和项目经理 |
| 编程智能体 | 每个人创建自己的密钥；由管理层开启 |
| 其他所有内容 | 管理层 |

请准备好对方服务提供给您的用户名或密钥。密钥会加密保存且不会再次显示：如需更换，直接输入新的覆盖即可。

## {{ajustes.s_integrations}}：邮件与外部服务

示例：让通知从贵公司的邮箱发出。

1. 打开[{{ajustes.s_integrations}}](app:/settings/integrations)并找到邮件分组。
2. 填写服务器、用户名和密码。点击 {{common.save}}。
3. 点击 {{settingsadvanced.probar_conexion}}。

会显示 {{settingsadvanced.conexion_ok}}。如果某家公司没有自己的值，则使用平台的值。

## {{ajustes.s_esign}}

1. 打开[{{ajustes.s_esign}}](app:/settings/esign)。
2. 填写 DocuSign 或 Adobe Sign 的信息并保存。
3. 在您的服务商后台，粘贴 {{settings.webhooks_de_sincronizacion_de_estado}} 中显示的地址。这样应用就能知道对方何时完成签名。

该服务商会变为 {{settings_sections.configurado}}。没有服务商时，签名需手动登记：见[电子签名](manual:firma-electronica)。

## {{ajustes.s_alm_fuentes}}：了解使用了哪些许可证

1. 打开[{{ajustes.s_alm_fuentes}}](app:/settings/alm-fuentes)，在某个数据源上点击 {{alm_uso.configurar}}。
2. 填写 {{alm_uso.credenciales}} 并保存。
3. 点击 {{alm_uso.probar}}，然后点击 {{alm_uso.activar}}。
4. 点击 {{alm_uso.sincronizar}}。
5. 在 {{alm_uso.productos_titulo}} 中，说明每个产品对应哪个许可证。对您不关心的，选择 {{alm_uso.no_controlar}}。

实际使用情况显示在[许可证和资产](manual:activos-y-licencias)中。

## Microsoft 365

### {{ajustes.s_m365}}

把里程碑同步到日历，并向 Teams 发送通知。连接信息由安装应用的人填写；步骤见 {{pagina_m365.configuracion}}。

1. 打开[{{ajustes.s_m365}}](app:/settings/m365)。
2. 在 {{pagina_m365.calendario}} 中填写目标日历的邮箱，并点击 {{pagina_m365.push_milestones}}。
3. 在 {{pagina_m365.teams}} 中填写标题和消息，并点击 {{pagina_m365.enviar_a_teams}} 进行测试。

### {{ajustes.s_m365_informes}}

把 Microsoft 365 的使用数据导入报表。打开[{{ajustes.s_m365_informes}}](app:/settings/m365-informes)，填写 Microsoft 提供的三项信息，勾选 {{bio365.sincronizacion_habilitada}} 并点击 {{common.save}}。

## {{ajustes.s_git}}：在任务中查看代码

1. 打开[{{ajustes.s_git}}](app:/settings/git)。
2. 选择 {{git_integration.config_github_title}} 或 {{git_integration.config_gitlab_title}}，并复制地址和密钥。
3. 按页面上的步骤，把它们粘贴到您的代码仓库中。
4. 请团队把任务编号写在分支名称或标题中。

当 Diego 提交带有该编号的更改时，就能在任务中看到。

## {{ajustes.s_jira}}

1. 打开[{{ajustes.s_jira}}](app:/settings/jira)。
2. 填写 {{jira_integration.url_label}}、{{jira_integration.email_label}}、{{jira_integration.token_label}} 和 {{jira_integration.project_key_label}}。点击 {{jira_integration.save_button}}。
3. 点击 {{jira_integration.test_button}}。
4. 选择用于存放任务的项目，并点击 {{jira_integration.import_button_title}}。

它们会出现在 {{jira_integration.linked_section_title}} 中。{{jira_integration.export_button_title}} 则是反向操作。若要让 Jira 即时通知，由管理层点击 {{pagina_jira.generar_secreto_del_webhook}} 并把它粘贴到 Jira 中。

## {{ajustes.s_enterprise}}

位于[{{ajustes.s_enterprise}}](app:/settings/enterprise)，每项功能占一个选项卡。

### 使用公司账号登录（SSO）

1. 点击 {{pagina_ent.anadir_proveedor}} 并选择 {{pagina_ent.proveedor}}，例如 Microsoft。
2. 复制提供商给您的信息。
3. 在 {{enterprise.sso_dominios}} 中填写您的邮箱域名：不填的话，任何人都能登录。
4. 选择 {{enterprise.sso_rol_defecto}} 并勾选 {{enterprise.sso_activo}}。
5. 点击 {{pagina_ent.guardar_sso}}，然后点击 {{pagina_ent.verificar_config}}。

会显示 {{pagina_ent.configuracion_valida}}，登录页面上会出现该按钮。在关闭您自己的窗口之前，请先在另一个窗口中测试。

要按 Microsoft 组分配角色，请重新打开已保存的提供方。在 {{enterprise.sso_mapeo}} 中点击 {{enterprise.sso_mapeo_anadir}}，然后按名称选择组和角色。

> [!consejo] 组列表来自 Microsoft。如果看到的是提示信息，请让负责 Microsoft 的人员为该应用授予“GroupMember.Read.All”权限。在此期间可以粘贴组的“对象 ID”。

### {{pagina_ent.rgpd}}：有人要求获取其数据

1. 点击 {{enterprise.nueva_solicitud}}，选择 {{pagina_ent.tipo}} 和对应人员。
2. 由管理层的另一位同事审核并点击 {{pagina_ent.procesar}}。创建请求的人不能批准它。
3. 如果对方要求副本，点击 {{pagina_ent.rgpd_descargar}} 并发送给对方。

您有 30 天时间答复。

> [!ojo] 删除某个人的数据无法撤销。

### 其他选项卡

| 选项卡 | 用途 |
|---|---|
| {{pagina_ent.webhooks}} | 让其他系统启动一个流程：点击 {{enterprise.nuevo_webhook}} 并复制其地址 |
| {{pagina_ent.email}} | 邮件模板以及已发送的内容 |
| {{pagina_ent.integraciones}} | 工作工具：{{pagina_ent.configurar}}、{{pagina_ent.probar}} 和 {{pagina_ent.sync}} |
| {{pagina_ent.mk_pestana}} | 会计、人力资源等：选择 {{pagina_ent.mk_sentido}} 和 {{pagina_ent.mk_frecuencia}} |
| {{pagina_ent.auditoria}} | 确认没有人改动过记录：{{enterprise.cadena_verificar}} |
| {{pagina_ent.api_keys}} | 给其他程序一个密钥：{{enterprise.nueva_api_key}}。请复制，它只显示一次。{{pagina_ent.revocar}} 会使其失效 |

### 更正已有的设置

- **您自己的邮件模板**可以编辑和删除；内置模板不可以。
- **Webhook 的地址**：如果您认为已被不该知道的人获得，请用 {{pagina_ent.rotar_direccion}} 更换。旧地址会立即失效。
- **提供给其他程序的密钥**可以设置 {{pagina_ent.limite_por_dia}} 和 {{pagina_ent.caduca_el}} 日期。
- **集成**可以直接编辑，无需重新输入密钥：留空则保留原有密钥。
- **Webhook 的流程**在{{pagina_ent.webhooks}}中它的卡片上编辑，点击“编辑流程”铅笔。可以修改名称、描述和{{pagina_ent.flujo_estado}}。下方的{{pagina_ent.flujo_reintentos_por_paso}}中，每个步骤都有自己的{{pagina_ent.flujo_reintentos}}、{{pagina_ent.flujo_espera}}和{{pagina_ent.flujo_modo_espera}}：始终相同、线性或指数。点击{{common.save}}。
- **全部自动化流程**列在 Webhook 下方的{{pagina_ent.flujos_titulo}}中，包括没有任何 Webhook 触发的流程（{{pagina_ent.flujos_sin_webhook}}）。每一行显示状态、步骤数、触发它的 Webhook 和{{pagina_ent.flujos_col_ultima}}。通过行上的按钮可以编辑流程、用{{pagina_ent.flujos_ejecutar_boton}}启动它、查看执行记录或删除它；执行和删除都需要确认，并记入审计日志。

## {{ajustes.s_webhook_log}}：查看通知是否送达

打开[{{ajustes.s_webhook_log}}](app:/settings/webhook-log)并选择 {{webhook_log_page.solo_fallidas}}。打开某一行，可以看到发送了什么以及对方系统的回复。如果某个因多次失败而停用，请修复后点击 {{webhook_log_page.reactivar}}。

### 创建发往其他系统的通知

1. 点击 {{webhook_log_page.nuevo_webhook}}，填写名称，并粘贴对方系统提供的地址。
2. 选择对方需要的 {{webhook_log_page.eventos}} 并保存。
3. 点击 {{webhook_log_page.probar}}。如果能送达，就表示可以使用了。

您可以随时编辑、暂停或删除。

## {{ajustes.s_developer}}：注册您的应用

1. 打开[{{ajustes.s_developer}}](app:/settings/developer)并点击 {{developer.new_app_btn}}。
2. 填写名称和回调地址，并只勾选它需要的权限。
3. 点击 {{developer.create_btn}} 并复制密钥。

如果丢失了，点击 {{developer.credentials_btn}} 和 {{developer.rotate_secret_btn}}：旧密钥会立即失效。

## {{ajustes.s_mcp}}：在您的编辑器中工作

让 OpenCode 或 Claude Code 以与您相同的权限读取和更新您的任务。

1. 管理层打开[{{ajustes.s_mcp}}](app:/settings/mcp)，勾选 {{mcp.servidor_encendido}} 并点击 {{mcp.guardar}}。关闭 {{mcp.modo_escritura}} 时，只能读取。
2. Diego 在 {{mcp.credenciales_titulo}} 中填写名称，选择 {{mcp.alcance_read}} 和有效天数。
3. 点击 {{mcp.generar}} 并复制密钥。
4. 按照 {{mcp.conectar_titulo}} 中的步骤操作。

## {{ajustes.s_ticket_a_pr}}：让人工智能提出修复方案

智能体读取客户的代码，提出计划，如果有人批准，就准备好更改。它绝不会自行发布。

1. 打开[{{ajustes.s_ticket_a_pr}}](app:/settings/ticket-a-pr)并勾选 {{ticket_pr.modulo_encendido}}。
2. 在 {{ticket_pr.motor_titulo}} 中选择引擎和 {{ticket_pr.proveedor_ia}}。
3. 在 {{ticket_pr.credenciales_titulo}} 中填写 GitHub 或 GitLab 的访问信息。
4. 在 {{ticket_pr.repos_titulo}} 中选择项目和代码仓库。点击 {{ticket_pr.anadir_repo}}。
5. 在 {{ticket_pr.seguridad_titulo}} 中，保持勾选 {{ticket_pr.plan_otra_persona}}。保存。
6. 在 {{ticket_pr.prueba_titulo}} 中点击 {{ticket_pr.probar}}。所有项都应通过。

每个项目的花费在 {{ticket_pr.costes_titulo}} 中。

已添加的仓库可以在列表中编辑；无需为了修改某项信息而将其移除。

## {{ajustes.s_import}}：导入您的数据

在这里可以从 Excel 集中导入您能手工创建的内容：客户和联系人、人员、项目和任务、资产清单中的项目、工时和费用。

1. 打开[{{ajustes.s_import}}](app:/settings/import)。在 {{importar.lanzador_titulo}} 中，在要导入内容所在的行点击 {{importar.boton}}。
2. 点击 {{importar.descargar_plantilla}}，在不更改列标题的前提下填写，然后通过 {{importar.elegir_fichero}} 上传。
3. 点击 {{importar.revisar}}。此时还没有保存任何内容：每一行显示为 {{importar.estado_nueva}}、{{importar.estado_repetida}} 或 {{importar.estado_error}}。
4. 没有错误时，点击导入按钮。

请从人员和项目开始：任务、工时和费用依赖它们。详细步骤见[从 Excel 导入](manual:importar-desde-excel)。

![从文件导入数据](captura:admin-integraciones-importar)

在 {{importar.historial}} 中打开一次导入，可以查看创建了什么以及出错的行为何失败。旧的 CSV 导入已不再提供。

## {{ajustes.s_bi_incrustacion}}

用于在其他工具中显示指标，例如 Teams 标签页、SharePoint 或内部网。在设置中打开{{ajustes.s_bi_incrustacion}}。由管理指标的人员操作。

1. 如果希望在应用内部也能使用，勾选{{dataplatform.incr_propia}}。
2. 在{{dataplatform.incr_sitios}}中，填写可以嵌入它们的站点地址。这些会叠加到安装本身已允许的站点上。
3. 在{{dataplatform.incr_origenes}}中，填写使用 JavaScript SDK 加载指标的页面。
4. 如果希望人们用其他身份提供商的账号登录，打开{{dataplatform.incr_sso}}。点击{{dataplatform.incr_anadir_emisor}}，填写与该提供商约定的{{dataplatform.incr_emisor}}、{{dataplatform.incr_firma}}和{{dataplatform.incr_secreto}}。
5. 点击{{common.save}}。

密钥不会再次显示：回来时会显示{{dataplatform.incr_secreto_puesto}}。如果该栏留空，则保留已保存的密钥。新的签发方必须填写密钥。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{settingsadvanced.conexion_fallo}} | 重新复制密钥，不要带空格。检查它在对方服务中是否已过期 |
| {{pagina_ent.configuracion_incompleta}} | 缺少提供商的某项信息：窗口中会说明是哪一项 |
| {{importar.corrige_y_vuelve}} | 在您的 Excel 中更正所指出的行，然后重新上传 |
| 代码更改没有出现在任务中 | 任务编号不在分支名称或标题中 |
| Microsoft 365 中显示 {{pagina_m365.no_configurado}} | 请负责服务器的人按照 {{m365.guia_de_configuracion}} 操作 |
