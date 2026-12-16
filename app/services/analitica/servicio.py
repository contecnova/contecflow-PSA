"""Fachada del motor analítico (docs/MOTOR_ANALITICO.md §9). La usan la API y, desde F2/F4, Nexus, MCP,
informes y alertas: nadie llama a la API por HTTP ni a las piezas internas.

Contratos estables de F1 (F2 añade encima el flujo de lenguaje natural: `preguntar()`,
`preguntar_eventos()` para SSE, `explicar_cambio()`, conversaciones, historial, valorar y
ejemplos; ver «Contrato F2» al final):

- `consultar_metrica(db, usuario, clave, consulta, ...)`: ejecución gobernada de una
  métrica (compilada o calculada), enrutada (D1), con auditoría y recibo.
- `ejecutar_sql(db, usuario, sql, ...)`: SQL libre (D3), siempre por la política, enrutado,
  auditado (también cuando se rechaza) y con recibo.
- `estado_almacen` / `cargar_almacen`: panel de frescura y carga del almacén por empresa.

Respuesta común: `columnas`, `filas`, `truncado`, `motor` (motor, motivo, frescura,
en_directo), `sql`, `metrica` (clave, versión, uniones), `alcance`, `recibo` (id, firmado),
`pregunta_id`, `ms` y `avisos`.

Salida legible (30-11-2026, §18.7): por defecto (`presentar=True`) la respuesta pasa por la capa
única `salida/legible.presentar_respuesta`: `columnas` son las claves estables, `etiquetas` la
cabecera de negocio en el idioma de quien pregunta (con su unidad), `unidades`, `totales`, y las
filas sin ids (código · nombre o seudónimo, con el alcance y las columnas de quien pregunta) y con
los códigos traducidos. `presentar=False` SOLO para quien sigue calculando con la clave (el flujo
de preguntas, que presenta él mismo; «¿por qué ha cambiado?»; las series; las alertas; las
herramientas agregadas de Nexus): nunca para lo que ve una persona.
"""
from __future__ import annotations

import logging
import time
from typing import Optional

from sqlalchemy.orm import Session

from app.services.analitica.ajustes import empresa_valida, limites
from app.services.analitica.metricas.modelo import MetricQuery
from app.services.formato_regional import idioma_en_curso

logger = logging.getLogger("contecflow.analitica")


def _org_de(usuario, org_id: Optional[str]) -> str:
    """La empresa de trabajo: la del usuario; un superadmin debe indicarla."""
    if getattr(usuario, "is_superadmin", False) and org_id:
        return empresa_valida(org_id)
    return empresa_valida(getattr(usuario, "organization_id", None))


def _registrar_rechazo(db: Session, usuario, org: str, *, canal: str, pregunta: str, modo: str, sql: Optional[str],
                       motivo: str, metrica: Optional[dict], alcance: Optional[dict],
                       conversacion_id: Optional[str] = None, idioma: Optional[str] = None) -> None:
    """El rechazo de la política se audita y se CONFIRMA aunque la petición termine en error."""
    from app.services.analitica.gobierno.auditoria import registrar
    try:
        registrar(db, usuario, org, canal=canal, pregunta=pregunta, modo=modo, sql=sql, metrica=metrica,
                  alcance=alcance, estado="rechazada", motivo_rechazo=motivo, con_recibo=False,
                  conversacion_id=conversacion_id, idioma=idioma)
        db.commit()
    except Exception:  # noqa: BLE001  el rechazo se devuelve igual
        db.rollback()
        logger.warning("analitica: no se pudo auditar un rechazo", exc_info=True)


def _respuesta(fila, recibo, seguro, res, decision, alcance, metrica, avisos) -> dict:
    from app.services.analitica.motor.ejecutar import filas_json
    return {
        "pregunta_id": fila.id, "columnas": res.columnas, "filas": filas_json(res.filas), "truncado": res.truncado,
        "motor": decision.como_dict(), "sql": seguro.sql if seguro else None, "metrica": metrica,
        "alcance": alcance, "recibo": {"id": recibo.id, "firmado": bool(recibo.firma)} if recibo else None,
        "ms": res.ms, "coste_estimado": res.coste, "avisos": [*avisos, *res.avisos],
    }


