"""Máquina de estados de la pregunta en lenguaje natural (docs/MOTOR_ANALITICO.md §11.1).

```
límites → conversación → entendiendo (contexto + ejemplo exacto | plan del modelo)
        → ¿aclarar? ──sí──> aclaración (fin)
        → consultando (métrica certificada | SQL validado | explicar cambio)
             ↺ corrección si el plan se rechaza, falla o la verificación encuentra un fallo
               (como mucho ANALITICA_REINTENTOS)
        → verificando → dibujando → redactando → respuesta (fin)
```

Síncrona y sin LangGraph. `eventos()` es un generador de diccionarios que la API sirve por
SSE (`fase`, `aclaracion`, `respuesta`, `error`) y `preguntar()` lo consume entero. Todo SQL
va por el camino único de F1 (`servicio.consultar_metrica` / `servicio.ejecutar_sql`):
política, enrutado D1, auditoría (también de cada rechazo) y recibo firmado.

GRC: cada pregunta deja su fila FINAL en `analitica_preguntas` (estado `ok`, `vacio`,
`aclarar` o `error`, con `respuesta`, verificación, confianza, gráfico, tokens y coste) y
un evento encadenado `analitica.pregunta` con la huella del texto (no el texto: el texto
vive en su tabla, con retención, bloqueo legal y RGPD). Los límites (ritmo, gasto, módulo)
cortan antes de crear filas y quedan como evento `analitica.limite`.
"""
from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Iterator, Optional

from sqlalchemy.orm import Session

from app.core.errores import ErrorDeDominio
from app.services.analitica.ajustes import volcar
from app.services.analitica.pregunta import ia

logger = logging.getLogger("contecflow.analitica")

FASES = ("entendiendo", "consultando", "verificando", "dibujando", "redactando")
#: Códigos que NO se corrigen replanificando (límites, permisos, IA caída).
_NO_CORREGIBLES = frozenset({"analitica_limite_por_minuto", "analitica_tope_de_gasto", "analitica_ia_no_disponible",
                             "analitica_ia_bloqueada", "analitica_tiempo_agotado", "analitica_campo_no_valido",
                             "analitica_ocupada",
                             "ia_presupuesto_diario_agotado", "modulo_ia_desactivado", "modulo_ia_no_activado",
                             "modulo_ia_limite_diario"})


class _Corregir(Exception):
    """El plan no sirvió: se replanifica con este motivo (si quedan intentos)."""

    def __init__(self, motivo: str, codigo: Optional[str] = None, exc: Optional[Exception] = None):
        super().__init__(motivo)
        self.motivo = motivo
        self.codigo = codigo
        self.exc = exc   # el error original: es el que sube si se acaban los intentos


def _huella(texto: str) -> str:
    return hashlib.sha256((texto or "").encode("utf-8")).hexdigest()[:16]


def resolver_idioma(db: Session, usuario, cabecera: Optional[str] = None) -> str:
    """El idioma de la respuesta: el de la interfaz (cabecera) o el del perfil; es/en/zh."""
    from app.services.analitica.pregunta.limites import IDIOMAS, idioma_valido
    if cabecera and cabecera[:2].lower() in IDIOMAS:
        return cabecera[:2].lower()
    try:
        from app.services.formato_regional import idioma_de_salida
        return idioma_valido(idioma_de_salida(db, user_id=getattr(usuario, "id", None),
                                              org_id=getattr(usuario, "organization_id", None)))
    except Exception:  # noqa: BLE001
        logger.debug("resolver_idioma: excepcion ignorada", exc_info=True)
        return "es"


def _ev_error(exc: Exception) -> dict:
    from app.core.codigos_de_error import texto
    if isinstance(exc, ia.IANoDisponible):
        return {"tipo": "error", "estado_http": 503 if exc.codigo == "analitica_ia_no_disponible" else 422,
                "codigo": exc.codigo, "params": {}, "mensaje": texto(exc.codigo)}
    codigo = getattr(exc, "code", None) or getattr(exc, "codigo", None) or "analitica_error_interno"
    params = getattr(exc, "params", None) or {}
    estado = getattr(exc, "status_code", None) or (429 if codigo == "ia_presupuesto_diario_agotado" else 500)
    detalle = getattr(exc, "detail", None)
    return {"tipo": "error", "estado_http": int(estado), "codigo": codigo, "params": params,
            "mensaje": detalle if isinstance(detalle, str) else texto(codigo, params)}


