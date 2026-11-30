"""Textos de salida del índice de conocimiento y las preguntas con cita (F2, 30-11-2026, docs/DOCUMENTOS.md §17-§20).

Bloque propio de `textos_de_salida.TEXTOS` (se fusiona al importarlo). es/en/zh obligatorios.

F5 (30-11-2026, docs/DOCUMENTOS.md §27): las respuestas del portal de clientes salen en el idioma del
cliente, así que los textos que llegan a una respuesta (abstención, extractos, citas, niveles y el
segundo de los medios) tienen también los otros idiomas del portal (de, fr, it, pl, pt).
"""

TEXTOS_CONOCIMIENTO: dict = {
    "conocimiento.abstencion": {
        "es": "No tengo información suficiente en los documentos que puedes ver para responder a eso.",
        "en": "I don't have enough information in the documents you can see to answer that.",
        "zh": "在你可查看的文档中，我没有足够的信息来回答这个问题。",
        "de": "In den Dokumenten, die du sehen kannst, finde ich nicht genug Informationen, um das zu beantworten.",
        "fr": "Je n’ai pas assez d’informations dans les documents que vous pouvez consulter pour répondre.",
        "it": "Non ho informazioni sufficienti nei documenti che puoi vedere per rispondere.",
        "pl": "W dokumentach, które możesz zobaczyć, nie ma wystarczających informacji, by na to odpowiedzieć.",
        "pt": "Não tenho informação suficiente nos documentos que pode ver para responder a isso.",
    },
    # F5: portal de clientes (solo lo publicado para el cliente).
    "conocimiento.abstencion_portal": {
        "es": "No encuentro información suficiente en lo publicado para ti (base de conocimiento, wiki y documentos del portal).",
        "en": "I can’t find enough information in what is published for you (knowledge base, wiki and portal documents).",
        "zh": "在为你发布的内容（知识库、Wiki 和门户文档）中，我找不到足够的信息。",
        "de": "In den für dich veröffentlichten Inhalten (Wissensdatenbank, Wiki und Portaldokumente) finde ich nicht genug Informationen.",
        "fr": "Je ne trouve pas assez d’informations dans ce qui est publié pour vous (base de connaissances, wiki et documents du portail).",
        "it": "Non trovo informazioni sufficienti in ciò che è pubblicato per te (base di conoscenza, wiki e documenti del portale).",
        "pl": "Nie znajduję wystarczających informacji w treściach opublikowanych dla Ciebie (baza wiedzy, wiki i dokumenty portalu).",
        "pt": "Não encontro informação suficiente no que foi publicado para si (base de conhecimento, wiki e documentos do portal).",
    },
    "conocimiento.solo_extractos": {
        "es": "Las fuentes son «{nivel}» y no hay un proveedor de IA local: no se redacta respuesta. "
              "Estos son los fragmentos más pertinentes, con su cita:",
        "en": "The sources are «{nivel}» and there is no local AI provider: no answer is written. "
              "These are the most relevant passages, with their citation:",
        "zh": "来源密级为「{nivel}」，且没有本地 AI 提供商：不生成回答。以下是最相关的段落及其引用：",
        "de": "Die Quellen sind «{nivel}» und es gibt keinen lokalen KI-Anbieter: Es wird keine Antwort verfasst. "
              "Das sind die relevantesten Abschnitte mit ihrer Quelle:",
        "fr": "Les sources sont «{nivel}» et il n’y a pas de fournisseur d’IA local : aucune réponse n’est rédigée. "
              "Voici les passages les plus pertinents, avec leur référence :",
        "it": "Le fonti sono «{nivel}» e non c’è un fornitore di IA locale: non viene redatta una risposta. "
              "Ecco i passaggi più pertinenti, con la loro citazione:",
        "pl": "Źródła mają poziom «{nivel}» i nie ma lokalnego dostawcy AI: odpowiedź nie jest redagowana. "
              "Oto najtrafniejsze fragmenty wraz ze źródłem:",
        "pt": "As fontes são «{nivel}» e não há um fornecedor de IA local: não se redige resposta. "
              "Estes são os excertos mais pertinentes, com a sua citação:",
    },
    "conocimiento.sin_ia": {
        "es": "La IA no está disponible ahora mismo. Estos son los fragmentos más pertinentes, con su cita:",
        "en": "AI is not available right now. These are the most relevant passages, with their citation:",
        "zh": "AI 当前不可用。以下是最相关的段落及其引用：",
        "de": "Die KI ist gerade nicht verfügbar. Das sind die relevantesten Abschnitte mit ihrer Quelle:",
        "fr": "L’IA n’est pas disponible pour le moment. Voici les passages les plus pertinents, avec leur référence :",
        "it": "L’IA non è disponibile ora. Ecco i passaggi più pertinenti, con la loro citazione:",
        "pl": "AI jest teraz niedostępna. Oto najtrafniejsze fragmenty wraz ze źródłem:",
        "pt": "A IA não está disponível neste momento. Estes são os excertos mais pertinentes, com a sua citação:",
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
        "de": "[{n}] {titulo}, Version {version}{pagina}", "fr": "[{n}] {titulo}, version {version}{pagina}",
        "it": "[{n}] {titulo}, versione {version}{pagina}", "pl": "[{n}] {titulo}, wersja {version}{pagina}",
        "pt": "[{n}] {titulo}, versão {version}{pagina}",
    },
    "conocimiento.cita_pagina": {"es": ", pág. {pagina}", "en": ", p. {pagina}", "zh": "，第 {pagina} 页",
                                 "de": ", S. {pagina}", "fr": ", p. {pagina}", "it": ", pag. {pagina}",
                                 "pl": ", s. {pagina}", "pt": ", pág. {pagina}"},
    "conocimiento.cita_parrafo": {"es": ", párr. {parrafo}", "en": ", para. {parrafo}", "zh": "，第 {parrafo} 段",
                                  "de": ", Abs. {parrafo}", "fr": ", § {parrafo}", "it": ", par. {parrafo}",
                                  "pl": ", akap. {parrafo}", "pt": ", parág. {parrafo}"},
    "conocimiento.cita_hoja": {"es": ", hoja {hoja}, fila {parrafo}", "en": ", sheet {hoja}, row {parrafo}",
                               "zh": "，工作表 {hoja}，第 {parrafo} 行", "de": ", Blatt {hoja}, Zeile {parrafo}",
                               "fr": ", feuille {hoja}, ligne {parrafo}", "it": ", foglio {hoja}, riga {parrafo}",
                               "pl": ", arkusz {hoja}, wiersz {parrafo}", "pt": ", folha {hoja}, linha {parrafo}"},
    # F5: medios transcritos (vídeo y audio): el momento citado.
    "conocimiento.cita_segundo": {"es": ", min. {momento}", "en": ", at {momento}", "zh": "，{momento} 处",
                                  "de": ", bei {momento}", "fr": ", à {momento}", "it": ", al {momento}",
                                  "pl": ", w {momento}", "pt": ", aos {momento}"},
    "conocimiento.nivel.publico": {"es": "público", "en": "public", "zh": "公开", "de": "öffentlich",
                                   "fr": "public", "it": "pubblico", "pl": "publiczny", "pt": "público"},
    "conocimiento.nivel.interno": {"es": "interno", "en": "internal", "zh": "内部", "de": "intern",
                                   "fr": "interne", "it": "interno", "pl": "wewnętrzny", "pt": "interno"},
    "conocimiento.nivel.confidencial": {"es": "confidencial", "en": "confidential", "zh": "机密", "de": "vertraulich",
                                        "fr": "confidentiel", "it": "riservato", "pl": "poufny", "pt": "confidencial"},
    "conocimiento.nivel.restringido": {"es": "restringido", "en": "restricted", "zh": "受限", "de": "eingeschränkt",
                                       "fr": "restreint", "it": "riservatissimo", "pl": "ograniczony",
                                       "pt": "restrito"},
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