def legible(db: Session, usuario, org: str, idioma: str, respuesta: dict, *, metrica=None, esquema=None,
            contexto=None, lim=None, base: Optional[str] = None) -> dict:
    """La respuesta por la capa legible única (§18.7), con el alcance y las columnas de `usuario`. Nunca lanza."""
    from app.services.analitica.salida import legible as capa
    try:
        from app.services.analitica.catalogo.repositorio import esquema_de
        from app.services.analitica.gobierno.alcance import alcance_de, capacidades
        from app.services.analitica.sql.politica import contexto_de
        esquema = esquema if esquema is not None else esquema_de(db, org)
        lim = lim if lim is not None else limites(db, org)
        if contexto is None:
            caps = capacidades(db, usuario)
            contexto = contexto_de(esquema, org, caps, alcance_de(db, usuario, caps), lim.filas_max)
        cat = capa.catalogo(db, org, idioma, esquema, [metrica] if metrica is not None else [])
        lector = capa.Lector(org=org, politica=contexto, limites=lim)
    except Exception:  # noqa: BLE001  sin catálogo ni política: se esconde lo técnico y se seudonimiza
        logger.warning("analitica: salida legible sin catálogo", exc_info=True)
        cat, lector = capa.Catalogo(idioma=idioma), None
    return capa.presentar_respuesta(db, lector, cat, respuesta,
                                    base=base or getattr(metrica, "entidad_base", None))