def _auditar_limite(db: Session, usuario, org: str, ev: dict) -> None:
    from app.services.audit import audit_log
    try:
        audit_log(db, usuario, "REJECT", "analitica_preguntas", None, ev["codigo"],
                  metadata={"evento": "analitica.limite", "codigo": ev["codigo"]})
        db.commit()
    except Exception:  # noqa: BLE001
        db.rollback()
        logger.warning("analitica: no se pudo auditar un límite", exc_info=True)


# ── Planificar ───────────────────────────────────────────────────────────────

def _planificar(db, usuario, ctx, texto: str, ajustes, uso: ia.Uso, correccion: Optional[str] = None) -> dict:
    from app.services.analitica.pregunta import prompts
    sistema = prompts.sistema_plan(ctx)
    plan, _crudo, u = ia.llamar_json(db, usuario, ctx.org, sistema, prompts.mensaje_plan(ctx, texto, correccion),
                                     ajustes)
    uso.sumar(u)
    if not plan or plan.get("accion") not in prompts.ACCIONES:
        plan, _crudo, u = ia.llamar_json(
            db, usuario, ctx.org, sistema,
            prompts.mensaje_plan(ctx, texto, "No devolviste un JSON válido con una acción de la lista."), ajustes)
        uso.sumar(u)
    if not plan or plan.get("accion") not in prompts.ACCIONES:
        from app.core.codigos_de_error import error
        raise error(502, "analitica_plan_no_valido")
    return plan


def _plan_de_ejemplo(ctx, ej) -> Optional[dict]:
    from app.services.analitica.ajustes import cargar
    consulta = cargar(ej.plan, None)
    if consulta and ctx.metrica(consulta.get("metric", "")):
        return {"accion": "metrica", "claridad": 10, "metrica": consulta}
    if ej.sql and ctx.texto_esquema:
        return {"accion": "sql", "claridad": 10, "sql": ej.sql}
    return None


# ── Ejecutar un plan ─────────────────────────────────────────────────────────

def _ejecutar_metrica(db, usuario, ctx, plan: dict, *, preferencia: str, frescura_max_min: Optional[int],
                     comunes: dict) -> dict:
    from app.services.analitica import servicio
    from app.services.analitica.metricas.modelo import MetricQuery
    datos = plan.get("metrica") if isinstance(plan.get("metrica"), dict) else {}
    try:
        consulta = MetricQuery.model_validate(datos)
    except Exception as exc:  # noqa: BLE001  pydantic
        raise _Corregir(f"La intención de la métrica no es válida: {str(exc)[:400]}")
    if ctx.metrica(consulta.metric) is None:
        raise _Corregir(f"La métrica «{consulta.metric}» no está en la lista de métricas certificadas.")
    # `presentar=False`: el flujo verifica con las claves y presenta él mismo (misma capa, paso 5).
    r = servicio.consultar_metrica(db, usuario, consulta.metric, consulta, preferencia=preferencia,
                                   frescura_max_min=frescura_max_min, presentar=False, **comunes)
    return {**r, "_consulta": consulta.model_dump()}


def _ejecutar_sql(db, usuario, ctx, plan: dict, *, preferencia: str, frescura_max_min: Optional[int],
                  comunes: dict) -> dict:
    from app.services.analitica import servicio
    sql = str(plan.get("sql") or "").strip()
    if not sql:
        raise _Corregir("Falta el SQL.")
    r = servicio.ejecutar_sql(db, usuario, sql, preferencia=preferencia, frescura_max_min=frescura_max_min,
                              presentar=False, **comunes)
    return {**r, "_sql_modelo": sql}


def _ejecutar_explicar(db, usuario, ctx, plan: dict, *, preferencia: str, frescura_max_min: Optional[int],
                       comunes: dict) -> dict:
    from app.services.analitica.explicar import cambio
    datos = plan.get("explicar") if isinstance(plan.get("explicar"), dict) else {}
    clave = str(datos.get("metric") or "")
    if ctx.metrica(clave) is None:
        raise _Corregir(f"La métrica «{clave}» no está en la lista de métricas certificadas.")
    r = cambio.explicar(db, usuario, clave, datos.get("periodo_a") or {}, datos.get("periodo_b") or {},
                        dimension=datos.get("dimension") or None, preferencia=preferencia, **comunes)
    return {**r, "_explicar": datos}


