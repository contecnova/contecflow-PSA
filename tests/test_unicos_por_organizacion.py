"""Un valor único en una tabla con organización es único POR organización.

Revisión multitenant 2026-11. Diecinueve índices únicos eran globales en
tablas con `organization_id`: la segunda empresa no podía tener su
«PRJ-0001», su factura «INV-2026-001» ni sus tipos de tarea (la pantalla daba
500 al sembrarlos). Medido con una segunda organización en una copia de la base.

Este guardián recorre los modelos y falla si aparece un único sin
`organization_id` que no esté en la lista de abajo con su motivo. Una entrada
nueva en la lista es una decisión escrita, no una excepción por inercia.
"""
from __future__ import annotations

from datetime import date

from app.db.base import Base
import app.models  # noqa: F401  (registra todos los modelos)

_IDENTIDAD = "identidad o credencial: tiene que ser única en toda la plataforma"
_DEL_PADRE = "única dentro de su entidad padre, que ya es de una sola organización"

GLOBALES_A_PROPOSITO = {
    # 10-12-2026 (PENDIENTE 62; migración 279, PENDIENTE 42): `instance_id` es el UUID de una instancia de conector,
    # que ya es de una sola organización.
    ("registros_de_conector", ("instance_id", "entidad", "id_externo")): "instance_id es una instancia de conector, ya es de una sola organizacion",
    # `origen_id` es el UUID de la cadena de versiones de un presupuesto, que ya
    # pertenece a una sola organizacion: (origen_id, mes) no puede chocar entre empresas.
    ("budget_closes", ("origen_id", "mes")): "origen_id es un UUID de presupuesto, ya es de una sola organizacion",
    ("budget_variance_notes", ("origen_id", "mes", "tipo")): "origen_id es un UUID de presupuesto, ya es de una sola organizacion",
    # Rev. 180-181 (17-11-2026): la clave empieza por el UUID de una fila que ya es de una sola organizacion.
    ("movimientos_de_saldo", ("user_id", "saldo_clave", "origen", "referencia")): "user_id es una persona, que es de una sola organizacion",
    ("portal_content_translations", ("content_type", "content_id", "language")): "content_id es el UUID de un aviso o elemento del catalogo, ya de una sola organizacion",
    ("users", ("email",)): "el correo identifica al usuario en el login, sea de la empresa que sea",
    ("users", ("username",)): _IDENTIDAD,
    # 24-11-2026 (migración 208): fuera ("client_users", ("email",)): el correo del portal pasa a
    # ser único POR EMPRESA (`uq_client_users_org_email`, organization_id + lower(email)).
    ("api_keys", ("key_digest",)): _IDENTIDAD,
    ("api_keys", ("key_hash",)): _IDENTIDAD,
    ("cmdb_agent_registrations", ("token_hash",)): _IDENTIDAD,
    ("mfa_challenges", ("token_jti",)): _IDENTIDAD,
    ("oauth_apps", ("client_id",)): _IDENTIDAD,
    ("public_forms", ("token",)): "el token es la URL pública del formulario",
    ("user_sessions", ("refresh_token_jti",)): _IDENTIDAD,
    ("webauthn_credentials", ("credential_id",)): _IDENTIDAD,
    # D-17 (migración 251): los disparadores están en el registro común de webhooks entrantes.
    ("webhooks_entrantes", ("slug",)): "el slug es la URL pública del webhook entrante y se resuelve sin sesión",
    ("esign_envelopes", ("provider_envelope_id",)): "id que asigna el proveedor de firma, único en su sistema",
    ("collaboration_push_subscriptions", ("endpoint",)): "endpoint del navegador, único por dispositivo",
    # M-MOD2 (migración 200): `name` deja de ser único; `slug` es único por empresa y
    # una sola vez en el catálogo global (índice PARCIAL, `organization_id IS NULL`).
    ("integration_connectors", ("slug",)): "índice PARCIAL del catálogo global (NULL = global); por empresa, uq_integration_connectors_org_slug",
    ("onboarding_states", ("user_id",)): _DEL_PADRE,
    ("user_preferences", ("user_id",)): _DEL_PADRE,
    ("collaboration_presence_states", ("user_id",)): _DEL_PADRE,
    ("collaboration_presence_states", ("client_user_id",)): _DEL_PADRE,
    ("client_portal_configs", ("client_id",)): _DEL_PADRE,
    ("kanban_configs", ("project_id",)): _DEL_PADRE,
    ("sprint_retro_notes", ("sprint_id",)): _DEL_PADRE,
    ("rev_entries", ("rev_contract_id", "period_year", "period_month")): _DEL_PADRE,
    ("sd_incident_to_problem", ("problem_id", "ticket_id")): _DEL_PADRE,
    ("sd_known_error_tickets", ("known_error_id", "ticket_id")): _DEL_PADRE,
    # D-16 (migraciones 253 y 258): el secreto de una conexión o un ajuste; `conexion_id` es el id de esa
    # fila, que ya es de una sola organización (las credenciales sin conexión van por organización).
    ("integration_credentials", ("provider", "key", "conexion_id")): _DEL_PADRE,
    ("collaboration_bot_apps", ("workspace_id", "handle")): _DEL_PADRE,
    ("collaboration_channel_members", ("channel_id", "user_id")): _DEL_PADRE,
    ("collaboration_channels", ("conversation_id",)): _DEL_PADRE,
    ("collaboration_channels", ("team_id", "slug")): _DEL_PADRE,
    ("collaboration_direct_conversations", ("conversation_id",)): _DEL_PADRE,
    ("collaboration_drafts", ("user_id", "conversation_id", "parent_message_id")): _DEL_PADRE,
    ("collaboration_group_conversations", ("conversation_id",)): _DEL_PADRE,
    ("collaboration_pinned_messages", ("conversation_id", "message_id")): _DEL_PADRE,
    ("collaboration_reactions", ("message_id", "client_user_id", "emoji")): _DEL_PADRE,
    ("collaboration_reactions", ("message_id", "user_id", "emoji")): _DEL_PADRE,
    ("collaboration_reads", ("conversation_id", "client_user_id")): _DEL_PADRE,
    ("collaboration_reads", ("conversation_id", "user_id")): _DEL_PADRE,
    ("collaboration_saved_messages", ("user_id", "message_id")): _DEL_PADRE,
    ("collaboration_team_members", ("team_id", "user_id")): _DEL_PADRE,
    ("collaboration_teams", ("workspace_id", "slug")): _DEL_PADRE,
    ("collaboration_threads", ("root_message_id",)): _DEL_PADRE,
    ("collaboration_transcripts", ("call_id",)): _DEL_PADRE,
    # Segunda auditoría 2026-11 (ausencias, BPMN #33).
    ("asignaciones_de_turno", ("user_id", "fecha")): "una persona tiene un turno por día y ya es de una sola organización",
    ("reservas_de_cupo", ("hueco_id", "absence_id")): _DEL_PADRE,
    # 16-11-2026 (1b80248f, e2a94c61, migraciones 173-177): todas cuelgan de un
    # padre con UUID que ya es de una sola organización (ticket, proyecto,
    # conversación, artículo, grupo, ciclo de vida).
    ("alm_peticiones", ("ticket_id",)): "una petición por ticket; " + _DEL_PADRE,
    ("evm_snapshots", ("project_id", "snapshot_date")): "un punto de la curva S por proyecto y día; " + _DEL_PADRE,
    ("sd_channel_messages", ("conversation_id", "external_message_id")): (
        "no duplicar el mensaje que el canal reenvía; " + _DEL_PADRE),
    ("sd_kb_article_translations", ("article_id", "language")): "una versión por artículo e idioma; " + _DEL_PADRE,
    ("sd_ola_targets", ("group_id", "priority")): "un objetivo por grupo y prioridad; " + _DEL_PADRE,
    ("sd_ticket_lifecycle_states", ("lifecycle_id", "key")): _DEL_PADRE,
    ("sd_ticket_lifecycle_transitions", ("lifecycle_id", "from_key", "to_key")): _DEL_PADRE,
    # 23-11-2026 (asistente de reuniones, clientes internos, CMDB de software):
    # la clave empieza por el UUID de un padre que ya es de una sola organización.
    ("ai_meeting_translations", ("meeting_id", "language")): "una traducción por reunión e idioma; " + _DEL_PADRE,
    ("internal_client_roles", ("client_id", "user_id", "role")): "un rol por cliente interno y persona; " + _DEL_PADRE,
    ("sw_product_licenses", ("product_id", "license_id")): "un vínculo por producto y licencia; " + _DEL_PADRE,
    ("sw_versions", ("product_id", "version")): "una versión por producto; " + _DEL_PADRE,
    # 23-11-2026 (rev. 199): huella del token del dispositivo de confianza (credencial).
    ("trusted_devices", ("token_hash",)): _IDENTIDAD,
    # 23-11-2026 (rev. 201, M31): índice PARCIAL (`ended_at IS NULL`): un solo cronómetro
    # abierto por persona, que es una persona en todas sus empresas (no puede cronometrar dos cosas a la vez).
    ("timer_sessions", ("user_id",)): "un solo cronómetro abierto por persona (índice parcial, ended_at IS NULL)",
    # 14-12-2026 (PENDIENTE 75 FDE y 76 portales de servicio y valor): la clave empieza por el UUID de un padre que ya
    # es de una sola organización (activo, necesidad, alerta, usuario del portal, petición, curso).
    ("activo_usos", ("activo_id", "client_id", "despliegue_id")): "un uso por activo, cliente y despliegue; " + _DEL_PADRE,
    ("necesidad_peticiones", ("necesidad_id", "feature_request_id")): "una petición una vez por necesidad; " + _DEL_PADRE,
    ("portal_alerta_acuses", ("alerta_id", "client_user_id")): "un acuse por alerta y persona; " + _DEL_PADRE,
    ("portal_papeles", ("client_user_id", "papel")): "un papel una vez por persona del portal; " + _DEL_PADRE,
    ("portal_primer_acceso", ("client_user_id",)): "un primer acceso por persona del portal; " + _DEL_PADRE,
    ("portal_votos", ("feature_request_id", "client_user_id")): "un voto por petición y persona; " + _DEL_PADRE,
    ("training_enrollments", ("course_id", "client_user_id")): "una inscripción por curso y persona del portal; " + _DEL_PADRE,
    # Huella de la clave de API del cliente del portal: se resuelve sin sesión ni empresa (cabecera X-Api-Key).
    ("portal_api_claves", ("huella",)): _IDENTIDAD,
}


