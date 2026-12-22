---
titulo: 配置公司
resumen: 从哪里开始部署，以及公司的所有设置：资料、品牌、办公地点、部门、编号、文档和存储。
---
## 推荐顺序

如果您刚刚完成安装，请按此顺序操作。每一步都会用到上一步的内容，这样就不必返回重做。

1. **公司。** 币种、时区、办公地点和部门：就在本页。
2. **人员。** 用户、角色、工作制和年假：[人员与权限](manual:admin-personas-y-permisos)。
3. **项目。** 类型、模板和状态：[配置项目](manual:admin-proyectos)。
4. **客户。** 在[客户](manual:clientes)中登记第一批客户，并在[配置财务](manual:admin-finanzas)中设置费率。
5. **审批。** 谁来批准费用、工时和缺勤：[审批与政策](manual:admin-aprobaciones-y-politicas)。
6. **其余内容，需要时再配置：**[服务台](manual:admin-service-desk)、[人工智能](manual:admin-ia-e-idiomas)、[与其他工具的连接](manual:admin-integraciones)和[门户](manual:admin-portal)。

在向所有人开放访问之前，请先在[安全](manual:admin-seguridad)中设置好密码策略。

## 开始之前

由公司管理员操作。人力资源可以修改部门，项目经理可以修改文档类型。

所有设置都在[设置](app:/settings)中。如果找不到某项，请在 {{ajustes.buscar}} 中输入一个关键词

## {{ajustes.s_setup}}：还缺什么

1. 打开[{{ajustes.s_setup}}](app:/settings/setup)。每一项都会显示 {{puesta.hecho}} 或 {{puesta.pendiente}}。
2. 在第一项缺失的内容上点击 {{puesta.configurar}}。
3. 回到这里：您完成的内容已显示为已完成。

这不能手动标记：由应用自行检查。在向其他人开放应用之前，请先完成必需项；推荐项可以稍后再做。

![启动清单](captura:admin-empresa-puesta-en-marcha)

## {{ajustes.s_general}}：币种、时间和语言

示例：公司位于加那利群岛，每天工作七个半小时。

1. 打开[{{ajustes.s_general}}](app:/settings/general)。
2. 选择 {{settings.currency}}、{{settings.timezone}} 和 {{settings_sections.idioma}}。
3. 在 {{settings.work_hours}} 中填写 7.5。
4. 点击 {{common.save}}。会显示 {{i18n.saved}}。

从此刻起，工作日按该工作时长计算，时间按该时区显示。语言适用于新加入的人员；已经登录过的人员保留自己的语言。

下方可以开启 {{settings.cierre_de_sesion_por_inactividad}} 并设定多少分钟后退出。点击即保存，并会在退出前一分钟提醒。

## {{ajustes.s_branding}}：您的徽标和配色

1. 打开[{{ajustes.s_branding}}](app:/settings/branding)。
2. 点击 {{marca.logotipo_subir}} 并选择图片：PNG、JPEG 或 WebP，大小不超过下方文字所示的上限。最好使用透明背景且宽度大于高度。
3. 填写 {{marca.nombre}}，并选择 {{marca.primary_color}}、{{marca.accent_color}} 和 {{marca.text_color}} 的颜色。下方会显示效果。
4. 点击 {{marca.guardar}}。

徽标会立即显示在应用页眉、PDF 发票和报表中，以及您客户的门户中（如果其公司没有自己的徽标）。要更换，点击 {{marca.logotipo_cambiar}}；要停用，点击 {{marca.logotipo_quitar}}，一切恢复原样。名称和颜色会改变此后生成的发票和报表；门户的其他外观需单独更改，见[管理门户](manual:gestionar-el-portal)。

> [!ojo] 不支持 SVG：请先导出为 PNG。

## {{ajustes.s_offices}}：你们在哪里办公

用于确定各地的节假日和时间。示例：你们在塞维利亚开设了办公室。

1. 打开[{{ajustes.s_offices}}](app:/settings/offices)。
2. 填写 {{settings.nombre_de_la_sede}}、国家、城市和时区。
3. 点击 {{settings.anadir}}。

塞维利亚会出现在列表中，您可以在缺勤中为其分配人员和当地节假日。

## {{ajustes.s_depts}}

1. 打开[{{ajustes.s_depts}}](app:/settings/depts)。
2. 在 {{settings.departments}} 中填写名称，例如“质量”，然后点击 {{settings.anadir}}。
3. 如果您对多个部门统一管理预算，请在 {{settings.areas}} 中创建一个分组，并在每个部门中选择它。

“质量”现在已可在每个人的资料中选择。删除部门之前，请先把其人员调到其他部门。

## {{ajustes.s_numbering}}：各项事物如何命名

决定您的工单叫 TK-0001 还是 SOP-2026-0001。

1. 打开[{{ajustes.s_numbering}}](app:/settings/numbering)并找到对应行。
2. 修改 {{settings_sections.prefijo}}、分隔符、{{settings.digitos}}，或勾选 {{settings.incluir_ano}}。
3. 离开输入框：系统会自动保存，示例会显示下一个编号。

已有的编号不会改名。

> [!ojo] 不要在发票上点击 {{settings_sections.resetear}}：计数器会归零，而发票编号必须连续。请在开出第一张发票之前选定格式，之后不要再改动。

## {{ajustes.s_documentos}}：类型与规则

每种类型决定文档保存多久以及由谁审批。示例：合同保存六年，并且必须有人审批。

1. 打开[{{ajustes.s_documentos}}](app:/settings/documentos)并点击 {{documentos.nuevo_tipo}}。
2. 用西班牙语、英语和中文填写名称，并填写 {{documentos.clave}}：一个简短的小写单词。
3. 在 {{documentos.retencion_dias}} 中填写 2190，并勾选 {{documentos.requiere_aprobacion}}。
4. 如需收集更多信息，例如签署日期，点击 {{documentos.anadir_campo}}。
5. 点击 {{documentos.guardar}}。

新合同在有人批准之前处于草稿状态。在 {{documentos.cfg_carpetas}} 中，可以让上传到“合同”文件夹的所有内容自动归为该类型，无需逐个选择。

此外，在此页面还可以：

- {{documentos.cfg_ajustes}}：已删除的内容可以在多少天内恢复，以及哪些文档绝不能发送给外部人工智能。
- {{documentos.cfg_salud}}：如果有人找不到一份确实存在的文档，请在这里查看是否出错，并点击 {{documentos.reindexar_todo}}。

## {{ajustes.s_almacenamiento}}：文件存放在哪里

如果您不做任何更改，文件由平台保存，这样就很好。只有当公司要求把文件放在自己的存储中时才需要更改；相关信息请向负责系统的人索取。

1. 打开[{{ajustes.s_almacenamiento}}](app:/settings/almacenamiento)并填写 {{almacen.destino}}。
2. 保存并测试连接。等到看到测试成功的日期。
3. 在 {{almacen.modo}} 中选择 {{almacen.modo_propio}}。新文件从此存入该处。
4. 点击 {{almacen.migrar_a_propio}} 迁移旧文件。迁移期间您可以继续工作。

在这里还能看到已占用多少空间。空间用满后，就无法再上传任何内容。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 找不到某项设置 | 可能属于其他角色。您只能看到属于自己的设置 |
| 外发邮件仍处于待处理状态 | 它在安装时配置：请告知维护服务器的人 |
| 时间显示有偏差 | 检查公司的时区、办公地点的时区以及您自己账户的时区 |
| {{almacen.aviso_incompleto}} | 补全信息并重新测试 |
| {{almacenLocal.lleno}} | 删除多余的内容，并通知维护服务器的人 |