#: Acción del plan -> cómo se ejecuta por el camino único.
_EJECUTORES = {"metrica": _ejecutar_metrica, "sql": _ejecutar_sql, "explicar": _ejecutar_explicar}


def _corregible(exc: ErrorDeDominio) -> Optional[_Corregir]:
    """El `_Corregir` con que se replanifica un error del motor; None si no se corrige replanificando."""
    if exc.code == "analitica_sql_libre_desactivado":
        return _Corregir("Esta empresa no permite SQL libre: usa una métrica certificada o «fuera_de_alcance».",
                         exc.code, exc)
    if exc.code and exc.code.startswith("analitica_") and exc.code not in _NO_CORREGIBLES:
        return _Corregir(f"{exc.code}: {exc.detail}"[:800], exc.code, exc)
    return None


def _ejecutar(db, usuario, ctx, plan: dict, texto: str, *, canal: str, conversacion_id: str, preferencia: str,
              frescura_max_min: Optional[int]) -> dict:
    """Ejecuta el plan por el camino único. `_Corregir` si el plan no sirve; lo demás sube."""
    accion = plan.get("accion")
    comunes = dict(org_id=ctx.org, canal=canal, pregunta=texto, idioma=ctx.idioma, conversacion_id=conversacion_id)
    ejecutor = _EJECUTORES.get(accion)
    if ejecutor is not None:
        try:
            return ejecutor(db, usuario, ctx, plan, preferencia=preferencia, frescura_max_min=frescura_max_min,
                            comunes=comunes)
        except ErrorDeDominio as exc:
            corregir = _corregible(exc)
            if corregir is None:
                raise
            raise corregir
    from app.core.codigos_de_error import error
    if accion == "fuera_de_alcance":
        raise error(422, "analitica_sin_respuesta" if ctx.limites.sql_libre else "analitica_sin_metrica_sql_apagado")
    raise _Corregir(f"Acción desconocida: {accion!r}.")


# ── Fila final ───────────────────────────────────────────────────────────────

def _fila_final(db, usuario, ctx_org: str, *, pregunta_id: Optional[str], canal: str, conversacion_id: str,
                texto: str, original: str, estado: str, modo: str, respuesta: dict, plan: dict, idioma: str,
                uso: ia.Uso, ms: int, verificacion=None, confianza=None, grafico=None, alcance=None):
    """Completa la fila de la consulta ejecutada o crea la del turno (aclarar o error)."""
    from app.models.analitica import AnaliticaPregunta
    from app.services.analitica.gobierno.auditoria import registrar
    from app.services.audit import audit_log
    fila = None
    if pregunta_id:
        fila = db.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == ctx_org,
                                                  AnaliticaPregunta.id == pregunta_id).first()
    if fila is None:
        fila, _ = registrar(db, usuario, ctx_org, canal=canal, pregunta=texto, modo=modo, alcance=alcance,
                            estado=estado, conversacion_id=conversacion_id, idioma=idioma, con_recibo=False,
                            evento={"aclarar": "analitica.aclarar"}.get(estado, "analitica.error"),
                            motivo_rechazo=(respuesta.get("error") or {}).get("codigo"))
    fila.conversacion_id = conversacion_id
    fila.respuesta = volcar(respuesta)
    fila.plan = volcar({**plan, "origen": "pregunta", "pregunta_original": original})
    fila.verificacion = volcar(verificacion) if verificacion is not None else fila.verificacion
    fila.confianza = confianza
    fila.grafico = volcar(grafico) if grafico is not None else None
    fila.tokens = uso.tokens
    fila.coste = round(uso.coste, 6)
    fila.ms = ms
    fila.idioma = idioma
    audit_log(db, usuario, "QUERY", "analitica_preguntas", fila.id, plan.get("accion") or estado,
              metadata={"evento": "analitica.pregunta", "estado": estado, "accion": plan.get("accion"),
                        "conversacion_id": conversacion_id, "huella_pregunta": _huella(original),
                        "metrica": fila.metrica_clave, "confianza": confianza, "intentos": plan.get("intentos", 0),
                        "tokens": uso.tokens, "coste": round(uso.coste, 6), "canal": canal,
                        "ejemplo_id": plan.get("ejemplo_id")})
    db.commit()
    return fila


