---
titulo: 培训与技能
resumen: 记录您会做什么，保存您的认证，并查看公司的课程。
---
## 开始之前

您在这里记录的内容，会用来为您推荐合适的项目。每个人维护自己的信息。人力资源和管理层负责维护目录，并可以更正所有人的信息。

## 在您的档案中添加技能

Luis 有三年 React 经验，希望记录下来。

1. 打开[技能](app:/skills)，找到您的卡片。
2. 点击 {{skills.gestionar_skills}}。
3. 在 {{skills.anadir_nuevo_skill}} 中，从列表里选择技能。
4. 选择等级：{{skills.nivel_basic}}、{{skills.level_intermediate}}、{{skills.level_advanced}} 或 {{skills.level_expert}}。
5. 填写 {{skills.anos_exp}}。
6. 如果您有证书可以证明，请勾选 {{skills.tiene_certificacion}} 并填写证书名称。
7. 点击添加按钮。

该技能会连同等级一起显示在您的卡片上。

![团队的技能](captura:formacion-y-habilidades-perfiles)

水平提高后，用新的等级再添加一次即可：不会重复。在 {{skills.tab_historial}} 中可以看到您的进步。要删除某项技能，点击它的叉号并确认。

> [!consejo] 请填写您现在的水平，而不是您希望达到的水平。如果您因此被分配到某个项目，就需要拿出真本事。

## 保存认证

1. 打开[培训](app:/training)，进入 {{training.certifications}} 选项卡。
2. 点击 {{training.new_cert}}。
3. 填写名称和颁发机构。
4. 填写获得日期；如果会过期，再填写 {{training.expires_at}}。
5. 如果可以在网上验证，请把网址粘贴到 {{training.url_verificacion}}。
6. 点击 {{training.anadir}}。

认证会出现在您的列表中。距离到期还有 60 天或更短时，页面顶部会出现提醒。续期后，点击铅笔图标编辑并修改日期。

![课程与认证](captura:formacion-y-habilidades-cursos)

## 查看课程

- 在 {{training.catalogo}} 中可以看到各门课程，包括提供方、课时和链接。
- 在 {{training.enrollments}} 中可以看到您正在参加的课程、状态和成绩。管理层、项目经理、团队负责人和人力资源可以看到所有人的记录。

想参加某门课程？请向您的负责人或人力资源提出。

### 为某人报名

**由管理层、项目经理、团队负责人和人力资源操作。**

1. 在 {{training.enrollments}} 中，点击 {{training.inscribir}}。
2. 选择人员、课程，以及（如果知道）开始日期。
3. 点击 {{training.inscribir}}。对方会在自己的列表中看到。

点击某门课程可以阅读完整内容，并查看已报名的人员。要登记某人的成绩、状态或日期，请使用 {{common.edit}}。如果是误报名，请使用 {{training.eliminar_inscripcion}}。

## 找到合适的人

**由人力资源和管理层操作。** Acme Industries 的一个项目需要懂 React 的人。

1. 打开[技能](app:/skills)，进入 {{skills.tab_staffing}} 选项卡。
2. 勾选 {{skills.skills_requeridos}}。可以勾选多项：这个人必须全部具备。
3. 选择 {{skills.nivel_minimo}}，然后点击搜索按钮。

系统会列出符合条件的人员，并显示他们的等级和经验年限。在安排某人之前，请先查看他是否有空档，见[团队与容量](manual:equipo-y-capacidad)。

{{skills.tab_matriz}} 选项卡一眼就能看到整个团队：每人一行，每项技能一列。可以看出某个人会做什么，以及哪些内容适合教给别人。

## 维护目录

**由人力资源和管理层操作。**

- **技能：** 在 {{skills.tab_catalogo}} 中，填写 {{skills.nombre_del_skill}}，选择 {{skills.category}}，然后点击 {{skills.anadir}}。
- **课程：** 在[培训](app:/training)中，点击 {{training.new_course}}，填写信息，然后点击 {{training.crear_curso}}。
- **他人的认证：** 点击 {{training.new_cert}}，并选择认证属于谁。

> [!ojo] 从目录中删除某项技能，也会把它从矩阵中删除。

如果某项技能的名称或类别有误，请点击 {{common.edit}}：无需删除。打开后可以看到谁具备该技能以及水平如何。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 列表中没有您的技能 | 请人力资源把它添加到目录 |
| 无法修改同事的技能 | 每个人只能修改自己的。请告诉他本人或人力资源 |
| 只看到卡片，没有选项卡 | 这是正常的：其余内容仅供人力资源和管理层使用 |
| {{skills.sin_recursos_para_estos_criterios}} | 降低最低等级，或去掉某项技能 |
| 验证链接保存不了 | 必须以 https:// 开头 |
