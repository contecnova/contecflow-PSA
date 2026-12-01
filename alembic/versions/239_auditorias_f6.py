"""Auditorías F6: vistas semánticas del motor analítico para Auditorías (30-11-2026).

Docs: docs/AUDITORIAS.md §15.1 y docs/MOTOR_ANALITICO.md §19. La analítica de Auditorías va sobre el motor
analítico propio (sin BI duplicado): seis vistas de solo lectura `ana_v_*` sobre las tablas `aud_*`, con nombres de
negocio, que usan las métricas declarativas de la semilla (`app/data/analitica/metricas.yaml` v6) y la pregunta en
lenguaje natural / Nexus:

| Vista | Tabla base | Para |
|---|---|---|
| `ana_v_tipos_auditoria` | `aud_tipos` | nombre (castellano del JSON, o el primero que haya) y familia del tipo |
| `ana_v_ambitos_auditoria` | `aud_ambitos` | código, nombre y nivel del ámbito auditado |
| `ana_v_auditorias` | `aud_auditorias` | estado, semáforo, nota, capa LPA, fechas (límite = ventana o prevista) |
| `ana_v_hallazgos_auditoria` | `aud_hallazgos` | clasificación (severidad), estado, destino, crítico |
| `ana_v_acciones_auditoria` | `aud_acciones` (+ `tasks` para el código) | clase, método, estado, plazo, eficacia |
| `ana_v_escalados_auditoria` | `aud_escalados` | motivo, objeto, nivel, resuelto |

Autónoma (no importa servicios ni modelos de la aplicación): el DDL va escrito aquí, igual al que genera
`catalogo/vistas.py` desde la semilla `entidades.yaml` v4 (lo comprueba `tests/test_auditorias_f6.py`). En
PostgreSQL: `security_barrier`, filtro por la empresa de la transacción (`app.tenant`) y SELECT para el rol
`contecflow_analitica` si existe. En SQLite, vistas simples (el filtro lo pone la política del SQL). El nombre del tipo
se lee del JSON con `->>` en PostgreSQL y `json_extract` en SQLite (`expr_sqlite` de la semilla).

Por qué hace falta: la 215 crea las vistas con la semilla VIGENTE, pero desde cero corre antes que la 225 (que crea
las tablas `aud_*`); desde F6 `vistas.aplicar` solo crea las entidades cuyas tablas existen (`solo_con_tablas`), así
que estas seis las crea esta migración. Idempotente (DROP IF EXISTS + CREATE). Deshacer: borra las seis vistas (las
filas `analitica_entidades`/`analitica_columnas` de la semilla quedan y la siembra las oculta si ya no hay vista).

GRC: las columnas de las seis entidades exigen `auditorias.gestionar` (`capacidad_requerida` de la entidad en la
semilla), la misma capacidad que el panel del módulo; ninguna expone correo, teléfono, ubicación, firmas ni fotos.
Retención y RGPD: los de las tablas `aud_*` (las vistas no guardan nada). Sin columnas ni tablas nuevas.

Revision ID: 239_auditorias_f6
Revises: 238_flujos_motor_comun
"""
from __future__ import annotations

from alembic import op
from sqlalchemy import text

revision = "239_auditorias_f6"
down_revision = "238_flujos_motor_comun"
branch_labels = None
depends_on = None

_ROL = "contecflow_analitica"
_FILTRO_PG = "t.organization_id::text = NULLIF(current_setting('app.tenant', true), '')"

_NOMBRE_PG = "COALESCE(t.nombres ->> 'es', t.nombres ->> 'en', t.nombres ->> 'zh', t.clave)"
_NOMBRE_SQLITE = ("COALESCE(json_extract(t.nombres, '$.es'), json_extract(t.nombres, '$.en'), "
                  "json_extract(t.nombres, '$.zh'), t.clave)")


def _c(*nombres: str) -> list[tuple[str, str, str]]:
    """Columnas que son la de la tabla tal cual (`t.<columna>`), igual en los dos motores."""
    return [(n, f"t.{n}", f"t.{n}") for n in nombres]


