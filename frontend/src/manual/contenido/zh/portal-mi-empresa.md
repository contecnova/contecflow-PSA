---
titulo: 我的公司
resumen: 申请访问权限、服务或工时，连接您的工具，并下载审计人员需要的材料。
---
## 开始之前

在这里管理贵公司与我们之间的关系。您能做什么，取决于您的角色：

| 角色 | 额外权限 |
|---|---|
| {{portal:ps.srv.papel_administrador}} | 授予角色，批准申请，并连接工具 |
| {{portal:ps.srv.papel_usuario_clave}} | 在日常工作中代表你们 |
| {{portal:ps.srv.papel_responsable_formacion}} | 跟踪你们员工的课程并申请培训 |

任何人都可以提出申请。如果您不知道谁是你们的管理员，请在 {{portal:ps.srv.usuarios}} 中查看。

## 申请访问权限、服务或更多工时

示例：Acme Industries 采购部门来了一位新人。

1. 打开[{{portal:ps.srv.nav_autoservicio}}](portal:autoservicio)，进入 {{portal:ps.srv.peticiones}} 选项卡。
2. 在 {{portal:ps.srv.tipo}} 中，选择 {{portal:ps.srv.tipo_alta_usuario}}。
3. 填写其姓名和 {{portal:ps.srv.correo}}，并选择其 {{portal:ps.srv.papel}}。
4. 点击 {{portal:ps.srv.pedir}}。该申请会连同编号出现在列表中。

![贵公司的申请](captura:portal-mi-empresa-peticiones)

申请停用账号、目录中的服务或更多工时，方法相同，只是需要填写的信息不同。课程由你们的培训负责人申请。

> [!importante] 当有人离开贵公司时，请当天就申请停用其账号。在此之前，他仍然可以看到你们的数据。

### 之后会怎样

| 状态 | 含义 |
|---|---|
| {{portal:ps.srv.estado_pendiente_cliente}} | 需要贵公司的管理员授权 |
| {{portal:ps.srv.estado_pendiente}} | 在我们这里 |
| {{portal:ps.srv.estado_en_curso}} | 我们正在处理 |
| {{portal:ps.srv.estado_hecha}} | 已完成 |

在我们开始处理之前，您可以点击 {{portal:ps.srv.cancelar}}。

## 批准同事提出的申请

**由贵公司的管理员操作。** 如果申请是您自己提出的，则由另一位管理员批准。

1. 在 {{portal:ps.srv.peticiones}} 中，找到等待你们批准的申请。
2. 核对金额，点击 {{portal:ps.srv.aprobar}} 或 {{portal:ps.srv.rechazar}}。

## 为某人分配角色

1. 打开 {{portal:ps.srv.usuarios}}。
2. 找到该人员并勾选其角色。会立即保存；要取消，再点击一次。

建议至少有两位管理员：如果一位休假，另一位可以批准。

在 {{portal:ps.srv.adopcion}} 中，您可以看到有多少人在使用门户。

## 在 Teams 或 Slack 中接收通知

**由管理员操作**，最好有你们的 IT 人员协助。

1. 打开[{{portal:ps.srv.nav_integraciones}}](portal:integraciones)。
2. 在 {{portal:ps.srv.conectar}} 中，选择类型，填写名称，并粘贴 Teams 或 Slack 提供的地址。
3. 勾选 {{portal:ps.srv.eventos}}，然后点击 {{portal:ps.srv.conectar_boton}}。
4. 点击 {{portal:ps.srv.probar}}。您的频道里应该会收到一条消息。

如果你们的其他程序需要读取数据，请填写 {{portal:ps.srv.nombre_de_la_clave}} 并点击 {{portal:ps.srv.crear_clave}}。请当场复制：它不会再次显示。

要把数据导出到电子表格，请点击 {{portal:ps.srv.exportar_csv}}。

## 准备审计

在[{{portal:ps.srv.nav_cumplimiento}}](portal:cumplimiento)中，无需向我们申请就能获得：

- 每个月的 {{portal:ps.srv.certificado}}，包含按时解决的事项。
- 哪些警报已被阅读、采取了哪些措施的证明：{{portal:ps.srv.evidencia_alertas}}。
- 您的员工完成的课程：{{portal:ps.srv.evidencia_formacion_pdf}}。
- 我们每项数据保存多久，见 {{portal:ps.srv.retencion}}。

![供审计人员使用的证书和证明](captura:portal-mi-empresa-cumplimiento)

## 回答调查和问卷

- 在[{{portal:nav_surveys}}](portal:surveys)中，您可以告诉我们做得怎么样。为每个方面打分，然后点击 {{portal:clientstabs.enviar_respuesta}}。只需一分钟。回复会连同您的姓名一起保存，团队可以看到。
- 在[{{portal:nav_autoevaluaciones}}](portal:autoevaluaciones)中是我们请您填写的问卷。点击 {{portal:autoeval.aud.ext_empezar}}，作答后点击 {{portal:autoeval.aud.ext_enviar}}。之后就不能再修改了。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{portal:ps.srv.solo_admin_papeles}} | 请向贵公司的管理员申请 |
| {{portal:ps.srv.solo_admin_integraciones}} | 请向贵公司的管理员申请 |
| {{portal:ps.srv.catalogo_vacio}} | 请创建一张[工单](portal:support)，告诉我们您需要什么 |
| 收不到测试消息 | 请检查地址是否完整，并以 https:// 开头 |
| {{portal:autoeval.aud.ext_completa_antes}} | 请查看被标记的问题并作答 |
