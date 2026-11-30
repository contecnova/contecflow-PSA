"""Generador único de informes y un solo almacenamiento de programas (cierre de F5, 24-11-2026).

Docs: docs/MOTOR_ANALITICO.md §15 y docs/propuestas/MOTOR_ANALITICO.md §8 (decisión D4).

Esquema:
1. `report_definitions.clave` (String 120, índice) y `.definicion` (Text, JSON de bloques): la tabla
   pasa a ser el ÚNICO sitio de los informes guardados del generador (`data_source = "analitica"`).
2. `scheduled_reports`: `informe_clave`, `export_format`, `channels`, `teams_webhook`,
   `cron_expression`, `send_only_on_change`, `ultima_foto`, `last_diff`,
   `last_change_detected_at`, `error_count`, `updated_at`: los programas de entregas de BI pasan
   a ser filas (`report_type = "informe"`).

Datos (idempotente: cada copia mira si el destino ya existe; se puede volver a ejecutar):
a. `app_settings['bi.delivery.schedules']` (JSON por empresa) → filas de `scheduled_reports` con el
   MISMO id; la foto `bi.delivery.snapshot.<id>` → `ultima_foto`. El preset se traduce a la clave del
   informe de sistema (alias de `app/data/analitica/informes.yaml`).
b. `bi.report_builder_v2.custom_presets` → personalización de la empresa (`is_system`, `clave` del
   informe de sistema; la personalización original en `definicion.origen`).
c. `bi.report_builder_v2.templates` y `.layouts` → informes guardados públicos de la empresa (con
   `definicion.diseno` y los bloques del preset que usaban).
d. `report_templates:<usuario>` (constructor de entidades) → informes guardados privados de la
   persona, con la métrica base de la entidad, la plantilla original en `definicion.origen` y
   `revisar = true` (una plantilla de filas no tiene equivalente exacto en métricas).
e. `report_definitions` antiguas (catálogo de facturación) → informes del generador en la misma fila
   (`data_source = "analitica"`, origen y `revisar`); si tenían envío (`schedule_cron` + correos),
   un programa en `scheduled_reports` (id derivado, idempotente) y se vacían esos dos campos.
f. «Vistas» guardadas por la colaboración duplicada retirada (`dashboard_versions` sin
   `created_by_id` y con `is_public` en `config`) → `app_settings['bi.phase3.shared_views']`
   (por id; las filas de origen se quedan como versiones).
g. Comprueba que todo programa de (a) tiene su fila; si no, PARA sin borrar. Después borra las claves
   ya copiadas (`bi.delivery.schedules`, `bi.delivery.snapshot.*`, `bi.report_builder_v2.*`,
   `report_templates:*`) y las reglas sin uso de la retirada «entrega condicional»
   (`bi.cond_delivery.*`, anunciado en la 219).

No toca el registro de auditoría ni `bi.delivery.log` (registro de ejecuciones, se queda).
Compatible con SQLite y PostgreSQL.

Deshacer: quita las columnas nuevas. No devuelve los JSON a `app_settings` (los programas e informes
migrados se pierden con las columnas; restaurar desde copia si hiciera falta).

Revision ID: 221_informes_y_programas_unicos
Revises: 220_acceso_de_superadmin
"""
import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "221_informes_y_programas_unicos"
down_revision = "220_acceso_de_superadmin"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.221")

COLUMNAS_INFORME = (("clave", sa.String(120)), ("definicion", sa.Text()))
COLUMNAS_PROGRAMA = (
    ("informe_clave", sa.String(120)), ("export_format", sa.String(10)), ("channels", sa.Text()),
    ("teams_webhook", sa.String(500)), ("cron_expression", sa.String(100)),
    ("send_only_on_change", sa.Boolean()), ("ultima_foto", sa.Text()), ("last_diff", sa.Text()),
    ("last_change_detected_at", sa.DateTime(timezone=True)), ("error_count", sa.Integer()),
    ("updated_at", sa.DateTime(timezone=True)),
)

