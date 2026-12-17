---
titulo: 管理客户门户
resumen: 准备测试，回复客户的请求，向他们发送通知，并为他们提供培训。
---
## 开始之前

门户是客户跟踪项目、提出请求和提交工单的网站。这里是您的团队负责的部分：

| 页面 | 用途 | 谁可以打开 |
|---|---|---|
| [{{nav.client_portal}}](app:/client-portal) | 每个项目的内容：联系人、测试、请求和文档 | 管理层和项目经理 |
| [{{nav.portal_autoservicio}}](app:/portal-autoservicio) | 请求、预约和评论 | 管理层、项目经理、团队负责人和人力资源 |
| [{{nav.portal_alertas}}](app:/portal-alertas) | 一次向多个客户发送通知 | 管理层、项目经理和团队负责人 |
| [{{nav.formacion_portal}}](app:/formacion-portal) | 面向客户的课程 | 管理层和人力资源 |

每个人的访问权限在客户档案中授予：[客户](manual:clientes)。

## 为客户准备测试

示例：Acme Industries 需要确认第一次交付合格。

1. 打开[{{nav.client_portal}}](app:/client-portal)，选择项目。
2. 在 {{client_portal.tab_uat}} 中，点击 {{client_portal.uat_new_session}}。
3. 填写标题、测试环境的网址和 {{client_portal.uat_label_deadline}}。
4. 每项检查点击一次 {{client_portal.uat_add_test_case}}：需要做什么，以及应当发生什么。请写给不了解该项目的人看。
5. 点击 {{client_portal.uat_create_session}}。客户在其门户中即可看到。

结果会显示在同一个会话中。如果客户发现了问题，问题解决后请更改该问题的状态。

如果填写有误，请点击 {{common.edit}}。在客户签署之前都可以修改；签署后它就是约定内容的证明，如需重新测试请另建一个。

## 回复请求

1. 在 {{client_portal.tab_requests}} 中，找到该请求并点击 {{client_portal.fr_respond}}。
2. 说明您的答复，并填写工时、成本和周数。
3. 在 {{client_portal.fr_label_status}} 中，如果给出报价，选择 {{client_portal.fr_status_estimated}}；如果无法实现，选择 {{client_portal.fr_status_rejected}}。
4. 点击 {{client_portal.fr_send_response}}。客户会在其门户中批准或拒绝。
5. 如果客户批准，点击 {{client_portal.fr_start_dev}}，完成后点击 {{client_portal.fr_completed}}。

### 共享文档

在 {{client_portal.tab_documents}} 中，点击 {{client_portal.docs_add}}，填写标题和文件链接，然后点击 {{client_portal.docs_share}}。如果需要客户签署，请勾选 {{client_portal.docs_requires_signature}}。

点击某个请求可以阅读全文。在客户作出决定之前，您可以使用 {{portaleq.corregir_respuesta}}。已共享的文档使用 {{common.edit}} 修改，使用 {{portaleq.doc_retirar}} 停止显示；已签署的文档不能改动。

## 处理请求和预约

1. 打开[{{nav.portal_autoservicio}}](app:/portal-autoservicio)。在 {{portalServicio.pestana_peticiones}} 中是客户自行提出的内容：增减用户、增加工时、办理事项。
2. 打开一条，在 {{portalServicio.resolver_como}} 中选择结果，写一条说明，然后点击 {{portalServicio.resolver}}。标记为完成后，会自动执行。
3. 在 {{portalServicio.pestana_agenda}} 中，对您能出席的预约点击 {{portalServicio.confirmar}}。会议会创建到您的日程中，并通知客户。
4. 在 {{portalServicio.pestana_comentarios}} 中，回答关于文档的疑问。

![客户的请求](captura:gestionar-el-portal-peticiones)

## 通知客户

适用于影响多人的情况：紧急补丁、计划中的停机。

1. 在[{{nav.portal_alertas}}](app:/portal-alertas)中，点击 {{portalServicio.nueva_alerta}}。
2. 选择类型和严重程度，填写内容和 {{portalServicio.pasos}}，每行一条。
3. 选择 {{portalServicio.destino}}，然后点击 {{portalServicio.guardar}}。
4. 打开该警报，点击 {{portalServicio.traducir}}，检查各语言版本，然后点击 {{portalServicio.enviar_revision}}。
5. 由未撰写该警报的管理层人员点击 {{portalServicio.aprobar}}。
6. 点击 {{portalServicio.publicar}}。客户会收到。

在 {{portalServicio.seguimiento}} 中可以看到谁已阅读。使用 {{portalServicio.reenviar_sin_leer}}，只提醒尚未阅读的人。

![发送给客户的警报](captura:gestionar-el-portal-alertas)

## 提供培训

1. 在[{{nav.formacion_portal}}](app:/formacion-portal)中，点击 {{portalServicio.nuevo_contenido}}，填写标题、类型和链接，然后保存。如果是文件，之后打开它并点击 {{portalServicio.subir_fichero}}。
2. 由另一个人打开该内容并点击 {{portalServicio.aprobar}}；然后点击 {{portalServicio.publicar}}。
3. 在 {{portalServicio.pestana_asignaciones}} 中，点击 {{portalServicio.nueva_asignacion}}，选择课程和对象。如果是 {{portalServicio.obligatoria}}，请设置期限。

要延长或缩短必修课程的期限，请点击 {{portalServicio.cambiar_plazo}}。对尚未完成的人员也会生效，但不影响已完成的人员。天数从分配给该人员之日起计算。

## 向没有账户的人展示项目

适用于只想了解进展的人，例如客户的管理层。

1. 在[{{nav.client_portal}}](app:/client-portal)中选择项目，打开 {{portaleq.enlaces}}。
2. 点击 {{portaleq.enlace_crear}}。
3. 点击 {{portaleq.enlace_copiar}} 并发送。请当场完成：之后不会再次显示。

链接会自动过期。如果被不该拥有的人获得，请点击 {{portaleq.enlace_revocar}}，链接即失效。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{client_portal.empty_select_title}} | 请在上方的列表中选择一个项目 |
| {{portalServicio.sod_curso}} | 请管理层或人力资源的人员批准 |
| 无法批准警报 | 由您撰写，或您不属于管理层 |
| {{portalServicio.sin_publicados}} | 请先发布课程 |
| 客户看不到某个板块 | 可能在客户档案的门户配置中被关闭了 |
