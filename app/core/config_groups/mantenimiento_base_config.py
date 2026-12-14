"""Migraciones seguras con volumen y mantenimiento de la base (PENDIENTE 79, piezas 6 y 7 de
docs/propuestas/ESCALA_20_ANIOS.md; detalle y medidas en docs/RENDIMIENTO.md «Mantenimiento de la base»).

Todo es de la plataforma (una base para todas las empresas): solo `.env`. En SQLite nada de esto hace nada.
"""
from pydantic import Field


class MantenimientoBaseSettingsMixin:
    # ── Migraciones (scripts/migrar.py) ──
    MIGRATION_LOCK_TIMEOUT_MS: int = Field(
        default=5000, env="MIGRATION_LOCK_TIMEOUT_MS",
        description="Migrations — max wait (ms) for a table lock in `scripts/migrar.py` (PostgreSQL `lock_timeout`): "
                    "a migration never queues the application behind it for long; if it does not get the lock it "
                    "rolls back and retries (0: no limit)")
    MIGRATION_LOCK_RETRIES: int = Field(
        default=5, env="MIGRATION_LOCK_RETRIES",
        description="Migrations — retries of `alembic upgrade` after a lock timeout (each one from the last "
                    "applied revision)")
    MIGRATION_LOCK_RETRY_WAIT_S: int = Field(
        default=15, env="MIGRATION_LOCK_RETRY_WAIT_S",
        description="Migrations — seconds between retries after a lock timeout (doubles each time)")
    # ── ANALYZE tras cargas masivas (app/db/estadisticas.py) ──
    ANALIZAR_TRAS_CARGA_MIN_FILAS: int = Field(
        default=10000, env="ANALIZAR_TRAS_CARGA_MIN_FILAS",
        description="Bulk loads (ECB history, monthly timesheet summary rebuild) — from this many rows written, "
                    "`ANALYZE` of the tables touched right away instead of waiting for autovacuum (0: never)")
    # ── Autovacuum por tabla grande (migración 374, app/db/mantenimiento.py) ──
    AUTOVACUUM_TABLAS_GRANDES: str = Field(
        default="imputations,exchange_rates,notifications,timesheets,tasks,audit_logs,approval_request_steps,"
                "approval_decisions,sd_ticket_comments,resource_utilization_snapshots,burnout_risk_snapshots",
        env="AUTOVACUUM_TABLAS_GRANDES",
        description="Autovacuum — tables (comma separated) that get their own scale factors (the default 20 % "
                    "waits for millions of changes on a large table). Partitioned tables are skipped (each "
                    "partition is small). Re-apply after changing: `python -m app.db.mantenimiento autovacuum`")
    AUTOVACUUM_VACUUM_SCALE_FACTOR: float = Field(
        default=0.02, env="AUTOVACUUM_VACUUM_SCALE_FACTOR",
        description="Autovacuum — fraction of dead rows that triggers VACUUM on the large tables (PostgreSQL "
                    "default 0.2)")
    AUTOVACUUM_ANALYZE_SCALE_FACTOR: float = Field(
        default=0.01, env="AUTOVACUUM_ANALYZE_SCALE_FACTOR",
        description="Autovacuum — fraction of changed rows that triggers ANALYZE on the large tables (PostgreSQL "
                    "default 0.1)")
    AUTOVACUUM_INSERT_SCALE_FACTOR: float = Field(
        default=0.02, env="AUTOVACUUM_INSERT_SCALE_FACTOR",
        description="Autovacuum — fraction of inserted rows that triggers VACUUM (visibility map, index-only "
                    "scans) on the large tables (PostgreSQL default 0.2)")
    # ── Reindexado concurrente programado (tarea `mantenimiento_reindexar`) ──
    REINDEX_ACTIVO: bool = Field(
        default=True, env="REINDEX_ACTIVO",
        description="Weekly concurrent reindex of the bloated indexes (only those measured above the threshold)")
    REINDEX_DIA_SEMANA: int = Field(
        default=0, env="REINDEX_DIA_SEMANA", description="Weekly reindex — day of week (0 = Sunday … 6 = Saturday)")
    REINDEX_HORA: int = Field(default=4, env="REINDEX_HORA", description="Weekly reindex — hour (DEFAULT_TIMEZONE)")
    REINDEX_MINUTO: int = Field(default=30, env="REINDEX_MINUTO", description="Weekly reindex — minute")
    REINDEX_HINCHAZON_MIN_PCT: int = Field(
        default=40, env="REINDEX_HINCHAZON_MIN_PCT",
        description="Weekly reindex — estimated bloat (% of the index that is empty space) from which an index "
                    "is rebuilt")
    REINDEX_TAMANO_MIN_MB: int = Field(
        default=50, env="REINDEX_TAMANO_MIN_MB",
        description="Weekly reindex — indexes smaller than this are never rebuilt (not worth it)")
    REINDEX_MAX_INDICES: int = Field(
        default=10, env="REINDEX_MAX_INDICES",
        description="Weekly reindex — most indexes rebuilt per run (the most bloated first)")
    # ── Alerta de crecimiento (Ajustes → Estado del sistema) ──
    CRECIMIENTO_UMBRAL_TABLA_MB: int = Field(
        default=2048, env="CRECIMIENTO_UMBRAL_TABLA_MB",
        description="Database growth — a table (with its indexes) above this size shows a warning in the system "
                    "status panel and in the weekly maintenance log (0: no warning)")
    CRECIMIENTO_TABLAS_MOSTRAR: int = Field(
        default=15, env="CRECIMIENTO_TABLAS_MOSTRAR",
        description="Database growth — largest tables listed in the system status panel")