#: Métrica base de cada entidad del constructor de entidades retirado (d).
METRICA_DE_ENTIDAD = {
    "projects": "projects_by_status", "tasks": "tasks_by_status", "imputations": "hours_by_project",
    "users": "hours_by_person", "expenses": "expenses_by_project", "sprints": "sprint_velocity",
    "tickets": "tickets_by_status", "opportunities": "pipeline_by_stage", "contracts": "contracts_by_status",
    "risks": "risks_by_level", "absences": "absences_by_type", "timesheets": "timesheets_approval_rate",
    "milestones": "milestones_on_time_rate", "deliverables": "deliverables_status",
    "clients": "clients_by_industry", "problems": "tickets_by_type", "kb_articles": "tickets_by_type",
}
#: Métrica base de cada fuente del catálogo de facturación retirado (e).
METRICA_DE_FUENTE = {
    "projects": "projects_by_status", "imputations": "hours_by_project", "tickets": "tickets_by_status",
    "expenses": "expenses_by_project", "capacity": "load_by_week", "skills": "certifications_by_user",
    "pipeline": "pipeline_by_stage", "timesheets": "hours_by_project",
}
CATEGORIA_DE_FACTURACION = {"financial": "finanzas", "utilization": "recursos", "delivery": "entrega",
                            "itsm": "service_desk"}


def _ahora():
    return datetime.now(timezone.utc)


def _tablas() -> set:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _columnas(tabla: str) -> set:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(tabla)}


def _cargar(texto, defecto):
    try:
        valor = json.loads(texto) if texto else defecto
    except (TypeError, ValueError):
        return defecto
    return defecto if valor is None else valor


def _informes_de_sistema() -> tuple[dict, dict]:
    """(clave → bloques, alias → clave) leído de la semilla, sin importar la aplicación."""
    import yaml
    ruta = Path(__file__).resolve().parents[2] / "app" / "data" / "analitica" / "informes.yaml"
    with open(ruta, encoding="utf-8") as f:
        informes = (yaml.safe_load(f) or {}).get("informes") or []
    bloques, alias = {}, {}
    for i in informes:
        bloques[i["clave"]] = i.get("bloques") or []
        alias[i["clave"]] = i["clave"]
        for a in i.get("alias") or []:
            alias[a] = i["clave"]
    return bloques, alias


def _ajustes(bind, condicion: str, params: dict) -> list:
    return bind.execute(sa.text(f"SELECT id, organization_id, key, value FROM app_settings WHERE {condicion}"),
                        params).fetchall()


def _existe(bind, tabla: str, ident: str) -> bool:
    return bind.execute(sa.text(f"SELECT 1 FROM {tabla} WHERE id = :id"), {"id": ident}).first() is not None


def _insertar_informe(bind, *, ident, org, nombre, descripcion, categoria, grafico, publico, sistema, clave,
                      definicion, creado_por=None) -> None:
    if _existe(bind, "report_definitions", ident):
        return
    bind.execute(sa.text(
        "INSERT INTO report_definitions (id, organization_id, name, description, category, icon, is_public, "
        "is_system, data_source, chart_type, sort_dir, clave, definicion, created_by, created_at) VALUES "
        "(:id, :org, :nombre, :descripcion, :categoria, :icono, :publico, :sistema, 'analitica', :grafico, 'desc', "
        ":clave, :definicion, :creado_por, :ahora)"),
        {"id": ident, "org": org, "nombre": (nombre or "Informe")[:255], "descripcion": (descripcion or "")[:500],
         "categoria": categoria, "icono": "", "publico": bool(publico), "sistema": bool(sistema),
         "grafico": (grafico or "table")[:30], "clave": clave, "definicion": json.dumps(definicion, ensure_ascii=False),
         "creado_por": creado_por, "ahora": _ahora()})


def _id_derivado(*partes) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "contecflow:221:" + ":".join(str(p) for p in partes)))


# ── a. Programas de entregas de BI → scheduled_reports ───────────────────────

def _insertar_programa(bind, *, ident, org, s: dict, clave: str, foto) -> None:
    if _existe(bind, "scheduled_reports", ident):
        return
    bind.execute(sa.text(
        "INSERT INTO scheduled_reports (id, organization_id, name, frequency, recipients, is_active, include_pdf, "
        "filters_json, report_type, recipients_extra, slack_webhook, teams_webhook, informe_clave, export_format, "
        "channels, cron_expression, send_only_on_change, ultima_foto, last_diff, last_change_detected_at, "
        "last_run_at, last_status, error_count, created_by, created_at, updated_at) VALUES "
        "(:id, :org, :nombre, :frecuencia, :destinatarios, :activo, :pdf, '{}', 'informe', '[]', :slack, :teams, "
        ":clave, :formato, :canales, :cron, :solo_si_cambia, :foto, :diff, :cambio, :ultima, :estado, :errores, "
        ":creado_por, :creado, :actualizado)"),
        {"id": ident, "org": org, "nombre": (s.get("name") or clave)[:255], "frecuencia": s.get("frequency") or "daily",
         "destinatarios": json.dumps(s.get("recipients") or []), "activo": bool(s.get("is_active", True)),
         "pdf": False, "slack": s.get("slack_webhook_url"), "teams": s.get("teams_webhook_url"), "clave": clave,
         "formato": s.get("export_format") or "xlsx", "canales": json.dumps(s.get("channels") or []),
         "cron": s.get("cron_expression"), "solo_si_cambia": bool(s.get("send_only_on_change")),
         "foto": json.dumps(foto) if foto else None,
         "diff": json.dumps(s.get("last_diff")) if s.get("last_diff") else None,
         "cambio": s.get("last_change_detected_at"), "ultima": s.get("last_run_at"), "estado": s.get("last_status"),
         "errores": int(s.get("error_count") or 0), "creado_por": s.get("created_by"),
         "creado": s.get("created_at") or _ahora(), "actualizado": s.get("updated_at")})


