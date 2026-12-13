"""Qué proceso del BPM corresponde a cada módulo de la herramienta (30-11-2026).

Encargo: «todo siempre ha de estar en GRC y BPM, además de la documentación».
Se detectó que «Del ticket al PR» estaba documentado pero sin proceso BPM; el
inventario (`docs/INVENTARIO_GRC_BPM.md`) encontró más
módulos así. Para que no vuelva a pasar, el enlace módulo → proceso es un
registro explícito (no se adivina por nombres) y lo vigila
`tests/test_vigilantes_grc_bpm_2026_11_30.py`:

- **Módulo** = el primer segmento de la ruta bajo `/api/v1` (el mismo que usa la
  matriz GRC, `app.core.grc_catalog.module_for_path`) y cada grupo de
  capacidades de `app.core.capacidades.CAPACIDADES` (lo que va antes del punto).
- Cada módulo apunta a uno o más procesos: una clave de
  `app.services.bpmn_process_service.PROCESS_CATALOGUE` o `flujo:<tipo>` si su
  flujo es configurable por la empresa y llega al BPM por «flujos en el BPM»
  (`app.services.bpm.flujos.adaptadores.TIPOS`, docs/BPM.md §12).
- Lo que no es un proceso de negocio (utilidades, configuración, vistas,
  infraestructura) va en `SIN_PROCESO` con su motivo. Un módulo nuevo que no
  esté en ninguna de las dos listas hace fallar el vigilante.

Este módulo es solo datos: no importa servicios.
"""
from __future__ import annotations

# ── Módulos de la API (primer segmento bajo /api/v1) ────────────────────────

