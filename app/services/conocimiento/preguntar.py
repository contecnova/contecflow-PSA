"""Preguntas sobre documentos con cita exacta (docs/DOCUMENTOS.md §18; propuesta §5.6, D6).

1. **Límites** antes de nada: ritmo por persona (`CONOCIMIENTO_PREGUNTAS_POR_MINUTO`), tope de gasto
   diario propio por empresa (`CONOCIMIENTO_GASTO_DIARIO_USD`, sobre `AIUsageLog` del módulo
   `conocimiento`), el interruptor y tope por persona del Gobierno de IA, y el tope general de la
   empresa que aplica `call_ai`.
2. **Recuperar** con `buscar.buscar`: solo fragmentos que la persona puede ver (filtro antes de
   ordenar). Nada pertinente → **abstención** («no tengo información suficiente»), sin llamar a
   la IA.
3. **Clasificación manda (D6)**: la más alta de los fragmentos elegidos (efectiva, regla de F1)
   frente al tope de la empresa (`CONOCIMIENTO_MAX_CLASIF_EXTERNA`, «interno» por defecto):
   - por debajo o igual: `call_ai` con el proveedor de la función `conocimiento` (modo `generada`);
   - por encima y hay proveedor **local** (`proveedores.es_local`): solo ese, sin respaldo a
     otro (`respaldo=False`; modo `local`);
   - por encima y sin local: **no se genera**; se devuelven los extractos con su cita (modo
     `extractos`).
4. **Respuesta** en el idioma de la persona, con citas `[n]` que se resuelven a documento, versión,
   página y párrafo. Solo se pueden citar las fuentes dadas (las de la persona): una cita
   inventada (`[n]` fuera de rango) se descarta. Si el modelo responde la marca de abstención, es
   abstención.
5. **Registro**: fila en `conocimiento_preguntas` (pregunta ya redactada por la gobernanza de IA,
   respuesta, citas, modo, proveedor, ms) y entrada en la auditoría encadenada con la HUELLA de la
   pregunta y las citas (fuente, versión, página), sin texto en claro.
6. **Canales hacia otra IA** (Nexus y MCP): si lo citado está por encima del tope, ni la
   respuesta ni los extractos se devuelven en claro (el modelo de Nexus o el agente del cliente
   MCP es otro proveedor); solo las citas, y la persona la abre en Documentos.
"""
from __future__ import annotations

import logging
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func

from app.services.conocimiento import ajustes, buscar as _buscar, proveedores
from app.services.formato_regional import IDIOMA_DE_RESPALDO

logger = logging.getLogger(__name__)

#: Lo que responde el modelo cuando las fuentes no bastan (se le pide literal).
MARCA_ABSTENCION = "SIN_INFORMACION_SUFICIENTE"
_CITA = re.compile(r"\[(\d{1,3})\]")
MODOS = ("generada", "local", "extractos", "abstencion")


# ── Límites ──────────────────────────────────────────────────────────────────

def preguntas_ultimo_minuto(db, org: str, user_id: str) -> int:
    from app.models.conocimiento import ConocimientoPregunta as P
    desde = datetime.now(timezone.utc) - timedelta(seconds=60)
    return int(db.query(func.count(P.id)).filter(P.organization_id == org, P.user_id == user_id,
                                                 P.created_at >= desde).scalar() or 0)


def gasto_de_hoy(db, org: str) -> float:
    from app.db.session import sin_filtro_de_tenant
    from app.models.ai_providers import AIUsageLog
    inicio = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    with sin_filtro_de_tenant(db):
        return float(db.query(func.sum(AIUsageLog.cost_usd)).filter(
            AIUsageLog.organization_id == org, AIUsageLog.module == ajustes.MODULO_IA,
            AIUsageLog.created_at >= inicio, AIUsageLog.success == True,  # noqa: E712  comparación SQL
        ).scalar() or 0)


def comprobar_limites(db, org: str, user_id: str, aj: ajustes.AjustesDePregunta) -> None:
    from app.core.codigos_de_error import error
    from app.core.modulos_ia import comprobar_modulo
    if aj.por_minuto and preguntas_ultimo_minuto(db, org, user_id) >= aj.por_minuto:
        raise error(429, "conocimiento_limite_por_minuto", {"Retry-After": "60"}, n=aj.por_minuto)
    if aj.gasto_diario > 0 and gasto_de_hoy(db, org) >= aj.gasto_diario:
        raise error(429, "conocimiento_tope_de_gasto", tope=f"{aj.gasto_diario:.2f}")
    comprobar_modulo(db, org, ajustes.MODULO_IA, user_id)


