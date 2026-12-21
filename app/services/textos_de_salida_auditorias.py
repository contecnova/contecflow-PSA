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
    # En campo (PENDIENTE 37; docs/AUDITORIAS.md §17.4): la auditoría in situ que nace de una autoevaluación.
    "in_situ": (("Auditoría in situ planificada ({ref})", "On-site audit planned ({ref})", "已计划现场审核（{ref}）"),
                ("Nace de la autoevaluación {origen}. Prevista el {fecha}.",
                 "Arises from self-assessment {origen}. Planned on {fecha}.", "源自自我评估 {origen}。计划于 {fecha}。")),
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
    # F6 (30-11-2026, docs/AUDITORIAS.md §15.4)
    "sod.auditorias_proponer_programa__auditorias_aprobar_programa": (
        "Quien propone el programa de auditorías no debe aprobarlo",
        "Whoever proposes the audit programme must not approve it",
        "提出审核方案的人不得批准该方案"),
}

#: Nombre de esas reglas (PENDIENTE 95a, migración 379: `grc_sod_rules.nombre_clave`).
_SOD_NOMBRES = {
    "sod_nombre.auditorias_ser_auditado__auditorias_auditar": (
        "Independencia del auditor", "Auditor independence", "审核员独立性"),
    "sod_nombre.auditorias_ejecutar__auditorias_cerrar": (
        "Ejecución y cierre de auditorías", "Audit execution and closure", "审核执行与关闭"),
    "sod_nombre.auditorias_corregir__auditorias_cerrar_hallazgo": (
        "Corrección y cierre de hallazgos", "Finding correction and closure", "发现项纠正与关闭"),
    "sod_nombre.auditorias_hacer_accion__auditorias_verificar": (
        "Acción y verificación de eficacia", "Action and effectiveness check", "措施执行与有效性验证"),
    "sod_nombre.auditorias_disenar__auditorias_publicar": (
        "Diseño y publicación de formularios", "Form design and publishing", "表单设计与发布"),
    "sod_nombre.auditorias_proponer_programa__auditorias_aprobar_programa": (
        "Propuesta y aprobación del programa de auditorías", "Audit programme proposal and approval", "审核方案的提出与批准"),
}

TEXTOS_AUDITORIAS: dict[str, dict[str, str]] = {}
for _clave, ((_t_es, _t_en, _t_zh), (_c_es, _c_en, _c_zh)) in _AVISOS.items():
    TEXTOS_AUDITORIAS[f"aud.aviso.{_clave}"] = {"es": _t_es, "en": _t_en, "zh": _t_zh}
    TEXTOS_AUDITORIAS[f"aud.aviso.{_clave}_cuerpo"] = {"es": _c_es, "en": _c_en, "zh": _c_zh}
for _clave, (_es, _en, _zh) in _PDF.items():
    TEXTOS_AUDITORIAS[f"aud.pdf.{_clave}"] = {"es": _es, "en": _en, "zh": _zh}
for _clave, (_es, _en, _zh) in (_SOD | _SOD_NOMBRES).items():
    TEXTOS_AUDITORIAS[_clave] = {"es": _es, "en": _en, "zh": _zh}