def _marcar_descartada(db, org: str, pregunta_id: Optional[str], motivo: str) -> None:
    """Una consulta ejecutada cuyo plan se corrigió después: queda auditada, fuera del historial."""
    from app.models.analitica import AnaliticaPregunta
    if not pregunta_id:
        return
    fila = db.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == org,
                                              AnaliticaPregunta.id == pregunta_id).first()
    if fila is not None:
        fila.plan = volcar({"rol": "descartada", "motivo": motivo[:500]})
        db.commit()


# ── El flujo ─────────────────────────────────────────────────────────────────

@dataclass
class _Turno:
    """Lo que identifica un turno de la conversación y se guarda en su fila final."""
    db: Session
    usuario: Any
    org: str
    canal: str
    conversacion_id: str
    texto: str          # la pregunta con sus aclaraciones
    original: str       # la pregunta tal cual la escribió la persona
    idioma: str
    inicio: float       # `time.monotonic()` al empezar
    uso: ia.Uso = field(default_factory=lambda: ia.Uso())
    plan: dict = field(default_factory=dict)

    def guardar(self, **kw):
        """La fila final del turno (`_fila_final`) con los datos comunes y los ms transcurridos."""
        return _fila_final(self.db, self.usuario, self.org, canal=self.canal, conversacion_id=self.conversacion_id,
                           texto=self.texto, original=self.original, idioma=self.idioma, uso=self.uso,
                           ms=int((time.monotonic() - self.inicio) * 1000), **kw)

    def gasto(self) -> dict:
        return {"tokens": self.uso.tokens, "coste": round(self.uso.coste, 6)}


def _limites_y_conversacion(db: Session, usuario, org: str, original: str, conversacion_id: Optional[str],
                            canal: str, idioma: str):
    """Paso 1: límites (cortan antes de crear filas: no consumen la cuota) y la conversación. (ajustes, conv)."""
    from app.core.codigos_de_error import error
    from app.services.analitica.gobierno.alcance import capacidades
    from app.services.analitica.pregunta import conversaciones, limites
    if not original:
        raise error(422, "analitica_pregunta_vacia")
    if "analitica.preguntar" not in capacidades(db, usuario) and not getattr(usuario, "is_superadmin", False):
        raise error(403, "sin_permiso")
    ajustes = limites.ajustes_pregunta(db, org)
    limites.comprobar_ritmo(db, org, usuario.id, ajustes)
    limites.comprobar_modulo(db, org, usuario.id)
    limites.comprobar_gasto(db, org, ajustes)
    conv = (conversaciones.obtener(db, usuario, org, conversacion_id) if conversacion_id
            else conversaciones.crear(db, usuario, org, canal=canal, idioma=idioma))
    conversaciones.tocar(conv, original)
    db.commit()
    return ajustes, conv


def _ev_sin_empezar(db: Session, usuario, org: str, exc: Exception) -> dict:
    """El evento de error de un límite o fallo antes de empezar (sin fila: no consume cuota)."""
    db.rollback()
    ev = _ev_error(exc)
    if ev["estado_http"] == 429:
        _auditar_limite(db, usuario, org, ev)
    if not isinstance(exc, ErrorDeDominio) and ev["codigo"] == "analitica_error_interno":
        logger.exception("analitica: fallo antes de empezar la pregunta")
    return ev


def _plan_inicial(turno: _Turno, ctx, ajustes) -> None:
    """Paso 2: el plan de un ejemplo validado exacto o, si no hay, el del modelo (en `turno.plan`)."""
    from app.services.analitica.mejora import ejemplos
    ej = ejemplos.exacto(turno.db, turno.org, turno.texto)
    plan_ej = _plan_de_ejemplo(ctx, ej) if ej is not None else None
    if plan_ej is None:
        turno.plan = _planificar(turno.db, turno.usuario, ctx, turno.texto, ajustes, turno.uso)
        return
    turno.plan = {**plan_ej, "ejemplo_id": ej.id}
    ejemplos.apuntar_uso(ej)
    turno.db.commit()


