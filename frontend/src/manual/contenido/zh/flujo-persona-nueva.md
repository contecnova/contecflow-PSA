---
titulo: 新员工入职
resumen: 从登记到第一天上班，包括其用户、负责人、设备、项目和培训。
---
## 示例

Nuria Campos 周一入职，担任开发人员。她将参与 Acme Industries 的一个项目。如果按顺序操作，第一天她就能登录、有笔记本电脑，并知道自己要做什么。

| 人员 | 角色 | 工作内容 |
|---|---|---|
| 管理层 | 管理应用 | 创建用户，并指定其负责人 |
| 人力资源 | 负责入职 | 准备设备、许可证和培训 |
| Ana Torres | 项目经理 | 将她加入项目，并审批其工时 |
| Nuria Campos | 开发人员 | 登录，签收所领取的物品，开始工作 |

> [!consejo] 请提前几天操作。笔记本电脑是耗时最长的。

## 1. 创建其用户

**由管理层操作。** 人力资源可以编辑档案，但不能创建用户。

1. 打开[{{ajustes.s_users}}](app:/settings/users)，点击 {{settings.nuevo_usuario}}。
2. 填写 {{settings_sections.nombre_completo}}、{{settings_sections.usuario}} 和 {{settings_sections.email}}。
3. 在 {{settings_sections.rol}} 中，选择员工角色。这是大多数人适用的角色：凭此角色可以看到自己的任务、工时和费用。
4. 选择 {{settings_sections.departamento}}，填写其 {{settings_sections.cargo}}，并填写其 {{settings_sections.horas_semanales}}。
5. 设置一个临时密码，然后点击 {{settings_sections.crear}}。

Nuria 会出现在列表中。请保管好密码，当面或通过电话告知她。

> [!importante] 不要漏掉部门、职位和工时。前两项通常决定她属于哪个团队，而工时决定可以给她安排多少工作。

## 2. 指定其负责人

**由管理层操作。** 没有负责人，她的缺勤和费用申请就会一直等着，直到有人想起来。

1. 打开[{{nav.org_chart}}](app:/org-chart)，进入 {{pagina_orgc.posiciones}} 选项卡。
2. 找到 Nuria，点击 {{pagina_orgc.editar}}。
3. 在 {{pagina_orgc.reporta_a_aprobador_directo}} 中，选择 Ana。
4. 点击 {{orgchart.guardar_posicion}}。Nuria 会出现在 Ana 名下。

要检查，请打开 {{pagina_orgc.cadenas_de_aprobacion}} 并找到她：可以看到由谁审批，以及如果对方不回复，下一个是谁。

## 3. 准备其设备和许可证

**由人力资源操作。** 如果已为其岗位准备了套件，大部分内容都已完成。

1. 打开[{{nav.alm_onboarding_offboarding}}](app:/alm/altas-y-bajas)，进入 {{almint.tab_propuestas}} 选项卡。
2. 找到 Nuria 的套件，去掉她不需要的内容。
3. 点击 {{almint.confirmar_kit}}。

如果没有出现任何套件，管理层或 Ana 可以在[{{nav.alm}}](app:/alm)中手动分配：打开笔记本电脑，点击 {{alm.action_assign}}，然后选择她。详见[资产与许可证](manual:activos-y-licencias)。

## 4. 把她加入项目

**由 Ana 操作。**

1. 打开[项目](app:/projects)，点击项目名称。
2. 在 {{proyectos_ui.tab_equipo}} 中，点击 {{proyectos_ui.anadir_miembro}}。
3. 选择 Nuria、她的 {{proyectos_ui.rol}}，以及她投入多少时间比例。
4. 点击 {{proyectos_ui.confirmar_asignacion}}。
5. 给她第一个任务。任务要小一些：目的是让她了解你们的工作方式。如何创建见[您的任务](manual:tareas)。

> [!importante] 如果项目未激活，或 Nuria 不在其团队中，她就无法登记工时。

## 5. 第一天

**由 Nuria 操作。**

1. 用临时密码登录，并在[您的账户](manual:mi-cuenta)中修改。
2. 打开[{{nav.work_dashboard}}](app:/work-dashboard)。她的第一个任务在那里。
3. 打开[{{nav.my_equipment}}](app:/my-equipment)，确认她的笔记本电脑已显示。
4. 如果有需要签署的内容，打开 {{almint.tab_actas}}，点击 {{almint.ver_y_firmar}}，阅读后点击 {{almint.firmar}}。
5. 一天结束时，登记她的工时。方法见：[登记工时](manual:registrar-horas)。

## 6. 培训和技能

1. **人力资源**打开[{{nav.training}}](app:/training)，进入 {{training.enrollments}}，点击 {{training.inscribir}}，选择 Nuria 和她需要的课程。每门课程重复一次。
2. **Nuria** 打开[{{nav.skills}}](app:/skills)，点击 {{skills.gestionar_skills}}，记录她会做什么。这样其他项目就能找到她。
3. 如果她有证书可以证明，用 {{training.new_cert}} 把它保存到 {{training.certifications}}。

## 检查结果

- Nuria 用自己的密码登录。
- 在组织结构图中，她位于 Ana 名下。
- 她的笔记本电脑显示在她的设备中，并已签收。
- 登记工时时，项目出现在她的列表中。
- 她的整周工时会提交给 Ana 审批。

## 常见问题

### 没有出现适合她的套件

要么没有与其部门和岗位匹配的套件，要么已有人确认过。套件由管理层和人力资源在 {{almint.tab_kits}} 中创建。

### 她能登录应用，但看到的内容很少

员工角色就是这样。如果她要负责项目或协调人员，管理层需要更改其角色。每种角色的说明见[人员、角色与工作制](manual:admin-personas-y-permisos)。

### 她来自另一家公司

那就不是这样创建的。应从其供应商处登记，设置结束日期，并指定公司内部的负责人：见[供应商与分包商](manual:proveedores)。

### 有人离职时呢？

在[{{nav.alm_onboarding_offboarding}}](app:/alm/altas-y-bajas)中安排离职。当天会关闭其账户、释放其许可证，并要求其归还设备。
