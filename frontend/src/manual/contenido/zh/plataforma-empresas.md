---
titulo: 在平台上管理多家公司
resumen: 登记公司、进入公司提供支持、暂停、注销，以及更新版本。
---
## 开始之前

本页面仅供管理整个平台的人使用，即超级管理员。如果您只管理一家公司，就看不到这些部分。

每家公司都有各自的人员、项目和数据，彼此隔离。您在这里所做的一切都会被记录。

## {{ajustes.s_organizations}}：登记一家公司

1. 打开[{{ajustes.s_organizations}}](app:/settings/organizations)并点击 {{organizations.nueva_organizacion}}。
2. 填写 {{pagina_orgs.nombre}}：“Acme Industries SA”。
3. 在 {{organizations.slug_identificador_unico}} 中填写一个简短的、小写且不含空格的名称：“acme”。
4. 填写其所购买的 {{organizations.max_usuarios}} 和 {{organizations.max_proyectos}}。
5. 填写 {{organizations.email_del_admin}} 和 {{pagina_orgs.nombre_del_admin}}。
6. 点击 {{pagina_orgs.crear}}。

会显示 {{pagina_orgs.empresa_creada}} 以及该人员的初始密码。请现在复制：之后不会再显示。通过安全渠道交给对方，并请其登录后修改。他们的下一步是[配置公司](manual:admin-empresa)。

![公司列表](captura:plataforma-empresas-lista)

## 进入公司提供帮助

默认情况下，您看不到任何公司的数据。您必须选择一家公司并说明原因。

1. 在上方点击 {{empresa_elegida.elegir}}。
2. 选择 {{empresa_elegida.empresa}}。
3. 填写 {{empresa_elegida.motivo}}：“支持工单：一张发票对不上”。该公司的管理员会看到。
4. 填写 {{empresa_elegida.minutos}}，并点击 {{empresa_elegida.entrar}}。

会出现一个横幅，显示该公司、到期时间和原因。完成后，再次打开同一个按钮并点击 {{empresa_elegida.salir}}。

### 查看某个人看到的内容

1. 在公司详情中找到该人员并点击 {{pagina_orgs.entrar_como}}。
2. 填写原因并点击 {{pagina_orgs.entrar}}。

您将在有限时间内使用其会话登录，并且不能触碰其密码。

> [!importante] 请事先告知对方。您所做的操作会出现在其公司的日志中。

## 管理一家公司

在列表中点击该公司，打开其详情。

| 要做什么 | 点击 |
|---|---|
| 更改名称、上限，或要求使用两步验证 | {{pagina_orgs.editar}} |
| 添加一位已在平台上拥有账号的人 | {{pagina_orgs.asignar_usuario}} |
| 带走其数据副本 | {{pagina_orgs.exportar_datos}} |

如果勾选 {{organizations.exigir_mfa}}，尚未启用的人在登录时必须启用。

### 暂停，例如因欠费

1. 点击 {{pagina_orgs.suspender}} 并填写 {{pagina_orgs.motivo_2}}。
2. 确认。

该公司无人能再登录，已在线的人会被中断会话。数据不会被改动。要恢复访问，请点击 {{pagina_orgs.activar}}。

### 注销

1. 点击 {{pagina_orgs.exportar_datos}} 并把文件交给客户。
2. 点击 {{pagina_orgs.dar_de_baja}}，填写原因并确认。

该公司会被暂停并进入等待期，如无人更改，则为 30 天。详情中会显示确切日期。在此之前，您可以点击 {{pagina_orgs.deshacer_baja}}；之后则必须将其激活。

> [!ojo] 等待期结束后，其所有数据都会被删除，无法恢复。

## {{ajustes.s_actualizaciones}}：安装新版本

需要两个人：一人提出，另一人批准。

### 提出

1. 打开[{{ajustes.s_actualizaciones}}](app:/settings/actualizaciones)并点击 {{actualizaciones.consultar}}。
2. 在 {{actualizaciones.publicadas}} 中找到标有 {{actualizaciones.recomendada}} 的版本。
3. 点击 {{actualizaciones.notas_ver}} 并阅读有哪些变化。
4. 点击 {{actualizaciones.proponer}} 并填写 {{actualizaciones.motivo}}：原因以及合适的时间。如果要求填写 {{actualizaciones.referencia_cab}}，请填写已批准变更的编号。

不能跳过大版本：如果前面有多个版本，需要逐个升级。

### 批准

1. 第二个人打开同一页面，在 {{actualizaciones.solicitudes}} 中找到该提案。
2. 点击 {{actualizaciones.aprobar}}，或者填写原因后点击 {{actualizaciones.rechazar}}。

应用会进行备份、安装并检查一切是否正常。如果出现问题，会自动回退到上一个版本。在此期间无人能工作：请在非工作时间进行。在某些安装中，需要由负责服务器的人启动，详见[安装与维护](manual:instalar-y-mantener)。

结果显示在 {{actualizaciones.historial}} 中。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{empresa_elegida.requerida}} | 点击 {{empresa_elegida.elegir}} |
| {{pagina_orgs.no_se_puede_quitar_ultimo_usuario}} | 请先添加另一个人 |
| {{actualizaciones.hay_activa}} | 请先处理上一个申请，再提出新的 |
| {{actualizaciones.error_origen}} | 确认服务器已联网并重新查询 |
| {{actualizaciones.aviso_sin_publicadas}} | 尚未发布任何版本：没有可安装的内容 |
| {{actualizaciones.falta_sin_firmantes}} | 由服务器管理员添加版本发布者的密钥 |
| {{actualizaciones.falta_sin_segundo_aprobador}} | 由服务器管理员用 `setup superadmin nombrar` 指定另一位 |
| {{actualizaciones.falta_sin_ejecutor}} | 由服务器管理员用 `setup actualizar servicio instalar` 启动 |
| 无法批准更新 | 更新是您提出的：必须由另一个人批准 |
| 更新失败且无法回退 | 请通知负责服务器的人：需要手动恢复备份 |
