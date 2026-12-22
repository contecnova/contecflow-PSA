"""Activos de la CMDB (elementos de configuración) desde Excel (PENDIENTE 98).

Una fila es un activo: nombre, tipo, estado, entorno, criticidad, versión, ubicación, fabricante, nombre de host,
IP, proyecto (por su código), responsable (por su correo) y descripción. Ya está si la empresa tiene otro activo
con el mismo nombre: no se duplica. El código (CI-…) lo pone la numeración de siempre.

Alta con los servicios de siempre: `cmdb_service.enforce_ci_org_constraints` (proyecto y responsable de la
empresa) y `cmdb_service.build_ci` (numeración y su historial en la auditoría común encadenada).
"""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.topes_de_texto import largo_de_columna
from app.models.service_desk._enums import CIStatus, CIType
from app.services.importacion import referencias as ref
from app.services.importacion.motor import Columna, Fila, normalizar, resolver

TIPO = "cmdb"
CAPACIDAD = "cmdb.gestionar"
CRITICIDADES = ("low", "medium", "high", "critical")

#: Columna del Excel → campo del activo (las de texto; tipo, estado y criticidad van aparte).
_CAMPOS = {"nombre": "name", "entorno": "environment", "version": "version", "ubicacion": "location",
           "fabricante": "vendor", "hostname": "hostname", "ip": "ip_address", "descripcion": "description"}


def _l(columna: str) -> int:
    return largo_de_columna(f"sd_configuration_items.{columna}")


class Cmdb:
    tipo = TIPO
    capacidad = CAPACIDAD
    columnas = (
        Columna("nombre", obligatoria=True, largo=_l("name"), ejemplo="importar.ejemplo.cmdb.nombre"),
        Columna("tipo", obligatoria=True, tipo="opcion", opciones=tuple(t.value for t in CIType),
                ejemplo="importar.opcion.cmdb.tipo.server"),
        Columna("estado", tipo="opcion", opciones=tuple(e.value for e in CIStatus),
                ejemplo="importar.opcion.cmdb.estado.operational"),
        Columna("entorno", largo=_l("environment"), ejemplo="prod"),
        Columna("criticidad", tipo="opcion", opciones=CRITICIDADES, ejemplo="importar.opcion.cmdb.criticidad.high"),
        Columna("version", largo=_l("version"), ejemplo="22.04"),
        Columna("ubicacion", largo=_l("location"), ejemplo="importar.ejemplo.cmdb.ubicacion"),
        Columna("fabricante", largo=_l("vendor"), ejemplo="Dell"),
        Columna("hostname", largo=_l("hostname"), ejemplo="srv-erp-01"),
        Columna("ip", largo=_l("ip_address"), ejemplo="10.0.0.15"),
        Columna("proyecto", largo=largo_de_columna("projects.code"), ejemplo="PRJ-IMP-01"),
        Columna("responsable", tipo="correo", largo=largo_de_columna("users.email"), ejemplo="ana.garcia@empresa.example"),
        Columna("descripcion"),
    )

    # ── Vista previa ─────────────────────────────────────────────────────────

    def preparar(self, db: Session, usuario, filas: list[Fila]) -> None:
        existentes = _activos_existentes(db, ref.valores(filas, "nombre"))
        proyectos = {k: pid for k, (pid, _code) in ref.proyectos_por_codigo(db, ref.valores(filas, "proyecto")).items()}
        personas = ref.personas_por_correo(db, ref.valores(filas, "responsable"))
        for fila in filas:
            # Las referencias se resuelven siempre: la vista previa da todos los errores de la fila a la vez.
            fila.datos["project_id"] = resolver(fila, "proyecto", proyectos)
            fila.datos["owner_user_id"] = resolver(fila, "responsable", personas)
            if fila.errores:
                continue
            clave = normalizar(fila.valores["nombre"])
            if clave in existentes:
                continue
            existentes.add(clave)
            fila.acciones.append("activo")

    # ── Alta ─────────────────────────────────────────────────────────────────

    def crear(self, db: Session, usuario, fila: Fila, memoria: dict) -> dict[str, int]:
        from app.schemas.service_desk import CIIn
        from app.services.service_desk.cmdb_service import build_ci, enforce_ci_org_constraints
        v = fila.valores
        datos = {campo: v[col] for col, campo in _CAMPOS.items() if v.get(col) not in (None, "")}
        datos.update(ci_type=v["tipo"], project_id=fila.datos.get("project_id"),
                     owner_user_id=fila.datos.get("owner_user_id"))
        for col, campo in (("estado", "status"), ("criticidad", "criticality")):
            if v.get(col):
                datos[campo] = v[col]
        payload = CIIn(**datos)
        enforce_ci_org_constraints(db, usuario, payload, is_update=False)
        build_ci(db, payload, usuario)
        return {"activos": 1}

    def finalizar(self, db: Session, usuario, memoria: dict) -> None:
        return None


def _activos_existentes(db: Session, nombres: set[str]) -> set[str]:
    """Nombres (normalizados) de los activos activos de la empresa con esos nombres (una consulta)."""
    if not nombres:
        return set()
    from app.models.service_desk.cmdb import ConfigurationItem as CI
    filas = db.query(CI.name).filter(CI.is_active.is_(True),
                                     func.lower(CI.name).in_(sorted(n.lower() for n in nombres))).all()
    return {normalizar(n) for (n,) in filas}


DEFINICION = Cmdb()