PROCESOS_DE_MODULO: dict[str, tuple[str, ...]] = {
    "absences": ("absence_request",),
    "accounting": ("invoice_workflow", "expense_approval"),
    "advanced-config": ("user_onboarding",),           # roles personalizados de las personas
    "ai": ("ai_assistant_action",),
    "ai-governance": ("ai_governance",),
    "ai-planning": ("ai_assistant_action", "project_lifecycle"),
    "ai-providers": ("ai_governance",),
    "alerts": ("project_overrun_ml",),
    "alm": ("asset_lifecycle", "software_license_compliance"),
    "analitica": ("metric_certification", "analytics_question_review"),
    "analytics": ("data_governance_review",),
    "approval-workflows": ("multi_level_approval", "flujo:aprobacion"),
    "approvals": ("multi_level_approval", "flujo:aprobacion"),
    "auditorias": ("audit_execution", "audit_nonconformity_capa", "audit_template_publication", "audit_program",
                   "layered_process_audit", "lpa_escalation", "external_audit", "supplier_audit", "audit_ai_assist",
                   "form_ai_answers"),
    "auth": ("user_onboarding", "anomaly_detection", "sso_federated_access"),  # PENDIENTE 63
    # FLUJOS_EN_BPM P4: los flujos de automatización ejecutan en el motor BPMN común.
    "automations": ("automation_workflow", "flujo:automatizacion_regla"),
    "bi": ("data_governance_review", "etl_pipeline", "metric_certification"),
    "billing-reports": ("invoice_workflow", "milestone_billing", "data_import"),
    "bookings": ("resource_forecast", "resource_allocation"),  # PENDIENTE 38: reservas con control de capacidad
    "bpmn-instances": ("workflow_blueprint", "workflow_common_core"),  # P4: también las de M4 y M5
    "bpmn-processes": ("workflow_blueprint", "workflow_common_core"),  # D-01: núcleo común de los flujos
    "budget-campaigns": ("budget_management",),
    "budget-commitments": ("budget_management",),
    "budget-templates": ("budget_management",),
    "budget-transfers": ("budget_management",),
    "budgets": ("budget_management",),
    "cab": ("cab_review", "change_management"),
    "capacity": ("resource_forecast",),
    "certificaciones": ("cert_program", "cert_audit_capa", "nis2_incident", "dr_drill",
                        "pentest_automatico"),  # PENDIENTE 54: DR e intrusión
    "cifrado": ("encryption_key_rotation",),           # PENDIENTE 54: cifrado en reposo con KMS
    "clasificacion": ("information_classification",),  # PENDIENTE 54: clasificación de la información
    "cierre": ("period_close",),                       # PENDIENTE 54: cierre de periodos común
    "fde": ("fde_deployment_onboarding", "fde_value_tracking", "fde_data_onboarding", "fde_field_to_product",
            "fde_client_stay"),  # PENDIENTE 75: contecflow para FDE (docs/FDE.md)
    "changes": ("scope_change",),
    "clients": ("churn_prediction",),
    "cmdb": ("change_impact_analysis", "software_vulnerability_management", "software_license_compliance",
             "cmdb_zones_conduits"),                       # PENDIENTE 54: zonas y conductos
    "collaboration": ("legal_hold_ediscovery",),
    "conocimiento": ("portal_knowledge_question", "document_media_transcription", "document_image_analysis"),
    "contracts": ("contract_management",),
    "contracts-ai": ("contract_management",),
    "customers": ("churn_prediction",),
    "deliverables": ("deliverable_management", "uat_acceptance", "milestone_billing"),
    "demand": ("flujo:demanda",),
    "developer": ("integration_connection",),
    "documents": ("document_approval", "document_periodic_review", "document_retention_disposition",
                  "esign_workflow", "information_classification"),  # PENDIENTE 54: D6 y catálogo
    "email": ("multichannel_intake",),
    "enterprise": ("governance_compliance",),
    "epic-dependencies": ("epic_management", "sprint_planning"),
    "epics": ("epic_management", "sprint_planning"),
    "esign": ("esign_workflow",),
    "expenses": ("expense_approval",),
    "forms": ("public_form_intake",),
    "formularios": ("audit_template_publication",),
    "gdpr": ("gdpr_request",),
    # 10-12-2026 (PENDIENTE 62): autoservicio del interesado (04-12-2026); sus solicitudes las tramita `gdpr_request`.
    "mis-datos-rgpd": ("gdpr_request",),
    "git": ("devops_release", "ticket_to_pr", "product_release"),
    "governance": ("legal_hold_ediscovery", "data_governance_review", "ai_governance"),
    "grc": ("grc_audit", "governance_compliance"),
    "identidad-externa": ("bot_identity_link",),
    "imputations": ("timesheet_approval",),
    "integrations": ("integration_connection", "jira_sync"),
    "integrations-hub": ("integration_connection",),
    "internal-clients": ("internal_chargeback",),
    "internal-portal": ("flujo:demanda", "internal_chargeback"),
    "invoices": ("invoice_workflow",),
    "jira": ("jira_sync",),
    "kb": ("kb_authoring",),
    "lessons": ("lessons_learned",),
    "m365": ("integration_connection",),
    "mcp": ("ai_assistant_action",),
    "meeting-assistant": ("meeting_followup",),
    "meetings": ("meeting_followup",),
    "milestones": ("milestone_billing",),
    "nps": ("churn_prediction",),
    "oauth-integrations": ("integration_connection",),
    "okrs": ("okr_cycle",),
    "oracle": ("ai_governance",),
    "organizations": ("tenant_lifecycle",),
    "overrun-prediction": ("project_overrun_ml",),
    "overtime": ("overtime_request",),
    "performance": ("performance_review", "review_360", "development_plan"),
    "pipeline": ("sales_process",),
    "pam": ("pam_elevacion",),                         # PENDIENTE 54: elevación temporal
    "pir": ("post_implementation_review", "form_ai_answers"),
    "planning": ("project_lifecycle", "resource_forecast"),
    "plataforma": ("superadmin_company_access", "platform_update"),  # PENDIENTE 53: actualizaciones
    "policies": ("flujo:politica",),
    "portal": ("portal_conversation", "portal_knowledge_question", "service_request", "supplier_audit", "portal_user_access",
               "feature_request", "portal_client_approval", "portal_online_payment", "portal_executive_report",
               "portal_request_voting", "portal_security_alert", "portal_training_assignment",
               "portal_self_service"),  # PENDIENTE 76: /portal/valor y /portal/servicio (docs/portal/)
    "portal-valor": ("portal_executive_report", "portal_client_approval"),  # PENDIENTE 76: lado del equipo
    "portal-alertas": ("portal_security_alert",),            # PENDIENTE 76, bloque 6: centro de alertas
    "formacion-portal": ("portal_training_assignment",),     # PENDIENTE 76, bloque 7: formación del portal
    "portal-autoservicio": ("portal_self_service",),         # PENDIENTE 76, bloque 5: autoservicio y agenda
    "portal-ai": ("portal_knowledge_question",),
    "portal-call-recording": ("portal_conversation",),
    "portfolio-intake": ("portfolio_review",),
    "portfolios": ("portfolio_review",),
    "predictions": ("incident_predictions", "project_overrun_ml"),
    "profitability": ("revenue_forecast",),
    "project-workflows": ("flujo:estados_proyecto",),
    "projects": ("project_lifecycle", "project_phase"),
    "resource-demand": ("resource_forecast",),
    "resource-forecast": ("resource_forecast",),
    "resources": ("resource_forecast",),
    "revenue-forecast": ("revenue_forecast",),
    "revenue-recognition": ("revenue_recognition", "period_close"),  # PENDIENTE 54: cierre común
    "risk-scores": ("risk_management",),
    "risks": ("risk_management",),
    "salesforce-sync": ("integration_connection",),
    "scim": ("user_onboarding", "user_offboarding"),
    "sd": ("incident_management", "service_request", "major_incident", "problem_management", "change_management",
           "kb_authoring", "sla_monitoring", "ticket_assignment_ml", "auto_resolution", "alert_correlation",
           "escalation_routing", "oncall_scheduling", "change_rollout", "rca_wizard", "kedb_lookup", "smart_catalog",
           "flujo:ciclo_ticket", "flujo:disenador_sd",
           # PENDIENTE 38 (09-12-2026): versiones, página de estado, alertas de monitorización, agente autónomo y
           # descubrimiento de la CMDB (sus rutas cuelgan de /sd).
           "release_mgmt", "status_page_comms", "event_mgmt", "autonomous_resolution", "cmdb_management"),
    "security": ("access_review_campaign", "security_change_request"),
    "security-observability": ("anomaly_detection", "security_incident"),
    "semantic": ("semantic_feedback",),
    "skills": ("training_plan",),
    "slack": ("integration_connection",),
    "smart-schedule": ("task_auto_assignment",),
    "sprints": ("sprint_planning",),
    "supplier-portal": ("subcontractor_onboarding", "subcontractor_invoice", "supplier_audit"),
    "suppliers": ("subcontractor_onboarding", "subcontractor_invoice"),
    "tasks": ("task_workflow", "task_auto_assignment"),
    "ticket-pr": ("ticket_to_pr",),
    "timesheets": ("timesheet_approval",),
    "training": ("training_plan",),
    "users": ("user_onboarding", "user_offboarding"),
    "voice": ("voice_agent_ivr",),
    "webhooks": ("integration_connection",),
}