# ── Prompt y citas ───────────────────────────────────────────────────────────

def momento(segundos) -> str:
    """F5: `75.4` → `1:15` (`h:mm:ss` desde una hora)."""
    try:
        total = int(float(segundos))
    except (TypeError, ValueError):
        return "-"
    h, resto = divmod(max(0, total), 3600)
    m, s_ = divmod(resto, 60)
    return f"{h}:{m:02d}:{s_:02d}" if h else f"{m}:{s_:02d}"


def _ubicacion(r) -> str:
    segundo = getattr(r, "segundo_ini", None)
    partes = [f"versión {r.version_num}" if r.version_num else None,
              f"hoja {r.hoja}" if r.hoja else None,
              f"página {r.pagina}" if r.pagina else None,
              f"minuto {momento(segundo)}" if segundo is not None else None,
              f"{'fila' if r.hoja else 'párrafo'} {r.parrafo}" if r.parrafo and segundo is None else None]
    return ", ".join(p for p in partes if p)


def fuentes_para_el_modelo(resultados) -> str:
    return "\n\n".join(f"[{n}] «{r.titulo or r.fuente}» ({_ubicacion(r)})\n{r.texto}"
                       for n, r in enumerate(resultados, start=1))


def sistema(idioma: str) -> str:
    from app.services.formato_regional import instruccion_de_idioma
    return (
        "Respondes preguntas SOLO con las fuentes numeradas que se te dan (fragmentos de documentos de la "
        "empresa que la persona puede leer). Reglas:\n"
        "- Cada dato de la respuesta lleva detrás la cita de su fuente entre corchetes, p. ej. [1] o [2][3].\n"
        "- Solo puedes citar los números de las fuentes dadas. No inventes datos, números ni fuentes.\n"
        f"- Si las fuentes no bastan para responder, responde exactamente {MARCA_ABSTENCION} y nada más.\n"
        "- Sé breve y preciso; no repitas las fuentes enteras.\n"
        + instruccion_de_idioma(idioma)
    )


def citas_usadas(texto: str, total: int) -> list[int]:
    """Números citados en `texto`, en orden de aparición, sin repetir y dentro de rango (1..total)."""
    vistos: list[int] = []
    for m in _CITA.finditer(texto or ""):
        n = int(m.group(1))
        if 1 <= n <= total and n not in vistos:
            vistos.append(n)
    return vistos


def _linea_de_cita(idioma: str, cita: dict) -> str:
    from app.services.textos_de_salida import texto
    donde = ""
    if cita.get("hoja"):
        donde = texto("conocimiento.cita_hoja", idioma, hoja=cita["hoja"], parrafo=cita.get("parrafo") or "-")
    else:
        if cita.get("pagina"):
            donde += texto("conocimiento.cita_pagina", idioma, pagina=cita["pagina"])
        if cita.get("segundo") is not None:
            donde += texto("conocimiento.cita_segundo", idioma, momento=momento(cita["segundo"]))
        elif cita.get("parrafo"):
            donde += texto("conocimiento.cita_parrafo", idioma, parrafo=cita["parrafo"])
    return texto("conocimiento.cita", idioma, n=cita["n"], titulo=cita.get("titulo") or "-",
                 version=cita.get("version") or "-", pagina=donde)


def _respuesta_de_extractos(idioma: str, cabecera: str, citas: list[dict]) -> str:
    lineas = [cabecera]
    for c in citas:
        lineas.append(f"{_linea_de_cita(idioma, c)}: «{c.get('extracto') or ''}»")
    return "\n".join(lineas)


def _nivel(idioma: str, nivel: Optional[str]) -> str:
    from app.services.textos_de_salida import texto
    return texto(f"conocimiento.nivel.{nivel}", idioma) if nivel else "-"