def _ev_aclaracion(turno: _Turno, ctx, veredicto) -> dict:
    respuesta = {"texto": veredicto.motivo, "aclaracion": veredicto.como_dict()}
    fila = turno.guardar(pregunta_id=None, estado="aclarar", modo="aclarar", respuesta=respuesta,
                         plan={"accion": "aclarar", "claridad": veredicto.claridad}, alcance=ctx.alcance.como_dict())
    return {"tipo": "aclaracion", "pregunta_id": fila.id, "conversacion_id": turno.conversacion_id,
            "estado": "aclarar", **respuesta, "idioma": turno.idioma, "uso": turno.gasto()}


def _verificar(turno: _Turno, ctx, resultado: dict) -> list:
    from app.services.analitica.ajustes import ajuste
    from app.services.analitica.pregunta import verificacion
    plan = turno.plan
    return verificacion.verificar(
        turno.texto, accion=plan.get("accion"), consulta=resultado.get("_consulta"),
        sql_modelo=resultado.get("_sql_modelo"), columnas=resultado["columnas"],
        filas=resultado["filas"], truncado=bool(resultado.get("truncado")),
        decision=resultado.get("motor"), metrica=resultado.get("metrica") or {}, esquema=ctx.esquema,
        frescura_reciente_min=int(ajuste(turno.db, "ANALITICA_FRESCURA_RECIENTE_MIN", turno.org)))


def _sin_intentos(corr: _Corregir):
    """Sin intentos (la verificación no corrige en el último: se entrega con confianza baja)."""
    from app.core.codigos_de_error import error
    if corr.codigo == "analitica_sql_libre_desactivado":
        raise error(422, "analitica_sin_metrica_sql_apagado")
    if corr.exc is not None:
        raise corr.exc
    raise error(422, "analitica_plan_no_valido")


def _replanificar(turno: _Turno, ctx, ajustes, motivo: str) -> dict:
    plan = _planificar(turno.db, turno.usuario, ctx, turno.texto, ajustes, turno.uso, correccion=motivo)
    if plan.get("accion") == "aclarar":
        # A mitad de corrección no se repregunta: o hay plan, o no hay respuesta.
        plan = {**plan, "accion": "fuera_de_alcance"}
    return plan


def _consultar(turno: _Turno, ctx, ajustes, *, preferencia: str, frescura_max_min: Optional[int]):
    """Paso 4: consultar, verificar y corregir. Emite las fases; devuelve (resultado, checks, intentos)."""
    from app.services.analitica.pregunta import verificacion
    intentos = 0
    resultado: dict = {}
    checks: list = []
    ultima_pregunta_id: Optional[str] = None
    while True:
        yield {"tipo": "fase", "fase": "consultando", "accion": turno.plan.get("accion"), "intento": intentos}
        try:
            resultado = _ejecutar(turno.db, turno.usuario, ctx, turno.plan, turno.texto, canal=turno.canal,
                                  conversacion_id=turno.conversacion_id, preferencia=preferencia,
                                  frescura_max_min=frescura_max_min)
            ultima_pregunta_id = resultado.get("pregunta_id")
            yield {"tipo": "fase", "fase": "verificando"}
            checks = _verificar(turno, ctx, resultado)
            if verificacion.fallos(checks) and turno.plan.get("accion") in ("metrica", "sql") \
                    and not turno.plan.get("ejemplo_id") and intentos < ajustes.reintentos:
                raise _Corregir("La verificación encontró fallos: " + verificacion.texto_para_corregir(checks))
            break
        except _Corregir as corr:
            if intentos >= ajustes.reintentos:
                _sin_intentos(corr)
            if ultima_pregunta_id and resultado.get("pregunta_id") == ultima_pregunta_id:
                _marcar_descartada(turno.db, turno.org, ultima_pregunta_id, corr.motivo)
            ultima_pregunta_id, resultado = None, {}
            intentos += 1
            turno.plan = _replanificar(turno, ctx, ajustes, corr.motivo)
    turno.plan["intentos"] = intentos
    if turno.plan.get("accion") == "explicar":
        for aux in resultado.get("pregunta_ids", [])[:-1]:
            _marcar_auxiliar(turno.db, turno.org, aux)
    return resultado, checks, intentos