#: Módulos de la API que no son un proceso de negocio, con su motivo. Sus
#: escrituras (si las tienen) siguen auditadas por la auditoría común de
#: escrituras (`app/core/auditoria_de_escrituras.py`).
SIN_PROCESO: dict[str, str] = {
    "abac": "configuración de políticas de acceso por atributos; sus cambios se auditan y los accesos se revisan en access_review_campaign",
    "activity": "feed de actividad: registro de lo que pasa en otros módulos, no un flujo",
    "client-errors": "registro de errores de render del navegador en el log; público y sin datos de negocio",
    "currency": "dato maestro de tipos de cambio (alta y sincronización), sin ciclo de vida",
    "custom-fields": "configuración de campos personalizados por proyecto",
    "dashboard": "vista y disposición personal del panel",
    "dashboard-widgets": "disposición personal de los widgets del panel",
    "events": "ruta técnica de prueba del bus de eventos (fuera del esquema)",
    "fts": "búsqueda de texto completo (solo lectura)",
    "global-search": "búsqueda global (solo lectura)",
    "issue-types": "configuración de tipos de incidencia",
    "notebook": "«Mi cuaderno», herramienta personal sin flujo de negocio; su RGPD, retención y bloqueo legal están en docs/CUADERNO.md",
    "notifications": "infraestructura de avisos (leer, marcar, reglas), no un flujo",
    "onboarding": "guía de primeros pasos de la interfaz (ocultar)",
    "orgs": "marca de la empresa (logo y colores)",
    "pdf": "exportación a PDF de lo que ya existe (solo lectura)",
    "periodo": "utilidad de rangos de fechas para informes (solo lectura)",
    "permissions": "configuración de permisos de campos personalizados",
    "rate-cards": "dato maestro de tarifas; su uso está en la facturación (invoice_workflow)",
    "scenarios": "simulación de escenarios sin efectos sobre los datos reales",
    "settings": "configuración de la empresa; cada cambio queda en la auditoría de ajustes",
    "templates": "plantillas de proyecto (configuración); el proyecto que nace de ellas sigue project_lifecycle",
    "translation": "traducción al vuelo de textos (utilidad con caché técnica)",
    "translations": "catálogo i18n que necesita la propia interfaz",
    "user-costs": "dato maestro de coste por persona (solo dirección y RR. HH.); se usa en rentabilidad",
    "ws": "WebSocket: transporte en tiempo real",
}