def consultar_metrica(db: Session, usuario, clave: str, consulta: MetricQuery, *, org_id: Optional[str] = None,
                      canal: str = "api", preferencia: str = "auto", frescura_max_min: Optional[int] = None,
                      pregunta: Optional[str] = None, idioma: Optional[str] = None,
                      conversacion_id: Optional[str] = None, presentar: bool = True) -> dict:
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.services.analitica.catalogo.repositorio import esquema_de
    from app.services.analitica.gobierno.alcance import alcance_de, capacidades
    from app.services.analitica.gobierno.auditoria import registrar
    from app.services.analitica.metricas import calculadas
    from app.services.analitica.metricas.compilador import compilar
    from app.services.analitica.metricas.gobierno import cargar_metrica, nombre_de_metrica
    from app.services.analitica.metricas.modelo import definicion_de_fila
    from app.services.analitica.motor import ejecutar as motor
    from app.services.analitica.motor.enrutador import Decision, enrutar
    from app.services.analitica.sql.politica import contexto_de
    from app.core.capacidades import nombre_de_capacidad
    from app.core.codigos_de_error import error

    org = _org_de(usuario, org_id)
    inicio = time.monotonic()
    caps = capacidades(db, usuario)
    m = cargar_metrica(db, org, clave)
    if m.estado == "retirada":
        raise error(409, "analitica_metrica_retirada", clave=nombre_de_metrica(m))
    if m.estado != "certificada" and "analitica.catalogo" not in caps:
        raise error(403, "analitica_metrica_no_certificada", clave=nombre_de_metrica(m))
    # F5: datos salariales o personales (p. ej. costes por persona) exigen además su capacidad.
    if getattr(m, "capacidad_requerida", None) and m.capacidad_requerida not in caps             and not getattr(usuario, "is_superadmin", False):
        raise error(403, "analitica_metrica_sin_capacidad", clave=nombre_de_metrica(m),
                    capacidad=nombre_de_capacidad(m.capacidad_requerida))
    lim = limites(db, org)
    alcance = alcance_de(db, usuario, caps)
    definicion = definicion_de_fila(m)
    texto_pregunta = pregunta or f"métrica {clave}"
    meta = {"clave": m.clave, "version": m.version, "estado": m.estado}
    avisos = [] if m.estado == "certificada" else ["métrica sin certificar (borrador): solo la ve el catálogo"]

    if m.tipo == "calculada":
        from datetime import datetime, timezone
        from app.services.analitica.sql.sesion import Resultado
        columnas, filas, extra = calculadas.ejecutar(db, org, m.handler, consulta, alcance, lim.filas_max,
                                                      idioma=idioma)
        decision = Decision(motor.dialecto_principal(db), "calculada", datetime.now(timezone.utc))
        res = Resultado(columnas, filas, False, int((time.monotonic() - inicio) * 1000), decision.motor)
        fila, recibo = registrar(db, usuario, org, canal=canal, pregunta=texto_pregunta, modo="calculada",
                                 plan=consulta.model_dump(), metrica=meta, decision=decision.como_dict(),
                                 alcance=alcance.como_dict(), columnas=columnas, filas=filas,
                                 estado="ok" if filas else "vacio", ms=res.ms, idioma=idioma,
                                 conversacion_id=conversacion_id)
        # Punto 41 (09-12-2026, caso 3 de RENDIMIENTO): la respuesta se monta ANTES de confirmar; después, cada
        # objeto caducado (pregunta, recibo, métrica) se releía con una consulta (y en PostgreSQL, una transacción
        # nueva con su contexto de empresa). El rastro de auditoría se confirma igual.
        r = _respuesta(fila, recibo, None, res, decision, alcance.como_dict(), {**meta, **extra}, avisos)
        r = legible(db, usuario, org, idioma, r, metrica=m, lim=lim) if presentar else r
        db.commit()
        return r

    esquema = esquema_de(db, org)
    contexto = contexto_de(esquema, org, caps, alcance, lim.filas_max)
    # 30-11-2026: las dimensiones que son ids se devuelven por su código y nombre, los que quien pregunta ve.
    visibles = contexto.visibles()
    previo = compilar(definicion, consulta, esquema, dialecto="postgres", filas_max=lim.filas_max, visibles=visibles)
    meta["uniones"] = previo.uniones
    decision = enrutar(db, org, previo.entidades, previo.ventana, frescura_max_min=frescura_max_min,
                       preferencia=preferencia, filas_entidades=esquema.filas_entidades)

    def fuente(dialecto: str):
        return compilar(definicion, consulta, esquema, dialecto=dialecto, filas_max=lim.filas_max,
                        visibles=visibles).sql, dialecto

    try:
        seguro, res, decision = motor.ejecutar(db, org, fuente, contexto, decision, lim)
    except Exception as exc:
        motivo = motor.error_de_rechazo(exc)
        if motivo:
            _registrar_rechazo(db, usuario, org, canal=canal, pregunta=texto_pregunta, modo="metric",
                               sql=previo.sql, motivo=motivo, metrica=meta, alcance=alcance.como_dict(),
                               conversacion_id=conversacion_id, idioma=idioma)
        raise
    fila, recibo = registrar(db, usuario, org, canal=canal, pregunta=texto_pregunta, modo="metric",
                             plan=consulta.model_dump(), sql=seguro.sql, metrica=meta, decision=decision.como_dict(),
                             alcance=alcance.como_dict(), columnas=res.columnas, filas=res.filas,
                             estado="ok" if res.filas else "vacio", ms=int((time.monotonic() - inicio) * 1000),
                             idioma=idioma, conversacion_id=conversacion_id)
    # Punto 41: la respuesta antes de confirmar (ver la rama de las calculadas).
    r = _respuesta(fila, recibo, seguro, res, decision, alcance.como_dict(), meta, avisos)
    r = legible(db, usuario, org, idioma, r, metrica=m, esquema=esquema, contexto=contexto, lim=lim) \
        if presentar else r
    db.commit()
    return r


