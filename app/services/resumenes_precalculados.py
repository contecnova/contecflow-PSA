"""Resúmenes precalculados de cumplimiento, presupuestos y rentabilidad (PENDIENTE 147, 22-12-2026).

Docs: docs/RENDIMIENTO.md §11 («Resúmenes precalculados»); GRC en docs/INVENTARIO_GRC_BPM.md §7.69.

Medido antes (docs/RENDIMIENTO.md, PENDIENTE 89 y 87): la primera apertura de `/budgets` sin año 6,2-9,3 s, con año
1,1-1,3 s; `/budgets/summary` 1,1-1,4 s; `/profitability/summary` y `/projects` 1,3-1,5 s; el informe de cumplimiento
(`/governance/compliance/controls/status`) 2,8 s y 161 consultas. La caché del panel (`cache_hasta_que_cambie`) solo
ayudaba a la segunda visita y volvía a calcular a los 60 s si se había escrito algo de lo leído (las horas, siempre).

Ahora la respuesta entera se guarda en la base (`resumenes_precalculados`, por empresa, tipo y parámetros):

- **La ruta** (`servir`) lee la fila (una consulta por clave primaria) y mira en Redis si se ha escrito alguna de sus
  tablas desde el cálculo (un `HMGET`). Si vale, la devuelve con su `calculado_en`. Si no (no existe, es de otro día,
  cambió algo vigilado o tiene más de `RESUMENES_PRECALCULADOS_MAX_EDAD_S`), calcula en vivo como antes y la guarda.
- **Lo que invalida** (incremental, por evento): las marcas que cada transacción deja en Redis al confirmar
  (`cf:cambios:<empresa>`, por tabla) sobre las tablas que el cálculo leyó de verdad (se apuntan solas), quitadas
  las que se escriben sin parar (`RESUMENES_PRECALCULADOS_TABLAS_CONTINUAS`: imputaciones, tareas, auditoría…). Esas se
  ven como mucho a `MAX_EDAD_S`, y la tarea las rehace antes (`REFRESCO_S`).
- **La tarea** (`recalcular_empresa`, cola pesada, cada `RESUMENES_PRECALCULADOS_CADA_MIN`): en cada empresa rehace
  solo lo que ya no vale para la tarea (cambio vigilado, otro día, otra versión o más de `REFRESCO_S`), crea los de por
  defecto si faltan (`RESUMENES_PRECALCULADOS_SEMBRAR`) y borra lo que nadie ha leído en `SIN_USO_DIAS`.
- **Sin Redis** no hay marcas que mirar: no se usa (`activo`) y todo sigue por la caché del panel, como antes.
- El superadministrador sin empresa elegida (vista de plataforma) no usa resúmenes: calcula en vivo.

Los cálculos son los mismos de siempre y no dependen de quién pide (lo acota la empresa de la sesión: filtro y RLS).
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from app.core import timeutil
from app.models.resumenes_precalculados import ResumenPrecalculado
from app.core.cache_compartida import como_json
from app.db.lectura import sesion_de_lectura
from app.db.rls import NINGUNA, tenant_de
from app.services.clientes_internos.unidades import filtrar_proyectos
from app.services.evm_service import precargar
from app.services.informe_de_cumplimiento import generar
from app.services.trabajos_de_fondo import FalloParcial

logger = logging.getLogger(__name__)


# ── Los cálculos ──────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Calculo:
    #: Se sube al cambiar lo que devuelve el cálculo: lo guardado con otra versión deja de valer.
    version: int
    calcular: Callable[[Session, str, dict], Any]
    #: Parámetros de los que la tarea crea por defecto en cada empresa.
    por_defecto: Callable[[], list]


def _anio() -> int:
    return timeutil.today().year


def _fecha(texto: Optional[str]) -> Optional[date]:
    return date.fromisoformat(texto) if texto else None


def _presupuestos_lista(db: Session, _org: str, p: dict):
    from app.services import budgets_service
    return budgets_service.listar(db, None, year=p.get("year"), ambito=p.get("ambito"), estado=p.get("estado"),
                                  proyecto=p.get("proyecto"))


def _presupuestos_resumen(db: Session, _org: str, p: dict):
    from app.services import budgets_service
    return budgets_service.resumen(db, None, p.get("year"))


def _presupuestos_cuadro(db: Session, _org: str, p: dict):
    from app.services import presupuestos_seguir
    return presupuestos_seguir.cuadro(db, None, p.get("year"))


def cartera_de_rentabilidad(lectura: Session, status, client_kind, date_from, date_to) -> list:
    """Rentabilidad de cada proyecto de la cartera (lista de dicts), sobre la sesión de lectura que se le dé.

    Movido aquí desde `profitability._rentabilidad_de_todos` (que sigue abriendo la sesión de lectura) para que la
    tarea lo pueda calcular sin importar la API.
    """
    from app.services import profitability_service
    # Auditoría 22-11-2026 (§7.2): el dinero de todos en bloque (cálculo único).
    # import tardío: los tests sustituyen `margen_en_bloque`
    from app.services.margen_de_proyectos import margen_en_bloque
    # 14-12-2026: el valor ganado de todos con una precarga (antes ~6 consultas por proyecto).
    projects = filtrar_proyectos(lectura, profitability_service.get_summary_projects(lectura, status), client_kind)
    cifras = margen_en_bloque(lectura, projects, date_from, date_to)
    pre = precargar(lectura, projects)
    return [profitability_service.calc_project_profitability(
                pr, lectura, desde=date_from, hasta=date_to, cifras=cifras[pr.id], precarga=pre)
            for pr in projects]


def _rentabilidad(db: Session, _org: str, p: dict):
    with sesion_de_lectura(db, "resumenes.rentabilidad") as lectura:
        return cartera_de_rentabilidad(lectura, p.get("estado"), p.get("tipo_de_cliente"),
                                       _fecha(p.get("desde")), _fecha(p.get("hasta")))


def _cumplimiento(db: Session, org: str, _p: dict):
    return generar(db, org)


CALCULOS: dict[str, Calculo] = {
    "presupuestos.lista": Calculo(1, _presupuestos_lista, lambda: [{"year": _anio()}]),
    "presupuestos.resumen": Calculo(1, _presupuestos_resumen, lambda: [{"year": _anio()}]),
    "presupuestos.cuadro": Calculo(1, _presupuestos_cuadro, lambda: [{"year": _anio()}]),
    "rentabilidad.cartera": Calculo(1, _rentabilidad, lambda: [{}]),
    "cumplimiento.informe": Calculo(1, _cumplimiento, lambda: [{}]),
}


# ── Ajustes y piezas ──────────────────────────────────────────────────────────

def _lista(texto: str) -> list:
    return [t.strip() for t in (texto or "").split(",") if t.strip()]


def tipos_activos() -> list:
    from app.core.config import settings
    if not settings.RESUMENES_PRECALCULADOS_ACTIVO:
        return []
    return [t for t in _lista(settings.RESUMENES_PRECALCULADOS_TIPOS) if t in CALCULOS]


def activo(tipo: str) -> bool:
    """Se usa el resumen de `tipo`: ajuste encendido, tipo en la lista y Redis (sin marcas no se sabe si vale)."""
    from app.core import cache_compartida
    return tipo in tipos_activos() and cache_compartida.cliente() is not None


def _continuas() -> frozenset:
    from app.core.config import settings
    return frozenset(_lista(settings.RESUMENES_PRECALCULADOS_TABLAS_CONTINUAS))


def limpios(parametros: dict) -> dict:
    """Los parámetros sin los vacíos y como JSON (fechas como texto): lo que se guarda y de lo que sale la clave."""
    return {k: v for k, v in json.loads(json.dumps(parametros or {}, default=str)).items() if v not in (None, "")}


def clave_de(parametros: dict) -> str:
    texto = json.dumps(limpios(parametros), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(texto.encode()).hexdigest()


def _empresa(db: Session) -> Optional[str]:
    org = tenant_de(db.info)
    return None if org in ("", None, NINGUNA) else org


def _con_zona(momento: Optional[datetime]) -> Optional[datetime]:
    if momento is None:
        return None
    return momento if momento.tzinfo else momento.replace(tzinfo=timezone.utc)


def vale(fila: ResumenPrecalculado, org: str, edad_max_s: int, ahora: Optional[datetime] = None) -> bool:
    """Misma versión del cálculo, mismo día, no más viejo que `edad_max_s` y sin escrituras en sus tablas desde
    que se empezó a calcular (marcas de Redis)."""
    # import tardío: los tests sustituyen `sin_cambios_desde`
    from app.core.cache_hasta_que_cambie import sin_cambios_desde
    calculo = CALCULOS.get(fila.tipo)
    calculado = _con_zona(fila.calculado_en)
    if calculo is None or calculado is None or fila.version != calculo.version or fila.dia != timeutil.today():
        return False
    if ((ahora or timeutil.utcnow_aware()) - calculado).total_seconds() > edad_max_s:
        return False
    return sin_cambios_desde(org, fila.tablas or [], calculado.timestamp())


def _guardar(db: Session, valores: dict, *, con_lectura: bool) -> None:
    """Inserta o sustituye la fila (una sentencia: dos peticiones a la vez no chocan)."""
    tabla = ResumenPrecalculado.__table__
    dialecto = db.get_bind().dialect.name
    if dialecto == "postgresql":
        # import tardío: sqlalchemy.dialects.postgresql no se carga al arrancar
        from sqlalchemy.dialects.postgresql import insert
    elif dialecto == "sqlite":
        # import tardío: sqlalchemy.dialects.sqlite no se carga al arrancar
        from sqlalchemy.dialects.sqlite import insert
    else:   # pragma: no cover - solo PostgreSQL y SQLite
        db.merge(ResumenPrecalculado(**valores))
        return
    sentencia = insert(tabla).values(**valores)
    cambiar = [c for c in valores if c not in ("organization_id", "tipo", "clave")
               and (con_lectura or c != "leido_en")]
    db.execute(sentencia.on_conflict_do_update(index_elements=["organization_id", "tipo", "clave"],
                                               set_={c: sentencia.excluded[c] for c in cambiar}))


def calcular_y_guardar(db: Session, org: str, tipo: str, parametros: dict, *, leido: bool) -> tuple[Any, datetime]:
    """Calcula en vivo, apunta las tablas que leyó y lo guarda (sin confirmar). Devuelve (datos, calculado_en)."""
    # import tardío: los tests sustituyen `calcular_anotando`
    from app.core.cache_hasta_que_cambie import calcular_anotando
    calculo = CALCULOS[tipo]
    p = limpios(parametros)
    valor, tablas, desde = calcular_anotando(lambda: calculo.calcular(db, org, p))
    datos = como_json(valor)
    continuas = _continuas()
    calculado_en = datetime.fromtimestamp(desde, timezone.utc)
    _guardar(db, {
        "organization_id": org, "tipo": tipo, "clave": clave_de(p), "parametros": p, "datos": datos,
        "tablas": [t for t in tablas if t not in continuas], "dia": timeutil.today(), "version": calculo.version,
        "calculado_en": calculado_en, "duracion_ms": int((time.time() - desde) * 1000),
        "leido_en": timeutil.utcnow_aware() if leido else None,
    }, con_lectura=leido)
    return datos, calculado_en


# ── La ruta ───────────────────────────────────────────────────────────────────

def servir(db: Session, tipo: str, parametros: dict, respaldo: Callable[[], Any], *,
           empresa: Optional[str] = None) -> tuple[Any, Optional[datetime]]:
    """(datos, calculado_en) del resumen guardado si vale; si no, calculado en vivo y guardado.

    `respaldo()` (la caché del panel de siempre) cuando no se usa: apagado, sin Redis, vista de plataforma, o
    `empresa` dada y distinta de la de la sesión (el cálculo sería de otra). Entonces `calculado_en` es None.
    """
    from app.core.config import settings
    org = _empresa(db)
    if org is None or (empresa is not None and empresa != org) or not activo(tipo):
        return respaldo(), None
    p = limpios(parametros)
    ahora = timeutil.utcnow_aware()
    fila = db.get(ResumenPrecalculado, (org, tipo, clave_de(p)))
    if fila is not None and vale(fila, org, settings.RESUMENES_PRECALCULADOS_MAX_EDAD_S, ahora):
        datos, calculado_en = fila.datos, _con_zona(fila.calculado_en)
        leido = _con_zona(fila.leido_en)
        if leido is None or leido.date() != ahora.date():   # como mucho una escritura al día por resumen
            _confirmar(db, lambda: setattr(fila, "leido_en", ahora))
        return datos, calculado_en
    resultado: list = []
    _confirmar(db, lambda: resultado.append(calcular_y_guardar(db, org, tipo, p, leido=True)))
    if not resultado:
        return respaldo(), None   # falló el cálculo, no el guardado: como antes (si es un error, que se vea)
    return resultado[0]           # calculado ahora; si no se pudo guardar, la próxima vez se calcula otra vez


def _confirmar(db: Session, hacer: Callable[[], Any]) -> None:
    """Hace y confirma. Un fallo no rompe la pantalla: se deshace y se avisa en el registro."""
    try:
        hacer()
        db.commit()
    except Exception:
        db.rollback()
        logger.warning("resumen precalculado no guardado", exc_info=True)


def cabecera(calculado_en: Optional[datetime]) -> dict:
    """Cabecera HTTP con la hora del cálculo (para las listas, que no llevan `data`)."""
    return {"X-Calculado-En": calculado_en.isoformat()} if calculado_en else {}


# ── La tarea ──────────────────────────────────────────────────────────────────

def recalcular_empresa(db: Session, org: str) -> dict:
    """Una pasada en la empresa (la abre `en_cada_organizacion` con su contexto, su zona y RLS).

    Incremental: solo rehace lo que ya no vale (cambio en sus tablas, otro día, otra versión o más de
    `RESUMENES_PRECALCULADOS_REFRESCO_S`). Crea los de por defecto que falten y borra los que nadie lee.
    Cada resumen se confirma por separado; uno que falla no impide los demás (al final, `FalloParcial`).
    """
    from app.core.config import settings
    tipos = tipos_activos()
    if not tipos:
        return {"activo": False}
    ahora = timeutil.utcnow_aware()
    sin_uso = ahora - timedelta(days=settings.RESUMENES_PRECALCULADOS_SIN_USO_DIAS)
    por_defecto = ({(t, clave_de(p)): p for t in tipos for p in CALCULOS[t].por_defecto()}
                   if settings.RESUMENES_PRECALCULADOS_SEMBRAR else {})
    pendientes, olvidados, vigentes = [], 0, 0
    for fila in db.query(ResumenPrecalculado).filter(ResumenPrecalculado.organization_id == org).all():
        clave = (fila.tipo, fila.clave)
        leido = _con_zona(fila.leido_en)
        if fila.tipo not in tipos or (clave not in por_defecto and (leido is None or leido < sin_uso)):
            db.delete(fila)
            olvidados += 1
            continue
        por_defecto.pop(clave, None)
        if vale(fila, org, settings.RESUMENES_PRECALCULADOS_REFRESCO_S, ahora):
            vigentes += 1
        else:
            pendientes.append((fila.tipo, dict(fila.parametros or {})))
    pendientes.extend((t, p) for (t, _c), p in por_defecto.items())
    db.commit()
    hechos, errores, segundos = 0, [], time.monotonic()
    for tipo, p in pendientes:
        try:
            calcular_y_guardar(db, org, tipo, p, leido=False)
            db.commit()
            hechos += 1
        except Exception as exc:
            db.rollback()
            logger.error("resumen precalculado %s de %s no recalculado", tipo, org, exc_info=True)
            errores.append(f"{tipo}: {type(exc).__name__}")
    resultado = {"recalculados": hechos, "vigentes": vigentes, "olvidados": olvidados,
                 "segundos": round(time.monotonic() - segundos, 2)}
    if errores:
        raise FalloParcial("resumenes_precalculados", errores, resultado)
    return resultado