# ── Grupos de capacidades (lo que va antes del punto) ───────────────────────

PROCESOS_DE_CAPACIDAD: dict[str, tuple[str, ...]] = {
    "alertas": ("project_overrun_ml",),
    "alm": ("asset_lifecycle", "software_license_compliance"),
    "analitica": ("metric_certification", "analytics_question_review"),
    "aprobaciones": ("multi_level_approval", "flujo:aprobacion"),
    "auditorias": ("audit_execution", "audit_nonconformity_capa", "audit_template_publication", "audit_program"),
    "ausencias": ("absence_request",),
    "automatizacion": ("automation_workflow", "flujo:automatizacion_regla", "flujo:automatizacion_flujo",
                       "workflow_common_core"),
    "bi": ("data_governance_review", "etl_pipeline"),
    "bpm": ("workflow_blueprint", "workflow_common_core"),
    "cab": ("cab_review", "integration_connection"),
    "cambios": ("scope_change",),
    "cartera": ("portfolio_review",),
    "certificaciones": ("cert_program", "cert_audit_capa", "nis2_incident", "dr_drill",
                        "pentest_automatico"),  # PENDIENTE 54: DR e intrusión
    "cifrado": ("encryption_key_rotation",),           # PENDIENTE 54: cifrado en reposo con KMS
    "clasificacion": ("information_classification",),  # PENDIENTE 54: clasificación de la información
    "cierre": ("period_close",),                       # PENDIENTE 54: cierre de periodos común
    "fde": ("fde_deployment_onboarding", "fde_value_tracking", "fde_data_onboarding", "fde_field_to_product",
            "fde_client_stay"),  # PENDIENTE 75: contecflow para FDE (docs/FDE.md)
    "clientes": ("churn_prediction", "portal_conversation"),
    "cmdb": ("change_impact_analysis", "cmdb_zones_conduits"),  # PENDIENTE 54
    "colaboracion": ("legal_hold_ediscovery",),
    "comercial": ("sales_process",),
    "competencias": ("training_plan",),
    "conocimiento": ("portal_knowledge_question", "document_media_transcription", "document_image_analysis"),
    "contratos": ("contract_management",),
    "datos": ("data_governance_review",),
    "demanda": ("flujo:demanda",),
    "documentos": ("document_approval", "document_periodic_review", "document_retention_disposition",
                   "information_classification"),  # PENDIENTE 54
    "empresa": ("subcontractor_onboarding", "integration_connection"),
    "equipo": ("resource_forecast",),
    "evaluaciones": ("performance_review", "review_360"),
    "externos": ("subcontractor_onboarding",),
    "facturacion": ("invoice_workflow", "milestone_billing"),
    "finanzas": ("invoice_workflow", "revenue_recognition", "revenue_forecast", "period_close"),  # PENDIENTE 54
    "firma": ("esign_workflow",),
    "formacion": ("training_plan",),
    "gastos": ("expense_approval",),
    "gobierno": ("legal_hold_ediscovery", "data_governance_review", "ai_governance"),
    "horas_extra": ("overtime_request",),
    "ia": ("ai_governance", "ai_assistant_action"),
    "integraciones": ("integration_connection", "jira_sync"),
    "interno": ("internal_chargeback", "flujo:demanda"),
    "mcp": ("ai_assistant_action",),
    "okr": ("okr_cycle",),
    "org": ("user_onboarding", "storage_destination_change", "local_storage_migration"),   # PENDIENTE 52: almacenamiento de la empresa
    "partes": ("timesheet_approval",),
    "personas": ("user_onboarding", "user_offboarding"),
    "pir": ("post_implementation_review", "form_ai_answers"),
    "pam": ("pam_elevacion",),                         # PENDIENTE 54
    "plataforma": ("tenant_lifecycle", "superadmin_company_access", "platform_update"),
    "portal": ("public_form_intake",),
    "presupuestos": ("budget_management",),
    "procesos": ("workflow_blueprint",),
    "proveedores": ("subcontractor_onboarding", "subcontractor_invoice"),
    "proyectos": ("project_lifecycle", "project_phase", "risk_management", "lessons_learned"),
    "recursos": ("resource_forecast",),
    "reservas": ("resource_forecast",),
    "reuniones": ("meeting_followup",),
    "sd": ("incident_management", "service_request", "problem_management", "change_management", "kb_authoring",
           "flujo:ciclo_ticket", "flujo:disenador_sd"),
    "seguridad": ("access_review_campaign", "security_change_request"),
    "soc": ("security_incident", "anomaly_detection"),
    "software": ("software_vulnerability_management",),
    "soporte": ("incident_management", "sla_monitoring"),
    "tareas": ("task_workflow", "task_auto_assignment"),
    "ticket_pr": ("ticket_to_pr",),
}