def ejecutar_sql(db: Session, usuario, sql: str, *, org_id: Optional[str] = None, canal: str = "api",
                 pregunta: Optional[str] = None, preferencia: str = "auto", frescura_max_min: Optional[int] = None,
                 idioma: Optional[str] = None, conversacion_id: Optional[str] = None, presentar: bool = True) -> dict:
    """SQL libre (D3): solo si la empresa lo permite; SIEMPRE por la política (lectura en dialecto PostgreSQL)."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.core.codigos_de_error import error
    from app.services.analitica.catalogo.repositorio import esquema_de
    from app.services.analitica.gobierno.alcance import alcance_de, capacidades
    from app.services.analitica.gobierno.auditoria import registrar
    from app.services.analitica.motor import ejecutar as motor
    from app.services.analitica.motor.enrutador import enrutar
    from app.services.analitica.sql.politica import aplicar, contexto_de

    org = _org_de(usuario, org_id)
    inicio = time.monotonic()
    lim = limites(db, org)
    caps = capacidades(db, usuario)
    alcance = alcance_de(db, usuario, caps)
    texto_pregunta = pregunta or "SQL libre"
    if not lim.sql_libre:
        _registrar_rechazo(db, usuario, org, canal=canal, pregunta=texto_pregunta, modo="sql", sql=sql,
                           motivo="analitica_sql_libre_desactivado", metrica=None, alcance=alcance.como_dict(),
                           conversacion_id=conversacion_id, idioma=idioma)
        raise error(403, "analitica_sql_libre_desactivado")
    esquema = esquema_de(db, org)
    contexto = contexto_de(esquema, org, caps, alcance, lim.filas_max)
    try:
        previo = aplicar(sql, contexto, lectura="postgres", escritura="postgres")
        decision = enrutar(db, org, previo.entidades, None, frescura_max_min=frescura_max_min, preferencia=preferencia)
        seguro, res, decision = motor.ejecutar(db, org, lambda _d: (sql, "postgres"), contexto, decision, lim)
    except Exception as exc:
        motivo = motor.error_de_rechazo(exc)
        if motivo:
            _registrar_rechazo(db, usuario, org, canal=canal, pregunta=texto_pregunta, modo="sql", sql=sql,
                               motivo=motivo, metrica=None, alcance=alcance.como_dict(),
                               conversacion_id=conversacion_id, idioma=idioma)
        raise
    fila, recibo = registrar(db, usuario, org, canal=canal, pregunta=texto_pregunta, modo="sql", sql=seguro.sql,
                             decision=decision.como_dict(), alcance=alcance.como_dict(), columnas=res.columnas,
                             filas=res.filas, estado="ok" if res.filas else "vacio",
                             ms=int((time.monotonic() - inicio) * 1000), idioma=idioma,
                             conversacion_id=conversacion_id)
    db.commit()
    r = _respuesta(fila, recibo, seguro, res, decision, alcance.como_dict(), None, [])
    return legible(db, usuario, org, idioma, r, esquema=esquema, contexto=contexto, lim=lim) if presentar else r


def estado_almacen(db: Session, usuario, org_id: Optional[str] = None) -> dict:
    from app.services.analitica.motor import almacen
    from app.services.analitica.sql.sesion import estado_del_rol
    org = _org_de(usuario, org_id)
    return {**almacen.estado_empresa(db, org), "rol_solo_lectura": estado_del_rol(db)}


def cargar_almacen(db: Session, usuario, completa: bool = False, org_id: Optional[str] = None) -> dict:
    """Pide una carga del almacén de la empresa en segundo plano (en línea si no hay cola)."""
    from app.core.segundo_plano import encolar
    from app.services.analitica.motor.almacen import cargar_empresa
    from app.services.audit import audit_log
    org = _org_de(usuario, org_id)
    audit_log(db, usuario, "UPDATE", "analitica_almacen", org, org, metadata={"evento": "analitica.almacen.cargar",
                                                                               "completa": completa})
    db.commit()
    resultado = encolar(cargar_empresa, org_id=org, completa=completa, _organizacion=org)
    return resultado if isinstance(resultado, dict) else {"status": "en_cola"}


def recibo(db: Session, usuario, recibo_id: str, *, verificar: bool = False, org_id: Optional[str] = None) -> dict:
    """Un recibo: de quien preguntó o, con `analitica.auditar`, de cualquiera de la empresa."""
    from app.core.codigos_de_error import error
    from app.models.analitica import AnaliticaPregunta, AnaliticaRecibo
    from app.services.analitica.ajustes import cargar
    from app.services.analitica.gobierno.alcance import capacidades
    from app.services.analitica.salida import recibos
    org = _org_de(usuario, org_id)
    r = db.query(AnaliticaRecibo).filter(AnaliticaRecibo.organization_id == org, AnaliticaRecibo.id == recibo_id).first()
    if r is None:
        raise error(404, "analitica_recibo_no_encontrado")
    p = db.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == org,
                                           AnaliticaPregunta.id == r.pregunta_id).first()
    propio = p is not None and p.user_id == usuario.id
    if not propio and "analitica.auditar" not in capacidades(db, usuario) \
            and not getattr(usuario, "is_superadmin", False):
        raise error(404, "analitica_recibo_no_encontrado")   # 404 y no 403: no se confirma que exista
    payload = cargar(r.payload, {})
    salida = {"id": r.id, "pregunta_id": r.pregunta_id, "recibo": payload, "firma": r.firma, "kid": r.kid,
              "formato": r.formato}
    if verificar:
        salida["verificacion"] = recibos.verificar_con_despliegue(payload, r.firma, r.kid)
    return salida


# ── Contrato F2: pregunta en lenguaje natural (docs/MOTOR_ANALITICO.md §11) ──

def preguntar(db: Session, usuario, pregunta: str, *, org_id: Optional[str] = None, conversacion_id: Optional[str] = None,
              aclaraciones: Optional[list] = None, canal: str = "pantalla", idioma: Optional[str] = None,
              preferencia: str = "auto", frescura_max_min: Optional[int] = None,
              sin_aclarar: bool = False) -> dict:
    """Pregunta → (aclaración) → métrica certificada o SQL validado → verificación → respuesta.

    Devuelve el evento final (`tipo` = `respuesta` o `aclaracion`); un error sube como
    `ErrorDeDominio` con su código. Lo usan la API (`POST /analitica/preguntar`) y, en F4,
    Nexus (`canal="nexus"`) y MCP (`canal="mcp"`).
    """
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.services.analitica.pregunta import flujo
    return flujo.preguntar(db, usuario, _org_de(usuario, org_id), pregunta, conversacion_id=conversacion_id,
                           aclaraciones=aclaraciones, canal=canal, idioma=idioma, preferencia=preferencia,
                           frescura_max_min=frescura_max_min, sin_aclarar=sin_aclarar)


def preguntar_eventos(db: Session, usuario, pregunta: str, *, org_id: Optional[str] = None, **kw):
    """El mismo flujo como generador de eventos (`fase`, `aclaracion`, `respuesta`, `error`) para SSE."""
    from app.services.analitica.pregunta import flujo
    return flujo.eventos(db, usuario, _org_de(usuario, org_id), pregunta, **kw)


def explicar_cambio(db: Session, usuario, clave: str, periodo_a: dict, periodo_b: dict, *,
                    dimension: Optional[str] = None, org_id: Optional[str] = None, canal: str = "api",
                    idioma: Optional[str] = None, preferencia: str = "auto") -> dict:
    """«¿Por qué ha cambiado?»: la métrica en dos periodos y el aporte de cada valor de la dimensión."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.services.analitica.explicar import cambio
    return cambio.explicar(db, usuario, clave, periodo_a, periodo_b, dimension=dimension, org_id=org_id,
                           canal=canal, idioma=idioma, preferencia=preferencia)


