"""Preguntas del portal de clientes con cita (F5, D10; docs/DOCUMENTOS.md §27.1).

Un usuario del portal (`ClientUser`) pregunta sobre lo que YA ve en el portal y nada más:

- **Fuentes**: KB publicada y pública de su empresa (`kb`, `alcance.solo_publico`), páginas de wiki
  publicadas al portal de SUS proyectos o de su empresa (`wiki`, `alcance.cliente_portal`, el mismo
  `_portal_visible_wiki_filter` que la pantalla del portal) y los documentos publicados al portal de
  SUS proyectos (`portal_documento`). Nunca documentos internos del gestor, lecciones ni cuadernos
  (sus adaptadores dan `false()` sin persona de personal).
- **Permisos ANTES de la similitud**: los predicados van dentro de la consulta que ordena (§17), como
  en el resto del índice.
- **D6**: la misma regla (`preguntar.responder`): por encima del tope de la IA externa, solo IA local o
  extractos. Lo del portal es `publico` casi siempre; el tope sigue mandando.
- **Idioma**: el del cliente (`lang` de la pantalla del portal o su ficha), con los idiomas del portal.
- **Límites**: el portal activo para la empresa (`CONOCIMIENTO_PORTAL_ACTIVO`), el interruptor y tope
  del Gobierno de IA (módulo `conocimiento`), el gasto diario propio y un ritmo por usuario del portal
  (`CONOCIMIENTO_PORTAL_PREGUNTAS_POR_MINUTO`).
- **Registro**: fila en `conocimiento_preguntas` (canal `portal`, `client_user_id`, pregunta ya
  redactada por la gobernanza de IA) y `CONOCIMIENTO_PREGUNTA` en la auditoría encadenada (huella y
  citas, nunca el texto). Una abstención o un «no útil» es un hueco de la KB (`indice_portal`).
- **RGPD**: las preguntas son del cliente (`portal_rgpd_*` más abajo): copia y supresión.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func

from app.services.conocimiento import ajustes, buscar as _buscar, preguntar as _preguntar
from app.services.formato_regional import IDIOMA_DE_RESPALDO

CANAL = "portal"
FUENTES_DEL_PORTAL = ("kb", "wiki", "portal_documento")
#: Lo que ve el cliente de cada cita (sin rutas ni ids internos del personal).
CAMPOS_DE_CITA = ("n", "fuente", "fuente_id", "titulo", "pagina", "parrafo", "hoja", "segundo", "segundo_fin",
                  "extracto", "extracto_retenido", "clasificacion")


def activo(db, org: Optional[str]) -> bool:
    return bool(org) and ajustes.booleano(db, "CONOCIMIENTO_PORTAL_ACTIVO", org)


def alcance_de(cliente) -> dict:
    return {"cliente_portal": cliente, "solo_publico": True}


def _para_el_cliente(cita: dict) -> dict:
    return {k: cita.get(k) for k in CAMPOS_DE_CITA}


def _idioma(db, org, cliente, lang: Optional[str]) -> str:
    from app.services.formato_regional import idioma_de_salida
    return idioma_de_salida(db, org_id=org, preferido=lang or getattr(cliente, "language", None)) or IDIOMA_DE_RESPALDO


def _comprobar(db, org, cliente) -> None:
    from app.core.codigos_de_error import error
    from app.core.modulos_ia import comprobar_modulo
    from app.models.conocimiento import ConocimientoPregunta as P
    if not activo(db, org):
        raise error(403, "conocimiento_portal_desactivado")
    por_minuto = ajustes.entero(db, "CONOCIMIENTO_PORTAL_PREGUNTAS_POR_MINUTO", org)
    if por_minuto:
        desde = datetime.now(timezone.utc) - timedelta(seconds=60)
        n = db.query(func.count(P.id)).filter(P.organization_id == org, P.client_user_id == cliente.id,
                                              P.created_at >= desde).scalar() or 0
        if n >= por_minuto:
            raise error(429, "conocimiento_limite_por_minuto", {"Retry-After": "60"}, n=por_minuto)
    aj = ajustes.de_pregunta(db, org)
    if aj.gasto_diario > 0 and _preguntar.gasto_de_hoy(db, org) >= aj.gasto_diario:
        raise error(429, "conocimiento_tope_de_gasto", tope=f"{aj.gasto_diario:.2f}")
    comprobar_modulo(db, org, ajustes.MODULO_IA, None)


def preguntar_portal(db, cliente, pregunta: str, *, lang: Optional[str] = None, apuntar_hueco: bool = True) -> dict:
    """Respuesta con cita sobre lo publicado para `cliente`. Confirma la transacción.

    `apuntar_hueco=False` cuando quien llama ya apuntó la pregunta sin respuesta (asistente único del portal, PENDIENTE
    91): si no, la misma pregunta contaba dos veces en los huecos de la base de conocimiento."""
    from app.core.codigos_de_error import error
    from app.models.conocimiento import ConocimientoPregunta
    from app.services.documentos.comun import tope_ia_externa
    from app.services.documentos.comun import auditar
    from app.services.textos_de_salida import texto as _texto

    consulta = (pregunta or "").strip()[:2000]
    if not consulta:
        raise error(422, "conocimiento_pregunta_vacia")
    org = getattr(cliente, "organization_id", None)
    if not org:
        raise error(409, "empresa_requerida", tabla="conocimiento_preguntas")
    _comprobar(db, org, cliente)
    aj = ajustes.de_pregunta(db, org)
    aj_busqueda = ajustes.de_busqueda(db, org)
    idioma = _idioma(db, org, cliente, lang)

    t0 = time.monotonic()
    b = _buscar.buscar(db, None, consulta, org=org, fuentes_solo=FUENTES_DEL_PORTAL, alcance=alcance_de(cliente),
                       idioma=idioma)
    fuentes = [r.cita(n, aj_busqueda.extracto) for n, r in enumerate(b.resultados, start=1)]
    tope = tope_ia_externa(db, org)
    modo, respuesta, citas, proveedor, aviso = _preguntar.responder(db, org, consulta, b, fuentes, idioma, aj,
                                                                    user_id=None, tope=tope)
    if modo == "abstencion":
        respuesta = _texto("conocimiento.abstencion_portal", idioma)
    ms = int((time.monotonic() - t0) * 1000)
    fila = ConocimientoPregunta(
        organization_id=org, user_id=None, client_user_id=cliente.id, canal=CANAL,
        pregunta=_preguntar._redactada(db, None, consulta), pregunta_huella=_buscar.huella_de(consulta),
        idioma=idioma[:10], respuesta=respuesta, citas=_preguntar.citas_para_guardar(citas), modo=modo,
        abstencion=modo == "abstencion", busqueda=b.modo, proveedor=proveedor, clasificacion_max=b.clasificacion_max,
        ms=ms)
    db.add(fila)
    db.flush()
    if modo == "abstencion" and apuntar_hueco:
        _preguntar.apuntar_hueco(db, org, fila.pregunta, f"indice_{CANAL}")
    auditar(db, None, "CONOCIMIENTO_PREGUNTA", "conocimiento_preguntas", fila.id, None, org=org, metadatos={
        "canal": CANAL, "client_user_id": cliente.id, "modo": modo, "busqueda": b.modo,
        "pregunta_huella": fila.pregunta_huella, "proveedor": proveedor, "clasificacion_max": b.clasificacion_max,
        "tope_ia_externa": tope, "citas": _preguntar.citas_para_auditar(citas)})
    db.commit()
    return {"pregunta_id": fila.id, "respuesta": respuesta, "modo": modo, "abstencion": modo == "abstencion",
            "sin_citas": modo in ("generada", "local") and not citas, "aviso": aviso, "idioma": idioma,
            "citas": [_para_el_cliente(c) for c in citas]}


def citas_del_portal(db, cliente, pregunta: str, *, lang: Optional[str] = None) -> list[dict]:
    """Solo la búsqueda, sin redactar ni registrar: lo publicado para `cliente` que encaja, con su cita.

    PENDIENTE 93: lo usa el asistente único del portal (herramienta `buscar_conocimiento`), que hace UNA sola llamada
    a la IA por pregunta; aquí no se llama a la IA (las citas son lo que el cliente ya ve publicado, como el modo
    `extractos`). [] si la empresa no lo tiene activo, el módulo `conocimiento` está apagado o no hay nada relevante.
    El hueco de la base de conocimiento lo apunta quien llama (una vez)."""
    from app.core.modulos_ia import comprobar_modulo
    from app.core.errores import ErrorDeDominio
    org = getattr(cliente, "organization_id", None)
    consulta = (pregunta or "").strip()[:2000]
    if not consulta or not activo(db, org):
        return []
    try:
        comprobar_modulo(db, org, ajustes.MODULO_IA, None)
    except ErrorDeDominio:
        return []
    b = _buscar.buscar(db, None, consulta, org=org, fuentes_solo=FUENTES_DEL_PORTAL, alcance=alcance_de(cliente),
                       idioma=_idioma(db, org, cliente, lang))
    if b.abstencion or not b.resultados:
        return []
    extracto = ajustes.de_busqueda(db, org).extracto
    return [_para_el_cliente(r.cita(n, extracto)) for n, r in enumerate(b.resultados, start=1)]


def mis_preguntas(db, cliente, *, pagina: int = 1, tam: int = 25) -> dict:
    from app.models.conocimiento import ConocimientoPregunta as P
    q = db.query(P).filter(P.organization_id == cliente.organization_id, P.client_user_id == cliente.id,
                           P.canal == CANAL)
    total = q.count()
    filas = q.order_by(P.created_at.desc()).offset((max(1, pagina) - 1) * tam).limit(tam).all()
    return {"items": [{"id": p.id, "pregunta": p.pregunta, "respuesta": p.respuesta,
                       "citas": [_para_el_cliente(c) for c in (p.citas or [])], "modo": p.modo,
                       "abstencion": bool(p.abstencion), "valoracion": p.valoracion,
                       "created_at": p.created_at.isoformat() if p.created_at else None} for p in filas],
            "total": total, "page": max(1, pagina), "page_size": tam}


def valorar(db, cliente, pregunta_id: str, valor: int, comentario: Optional[str] = None) -> dict:
    """+1/−1 del propio cliente (vale la última); −1 apunta un hueco. Auditado sin el comentario."""
    from app.core.codigos_de_error import error
    from app.models.conocimiento import ConocimientoPregunta as P
    from app.services.documentos.comun import auditar
    if valor not in (1, -1):
        raise error(422, "conocimiento_valoracion_no_valida")
    org = cliente.organization_id
    fila = db.query(P).filter(P.id == pregunta_id, P.organization_id == org, P.client_user_id == cliente.id).first()
    if fila is None:
        raise error(404, "no_encontrado", que="pregunta")
    antes = fila.valoracion
    texto = (comentario or "").strip()[:2000] or None
    fila.valoracion, fila.valoracion_comentario, fila.valorada_en = valor, texto, datetime.now(timezone.utc)
    if valor == -1 and antes != -1:
        _preguntar.apuntar_hueco(db, org, fila.pregunta, f"indice_{CANAL}")
    auditar(db, None, "CONOCIMIENTO_VALORACION", "conocimiento_preguntas", fila.id, None, org=org, metadatos={
        "canal": CANAL, "client_user_id": cliente.id, "valor": valor, "antes": antes, "comentario": bool(texto),
        "comentario_huella": _buscar.huella_de(texto) if texto else None})
    db.commit()
    return {"pregunta_id": fila.id, "valoracion": valor}


# ── RGPD del usuario del portal ──────────────────────────────────────────────

def portal_rgpd_copia(db, client_user_id: str) -> list[dict]:
    """Sus preguntas al portal con respuesta, citas y valoración (acceso y portabilidad)."""
    from app.models.conocimiento import ConocimientoPregunta as P
    return [{"id": p.id, "pregunta": p.pregunta, "respuesta": p.respuesta, "citas": p.citas or [],
             "valoracion": p.valoracion, "valoracion_comentario": p.valoracion_comentario,
             "created_at": p.created_at.isoformat() if p.created_at else None}
            for p in db.query(P).filter(P.client_user_id == client_user_id).all()]


def portal_rgpd_suprimir(db, client_user_id: str) -> int:
    """Borra sus preguntas; las bloqueadas por bloqueo legal quedan anonimizadas (sin persona ni texto)."""
    from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
    from app.models.conocimiento import ConocimientoPregunta as P
    filas = db.query(P).filter(P.client_user_id == client_user_id).all()
    bloqueos_por_org: dict = {}
    n = 0
    for p in filas:
        bloqueos = bloqueos_por_org.setdefault(p.organization_id, bloqueos_activos(db, p.organization_id))
        if bloqueos and _bloqueo_de("conocimiento_preguntas", p, bloqueos):
            p.client_user_id, p.pregunta, p.respuesta, p.valoracion_comentario = None, None, None, None
        else:
            db.delete(p)
        n += 1
    return n
