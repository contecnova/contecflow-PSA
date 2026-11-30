"""Textos de salida de Auditorías F2 (docs/AUDITORIAS.md §11), es/en/zh.

Bloque propio de `textos_de_salida.TEXTOS` (se fusiona al importarlo): avisos de la campana (auditoría
asignada, enviada para revisar, acción asignada), rótulos del informe PDF (`aud.pdf.*`) y la descripción de las
reglas SoD del módulo que se siembran en `grc_sod_rules` (`sod.auditorias_*`).
"""

_AVISOS = {
    "asignada": (("Auditoría asignada ({ref})", "Audit assigned ({ref})", "已分配审核（{ref}）"),
                 ("Prevista el {fecha}.", "Planned on {fecha}.", "计划于 {fecha}。")),
    "enviada": (("Auditoría enviada para revisar ({ref})", "Audit submitted for review ({ref})",
                 "审核已提交待审阅（{ref}）"),
                ("Nota: {nota}.", "Score: {nota}.", "得分：{nota}。")),
    "accion_asignada": (("Acción asignada ({ref})", "Action assigned ({ref})", "已分配措施（{ref}）"),
                        ("{titulo}. Plazo: {fecha}.", "{titulo}. Due: {fecha}.", "{titulo}。期限：{fecha}。")),
    # F3 (docs/AUDITORIAS.md §12): aviso previo del planificador y escalados (nivel = cuántas veces se ha escalado).
    "aviso_previo": (("Auditoría próxima ({ref})", "Upcoming audit ({ref})", "即将进行的审核（{ref}）"),
                     ("Prevista el {fecha}.", "Planned on {fecha}.", "计划于 {fecha}。")),
    "escalado_auditoria_vencida": (("Escalado: auditoría vencida ({ref})", "Escalation: overdue audit ({ref})",
                                    "升级：审核逾期（{ref}）"),
                                   ("Sigue sin hacer. Nivel de escalado {nivel}.",
                                    "Still not performed. Escalation level {nivel}.", "仍未执行。升级级别 {nivel}。")),
    "escalado_accion_vencida": (("Escalado: acción vencida ({ref})", "Escalation: overdue action ({ref})",
                                 "升级：措施逾期（{ref}）"),
                                ("De la auditoría {auditoria}. Nivel de escalado {nivel}.",
                                 "From audit {auditoria}. Escalation level {nivel}.", "来自审核 {auditoria}。升级级别 {nivel}。")),
    "escalado_nc_mayor": (("Escalado: no conformidad mayor abierta ({ref})",
                           "Escalation: open major nonconformity ({ref})", "升级：严重不符合项未关闭（{ref}）"),
                          ("De la auditoría {auditoria}. Nivel de escalado {nivel}.",
                           "From audit {auditoria}. Escalation level {nivel}.", "来自审核 {auditoria}。升级级别 {nivel}。")),
    "escalado_nota_roja": (("Escalado: auditoría en rojo ({ref})", "Escalation: audit in red ({ref})",
                            "升级：审核为红色（{ref}）"),
                           ("Semáforo rojo. Nivel de escalado {nivel}.", "Red traffic light. Escalation level {nivel}.",
                            "红色信号灯。升级级别 {nivel}。")),
    # F4 (docs/AUDITORIAS.md §13): lo hecho sin conexión que no se pudo aplicar queda como copia para resolver.
    "copia_sin_conexion": (("Trabajo sin conexión pendiente de resolver ({ref})",
                            "Offline work waiting to be resolved ({ref})", "离线工作待处理（{ref}）"),
                           ("Lo hecho sin conexión no se pudo aplicar (otra persona la tiene o cambió de estado): "
                            "está guardado como copia en la auditoría.",
                            "The offline work could not be applied (someone else holds the audit or its status "
                            "changed): it is saved as a copy on the audit.",
                            "离线完成的内容无法应用（审核被他人锁定或状态已变更）：已作为副本保存在该审核中。")),
}