def conversaciones(db: Session, usuario, *, org_id: Optional[str] = None, page: int = 1, page_size: int = 30) -> dict:
    from app.services.analitica.pregunta import conversaciones as conv
    return conv.listar(db, usuario, _org_de(usuario, org_id), page, page_size)


def conversacion(db: Session, usuario, conversacion_id: str, *, org_id: Optional[str] = None) -> dict:
    from app.services.analitica.pregunta import conversaciones as conv
    return conv.ver(db, usuario, _org_de(usuario, org_id), conversacion_id)


def crear_conversacion(db: Session, usuario, *, titulo: str = "", canal: str = "pantalla", idioma: Optional[str] = None,
                       org_id: Optional[str] = None) -> dict:
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.services.analitica.pregunta import conversaciones as conv
    c = conv.crear(db, usuario, _org_de(usuario, org_id), titulo=titulo, canal=canal, idioma=idioma)
    db.commit()
    return conv.serializar(c, [])


def borrar_conversacion(db: Session, usuario, conversacion_id: str, *, org_id: Optional[str] = None) -> None:
    from app.services.analitica.pregunta import conversaciones as conv
    conv.borrar(db, usuario, _org_de(usuario, org_id), conversacion_id)


def historial(db: Session, usuario, *, org_id: Optional[str] = None, page: int = 1, page_size: int = 30) -> dict:
    from app.services.analitica.pregunta import conversaciones as conv
    return conv.historial(db, usuario, _org_de(usuario, org_id), page, page_size)


def valorar(db: Session, usuario, pregunta_id: str, valor: int, comentario: Optional[str] = None, *,
            org_id: Optional[str] = None) -> dict:
    from app.services.analitica.gobierno.alcance import capacidades
    from app.services.analitica.mejora import valoraciones
    return valoraciones.valorar(db, usuario, _org_de(usuario, org_id), pregunta_id, valor, comentario,
                                capacidades(db, usuario))


