"""Tipos documentales por empresa y sus metadatos (sustituyen a la categoría fija).

Manual: docs/DOCUMENTOS.md §4. Nada fijo en el código salvo la semilla (los 8 valores de la
categoría de siempre, con la misma clave para que los flujos de aprobación por categoría sigan
casando) y los tipos de campo que el validador sabe comprobar.

Un tipo lleva: nombre en es/en/zh (obligatorio en los tres), descripción opcional, `campos`
(metadatos), clasificación mínima, retención en días, disposición al vencer (papelera, aprobar o
conservar), si sus versiones requieren aprobación (y con qué flujo) y cada cuántos meses se
revisa un documento vigente.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

from app.core.codigos_de_error import error
from app.services.documentos.comun import (
    DISPOSICIONES, RECURSO_TIPO, auditar, empresa_de, validar_clasificacion,
)

IDIOMAS = ("es", "en", "zh")

#: Tipos de campo de metadatos que sabe validar `validar_metadatos`.
TIPOS_DE_CAMPO = ("texto", "texto_largo", "numero", "fecha", "booleano", "lista", "persona", "url")

_CLAVE = re.compile(r"^[a-z][a-z0-9_]{0,59}$")

#: D-27 (docs/DOCUMENTOS.md §28): clave reservada de los tipos de sistema de los módulos.
PREFIJO_DE_SISTEMA = "sistema_"

#: Semilla: los 8 valores de `DocumentCategory` (la migración 222 siembra lo mismo).
TIPOS_DE_FABRICA = [
    ("contract", {"es": "Contrato", "en": "Contract", "zh": "合同"}),
    ("deliverable", {"es": "Entregable", "en": "Deliverable", "zh": "交付物"}),
    ("proposal", {"es": "Propuesta", "en": "Proposal", "zh": "提案"}),
    ("sop", {"es": "Procedimiento", "en": "Procedure", "zh": "操作规程"}),
    ("requirements", {"es": "Requisitos", "en": "Requirements", "zh": "需求"}),
    ("meeting_notes", {"es": "Acta de reunión", "en": "Meeting minutes", "zh": "会议纪要"}),
    ("legal", {"es": "Legal", "en": "Legal", "zh": "法律文件"}),
    ("other", {"es": "Otro", "en": "Other", "zh": "其他"}),
]


def sembrar(db, org) -> dict:
    """Los tipos de fábrica que falten en la empresa. Devuelve {clave: id}."""
    from app.models.documents import DocumentoTipo
    hay = {c: i for c, i in db.query(DocumentoTipo.clave, DocumentoTipo.id)
           .filter(DocumentoTipo.organization_id == org)}
    for orden, (clave, nombres) in enumerate(TIPOS_DE_FABRICA):
        if clave not in hay:
            t = DocumentoTipo(organization_id=org, clave=clave, nombres=dict(nombres), orden=orden)
            db.add(t)
            db.flush()
            hay[clave] = t.id
    return hay


def clave_de(categoria) -> str:
    """La clave de una categoría de la API de siempre (enum, texto o nada → «other»)."""
    return str(getattr(categoria, "value", categoria) or "other")


def tipo_de_clave(db, org, clave) -> Optional[str]:
    """El id del tipo de esa clave EN ESA EMPRESA (F5: sustituye a escribir `Document.category`).

    Si la empresa aún no tiene los tipos de fábrica, se siembran; si la clave no existe, el tipo
    «other». Sin empresa, ninguno (nunca se elige el tipo de otra)."""
    from app.models.documents import DocumentoTipo
    if not org:
        return None
    clave = clave_de(clave)
    t = (db.query(DocumentoTipo.id)
         .filter(DocumentoTipo.organization_id == org, DocumentoTipo.clave == clave,
                 DocumentoTipo.modulo.is_(None)).first())
    if t is not None:
        return t[0]
    ids = sembrar(db, org)
    return ids.get(clave) or ids.get("other")


def por_categoria(db, org, categoria) -> Optional[str]:
    """El tipo de una categoría antigua (compatibilidad de la API de siempre)."""
    return tipo_de_clave(db, org, categoria)


def asignar(db, doc, categoria) -> None:
    """Pone a un documento el tipo de esa categoría en SU empresa (la de `doc.organization_id`;
    si aún no la tiene, se guarda antes para que la sesión la selle)."""
    if not doc.organization_id:
        db.flush()
    tipo_id = tipo_de_clave(db, doc.organization_id, categoria)
    if tipo_id:
        doc.tipo_id = tipo_id


def categoria_de(doc):
    """La categoría de la API de siempre: la clave del tipo (`DocumentCategory`; si el tipo es
    propio de la empresa y no es uno de los 8 de fábrica, «other»)."""
    from app.models.documents import DocumentCategory
    clave = getattr(getattr(doc, "tipo", None), "clave", None)
    try:
        return DocumentCategory(clave) if clave else DocumentCategory.other
    except ValueError:
        return DocumentCategory.other


def de_la_categoria(categoria):
    """Predicado SQL sobre `Document`: su tipo es el de esa categoría («other» incluye sin tipo)."""
    from app.models.documents import Document, DocumentoTipo
    clave = clave_de(categoria)
    if clave == "other":
        return ~Document.tipo.has(DocumentoTipo.clave != "other")
    return Document.tipo.has(DocumentoTipo.clave == clave)


def obtener(db, tipo_id: str):
    from app.models.documents import DocumentoTipo
    # D-27 (docs/DOCUMENTOS.md §28): los tipos de sistema de los módulos no se tocan desde el gestor.
    t = db.query(DocumentoTipo).filter(DocumentoTipo.id == tipo_id, DocumentoTipo.modulo.is_(None)).first()
    if t is None:
        raise error(404, "no_encontrado", que="tipo_documental")
    return t


def a_dict(t) -> dict:
    return {"id": t.id, "clave": t.clave, "nombres": t.nombres or {}, "descripciones": t.descripciones or {},
            "campos": t.campos or [], "clasificacion_minima": t.clasificacion_minima,
            "retencion_dias": t.retencion_dias, "disposicion": t.disposicion,
            "requiere_aprobacion": bool(t.requiere_aprobacion), "flujo_aprobacion_id": t.flujo_aprobacion_id,
            "revision_meses": t.revision_meses, "activo": bool(t.activo), "orden": t.orden}


def listar(db, *, incluir_inactivos: bool = False) -> list[dict]:
    from app.models.documents import DocumentoTipo
    q = db.query(DocumentoTipo).filter(DocumentoTipo.modulo.is_(None))   # D-27: sin los de sistema
    if not incluir_inactivos:
        q = q.filter(DocumentoTipo.activo.isnot(False))
    return [a_dict(t) for t in q.order_by(DocumentoTipo.orden, DocumentoTipo.clave)]


# ── Validación de la definición ──────────────────────────────────────────────

def _textos(valor, campo: str, *, obligatorio: bool) -> Optional[dict]:
    if valor in (None, {}) and not obligatorio:
        return None
    if not isinstance(valor, dict) or any(not str(valor.get(i) or "").strip() for i in IDIOMAS):
        raise error(422, "documentos_textos_es_en_zh", campo=campo)
    return {i: str(valor[i]).strip()[:500] for i in IDIOMAS}


def _campos(valor) -> list:
    if valor in (None, []):
        return []
    if not isinstance(valor, list):
        raise error(422, "documentos_campo_no_valido", campo="campos")
    vistos, salida = set(), []
    for c in valor:
        clave = (c or {}).get("clave") if isinstance(c, dict) else None
        if not clave or not _CLAVE.match(clave) or clave in vistos:
            raise error(422, "documentos_campo_no_valido", campo=str(clave))
        tipo = c.get("tipo")
        if tipo not in TIPOS_DE_CAMPO:
            raise error(422, "documentos_campo_no_valido", campo=clave)
        opciones = c.get("opciones") or []
        if tipo == "lista" and (not isinstance(opciones, list) or not opciones):
            raise error(422, "documentos_campo_no_valido", campo=clave)
        vistos.add(clave)
        salida.append({"clave": clave, "tipo": tipo, "obligatorio": bool(c.get("obligatorio")),
                       "opciones": [str(o)[:200] for o in opciones] if tipo == "lista" else [],
                       "etiquetas": _textos(c.get("etiquetas"), f"campos.{clave}.etiquetas", obligatorio=True)})
    return salida


def _flujo(db, flujo_id):
    if not flujo_id:
        return None
    from app.models.billing_reports import ApprovalWorkflow
    wf = db.query(ApprovalWorkflow.id).filter(ApprovalWorkflow.id == flujo_id).first()
    if wf is None:
        raise error(404, "no_encontrado", que="flujo_de_aprobacion")
    return flujo_id


def _dias_o_meses(v):
    """Un entero de 1 en adelante, o None; 422 si es menor que 1."""
    if v is not None and int(v) < 1:
        raise error(422, "documentos_retencion_no_valida")
    return int(v) if v is not None else None


def _disposicion(v):
    if v not in DISPOSICIONES:
        raise error(422, "valor_no_valido", valor=str(v))
    return v


def _orden(v):
    return int(v or 0)


def _politicas(db, datos: dict) -> dict:
    """Las políticas de un tipo de documento, validadas, en el orden de siempre."""
    lectores = (("clasificacion_minima", validar_clasificacion), ("retencion_dias", _dias_o_meses),
                ("revision_meses", _dias_o_meses), ("disposicion", _disposicion), ("requiere_aprobacion", bool),
                ("flujo_aprobacion_id", lambda v: _flujo(db, v)), ("activo", bool), ("orden", _orden))
    return {campo: leer(datos[campo]) for campo, leer in lectores if campo in datos}


def crear(db, usuario, datos: dict) -> dict:
    from app.models.documents import DocumentoTipo
    clave = (datos.get("clave") or "").strip().lower()
    # D-27: el prefijo `sistema_` es de los tipos de sistema de los módulos (`documentos/adjuntos.py`).
    if not _CLAVE.match(clave) or clave.startswith(PREFIJO_DE_SISTEMA):
        raise error(422, "documentos_campo_no_valido", campo="clave")
    if db.query(DocumentoTipo.id).filter(DocumentoTipo.clave == clave).first() is not None:
        raise error(409, "tipo_de_documento_ya_existe")
    t = DocumentoTipo(organization_id=empresa_de(db, usuario), clave=clave, created_by=usuario.id,
                      nombres=_textos(datos.get("nombres"), "nombres", obligatorio=True),
                      descripciones=_textos(datos.get("descripciones"), "descripciones", obligatorio=False),
                      campos=_campos(datos.get("campos")), **_politicas(db, datos))
    db.add(t)
    db.flush()
    auditar(db, usuario, "CREATE", RECURSO_TIPO, t.id, t.clave, despues=a_dict(t))
    db.commit()
    return a_dict(t)


def actualizar(db, usuario, tipo, datos: dict) -> dict:
    antes = a_dict(tipo)
    if "nombres" in datos:
        tipo.nombres = _textos(datos["nombres"], "nombres", obligatorio=True)
    if "descripciones" in datos:
        tipo.descripciones = _textos(datos["descripciones"], "descripciones", obligatorio=False)
    if "campos" in datos:
        tipo.campos = _campos(datos["campos"])
    for k, v in _politicas(db, datos).items():
        setattr(tipo, k, v)
    despues = a_dict(tipo)
    cambios = {k: v for k, v in despues.items() if antes.get(k) != v}
    if cambios:
        auditar(db, usuario, "UPDATE", RECURSO_TIPO, tipo.id, tipo.clave,
                antes={k: antes.get(k) for k in cambios}, despues=cambios)
    db.commit()
    return despues


def borrar(db, usuario, tipo) -> dict:
    """Sin documentos: se borra. Con documentos: se desactiva (no se pierde a qué tipo eran)."""
    from app.models.documents import Document
    en_uso = db.query(Document.id).filter(Document.tipo_id == tipo.id).first() is not None
    if en_uso:
        tipo.activo = False
        auditar(db, usuario, "DEACTIVATE", RECURSO_TIPO, tipo.id, tipo.clave)
        db.commit()
        return {"desactivado": True}
    auditar(db, usuario, "DELETE", RECURSO_TIPO, tipo.id, tipo.clave, antes=a_dict(tipo))
    db.delete(tipo)
    db.commit()
    return {"borrado": True}


# ── Metadatos de un documento ────────────────────────────────────────────────

def validar_metadatos(db, tipo, metadatos: Optional[dict]) -> dict:
    """Comprueba `metadatos` contra los campos del tipo: obligatorios, tipo y opciones.

    Una clave que el tipo no declara se rechaza (422): así un cambio de tipo no arrastra datos
    que nadie sabe leer.
    """
    datos = dict(metadatos or {})
    campos = {c["clave"]: c for c in ((tipo.campos if tipo is not None else None) or [])}
    desconocidas = sorted(set(datos) - set(campos))
    if desconocidas:
        raise error(422, "documento_metadato_desconocido", campo=desconocidas[0])
    salida = {}
    for clave, c in campos.items():
        v = datos.get(clave)
        if v in (None, "", []):
            if c.get("obligatorio"):
                raise error(422, "documento_metadato_obligatorio", campo=clave)
            continue
        salida[clave] = _valor_de_campo(db, c, v)
    return salida


# Cada lector devuelve el valor ya normalizado o lanza ValueError/TypeError (→ 422).
def _metadato_texto(db, campo: dict, v):
    return str(v)[: (5000 if campo["tipo"] == "texto_largo" else 500)]


def _metadato_numero(db, campo: dict, v):
    if isinstance(v, bool):
        raise ValueError
    return float(v) if isinstance(v, float) or "." in str(v) else int(v)


def _metadato_fecha(db, campo: dict, v):
    return date.fromisoformat(str(v)[:10]).isoformat()


def _metadato_booleano(db, campo: dict, v):
    if not isinstance(v, bool):
        raise ValueError
    return v


def _metadato_lista(db, campo: dict, v):
    if str(v) not in campo.get("opciones", []):
        raise ValueError
    return str(v)


def _metadato_persona(db, campo: dict, v):
    from app.models.user import User
    if db.query(User.id).filter(User.id == str(v)).first() is None:
        raise ValueError
    return str(v)


def _metadato_url(db, campo: dict, v):
    texto = str(v).strip()
    if not re.match(r"^https?://[^\s]+$", texto):
        raise ValueError
    return texto[:2000]


_LECTORES_DE_METADATO = {"texto": _metadato_texto, "texto_largo": _metadato_texto, "numero": _metadato_numero,
                         "fecha": _metadato_fecha, "booleano": _metadato_booleano, "lista": _metadato_lista,
                         "persona": _metadato_persona, "url": _metadato_url}


def _valor_de_campo(db, campo: dict, v):
    """El valor de un metadato según su tipo; 422 si no vale o el tipo es desconocido."""
    tipo, clave = campo["tipo"], campo["clave"]
    lector = _LECTORES_DE_METADATO.get(tipo)
    if lector is not None:
        try:
            return lector(db, campo, v)
        except (TypeError, ValueError):
            pass
    raise error(422, "documento_metadato_no_valido", campo=clave)
