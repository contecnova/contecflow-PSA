---
titulo: 配置安全
resumen: 密码、访问复核、职责分离、保留、临时权限、分级、加密和聊天。
---
## 开始之前

本页面面向管理层。有两个部分使用的人更多：团队中任何人都可以申请临时权限，每位负责人也要复核自己团队成员的访问权限。

每次更改都会被记录。许多更改需要管理层中的**另一个人**批准：请至少保留两个管理员账号。

## {{ajustes.s_seguridad_cuentas}}

### 更改密码和访问规则

示例：要求所有人使用两步验证。

1. 打开[{{ajustes.s_seguridad_cuentas}}](app:/settings/seguridad-cuentas)，进入 {{seguridad_cuentas.p_politica}}。
2. 更改两步验证的设置。每项下方都有推荐值。
3. 填写 {{seguridad_cuentas.motivo}} 并点击保存按钮，按钮上会显示您已更改了多少项。

会显示 {{seguridad_cuentas.guardado}}，或 {{seguridad_cuentas.pendiente_de_aprobacion}}。在后一种情况下，另一个人进入 {{seguridad_cuentas.p_aprobaciones}} 并点击 {{seguridad_cuentas.a_aprobar}}。如果无人决定，7 天后失效。

> [!ojo] 如果您限制了可以从哪些网络地址登录，请把您自己的地址包含在内。

![访问规则，附推荐值](captura:admin-seguridad-cuentas)

### 帮助无法登录的人

Ana 多次输错了密码。

1. 前往 {{seguridad_cuentas.p_usuarios}} 并找到 Ana Torres。
2. 根据情况选择：

| 她遇到的情况 | 点击什么 |
|---|---|
| 账号因多次尝试被锁定 | {{seguridad_cuentas.a_desbloquear}} |
| 忘记了密码 | {{seguridad_cuentas.a_temporal}}：请复制，它只显示一次 |
| 丢失了手机 | {{seguridad_cuentas.a_mfa}} |
| 您认为她的账号被盗 | {{seguridad_cuentas.a_restablecer}}：会注销她的会话并强制她修改密码 |

在 {{seguridad_cuentas.p_sesiones}} 中可以看到谁在线、使用什么设备，并可以注销其会话。

批准他人的更改之前，请查看原来的值和申请的值：两者会并排显示。

## {{ajustes.s_recertificacion}}

建议每年两次复核谁拥有什么访问权限。

1. 在[{{ajustes.s_seguridad_cuentas}}](app:/settings/seguridad-cuentas)中打开 {{seguridad_cuentas.p_recertificacion}}。
2. 在 {{seguridad_cuentas.nueva_campana}} 中填写名称和截止日期。点击 {{seguridad_cuentas.a_abrir_campana}}。
3. 每位负责人进入[{{ajustes.s_recertificacion}}](app:/settings/recertificacion)，对每个人做出决定：{{seguridad_cuentas.decision_keep}}、{{seguridad_cuentas.decision_revoke}} 或 {{seguridad_cuentas.decision_modify}}。并写明原因。
4. 完成后，由管理层点击 {{seguridad_cuentas.a_cerrar_campana}}，并通过 {{seguridad_cuentas.cerrar_y_revocar}} 确认。

被标记为撤销的账号将被停用。

## {{ajustes.s_grc}}

位于[{{ajustes.s_grc}}](app:/settings/grc)。

### 不让任何人审批自己的事项

1. 打开 {{pagina_grc.segregacion_sod}} 并点击 {{grc.new_sod_rule}}。
2. 填写 {{grc.sod_nombre}}，此项必填。
3. 选择同一个人不能同时执行的两个操作，例如创建费用和批准费用。
4. 选择 {{grc.risk_level}} 并点击 {{grc.create_rule}}。

每条规则都会获得一个编号，例如 SOD-017，编号不会改变。列表按编号排序，名称显示在旁边。

如果有人同时尝试这两个操作，会出现在 {{pagina_grc.violaciones}} 中，并显示规则的编号和名称。请查看，点击 {{pagina_grc.resolver_2}} 并留下备注。

### 决定每类内容保存多久

1. 打开 {{grc.retencion_pestana}}，并填写您想要的类型的天数。
2. 点击 {{grc.retencion_ver_previa}}：它会告诉您将删除多少条记录。
3. 如果同意，点击 {{grc.retencion_activar}}。

遇到诉讼时，请创建 {{grc.bloqueo_titulo}}：填写案件编号，选择哪些记录以及属于谁（人员、客户或项目，按名称选择），然后点击 {{grc.bloqueo_crear}}。在您点击 {{grc.bloqueo_levantar}} 之前，这些内容都不会被删除。

> [!ojo] {{grc.retencion_aplicar_ya}} 会立即删除，且无法撤销。

### 其他选项卡

| 选项卡 | 用途 |
|---|---|
| {{pagina_grc.matriz_de_permisos}} | 每个角色可以做什么。勾选即保存：见[人员与权限](manual:admin-personas-y-permisos) |
| {{pagina_grc.flujos_de_mitigacion}} | 出现无法避免的冲突时，由谁来额外复核 |
| {{pagina_grc.audit_log}} | 谁在何时做了什么 |
| {{grc.acceso_pestana}} | 某人为什么能或不能做某件事：选择该人员并按名称选择权限（如果还想知道其在某个项目中能做什么，再选择该项目），然后点击 {{grc.acceso_explicar}} |
| {{grc.informe_pestana}} | 为审核员提供 {{grc.informe_regenerar}} 和 {{grc.informe_descargar}} |
| {{grc.evidencias_pestana}} | 每项控制的证据：{{grc.evidencias_registrar}} |