def _proveedor_de_la_ultima_llamada(db, org, user_id) -> Optional[str]:
    from app.models.ai_providers import AIProvider, AIUsageLog
    fila = (db.query(AIUsageLog.provider_id).filter(AIUsageLog.organization_id == org, AIUsageLog.user_id == user_id,
                                                    AIUsageLog.module == ajustes.MODULO_IA)
            .order_by(AIUsageLog.created_at.desc()).first())
    if not fila or not fila[0]:
        return None
    return proveedores.nombre(db.get(AIProvider, fila[0]))


# ── La pregunta ──────────────────────────────────────────────────────────────

def _redactada(db, user, texto: str) -> str:
    try:
        from app.services.ai_provider_service.gobernanza import redactar_contexto
        return redactar_contexto(db, texto, user, ajustes.MODULO_IA) or texto
    except Exception:  # noqa: BLE001  sin motor de gobernanza se guarda tal cual (igual que call_ai)
        logger.debug("_redactada: excepcion ignorada", exc_info=True)
        return texto


def preguntar(db, user, pregunta: str, *, canal: str, documento_ids: Optional[list[str]] = None,
              carpeta_id: Optional[str] = None) -> dict:
    """Responde con cita (o se abstiene, o da extractos). Confirma la transacción."""
    from app.core.codigos_de_error import error
    from app.models.conocimiento import ConocimientoPregunta
    from app.services.audit import audit_log
    from app.services.documentos.comun import empresa_de, tope_ia_externa
    from app.services.formato_regional import idioma_de_salida

    consulta = (pregunta or "").strip()[:4000]
    if not consulta:
        raise error(422, "conocimiento_pregunta_vacia")
    if canal not in ajustes.CANALES:
        raise error(422, "conocimiento_canal_no_valido", canal=canal)
    org = empresa_de(db, user)
    if not org:
        raise error(409, "empresa_requerida", tabla="conocimiento_preguntas")
    aj = ajustes.de_pregunta(db, org)
    aj_busqueda = ajustes.de_busqueda(db, org)
    comprobar_limites(db, org, user.id, aj)

    t0 = time.monotonic()
    idioma = (idioma_de_salida(db, user_id=user.id, org_id=org) or IDIOMA_DE_RESPALDO)
    b = _buscar.buscar(db, user, consulta, documento_ids=documento_ids, carpeta_id=carpeta_id, org=org, idioma=idioma)
    fuentes = [r.cita(n, aj_busqueda.extracto) for n, r in enumerate(b.resultados, start=1)]
    clas_max = b.clasificacion_max
    tope = tope_ia_externa(db, org)
    modo, respuesta, citas, proveedor, aviso = responder(db, org, consulta, b, fuentes, idioma, aj,
                                                         user_id=user.id, tope=tope)

    ms = int((time.monotonic() - t0) * 1000)
    fila = ConocimientoPregunta(
        organization_id=org, user_id=user.id, canal=canal, pregunta=_redactada(db, user, consulta),
        pregunta_huella=_buscar.huella_de(consulta), idioma=idioma[:10], respuesta=respuesta,
        citas=citas_para_guardar(citas),
        modo=modo, abstencion=modo == "abstencion", busqueda=b.modo, proveedor=proveedor,
        clasificacion_max=clas_max, ms=ms)
    db.add(fila)
    db.flush()
    if modo == "abstencion":
        apuntar_hueco(db, org, fila.pregunta, f"indice_{canal}")
    entrada = audit_log(db, user, "CONOCIMIENTO_PREGUNTA", "conocimiento_preguntas", fila.id, None, metadata={
        "canal": canal, "modo": modo, "busqueda": b.modo, "pregunta_huella": fila.pregunta_huella,
        "proveedor": proveedor, "clasificacion_max": clas_max, "tope_ia_externa": tope,
        "citas": citas_para_auditar(citas),
    })
    if getattr(entrada, "organization_id", None) is None:
        entrada.organization_id = org
    db.commit()

    salida = {"pregunta_id": fila.id, "respuesta": respuesta, "modo": modo, "abstencion": modo == "abstencion",
              "citas": citas, "fuentes": fuentes, "sin_citas": modo in ("generada", "local") and not citas,
              "busqueda": b.modo, "motivo": b.motivo, "proveedor": proveedor, "clasificacion_max": clas_max,
              "aviso": aviso, "idioma": idioma, "ms": ms}
    return para_canal(db, org, salida, canal, idioma, tope)


