"""Guardianes estructurales del aislamiento entre empresas (revisión multitenant 29-11-2026).

Docs: docs/seguridad/multitenant.md («Lo que no puede volver»).

El filtro de empresa vive en la sesión ORM (`app/db/session.py`). Tres puertas de
atrás que el filtro no ve, y que aquí no pueden crecer sin una decisión escrita:

1. **SQL a mano** (`sqlalchemy.text`, `exec_driver_sql`, `raw_connection` y `x.execute("…")`/`x.execute(f"…")`
   del controlador, DuckDB o sqlite3; PENDIENTE 94): no pasa por el filtro ORM. Debajo queda RLS en
   Postgres, pero en SQLite nada. Cada fichero que lo usa está en la lista con su motivo.
2. **`sin_filtro_de_tenant`**: la lectura declarada entre empresas. Cada fichero tiene
   su cuota (cuántos bloques) y su motivo; una más, o un fichero nuevo, falla aquí.
3. **Ficheros**: el nombre que manda el usuario nunca llega en bruto a la clave de
   almacenamiento, y la clave lleva la empresa.

Y dos del navegador: el service worker no guarda respuestas de la API, y el portal de
clientes vacía la caché al salir.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
APP = RAIZ / "app"

_ESQUEMA = "DDL, índices o metadatos del esquema; no lee filas de empresa"
_CERROJO = "solo `pg_advisory_xact_lock` (cerrojo transaccional); no lee filas"

#: Fichero (relativo a app/) -> por qué usa SQL a mano. Revisado el 29-11-2026.
SQL_A_MANO_PERMITIDO: dict[str, str] = {
    "db/rls.py": "crea las políticas RLS y el rol de aplicación (dueño del esquema)",
    "db/auditoria_inmutable.py": "disparadores del registro inmutable y permisos de purga POR empresa (`:o`)",
    "db/cadena_auditoria.py": "cabeza de la cadena de hash de auditoría, por empresa (`:org`), con `app.tenant` vacío a propósito",
    "db/estadisticas.py": "ANALYZE de todo el esquema tras la siembra (PENDIENTE 78): mantenimiento, sin leer ni escribir filas",
    "db/tiempos_limite.py": ("tiempos límite de la transacción con `set_config(..., true)` (PENDIENTE 100): sin leer ni "
                             "escribir filas de ninguna empresa"),
    "db/mantenimiento.py": ("mantenimiento de la base (PENDIENTE 79, pieza 7): catálogo (`pg_class`, `pg_stats`), parámetros de autovacuum, REINDEX y tamaños por tabla; nunca lee ni escribe filas de una empresa"),
    "db/particiones.py": ("particiones por tiempo (PENDIENTE 79, migración 372): esquema con el dueño; la retención por "
                          "particiones cuenta filas POR empresa y aplica la política y el bloqueo legal de cada una"),
    "db/migrate_to_pg.py":"migración SQLite→Postgres de un despliegue entero (script de operador)",
    "db/seed_parts/service_desk.py": "siembra de demostración: fija `created_at` de un ticket por id",
    "db/seed_parts/historia/p80_proyecto_contecflow.py": ("siembra de demostración (PENDIENTE 77): actualiza importes "
        "del proyecto, contrato y actas por id del propio proyecto, y lee tipos de documento con `organization_id = :o`"),
    # PENDIENTE 74 (13-12-2026): la siembra de 10 años inserta y completa por lotes con SQL (cientos de miles de filas);
    # solo fuera de producción (`exigir_entorno_no_productivo`) y siempre acotada por `organization_id` de la empresa
    # que siembra (contrato en historia/LEEME.md). Cubre los módulos p62-p90, p985, p986 y los auxiliares.
    "db/seed_parts/historia/": ("siembra de demostración de 10 años por lotes, fuera de producción y acotada por "
                                "`organization_id` (historia/LEEME.md)"),
    "db/solo_uno.py": "solo `pg_try_advisory_lock`/`pg_advisory_unlock` (cerrojo de arranque); no lee filas",
    "main.py": "`SELECT 1` de salud de la base",
    "models/imputation.py": "`postgresql_where` de un índice parcial (" + _ESQUEMA + ")",
    "models/financial.py": "`postgresql_where`/`sqlite_where` del índice parcial de hojas pendientes (" + _ESQUEMA + ")",
    "models/avisos.py": "`postgresql_where`/`sqlite_where` del índice parcial de avisos sin leer (PENDIENTE 79, " + _ESQUEMA + ")",
    "models/service_desk/tickets.py": "`postgresql_where`/`sqlite_where` del índice parcial de tickets abiertos (PENDIENTE 79, " + _ESQUEMA + ")",
    "models/task.py": "`postgresql_where`/`sqlite_where` del índice parcial de tareas abiertas (PENDIENTE 79, " + _ESQUEMA + ")",
    "models/marketplace.py": "`postgresql_where` de un índice parcial (" + _ESQUEMA + ")",
    "models/revenue.py": "`postgresql_where` de un índice parcial (" + _ESQUEMA + ")",
    # Revisados el 01-12-2026 (prueba general): índices parciales de la ronda (D-29, D-16, D-17).
    "models/custom_fields.py": "`postgresql_where`/`sqlite_where` de un índice parcial (" + _ESQUEMA + ")",
    "models/settings.py": "`postgresql_where`/`sqlite_where` de los únicos parciales de credenciales (" + _ESQUEMA + ")",
    "models/webhooks_entrantes.py": "`postgresql_where`/`sqlite_where` de un índice parcial (" + _ESQUEMA + ")",
    "services/conocimiento/vectores_pg.py": "pgvector y texto por idioma (PostgreSQL): DDL de columna e índices y UPDATE "
                                           "por id de los fragmentos que el índice acaba de escribir (de la empresa); "
                                           "la búsqueda va por el ORM filtrado",
    "services/abac.py": "`order_by(text('deny_count DESC'))` sobre una consulta ORM ya filtrada",
    "services/security_observability/analitica.py": "`order_by(text('total DESC'))` sobre una consulta ORM ya filtrada",
    "services/collaboration/_search.py": "`to_tsvector @@ plainto_tsquery` como filtro de una consulta ORM ya filtrada por empresa",
    "services/collaboration/_audit.py": _CERROJO,
    "services/imputation_service/alta.py": _CERROJO,
    "services/imputation_service/cronometro.py": _CERROJO,
    "services/key_management.py": _CERROJO + " (llavero JWT global)",
    "services/service_desk/status_compat.py": "reparación de estados antiguos; con `org_id` acota `AND organization_id = :org` "
                                              "(sin llamadas en producción)",
    # PENDIENTE 94 (21-12-2026): el motor analítico, fichero a fichero (antes la carpeta entera, «en construcción»).
    # Revisado leyendo el código: todo el SQL va con la empresa en la consulta, en `app.tenant` o en su fichero.
    "services/analitica/catalogo/vistas.py": ("DDL de las vistas `ana_v_*` (en Postgres filtran por `app.tenant`; sin "
                                              "empresa no devuelven filas) y del rol de solo lectura (" + _ESQUEMA + ")"),
    "services/analitica/sql/sesion.py": ("ejecuta SQL YA validado por `sql/politica.py`, que envuelve CADA referencia a "
                                         "una vista con `organization_id = '<empresa>'`; además `app.tenant` de la "
                                         "empresa, solo lectura, `SET LOCAL ROLE contecflow_analitica` y tiempo máximo "
                                         "(en SQLite `PRAGMA query_only`)"),
    "services/analitica/sql/coste.py": ("`EXPLAIN (FORMAT JSON)` del SQL ya validado, en la transacción de "
                                        "`sql/sesion.py` (empresa en `app.tenant`); no lee filas"),
    "services/analitica/motor/almacen.py": ("almacén DuckDB POR empresa (un fichero por `organization_id` validado con "
                                            "`empresa_valida`): DDL y carga de sus tablas; la carga lee de las vistas "
                                            "con `WHERE organization_id = :org` y `app.tenant`, en solo lectura"),
    # PENDIENTE 94: lo que el detector ampliado (`exec_driver_sql`, `raw_connection`, `execute("…")`) encontró.
    "db/lectura.py": ("réplica de lectura: `PRAGMA query_only` (SQLite), su retraso (`pg_last_xact_replay_timestamp`) "
                      "y `SET TRANSACTION READ ONLY`; no lee filas de empresa"),
    "db/session.py": "PRAGMAs de SQLite al conectar (claves foráneas, WAL, caché); no lee filas",
    "services/billing_reports_service/_comun.py": ("solo `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE` (escrituras "
                                                   "financieras); no lee filas"),
    "services/bi_data_versioning_service.py": ("DuckDB EN MEMORIA para comparar dos versiones de un conjunto ya leídas "
                                               "de la empresa (`get_version_data(db, org_id, …)`); no toca la base"),
}

_SQL_DEL_CONTROLADOR = frozenset({"exec_driver_sql", "raw_connection"})
_EJECUTAN_TEXTO = frozenset({"execute", "executemany", "executescript"})

def _es_text(nodo: ast.AST) -> bool:
    """¿Importa `text` de SQLAlchemy o usa `sqlalchemy.text`/`sa.text`?"""
    if isinstance(nodo, ast.ImportFrom) and (nodo.module or "").startswith("sqlalchemy"):
        return any(a.name == "text" for a in nodo.names)
    return (isinstance(nodo, ast.Attribute) and nodo.attr == "text" and isinstance(nodo.value, ast.Name)
            and nodo.value.id in ("sa", "sqlalchemy"))


def _es_sql_del_controlador(nodo: ast.AST) -> bool:
    """`exec_driver_sql(…)`, `raw_connection()` o `x.execute("…")`/`x.execute(f"…")` (cursor, DuckDB, sqlite3)."""
    if not (isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute)):
        return False
    if nodo.func.attr in _SQL_DEL_CONTROLADOR:
        return True
    primero = nodo.args[0] if nodo.args else None
    return nodo.func.attr in _EJECUTAN_TEXTO and (isinstance(primero, ast.JoinedStr) or (
        isinstance(primero, ast.Constant) and isinstance(primero.value, str)))


def _usa_text(fuente: str) -> bool:
    """¿Escribe SQL a mano? `text` de SQLAlchemy o SQL directo al controlador (por AST; PENDIENTE 94)."""
    try:
        arbol = ast.parse(fuente)
    except SyntaxError:
        return False
    return any(_es_text(nodo) or _es_sql_del_controlador(nodo) for nodo in ast.walk(arbol))


def test_el_detector_de_sql_a_mano_ve_las_tres_formas():
    """PENDIENTE 94: antes solo veía `text()`; `exec_driver_sql`, `raw_connection` y DuckDB pasaban sin mirar."""
    for fuente in ("from sqlalchemy import text", "c.exec_driver_sql('SET x')", "e.raw_connection()",
                   "conexion.execute(f'DELETE FROM {t}')", "cur.execute('PRAGMA query_only = ON')"):
        assert _usa_text(fuente), fuente
    for fuente in ("db.execute(select(X))", "conexion.execute(sql)", "x.text"):
        assert not _usa_text(fuente), fuente


def _rel(ruta: Path) -> str:
    return ruta.relative_to(APP).as_posix()


def _permitido(rel: str, lista: dict) -> bool:
    return rel in lista or any(k.endswith("/") and rel.startswith(k) for k in lista)


def test_el_sql_a_mano_solo_donde_hay_motivo_escrito():
    nuevos = sorted(_rel(p) for p in APP.rglob("*.py")
                    if _usa_text(p.read_text(encoding="utf-8", errors="ignore"))
                    and not _permitido(_rel(p), SQL_A_MANO_PERMITIDO))
    assert not nuevos, (
        "SQL a mano (`sqlalchemy.text`) fuera de la lista blanca: no pasa por el filtro de empresa. "
        "Usa el ORM o, si de verdad hace falta, acota por `organization_id` y añade el fichero a "
        f"SQL_A_MANO_PERMITIDO con su motivo: {nuevos}")


def test_la_lista_de_sql_a_mano_no_tiene_entradas_muertas():
    muertas = [k for k in SQL_A_MANO_PERMITIDO
               if not k.endswith("/") and not (APP / k).exists()]
    assert not muertas, f"Entradas de SQL_A_MANO_PERMITIDO sin fichero: {muertas}"


# ── sin_filtro_de_tenant: cuota por fichero ─────────────────────────────────

_PERSONA = "filas de UNA persona (sus sesiones, dispositivos, contraseñas) que puede pertenecer a varias empresas"
_RECORRE = "recorre empresas para trabajar después en cada una con `con_empresa` o acotando por `organization_id`"
_ACOTADO = "lectura entre empresas acotada en la misma consulta por `organization_id == org` explícito"
_ENTRADA = "resolver la empresa ANTES de publicarla (webhook, token, enlace firmado)"
_GLOBAL = "valores globales (NULL) junto a los de la empresa, que el filtro esconde en esa tabla"
_RGPD = "supresión, exportación o baja de una persona o empresa (RGPD, baja de empresa)"
_PLATAFORMA = "métrica o tarea de plataforma (superadmin o arranque), sin datos de empresa en la salida"

#: Fichero -> (bloques permitidos, motivo). Revisado uno a uno el 29-11-2026.
SIN_FILTRO_PERMITIDO: dict[str, tuple[int, str]] = {
    "api/v1/endpoints/analytics.py": (1, "carga OLAP de todas las empresas; los totales solo los ve el superadmin"),
    "core/metricas_empresa.py": (1, _PLATAFORMA),
    "core/metricas_negocio.py": (1, _PLATAFORMA),
    "core/modulos.py": (1, "rol personalizado del usuario acotado por `organization_id == org` activa"),
    "db/bloqueo_legal.py": (1, _RGPD),
    # PENDIENTE 77: la demo activa la actualización de tipos del BCE (ajuste global, fila con organization_id NULL).
    "db/seed_parts/historia/p12_tipos_bce.py": (1, _GLOBAL),
    "db/cadena_auditoria.py": (2, "cadena de hash por empresa (`organization_id` explícito)"),
    "db/cuaderno_baja.py": (2, _RGPD),
    "db/cuaderno_borrado.py": (1, _RGPD),
    "db/revocar_al_desactivar.py": (1, "al desactivar una empresa, revoca sus sesiones (acotado a esa empresa)"),
    "db/session.py": (2, "definición y documentación de `sin_filtro_de_tenant`"),
    "services/advanced_config_service/semillas.py": (2, _RECORRE),
    "services/ai_provider_service/gasto.py": (2, _ACOTADO),
    "services/alm_uso/conexiones.py": (1, _ACOTADO),
    # PENDIENTE 94 (21-12-2026): el motor analítico, fichero a fichero con su cuenta real (antes 99 para la carpeta).
    "services/analitica/catalogo/semilla.py": (1, _RECORRE + " (sincronizar el catálogo de cada empresa)"),
    "services/analitica/gobierno/rgpd.py": (2, _RGPD + " (conversaciones, preguntas y valoraciones del motor)"),
    "services/analitica/pregunta/ia.py": (1, _ACOTADO + " (uso de IA del motor de la empresa)"),
    "services/analitica/pregunta/limites.py": (1, _ACOTADO + " (gasto de IA del motor del día de la empresa)"),
    "services/approval_engine/por_correo.py": (1, _ENTRADA),
    "services/ask_banco.py": (1, _ACOTADO),
    "services/ask_memoria.py": (1, _RGPD + " (conversaciones de la persona)"),
    "services/auth_service/sesiones_y_usuarios.py": (1, _PERSONA),
    "services/baja_de_empresa_service.py": (3, _RGPD),
    "services/bpmn_process_service.py": (1, _RECORRE),
    "services/certificaciones/catalogo.py": (1, _RECORRE),
    "services/bi_datos_personales.py": (2, _RGPD + " (bloques `bi.*` de las empresas de la persona; PENDIENTE 25)"),
    "services/certificaciones/rgpd.py": (1, _RGPD),
    "services/client_portal_service/autenticacion.py": (1, _ENTRADA + " (login del portal)"),
    "services/client_portal_service/usuarios.py": (2, "historial del usuario del portal por su id, ya validado en la empresa"),
    "services/clientes_internos/unidades.py": (1, "nombres de las empresas a las que pertenece el usuario"),
    "services/collaboration/admin.py": (2, "suscripción push por endpoint del navegador (único por dispositivo)"),
    "services/collaboration/messages.py": (1, "comprueba que lo enlazado es de la empresa (`org`), si no 422"),
    "services/conectores/estado.py": (1, _RECORRE + " (retención por empresa)"),
    "services/entrada_service.py": (1, "empresas a las que pertenece quien entra"),
    "services/explicar_acceso.py": (1, "usuario a explicar; se comprueba después que es de la empresa"),
    "services/exchange_rate_service.py": (1, "refrescar los tipos de cambio PÚBLICOS (BCE, OpenExchangeRates): solo "
                                             "filas globales `organization_id IS NULL`, comunes a todas"),
    "services/governance_service.py": (2, _ACOTADO + " (globales y de la empresa)"),
    # 29-11-2026 (cierres multitenant, §6.1-§6.2): comparar lo que declaran TODAS las empresas
    # es el objetivo (unicidad, «verificado gana»); el vínculo de Teams dice la empresa.
    "services/identificadores_reclamables.py": (1, "unicidad de identificadores reclamables entre empresas y "
                                                   "códigos que tecleados en el bot dicen la empresa"),
    "services/grc_service.py": (7, _GLOBAL + " (matriz GRC y reglas SoD)"),
    "services/grc_sod.py": (1, _GLOBAL),
    # 01-12-2026 (D-16): + el secreto de una conexión o ajuste por su `conexion_id` (el id de una fila que
    # ya es de una empresa; lo leen trabajos de fondo y webhooks sin empresa publicada) y las internas por empresa.
    "services/integration_credentials_service.py": (5, _ACOTADO + " o por `conexion_id` de una fila de la empresa"),
    "services/integrations.py": (2, _ENTRADA + " (workspace de Slack / tenant de Teams)"),
    "services/jira_service.py": (1, _ENTRADA + " (secreto del webhook por empresa)"),
    "services/key_management.py": (2, "rotación de claves de cifrado de todas las empresas (trabajo de sistema)"),
    "services/numbering.py": (3, _ACOTADO + " (secuencia de la empresa o la global; máximo y ocupados de la "
                                            "empresa con `_consulta_de_la_empresa`)"),
    "services/organizations_service.py": (1, "cuotas de la empresa (`organization_id` explícito)"),
    "services/payments_service.py": (1, _ENTRADA + " (webhook de Stripe: empresa de la factura)"),
    "services/demanda/documentos.py": (1, _RGPD + " (nombre de quien subió, en las empresas de la persona; PENDIENTE 27)"),
    "services/pir/rgpd.py": (3, _RGPD),
    "services/puesta_en_marcha.py": (1, _PLATAFORMA),
    "services/reuniones/webhooks.py": (1, _ENTRADA),
    # PENDIENTE 51 (09-12-2026): aviso firmado del egress de LiveKit; la empresa va en la ruta y se verifica con SU secreto.
    "services/portal_conversation_service/grabacion_en_servidor.py": (1, _ENTRADA + " (egress de LiveKit de la empresa)"),
    "services/seguridad_de_cuentas/administracion.py": (3, "miembros de la empresa (`_miembros_de(User, org)`)"),
    "services/seguridad_de_cuentas/alertas.py": (2, _PERSONA + "; los eventos acotados por `org_id`"),
    "services/seguridad_de_cuentas/contrasenas.py": (2, _PERSONA),
    "services/seguridad_de_cuentas/mfa.py": (3, _PERSONA),
    "services/seguridad_de_cuentas/politica.py": (2, _ACOTADO),
    "services/seguridad_de_cuentas/rgpd.py": (1, _RGPD),
    "services/seguridad_de_cuentas/sesiones.py": (4, _PERSONA),
    "services/service_desk/analytics_service.py": (2, _RECORRE),
    "services/service_desk/buzones.py": (1, _RECORRE + " (buzones de empresas activas)"),
    "services/service_desk/canal_slack.py": (1, _ENTRADA),
    "services/service_desk/canal_whatsapp.py": (1, _ENTRADA),
    "services/service_desk/inbound_mail.py": (1, _ENTRADA + " (dirección de soporte; ambigua = ninguna)"),
    "services/service_desk/kb_calidad.py": (1, _RECORRE),
    "services/service_desk/monitoring_ingest.py": (1, _ENTRADA + " (token de monitorización)"),
    "services/service_desk/sms_service.py": (1, _ENTRADA),
    "services/service_desk/ticket_event_processor.py": (1, _RECORRE),
    "services/sla_service.py": (2, _ACOTADO + " (códigos de la empresa con `_de_la_empresa` para la numeración común)"),
    "services/supresion_service.py": (1, _RGPD),
    "services/trabajos_de_fondo.py": (1, _RECORRE),
    "services/traduccion/proveedores/base.py": (1, _ACOTADO),
    "services/vinculos_de_bot.py": (1, _ENTRADA + " (vínculo tenant + aadObjectId del bot de Teams)"),
    "services/user_service.py": (3, "releer el usuario que uno mismo acaba de mover de empresa; FK al borrar"),
    "worker.py": (1, _RECORRE),
    # Revisados uno a uno el 01-12-2026 (prueba general): lo nuevo de la ronda.
    "models/_secreto_de_conexion.py": (1, "secreto de una conexión por su `conexion_id` (D-16): el id ya es de una "
                                          "empresa; lo leen trabajos de fondo y webhooks sin empresa publicada"),
    "services/bi_etl_service.py": (1, "claves guardadas de un conector por `conexion_id` = id del ajuste de la empresa"),
    "api/v1/endpoints/analitica.py": (1, "recargar por id a quien pregunta en la sesión propia del streaming; "
                                         "después trabaja con `con_empresa` en la empresa de la petición"),
    "services/auditorias/catalogo.py": (1, _RECORRE),
    "services/auditorias/comun.py": (2, _ACOTADO + " (regla SoD de la empresa)"),
    "services/auditorias/datos.py": (2, _ACOTADO + " (códigos únicos por empresa en los dos orígenes)"),
    "services/auditorias/rgpd.py": (2, _RGPD),
    "services/bi_collaboration_service/rgpd.py": (2, _RGPD),
    "services/conocimiento/idioma.py": (1, _ACOTADO + " (idioma de la empresa)"),
    "services/conocimiento/medios.py": (1, _ACOTADO + " (documento de la transcripción)"),
    "services/conocimiento/preguntar.py": (1, _ACOTADO + " (gasto de IA del día de la empresa)"),
    "services/conocimiento/rgpd.py": (3, _RGPD),
    "services/conocimiento/fuentes/": (2, _ACOTADO + " (la fuente de un fragmento, por id y empresa)"),
    "services/flujos_comunes/retirada.py": (3, "retirada del motor viejo (FLUJOS_EN_BPM P6): trabajo de sistema que "
                                               "cuenta y recorre las empresas; cada flujo se copia en la suya"),
}


def _cuota(rel: str):
    if rel in SIN_FILTRO_PERMITIDO:
        return SIN_FILTRO_PERMITIDO[rel][0]
    for k, (n, _m) in SIN_FILTRO_PERMITIDO.items():
        if k.endswith("/") and rel.startswith(k):
            return n
    return 0


def test_sin_filtro_de_tenant_no_crece_sin_motivo():
    pasados = []
    for p in APP.rglob("*.py"):
        n = p.read_text(encoding="utf-8", errors="ignore").count("sin_filtro_de_tenant(")
        if n and n > _cuota(_rel(p)):
            pasados.append(f"{_rel(p)}: {n} (cuota {_cuota(_rel(p))})")
    assert not pasados, (
        "`sin_filtro_de_tenant` es leer entre empresas: cada bloque nuevo necesita motivo escrito en "
        f"SIN_FILTRO_PERMITIDO (y casi siempre lo que falta es acotar mejor): {pasados}")


def test_toda_exencion_de_sin_filtro_lleva_motivo():
    sin_motivo = [k for k, (_n, m) in SIN_FILTRO_PERMITIDO.items() if len(m.strip()) < 15]
    assert not sin_motivo


# ── Ficheros ─────────────────────────────────────────────────────────────────

def test_el_nombre_del_usuario_no_llega_en_bruto_a_la_clave_de_almacenamiento():
    """`file.filename` directo a `upload_file` abría el path traversal (29-11-2026)."""
    en_bruto = []
    for p in APP.rglob("*.py"):
        texto = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"upload_file\((?:[^()]|\([^()]*\))*\)", texto, re.DOTALL):
            if re.search(r"file_name\s*=\s*file\.filename|upload_file\(\s*\w+\s*,\s*file\.filename", m.group(0)):
                en_bruto.append(_rel(p))
    assert not en_bruto, f"Pasa el nombre por `safe_filename`: {en_bruto}"


def test_la_clave_de_documento_sale_de_un_solo_sitio_y_limpia():
    fuente = (APP / "services" / "s3_service.py").read_text(encoding="utf-8")
    assert "uuid.uuid4())[:8]" not in fuente, "32 bits de azar en carpetas comunes: claves que chocan entre empresas"
    assert fuente.count("= clave_de_documento(file_name") == 2, "local y S3 usan la misma clave segura"
    assert '"xb"' in fuente, "el almacén local nunca pisa un fichero existente"


# ── Sesión ───────────────────────────────────────────────────────────────────

def test_la_guarda_de_escrituras_va_en_la_clase_de_sesion():
    fuente = (APP / "db" / "session.py").read_text(encoding="utf-8")
    assert '@_sa_event.listens_for(TenantSession, "before_flush")\ndef _vigilar_escrituras_al_guardar' in fuente
    assert set(__import__("app.db.session", fromlist=["x"]).ESCRITURA_ENTRE_EMPRESAS_PERMITIDA) == {
        "users", "user_organization_memberships"}, "una tabla nueva aquí es una decisión: escríbela en multitenant.md"


# ── Navegador ────────────────────────────────────────────────────────────────

def test_el_service_worker_no_guarda_respuestas_de_la_api():
    sw = (RAIZ / "frontend" / "public" / "sw.js").read_text(encoding="utf-8")
    assert "contecflow-bi-api-v1" not in sw and "BI_CACHE_PATTERNS" not in sw
    # Lo único que se guarda con `cache.put` es la carcasa y los estáticos (CACHE_NAME).
    assert "caches.open(API_CACHE)" not in sw


def test_salir_limpia_la_cache_en_la_app_y_en_el_portal():
    portal = (RAIZ / "frontend" / "src" / "pages" / "portal-client" / "portalClientContext.tsx").read_text(encoding="utf-8")
    cuerpo = portal.split("const logout = async () => {", 1)[1].split("\n  }\n", 1)[0]
    assert "vaciarCacheDeConsultas()" in cuerpo and "CLAVES_DE_SESION_DEL_PORTAL" in cuerpo
    auth = (RAIZ / "frontend" / "src" / "context" / "AuthContext.tsx").read_text(encoding="utf-8")
    cuerpo = auth.split("function limpiarDatosDeSesion(): void {", 1)[1].split("\n}\n", 1)[0]
    for llamada in ("borrarCachesDeApi()", "borrarCopiasDelCuaderno()", "vaciarCacheDeConsultas()"):
        assert llamada in cuerpo, llamada
