---
titulo: 人员、角色与工作制
resumen: 登记和停用人员，决定每个人能看到什么，并配置缺勤、年假、加班和笔记本。
---
## 开始之前

- 管理层可以执行所有操作。
- 人力资源可以编辑资料、缺勤、年假和加班。不能创建或停用用户，也不能更改角色。
- 请先在[配置公司](manual:admin-empresa)中创建部门。

### 该选哪个角色

| 角色 | 适用于谁 |
|---|---|
| 管理层 | 管理员。可以查看和更改一切：人数越少越好 |
| Project Manager | 负责项目、客户和发票的人 |
| Team Lead | 协调团队并审批团队事务的人 |
| 人力资源 | 负责合同、缺勤和人员成本的人 |
| 员工 | 其他人：处理自己的任务、工时、费用和缺勤 |

外部工作人员通过其[供应商](manual:proveedores)登记，客户则通过[门户](manual:gestionar-el-portal)登记。

## 登记新人员

Marta 加入公司，将在质量部工作。

1. 打开[{{ajustes.s_users}}](app:/settings/users)并点击 {{settings.nuevo_usuario}}。
2. 填写 {{settings_sections.nombre_completo}}、{{settings_sections.usuario}} 和 {{settings_sections.email}}。
3. 选择 {{settings_sections.rol}} 和 {{settings_sections.departamento}}。
4. 填写其 {{settings_sections.horas_semanales}}：系统据此计算其可承担的工作量。
5. 填写临时密码并点击 {{settings_sections.crear}}。

Marta 会出现在列表中。请当面或通过电话把密码告诉她，并请她登录后在[我的账户](manual:mi-cuenta)中修改。

![用户列表](captura:admin-personas-y-permisos-usuarios)

## 停用离职人员

1. 找到该人员并点击 {{settings_sections.desactivar}}。
2. 查看其名下已分配的内容并确认。

对方会立即无法登录，其所做的一切都会保留。如果对方回来，点击 {{settings_sections.activar}}：其团队和许可证需要重新分配。

> [!ojo] {{common.delete}} 无法撤销，因此不直接显示：它在该行的“…”按钮中。仅用于误建的账号；对于离职人员，请使用 {{settings_sections.desactivar}}。

## {{ajustes.s_roles}}：关闭某人用不到的内容

自定义角色只会减少权限。它绝不会让任何人获得超出其角色所允许的权限。示例：实习生不应看到费用。

1. 打开[{{ajustes.s_roles}}](app:/settings/roles)并点击 {{settings_sections.crear_rol}}。
2. 命名为“实习生”，并在 {{settings.modulos_accesibles}} 中取消勾选费用。保存。
3. 在 {{ajustes.s_users}} 中编辑该人员，并在 {{settings_sections.rol_personalizado}} 中选择该角色。

费用会从其菜单中消失。如果您编辑标记为 {{settings_sections.sistema}} 的角色，更改会影响所有拥有该角色的人员。

## {{ajustes.s_menu_por_defecto}}

让菜单一开始就简洁。之后每个人可以自行调整自己的菜单顺序。

1. 打开[{{ajustes.s_menu_por_defecto}}](app:/settings/menu-por-defecto)并选择 {{menu_personal.rol}}。
2. 把最常用的上移，把不用的隐藏。
3. 点击 {{menu_personal.guardar}}。

隐藏不会取消权限：只是让菜单更整洁。如需禁止访问，请使用角色。

## {{ajustes.s_ausencias}}：类型、班次和节假日

示例：搬家假，每年一天，需提供证明。

1. 打开[{{ajustes.s_ausencias}}](app:/settings/ausencias)，进入 {{ausadm.tab_tipos}} 选项卡，并点击 {{ausadm.nuevo_tipo}}。
2. 填写名称，并勾选 {{ausadm.descuenta_saldo}} 和 {{ausadm.saldo_propio}}：一天。
3. 在 {{ausadm.documentos_que_pide}} 中添加证明及其期限。
4. 点击 {{ausadm.guardar}}。从此就可以申请了。

| 选项卡 | 用途 |
|---|---|
| {{ausadm.tab_documentos}} | 有哪些证明文件，以及哪些包含健康数据 |
| {{ausadm.tab_turnos}} | 早班、午班、夜班，以及每个班次需要多少人 |
| {{ausadm.tab_jornadas}} | 不倒班人员的工作时间，也包括夏季时间 |
| {{ausadm.tab_festivos}} | 全公司的节假日和各办公地点的节假日。每年一月请检查一遍 |
| {{ausadm.tab_personas}} | 入职日期、合同和余额。如需更正余额，请填写原因后点击 {{ausadm.nuevo_ajuste}} |
| {{ausadm.tab_horario}} | 某人在某一天应遵循什么工作时间，以及原因 |
| {{ausadm.tab_acceso}} | 除人力资源外，还有谁可以打开病假单。仅由管理层授予 |
| {{ausadm.tab_ejemplos}} | 一套完整的班次配置，供您起步。在您审阅之前处于未启用状态 |

## {{ajustes.s_vacations}}：每个人的天数

1. 打开[{{ajustes.s_vacations}}](app:/settings/vacations)并选择年份。
2. 修改姓名旁边的天数。离开输入框时自动保存。

对方在申请年假时会看到新的余额。可分配的最大天数由管理层设定。

## {{ajustes.s_horas_extra}}

1. 打开[{{ajustes.s_horas_extra}}](app:/settings/horas-extra)并开启 {{hext.activo}}。
2. 在 {{hext.control_imputacion}} 中决定，有人在工作时间之外登记工时时怎么办：{{hext.control_avisar}}、{{hext.control_regularizar}}（自动创建申请）或 {{hext.control_bloquear}}。
3. 勾选 {{hext.compensaciones_permitidas}}：支付、以调休补偿，或两者皆可。
4. 点击 {{hext.guardar}}。

通过 {{hext.nuevo_presupuesto}} 可为部门或项目设置工时上限。{{hext.regularizar}} 会按现行规则复核过去的某个期间。

> [!importante] {{hext.cargar_ejemplos}} 包含西班牙法律规定的每年最多 80 小时有偿加班的上限。在管理层于[政策](manual:admin-aprobaciones-y-politicas)中发布之前，它不会生效。

## {{ajustes.s_cuaderno}}

笔记本是私密的：连管理层也无法阅读。在[此处](app:/settings/cuaderno)，管理层可以决定：

- {{cuaderno.config_baja}} 时的处理方式：例如转交给其负责人。
- {{cuaderno.config_papelera}} 以及页面可与谁共享。
- 是否提供人工智能和 {{cuaderno.config_voz}}。
- 通用的标签和模板，例如会议纪要模板。

每项更改都会对所有人生效。{{cuaderno.excepcional}} 会下载某人的笔记本：仅限已有法律案件或数据保护请求时使用，选择该人员时需从列表中选择对应的案件或请求。您需要填写原因，并记录在您的名下。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 没有 {{settings.nuevo_usuario}} | 只有管理层能看到 |
| 用户名或邮箱已存在 | 在列表中查找：可能已被停用。请将其启用 |
| 某人看不到所需的页面 | 查看其角色、自定义角色，如果涉及项目，还要查看[项目权限](manual:admin-proyectos) |
| 某个缺勤类型无法删除 | 它已被使用：请将其停用并保留其历史记录 |
| {{ajustes.reglas_solo_admin}} | 请向管理层申请更改 |