def _mover_programas(bind, alias: dict) -> set:
    esperados = set()
    for fila in _ajustes(bind, "key = 'bi.delivery.schedules'", {}):
        if not fila.organization_id:
            logger.warning("221: programas de BI sin empresa (%s): se descartan", fila.id)
            continue
        for s in (_cargar(fila.value, {}) or {}).values():
            if not isinstance(s, dict) or not s.get("id"):
                continue
            preset = s.get("report_preset_id") or ""
            foto = _ajustes(bind, "key = :k AND organization_id = :o",
                            {"k": f"bi.delivery.snapshot.{s['id']}", "o": fila.organization_id})
            _insertar_programa(bind, ident=s["id"], org=fila.organization_id, s=s, clave=alias.get(preset, preset),
                               foto=_cargar(foto[0].value, None) if foto else None)
            esperados.add(s["id"])
    return esperados


# ── b–d. Presets, plantillas, diseños y plantillas de entidades → informes ──

def _mover_presets(bind, bloques: dict, alias: dict) -> None:
    for fila in _ajustes(bind, "key = 'bi.report_builder_v2.custom_presets'", {}):
        if not fila.organization_id:
            continue
        for preset, cambios in (_cargar(fila.value, {}) or {}).items():
            clave = alias.get(preset)
            if not clave or not isinstance(cambios, dict):
                continue
            ya = bind.execute(sa.text("SELECT 1 FROM report_definitions WHERE organization_id = :o AND clave = :c "
                                      "AND is_system = :s"), {"o": fila.organization_id, "c": clave, "s": True}).first()
            if ya:
                continue
            _insertar_informe(bind, ident=_id_derivado("preset", fila.organization_id, clave), org=fila.organization_id,
                              nombre=cambios.get("name"), descripcion="", categoria="otros", grafico=None,
                              publico=True, sistema=True, clave=clave,
                              definicion={"bloques": [], "origen": {"constructor": "bi_report_builder_v2",
                                                                    "personalizacion": cambios}})
    for fila in _ajustes(bind, "key = 'bi.report_builder_v2.templates'", {}):
        if not fila.organization_id:
            continue
        for t in (_cargar(fila.value, {}) or {}).values():
            if not isinstance(t, dict) or not t.get("id"):
                continue
            clave = alias.get(t.get("preset_id") or "")
            _insertar_informe(bind, ident=t["id"], org=fila.organization_id, nombre=t.get("name"),
                              descripcion=t.get("description"), categoria="panel", grafico=None, publico=True,
                              sistema=False, clave=t["id"],
                              definicion={"bloques": bloques.get(clave, []), "diseno": t.get("layout") or [],
                                          "revisar": not clave,
                                          "origen": {"constructor": "bi_report_builder_v2", "plantilla": t}})
    for fila in _ajustes(bind, "key = 'bi.report_builder_v2.layouts'", {}):
        if not fila.organization_id:
            continue
        for clave_panel, d in (_cargar(fila.value, {}) or {}).items():
            if not isinstance(d, dict):
                continue
            usados = []
            for c in d.get("components") or []:
                clave = alias.get((c or {}).get("preset_id") or "")
                if clave and clave not in usados:
                    usados.append(clave)
            ident = _id_derivado("layout", fila.organization_id, clave_panel)
            _insertar_informe(bind, ident=ident, org=fila.organization_id, nombre=clave_panel, descripcion="",
                              categoria="panel", grafico=None, publico=True, sistema=False, clave=ident,
                              definicion={"bloques": [b for c in usados for b in bloques.get(c, [])][:12],
                                          "diseno": d.get("components") or [], "revisar": not usados,
                                          "origen": {"constructor": "bi_report_builder_v2", "diseno": clave_panel}})


