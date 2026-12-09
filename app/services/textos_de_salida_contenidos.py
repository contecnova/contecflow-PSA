"""Contenidos que escribe el servidor, en es/en/zh (01-12-2026, cierre del punto 12d).

Medido (docs/auditoria/PENDIENTE.md §8, 12d): quedaban en castellano fijo
- el contenido de ejemplo que se copia a la empresa («Cargar ejemplos»): las políticas de gastos y
  de licencias, la regla de ausencias (turnos, flujo y cupo) y las etiquetas de la biblioteca de
  demanda; ahora se escribe en el IDIOMA DE LA EMPRESA (`formato_regional.idioma_de_salida`), y se
  sigue pudiendo editar como cualquier dato;
- el cuerpo del PR, el mensaje del commit, el estado del PR y el cambio ITSM de «Del ticket al PR»
  (los lee el equipo de la empresa en GitHub/GitLab y en el CAB: idioma de la empresa);
- las tarjetas de Slack/Teams (`integrations.EVENT_TEMPLATES`, `build_block_kit_message`: en inglés
  o castellano fijos; ahora en el idioma de la empresa, y la vista previa en el de quien la pide);
- las notas de adjuntos (guardados o rechazados) que los canales añaden al ticket;
- los avisos de la demanda (título por evento y estado de la solicitud);
- los formatos de exportación de paneles de BI.

Lo registra `textos_de_salida.py` (`TEXTOS.update`).
"""
from __future__ import annotations


def _g(prefijo: str, filas) -> dict[str, dict[str, str]]:
    return {f"{prefijo}.{clave}": {"es": es, "en": en, "zh": zh} for clave, es, en, zh in filas}