#: (vista, tabla, [(columna, expresión PostgreSQL, expresión SQLite)]) — congelado: igual que la semilla v4.
_VISTAS: list[tuple[str, str, list[tuple[str, str, str]]]] = [
    ("ana_v_tipos_auditoria", "aud_tipos", [
        *_c("organization_id", "id", "clave"),
        ("nombre", _NOMBRE_PG, _NOMBRE_SQLITE),
        *_c("familia", "activo"),
    ]),
    ("ana_v_ambitos_auditoria", "aud_ambitos", _c("organization_id", "id", "codigo", "nombre", "nivel",
                                                  "responsable_id", "activo")),
    ("ana_v_auditorias", "aud_auditorias", [
        *_c("organization_id", "id", "codigo", "titulo", "origen", "tipo", "ambito_id"),
        ("auditor_id", "t.auditor_usuario_id", "t.auditor_usuario_id"),
        *_c("nivel_lpa"),
        ("planificada", "(t.plan_id IS NOT NULL)", "(t.plan_id IS NOT NULL)"),
        *_c("estado", "semaforo", "nota", "conclusion", "ejecutor_externo", "sin_conexion", "fecha_prevista"),
        ("fecha_limite", "COALESCE(t.ventana_hasta, t.fecha_prevista)", "COALESCE(t.ventana_hasta, t.fecha_prevista)"),
        *_c("enviada_en", "cerrada_en"),
    ]),
    ("ana_v_hallazgos_auditoria", "aud_hallazgos", [
        *_c("organization_id", "id", "codigo", "titulo", "auditoria_id", "origen"),
        ("clasificacion", "t.tipo", "t.tipo"),
        *_c("critica", "estado"),
        ("destino", "COALESCE(t.destino, 'accion')", "COALESCE(t.destino, 'accion')"),
        *_c("fecha_limite"),
        ("creado_en", "t.created_at", "t.created_at"),
        *_c("cerrado_en"),
    ]),
    ("ana_v_acciones_auditoria", "aud_acciones", [
        *_c("organization_id", "id"),
        ("codigo", "(SELECT tk.code FROM tasks tk WHERE tk.id = t.task_id)",
         "(SELECT tk.code FROM tasks tk WHERE tk.id = t.task_id)"),
        *_c("hallazgo_id", "origen", "clase", "metodo", "estado", "responsable_id", "fecha_limite"),
        ("hecha_en", "t.hecho_en", "t.hecho_en"),
        ("verificada_en", "t.verificado_en", "t.verificado_en"),
        ("creado_en", "t.created_at", "t.created_at"),
    ]),
    ("ana_v_escalados_auditoria", "aud_escalados", _c("organization_id", "id", "evento", "entidad", "nivel",
                                                      "destinatario_id", "en", "resuelto_en")),
]


def ddl(dialecto: str) -> list[str]:
    """Las sentencias CREATE VIEW de las seis vistas (las mismas que `catalogo/vistas.ddl_de_vistas`)."""
    salida = []
    for vista, tabla, columnas in _VISTAS:
        indice = 1 if dialecto == "postgresql" else 2
        select = "SELECT\n  " + ",\n  ".join(f"{c[indice]} AS {c[0]}" for c in columnas) + f"\nFROM {tabla} t"
        if dialecto == "postgresql":
            salida.append(f"CREATE VIEW {vista} WITH (security_barrier = true) AS\n{select}\nWHERE {_FILTRO_PG}")
        else:
            salida.append(f"CREATE VIEW {vista} AS\n{select}")
    return salida


def upgrade() -> None:
    conexion = op.get_bind()
    dialecto = conexion.dialect.name
    for (vista, _tabla, _cols), sentencia in zip(_VISTAS, ddl(dialecto)):
        conexion.execute(text(f"DROP VIEW IF EXISTS {vista}"))
        conexion.execute(text(sentencia))
        if dialecto == "postgresql":
            # Solo constantes de este fichero (nada que venga de fuera).
            orden = f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{_ROL}') THEN "  # noqa: S608
            orden += f"EXECUTE 'GRANT SELECT ON {vista} TO {_ROL}'; END IF; END $$"
            conexion.execute(text(orden))


def downgrade() -> None:
    conexion = op.get_bind()
    for vista, _tabla, _cols in reversed(_VISTAS):
        conexion.execute(text(f"DROP VIEW IF EXISTS {vista}"))
