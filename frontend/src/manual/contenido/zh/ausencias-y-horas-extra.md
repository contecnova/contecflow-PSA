---
titulo: 缺勤与加班
resumen: 申请休假和假期、查看余额、申报加班，并对团队成员的申请作出决定。
---
## 开始之前

缺勤类型、您享有的天数以及由谁审批，都由您的公司决定。提交之前，页面会先显示这些信息。

## 申请休假

Luis 想休一周假。

1. 打开[缺勤](app:/absences)。您的余额显示在顶部。
2. 点击 {{aus.pedir_ausencia}}，选择 {{aus.tipo}}。
3. 在 {{aus.desde}} 中填写第一天，在 {{aus.hasta}} 中填写最后一天。如果某一天只休半天，请勾选相应的复选框。
4. 阅读 {{aus.vista_previa}}：计入多少天、还剩多少天、是否还有名额，以及由谁审批。
5. 点击 {{aus.pedir}}。

该缺勤会以 {{aus.estado_pending}} 状态显示在 {{aus.tab_mias}} 中。有人作出决定后，您会收到通知。

![Luis 的申请，以及提交后的结果](captura:ausencias-y-horas-extra-pedir)

## 申请几个小时

去看医生不必占用一整天。

1. 点击 {{aus.pedir_ausencia}}，选择类型。
2. 在 {{aus.pedir_por}} 中选择 {{aus.modo_horas}}。只有该类型允许时才会出现。
3. 填写 {{aus.hora_inicio}} 和 {{aus.hora_fin}}，然后点击 {{aus.pedir}}。落在您工作时间之外的小时不计入。

## 提交证明

有些缺勤需要提供文件。

1. 点击该缺勤的日期，将其打开。
2. 在 {{aus.documentos}} 中选择 {{aus.tipo_de_documento}}。
3. 点击 {{aus.adjuntar}}，然后选择文件。

健康类文件只有获得授权的人才能打开，系统会记录谁查看过。

## 修改或取消缺勤

在待审批状态下，点击 {{aus.editar}} 即可修改。要取消，请点击 {{aus.cancelar}} 并确认。已批准的缺勤只要尚未开始，同样可以取消。您的天数会退回余额。

## 申请加班

您可以在加班之前申请，也可以事后申报。

1. 打开[加班](app:/overtime)。
2. 选择 {{hext.fecha}} 和 {{hext.tipo}}。
3. 填写起止时间，或只填写 {{hext.horas}}。
4. 在 {{hext.compensacion}} 中，从公司提供的方式里选择您希望的补偿方式。
5. 说明 {{hext.motivo}}。
6. 查看 {{hext.vista_previa}}，然后点击 {{hext.enviar_peticion}}。

申请会显示在下方的 {{hext.mis_peticiones}} 中。待审批期间，您可以编辑或取消。

![加班表单](captura:ausencias-y-horas-extra-horas)

点击某个申请，可以查看其进展以及由谁作出决定。

## 对团队的申请作出决定

**由 Ana 以负责人身份操作。**

1. 在缺勤页面中打开 {{aus.tab_aprobar}}；在加班页面中打开 {{hext.tab_aprobar}}。
2. 核对信息。对于缺勤，您可以看到这几天还有谁缺席，以及团队人手是否会不足。
3. 对于加班，如果不批准全部小时，请调整 {{hext.horas_autorizadas}}。
4. 点击 {{aus.aprobar}}；或者填写备注后点击 {{aus.rechazar}}。申请人会收到决定。

要查看整月情况，请打开 {{aus.tab_equipo}}。只有负责人和人力资源能看到。私人缺勤不显示原因。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{aus.saldo_en_negativo}} | 您申请的天数超过了剩余天数。请缩短日期，或联系人力资源 |
| 按钮显示为 {{aus.pedir_en_espera}} | 那一天已没有名额。点击后您会进入排队，有人取消时轮到您 |
| 申请按钮无法点亮 | 缺少必填信息，或某项规则不允许：请阅读右侧栏 |
| {{hext.desactivadas}} | 您的公司不使用加班功能。由管理部门或人力资源启用 |
| {{hext.no_puedes_revisar}} | 需要由其他人决定 |