_CAMPOS_GUARDADOS = ("n", "fuente", "fuente_id", "titulo", "version_id", "version", "pagina", "parrafo", "hoja",
                     "segundo", "segundo_fin", "fragmento_id", "clasificacion", "origen")


def citas_para_guardar(citas: list[dict]) -> list[dict]:
    return [{k: c.get(k) for k in _CAMPOS_GUARDADOS} for c in citas]


def citas_para_auditar(citas: list[dict]) -> list[dict]:
    """Fuente, versión, página, párrafo y segundo; nunca el texto."""
    return [{"fuente": c["fuente"], "fuente_id": c["fuente_id"], "version_id": c.get("version_id"),
             "pagina": c.get("pagina"), "parrafo": c.get("parrafo"), "segundo": c.get("segundo")} for c in citas]


def responder(db, org: str, consulta: str, b, fuentes: list[dict], idioma: str, aj, *, user_id: Optional[str],
              tope: str) -> tuple:
    """`(modo, respuesta, citas, proveedor, aviso)` con la regla D6 (§18). La comparten la pantalla,
    Nexus, MCP y el portal de clientes (F5): sin fuentes, abstención; por encima del tope, IA local o
    extractos; la IA externa solo con lo que no pasa del tope."""
    from app.core.codigos_de_error import error
    from app.services.ai_provider_service import call_ai, es_aviso_de_ia
    from app.services.ai_provider_service.gobernanza import es_bloqueo_de_entrada
    from app.services.documentos.comun import CLASIFICACIONES, por_encima
    from app.services.textos_de_salida import texto as _texto
    clas_max = b.clasificacion_max
    por_encima_del_tope = bool(clas_max in CLASIFICACIONES and por_encima(clas_max, tope))
    modo, respuesta, citas, proveedor, aviso = "abstencion", _texto("conocimiento.abstencion", idioma), [], None, None
    if not b.abstencion and b.resultados:
        local = proveedores.proveedor_local(db, org) if por_encima_del_tope else None
        if por_encima_del_tope and local is None:
            modo, citas = "extractos", fuentes
            respuesta = _respuesta_de_extractos(idioma, _texto("conocimiento.solo_extractos", idioma,
                                                               nivel=_nivel(idioma, clas_max)), citas)
            aviso = "conocimiento_sin_ia_local"
        else:
            modo = "local" if local is not None else "generada"
            salida = call_ai(
                db, [{"role": "user", "content": f"FUENTES:\n\n{fuentes_para_el_modelo(b.resultados)}\n\n"
                                                 f"PREGUNTA: {consulta}"}],
                system=sistema(idioma), module=ajustes.MODULO_IA, user_id=user_id, max_tokens=aj.tokens_max,
                provider_id=local.id if local is not None else None, organization_id=org,
                model=proveedores.modelo_local(local) if local is not None else None,
                respaldo=local is None, temperature=aj.temperatura)
            if es_bloqueo_de_entrada(salida):
                raise error(403, "conocimiento_pregunta_bloqueada")
            if es_aviso_de_ia(salida) or not (salida or "").strip():
                modo, citas, aviso = "extractos", fuentes, "conocimiento_ia_no_disponible"
                respuesta = _respuesta_de_extractos(idioma, _texto("conocimiento.sin_ia", idioma), citas)
            elif MARCA_ABSTENCION in salida:
                modo, respuesta, citas = "abstencion", _texto("conocimiento.abstencion", idioma), []
            else:
                respuesta = salida.strip()
                citas = [fuentes[n - 1] for n in citas_usadas(respuesta, len(fuentes))]
                proveedor = (proveedores.nombre(local) if local is not None
                             else _proveedor_de_la_ultima_llamada(db, org, user_id))
    return modo, respuesta, citas, proveedor, aviso


def apuntar_hueco(db, org: str, pregunta: Optional[str], origen: str) -> None:
    """F4 (30-11-2026): una abstención (o una respuesta valorada como mala) es un hueco de
    conocimiento: va a la lista de preguntas sin respuesta de la KB (`sd_kb_gaps`), agrupada con las
    repetidas, con su origen. Con la pregunta ya redactada por la gobernanza de IA. Nunca lanza."""
    if not pregunta:
        return
    try:
        from app.services.service_desk.kb_calidad import registrar_hueco
        with db.begin_nested():
            registrar_hueco(db, pregunta, origen, org=org)
    except Exception:  # noqa: BLE001  el hueco no debe tumbar la respuesta
        logger.warning("conocimiento: no se pudo apuntar el hueco", exc_info=True)


