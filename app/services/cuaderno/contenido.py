"""Contenido de una página: el JSON del editor (ProseMirror/TipTap) y lo que se saca de él.

El servidor nunca guarda HTML del navegador: guarda el JSON, lo valida (tipos
de nodo y marca conocidos, profundidad, tamaño, enlaces http/https/mailto o
rutas propias, imágenes solo de adjuntos del cuaderno) y de él saca:

- el texto plano (búsqueda en el cuaderno y en la búsqueda global);
- las casillas de tarea (`taskItem`: hecha, fecha, aviso) y las etiquetas
  (`noteTag`, con el texto del párrafo que etiquetan) → `notebook_items`;
- los enlaces vivos (`objectRef` con `#`, `mention` con `@`) → `notebook_links`;
- el Markdown y el PDF de las exportaciones.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from typing import Any, Iterable, Optional

from app.core.codigos_de_error import error
import io

NODOS = {
    "doc", "paragraph", "text", "heading", "bulletList", "orderedList", "listItem", "blockquote", "codeBlock",
    "horizontalRule", "hardBreak", "taskList", "taskItem", "table", "tableRow", "tableHeader", "tableCell",
    "image", "mention", "objectRef", "noteTag",
}
MARCAS = {"bold", "italic", "strike", "code", "underline", "link", "highlight"}
TIPOS_DE_OBJETO = ("task", "ticket", "project", "client", "demand", "proposal", "event", "user")
PROFUNDIDAD_MAXIMA = 40
_ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
_UUID = re.compile(r"^[A-Za-z0-9-]{1,36}$")
_HREF = re.compile(r"^(https?://|mailto:|/)", re.I)
_SRC = re.compile(r"^/api/v1/notebook/attachments/[A-Za-z0-9-]{1,36}/file$")
_COLOR = re.compile(r"^(yellow|green|blue|pink|purple|orange|red)$")

DOC_VACIO = {"type": "doc", "content": [{"type": "paragraph"}]}


def _max_bytes() -> int:
    from app.core.config import settings
    return int(getattr(settings, "CUADERNO_PAGE_MAX_BYTES", 2 * 1024 * 1024) or 2 * 1024 * 1024)


def _fecha(valor) -> Optional[date]:
    if not valor:
        return None
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return None


def _instante(valor) -> Optional[datetime]:
    if not valor:
        return None
    try:
        v = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    except ValueError:
        return None
    return v if v.tzinfo else v.replace(tzinfo=timezone.utc)


def _limpiar_marcas(marcas) -> list:
    salida = []
    for m in marcas or []:
        if not isinstance(m, dict) or m.get("type") not in MARCAS:
            continue
        attrs = m.get("attrs") if isinstance(m.get("attrs"), dict) else {}
        if m["type"] == "link":
            href = str(attrs.get("href") or "")
            if not _HREF.match(href) or len(href) > 2000:
                continue
            salida.append({"type": "link", "attrs": {"href": href, "target": "_blank",
                                                    "rel": "noopener noreferrer nofollow"}})
        elif m["type"] == "highlight":
            color = attrs.get("color")
            salida.append({"type": "highlight", "attrs": {"color": color}} if color and _COLOR.match(str(color))
                          else {"type": "highlight"})
        else:
            salida.append({"type": m["type"]})
    return salida


def _attrs_titulo(a: dict) -> dict:
    nivel = a.get("level")
    return {"level": nivel if nivel in (1, 2, 3, 4) else 2}


def _attrs_lista_numerada(a: dict) -> dict:
    inicio = a.get("start")
    return {"start": inicio if isinstance(inicio, int) and 0 < inicio < 100000 else 1}


def _attrs_codigo(a: dict) -> dict:
    lengua = a.get("language")
    return {"language": str(lengua)[:30] if lengua else None}


def _attrs_casilla(a: dict) -> dict:
    vence, aviso = _fecha(a.get("due")), _instante(a.get("remind"))
    return {"checked": bool(a.get("checked")),
            "bid": a.get("bid") if isinstance(a.get("bid"), str) and _ID.match(a["bid"]) else None,
            "due": str(vence) if vence else None,
            "remind": aviso.isoformat() if aviso else None}


def _attrs_celda(a: dict) -> dict:
    cs, rs = a.get("colspan"), a.get("rowspan")
    return {"colspan": cs if isinstance(cs, int) and 0 < cs < 50 else 1,
            "rowspan": rs if isinstance(rs, int) and 0 < rs < 500 else 1, "colwidth": None}


def _attrs_imagen(a: dict) -> Optional[dict]:
    src = str(a.get("src") or "")
    if not _SRC.match(src):
        return None
    return {"src": src, "alt": str(a.get("alt") or "")[:300] or None, "title": None}


def _id_valido(a: dict) -> bool:
    return isinstance(a.get("id"), str) and bool(_UUID.match(a["id"]))


def _attrs_mencion(a: dict) -> Optional[dict]:
    if not _id_valido(a):
        return None
    return {"id": a["id"], "label": str(a.get("label") or "")[:200]}


def _attrs_objeto(a: dict) -> Optional[dict]:
    if a.get("type") not in TIPOS_DE_OBJETO or not _id_valido(a):
        return None
    return {"type": a["type"], "id": a["id"], "label": str(a.get("label") or "")[:200]}


def _attrs_etiqueta(a: dict) -> Optional[dict]:
    clave = str(a.get("key") or "")
    if not re.match(r"^[a-z][a-z0-9_]{0,39}$", clave):
        return None
    return {"key": clave}


#: Los nodos con atributos y quién los limpia; el resto de nodos no lleva atributos.
_ATRIBUTOS_POR_NODO = {
    "heading": _attrs_titulo,
    "orderedList": _attrs_lista_numerada,
    "codeBlock": _attrs_codigo,
    "taskItem": _attrs_casilla,
    "tableCell": _attrs_celda,
    "tableHeader": _attrs_celda,
    "image": _attrs_imagen,
    "mention": _attrs_mencion,
    "objectRef": _attrs_objeto,
    "noteTag": _attrs_etiqueta,
}


def _attrs(tipo: str, attrs: dict) -> Optional[dict]:
    """Atributos permitidos de cada nodo (lo demás se descarta)."""
    limpiar = _ATRIBUTOS_POR_NODO.get(tipo)
    return limpiar(attrs if isinstance(attrs, dict) else {}) if limpiar else None


def _limpiar(nodo: Any, profundidad: int) -> Optional[dict]:
    if profundidad > PROFUNDIDAD_MAXIMA:
        raise error(422, "cuaderno_contenido_no_valido", motivo="profundidad")
    if not isinstance(nodo, dict) or nodo.get("type") not in NODOS:
        return None
    tipo = nodo["type"]
    if tipo == "text":
        texto = nodo.get("text")
        if not isinstance(texto, str) or not texto:
            return None
        salida = {"type": "text", "text": texto}
        marcas = _limpiar_marcas(nodo.get("marks"))
        if marcas:
            salida["marks"] = marcas
        return salida
    salida: dict = {"type": tipo}
    attrs = _attrs(tipo, nodo.get("attrs") or {})
    if tipo in ("image", "mention", "objectRef", "noteTag") and attrs is None:
        return None
    if attrs is not None:
        salida["attrs"] = attrs
    hijos = [h for h in (_limpiar(x, profundidad + 1) for x in (nodo.get("content") or [])
                         if isinstance(nodo.get("content"), list)) if h is not None]
    if hijos:
        salida["content"] = hijos
    return salida


def validar(contenido: Any) -> dict:
    """El documento limpio (o 422). Acepta el JSON como dict o como texto."""
    if contenido is None or contenido == "":
        return json.loads(json.dumps(DOC_VACIO))
    if isinstance(contenido, str):
        if len(contenido.encode("utf-8")) > _max_bytes():
            raise error(413, "cuaderno_pagina_demasiado_grande", max=_max_bytes() // 1024)
        try:
            contenido = json.loads(contenido)
        except ValueError:
            raise error(422, "cuaderno_contenido_no_valido", motivo="json")
    if not isinstance(contenido, dict) or contenido.get("type") != "doc":
        raise error(422, "cuaderno_contenido_no_valido", motivo="doc")
    limpio = _limpiar(contenido, 0) or json.loads(json.dumps(DOC_VACIO))
    if len(json.dumps(limpio, ensure_ascii=False).encode("utf-8")) > _max_bytes():
        raise error(413, "cuaderno_pagina_demasiado_grande", max=_max_bytes() // 1024)
    return limpio


def cargar(texto: Optional[str]) -> dict:
    if not texto:
        return json.loads(json.dumps(DOC_VACIO))
    try:
        v = json.loads(texto)
    except ValueError:
        return json.loads(json.dumps(DOC_VACIO))
    return v if isinstance(v, dict) else json.loads(json.dumps(DOC_VACIO))


# ── Texto, casillas, etiquetas y enlaces ─────────────────────────────────────

_BLOQUES = {"paragraph", "heading", "codeBlock", "blockquote", "listItem", "taskItem", "tableRow", "doc",
            "bulletList", "orderedList", "taskList", "table"}


def texto_en_linea(nodo: dict) -> str:
    """El texto de un nodo en una línea (los chips por su etiqueta)."""
    tipo = nodo.get("type")
    if tipo == "text":
        return nodo.get("text") or ""
    if tipo == "mention":
        return "@" + ((nodo.get("attrs") or {}).get("label") or "")
    if tipo == "objectRef":
        return "#" + ((nodo.get("attrs") or {}).get("label") or "")
    if tipo == "hardBreak":
        return " "
    return "".join(texto_en_linea(h) for h in nodo.get("content") or [] if h.get("type") not in
                   ("bulletList", "orderedList", "taskList"))


def texto_plano(doc: dict) -> str:
    """Texto de la página, un bloque por línea (para buscar)."""
    lineas: list[str] = []

    def ir(n: dict):
        tipo = n.get("type")
        if tipo in ("paragraph", "heading", "codeBlock"):
            t = texto_en_linea(n).strip()
            if t:
                lineas.append(t)
            return
        for h in n.get("content") or []:
            ir(h)

    ir(doc)
    return "\n".join(lineas)


def elementos(doc: dict) -> list[dict]:
    """Casillas y etiquetas de la página, en orden.

    `{"kind": "todo", "text", "checked", "due_date", "remind_at", "block_id"}` y
    `{"kind": "tag", "tag_key", "text"}` (el texto del párrafo etiquetado).
    """
    salida: list[dict] = []

    def ir(n: dict, bloque_texto: Optional[str]):
        tipo = n.get("type")
        if tipo == "taskItem":
            a = n.get("attrs") or {}
            propio = " ".join(texto_en_linea(h) for h in n.get("content") or []
                              if h.get("type") in ("paragraph", "heading")).strip()
            salida.append({"kind": "todo", "text": propio[:1000], "checked": bool(a.get("checked")),
                           "due_date": _fecha(a.get("due")), "remind_at": _instante(a.get("remind")),
                           "block_id": a.get("bid")})
        if tipo in ("paragraph", "heading"):
            bloque_texto = texto_en_linea(n).strip()
        if tipo == "noteTag":
            salida.append({"kind": "tag", "tag_key": (n.get("attrs") or {}).get("key"),
                           "text": (bloque_texto or "")[:1000]})
            return
        for h in n.get("content") or []:
            ir(h, bloque_texto)

    ir(doc, None)
    return salida


def enlaces(doc: dict) -> set[tuple[str, str]]:
    """{(tipo, id)} de los chips de la página (`#` objetos y `@` personas)."""
    salida: set = set()

    def ir(n: dict):
        tipo = n.get("type")
        a = n.get("attrs") or {}
        if tipo == "mention" and a.get("id"):
            salida.add(("user", a["id"]))
        elif tipo == "objectRef" and a.get("id") and a.get("type"):
            salida.add((a["type"], a["id"]))
        for h in n.get("content") or []:
            ir(h)

    ir(doc)
    return salida


def imagenes(doc: dict) -> set[str]:
    """Ids de adjunto de las imágenes de la página."""
    salida: set = set()

    def ir(n: dict):
        if n.get("type") == "image":
            src = (n.get("attrs") or {}).get("src") or ""
            salida.add(src.rstrip("/").split("/")[-2] if src.count("/") >= 2 else src)
        for h in n.get("content") or []:
            ir(h)

    ir(doc)
    return salida


# ── Markdown ─────────────────────────────────────────────────────────────────

_LISTAS = ("bulletList", "orderedList", "taskList")
#: Marcas de Markdown, en el orden en que se aplican (el enlace va aparte, el último).
_MD_MARCAS = (("code", "`{}`"), ("bold", "**{}**"), ("italic", "*{}*"), ("strike", "~~{}~~"),
              ("highlight", "=={}=="))


def _md_texto(n: dict) -> str:
    t = n.get("text") or ""
    marcas = {m.get("type"): m for m in n.get("marks") or []}
    for marca, formato in _MD_MARCAS:
        if marca in marcas:
            t = formato.format(t)
    if "link" in marcas:
        t = f"[{t}]({(marcas['link'].get('attrs') or {}).get('href', '')})"
    return t


def _md_chip(n: dict) -> str:
    tipo, a = n.get("type"), n.get("attrs") or {}
    if tipo == "noteTag":
        return f"[{a.get('key')}] "
    return ("@" if tipo == "mention" else "#") + (a.get("label") or a.get("id") or "")


def _md_salto(n: dict) -> str:
    return "  \n"


def _md_imagen(n: dict) -> str:
    return f"![{(n.get('attrs') or {}).get('alt') or 'imagen'}]"


_MD_EN_LINEA = {
    "text": _md_texto,
    "hardBreak": _md_salto,
    "mention": _md_chip,
    "objectRef": _md_chip,
    "noteTag": _md_chip,
    "image": _md_imagen,
}


def _md_en_linea(nodos: Iterable[dict]) -> str:
    partes = []
    for n in nodos or []:
        pintar = _MD_EN_LINEA.get(n.get("type"))
        if pintar:
            partes.append(pintar(n))
    return "".join(partes)


def _con_etiquetas(texto: str, etiquetas: dict) -> str:
    for clave, nombre in etiquetas.items():
        texto = texto.replace(f"[{clave}] ", f"[{nombre}] ")
    return texto


def _vineta_md(i: int, ordenada: bool, tareas: bool, a: dict) -> str:
    if tareas:
        return "- [x]" if a.get("checked") else "- [ ]"
    return f"{i}." if ordenada else "-"


class _Markdown:
    """Las líneas del Markdown de una página, bloque a bloque."""

    def __init__(self, etiquetas: dict):
        self.etiquetas = etiquetas
        self.lineas: list[str] = []

    def lista(self, n: dict, nivel: int, ordenada: bool, tareas: bool) -> None:
        for i, item in enumerate(n.get("content") or [], start=1):
            self._elemento(item, i, nivel, ordenada, tareas)

    def _elemento(self, item: dict, i: int, nivel: int, ordenada: bool, tareas: bool) -> None:
        sangria = "  " * nivel
        a = item.get("attrs") or {}
        vineta = _vineta_md(i, ordenada, tareas, a)
        primero = True
        for h in item.get("content") or []:
            if h.get("type") in _LISTAS:
                self.lista(h, nivel + 1, h["type"] == "orderedList", h["type"] == "taskList")
                continue
            texto = _con_etiquetas(_md_en_linea(h.get("content")), self.etiquetas)
            extra = f" ({a['due']})" if tareas and primero and a.get("due") else ""
            self.lineas.append(f"{sangria}{vineta if primero else ' ' * len(vineta)} {texto}{extra}")
            primero = False

    def bloque(self, n: dict) -> None:
        pintar = self._BLOQUES.get(n.get("type"))
        if pintar:
            pintar(self, n)
            return
        for h in n.get("content") or []:
            self.bloque(h)

    def _titulo(self, n: dict) -> None:
        self.lineas.append("#" * int((n.get("attrs") or {}).get("level") or 2) + " " + _md_en_linea(n.get("content")))
        self.lineas.append("")

    def _parrafo(self, n: dict) -> None:
        self.lineas.append(_con_etiquetas(_md_en_linea(n.get("content")), self.etiquetas))
        self.lineas.append("")

    def _lista(self, n: dict) -> None:
        tipo = n.get("type")
        self.lista(n, 0, tipo == "orderedList", tipo == "taskList")
        self.lineas.append("")

    def _cita(self, n: dict) -> None:
        inicio = len(self.lineas)
        for h in n.get("content") or []:
            self.bloque(h)
        for i in range(inicio, len(self.lineas)):
            self.lineas[i] = "> " + self.lineas[i] if self.lineas[i] else ">"

    def _codigo(self, n: dict) -> None:
        self.lineas += ["```" + ((n.get("attrs") or {}).get("language") or ""), texto_en_linea(n), "```", ""]

    def _separador(self, n: dict) -> None:
        self.lineas += ["---", ""]

    def _tabla(self, n: dict) -> None:
        for i, fila in enumerate(n.get("content") or []):
            celdas = [texto_en_linea(c).replace("|", "\\|").strip() for c in fila.get("content") or []]
            self.lineas.append("| " + " | ".join(celdas) + " |")
            if i == 0:
                self.lineas.append("|" + "---|" * max(1, len(celdas)))
        self.lineas.append("")

    def _imagen(self, n: dict) -> None:
        self.lineas += [_md_en_linea([n]), ""]

    _BLOQUES = {"heading": _titulo, "paragraph": _parrafo, "bulletList": _lista, "orderedList": _lista,
                "taskList": _lista, "blockquote": _cita, "codeBlock": _codigo, "horizontalRule": _separador,
                "table": _tabla, "image": _imagen}


def a_markdown(doc: dict, etiquetas: Optional[dict] = None) -> str:
    """Markdown de la página (`etiquetas`: {clave: nombre} para pintar las etiquetas)."""
    md = _Markdown(etiquetas or {})
    for h in doc.get("content") or []:
        md.bloque(h)
    lineas = md.lineas
    while lineas and not lineas[-1]:
        lineas.pop()
    return "\n".join(lineas) + "\n"


# ── PDF ──────────────────────────────────────────────────────────────────────

#: Marcas del PDF (etiquetas de reportlab), en el orden en que se aplican.
_PDF_MARCAS = (("bold", "<b>{}</b>"), ("italic", "<i>{}</i>"), ("underline", "<u>{}</u>"),
               ("strike", "<strike>{}</strike>"), ("highlight", '<font backColor="#fff3a3">{}</font>'))


class _Pdf:
    """La historia (flowables de reportlab) de las páginas de un PDF del cuaderno."""

    def __init__(self, etiquetas: dict, idioma: Optional[str], marca):
        # import tardío: reportlab.lib no se carga al arrancar
        from reportlab.lib import colors
        # import tardío: reportlab.lib.styles no se carga al arrancar
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        # import tardío: reportlab.lib.units no se carga al arrancar
        from reportlab.lib.units import mm
        # import tardío: app.services._pdf_marca carga reportlab.lib, que no se carga al arrancar
        from app.services._pdf_marca import marca_de_organizacion, marco_de_marca
        # import tardío: app.services.invoice_pdf carga reportlab.lib, que no se carga al arrancar
        from app.services.invoice_pdf import _esc, _fuentes

        self.etiquetas, self.esc, self.colors, self.mm = etiquetas, _esc, colors, mm
        self.ParagraphStyle = ParagraphStyle
        fn, fb = _fuentes(idioma)
        self.fn = fn
        hoja = getSampleStyleSheet()
        self.normal = ParagraphStyle("cn", parent=hoja["Normal"], fontName=fn, fontSize=10, leading=14)
        self.tit = {nivel: ParagraphStyle(f"ch{nivel}", parent=hoja["Normal"], fontName=fb, fontSize=size,
                                          leading=size + 4, spaceBefore=6, spaceAfter=4)
                    for nivel, size in ((0, 18), (1, 15), (2, 13), (3, 11.5), (4, 10.5))}
        self.cita = ParagraphStyle("cq", parent=self.normal, leftIndent=10 * mm, textColor=colors.grey)
        self.codigo = ParagraphStyle("cc", parent=self.normal, fontName="Courier", fontSize=8.5, leading=11)
        cabecera_marca, self.pie_marca = marco_de_marca(marca or marca_de_organizacion(None, None), idioma, fn, fb)
        self.historia: list = list(cabecera_marca)

    # -- en línea --
    def _texto(self, n: dict) -> str:
        t = self.esc(n.get("text") or "")
        marcas = {m.get("type") for m in n.get("marks") or []}
        for marca, formato in _PDF_MARCAS:
            if marca in marcas:
                t = formato.format(t)
        return t

    def _salto(self, n: dict) -> str:
        return "<br/>"

    def _mencion(self, n: dict) -> str:
        return self.esc("@" + ((n.get("attrs") or {}).get("label") or ""))

    def _objeto(self, n: dict) -> str:
        return self.esc("#" + ((n.get("attrs") or {}).get("label") or ""))

    def _etiqueta(self, n: dict) -> str:
        clave = (n.get("attrs") or {}).get("key") or ""
        return f"<b>[{self.esc(self.etiquetas.get(clave, clave))}]</b> "

    def _imagen_en_linea(self, n: dict) -> str:
        return self.esc(f"[{(n.get('attrs') or {}).get('alt') or 'imagen'}]")

    _EN_LINEA = {"text": _texto, "hardBreak": _salto, "mention": _mencion, "objectRef": _objeto,
                 "noteTag": _etiqueta, "image": _imagen_en_linea}

    def en_linea(self, nodos) -> str:
        partes = []
        for n in nodos or []:
            pintar = self._EN_LINEA.get(n.get("type"))
            if pintar:
                partes.append(pintar(self, n))
        return "".join(partes)

    # -- bloques --
    def lista(self, n: dict, nivel: int, ordenada: bool, tareas: bool) -> None:
        for i, item in enumerate(n.get("content") or [], start=1):
            self._elemento(item, i, nivel, ordenada, tareas)

    def _elemento(self, item: dict, i: int, nivel: int, ordenada: bool, tareas: bool) -> None:
        # import tardío: reportlab.platypus no se carga al arrancar
        from reportlab.platypus import Paragraph
        a = item.get("attrs") or {}
        vineta = f"{i}." if ordenada else "•"
        if tareas:
            vineta = "[x]" if a.get("checked") else "[ ]"
        mm = self.mm
        estilo = self.ParagraphStyle(f"cl{nivel}", parent=self.normal, leftIndent=(6 + nivel * 6) * mm,
                                     bulletIndent=(2 + nivel * 6) * mm)
        for j, h in enumerate(item.get("content") or []):
            if h.get("type") in _LISTAS:
                self.lista(h, nivel + 1, h["type"] == "orderedList", h["type"] == "taskList")
                continue
            extra = f" ({self.esc(a['due'])})" if tareas and j == 0 and a.get("due") else ""
            self.historia.append(Paragraph(self.en_linea(h.get("content")) + extra, estilo,
                                           bulletText=vineta if j == 0 else None))

    def bloque(self, n: dict) -> None:
        pintar = self._BLOQUES.get(n.get("type"))
        if pintar:
            pintar(self, n)
            return
        for h in n.get("content") or []:
            self.bloque(h)

    def _parrafo_con(self, texto: str, estilo) -> None:
        # import tardío: reportlab.platypus no se carga al arrancar
        from reportlab.platypus import Paragraph
        self.historia.append(Paragraph(texto, estilo))

    def _titulo(self, n: dict) -> None:
        self._parrafo_con(self.en_linea(n.get("content")), self.tit[int((n.get("attrs") or {}).get("level") or 2)])

    def _parrafo(self, n: dict) -> None:
        self._parrafo_con(self.en_linea(n.get("content")) or "&nbsp;", self.normal)

    def _lista(self, n: dict) -> None:
        tipo = n.get("type")
        self.lista(n, 0, tipo == "orderedList", tipo == "taskList")

    def _cita(self, n: dict) -> None:
        for h in n.get("content") or []:
            self._parrafo_con(self.en_linea(h.get("content")), self.cita)

    def _codigo(self, n: dict) -> None:
        self._parrafo_con(self.esc(texto_en_linea(n)), self.codigo)

    def _separador(self, n: dict) -> None:
        # import tardío: reportlab.platypus no se carga al arrancar
        from reportlab.platypus import Spacer
        self.historia.append(Spacer(1, 4 * self.mm))

    def _tabla(self, n: dict) -> None:
        # import tardío: reportlab.platypus no se carga al arrancar
        from reportlab.platypus import Paragraph, Table, TableStyle
        datos = [[Paragraph(self.esc(texto_en_linea(c)), self.normal) for c in fila.get("content") or []]
                 for fila in n.get("content") or []]
        if not datos:
            return
        ancho = max(len(f) for f in datos)
        datos = [f + [""] * (ancho - len(f)) for f in datos]
        t = Table(datos, repeatRows=1)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, self.colors.grey),
                               ("FONTNAME", (0, 0), (-1, -1), self.fn),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        self.historia.append(t)

    def _imagen(self, n: dict) -> None:
        self._parrafo_con(self.en_linea([n]), self.normal)

    _BLOQUES = {"heading": _titulo, "paragraph": _parrafo, "bulletList": _lista, "orderedList": _lista,
                "taskList": _lista, "blockquote": _cita, "codeBlock": _codigo, "horizontalRule": _separador,
                "table": _tabla, "image": _imagen}

    def pagina(self, i: int, titulo_pagina: str, doc: dict) -> None:
        # import tardío: reportlab.platypus no se carga al arrancar
        from reportlab.platypus import PageBreak, Paragraph
        if i:
            self.historia.append(PageBreak())
        self.historia.append(Paragraph(self.esc(titulo_pagina or "—"), self.tit[0]))
        for h in doc.get("content") or []:
            self.bloque(h)


def a_pdf(paginas: list[tuple[str, dict]], titulo: str, idioma: Optional[str] = None,
          etiquetas: Optional[dict] = None, marca=None) -> bytes:
    """PDF de una o varias páginas: [(título, doc)]. Fuentes del idioma (DejaVu / STSong para chino).

    `marca`: la `MarcaDeDocumento` de la empresa (D-22: cabecera y pie comunes, `_pdf_marca`);
    sin ella, la de la plataforma.
    """
    # import tardío: reportlab.lib.pagesizes no se carga al arrancar
    from reportlab.lib.pagesizes import A4
    # import tardío: reportlab.lib.units no se carga al arrancar
    from reportlab.lib.units import mm
    # import tardío: reportlab.platypus no se carga al arrancar
    from reportlab.platypus import SimpleDocTemplate

    pdf = _Pdf(etiquetas or {}, idioma, marca)
    for i, (titulo_pagina, doc) in enumerate(paginas):
        pdf.pagina(i, titulo_pagina, doc)
    pdf.historia.extend(pdf.pie_marca)
    salida = io.BytesIO()
    SimpleDocTemplate(salida, pagesize=A4, title=titulo, leftMargin=18 * mm, rightMargin=18 * mm,
                      topMargin=16 * mm, bottomMargin=16 * mm).build(pdf.historia)
    return salida.getvalue()