TEXTOS_CONTENIDOS: dict[str, dict[str, str]] = {
    # ── Ejemplos de ausencias (`ausencias/ejemplos.py`) ──
    **_g("ejemplo.ausencias", (
        ("politica", "Vacaciones: dos por día y turno, por orden de llegada",
         "Vacation: two per day and shift, first come first served", "休假：每天每班两人，先到先得"),
        ("politica_desc", "Como mucho dos personas de vacaciones a la vez en cada turno de cada día. La plaza es de "
         "quien la pide antes; si no queda, la petición espera y, cuando alguien cancela o le rechazan, pasa la "
         "siguiente y se avisa a la persona y al jefe de equipo.",
         "At most two people on vacation at the same time in each shift of each day. The slot goes to whoever "
         "asks first; if none is left, the request waits and, when someone cancels or is rejected, the next one "
         "moves up and the person and the team lead are notified.",
         "每天每个班次最多两人同时休假。名额先到先得；没有名额时申请进入等待，有人取消或被拒绝时，下一位递补，并通知本人和团队负责人。"),
        ("regla_cupo", "Cupo de vacaciones por turno", "Vacation quota per shift", "每班休假名额"),
        ("lista_de_espera", "No quedan plazas ese día y turno: entras en lista de espera",
         "No slots left that day and shift: you are on the waiting list", "当天该班次已无名额：您已进入等待名单"),
        ("flujo", "Ausencias: responsable y RRHH, informa al jefe de equipo",
         "Absences: manager and HR, inform the team lead", "缺勤：直属上级和人力资源审批，并通知团队负责人"),
        ("flujo_desc", "Ejemplo: actívalo y elígelo en el tipo «Vacaciones».",
         "Example: activate it and choose it in the «Vacation» type.", "示例：启用后在“休假”类型中选择它。"),
        ("paso_responsable", "Responsable", "Manager", "直属上级"),
        ("paso_rrhh", "RRHH", "HR", "人力资源"),
        ("paso_informar", "Informar al jefe de equipo", "Inform the team lead", "通知团队负责人"),
        ("turno_manana", "Mañana", "Morning", "早班"),
        ("turno_tarde", "Tarde", "Afternoon", "中班"),
        ("turno_noche", "Noche", "Night", "夜班"))),
    # ── Ejemplos de políticas de gastos (`politicas/dominios/gastos.py`) ──
    **_g("ejemplo.gastos", (
        ("tabla_comidas", "Comidas por asistente (país y ciudad)", "Meals per attendee (country and city)",
         "每位参与者餐费（国家和城市）"),
        ("tabla_comidas_desc", "Tope de una comida por asistente. La fila sin país vale para el resto.",
         "Cap for one meal per attendee. The row without a country applies to the rest.",
         "每位参与者一餐的上限。未填国家的行适用于其余情况。"),
        ("tabla_hotel", "Hotel por noche (país y ciudad)", "Hotel per night (country and city)", "每晚酒店（国家和城市）"),
        ("tabla_hotel_desc", "Tope de una noche de hotel.", "Cap for one hotel night.", "每晚酒店的上限。"),
        ("tabla_km", "Tarifa por km (país)", "Rate per km (country)", "每公里费率（国家）"),
        ("tabla_km_desc", "Importe por km de los gastos de kilometraje.", "Amount per km for mileage expenses.",
         "里程费用的每公里金额。"),
        ("pol_comidas", "Comidas: tope por asistente según país y ciudad", "Meals: cap per attendee by country and city",
         "餐费：按国家和城市的每人上限"),
        ("pol_comidas_desc", "Una comida puede costar por asistente hasta el valor de la tabla (p. ej. Polonia 120 PLN). "
         "Hasta un 20 % por encima pide un nivel más de aprobación; más del 20 %, dos y una explicación.",
         "A meal may cost per attendee up to the table value (e.g. Poland 120 PLN). Up to 20 % above asks for one "
         "more approval level; more than 20 %, two and an explanation.",
         "每位参与者的餐费可达表中数值（如波兰 120 PLN）。超出不超过 20% 需增加一级审批；超过 20% 需增加两级审批并说明原因。"),
        ("regla_comida_tabla", "Comida por encima de la tabla", "Meal above the table", "餐费超出表中上限"),
        ("msg_comida_20", "Explica por qué la comida supera el tope en más de un 20 %",
         "Explain why the meal is more than 20 % above the cap", "请说明餐费为何超出上限 20% 以上"),
        ("pol_justificantes", "Justificantes según importe", "Receipts by amount", "按金额要求的凭证"),
        ("pol_justificantes_desc", "Ticket o factura desde 30; factura desde 250; lista de asistentes en comidas de 3 o más.",
         "Receipt or invoice from 30; invoice from 250; attendee list for meals of 3 or more.",
         "30 起需小票或发票；250 起需发票；3 人及以上的餐费需参与者名单。"),
        ("regla_ticket_30", "Ticket o factura desde 30", "Receipt or invoice from 30", "30 起需小票或发票"),
        ("msg_ticket", "Adjunta el ticket o la factura", "Attach the receipt or the invoice", "请附上小票或发票"),
        ("regla_factura_250", "Factura desde 250", "Invoice from 250", "250 起需发票"),
        ("msg_factura", "Desde 250 hace falta la factura", "From 250 the invoice is required", "250 起必须提供发票"),
        ("regla_asistentes", "Lista de asistentes", "Attendee list", "参与者名单"),
        ("msg_asistentes", "Adjunta la lista de asistentes", "Attach the attendee list", "请附上参与者名单"),
        ("pol_viajes", "Viajes caros: informar a finanzas", "Expensive trips: inform finance", "高额差旅：通知财务"),
        ("pol_viajes_desc", "Viajes y alojamiento por encima de 1.000 se informan a finanzas (no paran el gasto).",
         "Travel and accommodation above 1,000 are reported to finance (they do not stop the expense).",
         "超过 1,000 的差旅和住宿会通知财务（不会阻止报销）。"),
        ("regla_viaje_1000", "Viaje por encima de 1.000", "Trip above 1,000", "差旅超过 1,000"),
        ("msg_viaje_1000", "Viaje por encima de 1.000", "Trip above 1,000", "差旅超过 1,000"),
        ("pol_hoteles", "Hoteles y fines de semana", "Hotels and weekends", "酒店和周末"),
        ("pol_hoteles_desc", "Hotel por encima de la tabla: hasta un 15 % se avisa; más, un nivel de aprobación. "
         "Comidas en fin de semana o festivo: hay que explicarlas.",
         "Hotel above the table: up to 15 % gives a warning; more, one approval level. Meals at weekends or on "
         "holidays: they must be explained.",
         "酒店超出表中上限：不超过 15% 给出提醒；超过则增加一级审批。周末或节假日的餐费需说明原因。"),
        ("regla_hotel_tabla", "Hotel por encima de la tabla", "Hotel above the table", "酒店超出表中上限"),
        ("msg_hotel_algo", "Hotel algo por encima de la tabla", "Hotel slightly above the table", "酒店略高于表中上限"),
        ("regla_finde", "Comida en fin de semana o festivo", "Meal at a weekend or on a holiday", "周末或节假日的餐费"),
        ("msg_finde", "Explica la comida en fin de semana o festivo", "Explain the meal at a weekend or on a holiday",
         "请说明周末或节假日的餐费"))),
    # ── Ejemplo de política de licencias (`politicas/dominios/licencias.py`) ──
    **_g("ejemplo.licencias", (
        ("politica", "Recuperar licencias sin uso", "Reclaim unused licences", "回收未使用的许可证"),
        ("politica_desc", "Ejemplo: más de 60 días sin uso (sin contar ausencias) con una fuente fiable → avisar, "
         "escalar y liberar con aprobación",
         "Example: more than 60 days unused (not counting absences) with a reliable source → notify, escalate and "
         "release with approval", "示例：可靠来源显示 60 天以上未使用（不含缺勤）→ 通知、升级并经审批后释放"),
        ("regla", "Sin uso en 60 días", "Unused for 60 days", "60 天未使用"))),
    # ── Biblioteca de demanda (`demanda/biblioteca.py`): etiquetas de quien decide y tareas ──
    **_g("ejemplo.demanda", (
        ("rol_direccion", "Dirección", "Management", "管理层"),
        ("rol_pm", "Jefe de proyecto", "Project manager", "项目经理"),
        ("rol_jefe", "Jefe de equipo", "Team lead", "团队负责人"),
        ("rol_rrhh", "RRHH", "HR", "人力资源"),
        ("su_responsable", "Responsable de quien pide", "Requester's manager", "申请人的直属上级"),
        ("tarea_alta_proveedor", "Dar de alta al proveedor aprobado", "Register the approved supplier",
         "登记已批准的供应商"))),
    # ── Avisos de la demanda (`demanda/avisos.py`) ──
    **_g("demanda.aviso", (
        ("submitted", "Solicitud {code} registrada", "Request {code} registered", "申请 {code} 已登记"),
        ("enter", "{code}: pasa a «{fase}»", "{code}: moves to «{fase}»", "{code}：进入“{fase}”"),
        ("decision", "{code}: nueva decisión en «{fase}»", "{code}: new decision in «{fase}»", "{code}：“{fase}”有新决定"),
        ("info_requested", "{code}: se necesita más información", "{code}: more information is needed",
         "{code}：需要更多信息"),
        ("sla_warning", "{code}: el plazo de «{fase}» está a punto de vencer", "{code}: the deadline of «{fase}» is about to expire",
         "{code}：“{fase}”的期限即将到期"),
        ("sla_breach", "{code}: plazo vencido en «{fase}»", "{code}: deadline missed in «{fase}»", "{code}：“{fase}”已逾期"),
        ("closed", "{code}: {estado}", "{code}: {estado}", "{code}：{estado}"),
        ("otro", "{code}", "{code}", "{code}"))),
    **_g("etiqueta.demanda_estado", (
        ("draft", "Borrador", "Draft", "草稿"), ("submitted", "Registrada", "Registered", "已登记"),
        ("in_progress", "En curso", "In progress", "进行中"), ("on_hold", "En espera", "On hold", "暂停"),
        ("pending_info", "Pendiente de información", "Waiting for information", "等待信息"),
        ("approved", "Aprobada", "Approved", "已批准"), ("rejected", "Rechazada", "Rejected", "已拒绝"),
        ("done", "Terminada", "Done", "已完成"), ("cancelled", "Cancelada", "Cancelled", "已取消"))),
    # ── «Del ticket al PR» (`ticket_a_pr/servicio.py`): PR, commit, estado del PR y cambio ITSM ──
    **_g("ticket_pr.pr", (
        ("intro", "Propuesta generada por el agente de código de {marca} («Del ticket al PR»).",
         "Proposal generated by the {marca} code agent («Ticket to PR»).", "由 {marca} 代码代理生成的提案（“从工单到 PR”）。"),
        ("origen", "Origen", "Source", "来源"),
        ("ejecucion", "Ejecución en la rama `{rama}` · motor `{motor}` (`{imagen}`) · modelo `{modelo}`",
         "Run on branch `{rama}` · engine `{motor}` (`{imagen}`) · model `{modelo}`", "在分支 `{rama}` 上运行 · 引擎 `{motor}`（`{imagen}`）· 模型 `{modelo}`"),
        ("plan_aprobado_el", "Plan aprobado por una persona el {fecha}", "Plan approved by a person on {fecha}",
         "计划已由人员于 {fecha} 批准"),
        ("cambio_en_cab", "Cambio ITSM **{numero}** en revisión del CAB.", "ITSM change **{numero}** under CAB review.",
         "ITSM 变更 **{numero}** 正在由 CAB 审查。"),
        ("cambio_se_vincula", "El cambio ITSM se vincula a continuación.", "The ITSM change is linked next.",
         "接下来将关联 ITSM 变更。"),
        ("bloqueo", "El merge queda bloqueado por el estado `{contexto}` hasta que el CAB lo apruebe. "
         "**{marca} nunca fusiona**: lo hace una persona.",
         "The merge is blocked by the `{contexto}` status until the CAB approves it. **{marca} never merges**: a "
         "person does.", "在 CAB 批准之前，合并会被 `{contexto}` 状态阻止。**{marca} 从不合并**：由人员完成合并。"),
        ("tests", "Tests del repositorio: {estado}", "Repository tests: {estado}", "仓库测试：{estado}"),
        ("tests_no", "no se han ejecutado", "not run", "未运行"),
        ("tests_pasan", "pasan", "pass", "通过"),
        ("tests_fallan", "FALLAN", "FAIL", "失败"),
        ("razonamiento", "Resumen del razonamiento", "Reasoning summary", "推理摘要"),
        ("plan", "Plan aprobado", "Approved plan", "已批准的计划"),
        ("ficheros", "Ficheros", "Files", "文件"),
        ("col_fichero", "Fichero", "File", "文件"),
        ("col_accion", "Acción", "Action", "操作"),
        ("col_anadidas", "Añadidas", "Added", "新增"),
        ("col_quitadas", "Quitadas", "Removed", "删除"),
        ("titulo", "[{marca}] {ref}: {titulo}", "[{marca}] {ref}: {titulo}", "[{marca}] {ref}：{titulo}"),
        ("arreglo_propuesto", "arreglo propuesto", "proposed fix", "建议的修复"),
        ("commit", "{titulo}\n\nEjecución de «Del ticket al PR» para {ref}. Plan aprobado por una persona.",
         "{titulo}\n\n«Ticket to PR» run for {ref}. Plan approved by a person.",
         "{titulo}\n\n针对 {ref} 的“从工单到 PR”运行。计划已由人员批准。"))),
    **_g("ticket_pr.accion", (
        ("create", "crear", "create", "新建"), ("update", "modificar", "update", "修改"),
        ("delete", "borrar", "delete", "删除"))),
    **_g("ticket_pr.estado_pr", (
        ("pendiente", "Pendiente de aprobación del CAB", "Waiting for CAB approval", "等待 CAB 批准"),
        ("aprobado", "Cambio {numero} aprobado por el CAB", "Change {numero} approved by the CAB", "变更 {numero} 已由 CAB 批准"),
        ("aprobado_sin_cambio", "Aprobado", "Approved", "已批准"),
        ("rechazado", "Cambio {numero} rechazado o cancelado", "Change {numero} rejected or cancelled",
         "变更 {numero} 已被拒绝或取消"),
        ("rechazado_sin_cambio", "Rechazado", "Rejected", "已拒绝"),
        ("cancelado", "Cancelado en {marca}", "Cancelled in {marca}", "已在 {marca} 中取消"))),
    # PENDIENTE 45: lo medido al bajar el código (log de la ejecución).
    **_g("ticket_pr.log", (
        ("descarga", "Código descargado ({modo}): {ficheros} ficheros, {mb} MB, {segundos} s",
         "Code downloaded ({modo}): {ficheros} files, {mb} MB, {segundos} s",
         "代码已下载（{modo}）：{ficheros} 个文件，{mb} MB，{segundos} 秒"),)),
    **_g("ticket_pr.cambio", (
        ("titulo", "[Agente] {ref}: {titulo}", "[Agent] {ref}: {titulo}", "[代理] {ref}：{titulo}"),
        ("descripcion", "PR {pr} propuesto por el agente de código («Del ticket al PR», para {ref}).\n"
         "Ficheros: {ficheros}, +{mas} -{menos}.\n\n{razonamiento}",
         "PR {pr} proposed by the code agent («Ticket to PR», for {ref}).\nFiles: {ficheros}, +{mas} -{menos}.\n\n"
         "{razonamiento}", "PR {pr} 由代码代理提出（“从工单到 PR”，针对 {ref}）。\n文件：{ficheros}，+{mas} -{menos}。\n\n{razonamiento}"),
        ("implementacion", "Revisar y fusionar el PR {pr} (lo fusiona una persona tras la aprobación del CAB; {marca} "
         "no fusiona).", "Review and merge PR {pr} (a person merges it after CAB approval; {marca} does not merge).",
         "审查并合并 PR {pr}（CAB 批准后由人员合并；{marca} 不会合并）。"),
        ("vuelta_atras", "Revertir el commit del PR {pr} (git revert) o cerrar el PR sin fusionar.",
         "Revert the commit of PR {pr} (git revert) or close the PR without merging.",
         "回滚 PR {pr} 的提交（git revert）或不合并直接关闭 PR。"),
        ("pruebas_pasan", "Tests del repositorio ejecutados en el contenedor: pasan.",
         "Repository tests run in the container: they pass.", "已在容器中运行仓库测试：通过。"),
        ("pruebas_fallan", "Tests del repositorio ejecutados en el contenedor: fallan.",
         "Repository tests run in the container: they fail.", "已在容器中运行仓库测试：失败。"),
        ("pruebas_sin", "Revisión del PR y tests del pipeline del repositorio.",
         "PR review and the repository pipeline tests.", "审查 PR 并运行仓库流水线测试。"))),
    # ── Tarjetas de Slack y Teams (`integrations.py`) ──
    **_g("slack.evento", (
        ("ticket_creado", "Nuevo ticket: {title}", "New ticket: {title}", "新工单：{title}"),
        ("ticket_resuelto", "Ticket resuelto: {title}", "Ticket resolved: {title}", "工单已解决：{title}"),
        ("proyecto", "Proyecto: {title}", "Project: {title}", "项目：{title}"),
        ("hito_aprobado", "Hito aprobado: {title}", "Milestone approved: {title}", "里程碑已批准：{title}"),
        ("factura_generada", "Factura generada: {title}", "Invoice generated: {title}", "已生成发票：{title}"),
        ("riesgo_alto", "Riesgo alto detectado: {title}", "High risk detected: {title}", "检测到高风险：{title}"),
        ("tarea_vencida", "Tarea vencida: {title}", "Overdue task: {title}", "任务已逾期：{title}"),
        ("cambio_aprobado", "Petición de cambio aprobada: {title}", "Change request approved: {title}",
         "变更请求已批准：{title}"),
        ("aprobacion_pendiente", "Aprobación pendiente: {title}", "Approval pending: {title}", "待审批：{title}"),
        ("generico", "{title}", "{title}", "{title}"))),
    **_g("slack.campo", (
        ("proyecto", "Proyecto", "Project", "项目"), ("prioridad", "Prioridad", "Priority", "优先级"),
        ("solicitante", "Solicitante", "Requester", "申请人"),
        ("tiempo_resolucion", "Tiempo de resolución", "Resolution time", "解决时间"),
        ("agente", "Agente", "Agent", "处理人"), ("estado_anterior", "Estado anterior", "Previous status", "原状态"),
        ("estado_nuevo", "Estado nuevo", "New status", "新状态"), ("responsable", "Jefe de proyecto", "Project manager", "项目经理"),
        ("importe", "Importe", "Amount", "金额"), ("cliente", "Cliente", "Customer", "客户"),
        ("impacto", "Impacto", "Impact", "影响"), ("asignado_a", "Asignado a", "Assigned to", "负责人"),
        ("vencia", "Vencía", "Was due", "原截止日期"), ("aprobado_por", "Aprobado por", "Approved by", "批准人"),
        ("tipo", "Tipo", "Type", "类型"), ("paso", "Paso", "Step", "步骤"), ("resumen", "Resumen", "Summary", "摘要"),
        ("recurso", "Elemento", "Item", "项目"), ("tarea", "Tarea", "Task", "任务"),
        ("fecha_limite", "Fecha límite", "Due date", "截止日期"), ("factura", "Factura", "Invoice", "发票"),
        ("pagada_el", "Pagada el", "Paid on", "付款日期"))),
    **_g("slack.tarjeta", (
        ("tarea_vencida", "Tarea vencida", "Task overdue", "任务已逾期"),
        ("ver_tarea", "Ver tarea", "View task", "查看任务"),
        ("actualizar_estado", "Actualizar estado", "Update status", "更新状态"),
        ("factura_pagada", "Factura pagada", "Invoice paid", "发票已付款"),
        ("aprobacion_requerida", "Aprobación requerida", "Approval required", "需要审批"),
        ("pide_aprobacion", "*{entidad}* enviado por *{quien}* necesita tu aprobación.",
         "*{entidad}* submitted by *{quien}* needs your approval.", "*{quien}* 提交的 *{entidad}* 需要您审批。"),
        ("aprobar", "Aprobar", "Approve", "批准"), ("rechazar", "Rechazar", "Reject", "拒绝"),
        ("aviso", "*Aviso de {marca}:* {mensaje}", "*{marca} notification:* {mensaje}", "*{marca} 通知：* {mensaje}"),
        ("evento_ocurrido", "Ha ocurrido un evento", "An event occurred", "发生了一个事件"),
        ("elemento", "Elemento", "Item", "项目"),
        ("tipo_no_soportado", "Tipo de integración no soportado", "Unsupported integration type", "不支持的集成类型"))),
    **_g("slack.ejemplo", (
        ("tarea", "Tarea de ejemplo", "Sample task", "示例任务"),
        ("proyecto", "Proyecto de ejemplo", "Sample project", "示例项目"),
        ("cliente", "Cliente de ejemplo", "Sample customer", "示例客户"),
        ("factura", "FAC-EJEMPLO", "INV-SAMPLE", "发票-示例"),
        ("evento", "Evento de ejemplo: {evento}", "Sample event: {evento}", "示例事件：{evento}"))),
    **_g("etiqueta.entidad", (
        ("expense", "Gasto", "Expense", "费用"), ("absence", "Ausencia", "Absence", "缺勤"),
        ("leave", "Ausencia", "Absence", "缺勤"), ("timesheet", "Parte de horas", "Timesheet", "工时表"),
        ("invoice", "Factura", "Invoice", "发票"), ("purchase", "Compra", "Purchase", "采购"),
        ("purchase_order", "Pedido de compra", "Purchase order", "采购订单"), ("project", "Proyecto", "Project", "项目"),
        ("milestone", "Hito", "Milestone", "里程碑"), ("change_request", "Petición de cambio", "Change request", "变更请求"),
        ("contract", "Contrato", "Contract", "合同"), ("document", "Documento", "Document", "文档"),
        ("task", "Tarea", "Task", "任务"), ("ticket", "Ticket", "Ticket", "工单"), ("budget", "Presupuesto", "Budget", "预算"),
        ("license_reclaim", "Recuperación de licencia", "License reclaim", "许可证回收"))),
    # ── Notas de adjuntos que los canales añaden al ticket ──
    "canal.adjunto": {"es": "[adjunto: {nombre}]", "en": "[attachment: {nombre}]", "zh": "[附件：{nombre}]"},
    "canal.adjunto_rechazado": {"es": "[adjunto rechazado ({motivo}): {nombre}]",
                                "en": "[attachment rejected ({motivo}): {nombre}]", "zh": "[附件被拒绝（{motivo}）：{nombre}]"},
    **_g("canal.motivo", (
        ("size", "tamaño", "size", "大小"), ("type", "tipo de fichero", "file type", "文件类型"),
        ("virus", "virus", "virus", "病毒"), ("owner", "destino no válido", "invalid target", "目标无效"))),
    "canal.cliente_externo": {"es": "Cliente externo", "en": "External customer", "zh": "外部客户"},
    "canal.cliente_externo_de": {"es": "Cliente externo ({nombre})", "en": "External customer ({nombre})",
                                 "zh": "外部客户（{nombre}）"},
    # ── Simulación de aprobaciones: quién aprobaría cuando no hay nadie (`approval_engine/workflows.py`) ──
    **_g("aprob.vista", (
        ("persona_no_disponible", "Persona no disponible", "Person not available", "人员不可用"),
        ("sin_activo", "{quien} (sin nadie activo)", "{quien} (nobody active)", "{quien}（无在职人员）"),
        ("falta_solicitante", "Responsable de quien pide (falta quien pide)", "Requester's manager (requester missing)",
         "申请人的直属上级（缺少申请人）"),
        ("sin_responsable", "Sin responsable asignado", "No manager assigned", "未指定直属上级"),
        ("sin_departamento", "Departamento sin definir", "Department not set", "未设置部门"))),
    # ── Cabeceras y valores de exportaciones (CSV/Excel) que salían técnicos o en inglés fijo ──
    **_g("export.col", (
        ("fecha", "Fecha", "Date", "日期"), ("persona", "Persona", "Person", "人员"), ("proyecto", "Proyecto", "Project", "项目"),
        ("tarea", "Tarea", "Task", "任务"), ("horas", "Horas", "Hours", "工时"), ("facturable", "Facturable", "Billable", "可计费"),
        ("aprobada", "Aprobada", "Approved", "已批准"), ("tarifa", "Tarifa por hora", "Hourly rate", "小时费率"),
        ("coste", "Coste", "Cost", "成本"), ("descripcion", "Descripción", "Description", "描述"),
        ("codigo", "Código", "Code", "编号"), ("nombre", "Nombre", "Name", "名称"), ("cliente", "Cliente", "Customer", "客户"),
        ("tipo", "Tipo", "Type", "类型"), ("estado", "Estado", "Status", "状态"), ("inicio", "Inicio", "Start", "开始"),
        ("fin_previsto", "Fin previsto", "Planned end", "计划结束"), ("responsable", "Jefe de proyecto", "Project manager", "项目经理"),
        ("presupuesto", "Presupuesto", "Budget", "预算"), ("importe_contrato", "Importe del contrato", "Contract amount", "合同金额"),
        ("moneda", "Moneda", "Currency", "币种"), ("semana", "Semana", "Week", "周"),
        ("horas_previstas", "Horas previstas", "Planned hours", "计划工时"), ("horas_reales", "Horas reales", "Actual hours", "实际工时"),
        ("horas_facturables", "Horas facturables", "Billable hours", "可计费工时"), ("ocupacion", "Ocupación %", "Utilisation %", "利用率 %"),
        ("facturable_pct", "Facturable %", "Billable %", "可计费 %"), ("correo", "Correo", "Email", "邮箱"),
        ("rol", "Rol", "Role", "角色"), ("capacidades_sensibles", "Capacidades sensibles", "Sensitive capabilities", "敏感权限"),
        ("mfa", "Doble factor", "Two-factor", "双重验证"), ("ultimo_acceso", "Último acceso", "Last sign-in", "最近登录"),
        ("revisor", "Revisor", "Reviewer", "审核人"), ("decision", "Decisión", "Decision", "决定"),
        ("comentario", "Comentario", "Comment", "备注"), ("decidido_por", "Decidido por", "Decided by", "决定人"),
        ("decidido_el", "Decidido el", "Decided on", "决定时间"), ("aplicado_el", "Aplicado el", "Applied on", "执行时间"),
        # PENDIENTE 36 (09-12-2026): versión legible de los asientos de cargos internos para el ERP.
        ("asiento", "Asiento", "Journal entry", "分录号"), ("documento", "Documento", "Document", "单据"),
        ("unidad", "Unidad", "Unit", "单位"), ("centro_de_coste", "Centro de coste", "Cost centre", "成本中心"),
        ("cuenta", "Cuenta", "Account", "科目"), ("debe", "Debe", "Debit", "借方"), ("haber", "Haber", "Credit", "贷方"))),
    # PENDIENTE 36: concepto del apunte (antes «Cargo interno {número} {periodo}» fijo) y estado del cargo.
    "interno.asiento.concepto": {"es": "Cargo interno {numero} {periodo}", "en": "Internal charge {numero} {periodo}",
                                 "zh": "内部结算 {numero} {periodo}"},
    **_g("interno.cargo_estado", (
        ("borrador", "Borrador", "Draft", "草稿"), ("por_aprobar", "Por aprobar", "Pending approval", "待审批"),
        ("emitido", "Emitido", "Issued", "已开具"), ("exportado", "Exportado", "Exported", "已导出"),
        ("anulado", "Anulado", "Cancelled", "已作废"))),
    "export.si": {"es": "Sí", "en": "Yes", "zh": "是"},
    "export.no": {"es": "No", "en": "No", "zh": "否"},
    **_g("etiqueta.recertificacion_decision", (
        ("pending", "Pendiente", "Pending", "待定"), ("keep", "Mantener", "Keep", "保留"),
        ("revoke", "Retirar", "Revoke", "撤销"), ("modify", "Modificar", "Modify", "修改"))),
    # ── Conector de BI de Office 365: resultados de la sincronización (antes, inglés y códigos fijos) ──
    **_g("bi.o365", (
        ("desactivado", "El conector está desactivado", "The connector is disabled", "连接器已停用"),
        ("sin_tenant", "Faltan el id del tenant o el id de la aplicación: complétalos en Configuración",
         "The tenant ID or the application ID is missing: complete them in Settings", "缺少租户 ID 或应用程序 ID：请在设置中填写"),
        ("fallo_autenticacion", "Microsoft rechazó la autenticación: {detalle}", "Microsoft rejected the authentication: {detalle}",
         "Microsoft 拒绝了身份验证：{detalle}"))),
    # ── Formatos de exportación de paneles de BI (`/bi/export/formats`) ──
    **_g("bi_export.formato", (
        ("excel", "Excel con gráficos", "Excel with charts", "带图表的 Excel"),
        ("excel_desc", "Resumen de KPIs, datos mensuales con totales por fórmula y gráficos",
         "KPI summary, monthly data with formula totals and charts", "KPI 摘要、带公式合计的月度数据和图表"),
        ("pptx", "PowerPoint", "PowerPoint", "PowerPoint"),
        ("pptx_desc", "Portada, KPIs y una diapositiva con gráfico por serie",
         "Cover, KPIs and one slide with a chart per series", "封面、KPI 以及每个序列一张图表幻灯片"))),
}