def valorar(db, user, pregunta_id: str, valor: int, comentario: Optional[str] = None) -> dict:
    """+1 / −1 de quien hizo la pregunta, con comentario opcional (F4, 30-11-2026). Confirma.

    Se puede cambiar (vale la última). Un −1 apunta la pregunta como hueco de conocimiento
    (`indice_valoracion`), igual que una abstención. Auditado (`CONOCIMIENTO_VALORACION`, sin el
    texto del comentario: solo si lo hay y su huella)."""
    from app.core.codigos_de_error import error
    from app.models.conocimiento import ConocimientoPregunta as P
    from app.services.audit import audit_log
    from app.services.documentos.comun import empresa_de
    if valor not in (1, -1):
        raise error(422, "conocimiento_valoracion_no_valida")
    org = empresa_de(db, user)
    fila = db.query(P).filter(P.id == pregunta_id, P.organization_id == org, P.user_id == user.id).first()
    if fila is None:
        raise error(404, "no_encontrado", que="pregunta")
    antes = fila.valoracion
    texto = (comentario or "").strip()[:2000] or None
    fila.valoracion, fila.valoracion_comentario = valor, texto
    fila.valorada_en = datetime.now(timezone.utc)
    if valor == -1 and antes != -1:
        apuntar_hueco(db, org, fila.pregunta, "indice_valoracion")
    entrada = audit_log(db, user, "CONOCIMIENTO_VALORACION", "conocimiento_preguntas", fila.id, None, metadata={
        "valor": valor, "antes": antes, "comentario": bool(texto),
        "comentario_huella": _buscar.huella_de(texto) if texto else None, "modo": fila.modo})
    if getattr(entrada, "organization_id", None) is None:
        entrada.organization_id = org
    db.commit()
    return {"pregunta_id": fila.id, "valoracion": valor, "comentario": texto}


def para_canal(db, org, salida: dict, canal: str, idioma: str, tope: str) -> dict:
    """D6 para Nexus y MCP: lo que pasa del tope no vuelve en claro a otro modelo de IA."""
    if canal not in ajustes.CANALES_HACIA_IA:
        return salida
    from app.services.documentos.comun import CLASIFICACIONES, por_encima
    from app.services.textos_de_salida import texto as _texto

    def retenido(c: dict) -> dict:
        nivel = c.get("clasificacion")
        if nivel in CLASIFICACIONES and por_encima(nivel, tope):
            return {**c, "extracto": None, "extracto_retenido": True}
        return c

    salida = {**salida, "citas": [retenido(c) for c in salida["citas"]],
              "fuentes": [retenido(c) for c in salida["fuentes"]]}
    nivel = salida.get("clasificacion_max")
    if nivel in CLASIFICACIONES and por_encima(nivel, tope) and not salida["abstencion"]:
        salida["respuesta"] = _texto("conocimiento.retenido_para_ia", idioma, nivel=_nivel(idioma, nivel),
                                     pregunta_id=salida["pregunta_id"])
        salida["respuesta_retenida"] = True
    return salida


# ── Historial y RGPD ─────────────────────────────────────────────────────────

def mis_preguntas(db, user, *, pagina: int = 1, tam: int = 25) -> dict:
    from app.models.conocimiento import ConocimientoPregunta as P
    from app.services.documentos.comun import empresa_de
    org = empresa_de(db, user)
    q = db.query(P).filter(P.organization_id == org, P.user_id == user.id)
    total = q.count()
    filas = q.order_by(P.created_at.desc()).offset((max(1, pagina) - 1) * tam).limit(tam).all()
    return {"items": [{"id": p.id, "canal": p.canal, "pregunta": p.pregunta, "respuesta": p.respuesta,
                       "citas": p.citas or [], "modo": p.modo, "abstencion": bool(p.abstencion),
                       "valoracion": p.valoracion, "valoracion_comentario": p.valoracion_comentario,
                       "created_at": p.created_at.isoformat() if p.created_at else None} for p in filas],
            "total": total, "page": max(1, pagina), "page_size": tam}
