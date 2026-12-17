---
titulo: 您的项目
resumen: 查看进展，测试我们交付的内容，签署需要您认可的事项，并提出变更。
---
## 开始之前

所有人都可以查看。签署、提出变更或查看预算需要权限，由您的联系人授予。您的权限在[{{portal:profile_title}}](portal:profile)的 {{portal:portal_perfil.mi_acceso}} 中。

## 了解进展

1. 打开[{{portal:pv.nav_proyecto}}](portal:proyecto)。您会看到哪些是 {{portal:pv.roadmap_entregado}}，哪些是 {{portal:pv.roadmap_en_curso}}，哪些是 {{portal:pv.roadmap_proximo}}。
2. 如果某次交付有 {{portal:pv.ver_demo}}，点击它可以看到实际运行的效果。
3. 再往下是 {{portal:pv.riesgos}}，用通俗的语言说明。
4. 如果您可以查看预算，请把 {{portal:pv.horas_consumidas}} 与计划工时对比，并查看 {{portal:pv.prevision_al_cierre}}。

![项目进展](captura:portal-proyecto-en-vivo)

每个里程碑和每次交付的日期在[{{portal:nav_roadmap}}](portal:roadmap)中。

点击某个里程碑或交付项，可以阅读其内容和日期。

## 测试交付内容

在把某项内容视为完成之前，我们请您先测试。示例：Acme Industries 的 Pedro García 检查销售门户。

1. 打开[{{portal:nav_uat}}](portal:uat)，点击待办的测试。
2. 点击 {{portal:portaladvanced.abrir_entorno}}。这是用于测试的副本：不会影响您的实际工作。
3. 逐一完成每个 {{portal:portaladvanced.casos_de_prueba}}，并标记为 {{portal:pas_tc_passed}} 或 {{portal:pas_tc_failed}}。
4. 如果有问题，点击 {{portal:portaladvanced.reportar_incidencia}}，说明您做了什么以及预期看到什么。
5. 在 {{portal:portaladvanced.notas_para_el_equipo}} 中写下您想补充的内容。
6. 点击 {{portal:pas_approve}}。如果您标记了任何不通过的项，按钮会变为 {{portal:pas_approve_with_notes}}。如果这样无法接受，请点击 {{portal:aus.rechazar}}。

> [!importante] 标记在提交结果时才会保存。如果中途退出，您需要重新标记。

您反馈的问题会保留在测试中并显示其状态：这样您就知道哪些已经修复。

## 签署审批

预算、变更、里程碑、会议纪要和上线都在同一个地方签署。

1. 打开[{{portal:pv.nav_aprobaciones}}](portal:aprobaciones)。在 {{portal:pv.pendientes}} 中是等待答复的事项，并附有截止日期。
2. 点击 {{portal:pv.aprobar}}。
3. 填写您的姓名和职位，并勾选复选框，表示您同意代表您的公司签署。
4. 点击 {{portal:pv.aprobar_y_firmar}}。

如果要拒绝，请点击 {{portal:pv.rechazar}} 并说明原因：团队会阅读并加以纠正。所有已决定的内容都保存在 {{portal:pv.historial}} 中，包括由谁在何时签署。

![待审批事项](captura:portal-proyecto-aprobaciones)

签署之前，请点击该请求阅读全文。已作出决定的请求会显示由谁签署。

## 提出新的需求

1. 打开[{{portal:nav_requests}}](portal:requests)，点击 {{portal:dem_nueva}}。
2. 选择 {{portal:dem_tipo}} 和 {{portal:dem_proyecto}}。
3. 填写 {{portal:dem_titulo}}，并完成必填字段。
4. 点击 {{portal:dem_enviar}}。如果缺少某些信息，可以 {{portal:dem_guardar_borrador}}，改天再继续。

打开申请后，您可以看到它进行到哪个阶段。您可以随时评论并附加文档。

| 您看到的情况 | 处理方法 |
|---|---|
| {{portal:dem_estado_pending_info}} | 点击 {{portal:dem_aportar_informacion}}，补全缺少的内容，然后点击 {{portal:dem_reenviar}} |
| 某一步显示 {{portal:dem_paso_pendiente_tuyo}} | 由您决定：批准、要求修改，或附上原因拒绝 |
| 您不再需要它 | 点击 {{portal:dem_retirar}} |

如果您看到 {{portal:dem_tab_clasicas}} 选项卡，里面是以往的请求。当我们给出价格和期限后，请点击 {{portal:portaladvanced.aprobar_presupuesto}} 或 {{portal:aus.rechazar}}。

## 为您最需要的事项投票

在[{{portal:pv.nav_votaciones}}](portal:votaciones)中是您公司的请求。对您最重要的请求点击投票按钮：这有助于我们安排工作。每人对每个请求有一票；再次点击则取消。

## 与团队会面

1. 打开[{{portal:ps.ag.nav}}](portal:reuniones)，进入 {{portal:ps.ag.pestana_reservar}} 选项卡。
2. 选择 {{portal:ps.ag.con_quien}} 和 {{portal:ps.ag.cuando}}，并填写 {{portal:ps.ag.motivo}}。
3. 点击 {{portal:ps.ag.reservar}}。在团队接受之前，状态为 {{portal:ps.ag.reserva_solicitada}}。

在 {{portal:ps.ag.pestana_pasadas}} 中，您可以看到每次会议所决定的事项及其任务。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| 无法签署审批 | 您缺少权限：请向您的联系人申请 |
| {{portal:pas_fr_empty_cannot}} | 请让您公司中有权限的人来操作 |
| {{portal:ps.ag.sin_huecos}} | 请选择其他人，或通过[{{portal:nav_messages}}](portal:messages)留言 |
| 看不到预算 | 如果您没有查看权限，这是正常的 |
