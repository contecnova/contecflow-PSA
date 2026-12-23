"""Enrutador del motor analítico: PostgreSQL en directo o almacén DuckDB de la empresa (D1).

Docs: docs/MOTOR_ANALITICO.md §6. El motor decide SOLO, pregunta a pregunta, con reglas
deterministas y explicables (el motivo viaja en la respuesta, en la fila de auditoría y
en el recibo). Por defecto, PostgreSQL en directo. Al almacén solo va lo que cumple todo:

1. el almacén está activo para la empresa, DuckDB está instalado, el fichero existe y
   se puede abrir (si una carga lo tiene bloqueado → PostgreSQL);
2. TODAS las entidades que toca la consulta están cargadas sin error;
3. está al día PARA LO PEDIDO:
   - si la ventana toca datos recientes (sin fin, o el fin cae dentro de la ventana de
     solape de la última carga), la última carga no puede tener más de
     `ANALITICA_FRESCURA_RECIENTE_MIN` minutos, o la frescura pedida por quien pregunta;
   - si la ventana es histórica (acaba antes), basta con que la última carga COMPLETA
     no tenga más de `ANALITICA_FRESCURA_HISTORICO_HORAS` horas;
4. es pesada: las entidades suman al menos `ANALITICA_UMBRAL_FILAS_ALMACEN` filas, o la
   ventana (con inicio y fin) dura al menos `ANALITICA_UMBRAL_DIAS_ALMACEN` días.

`preferencia='postgres'` fuerza el directo; `preferencia='duckdb'` pide el almacén y se
cumple solo si 1–3 se cumplen (nunca se sirve un dato desfasado por preferencia).

La función `decidir` es pura (recibe el estado ya leído): los tests la prueban sin base.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from app.models.analitica import AnaliticaEntidad
from app.services.analitica.motor import almacen


@dataclass(frozen=True)
class EstadoEntidad:
    clave: str
    estado: Optional[str]
    cargado_en: Optional[datetime]
    completa_en: Optional[datetime]
    filas: Optional[int]


@dataclass(frozen=True)
class Umbrales:
    activo: bool = True
    frescura_reciente_min: int = 60
    frescura_historico_horas: int = 26
    umbral_filas: int = 200000
    umbral_dias: int = 365
    solape_dias: int = 7


@dataclass
class Decision:
    motor: str                       # postgres | duckdb (sqlite en desarrollo)
    motivo: str                      # código estable del motivo
    frescura: Optional[datetime]     # hasta cuándo está al día el dato (directo = ahora)
    detalle: dict = field(default_factory=dict)

    def como_dict(self) -> dict:
        return {"motor": self.motor, "motivo": self.motivo,
                "frescura": self.frescura.isoformat() if self.frescura else None,
                "en_directo": self.motor != "duckdb", **({"detalle": self.detalle} if self.detalle else {})}


def _zona(v: Optional[datetime]) -> Optional[datetime]:
    if v is None:
        return None
    return v if v.tzinfo else v.replace(tzinfo=timezone.utc)


def _fecha(v: Optional[str]) -> Optional[date]:
    if not v:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _sin_almacen(entidades: list[EstadoEntidad], umbrales: Umbrales, almacen_abrible: bool,
                 preferencia: str) -> Optional[tuple[str, dict]]:
    """(motivo, detalle) por el que el almacén no puede servir la consulta (reglas 1 y 2); None si puede."""
    if preferencia == "postgres":
        return "preferencia", {}
    if not umbrales.activo:
        return "almacen_desactivado", {}
    if not almacen_abrible:
        return "almacen_no_disponible", {}
    if not entidades:
        return "sin_entidades", {}
    no_cargadas = [e.clave for e in entidades if e.estado != "ok" or e.cargado_en is None]
    if no_cargadas:
        return "almacen_incompleto", {"entidades": no_cargadas}
    return None


def _al_dia(cargado: datetime, completa: Optional[datetime], fin: Optional[date], umbrales: Umbrales,
            frescura_max_min: Optional[int], ahora: datetime) -> tuple[Optional[datetime], Optional[tuple[str, dict]]]:
    """Regla 3: (hasta cuándo está al día, None) o (None, (motivo, detalle)) si está desfasado para lo pedido."""
    # Hasta dónde cubre lo histórico sin depender de las cargas incrementales.
    corte_historico = cargado.date() - timedelta(days=umbrales.solape_dias)
    reciente = fin is None or fin > corte_historico
    if reciente:
        tolerancia = timedelta(minutes=frescura_max_min if frescura_max_min is not None
                               else umbrales.frescura_reciente_min)
        if ahora - cargado > tolerancia:
            return None, ("almacen_desfasado", {"antiguedad_min": round((ahora - cargado).total_seconds() / 60),
                                                "tolerancia_min": round(tolerancia.total_seconds() / 60)})
        return cargado, None
    if completa is None or ahora - completa > timedelta(hours=umbrales.frescura_historico_horas):
        return None, ("almacen_desfasado_historico", {})
    return completa, None


def _por_peso(entidades: list[EstadoEntidad], inicio: Optional[date], fin: Optional[date], umbrales: Umbrales,
              frescura: datetime, directo) -> Decision:
    """Regla 4: al almacén solo lo pesado (volumen o ventana larga); lo demás, en directo."""
    filas = sum(int(e.filas or 0) for e in entidades)
    dias = (fin - inicio).days if (inicio and fin) else None
    if filas >= umbrales.umbral_filas:
        return Decision("duckdb", "volumen", frescura, {"filas": filas})
    if dias is not None and dias >= umbrales.umbral_dias and filas > 0:
        return Decision("duckdb", "ventana_larga", frescura, {"dias": dias})
    return directo("consulta_ligera", filas=filas)


def decidir(*, entidades: list[EstadoEntidad], ventana: Optional[tuple[Optional[str], Optional[str]]],
            umbrales: Umbrales, almacen_abrible: bool, motor_principal: str = "postgres",
            frescura_max_min: Optional[int] = None, preferencia: str = "auto",
            ahora: Optional[datetime] = None) -> Decision:
    """Decide el motor. `ventana` = (inicio, fin exclusivo) ISO, o None si no hay filtro temporal."""
    ahora = _zona(ahora) or datetime.now(timezone.utc)

    def directo(motivo: str, **detalle) -> Decision:
        return Decision(motor_principal, motivo, ahora, detalle)

    sin_almacen = _sin_almacen(entidades, umbrales, almacen_abrible, preferencia)
    if sin_almacen is not None:
        return directo(sin_almacen[0], **sin_almacen[1])

    cargado = min(_zona(e.cargado_en) for e in entidades)
    completa = min((_zona(e.completa_en) for e in entidades if e.completa_en), default=None)
    inicio, fin = _fecha(ventana[0]) if ventana else None, _fecha(ventana[1]) if ventana else None
    frescura, desfase = _al_dia(cargado, completa, fin, umbrales, frescura_max_min, ahora)
    if desfase is not None:
        return directo(desfase[0], **desfase[1])

    if preferencia == "duckdb":
        return Decision("duckdb", "preferencia", frescura)
    return _por_peso(entidades, inicio, fin, umbrales, frescura, directo)


# ── Con la base: lee el estado y decide ──────────────────────────────────────

def umbrales_de(db, org_id: str) -> Umbrales:
    # import tardío: los tests sustituyen `ajuste`
    from app.services.analitica.ajustes import ajuste
    return Umbrales(
        activo=bool(ajuste(db, "ANALITICA_ALMACEN_ACTIVO", org_id)),
        frescura_reciente_min=int(ajuste(db, "ANALITICA_FRESCURA_RECIENTE_MIN", org_id)),
        frescura_historico_horas=int(ajuste(db, "ANALITICA_FRESCURA_HISTORICO_HORAS", org_id)),
        umbral_filas=int(ajuste(db, "ANALITICA_UMBRAL_FILAS_ALMACEN", org_id)),
        umbral_dias=int(ajuste(db, "ANALITICA_UMBRAL_DIAS_ALMACEN", org_id)),
        solape_dias=int(ajuste(db, "ANALITICA_CARGA_SOLAPE_DIAS", org_id)),
    )


def enrutar(db, org_id: str, entidades: list[str], ventana, *, frescura_max_min: Optional[int] = None,
            preferencia: str = "auto", filas_entidades: tuple = ()) -> Decision:
    """`filas_entidades`: las del catálogo de la empresa ya leídas en esta petición (`Esquema.filas_entidades`);
    sin ellas se leen aquí (punto 41, 09-12-2026: una consulta menos por métrica)."""
    principal = "postgres" if db.get_bind().dialect.name == "postgresql" else db.get_bind().dialect.name
    if filas_entidades:
        filas = [f for f in filas_entidades if f.organization_id == org_id and f.clave in set(entidades or ())]
    else:
        filas = (db.query(AnaliticaEntidad).filter(AnaliticaEntidad.organization_id == org_id,
                                                   AnaliticaEntidad.clave.in_(entidades)).all()) if entidades else []
    estados = [EstadoEntidad(f.clave, f.almacen_estado, f.almacen_cargado_en, f.almacen_completa_en, f.almacen_filas)
               for f in filas]
    abrible = False
    umbrales = umbrales_de(db, org_id)
    if umbrales.activo and preferencia != "postgres" and almacen.disponible():
        try:
            almacen.abrir_lectura(org_id).close()
            abrible = True
        except almacen.AlmacenNoDisponible:
            abrible = False
    return decidir(entidades=estados, ventana=ventana, umbrales=umbrales, almacen_abrible=abrible,
                   motor_principal=principal, frescura_max_min=frescura_max_min, preferencia=preferencia)
