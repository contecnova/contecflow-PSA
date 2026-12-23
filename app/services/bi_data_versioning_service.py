"""
BI Data Versioning Service — el ÚNICO versionado de conjuntos de datos de BI
==============================================================================
Permite capturar snapshots versionados de datasets analíticos, consultarlos
en el tiempo y hacer diff entre versiones.

30-11-2026 (D4): el duplicado de `bi_platform_service` (`bi.phase3.versioning.*`, instantáneas
de un JSON que mandaba el cliente) se retiró; la pantalla de Plataforma de datos usa este. Son
instantáneas de DATOS (lo sincronizado por un conector ETL), no de definiciones: el versionado de
métricas es la huella e historial del catálogo del motor (`analitica/metricas/version.py`).

Diseño:
- Metadatos de versiones en AppSetting JSON blob (key: ``bi.versioning.<dataset>.<org>``)
- Datos del snapshot en AppSetting blob separado (key: ``bi.versioning.data.<dataset>.<v>.<org>``)
- DuckDB AS OF query para temporal queries dentro de la misma sesión
- Sin migraciones DB — todo en AppSetting
- Retención (30-11-2026, F5b): tipo `bi_instantaneas_de_datos` (`app/db/bloqueo_legal.py`) sobre los datos
  de las instantáneas y los datos ETL sin sincronizar; respeta el bloqueo legal

Uso típico:
    snap = create_version_snapshot(db, org_id="abc", dataset_key="revenue_monthly")
    history = list_versions(db, org_id="abc", dataset_key="revenue_monthly")
    data = get_version_data(db, org_id="abc", dataset_key="revenue_monthly", version_id=snap["version_id"])
    diff = diff_versions(db, org_id="abc", dataset_key="revenue_monthly", v1="v1", v2="v2")
"""
from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Optional

from sqlalchemy.orm import Session
from app.core.codigos_de_error import error
from app.models.settings import AppSetting
from app.services.settings_service.por_empresa import fila_de_ajuste_para_leer, guardar_ajuste_propio

logger = logging.getLogger(__name__)

_META_KEY_TPL = "bi.versioning.meta.{dataset}.{org}"
_DATA_KEY_TPL = "bi.versioning.data.{dataset}.{version_id}.{org}"
_MAX_VERSIONS = 50  # keep at most N snapshots per dataset per org


def _utcnow() -> str:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware().isoformat()


# ── AppSetting helpers ────────────────────────────────────────────────────────

def _get_row(db: Session, key: str):
    # 29-11-2026 (revisión multitenant): la fila de la empresa de la sesión, no la global.
    return fila_de_ajuste_para_leer(db, key)


def _get_json(db: Session, key: str, default: Any = None) -> Any:
    row = _get_row(db, key)
    if not row or not row.value:
        return default if default is not None else {}
    try:
        return json.loads(row.value)
    except (json.JSONDecodeError, TypeError):
        return default if default is not None else {}


def _set_json(db: Session, key: str, value: Any, description: str = "") -> None:
    # 29-11-2026 (revisión multitenant): la fila de la empresa de la sesión, no la global.
    guardar_ajuste_propio(db, key, json.dumps(value, ensure_ascii=False), description)
    db.flush()


def _meta_key(dataset_key: str, org_id: str) -> str:
    return _META_KEY_TPL.format(dataset=dataset_key, org=org_id)


def _data_key(dataset_key: str, version_id: str, org_id: str) -> str:
    return _DATA_KEY_TPL.format(dataset=dataset_key, version_id=version_id, org=org_id)


# ── Current dataset data source ───────────────────────────────────────────────

def _fetch_current_data(db: Session, org_id: str, dataset_key: str) -> list[dict]:
    """Los datos actuales del dataset: los de la última sincronización ETL de la empresa.

    Auditoría 22-11-2026 (A61): sin datos ETL se guardaba como versión
    INMUTABLE una tabla `_demo` de DuckDB o tres filas inventadas de 2024. Ahora
    sin datos reales no hay versión: 422 `bi_dataset_sin_datos`.
    """
    etl_key = f"bi.etl.sync_data.{dataset_key}.{org_id}"
    raw = _get_json(db, etl_key, default=None)
    if raw and isinstance(raw.get("records"), list):
        return raw["records"]
    raise error(422, "bi_dataset_sin_datos", dataset=dataset_key)


# ── Snapshot CRUD ─────────────────────────────────────────────────────────────

