"""Sugerencias de la base de conocimiento: al agente, al cliente del portal y a la IA.

Gestor documental F4 (30-11-2026): la búsqueda va al **índice común de conocimiento**
(`app/services/conocimiento`, fuente `kb`), con el permiso aplicado ANTES de ordenar y la búsqueda
híbrida (texto completo + vectores) de §17 de docs/DOCUMENTOS.md. Se retiraron el vector propio
del artículo (`sd_kb_articles.embedding`), su copia en pgvector (`embedding_vec`, migración 116) y
`kb_vectores.py`: un solo sitio guarda y compara vectores.

- `al_indice(db, articulo)`: lo llaman los servicios de la KB al crear, cambiar, publicar,
  devolver, restaurar una versión o borrar; el índice lo (re)indexa tras confirmar.
- `sugerir(db, texto, solo_publico=…, user=…)`: los artículos publicados más parecidos (para un
  cliente, solo los públicos). `method` dice la escala de `score`: `vector` (coseno del mejor
  fragmento) o `words` (fracción de palabras de la consulta que están en el artículo).
- **Degradación**: sin modelo de vectores el índice busca por texto (antes, la KB de IA sin modelo
  de frases devolvía vacío: regresión de F2 arreglada). Si el índice aún no tiene un artículo (se
  indexa en segundo plano) o no responde, se busca por palabras en la tabla, como antes.

El mismo buscador sirve al portal mientras el cliente escribe su petición: si un artículo le
resuelve el problema, no hace falta abrir el ticket (y se cuenta en `deflection_count`).
"""
from __future__ import annotations

from app.db.buscar_texto import contiene
import logging
import re
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.service_desk import KBArticle, KBStatus
import unicodedata

logger = logging.getLogger(__name__)


def texto_de(article: KBArticle) -> str:
    return f"{article.title or ''}\n{article.summary or ''}\n{article.body or ''}".strip()


def al_indice(db: Session, article: KBArticle) -> None:
    """El índice común (re)indexa el artículo tras confirmar (o lo retira si se archivó o borró)."""
    # import tardío: ciclo con app.services.conocimiento.eventos
    from app.services.conocimiento.eventos import fuente_cambiada
    fuente_cambiada(db, "kb", getattr(article, "id", None), getattr(article, "organization_id", None))


#: Palabras que no distinguen nada. Las de tres letras si cuentan: en soporte
#: casi todo son siglas (VPN, SAP, DNS, ERP).
_VACIAS = frozenset({
    "the", "and", "for", "not", "can", "you", "are", "with", "this", "that", "from",
    "que", "los", "las", "por", "para", "con", "una", "uno", "del", "como", "pero", "mas",
    "más", "sin", "este", "esta", "esto", "hay", "muy", "ya", "puedo", "tengo",
})


def _sin_tildes(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()


def _raiz(palabra: str) -> str:
    """Las seis primeras letras: «restablezco» y «restablecer» comparten «restab».

    Revisión 2026-11, medido en la copia: «¿Cómo restablezco mi contraseña?» no
    encontraba «Como restablecer tu contrasena» (otra persona del verbo, y la
    eñe escrita sin tilde). Las de hasta cinco letras van enteras (siglas).
    """
    return palabra if len(palabra) <= 5 else palabra[:6]


def _raices(texto: str) -> list[str]:
    palabras = list(dict.fromkeys(p for p in re.findall(r"\w{3,}", _sin_tildes(texto)) if p not in _VACIAS))[:8]
    return [_raiz(p) for p in palabras]


def _fraccion(raices: list[str], a: KBArticle) -> float:
    if not raices:
        return 0.0
    contenido = _sin_tildes(texto_de(a))
    return sum(1 for r in raices if r in contenido) / len(raices)


def _por_palabras(q, texto: str, limite: int) -> list[tuple[float, KBArticle]]:
    raices = _raices(texto)
    if not raices:
        return []
    candidatos = q.filter(or_(*[contiene(KBArticle.title, r) for r in raices],
                              *[contiene(KBArticle.body, r) for r in raices])).limit(50).all()
    puntuados = [(_fraccion(raices, a), a) for a in candidatos]
    puntuados.sort(key=lambda x: x[0], reverse=True)
    return puntuados[:limite]


def _por_indice(db: Session, q, texto: str, *, solo_publico: bool, limite: int, user=None
                ) -> Optional[tuple[list[tuple[float, KBArticle]], str]]:
    """`(puntuados, método)` desde el índice común, o None si el índice no da nada."""
    # import tardío: ciclo con app.services.conocimiento.buscar
    from app.services.conocimiento.buscar import buscar
    org = getattr(user, "organization_id", None) or db.info.get("organization_id")
    if not org:
        return None
    b = buscar(db, user, texto, limite=limite * 3, org=org, fuentes_solo=("kb",),
               alcance={"solo_publicado": True, "solo_publico": solo_publico})
    if b.abstencion or not b.resultados:
        return None
    mejor: dict[str, Optional[float]] = {}
    for r in b.resultados:
        if r.fuente_id not in mejor or (r.similitud or 0) > (mejor[r.fuente_id] or 0):
            mejor[r.fuente_id] = r.similitud
    articulos = {a.id: a for a in q.filter(KBArticle.id.in_(list(mejor))).all()}
    con_vector = any(s is not None for s in mejor.values())
    raices = _raices(texto)
    puntuados = []
    for i in mejor:                                    # el orden de la fusión RRF del índice
        a = articulos.get(i)
        if a is None:
            continue
        puntuados.append((float(mejor[i]) if con_vector and mejor[i] is not None else _fraccion(raices, a), a))
    if not puntuados:
        return None
    return puntuados[:limite], ("vector" if con_vector else "words")


def sugerir(db: Session, texto: str, *, solo_publico: bool, limite: int = 5, user=None) -> list[dict]:
    """Los articulos publicados mas parecidos a `texto` (para un cliente, solo los publicos).

    `user`: la persona que pregunta (su permiso decide en el índice); sin ella, el permiso es el
    de un lector sin sesión de personal (lo publicado y, para el portal, lo público).
    """
    texto = (texto or "").strip()
    if len(texto) < 4:
        return []
    q = db.query(KBArticle).filter(KBArticle.status == KBStatus.published)
    if solo_publico:
        q = q.filter(KBArticle.is_public == True)
    resultado = None
    try:
        resultado = _por_indice(db, q, texto, solo_publico=solo_publico, limite=limite, user=user)
    except Exception:
        logger.warning("kb: el índice común no respondió; se busca por palabras", exc_info=True)
    if resultado is None:
        puntuados, metodo = _por_palabras(q, texto, limite), "words"
    else:
        puntuados, metodo = resultado
    # `method`: la escala de `score` depende de él (coseno o fracción de palabras).
    return [{"id": a.id, "number": a.number, "title": a.title, "summary": a.summary,
             "score": round(s, 4), "method": metodo} for s, a in puntuados]