def _metrica_de(ctx, resultado: dict, idioma: str):
    """(datos de la métrica con su etiqueta de negocio, fila de la métrica en el contexto o None)."""
    metrica_meta = resultado.get("metrica") or {}
    fila_metrica = ctx.metrica(metrica_meta.get("clave") or "")
    if fila_metrica is not None:
        from app.services.analitica.ajustes import texto as texto_i18n
        metrica_meta = {**metrica_meta, "etiqueta": texto_i18n(fila_metrica.etiqueta_i18n, idioma)}
    return metrica_meta, fila_metrica


def _respaldo(idioma: str, plan: dict, metrica_meta: dict, resultado: dict, *, cabeceras, filas, periodo,
              totales) -> str:
    """El texto determinista (si el modelo falla o se le cuela un id); «¿por qué ha cambiado?» con su plantilla."""
    from app.services.analitica.salida import narrativa
    respaldo = narrativa.determinista(idioma, accion=plan.get("accion"), metrica=metrica_meta,
                                      columnas=cabeceras, filas=filas, truncado=bool(resultado.get("truncado")),
                                      periodo=periodo, totales=totales)
    if plan.get("accion") == "explicar":
        r = resultado["resumen"]
        respaldo = narrativa.plantilla(
            idioma, "cambio", m=metrica_meta.get("etiqueta") or metrica_meta.get("clave"), a=r["total_a"],
            b=r["total_b"], d=f"{r['diferencia']:+g}",
            p="—" if r["variacion_pct"] is None else f"{r['variacion_pct']:+g} %") + " " + respaldo
    return respaldo


