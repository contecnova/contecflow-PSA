"""Textos de salida del índice de conocimiento y las preguntas con cita (F2, 30-11-2026, docs/DOCUMENTOS.md §17-§20).

Bloque propio de `textos_de_salida.TEXTOS` (se fusiona al importarlo). es/en/zh obligatorios.
"""

TEXTOS_CONOCIMIENTO: dict = {
    "conocimiento.abstencion": {
        "es": "No tengo información suficiente en los documentos que puedes ver para responder a eso.",
        "en": "I don't have enough information in the documents you can see to answer that.",
        "zh": "在你可查看的文档中，我没有足够的信息来回答这个问题。",
    },
    "conocimiento.solo_extractos": {
        "es": "Las fuentes son «{nivel}» y no hay un proveedor de IA local: no se redacta respuesta. "
              "Estos son los fragmentos más pertinentes, con su cita:",
        "en": "The sources are «{nivel}» and there is no local AI provider: no answer is written. "
              "These are the most relevant passages, with their citation:",
        "zh": "来源密级为「{nivel}」，且没有本地 AI 提供商：不生成回答。以下是最相关的段落及其引用：",
    },
    "conocimiento.sin_ia": {
        "es": "La IA no está disponible ahora mismo. Estos son los fragmentos más pertinentes, con su cita:",
        "en": "AI is not available right now. These are the most relevant passages, with their citation:",
        "zh": "AI 当前不可用。以下是最相关的段落及其引用：",
    },
    "conocimiento.retenido_para_ia": {
        "es": "La respuesta sale de documentos «{nivel}», que no pueden enviarse a un proveedor de IA externo. "
              "Ábrela en Documentos (pregunta {pregunta_id}); aquí solo van las citas.",
        "en": "The answer comes from «{nivel}» documents, which cannot be sent to an external AI provider. "
              "Open it in Documents (question {pregunta_id}); only the citations are given here.",
        "zh": "回答来自「{nivel}」文档，这些文档不能发送给外部 AI 提供商。请在“文档”中打开（问题 {pregunta_id}）；此处仅提供引用。",
    },
    "conocimiento.cita": {
        "es": "[{n}] {titulo}, versión {version}{pagina}",
        "en": "[{n}] {titulo}, version {version}{pagina}",
        "zh": "[{n}] {titulo}，版本 {version}{pagina}",
    },
    "conocimiento.cita_pagina": {"es": ", pág. {pagina}", "en": ", p. {pagina}", "zh": "，第 {pagina} 页"},
    "conocimiento.cita_parrafo": {"es": ", párr. {parrafo}", "en": ", para. {parrafo}", "zh": "，第 {parrafo} 段"},
    "conocimiento.cita_hoja": {"es": ", hoja {hoja}, fila {parrafo}", "en": ", sheet {hoja}, row {parrafo}",
                               "zh": "，工作表 {hoja}，第 {parrafo} 行"},
    "conocimiento.nivel.publico": {"es": "público", "en": "public", "zh": "公开"},
    "conocimiento.nivel.interno": {"es": "interno", "en": "internal", "zh": "内部"},
    "conocimiento.nivel.confidencial": {"es": "confidencial", "en": "confidential", "zh": "机密"},
    "conocimiento.nivel.restringido": {"es": "restringido", "en": "restricted", "zh": "受限"},
    # Herramientas de Nexus (`ai_chat/tool_execution/documentos.py`).
    "ia_tool.conocimiento_consulta_vacia": {
        "es": "Indica qué buscar en los documentos.", "en": "Say what to look for in the documents.",
        "zh": "请说明要在文档中搜索什么。",
    },
    "ia_tool.conocimiento_pregunta_vacia": {
        "es": "Indica la pregunta sobre los documentos.", "en": "Give the question about the documents.",
        "zh": "请提供关于文档的问题。",
    },
    "ia_tool.conocimiento_cita": {
        "es": "Cita cada dato con su fuente [n] (documento, versión y página) tal como viene en «citas»; si «abstencion» es true, dilo así.",
        "en": "Cite each fact with its source [n] (document, version and page) exactly as given in «citas»; if «abstencion» is true, say so.",
        "zh": "请按「citas」中给出的方式为每条信息注明来源 [n]（文档、版本和页码）；如果「abstencion」为 true，请如实说明。",
    },
}