def _unicos_sin_organizacion() -> set:
    vistos = set()
    for tabla in Base.metadata.sorted_tables:
        if "organization_id" not in tabla.c:
            continue
        grupos = [(c.name,) for c in tabla.c if c.unique and not c.primary_key]
        grupos += [tuple(c.name for c in i.columns) for i in tabla.indexes if i.unique]
        grupos += [tuple(c.name for c in k.columns) for k in tabla.constraints
                   if k.__class__.__name__ == "UniqueConstraint"]
        vistos |= {(tabla.name, g) for g in grupos if "organization_id" not in g}
    return vistos


def test_EL_ESTRUCTURAL_ningun_unico_global_sin_motivo_en_una_tabla_con_organizacion():
    vistos = _unicos_sin_organizacion()
    assert len(vistos) >= 40, f"el guardián solo encontró {len(vistos)} únicos: no está mirando"
    nuevos = vistos - set(GLOBALES_A_PROPOSITO)
    assert not nuevos, (
        "Únicos globales en tablas con organización, sin motivo escrito. Hazlos únicos por "
        f"(organization_id, …) o añádelos a GLOBALES_A_PROPOSITO con su razón: {sorted(nuevos)}")
    sobran = set(GLOBALES_A_PROPOSITO) - vistos
    assert not sobran, f"Entradas que ya no existen, quítalas de la lista: {sorted(sobran)}"


def test_EL_HALLAZGO_dos_empresas_repiten_codigo_de_proyecto_y_numero_de_factura(db):
    from app.models.billing_reports import Invoice
    from app.models.mfa import Organization
    from app.models.project import Project, ProjectStatus, ProjectType
    db.add(Organization(id="org-b", name="B", slug="org-b"))
    db.flush()
    for org in ("1", "org-b"):
        db.add(Project(code="PRJ-0001", name=f"P {org}", status=ProjectStatus.active,
                       project_type=ProjectType.development, organization_id=org))
        db.add(Invoice(number="INV-2026-001", organization_id=org, client_name="C",
                       issue_date=date(2026, 11, 1), status="draft", total=1))
    db.commit()
