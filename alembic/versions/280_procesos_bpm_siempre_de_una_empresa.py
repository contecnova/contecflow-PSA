"""Procesos BPM siempre de una empresa: se retiran las plantillas globales (09-12-2026, PENDIENTE 38).

Decisión del usuario (docs/DECISIONES.md, 09-12-2026, opción a): todo proceso BPM pertenece a una empresa; no
existen procesos sin empresa. `bpmn_process_versions.organization_id` ya era NOT NULL, así que una plantilla
global (`bpmn_processes.organization_id IS NULL`) no podía tener versión: `POST /bpmn-processes/seed` con un
usuario sin empresa fallaba a medias al crear la primera versión.

Ida:

1. Cada fila de `bpmn_processes` sin empresa se copia (nueva id, mismos datos) a cada empresa que todavía no tiene
   un proceso con esa clave, junto con sus versiones (con la empresa de la copia). Si la global no tenía versiones
   (lo normal: no podía tenerlas), la copia recibe la versión 1 con un diagrama mínimo editable.
2. Lo que una empresa ya colgaba de la global pasa a su proceso (copia nueva o el suyo con la misma clave):
   `bpmn_instances` y `bpm_flujos_origen` (este último solo si la empresa no tiene ya un flujo para ese proceso).
3. Cada copia deja rastro en la cadena HMAC de `audit_logs` de su empresa (`CREATE bpmn_process`, metadata con la
   global de origen) y se encadena con `encadenar_existentes`.
4. Se borran las versiones y las filas globales; nada se pierde porque todo quedó copiado en su empresa.
5. Se retira el índice parcial `uq_bpmn_processes_key_global` y `organization_id` pasa a NOT NULL.

Configuración del producto, sin datos de personas (RGPD: sin impacto; `variables` de instancias no se tocan, solo
cambia su `process_id`). Sin empresas, las globales no tienen a quién ir y la migración para antes de borrar (no
se pierde nada en silencio).

Deshacer: `organization_id` vuelve a admitir NULL y se recrea el índice parcial. Las copias se quedan en cada
empresa (son datos válidos y con su rastro); las globales no se recrean porque el producto ya no las usa.

Compatible con SQLite y PostgreSQL. Idempotente (sin globales no hace nada).

Revision ID: 280_procesos_bpm_siempre_de_una_empresa
Revises: 274_auditorias_en_campo
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from xml.sax.saxutils import escape

import sqlalchemy as sa
from alembic import op

revision = "280_procesos_bpm_siempre_de_una_empresa"
down_revision = "274_auditorias_en_campo"
branch_labels = None
depends_on = None

TABLA = "bpmn_processes"
VERSIONES = "bpmn_process_versions"
INSTANCIAS = "bpmn_instances"
FLUJOS = "bpm_flujos_origen"
IDX_GLOBAL = "uq_bpmn_processes_key_global"
NOTA = "copiada de la plantilla global (migración 280)"


class MigracionParada(RuntimeError):
    pass


def _diagrama_vacio(nombre: str) -> str:
    """Diagrama mínimo (solo el evento de inicio), editable; copia congelada, sin importar la aplicación."""
    n = escape(nombre or "Proceso")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
        'xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" '
        'xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" '
        'id="Definitions_1" targetNamespace="http://bpmn.io/schema/bpmn">\n'
        f'  <bpmn:process id="Process_1" name="{n}" isExecutable="true">\n'
        '    <bpmn:startEvent id="StartEvent_1" name="Inicio" />\n'
        '  </bpmn:process>\n'
        '  <bpmndi:BPMNDiagram id="BPMNDiagram_1">\n'
        '    <bpmndi:BPMNPlane id="BPMNPlane_1" bpmnElement="Process_1">\n'
        '      <bpmndi:BPMNShape id="StartEvent_1_di" bpmnElement="StartEvent_1">\n'
        '        <dc:Bounds x="180" y="160" width="36" height="36" />\n'
        '      </bpmndi:BPMNShape>\n'
        '    </bpmndi:BPMNPlane>\n'
        '  </bpmndi:BPMNDiagram>\n'
        '</bpmn:definitions>\n'
    )


def _insertar(bind, tabla: str, fila: dict) -> None:
    cols = list(fila)
    bind.execute(sa.text(f"INSERT INTO {tabla} ({', '.join(cols)}) "  # noqa: S608 - tabla y columnas fijas
                         f"VALUES ({', '.join(':' + c for c in cols)})"), fila)


def _rastro(bind, columnas_audit: set, org: str, nueva: dict, global_id: str) -> None:
    fila = {"id": str(uuid.uuid4()), "organization_id": org, "user_id": None, "action": "CREATE",
            "resource": "bpmn_process", "resource_id": nueva["id"], "resource_name": (nueva.get("name") or "")[:255],
            "new_values": json.dumps({"key": nueva["key"], "category": nueva.get("category")}, ensure_ascii=False),
            "metadata": json.dumps({"migracion": revision, "plantilla_global": global_id}, ensure_ascii=False),
            "created_at": datetime.now(timezone.utc)}
    _insertar(bind, "audit_logs", {k: v for k, v in fila.items() if k in columnas_audit})


def _copiar_globales(bind, tablas: set) -> int:
    globales = [dict(f) for f in bind.execute(sa.text(
        f"SELECT * FROM {TABLA} WHERE organization_id IS NULL")).mappings()]  # noqa: S608
    if not globales:
        return 0
    orgs = [o for (o,) in bind.execute(sa.text("SELECT id FROM organizations"))]
    if not orgs:
        raise MigracionParada(f"280: hay {len(globales)} procesos BPM sin empresa y ninguna empresa a la que "
                              "copiarlos; crea una empresa y vuelve a migrar (no se borra nada sin copiarlo)")
    cols_version = {c["name"] for c in sa.inspect(bind).get_columns(VERSIONES)}
    cols_audit = {c["name"] for c in sa.inspect(bind).get_columns("audit_logs")} if "audit_logs" in tablas else set()
    copias = 0
    for g in globales:
        versiones = [dict(v) for v in bind.execute(sa.text(
            f"SELECT * FROM {VERSIONES} WHERE process_id = :p ORDER BY version"), {"p": g["id"]}).mappings()]  # noqa: S608
        for org in orgs:
            propio = bind.execute(sa.text(f"SELECT id FROM {TABLA} WHERE organization_id = :o AND key = :k"),  # noqa: S608
                                  {"o": org, "k": g["key"]}).first()
            if propio is not None:
                destino = propio[0]
            else:
                nueva = {**g, "id": str(uuid.uuid4()), "organization_id": org}
                _insertar(bind, TABLA, nueva)
                for v in versiones or [{"version": 1, "bpmn_xml": _diagrama_vacio(g.get("name")), "notes": NOTA,
                                        "is_published": False}]:
                    fila = {**v, "id": str(uuid.uuid4()), "process_id": nueva["id"], "organization_id": org}
                    if "created_at" in cols_version and not fila.get("created_at"):
                        fila["created_at"] = datetime.now(timezone.utc)
                    _insertar(bind, VERSIONES, {k: val for k, val in fila.items() if k in cols_version})
                if cols_audit:
                    _rastro(bind, cols_audit, org, nueva, g["id"])
                destino = nueva["id"]
                copias += 1
            if INSTANCIAS in tablas:
                bind.execute(sa.text(f"UPDATE {INSTANCIAS} SET process_id = :d "  # noqa: S608
                                     "WHERE process_id = :g AND organization_id = :o"),
                             {"d": destino, "g": g["id"], "o": org})
            if FLUJOS in tablas:
                bind.execute(sa.text(f"UPDATE {FLUJOS} SET process_id = :d WHERE process_id = :g "  # noqa: S608
                                     f"AND organization_id = :o AND NOT EXISTS (SELECT 1 FROM {FLUJOS} f2 "
                                     "WHERE f2.organization_id = :o AND f2.process_id = :d)"),
                             {"d": destino, "g": g["id"], "o": org})
    if cols_audit and "seq" in cols_audit and copias:
        from app.db.cadena_auditoria import encadenar_existentes
        encadenar_existentes(bind)
    ids = [g["id"] for g in globales]
    colgando = 0
    for tabla in (INSTANCIAS, FLUJOS):
        if tabla in tablas:
            colgando += sum(bind.execute(sa.text(f"SELECT COUNT(*) FROM {tabla} WHERE process_id = :p"),  # noqa: S608
                                         {"p": i}).scalar() or 0 for i in ids)
    if colgando:
        raise MigracionParada(f"280: quedan {colgando} filas colgando de procesos BPM globales; no se borran")
    for i in ids:
        bind.execute(sa.text(f"DELETE FROM {VERSIONES} WHERE process_id = :p"), {"p": i})  # noqa: S608
        bind.execute(sa.text(f"DELETE FROM {TABLA} WHERE id = :p"), {"p": i})  # noqa: S608
    return copias


def upgrade() -> None:
    bind = op.get_bind()
    tablas = set(sa.inspect(bind).get_table_names())
    if TABLA not in tablas:
        return
    _copiar_globales(bind, tablas)
    op.execute(f'DROP INDEX IF EXISTS "{IDX_GLOBAL}"')
    with op.batch_alter_table(TABLA) as batch:
        batch.alter_column("organization_id", existing_type=sa.String(36), nullable=False)


def downgrade() -> None:
    bind = op.get_bind()
    if TABLA not in sa.inspect(bind).get_table_names():
        return
    with op.batch_alter_table(TABLA) as batch:
        batch.alter_column("organization_id", existing_type=sa.String(36), nullable=True)
    op.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS "{IDX_GLOBAL}" ON "{TABLA}" ("key") '
               "WHERE organization_id IS NULL")