# ── F5 (docs/AUDITORIAS.md §14): externos que ejecutan y autoevaluaciones por los portales ──
# Lo leen personas de fuera (auditor externo, contactos del proveedor y del cliente): 8 idiomas, los del portal.
_IDIOMAS_DEL_PORTAL = ("es", "en", "fr", "de", "it", "pt", "pl", "zh")
_EXTERNOS = {
    # Aviso a quien lleva la auditoría cuando la envía alguien de fuera (operador: es/en/zh bastan; van los 8).
    "aud.aviso.enviada_externo": (
        "Auditoría enviada por {quien} ({ref})", "Audit submitted by {quien} ({ref})",
        "Audit envoyé par {quien} ({ref})", "Audit von {quien} eingereicht ({ref})",
        "Audit inviato da {quien} ({ref})", "Auditoria enviada por {quien} ({ref})",
        "Audyt przesłany przez {quien} ({ref})", "{quien} 已提交审核（{ref}）"),
    "aud.aviso.enviada_externo_cuerpo": (
        "Nota: {nota}. Pendiente de revisar.", "Score: {nota}. Waiting for review.",
        "Note : {nota}. En attente de revue.", "Punktzahl: {nota}. Wartet auf Prüfung.",
        "Punteggio: {nota}. In attesa di revisione.", "Nota: {nota}. Aguarda revisão.",
        "Wynik: {nota}. Czeka na przegląd.", "得分：{nota}。等待审阅。"),
    # Aviso en la campana del contacto del proveedor o del cliente.
    "aud.aviso.autoevaluacion": (
        "Autoevaluación pendiente ({ref})", "Self-assessment to complete ({ref})",
        "Auto-évaluation à compléter ({ref})", "Selbstbewertung auszufüllen ({ref})",
        "Autovalutazione da completare ({ref})", "Autoavaliação por preencher ({ref})",
        "Samoocena do wypełnienia ({ref})", "待完成的自我评估（{ref}）"),
    "aud.aviso.autoevaluacion_cuerpo": (
        "Respóndela en el portal antes del {fecha}.", "Please answer it in the portal by {fecha}.",
        "Merci d'y répondre sur le portail avant le {fecha}.", "Bitte im Portal bis {fecha} beantworten.",
        "Rispondi sul portale entro il {fecha}.", "Responda no portal até {fecha}.",
        "Odpowiedz w portalu do {fecha}.", "请在 {fecha} 前在门户中填写。"),
    # Correos (el cuerpo es HTML; los datos llegan ya escapados).
    "aud.correo.acceso_asunto": (
        "{marca}: acceso a la auditoría {ref}", "{marca}: access to audit {ref}", "{marca} : accès à l'audit {ref}",
        "{marca}: Zugang zum Audit {ref}", "{marca}: accesso all'audit {ref}", "{marca}: acesso à auditoria {ref}",
        "{marca}: dostęp do audytu {ref}", "{marca}：审核 {ref} 的访问权限"),
    "aud.correo.acceso_cuerpo": (
        "<p>{marca} te da acceso a la auditoría <b>{ref}</b> hasta el {hasta}.</p><p><a href=\"{url}\">Abrir la auditoría</a></p><p>El enlace es personal: no lo reenvíes. Todo lo que consultes y hagas queda registrado.</p>",
        "<p>{marca} gives you access to audit <b>{ref}</b> until {hasta}.</p><p><a href=\"{url}\">Open the audit</a></p><p>The link is personal: do not forward it. Everything you view and do is logged.</p>",
        "<p>{marca} vous donne accès à l'audit <b>{ref}</b> jusqu'au {hasta}.</p><p><a href=\"{url}\">Ouvrir l'audit</a></p><p>Le lien est personnel : ne le transférez pas. Tout ce que vous consultez et faites est enregistré.</p>",
        "<p>{marca} gibt Ihnen bis {hasta} Zugang zum Audit <b>{ref}</b>.</p><p><a href=\"{url}\">Audit öffnen</a></p><p>Der Link ist persönlich: nicht weiterleiten. Alles, was Sie ansehen und tun, wird protokolliert.</p>",
        "<p>{marca} ti dà accesso all'audit <b>{ref}</b> fino al {hasta}.</p><p><a href=\"{url}\">Apri l'audit</a></p><p>Il link è personale: non inoltrarlo. Tutto ciò che consulti e fai viene registrato.</p>",
        "<p>{marca} dá-lhe acesso à auditoria <b>{ref}</b> até {hasta}.</p><p><a href=\"{url}\">Abrir a auditoria</a></p><p>A ligação é pessoal: não a reencaminhe. Tudo o que consultar e fizer fica registado.</p>",
        "<p>{marca} daje Ci dostęp do audytu <b>{ref}</b> do {hasta}.</p><p><a href=\"{url}\">Otwórz audyt</a></p><p>Link jest osobisty: nie przekazuj go dalej. Wszystko, co przeglądasz i robisz, jest rejestrowane.</p>",
        "<p>{marca} 授予您审核 <b>{ref}</b> 的访问权限，有效期至 {hasta}。</p><p><a href=\"{url}\">打开审核</a></p><p>该链接仅限本人使用，请勿转发。您查看和执行的所有操作都会被记录。</p>"),
    "aud.correo.codigo_asunto": (
        "{marca}: tu código de acceso", "{marca}: your access code", "{marca} : votre code d'accès",
        "{marca}: Ihr Zugangscode", "{marca}: il tuo codice di accesso", "{marca}: o seu código de acesso",
        "{marca}: Twój kod dostępu", "{marca}：您的访问代码"),
    "aud.correo.codigo_cuerpo": (
        "<p>Tu código es <b>{codigo}</b>. Vale {minutos} minutos y un solo uso.</p><p>Si no lo has pedido, ignora este correo.</p>",
        "<p>Your code is <b>{codigo}</b>. It is valid for {minutos} minutes and can be used once.</p><p>If you did not request it, ignore this email.</p>",
        "<p>Votre code est <b>{codigo}</b>. Il est valable {minutos} minutes et une seule fois.</p><p>Si vous ne l'avez pas demandé, ignorez ce message.</p>",
        "<p>Ihr Code lautet <b>{codigo}</b>. Er gilt {minutos} Minuten und nur einmal.</p><p>Wenn Sie ihn nicht angefordert haben, ignorieren Sie diese E-Mail.</p>",
        "<p>Il tuo codice è <b>{codigo}</b>. È valido {minutos} minuti e una sola volta.</p><p>Se non l'hai richiesto, ignora questa email.</p>",
        "<p>O seu código é <b>{codigo}</b>. É válido durante {minutos} minutos e uma única vez.</p><p>Se não o pediu, ignore este email.</p>",
        "<p>Twój kod to <b>{codigo}</b>. Jest ważny {minutos} minut i tylko raz.</p><p>Jeśli go nie prosiłeś, zignoruj tę wiadomość.</p>",
        "<p>您的代码是 <b>{codigo}</b>，{minutos} 分钟内有效，仅可使用一次。</p><p>如果不是您本人申请，请忽略此邮件。</p>"),
    "aud.correo.autoevaluacion_asunto": (
        "{marca}: autoevaluación {ref} pendiente", "{marca}: self-assessment {ref} to complete",
        "{marca} : auto-évaluation {ref} à compléter", "{marca}: Selbstbewertung {ref} auszufüllen",
        "{marca}: autovalutazione {ref} da completare", "{marca}: autoavaliação {ref} por preencher",
        "{marca}: samoocena {ref} do wypełnienia", "{marca}：待完成的自我评估 {ref}"),
    "aud.correo.autoevaluacion_cuerpo": (
        "<p>{marca} te pide responder la autoevaluación <b>{ref}</b> antes del {fecha}.</p><p><a href=\"{url}\">Abrir el portal</a></p>",
        "<p>{marca} asks you to answer self-assessment <b>{ref}</b> by {fecha}.</p><p><a href=\"{url}\">Open the portal</a></p>",
        "<p>{marca} vous demande de répondre à l'auto-évaluation <b>{ref}</b> avant le {fecha}.</p><p><a href=\"{url}\">Ouvrir le portail</a></p>",
        "<p>{marca} bittet Sie, die Selbstbewertung <b>{ref}</b> bis {fecha} zu beantworten.</p><p><a href=\"{url}\">Portal öffnen</a></p>",
        "<p>{marca} ti chiede di rispondere all'autovalutazione <b>{ref}</b> entro il {fecha}.</p><p><a href=\"{url}\">Apri il portale</a></p>",
        "<p>{marca} pede-lhe que responda à autoavaliação <b>{ref}</b> até {fecha}.</p><p><a href=\"{url}\">Abrir o portal</a></p>",
        "<p>{marca} prosi o wypełnienie samooceny <b>{ref}</b> do {fecha}.</p><p><a href=\"{url}\">Otwórz portal</a></p>",
        "<p>{marca} 请您在 {fecha} 前完成自我评估 <b>{ref}</b>。</p><p><a href=\"{url}\">打开门户</a></p>"),
}
for _clave, _textos in _EXTERNOS.items():
    TEXTOS_AUDITORIAS[_clave] = dict(zip(_IDIOMAS_DEL_PORTAL, _textos, strict=False))