SIN_PROCESO_CAPACIDAD: dict[str, str] = {
    "costes": "ver y configurar el coste por persona (dato maestro; ver `user-costs`)",
    "cuaderno": "«Mi cuaderno», herramienta personal (ver `notebook`)",
    "divisas": "dato maestro de tipos de cambio (ver `currency`)",
    "exportar": "exportaciones de lo que ya existe (solo lectura)",
    "informes": "generador y programación de informes (lectura y envío de datos ya existentes)",
    "observabilidad": "observabilidad predictiva: configuración de modelos de vigilancia",
    "panel": "paneles y vistas (solo lectura y disposición)",
    "tarifas": "dato maestro de tarifas (ver `rate-cards`)",
    "traduccion": "traducción al vuelo (utilidad)",
}


#: Procesos sembrados que ningún módulo ejecuta hoy, con su motivo (el vigilante exige que todo
#: proceso sembrado esté en algún módulo o aquí).
PROCESOS_SIN_MODULO: dict[str, str] = {
    "onboarding": "plantilla de incorporación de empleados de RR. HH.: no hay módulo que la ejecute; el alta técnica es user_onboarding",
}


def procesos_de(modulo: str) -> tuple[str, ...]:
    """Procesos del BPM de un módulo de la API (vacío si no es un proceso de negocio)."""
    return PROCESOS_DE_MODULO.get(modulo, ())