def _mover_plantillas_de_entidades(bind) -> None:
    for fila in _ajustes(bind, "key LIKE 'report_templates:%'", {}):
        usuario = fila.key.split(":", 1)[1]
        org = fila.organization_id or (bind.execute(sa.text("SELECT organization_id FROM users WHERE id = :u"),
                                                    {"u": usuario}).scalar())
        if not org:
            logger.warning("221: plantillas de informe de %s sin empresa: se descartan", usuario)
            continue
        for i, t in enumerate(_cargar(fila.value, []) or []):
            if not isinstance(t, dict):
                continue
            consulta = t.get("query") or {}
            metrica = METRICA_DE_ENTIDAD.get(consulta.get("entity") or "")
            ident = str(t.get("id") or _id_derivado("plantilla", usuario, i))
            _insertar_informe(bind, ident=ident if len(ident) <= 36 else _id_derivado("plantilla", ident), org=org,
                              nombre=t.get("name"), descripcion="", categoria="otros", grafico="table", publico=False,
                              sistema=False, clave=None, creado_por=usuario,
                              definicion={"bloques": [{"metrica": metrica, "dimensiones": [], "periodo": "sin_periodo",
                                                       "limite": 0}] if metrica else [],
                                          "revisar": True, "origen": {"constructor": "report_builder", "plantilla": t}})


# ── e. Definiciones del catálogo de facturación ──────────────────────────────

def _convertir_definiciones(bind) -> None:
    filas = bind.execute(sa.text(
        "SELECT id, organization_id, name, category, data_source, filters, columns, group_by, chart_type, chart_x, "
        "chart_y, schedule_cron, schedule_emails, created_by FROM report_definitions "
        "WHERE data_source IS NULL OR data_source <> 'analitica'")).fetchall()
    for f in filas:
        metrica = METRICA_DE_FUENTE.get(f.data_source or "")
        definicion = {"bloques": [{"metrica": metrica, "dimensiones": [], "periodo": "ultimos_12_meses", "limite": 0}]
                      if metrica else [], "revisar": True,
                      "origen": {"constructor": "catalogo_facturacion", "data_source": f.data_source,
                                 "filters": _cargar(f.filters, None), "columns": _cargar(f.columns, None),
                                 "group_by": f.group_by, "chart_x": f.chart_x, "chart_y": f.chart_y}}
        correos = _cargar(f.schedule_emails, []) or []
        if f.schedule_cron and correos and metrica:
            _insertar_programa(bind, ident=_id_derivado("envio", f.id), org=f.organization_id,
                               s={"name": f.name, "frequency": "daily", "recipients": correos, "is_active": True,
                                  "channels": ["email"], "export_format": "pdf", "cron_expression": f.schedule_cron,
                                  "created_by": f.created_by},
                               clave=f.id, foto=None)
        bind.execute(sa.text(
            "UPDATE report_definitions SET data_source = 'analitica', clave = :clave, definicion = :d, "
            "category = :cat, schedule_cron = NULL, schedule_emails = NULL WHERE id = :id"),
            {"clave": f.id, "d": json.dumps(definicion, ensure_ascii=False),
             "cat": CATEGORIA_DE_FACTURACION.get(f.category or "", "otros"), "id": f.id})


# ── f. Vistas de la colaboración duplicada → vistas compartidas ──────────────