def _presentar_y_redactar(turno: _Turno, ctx, cat, ajustes, resultado: dict, checks: list, intentos: int):
    """Pasos 5 y 6: presentación (sin ids: código y nombre, etiquetas de negocio), gráfico, confianza y texto."""
    from app.services.analitica.salida import confianza as conf
    from app.services.analitica.salida import graficos, legible, narrativa
    db, usuario, org, idioma, plan = turno.db, turno.usuario, turno.org, turno.idioma, turno.plan
    yield {"tipo": "fase", "fase": "dibujando"}
    metrica_meta, fila_metrica = _metrica_de(ctx, resultado, idioma)
    pres = legible.presentar(db, ctx, cat, resultado["columnas"], resultado["filas"],
                             base=getattr(fila_metrica, "entidad_base", None))
    # Lo que ya viene presentado («¿por qué ha cambiado?», §18.7) conserva sus etiquetas.
    pres.etiquetas.update({c: e for c, e in (resultado.get("etiquetas") or {}).items() if c in pres.columnas})
    columnas, filas = pres.columnas, pres.filas
    cabeceras = [pres.etiquetas.get(c, c) for c in columnas]
    totales = {pres.etiquetas.get(c, c): v for c, v in pres.totales.items()}
    unidades = {pres.etiquetas.get(c, c): u for c, u in pres.unidades.items()}
    # «¿Por qué ha cambiado?» ya dice sus dos periodos en la plantilla de cambio.
    periodo = "" if plan.get("accion") == "explicar" else legible.periodo(
        idioma, consulta=resultado.get("_consulta"), sql=resultado.get("_sql_modelo"))
    titulo = legible.limpiar(str(plan.get("titulo") or "")[:200], cat)[0] or turno.original[:200]
    grafico = graficos.proponer(columnas, filas, sugerencia=plan.get("grafico"),
                                grafico_metrica=getattr(fila_metrica, "grafico_defecto", None), titulo=titulo)
    confianza = conf.calcular(accion=plan.get("accion"), estado_metrica=metrica_meta.get("estado"),
                              checks=checks, ejemplo=bool(plan.get("ejemplo_id")), intentos=intentos)

    # 6. Texto
    yield {"tipo": "fase", "fase": "redactando"}
    respaldo = _respaldo(idioma, plan, metrica_meta, resultado, cabeceras=cabeceras, filas=filas, periodo=periodo,
                         totales=totales)
    como = (f"métrica {metrica_meta.get('clave')} v{metrica_meta.get('version')}" if plan.get("accion") != "sql"
            else "SQL validado por la política")
    texto_respuesta, u = narrativa.redactar(db, usuario, org, idioma, ajustes, pregunta=turno.texto, como=como,
                                            columnas=cabeceras, filas=filas,
                                            truncado=bool(resultado.get("truncado")), verificacion=checks,
                                            respaldo=respaldo, periodo=periodo, totales=totales,
                                            unidades=unidades)
    turno.uso.sumar(u)
    # Vigilante del texto: un id que se cuela se sustituye por su etiqueta; si no se sabe cuál, el texto
    # determinista (que sale de la tabla ya presentada, sin ids).
    texto_respuesta, corregido, quedan = legible.vigilar_texto(texto_respuesta, cat, pres)
    if quedan:
        texto_respuesta = legible.vigilar_texto(respaldo, cat, pres)[0]
    avisos = [*resultado.get("avisos", []), *pres.avisos,
              *([legible.t(idioma, "aviso_texto")] if corregido or quedan else [])]
    estado = "ok" if resultado["filas"] else "vacio"
    plan_guardado = {"accion": plan.get("accion"), "claridad": plan.get("claridad"), "intentos": intentos,
                     "consulta": resultado.get("_consulta"), "sql_modelo": resultado.get("_sql_modelo"),
                     "explicar": resultado.get("_explicar"), "ejemplo_id": plan.get("ejemplo_id")}
    # 30-11-2026: la tabla también se guarda con el turno. Antes solo texto y título: al recargar la
    # conversación (justo después de contestar) la tabla desaparecía. Las filas ya vienen acotadas por
    # ANALITICA_FILAS_MAX; el turno sigue la retención, el RGPD y el bloqueo legal de `analitica_preguntas`.
    respuesta = {"texto": texto_respuesta, "titulo": titulo, "columnas": columnas, "etiquetas": pres.etiquetas,
                 "filas": filas, "truncado": bool(resultado.get("truncado")),
                 "motor": resultado.get("motor"), "avisos": avisos}
    fila = turno.guardar(pregunta_id=resultado["pregunta_id"], estado=estado, modo=plan.get("accion"),
                         respuesta=respuesta, plan=plan_guardado, verificacion=checks,
                         confianza=confianza["valor"], grafico=grafico)
    yield {"tipo": "respuesta", "pregunta_id": fila.id, "conversacion_id": turno.conversacion_id, "estado": estado,
           "accion": plan.get("accion"), "texto": texto_respuesta, "titulo": titulo,
           "columnas": columnas, "etiquetas": pres.etiquetas, "filas": filas,
           "truncado": bool(resultado.get("truncado")), "grafico": grafico, "motor": resultado.get("motor"),
           "metrica": metrica_meta or None, "sql": resultado.get("sql"), "alcance": resultado.get("alcance"),
           "verificacion": checks, "confianza": confianza, "recibo": resultado.get("recibo"),
           "recibos": resultado.get("recibos"), "explicacion": resultado.get("resumen"),
           "avisos": avisos, "ejemplo_id": plan.get("ejemplo_id"),
           "intentos": intentos, "idioma": idioma, "ms": fila.ms, "uso": turno.gasto()}


def _ev_de_fallo(turno: _Turno, exc: Exception) -> dict:
    """Toda salida con error deja su fila final y un evento de error (sin detalle interno a la persona)."""
    db = turno.db
    db.rollback()
    ev = _ev_error(exc)
    if not isinstance(exc, (ErrorDeDominio, ia.IANoDisponible)) and ev["codigo"] == "analitica_error_interno":
        logger.exception("analitica: fallo en el flujo de la pregunta")
        ev["mensaje"] = None
    try:
        fila = turno.guardar(pregunta_id=None, estado="error", modo=turno.plan.get("accion") or "error",
                             respuesta={"error": {"codigo": ev["codigo"], "params": ev["params"]}},
                             plan={"accion": turno.plan.get("accion"), "intentos": turno.plan.get("intentos", 0)})
        ev["pregunta_id"] = fila.id
    except Exception:  # noqa: BLE001
        db.rollback()
        logger.warning("analitica: no se pudo guardar la fila de error", exc_info=True)
    ev["conversacion_id"] = turno.conversacion_id
    if ev.get("mensaje") is None:
        from app.core.codigos_de_error import texto as texto_error
        ev["mensaje"] = texto_error(ev["codigo"], ev["params"])
    return ev