在 {{pagina_grc.audit_log}} 中，{{grc.ver_detalle}} 会显示更改前后的内容。对于冲突，{{grc.ver_regla}} 会带您查看被违反的规则。

## {{ajustes.s_certificaciones}}

设定[认证](manual:certificaciones)的期限。示例：在 ISO 27001 到期之前提前提醒。

1. 打开[{{ajustes.s_certificaciones}}](app:/settings/certificaciones)。
2. 在 {{cert.cfg_aviso_certificado}} 中填写天数。
3. 核对 {{cert.cfg_caducidad_evidencia}} 和 {{cert.cfg_acceso_max}}，后者限制外部审核员的访问有效期。
4. 如果欧盟网络安全指令适用于你们，请填写 {{cert.cfg_nis2}} 部分，并填写发生事件时需通知的 {{cert.cfg_autoridad}}。
5. 点击 {{cert.guardar}}。

## {{ajustes.s_elevaciones}}：临时权限

Marta 需要做一件她的角色不允许的事，仅限今天。

1. Marta 打开[{{ajustes.s_elevaciones}}](app:/settings/elevaciones)。
2. 在 {{pam.pedir_titulo}} 中勾选她需要的权限，并填写 {{pam.motivo}} 和 {{pam.minutos}}。
3. 点击 {{pam.pedir}}。
4. 管理层的另一位同事在 {{pam.todas}} 中看到后，点击 {{pam.aprobar}}。

Marta 在这段时间内拥有该权限，之后自动失去。如果提前完成，点击 {{pam.terminar}}。

## {{ajustes.s_clasificacion}}

级别说明一个项目或工单的保密程度，以及它是否可以出现在导出文件中或发送给外部人工智能。

1. 打开[{{ajustes.s_clasificacion}}](app:/settings/clasificacion)并点击 {{clasificacion.nuevo}}。
2. 为它命名“仅限管理层”，并选择它基于哪个级别。
3. 如果它永远不应离开应用，请关闭 {{clasificacion.exportable}}。
4. 点击 {{clasificacion.guardar}}。

现在可以在项目和工单中选用它。默认级别可以改名，但不能删除。

## {{ajustes.s_cifrado}}

用贵公司自己的密钥保存机密和文件。请与负责系统的人一起操作。

1. 打开[{{ajustes.s_cifrado}}](app:/settings/cifrado)并填写 {{cifrado.alta_seccion}}。
2. 点击 {{cifrado.alta}}，然后点击 {{cifrado.comprobar}}。
3. 点击 {{cifrado.recifrar}}，把旧内容转换为使用新密钥。

每年点击一次 {{cifrado.rotar}}。在 {{cifrado.informe}} 中，{{cifrado.generar}} 会为审核准备一份已签名的文档。

> [!ojo] 如果丢失主密钥，已加密的内容将无法读取。

## {{ajustes.s_chat_admin}}

位于[{{ajustes.s_chat_admin}}](app:/settings/chat-admin)。要删除旧消息：

1. 在 {{chat_admin.tab_retention}} 中，前往 {{chat_admin.new_policy}}。
2. 填写名称和 {{chat_admin.retention_months_label}}，例如 24。
3. 点击 {{chat_admin.create_policy}}。

| 选项卡 | 用途 |
|---|---|
| {{chat_admin.tab_legal_hold}} | 使某个案件的消息不被删除：按名称添加人员和频道。持续到您点击 {{chat_admin.release}} 为止 |
| {{chat_admin.tab_integrations}} 和 {{chat_admin.tab_webhooks}} | 把聊天与其他工具连接。供技术人员使用 |
| {{chat_admin.tab_audit}} | 在聊天管理中做过什么。{{chat_admin.verify_chain}} 会确认没有人改动过 |
| {{chat_admin.tab_ediscovery}} | 为法律事务，按关键词和日期提取某些人员的消息：{{chat_admin.export_json}} |

删除规则可以只适用于某个团队或频道：请按名称选择。规则也可以编辑、关闭和删除。法律保留不能修改：请另建一个，然后解除原来的保留。

在{{chat_admin.tab_retention}}中还有{{chat_admin.ajustes_retencion}}：没有专属规则的消息保存的{{chat_admin.meses_por_defecto}}，以及一条规则最多可以要求的{{chat_admin.meses_maximos}}。点击{{common.save}}。应用不允许低于公司法律要求的期限，也不允许把默认月数设得高于上限。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{seguridad_cuentas.pendiente_de_aprobacion}} | 请管理层的另一位同事批准。您自己不能批准 |
| {{pam.ya_pendiente}} | 等待决定，或点击 {{pam.cancelar}} 后重新申请 |
| {{pam.sin_elevables}} | 管理层必须决定哪些权限可以被申请 |
| {{seguridad_cuentas.sin_revisiones}} | 没有进行中的复核活动，或者您没有下属 |
| {{cifrado.sin_claves}} | 这是正常的：在设置之前，使用安装时的密钥 |
