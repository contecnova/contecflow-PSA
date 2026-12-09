"""Textos de salida del gestor documental (F1, 30-11-2026, docs/DOCUMENTOS.md).

Bloque propio de `textos_de_salida.TEXTOS` (se fusiona al importarlo): avisos de la disposición
al fin de la retención y de la revisión periódica (`app/services/documentos/trabajos.py`).
"""

_AVISOS = {
    "disposicion_pendiente": (
        ("Retención vencida: «{titulo}»", "Retention expired: «{titulo}»", "保留期已到：「{titulo}」"),
        ("Han pasado {dias} días. Su tipo pide decidir: eliminar o conservar.",
         "{dias} days have passed. Its type requires a decision: delete or keep.",
         "已过 {dias} 天。其类型要求作出决定：删除或保留。")),
    "revision_vencida": (
        ("Toca revisar «{titulo}»", "«{titulo}» is due for review", "「{titulo}」需要审核"),
        ("La revisión periódica vencía el {fecha}. Revísalo y márcalo como revisado.",
         "The periodic review was due on {fecha}. Review it and mark it as reviewed.",
         "定期审核已于 {fecha} 到期。请审核并标记为已审核。")),
}

TEXTOS_DOCUMENTOS: dict = {}
for _clave, ((_t_es, _t_en, _t_zh), (_c_es, _c_en, _c_zh)) in _AVISOS.items():
    TEXTOS_DOCUMENTOS[f"documentos.aviso.{_clave}"] = {"es": _t_es, "en": _t_en, "zh": _t_zh}
    TEXTOS_DOCUMENTOS[f"documentos.aviso.{_clave}_cuerpo"] = {"es": _c_es, "en": _c_en, "zh": _c_zh}

# PENDIENTE 51 (09-12-2026, docs/portal/CHAT_DEL_PORTAL.md §12.1): títulos de los documentos del gestor con la
# grabación y la transcripción en el servidor de una llamada del portal (módulo `grabacion_portal`).
TEXTOS_DOCUMENTOS.update({
    "documentos.grabacion_portal.audio": {
        "es": "Grabación de llamada con cliente · {fecha} · ronda {ronda}",
        "en": "Client call recording · {fecha} · round {ronda}",
        "zh": "客户通话录音 · {fecha} · 第 {ronda} 轮"},
    "documentos.grabacion_portal.transcripcion": {
        "es": "Transcripción de llamada con cliente · {fecha} · ronda {ronda}",
        "en": "Client call transcript · {fecha} · round {ronda}",
        "zh": "客户通话转录 · {fecha} · 第 {ronda} 轮"},
})