def eventos(db: Session, usuario, org: str, pregunta: str, *, conversacion_id: Optional[str] = None,
            aclaraciones: Optional[list] = None, canal: str = "pantalla", idioma: str = "es",
            preferencia: str = "auto", frescura_max_min: Optional[int] = None,
            sin_aclarar: bool = False) -> Iterator[dict]:
    from app.services.analitica.pregunta import aclarar, contexto, limites
    from app.services.analitica.salida import legible

    inicio = time.monotonic()
    idioma = limites.idioma_valido(idioma)
    original = " ".join((pregunta or "").split())[:4000]

    # 1. Límites (cortan antes de crear filas: no consumen la cuota)
    try:
        ajustes, conv = _limites_y_conversacion(db, usuario, org, original, conversacion_id, canal, idioma)
    except Exception as exc:  # noqa: BLE001
        yield _ev_sin_empezar(db, usuario, org, exc)
        return
    turno = _Turno(db, usuario, org, canal, conv.id, aclarar.pregunta_con_aclaraciones(original, aclaraciones or []),
                   original, idioma, inicio)
    yield {"tipo": "fase", "fase": "entendiendo", "conversacion_id": turno.conversacion_id}

    try:
        ctx = contexto.construir(db, usuario, org, idioma, turno.texto, turno.conversacion_id, ajustes.memoria_turnos)
        # 30-11-2026: etiquetas de negocio para el vigilante de la salida (nada técnico llega a la persona).
        cat = legible.catalogo(db, org, idioma, ctx.esquema, ctx.metricas)
        # 2. Plan: ejemplo validado exacto o el modelo
        _plan_inicial(turno, ctx, ajustes)

        # 3. ¿Aclarar?
        veredicto = aclarar.evaluar(turno.plan, ajustes.umbral_claridad)
        # Vigilante: sin vistas, tablas ni columnas técnicas; opciones reales, nunca «X, Y, Z».
        veredicto = legible.vigilar_aclaracion(veredicto, cat)
        # 29-11-2026: con «contesta igual» (sin_aclarar) se responde con la interpretación más probable.
        if veredicto.hay_que_preguntar and not sin_aclarar:
            yield _ev_aclaracion(turno, ctx, veredicto)
            return

        # 4. Consultar, verificar y corregir
        resultado, checks, intentos = yield from _consultar(turno, ctx, ajustes, preferencia=preferencia,
                                                            frescura_max_min=frescura_max_min)
        # 5 y 6. Presentación y texto
        yield from _presentar_y_redactar(turno, ctx, cat, ajustes, resultado, checks, intentos)
    except Exception as exc:  # noqa: BLE001  toda salida deja su fila final y un evento de error
        yield _ev_de_fallo(turno, exc)


def _marcar_auxiliar(db, org: str, pregunta_id: str) -> None:
    from app.models.analitica import AnaliticaPregunta
    fila = db.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == org,
                                              AnaliticaPregunta.id == pregunta_id).first()
    if fila is not None:
        fila.plan = volcar({"rol": "comparacion"})
        db.commit()


def preguntar(db: Session, usuario, org: str, pregunta: str, **kw: Any) -> dict:
    """El flujo entero, sin streaming: la respuesta o la aclaración; el error sube como `ErrorDeDominio`."""
    final: Optional[dict] = None
    for ev in eventos(db, usuario, org, pregunta, **kw):
        if ev["tipo"] in ("respuesta", "aclaracion"):
            final = ev
        elif ev["tipo"] == "error":
            raise ErrorDeDominio(ev["estado_http"], ev.get("mensaje"), code=ev["codigo"],
                                 params={**(ev.get("params") or {}), "pregunta_id": ev.get("pregunta_id"),
                                         "conversacion_id": ev.get("conversacion_id")})
    if final is None:
        from app.core.codigos_de_error import error
        raise error(500, "analitica_error_interno")
    return final