def create_version_snapshot(
    db: Session,
    org_id: str,
    dataset_key: str,
    description: str = "",
    created_by: Optional[str] = None,
    usuario=None,
) -> dict:
    """Capture current dataset state as a new immutable version.

    `usuario` (01-12-2026): si llega, la versión queda en la auditoría en la misma transacción
    (antes lo apuntaba el endpoint con su propio `commit`)."""
    if not dataset_key.replace("_", "").replace("-", "").replace(".", "").isalnum():
        raise error(422, "bi_dataset_clave_no_valida", detail="dataset_key solo puede contener letras, números, _ - .")

    version_id = str(uuid.uuid4())[:8]
    now = _utcnow()

    # Fetch current data
    records = _fetch_current_data(db, org_id, dataset_key)

    # Persist snapshot data
    data_k = _data_key(dataset_key, version_id, org_id)
    _set_json(db, data_k, {
        "version_id": version_id,
        "dataset_key": dataset_key,
        "org_id": org_id,
        "records": records,
        "record_count": len(records),
        "created_at": now,
    }, f"BI version snapshot: {dataset_key} v{version_id}")

    # Update metadata
    meta_k = _meta_key(dataset_key, org_id)
    meta = _get_json(db, meta_k, default={"versions": []})
    versions: list = meta.get("versions", [])

    entry = {
        "version_id": version_id,
        "dataset_key": dataset_key,
        "description": description,
        "record_count": len(records),
        "created_at": now,
        "created_by": created_by,
    }
    versions.append(entry)

    # Prune oldest if over cap
    if len(versions) > _MAX_VERSIONS:
        oldest = versions.pop(0)
        # Clean up data blob for pruned version
        old_key = _data_key(dataset_key, oldest["version_id"], org_id)
        old_row = _get_row(db, old_key)
        if old_row:
            db.delete(old_row)

    meta["versions"] = versions
    _set_json(db, meta_k, meta, f"BI versioning metadata: {dataset_key}")
    if usuario is not None:
        # import tardío: los tests sustituyen `audit_log`
        from app.services.audit import audit_log
        audit_log(db, usuario, "CREATE", "bi_dataset_version", version_id, dataset_key,
                  metadata={"evento": "bi.versioning.snapshot", "filas": len(records)})
    db.commit()
    return entry


def list_versions(db: Session, org_id: str, dataset_key: str) -> list[dict]:
    """Return version history for a dataset, newest first."""
    meta_k = _meta_key(dataset_key, org_id)
    meta = _get_json(db, meta_k, default={"versions": []})
    versiones = meta.get("versions", [])
    # 30-11-2026 (F5b): la retención `bi_instantaneas_de_datos` borra los datos de las instantáneas
    # caducadas (docs/MOTOR_ANALITICO.md §17.6); su entrada se marca `purgada` en vez de ofrecer una
    # versión que ya no se puede leer ni comparar. Como mucho `_MAX_VERSIONS` lecturas.
    if versiones:
        claves = {_data_key(dataset_key, v["version_id"], org_id): v for v in versiones if v.get("version_id")}
        vivas = {k for (k,) in db.query(AppSetting.key).filter(AppSetting.key.in_(list(claves))).all()}
        versiones = [{**v, "purgada": True} if k not in vivas else v for k, v in claves.items()]
    return list(reversed(versiones))


def get_version_data(db: Session, org_id: str, dataset_key: str, version_id: str) -> dict:
    """Return full snapshot data for a specific version."""
    data_k = _data_key(dataset_key, version_id, org_id)
    data = _get_json(db, data_k, default=None)
    if data is None:
        raise error(404, "no_encontrado", detail=f"Versión {version_id!r} no encontrada para dataset {dataset_key!r}", que="version")
    return data


def diff_versions(
    db: Session,
    org_id: str,
    dataset_key: str,
    version_id_a: str,
    version_id_b: str,
) -> dict:
    """Compare two versions of a dataset and return a diff report.

    Uses DuckDB for set operations when possible, falls back to Python.
    """
    snap_a = get_version_data(db, org_id, dataset_key, version_id_a)
    snap_b = get_version_data(db, org_id, dataset_key, version_id_b)

    records_a: list[dict] = snap_a.get("records", [])
    records_b: list[dict] = snap_b.get("records", [])

    # Try DuckDB set diff
    try:
        import duckdb

        with duckdb.connect() as conn:
            if records_a and records_b:
                conn.execute("CREATE TABLE snap_a AS SELECT * FROM ?", [records_a])
                conn.execute("CREATE TABLE snap_b AS SELECT * FROM ?", [records_b])

                added = conn.execute("SELECT * FROM snap_b EXCEPT SELECT * FROM snap_a").fetchdf().to_dict("records")
                removed = conn.execute("SELECT * FROM snap_a EXCEPT SELECT * FROM snap_b").fetchdf().to_dict("records")
            else:
                added = records_b if not records_a else []
                removed = records_a if not records_b else []
    except Exception:
        # Fallback: naive Python diff by JSON serialization
        logger.warning("diff_versions: excepcion ignorada", exc_info=True)
        set_a = {json.dumps(r, sort_keys=True) for r in records_a}
        set_b = {json.dumps(r, sort_keys=True) for r in records_b}
        added = [json.loads(r) for r in set_b - set_a]
        removed = [json.loads(r) for r in set_a - set_b]

    return {
        "dataset_key": dataset_key,
        "version_a": {
            "version_id": version_id_a,
            "created_at": snap_a.get("created_at"),
            "record_count": snap_a.get("record_count", len(records_a)),
        },
        "version_b": {
            "version_id": version_id_b,
            "created_at": snap_b.get("created_at"),
            "record_count": snap_b.get("record_count", len(records_b)),
        },
        "added_count": len(added),
        "removed_count": len(removed),
        "added": added[:50],    # cap preview to 50 rows
        "removed": removed[:50],
    }

