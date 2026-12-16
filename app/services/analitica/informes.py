"""Generador ÚNICO de informes sobre el catálogo del motor (24-11-2026, cierre de F5; docs/MOTOR_ANALITICO.md §15.1).

Antes había cuatro constructores de informes: el de entidades (`report_builder_service`, filas de
~20 tablas con columnas sueltas), los presets de `bi_report_builder_v2_service` (que llamaban al
anterior con argumentos que no existían: siempre salían vacíos y «degradados»), los 3 presets de
`bi_intelligence_service` y el catálogo de informes de facturación (`report_catalog_service`, con sus
propios `run_*_report`). Cada uno con sus cifras. Ahora hay uno:

- Un **informe** es una lista de **bloques**; cada bloque es una métrica del catálogo único de la
  empresa (`analitica_metricas`) con su consulta (dimensiones, periodo relativo, grano, límite).
- Se ejecuta SIEMPRE por el camino gobernado (`servicio.consultar_metrica`): alcance de quien
  pide (o de la identidad de sistema en los envíos programados), certificación, capacidad de la
  métrica, sensibilidad de columnas, auditoría (`analitica_preguntas`, canal `informe`) y recibo.
  Así la cifra de un informe es la misma que en BI, Nexus, alertas y teselas.
- **Informes de sistema**: `app/data/analitica/informes.yaml` (los presets de antes con su clave de
  siempre; los repetidos, como `alias`).
- **Informes guardados**: filas de `report_definitions` (la tabla que ya usaba el catálogo de
  facturación) con `clave` y `definicion` (JSON de bloques). Una fila con `is_system` y la `clave`
  de un informe de sistema es la personalización de la empresa (antes
  `bi.report_builder_v2.custom_presets`). La migración 221 trajo aquí las plantillas por persona del
  constructor de entidades, las plantillas y diseños de `bi_report_builder_v2` y las definiciones
  antiguas del catálogo de facturación (con su forma original en `definicion.origen`).

Capacidades: ver y ejecutar con `analitica.metricas` (+ `informes.usar`); guardar y borrar con
`informes.gestionar`; exportar con `exportar.usar` (`exportar.informe` en la auditoría).
"""
from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from functools import lru_cache
from typing import Any, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session
from app.services.formato_regional import IDIOMA_DE_RESPALDO, idioma_en_curso

logger = logging.getLogger("contecflow.analitica.informes")

#: Canal de las ejecuciones de informes en `analitica_preguntas`.
CANAL = "informe"
PERIODOS = ("sin_periodo", "mes_en_curso", "ultimos_3_meses", "ultimos_12_meses", "proximas_12_semanas")
GRANOS = ("day", "week", "month", "quarter", "year")
CATEGORIAS = ("direccion", "finanzas", "comercial", "entrega", "operaciones", "recursos", "personas",
              "service_desk", "panel", "otros")
#: Tope de bloques por informe (cada bloque es una consulta auditada).
MAX_BLOQUES = 12
#: `data_source` con el que se guardan los informes del generador en `report_definitions`.
FUENTE = "analitica"


# ── Informes de sistema ──────────────────────────────────────────────────────

