"""
Motor analítico (29-11-2026, docs/MOTOR_ANALITICO.md §8). Cada valor es el respaldo de entorno
de un ajuste POR EMPRESA (grupo `analitica` de Configuración), salvo los marcados «despliegue»:
la clave de firma de recibos (D8: una por despliegue), las claves públicas anteriores y la
carpeta del almacén DuckDB.

NOTE: This is a *mixin* — see `app.core.config_groups` package docstring.
"""
from pydantic import Field


class AnaliticaSettingsMixin:
    # ── Defensas del SQL ────────────────────────────────────────────────────
    ANALITICA_SQL_LIBRE: bool = Field(default=True, description="Analytics engine — allow free SQL written by the model (always through the read-only policy). D3: on by default; a company can switch it off.")
    ANALITICA_FILAS_MAX: int = Field(default=5000, description="Analytics engine — maximum rows a query returns (LIMIT is forced).")
    ANALITICA_TIEMPO_MAX_MS: int = Field(default=15000, description="Analytics engine — maximum execution time per query (ms).")
    ANALITICA_COSTE_MAX: float = Field(default=5000000.0, description="Analytics engine — maximum PostgreSQL planner cost (EXPLAIN Total Cost) before a query is rejected.")
    ANALITICA_PREGUNTAS_POR_MINUTO: int = Field(default=20, description="Analytics engine — questions per user and minute.")
    # ── Pregunta en lenguaje natural (F2) ────────────────────────────────────
    ANALITICA_GASTO_DIARIO_USD: float = Field(default=0.0, description="Analytics engine — daily AI spend cap (USD) of the company for natural-language questions; 0 = no own cap (AI_DAILY_BUDGET_USD still applies).")
    ANALITICA_REINTENTOS: int = Field(default=2, description="Analytics engine — correction attempts when the model's plan or SQL is rejected, fails or does not answer the question.")
    ANALITICA_UMBRAL_CLARIDAD: int = Field(default=6, description="Analytics engine — clarity (0-10) below which the engine asks back before answering; 0 = never ask.")
    ANALITICA_MEMORIA_TURNOS: int = Field(default=6, description="Analytics engine — previous turns of the conversation the model sees (follow-up questions).")
    ANALITICA_FILAS_A_LA_IA: int = Field(default=20, description="Analytics engine — result rows the model sees to write the answer; 0 = deterministic text, no data sent to the model.")
    ANALITICA_TOKENS_MAX: int = Field(default=1500, description="Analytics engine — maximum output tokens per model call.")
    ANALITICA_METRICAS_AL_MODELO: int = Field(default=40, description="Analytics engine — certified metrics sent to the model per question, the most relevant ones (PENDIENTE 157); 0 = all.")
    # ── Enrutado PostgreSQL / almacén DuckDB (D1) ───────────────────────────
    ANALITICA_ALMACEN_ACTIVO: bool = Field(default=True, description="Analytics engine — use the per-company DuckDB store for heavy historical questions (PostgreSQL otherwise).")
    ANALITICA_FRESCURA_RECIENTE_MIN: int = Field(default=60, description="Analytics engine — maximum age (minutes) of the store load to answer questions that touch recent data from it.")
    ANALITICA_FRESCURA_HISTORICO_HORAS: int = Field(default=26, description="Analytics engine — maximum age (hours) of the last FULL store load to answer historical questions from it.")
    ANALITICA_UMBRAL_FILAS_ALMACEN: int = Field(default=200000, description="Analytics engine — rows in the queried entities from which a question is routed to the store.")
    ANALITICA_UMBRAL_DIAS_ALMACEN: int = Field(default=365, description="Analytics engine — time window (days) from which a question is routed to the store.")
    ANALITICA_CARGA_SOLAPE_DIAS: int = Field(default=7, description="Analytics engine — days re-read on each incremental store load (late edits).")
    ANALITICA_CARGA_COMPLETA_HORAS: int = Field(default=24, description="Analytics engine — hours after which the store load is a full reload.")
    # ── Despliegue ──────────────────────────────────────────────────────────
    ANALITICA_ALMACEN_DIR: str = Field(default="", description="Deployment — folder of the per-company DuckDB store files; empty = 'analitica' next to DUCKDB_PATH.")
    ANALITICA_CLAVE_FIRMA: str = Field(default="", description="Deployment — Ed25519 private key (base64 of the 32-byte seed, or PEM) that signs answer receipts. Empty = receipts with signature null.")
    ANALITICA_CLAVES_ANTERIORES: str = Field(default="", description="Deployment — previous public keys still accepted to verify receipts after a rotation (CSV of kid:base64).")