def guardar_ejemplo(db: Session, usuario, pregunta_id: str, *, tipo: str = "validada", plan: Optional[dict] = None,
                    sql: Optional[str] = None, org_id: Optional[str] = None) -> dict:
    from app.services.analitica.mejora import ejemplos
    return ejemplos.guardar_desde_pregunta(db, usuario, _org_de(usuario, org_id), pregunta_id, tipo=tipo, plan=plan,
                                           sql=sql)


def listar_ejemplos(db: Session, usuario, *, activa: Optional[bool] = None, tipo: Optional[str] = None,
                    origen: Optional[str] = None, texto: Optional[str] = None, page: int = 1, page_size: int = 30,
                    org_id: Optional[str] = None) -> dict:
    from app.services.analitica.mejora import ejemplos
    return ejemplos.listar(db, _org_de(usuario, org_id), activa=activa, tipo=tipo, origen=origen, texto=texto,
                           page=page, page_size=page_size)


def activar_ejemplo(db: Session, usuario, ejemplo_id: str, activa: bool, *, org_id: Optional[str] = None) -> dict:
    from app.services.analitica.mejora import ejemplos
    return ejemplos.activar(db, usuario, _org_de(usuario, org_id), ejemplo_id, activa)


# ── F4: proyección y anomalías unificadas (docs/MOTOR_ANALITICO.md §13.4) ──

def _serie_de_metrica(db: Session, usuario, clave: str, consulta: MetricQuery, *, org_id, canal, idioma,
                      pregunta) -> tuple[dict, list[str], list[float]]:
    """La serie temporal de una métrica por el camino gobernado (auditada y con recibo)."""
    if consulta.time is None or not consulta.time.granularity:
        from app.services.analitica.metricas.modelo import TimeWindow
        ventana = consulta.time or TimeWindow()
        consulta = consulta.model_copy(update={"time": ventana.model_copy(update={"granularity": "month"})})
    r = consultar_metrica(db, usuario, clave, consulta.model_copy(update={"dimensions": [], "limit": 0}),
                          org_id=org_id, canal=canal, idioma=idioma, pregunta=pregunta, presentar=False)
    filas = sorted((f for f in r["filas"] if f), key=lambda f: str(f[0]))
    return r, [str(f[0]) for f in filas], [float(f[-1] or 0) for f in filas]


def proyectar(db: Session, usuario, clave: str, consulta: MetricQuery, *, horizonte: int = 6, metodo: str = "holt",
              org_id: Optional[str] = None, canal: str = "api", idioma: Optional[str] = None) -> dict:
    """Previsión de una métrica (serie por mes si no se pide grano) con el cálculo único del motor."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.services.analitica.explicar import proyeccion
    r, etiquetas, valores = _serie_de_metrica(db, usuario, clave, consulta, org_id=org_id, canal=canal,
                                              idioma=idioma, pregunta=f"proyectar {clave}")
    freq = {"day": "D", "week": "W", "month": "M", "quarter": "Q", "year": "Y"}.get(
        (consulta.time.granularity if consulta.time else None) or "month", "M")
    return {"metrica": r["metrica"], "motor": r["motor"], "recibo": r["recibo"], "pregunta_id": r["pregunta_id"],
            "periodos": etiquetas, **proyeccion.proyectar_serie(valores, horizonte, metodo, fechas=etiquetas,
                                                                 freq=freq, suelo=None)}


def anomalias(db: Session, usuario, clave: str, consulta: MetricQuery, *, metodo: str = "auto", umbral: float = 2.5,
              org_id: Optional[str] = None, canal: str = "api", idioma: Optional[str] = None) -> dict:
    """Anomalías de la serie de una métrica con el cálculo único del motor; cada una dice su periodo."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.services.analitica.explicar import anomalias as calculo
    r, etiquetas, valores = _serie_de_metrica(db, usuario, clave, consulta, org_id=org_id, canal=canal,
                                              idioma=idioma, pregunta=f"anomalias {clave}")
    salida = calculo.detectar(valores, metodo=metodo, umbral=umbral)
    for d in salida["detalle"]:
        d["periodo"] = etiquetas[d["indice"]]
    return {"metrica": r["metrica"], "motor": r["motor"], "recibo": r["recibo"], "pregunta_id": r["pregunta_id"],
            "periodos": etiquetas, **salida}