@lru_cache(maxsize=None)
def _semilla() -> dict:
    import yaml
    from app.services.analitica.catalogo.fichas import DIR_SEMILLA
    with open(DIR_SEMILLA / "informes.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def informes_de_sistema() -> list[dict]:
    return list(_semilla().get("informes") or [])


@lru_cache(maxsize=None)
def _alias() -> dict[str, str]:
    salida: dict[str, str] = {}
    for inf in informes_de_sistema():
        salida[inf["clave"]] = inf["clave"]
        for a in inf.get("alias") or []:
            salida[a] = inf["clave"]
    return salida


def clave_canonica(clave: str) -> str:
    """La clave del informe de sistema de un id de preset antiguo (o la misma si no es alias)."""
    return _alias().get(str(clave or ""), str(clave or ""))


def _de_sistema(clave: str) -> Optional[dict]:
    clave = clave_canonica(clave)
    return next((dict(i) for i in informes_de_sistema() if i["clave"] == clave), None)


# ── Ficha ────────────────────────────────────────────────────────────────────

def _texto(valor: Any, idioma: str) -> str:
    if isinstance(valor, dict):
        return valor.get(idioma) or valor.get(IDIOMA_DE_RESPALDO) or next(iter(valor.values()), "") or ""
    return str(valor or "")


def _ficha_de_sistema(inf: dict, idioma: str, personalizada: Optional[Any] = None) -> dict:
    ficha = {"id": None, "clave": inf["clave"], "alias": list(inf.get("alias") or []),
             "nombre": _texto(inf.get("nombre"), idioma), "nombre_i18n": dict(inf.get("nombre") or {}),
             "descripcion": _texto(inf.get("descripcion"), idioma), "categoria": inf.get("categoria") or "otros",
             "grafico": inf.get("grafico") or "table", "bloques": list(inf.get("bloques") or []),
             "origen": "sistema", "is_public": True, "editable": False, "revisar": False}
    if personalizada is not None:
        d = _definicion(personalizada)
        ficha.update({"id": personalizada.id, "origen": "empresa",
                      "nombre": personalizada.name or ficha["nombre"],
                      "descripcion": personalizada.description or ficha["descripcion"],
                      "grafico": personalizada.chart_type or ficha["grafico"],
                      "bloques": d.get("bloques") or ficha["bloques"]})
    return ficha


def _definicion(fila) -> dict:
    try:
        d = json.loads(getattr(fila, "definicion", None) or "{}")
        return d if isinstance(d, dict) else {}
    except (TypeError, ValueError):
        return {}


def _ficha_de_fila(fila, usuario) -> dict:
    d = _definicion(fila)
    return {"id": fila.id, "clave": fila.clave or fila.id, "alias": [], "nombre": fila.name,
            "nombre_i18n": {}, "descripcion": fila.description or "", "categoria": fila.category or "otros",
            "grafico": fila.chart_type or "table", "bloques": list(d.get("bloques") or []),
            "diseno": d.get("diseno"), "origen": "propio" if fila.created_by == getattr(usuario, "id", None)
            else "compartido", "is_public": bool(fila.is_public),
            "editable": fila.created_by == getattr(usuario, "id", None), "revisar": bool(d.get("revisar")),
            "creado_por": fila.created_by,
            "created_at": fila.created_at.isoformat() if getattr(fila, "created_at", None) else None}


def _org(usuario, org_id: Optional[str] = None) -> str:
    from app.services.analitica.servicio import _org_de
    return _org_de(usuario, org_id)


def _filas(db: Session, org: str):
    from app.models.billing_reports import ReportDefinition
    return db.query(ReportDefinition).filter(ReportDefinition.organization_id == org,
                                             ReportDefinition.data_source == FUENTE)


def listar(db: Session, usuario, *, idioma: Optional[str] = None, org_id: Optional[str] = None) -> list[dict]:
    """Los informes que ve `usuario`: los de sistema (con la personalización de la empresa) y los
    guardados propios o públicos de su empresa."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    org = _org(usuario, org_id)
    filas = _filas(db, org).all()
    personalizadas = {f.clave: f for f in filas if f.is_system and f.clave}
    salida = [_ficha_de_sistema(i, idioma, personalizadas.get(i["clave"])) for i in informes_de_sistema()]
    for f in filas:
        if f.is_system:
            continue
        if f.is_public or f.created_by == getattr(usuario, "id", None):
            salida.append(_ficha_de_fila(f, usuario))
    return salida


def obtener(db: Session, usuario, clave: str, *, idioma: Optional[str] = None, org_id: Optional[str] = None) -> dict:
    """Un informe por clave de sistema (o alias antiguo) o por id de informe guardado."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.core.codigos_de_error import error
    org = _org(usuario, org_id)
    sistema = _de_sistema(clave)
    if sistema is not None:
        personalizada = _filas(db, org).filter_by(is_system=True, clave=sistema["clave"]).first()
        return _ficha_de_sistema(sistema, idioma, personalizada)
    from app.models.billing_reports import ReportDefinition
    fila = _filas(db, org).filter(or_(ReportDefinition.id == clave, ReportDefinition.clave == clave)).first()
    if fila is None or not (fila.is_public or fila.created_by == getattr(usuario, "id", None)
                            or getattr(usuario, "es_sistema", False)):
        raise error(404, "informe_no_encontrado", clave=clave)
    return _ficha_de_fila(fila, usuario)


# ── Validación y guardado ────────────────────────────────────────────────────

def _limite_de(b: dict, i: int) -> int:
    from app.core.codigos_de_error import error
    try:
        return max(0, int(b.get("limite") or 0))
    except (TypeError, ValueError):
        raise error(422, "informe_bloque_no_valido", bloque=i, campo="limite")


def _validar_bloque(db: Session, org: str, i: int, b: Any) -> dict:
    """El bloque `i` limpio (o 422/409 con el bloque y el motivo)."""
    from app.core.codigos_de_error import error
    from app.services.analitica.ajustes import cargar
    from app.services.analitica.metricas.gobierno import cargar_metrica, nombre_de_metrica
    if not isinstance(b, dict) or not b.get("metrica"):
        raise error(422, "informe_bloque_no_valido", bloque=i, campo="metrica")
    m = cargar_metrica(db, org, str(b["metrica"]))
    if m.estado == "retirada":
        raise error(409, "analitica_metrica_retirada", clave=nombre_de_metrica(m))
    dims = [str(d) for d in (b.get("dimensiones") or [])][:10]
    validas = set(cargar(m.dimensiones, []) or [])
    fuera = [d for d in dims if d not in validas]
    if fuera:
        raise error(422, "analitica_dimension_no_valida", dimension=fuera[0], clave=m.clave)
    periodo = b.get("periodo") or "sin_periodo"
    if periodo not in PERIODOS:
        raise error(422, "informe_bloque_no_valido", bloque=i, campo="periodo")
    grano = b.get("grano") or None
    if grano is not None and grano not in GRANOS:
        raise error(422, "informe_bloque_no_valido", bloque=i, campo="grano")
    limpio = {"metrica": m.clave, "dimensiones": dims, "periodo": periodo, "limite": _limite_de(b, i)}
    if grano:
        limpio["grano"] = grano
    if b.get("filtros"):
        limpio["filtros"] = list(b["filtros"])[:20]
    return limpio


def validar_bloques(db: Session, org: str, bloques: list) -> list[dict]:
    """Bloques limpios: métrica del catálogo de la empresa (no retirada), dimensiones de la métrica,
    periodo y grano conocidos. Un error dice qué bloque y por qué (422)."""
    from app.core.codigos_de_error import error
    if not isinstance(bloques, list) or not bloques:
        raise error(422, "informe_sin_bloques")
    if len(bloques) > MAX_BLOQUES:
        raise error(422, "informe_demasiados_bloques", maximo=MAX_BLOQUES)
    return [_validar_bloque(db, org, i, b) for i, b in enumerate(bloques, start=1)]


def _fila_a_guardar(db: Session, usuario, org: str, informe_id: Optional[str], sistema: Optional[dict],
                    nombre: str):
    """(fila, valores anteriores o None): la del informe guardado, la personalización de un informe de sistema
    (o una nueva) o un informe nuevo."""
    from app.core.codigos_de_error import error
    from app.models.billing_reports import ReportDefinition
    if informe_id:
        fila = _filas(db, org).filter(ReportDefinition.id == informe_id).first()
        if fila is None or (fila.created_by != getattr(usuario, "id", None) and not fila.is_system):
            raise error(404, "informe_no_encontrado", clave=informe_id)
        return fila, {"nombre": fila.name, "definicion": _definicion(fila)}
    if sistema is not None:
        fila = _filas(db, org).filter_by(is_system=True, clave=sistema["clave"]).first() or ReportDefinition(
            organization_id=org, data_source=FUENTE, is_system=True, is_public=True, clave=sistema["clave"],
            created_by=getattr(usuario, "id", None))
        anterior = {"nombre": fila.name, "definicion": _definicion(fila)} if fila.id else None
        db.add(fila)
        return fila, anterior
    if not nombre:
        raise error(422, "informe_bloque_no_valido", bloque=0, campo="nombre")
    fila = ReportDefinition(organization_id=org, data_source=FUENTE, is_system=False,
                            created_by=getattr(usuario, "id", None))
    db.add(fila)
    return fila, None


def guardar(db: Session, usuario, datos: dict, *, informe_id: Optional[str] = None,
            org_id: Optional[str] = None) -> dict:
    """Crea o cambia un informe guardado. Con `clave` de un informe de sistema, guarda la
    personalización de la empresa (nombre, gráfico y bloques). Audita el cambio."""
    from app.core.codigos_de_error import error
    from app.services.audit import audit_log
    org = _org(usuario, org_id)
    bloques = validar_bloques(db, org, datos.get("bloques"))
    nombre = str(datos.get("nombre") or "").strip()[:255]
    categoria = datos.get("categoria") or "otros"
    if categoria not in CATEGORIAS:
        raise error(422, "informe_bloque_no_valido", bloque=0, campo="categoria")
    sistema = _de_sistema(datos.get("clave") or "") if datos.get("clave") else None
    fila, anterior = _fila_a_guardar(db, usuario, org, informe_id, sistema, nombre)
    previa = _definicion(fila)
    fila.name = nombre or fila.name or (sistema and _texto(sistema.get("nombre"), idioma_en_curso())) or "Informe"
    fila.description = (str(datos.get("descripcion") or "")[:500]) or fila.description
    fila.category = categoria
    fila.chart_type = (str(datos.get("grafico") or "") or fila.chart_type or "table")[:30]
    if not fila.is_system:
        fila.is_public = bool(datos.get("is_public", fila.is_public or False))
    nueva = {"bloques": bloques}
    for conservar in ("diseno", "origen"):
        if previa.get(conservar) is not None:
            nueva[conservar] = previa[conservar]
    fila.definicion = json.dumps(nueva, ensure_ascii=False)
    db.flush()
    if not fila.clave:
        fila.clave = fila.id
    audit_log(db, usuario, "UPDATE" if anterior else "CREATE", "informes", fila.id, fila.name,
              old_values=anterior, new_values={"nombre": fila.name, "definicion": nueva},
              metadata={"evento": "informe.guardar", "clave": fila.clave, "sistema": bool(fila.is_system)})
    db.commit()
    return _ficha_de_sistema(sistema, "es", fila) if sistema is not None else _ficha_de_fila(fila, usuario)


def borrar(db: Session, usuario, informe_id: str, *, org_id: Optional[str] = None) -> None:
    """Borra un informe guardado propio o la personalización de un informe de sistema (vuelve al de serie)."""
    from app.core.codigos_de_error import error
    from app.models.billing_reports import ReportDefinition
    from app.services.audit import audit_log
    org = _org(usuario, org_id)
    fila = _filas(db, org).filter(ReportDefinition.id == informe_id).first()
    if fila is None or (not fila.is_system and fila.created_by != getattr(usuario, "id", None)):
        raise error(404, "informe_no_encontrado", clave=informe_id)
    audit_log(db, usuario, "DELETE", "informes", fila.id, fila.name,
              old_values={"nombre": fila.name, "definicion": _definicion(fila)},
              metadata={"evento": "informe.borrar", "clave": fila.clave, "sistema": bool(fila.is_system)})
    db.delete(fila)
    db.commit()


# ── Ejecución ────────────────────────────────────────────────────────────────

def ventana(periodo: str, hoy: Optional[date] = None) -> tuple[Optional[str], Optional[str]]:
    """(inicio, fin) ISO inclusivos del periodo relativo, o (None, None) sin periodo."""
    from app.core import timeutil
    hoy = hoy or timeutil.today()  # zona de la peticion, no la del servidor
    if periodo == "mes_en_curso":
        return hoy.replace(day=1).isoformat(), hoy.isoformat()
    if periodo == "ultimos_3_meses":
        return (hoy - timedelta(days=90)).isoformat(), hoy.isoformat()
    if periodo == "ultimos_12_meses":
        return (hoy - timedelta(days=365)).isoformat(), hoy.isoformat()
    if periodo == "proximas_12_semanas":
        return hoy.isoformat(), (hoy + timedelta(weeks=12)).isoformat()
    return None, None


def consulta_del_bloque(bloque: dict, hoy: Optional[date] = None):
    """`MetricQuery` del bloque (la misma traducción que usa Nexus: `tool_execution.analitica._consulta`)."""
    from app.services.ai_chat.tool_execution.analitica import _consulta
    desde, hasta = ventana(bloque.get("periodo") or "sin_periodo", hoy)
    return _consulta({"clave": bloque["metrica"], "dimensiones": bloque.get("dimensiones") or [],
                      "filtros": bloque.get("filtros") or [], "desde": desde, "hasta": hasta,
                      "granularidad": bloque.get("grano"), "limite": bloque.get("limite") or 0})


def _codigo(exc: Exception) -> dict:
    codigo = getattr(exc, "code", None) or getattr(exc, "codigo", None)
    params = getattr(exc, "params", None) or {}
    if not codigo:
        detalle = getattr(exc, "detail", None)
        if isinstance(detalle, dict):
            codigo, params = detalle.get("code"), detalle.get("params") or {}
    return {"code": codigo or "informe_bloque_fallido", "params": params}


def ejecutar(db: Session, usuario, clave: str, *, idioma: Optional[str] = None, org_id: Optional[str] = None,
             canal: Optional[str] = None, hoy: Optional[date] = None) -> dict:
    """Ejecuta cada bloque por el camino gobernado. Un bloque que el motor no sirve (sin certificar,
    sin capacidad…) vuelve con su `error` y el informe sigue con los demás."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.services.analitica import servicio
    from app.services.analitica.catalogo.fichas import etiquetas_i18n
    informe = obtener(db, usuario, clave, idioma=idioma, org_id=org_id)
    canal = canal or getattr(usuario, "canal", None) or CANAL
    bloques = []
    for b in informe["bloques"]:
        etiqueta = _texto(etiquetas_i18n(b["metrica"]), idioma) or b["metrica"]
        try:
            r = servicio.consultar_metrica(db, usuario, b["metrica"], consulta_del_bloque(b, hoy),
                                           org_id=org_id, canal=canal, idioma=idioma,
                                           pregunta=f"informe {informe['clave']}: {b['metrica']}")
            # §18.7: `r` ya viene por la capa legible (sin ids; `etiquetas` = cabecera de negocio con su unidad).
            bloques.append({"metrica": b["metrica"], "etiqueta": etiqueta, "columnas": r["columnas"],
                            "etiquetas": r.get("etiquetas") or {}, "unidades": r.get("unidades") or {},
                            "totales": r.get("totales") or {},
                            "filas": r["filas"], "truncado": r["truncado"], "motor": r["motor"],
                            "version": (r.get("metrica") or {}).get("version"), "recibo": r["recibo"],
                            "pregunta_id": r["pregunta_id"], "avisos": r.get("avisos") or [], "error": None})
        except Exception as exc:  # noqa: BLE001  un bloque no tumba el informe
            try:
                db.rollback()
            except Exception:  # noqa: BLE001
                logger.debug("ejecutar: excepcion ignorada", exc_info=True)
            logger.info("informe %s: bloque %s no servido", informe["clave"], b["metrica"], exc_info=True)
            bloques.append({"metrica": b["metrica"], "etiqueta": etiqueta, "columnas": [], "etiquetas": {},
                            "unidades": {}, "totales": {}, "filas": [],
                            "truncado": False, "motor": None, "version": None, "recibo": None,
                            "pregunta_id": None, "avisos": [], "error": _codigo(exc)})
    return {"informe": informe, "bloques": bloques}


def tabla(resultado: dict, idioma: Optional[str] = None) -> tuple[list[str], list[list]]:
    """El informe como UNA tabla (exportar y adjuntos): con un bloque, sus columnas; con varios,
    «Métrica» delante y las columnas del bloque más ancho (las calculadas son `etiqueta`/`valor`).
    §18.7: la cabecera es la de negocio (`etiquetas` de la capa legible, en el idioma de quien exporta)."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.services.analitica.salida.legible import cabecera as cabecera_de, t
    bloques = [b for b in resultado.get("bloques") or [] if not b.get("error")]
    if not bloques:
        return [], []
    if len(bloques) == 1:
        return cabecera_de(bloques[0], idioma), [list(f) for f in bloques[0]["filas"]]
    ancho = max(bloques, key=lambda b: len(b["columnas"]))
    cabecera = [t(idioma, "col_metrica"), *cabecera_de(ancho, idioma)]
    filas = []
    for b in bloques:
        for f in b["filas"]:
            fila = [b["etiqueta"], *f]
            filas.append(fila + [None] * (len(cabecera) - len(fila)))
    return cabecera, filas


def exportar_informe(db: Session, usuario, clave: str, formato: str, *, idioma: Optional[str] = None,
                     org_id: Optional[str] = None):
    """El informe como fichero (CSV, XLSX o PDF) por el exportador único, auditado (`exportar.informe`)."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.services.analitica.salida.exportar import auditar_exportacion, exportar
    from app.services.settings_service import get_runtime_int
    r = ejecutar(db, usuario, clave, idioma=idioma, org_id=org_id)
    cabecera, filas = tabla(r, idioma)
    # Tope de filas de una exportación del generador (`REPORT_EXPORT_MAX_ROWS`, el de siempre).
    tope = int(get_runtime_int(db, "REPORT_EXPORT_MAX_ROWS", _org(usuario, org_id)) or 0)
    if tope and len(filas) > tope:
        filas = filas[:tope]
    recibos = [b["recibo"]["id"] for b in r["bloques"] if b.get("recibo")]
    # Sin ids a la vista (30-11-2026): el fichero lleva el título legible del informe, no su clave interna.
    from app.services.etiquetas_legibles import nombre_de_fichero
    descarga = exportar(formato, nombre=nombre_de_fichero(r["informe"]["nombre"] or r["informe"]["clave"]),
                        cabecera=cabecera, filas=filas,
                        titulo=r["informe"]["nombre"])
    auditar_exportacion(db, usuario, "informe", formato, len(filas), objeto=r["informe"]["clave"],
                        extra={"recibos": recibos})
    db.commit()
    return descarga
