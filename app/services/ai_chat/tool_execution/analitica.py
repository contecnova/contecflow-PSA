"""Herramientas de Nexus sobre el motor analítico (F4, docs/MOTOR_ANALITICO.md §13).

Nexus responde las preguntas de BI con el MISMO motor que la pantalla «Preguntar» y los
paneles: nunca llama a la API por HTTP ni hace su propia consulta. Tres herramientas de
solo lectura (sin aprobación):

- `consultar_metrica`: una métrica del catálogo de la empresa (certificada, o borrador con
  `analitica.catalogo`), con dimensiones, filtros y ventana. Sin `clave`, el catálogo.
- `preguntar_datos`: el flujo completo de pregunta en lenguaje natural (aclarar, métrica
  certificada o SQL validado, verificación y recibo).
- `explicar_cambio`: «¿por qué ha cambiado X?» entre dos periodos, con el aporte por valor.

Todas con `canal="nexus"`: cada consulta deja su fila en `analitica_preguntas`, su evento en
el registro encadenado y su recibo firmado, como las de la pantalla. Permisos: la capacidad
de la ruta equivalente (`politica.POLITICAS`) y, dentro, el alcance y la sensibilidad de
columnas del motor (los de quien pregunta). Empresa: la de quien pregunta.

`cifra_del_catalogo()` la usan además las 4 herramientas agregadas de antes
(`get_dashboard_summary`, `get_budget_status`, `get_profitability`, `get_pipeline`) para
que su cifra sea la del catálogo y no otra consulta fija. Si el catálogo no la sirve (la
métrica no está certificada, está retirada, la base no es PostgreSQL…), la herramienta
dice el motivo en `origen` y responde con su cálculo operativo de siempre.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from app.services.ai_chat.tool_execution.textos import mensaje as _msg
from app.services.formato_regional import IDIOMA_DE_RESPALDO

logger = logging.getLogger("contecflow.nexus.analitica")

#: Canal de auditoría del motor para todo lo que pide Nexus (chat y agente).
CANAL = "nexus"
#: Filas que se le devuelven al modelo (el resto queda en el recibo y en la pantalla).
FILAS_AL_MODELO = 50
_OPS = {"eq", "ne", "lt", "lte", "gt", "gte", "in", "not_in", "between", "is_null"}
_GRANOS = {"day", "week", "month", "quarter", "year"}


def _idioma(db, user) -> str:
    from app.services.formato_regional import idioma_de_salida
    idioma = (idioma_de_salida(db, user_id=getattr(user, "id", None),
                               org_id=getattr(user, "organization_id", None)) or IDIOMA_DE_RESPALDO)[:2].lower()
    return idioma if idioma in ("es", "en", "zh") else IDIOMA_DE_RESPALDO


def _fallo(exc: Exception) -> dict:
    """Un fallo del motor como resultado de herramienta (código estable + texto)."""
    from app.core.errores import ErrorDeDominio
    from app.core.codigos_de_error import ErrorConCodigo, texto
    if isinstance(exc, ErrorDeDominio):
        codigo = exc.code or f"http_{exc.status_code}"
        return {"error": str(exc.detail if exc.detail is not None else texto(codigo, exc.params)),
                "code": codigo, "params": exc.params or {}}
    if isinstance(exc, ErrorConCodigo):
        return {"error": str(exc), "code": exc.codigo, "params": exc.params}
    logger.warning("nexus/analitica: fallo inesperado", exc_info=True)
    return {"error": str(exc)[:300], "code": "analitica_error_interno"}


def origen_de(r: dict) -> dict:
    """De dónde sale la cifra: métrica y versión, motor y frescura, recibo (para citarlo)."""
    recibo = r.get("recibo") or None
    return {
        "origen": "catalogo",
        "metrica": r.get("metrica"),
        "motor": r.get("motor"),
        "pregunta_id": r.get("pregunta_id"),
        "recibo": ({**recibo, "ruta": f"/api/v1/analitica/recibos/{recibo['id']}"} if recibo else None),
    }


def _recortar(r: dict) -> dict:
    """Lo que ve el modelo: la respuesta YA presentada (§18.7): cabeceras de negocio, sin ids ni claves técnicas."""
    from app.services.analitica.salida.legible import cabecera
    filas = r.get("filas") or []
    salida = {
        "columnas": cabecera(r),
        "totales": {(r.get("etiquetas") or {}).get(c, c): v for c, v in (r.get("totales") or {}).items()},
        "filas": filas[:FILAS_AL_MODELO],
        "truncado": bool(r.get("truncado")) or len(filas) > FILAS_AL_MODELO,
        "avisos": r.get("avisos") or [],
    }
    salida.update(origen_de(r))
    return salida


def _consulta(entrada: dict):
    """`MetricQuery` desde la entrada de la herramienta (nombres en castellano o los del contrato)."""
    from app.services.analitica.metricas.modelo import MetricFilter, MetricQuery, TimeWindow
    filtros = []
    for f in (entrada.get("filtros") or entrada.get("filters") or [])[:20]:
        if not isinstance(f, dict):
            continue
        op = str(f.get("op") or "eq")
        valores = f.get("valores", f.get("values", f.get("valor")))
        if not isinstance(valores, list):
            valores = [] if valores is None else [valores]
        filtros.append(MetricFilter(column=str(f.get("columna") or f.get("column") or ""),
                                    op=op if op in _OPS else "eq", values=valores))
    grano = entrada.get("granularidad") or entrada.get("granularity")
    desde, hasta = entrada.get("desde") or entrada.get("start"), entrada.get("hasta") or entrada.get("end")
    ventana = TimeWindow(start=desde, end=hasta, granularity=grano if grano in _GRANOS else None) \
        if (desde or hasta or grano) else None
    limite = entrada.get("limite", entrada.get("limit", 0))
    return MetricQuery(metric=str(entrada.get("clave") or ""),
                       dimensions=[str(d) for d in (entrada.get("dimensiones") or entrada.get("dimensions") or [])][:10],
                       filters=filtros, time=ventana, limit=int(limite or 0))


# ── Cifra del catálogo para las herramientas agregadas ──────────────────────

def cifra_del_catalogo(db, user, clave: str, *, dimensiones: Optional[list] = None, filtros: Optional[list] = None,
                       desde: Optional[str] = None, hasta: Optional[str] = None,
                       granularidad: Optional[str] = None, pregunta: Optional[str] = None
                       ) -> tuple[Optional[dict], Optional[dict]]:
    """`(resultado, None)` con la cifra del catálogo, o `(None, {"origen": "operativo", "motivo"})`.

    Misma ejecución que `POST /analitica/metricas/{clave}/consultar` (canal `nexus`):
    auditada, con recibo, con el alcance de `user`. No lanza: si el catálogo no la sirve,
    quien llama usa su cálculo operativo y lo dice.
    """
    from app.services.analitica import servicio
    entrada = {"clave": clave, "dimensiones": dimensiones or [], "filtros": filtros or [], "desde": desde,
               "hasta": hasta, "granularidad": granularidad, "limite": 0}
    try:
        consulta = _consulta(entrada)
        # `presentar=False`: las herramientas agregadas calculan con la clave (p. ej. horas por `proyecto_id`,
        # que el compilador devuelve delante de su etiqueta); lo que ven el modelo y la persona sale de ellas.
        r = servicio.consultar_metrica(db, user, clave, consulta, canal=CANAL, idioma=_idioma(db, user),
                                       pregunta=pregunta or f"nexus: {clave}", presentar=False)
        return r, None
    except Exception as exc:  # noqa: BLE001  la herramienta responde igual, con su cálculo de siempre
        logger.debug("cifra_del_catalogo: excepcion ignorada", exc_info=True)
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            logger.debug("cifra_del_catalogo: excepcion ignorada", exc_info=True)
        motivo = _fallo(exc)
        return None, {"origen": "operativo", "motivo": motivo.get("code"), "metrica": clave}


def valor_unico(r: dict) -> Optional[float]:
    """El número de una métrica sin dimensiones (última columna de la primera fila)."""
    filas = (r or {}).get("filas") or []
    if not filas:
        return 0.0
    try:
        return float(filas[0][-1] or 0)
    except (TypeError, ValueError, IndexError):
        return None


def por_clave(r: dict) -> dict:
    """`{valor_de_la_primera_columna: número}` de una métrica con una dimensión."""
    salida: dict[Any, float] = {}
    for f in (r or {}).get("filas") or []:
        try:
            salida[f[0]] = float(f[-1] or 0)
        except (TypeError, ValueError, IndexError):
            continue
    return salida


# ── Las tres operaciones (Nexus y MCP; lanzan el error del motor con su código) ──

def catalogo(db, user) -> dict:
    """Métricas que `user` puede consultar (certificadas; todas con `analitica.catalogo`)."""
    from app.services.analitica.ajustes import empresa_valida
    from app.services.analitica.gobierno.alcance import capacidades
    from app.services.analitica.metricas import gobierno
    org = empresa_valida(getattr(user, "organization_id", None))
    metricas = gobierno.listar(db, org, capacidades(db, user), _idioma(db, user))
    return {"metricas": [{k: m.get(k) for k in ("clave", "etiqueta", "descripcion", "categoria", "dimensiones",
                                                 "grano", "estado", "version")} for m in metricas]}


def consultar(db, user, entrada: dict, canal: str) -> dict:
    from app.services.analitica import servicio
    clave = str(entrada.get("clave") or "").strip()
    r = servicio.consultar_metrica(db, user, clave, _consulta({**entrada, "clave": clave}), canal=canal,
                                   idioma=_idioma(db, user),
                                   pregunta=str(entrada.get("pregunta") or "")[:4000] or None)
    return _recortar(r)


def preguntar(db, user, entrada: dict, canal: str) -> dict:
    from app.services.analitica import servicio
    aclaraciones = entrada.get("aclaraciones")
    r = servicio.preguntar(db, user, str(entrada.get("pregunta") or "").strip()[:4000], canal=canal,
                           idioma=_idioma(db, user), conversacion_id=entrada.get("conversacion_id") or None,
                           aclaraciones=aclaraciones if isinstance(aclaraciones, list) else None)
    if r.get("tipo") == "aclaracion":
        return {"tipo": "aclaracion", "conversacion_id": r.get("conversacion_id"),
                "pregunta_id": r.get("pregunta_id"), "texto": r.get("texto"), "aclaracion": r.get("aclaracion")}
    salida = _recortar(r)
    salida.update({"tipo": "respuesta", "texto": r.get("texto"), "titulo": r.get("titulo"),
                   "estado": r.get("estado"), "accion": r.get("accion"), "conversacion_id": r.get("conversacion_id"),
                   "grafico": r.get("grafico"), "confianza": r.get("confianza"), "verificacion": [
                       {"codigo": v.get("codigo"), "estado": v.get("estado")} for v in (r.get("verificacion") or [])
                       if isinstance(v, dict)]})
    return salida


def explicar(db, user, entrada: dict, canal: str) -> dict:
    from app.services.analitica import servicio

    def periodo(nombre: str) -> dict:
        p = entrada.get(nombre) or {}
        return {"start": p.get("desde") or p.get("start"), "end": p.get("hasta") or p.get("end")}             if isinstance(p, dict) else {}

    r = servicio.explicar_cambio(db, user, str(entrada.get("clave") or "").strip(), periodo("periodo_a"),
                                 periodo("periodo_b"), dimension=entrada.get("dimension") or None, canal=canal,
                                 idioma=_idioma(db, user))
    salida = _recortar(r)
    salida.update({"resumen": r.get("resumen"), "dimension": r.get("dimension_etiqueta"),
                   "periodo_a": r.get("periodo_a"), "periodo_b": r.get("periodo_b"), "recibos": r.get("recibos")})
    return salida


# ── Las tres herramientas de Nexus (el fallo vuelve como resultado, no como excepción) ──

def _como_herramienta(funcion, tool_input, db, user) -> dict:
    try:
        return funcion(db, user, tool_input, CANAL)
    except Exception as exc:  # noqa: BLE001
        logger.debug("_como_herramienta: excepcion ignorada", exc_info=True)
        db.rollback()
        return _fallo(exc)


def _consultar_metrica(tool_input, db, user, now, is_financial_role):
    if not str(tool_input.get("clave") or "").strip():
        try:
            return {**catalogo(db, user), "uso": _msg(db, user, "analitica_elige_metrica")}
        except Exception as exc:  # noqa: BLE001
            logger.debug("_consultar_metrica: excepcion ignorada", exc_info=True)
            db.rollback()
            return _fallo(exc)
    return _como_herramienta(consultar, tool_input, db, user)


def _preguntar_datos(tool_input, db, user, now, is_financial_role):
    if not str(tool_input.get("pregunta") or "").strip():
        return {"error": _msg(db, user, "analitica_pregunta_vacia"), "code": "analitica_pregunta_vacia"}
    salida = _como_herramienta(preguntar, tool_input, db, user)
    if salida.get("tipo") == "aclaracion":
        salida["uso"] = _msg(db, user, "analitica_pide_aclaracion")
    return salida


def _explicar_cambio(tool_input, db, user, now, is_financial_role):
    if not str(tool_input.get("clave") or "").strip():
        return {"error": _msg(db, user, "analitica_falta_metrica"), "code": "analitica_campo_no_valido"}
    return _como_herramienta(explicar, tool_input, db, user)


HANDLERS = {
    "consultar_metrica": _consultar_metrica,
    "preguntar_datos": _preguntar_datos,
    "explicar_cambio": _explicar_cambio,
}

#: Nombres de las herramientas de Nexus sobre el motor (MCP tiene las suyas, con canal `mcp`).
HERRAMIENTAS_DEL_MOTOR = frozenset(HANDLERS)


# ── NexusAssist (chat): «Preguntar a los datos» sin herramientas ────────────

def respuesta_para_el_chat(db, user, mensaje: str, conversacion_id: Optional[str] = None) -> tuple[str, dict]:
    """El chat con `context_type="analitica"` responde con el motor (canal `nexus`).

    Devuelve `(texto, datos)`: el texto del motor con la línea de origen (métrica y versión,
    motor y frescura, recibo) en el idioma de quien pregunta, y los datos para pintar la
    respuesta (`columnas`, `filas`, `grafico`, `confianza`, `recibo`, `conversacion_id`).
    Un fallo sube como `ErrorDeDominio` con su código (lo traduce el manejador de la API).
    """
    from app.services.analitica import servicio
    from app.services.formato_regional import idioma_de_salida
    from app.services.textos_de_salida import texto as _texto
    idioma = _idioma(db, user)
    r = servicio.preguntar(db, user, mensaje[:4000], canal=CANAL, idioma=idioma, conversacion_id=conversacion_id)
    if r.get("tipo") == "aclaracion":
        dudas = [p.get("texto") for p in ((r.get("aclaracion") or {}).get("preguntas") or []) if p.get("texto")]
        cuerpo = "\n".join([r.get("texto") or "", *[f"- {d}" for d in dudas]]).strip()
        return cuerpo, {"tipo": "aclaracion", "conversacion_id": r.get("conversacion_id"),
                        "pregunta_id": r.get("pregunta_id"), "aclaracion": r.get("aclaracion")}
    metrica = r.get("metrica") or {}
    motor = r.get("motor") or {}
    recibo = r.get("recibo") or {}
    salida_idioma = idioma_de_salida(db, user_id=getattr(user, "id", None),
                                     org_id=getattr(user, "organization_id", None)) or idioma
    if metrica.get("clave"):
        fuente = _texto("nexus.analitica.fuente_metrica", salida_idioma, clave=metrica.get("clave"),
                        version=metrica.get("version") or "-", motor=motor.get("motor") or "-",
                        recibo=recibo.get("id") or "-")
    else:
        fuente = _texto("nexus.analitica.fuente_consulta", salida_idioma, motor=motor.get("motor") or "-",
                        recibo=recibo.get("id") or "-")
    datos = {"tipo": "respuesta", "conversacion_id": r.get("conversacion_id"), "pregunta_id": r.get("pregunta_id"),
             "titulo": r.get("titulo"), "columnas": r.get("columnas"), "filas": (r.get("filas") or [])[:200],
             "truncado": r.get("truncado"), "grafico": r.get("grafico"), "metrica": metrica, "motor": motor,
             "confianza": r.get("confianza"), "recibo": recibo or None, "avisos": r.get("avisos") or []}
    return f"{(r.get('texto') or '').strip()}\n\n{fuente}".strip(), datos
