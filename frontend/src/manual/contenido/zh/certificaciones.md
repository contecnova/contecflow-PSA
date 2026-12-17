---
titulo: 认证与合规
resumen: 准备 ISO 27001 等认证，汇集证据，让一切就绪地迎接审核。
---
## 开始之前

- 查看：管理层、项目经理、团队负责人和人力资源。
- 管理方案、证据和证书：管理层和项目经理。
- 审核和测试控制：管理层、项目经理和团队负责人。

以下四个词会反复出现：

| 词语 | 含义 |
|---|---|
| 方案 | 获得或维持一项认证的全部工作 |
| 控制 | 标准要求的一项措施，例如检查谁有权访问什么 |
| 证据 | 证明措施已落实的材料：文档、记录或截图 |
| 适用性声明 | 控制项清单，列明适用的控制项，以及其余控制项为何被排除 |

## 开始一项认证

Ana 在为公司准备 ISO 27001。

1. 打开[认证](app:/certificaciones)，进入 {{cert.tab_programas}} 选项卡。
2. 点击 {{cert.desde_plantilla}}。
3. 选择 {{cert.plantilla}}，并填写 {{cert.empresa_en_documentos}}。
4. 填写 {{cert.fecha_inicio}} 的日期、{{cert.responsable}} 和 {{cert.patrocinador}}。
5. 点击 {{cert.generar}}。

系统会一次性创建认证方案、一个已分配好任务的项目、控制项清单和初始文档。

![认证方案](captura:certificaciones-programas)

> [!consejo] 请在上方的选择器中选择方案：其他选项卡将只显示该方案的内容。

点击计划的名称，可以更改其标准、范围或负责人。删除计划会同时移除其控制项和证据；项目会保留。

## 决定哪些控制适用

1. 打开 {{cert.tab_aplicabilidad}} 选项卡并点击某个控制。
2. 在 {{cert.aplica}} 中选择是或否。如果选否，请填写 {{cert.justificacion}}：审核员会要求提供。
3. 选择 {{cert.responsable}} 和 {{cert.implantacion}} 状态。点击 {{cert.guardar}}。
4. 实施完成后，由另一个人在 {{cert.pruebas}} 中测试，并点击 {{cert.registrar_prueba}}。

实施某项控制的人不能测试它。如果某个场所的做法不同，请使用 {{cert.crear_fila_de_sede}}。

使用 {{cert.vincular_tarea}} 可以将控制项与实施它的工作关联起来。

## 提供证据

1. 打开 {{cert.tab_evidencias}} 选项卡并点击 {{cert.evidencia_nueva}}。
2. 选择 {{cert.control}}，填写 {{cert.titulo}}，并说明证明材料在哪里：按标题搜索 {{cert.documento_id}}，或粘贴 {{cert.enlace}}。
3. 填写何时 {{cert.caduca}}。应用会提前提醒。
4. 点击 {{cert.guardar}}。

在 {{cert.tab_programas}} 中，{{cert.medir}} 会自动检查应用能够度量的控制项，并提供其证据。

点击某项证据可以阅读。只有手动登记的证据才能更正；由应用测量的证据不能改动。

## 迎接审核

1. 在 {{cert.tab_externos}} 中，通过 {{cert.entidad_nueva}} 登记公司，通过 {{cert.auditor_nuevo}} 登记人员。勾选 {{cert.nda}} 和 {{cert.independencia_declarada}}：缺少其中任何一项，都无法授予其访问权限。
2. 在 {{cert.tab_auditorias}} 中，点击 {{cert.auditoria_nueva}}，填写日期、公司和审核员。
3. 打开 {{cert.plan_agenda_muestras}}，填写时间安排以及对方要求查看的内容。
4. 通过 {{cert.conceder_acceso}} 授予访问：只读、有效数日，并记录其查阅的内容。请当场复制链接；之后不会再显示。
5. 在 {{cert.tab_programas}} 中，{{cert.paquete}} 会下载已汇集并签署的全部资料。

### 回应审核发现

1. 通过 {{cert.hallazgo_nuevo}} 记录每一项。
2. 点击 {{cert.accion_nueva}}，说明原因和计划，并指定负责人和日期。
3. 完成后点击 {{cert.marcar_hecha}}。由另一个人核实并点击 {{cert.eficaz}} 或 {{cert.no_eficaz}}。
4. 点击 {{cert.marcar_corregido}}，然后由另一个人点击 {{cert.cerrar_hallazgo}}。

### 保存证书

在 {{cert.tab_certificados}} 中点击 {{cert.certificado_nuevo}}。将 {{cert.proxima_auditoria}} 留空，系统会自动计算。

## 上报重大事件（NIS2）

如果公司受 NIS2 约束，期限从得知事件时起算：24 小时、72 小时和一个月。

1. 在 {{cert.tab_nis2}} 选项卡中点击 {{cert.incidente_nuevo}}。
2. 填写服务台 {{cert.ticket}} 的编号，或手动填写标题和日期。
3. 如属重大，勾选 {{cert.significativo}}，然后点击 {{cert.crear}}。三个计时器开始计时。
4. 通知主管机构后，打开该事件并通过 {{cert.registrar_envio}} 登记。

> [!ojo] 应用不会向主管机构发送任何内容：它只负责跟踪期限并保存您通报的内容。通报由您通过官方渠道完成。

在事件仍未关闭时，您可以编辑。请注意您得知事件的时间：三个期限都由此计算。

## 其他选项卡

- {{cert.tab_panel}}：还缺什么、什么即将到期、什么已延误。这是每周首先要看的一个。
- {{cert.tab_matriz}}：同一项控制可以满足多项标准。在这里可以看到每项标准您已完成多少。
- {{cert.tab_proveedores}}：通过 {{cert.proveedor_nuevo}} 评估那些一旦出问题可能使您的业务停摆的供应商。
- {{cert.tab_catalogo}}：标准及其控制项。由管理层修改。{{cert.importar_texto}} 要求您持有该标准的许可。

提醒和期限可在[设置 › 认证](app:/settings/certificaciones)中调整。

## 遇到问题时

| 您看到的情况 | 处理方法 |
|---|---|
| {{cert.elige_programa}} | 在上方的选择器中选择 |
| {{cert.justificacion_obligatoria}} | 请填写为什么该控制不适用于你们 |
| 证据不计入 | 如果是文档，必须已获批准。同时检查是否已过期 |
| 无法授予审核员访问权限 | 缺少保密协议、独立性声明，或不在其日期范围内 |
| 无法确认某项措施有效 | 该措施是您自己执行的：请另一位同事来确认 |
