---
titulo: 客户
resumen: 创建客户，保持其档案最新，授予门户访问权限，并了解客户是否满意。
---
## 开始之前

客户由管理层和项目经理负责。客户可以是外部的（向您购买），也可以是贵公司的内部单位；内部单位见[内部客户](manual:clientes-internos)。

## 创建客户

1. 打开[{{nav.clients}}](app:/clients)。先在 {{clients.buscar_cliente_por_nombre_o_codigo}} 中搜索其名称，避免重复。
2. 点击 {{clients.new_client}}。
3. 填写 {{clientspage.campo_nombre}}。这是唯一必填项，但填写 {{clientspage.campo_cif}} 和 {{clicontactos.direccion}} 后，发票信息才完整。
4. 填写主要联系人：姓名、职位、邮箱和电话。
5. 点击 {{clientspage.crear_cliente}}。客户会连同编号出现在列表中。

![客户列表](captura:clientes-lista)

## 查看并更正档案

在列表中点击该客户。页头显示公司信息和 {{clicontactos.seccion_contacto_principal}}；各选项卡显示以其名义登记的所有内容。

| 选项卡 | 内容 |
|---|---|
| {{clientspage.tab_contactos}} | 您联系的人员 |
| {{clientspage.tab_proyectos}}、{{clientspage.tab_contratos}} 和 {{clientspage.tab_licencias}} | 与该客户关联的内容 |
| {{documentos.pestana_documentos}} | 其文档 |
| {{clientspage.tab_facturas}} | 其发票，含到期日和状态 |
| {{clientspage.tab_tickets}} | 其向支持团队提出的请求 |
| {{clientspage.tab_portal}} | 谁登录门户，以及能看到什么 |

要修改公司信息，点击 {{clientspage.editar}}，更正后点击 {{clientspage.guardar_cambios}}。要更正主要联系人，请使用 {{clicontactos.editar_contacto}}。

### 添加其他联系人

1. 在 {{clientspage.tab_contactos}} 中，点击 {{clients.anadir_contacto}}。
2. 填写其姓名、邮箱和职位，然后点击 {{clients.anadir}}。
3. 如果他成为您的对接人，点击 {{clicontactos.marcar_principal}}。

### 关联已有项目

1. 在 {{clientspage.tab_proyectos}} 中，点击 {{clientstabs.vincular_proyecto}}。
2. 在列表中找到该项目，点击 {{clientstabs.mas_vincular}}。

只会显示没有客户的项目：一个项目只属于一个客户。

资料中的几乎所有内容都可以点击：项目、合同、许可证、发票或工单都会打开各自的详情。点击客户的电话、邮箱和网站，可以拨打、写信或访问。

## 为某人授予门户访问权限

示例：Acme Industries 希望跟踪自己的项目，并自行提交工单。

1. 在档案中，打开 {{clientspage.tab_portal}}，然后进入 {{clientstabs.sub_accesos}}。
2. 点击 {{portalusers.crear_usuario_de_portal}}。
3. 填写姓名和邮箱。对方将用该邮箱登录。
4. 在 {{portalacc.modo_leyenda}} 中，保持推荐选项：对方会通过邮件收到一次性链接，并自行设置密码。
5. 勾选其可以查看的项目及权限：审批、查看预算、查看团队。
6. 点击 {{portaluserstab.crear_acceso}}。

如果该人员已在 {{clientspage.tab_contactos}} 中，更快的方法是点击其姓名旁边的 {{clicontactos.dar_acceso_portal}}。

> [!importante] 审批权限只授予能够代表其公司作出承诺的人：凭此权限可以接受交付物、变更和预算。

### 当有人无法登录或离职时

- **丢失了访问权限：** 点击 {{portaluserstab.reenviar_acceso}}，对方会收到新的链接。
- **您认为其账户有风险：** 点击 {{portaluserstab.forzar_restablecimiento}}。其会话将被注销，并需要设置新密码。
- **已不在该公司工作：** 点击 {{portaluserstab.suspender}}。其历史记录会保留。

## 决定客户在门户中看到什么

1. 在 {{clientspage.tab_portal}} 中，打开 {{clientstabs.sub_config}}。
2. 选择 {{clients.modulos_del_portal}}、语言和 {{clientstabs.tier_sla}}。
3. 点击 {{clients.guardar_configuracion_del_portal}}。

门户的其他内容（测试、请求、通知和培训）见[管理门户](manual:gestionar-el-portal)。

## 了解客户是否满意

1. 打开[{{nav.nps}}](app:/nps)。{{nps.ranking}} 会对客户排序。
2. 选择 Acme Industries。{{nps.current_health}} 综合了其意见、交付、预算和工单；{{nps.componentes}} 会说明是哪一项拉低了分数。
3. 如果想要此刻的数据，点击 {{nps.calc_health}}。

![客户健康度](captura:clientes-salud)

如果客户通过电话或在会议上给了您评分，请在 {{nps.register_nps}} 中记录：选择分数，填写是谁给的，然后点击 {{nps.submit_nps}}。0 到 6 分算作不满意；9 分和 10 分算作推荐。

在 {{nps88.respuestas}} 中可以阅读每条意见的全文。您可以只保留不满意客户的意见：请从这些开始。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{clients.no_hay_proyectos_disponibles_sin_cliente_asignado}} | 该项目已有客户：请先在另一个客户的档案中解除关联 |
| {{portaluserstab.nunca_accedido}} | 对方没有使用链接：请他检查垃圾邮件，并重新发送访问链接 |
| 访问权限已创建，但提示邮件未发出 | 管理层需要检查发件邮箱；之后重新发送访问链接 |
| {{clientspage.email_invalido}} | 请检查公司邮箱：多了空格，或缺少域名 |