def _mover_vistas(bind) -> None:
    if "dashboard_versions" not in _tablas():
        return
    filas = bind.execute(sa.text(
        "SELECT id, organization_id, dashboard_key, config, change_log, created_by_name, created_at "
        "FROM dashboard_versions WHERE created_by_id IS NULL")).fetchall()
    por_empresa: dict = {}
    for f in filas:
        config = _cargar(f.config, {})
        if not isinstance(config, dict) or "is_public" not in config:
            continue
        por_empresa.setdefault(f.organization_id, []).append((f, config))
    for org, vistas in por_empresa.items():
        ajuste = _ajustes(bind, "key = 'bi.phase3.shared_views' AND organization_id = :o", {"o": org})
        lista = _cargar(ajuste[0].value, []) if ajuste else []
        ids = {v.get("id") for v in lista if isinstance(v, dict)}
        for f, config in vistas:
            if f.id in ids:
                continue
            nombre_usuario = bind.execute(sa.text("SELECT full_name FROM users WHERE id = :u"),
                                          {"u": f.created_by_name}).scalar() if f.created_by_name else None
            creado = f.created_at.isoformat() if hasattr(f.created_at, "isoformat") else f.created_at
            lista.append({"id": f.id, "name": config.get("name") or f.change_log, "dashboard_key": f.dashboard_key,
                          "filters": config.get("filters") or {}, "active": True, "created_at": creado,
                          "created_by_id": f.created_by_name, "created_by_name": nombre_usuario or f.created_by_name})
        valor = json.dumps(lista, ensure_ascii=False)
        if ajuste:
            bind.execute(sa.text("UPDATE app_settings SET value = :v WHERE id = :id"), {"v": valor, "id": ajuste[0].id})
        else:
            bind.execute(sa.text("INSERT INTO app_settings (id, organization_id, key, value, description) VALUES "
                                 "(:id, :o, 'bi.phase3.shared_views', :v, 'BI shared views (JSON)')"),
                         {"id": str(uuid.uuid4()), "o": org, "v": valor})


# ── g. Comprobación y limpieza ────────────────────────────────────────────────

def _comprobar_y_limpiar(bind, esperados: set) -> None:
    faltan = [i for i in esperados if not _existe(bind, "scheduled_reports", i)]
    if faltan:
        raise RuntimeError(f"221: {len(faltan)} programas de BI sin fila en scheduled_reports; no se borra nada")
    borradas = 0
    for condicion in ("key = 'bi.delivery.schedules'", "key LIKE 'bi.delivery.snapshot.%'",
                      "key LIKE 'bi.report_builder_v2.%'", "key LIKE 'report_templates:%'",
                      "key LIKE 'bi.cond_delivery.%'"):
        borradas += bind.execute(sa.text(f"DELETE FROM app_settings WHERE {condicion}")).rowcount or 0
    logger.info("221: %d claves de app_settings copiadas y borradas", borradas)


def upgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas()
    if "report_definitions" in tablas:
        existentes = _columnas("report_definitions")
        for nombre, tipo in COLUMNAS_INFORME:
            if nombre not in existentes:
                op.add_column("report_definitions", sa.Column(nombre, tipo, nullable=True))
        indices = {i["name"] for i in sa.inspect(bind).get_indexes("report_definitions")}
        if "ix_report_definitions_clave" not in indices:
            op.create_index("ix_report_definitions_clave", "report_definitions", ["clave"])
    if "scheduled_reports" in tablas:
        existentes = _columnas("scheduled_reports")
        for nombre, tipo in COLUMNAS_PROGRAMA:
            if nombre not in existentes:
                op.add_column("scheduled_reports", sa.Column(nombre, tipo, nullable=True))
        indices = {i["name"] for i in sa.inspect(bind).get_indexes("scheduled_reports")}
        if "ix_scheduled_reports_informe_clave" not in indices:
            op.create_index("ix_scheduled_reports_informe_clave", "scheduled_reports", ["informe_clave"])
    if not {"report_definitions", "scheduled_reports", "app_settings"} <= tablas:
        return
    bloques, alias = _informes_de_sistema()
    esperados = _mover_programas(bind, alias)
    _mover_presets(bind, bloques, alias)
    _mover_plantillas_de_entidades(bind)
    _convertir_definiciones(bind)
    _mover_vistas(bind)
    _comprobar_y_limpiar(bind, esperados)


def downgrade() -> None:
    tablas = _tablas()
    if "scheduled_reports" in tablas:
        indices = {i["name"] for i in sa.inspect(op.get_bind()).get_indexes("scheduled_reports")}
        if "ix_scheduled_reports_informe_clave" in indices:
            op.drop_index("ix_scheduled_reports_informe_clave", table_name="scheduled_reports")
        existentes = _columnas("scheduled_reports")
        with op.batch_alter_table("scheduled_reports") as t:
            for nombre, _ in COLUMNAS_PROGRAMA:
                if nombre in existentes:
                    t.drop_column(nombre)
    if "report_definitions" in tablas:
        indices = {i["name"] for i in sa.inspect(op.get_bind()).get_indexes("report_definitions")}
        if "ix_report_definitions_clave" in indices:
            op.drop_index("ix_report_definitions_clave", table_name="report_definitions")
        existentes = _columnas("report_definitions")
        with op.batch_alter_table("report_definitions") as t:
            for nombre, _ in COLUMNAS_INFORME:
                if nombre in existentes:
                    t.drop_column(nombre)