_PDF = {
    "subtitulo": ("Informe de auditoría", "Audit report", "审核报告"),
    "col_seccion": ("Sección", "Section", "部分"),
    "col_pregunta": ("Pregunta", "Question", "问题"),
    "col_respuesta": ("Respuesta", "Answer", "回答"),
    "col_puntos": ("Puntos", "Points", "得分"),
    "col_resultado": ("Resultado", "Result", "结果"),
    "col_comentario": ("Comentario", "Comment", "备注"),
    "col_evidencias": ("Evidencias", "Evidence", "证据"),
    "col_hallazgo": ("Hallazgo", "Finding", "发现项"),
    "tipo": ("Tipo", "Type", "类型"),
    "estado": ("Estado", "Status", "状态"),
    "auditor": ("Auditor", "Auditor", "审核员"),
    "auditado": ("Auditado", "Auditee", "受审核方"),
    "ambito": ("Ámbito", "Scope", "范围"),
    "fechas": ("Fechas", "Dates", "日期"),
    "version": ("Versión del formulario", "Form version", "表单版本"),
    "firma_auditor": ("Firma del auditor", "Auditor signature", "审核员签名"),
    "firma_auditado": ("Firma del auditado", "Auditee signature", "受审核方签名"),
    "nota": ("Nota", "Score", "得分"),
    "semaforo": ("Semáforo", "Traffic light", "信号灯"),
    "conclusion": ("Conclusión", "Conclusion", "结论"),
    "respondidas": ("Respondidas", "Answered", "已回答"),
    "hallazgos": ("Hallazgos", "Findings", "发现项"),
    "acciones_abiertas": ("Acciones abiertas", "Open actions", "未完成措施"),
    "huella": ("Huella de las respuestas", "Answers fingerprint", "回答指纹"),
    "si": ("Sí", "Yes", "是"),
    "no": ("No", "No", "否"),
    "na": ("N/A", "N/A", "不适用"),
    "falla": ("Falla", "Fails", "不符合"),
    "cumple": ("Cumple", "Meets", "符合"),
    "adjunto": ("Adjunto", "Attached", "已附"),
    "ubicacion": ("Ubicación registrada", "Location recorded", "已记录位置"),
    "resp_ok": ("OK", "OK", "合格"),
    "resp_nok": ("NOK", "NOK", "不合格"),
    "resp_na": ("N/A", "N/A", "不适用"),
    "resp_si": ("Sí", "Yes", "是"),
    "resp_no": ("No", "No", "否"),
    "semaforo_verde": ("Verde", "Green", "绿色"),
    "semaforo_ambar": ("Ámbar", "Amber", "黄色"),
    "semaforo_rojo": ("Rojo", "Red", "红色"),
    "conclusion_favorable": ("Favorable", "Favourable", "合格"),
    "conclusion_con_condiciones": ("Con condiciones", "With conditions", "有条件"),
    "conclusion_desfavorable": ("Desfavorable", "Unfavourable", "不合格"),
    "estado_planificada": ("Planificada", "Planned", "已计划"),
    "estado_asignada": ("Asignada", "Assigned", "已分配"),
    "estado_en_curso": ("En curso", "In progress", "进行中"),
    "estado_enviada": ("Enviada", "Submitted", "已提交"),
    "estado_en_revision": ("En revisión", "Under review", "审阅中"),
    "estado_informe": ("Informe", "Report", "报告"),
    "estado_cerrada": ("Cerrada", "Closed", "已关闭"),
    "estado_anulada": ("Anulada", "Cancelled", "已作废"),
    "estado_vencida": ("Vencida", "Overdue", "已逾期"),
    "clasif_nc_mayor": ("NC mayor", "Major NC", "严重不符合"),
    "clasif_nc_menor": ("NC menor", "Minor NC", "轻微不符合"),
    "clasif_observacion": ("Observación", "Observation", "观察项"),
    "clasif_oportunidad": ("Oportunidad de mejora", "Improvement opportunity", "改进机会"),
    "clasif_buena_practica": ("Buena práctica", "Good practice", "良好实践"),
    "clasif_corregido_en_sitio": ("Corregido en el sitio", "Corrected on the spot", "现场已纠正"),
}

#: Reglas SoD del módulo (las siembra `grc_sod.DEFAULT_SOD_RULES`; la descripción va en el idioma de la empresa).
_SOD = {
    "sod.auditorias_ser_auditado__auditorias_auditar": (
        "Quien es responsable del ámbito auditado no debe auditarlo (si el tipo exige independencia)",
        "The owner of the audited scope must not audit it (when the audit type requires independence)",
        "被审核范围的负责人不得审核该范围（审核类型要求独立性时）"),
    "sod.auditorias_ejecutar__auditorias_cerrar": (
        "Quien ejecuta una auditoría no debe revisarla ni cerrarla (si el tipo exige independencia)",
        "Whoever performs an audit must not review or close it (when the audit type requires independence)",
        "执行审核的人不得审阅或关闭该审核（审核类型要求独立性时）"),
    "sod.auditorias_corregir__auditorias_cerrar_hallazgo": (
        "Quien corrige un hallazgo (o hace sus acciones) no debe cerrarlo",
        "Whoever corrects a finding (or performs its actions) must not close it",
        "纠正发现项（或执行其措施）的人不得关闭该发现项"),
    "sod.auditorias_hacer_accion__auditorias_verificar": (
        "Quien hace una acción no debe verificar su eficacia",
        "Whoever performs an action must not verify its effectiveness",
        "执行措施的人不得验证其有效性"),
    "sod.auditorias_disenar__auditorias_publicar": (
        "Quien diseña una plantilla de formulario no debe publicarla (si la empresa lo pide)",
        "Whoever designs a form template must not publish it (when the company requires it)",
        "设计表单模板的人不得发布该模板（公司要求时）"),
}

TEXTOS_AUDITORIAS: dict[str, dict[str, str]] = {}
for _clave, ((_t_es, _t_en, _t_zh), (_c_es, _c_en, _c_zh)) in _AVISOS.items():
    TEXTOS_AUDITORIAS[f"aud.aviso.{_clave}"] = {"es": _t_es, "en": _t_en, "zh": _t_zh}
    TEXTOS_AUDITORIAS[f"aud.aviso.{_clave}_cuerpo"] = {"es": _c_es, "en": _c_en, "zh": _c_zh}
for _clave, (_es, _en, _zh) in _PDF.items():
    TEXTOS_AUDITORIAS[f"aud.pdf.{_clave}"] = {"es": _es, "en": _en, "zh": _zh}
for _clave, (_es, _en, _zh) in _SOD.items():
    TEXTOS_AUDITORIAS[_clave] = {"es": _es, "en": _en, "zh": _zh}
