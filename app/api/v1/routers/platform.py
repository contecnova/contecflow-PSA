"""
Platform domain — enterprise integrations, security, compliance, and admin tooling.

Covers: external system connectors (Jira, Salesforce, Slack, M365 sync),
identity/access management (SCIM, ABAC, governance), GRC, public-facing
surfaces (public forms, developer portal), and branding/customisation.
"""
from app.api.v1.routers._agregado import RouterAgregado

from app.api.v1.endpoints import (
    integrations, integrations_hub,
    jira, grc, salesforce_sync, slack_block_kit,
    currency_sync, currency_rates,
    scim, governance, abac, abac_admin, security_observability,
    public_forms, developer_portal,
    translations,
    resource_demand, jira_integration,
)
# Auditoría 2026-08 (hallazgo 22): antes venía de `endpoints/v239/`.
from app.api.v1.endpoints import branding
from app.api.v1.endpoints import lecciones
from app.api.v1.endpoints import politicas
from app.api.v1.endpoints import errores_del_frontend
from app.api.v1.endpoints import seguridad_de_cuentas
from app.api.v1.endpoints import acceso_de_superadmin
from app.api.v1.endpoints import actualizaciones

# PENDIENTE 55: agregador sin construir rutas (la app incluye cada router de endpoint una sola vez; ver _agregado).
router = RouterAgregado()

# ── External integrations ──────────────────────────────────────────────────────
router.include_router(integrations.router,         prefix="/integrations",          tags=["Integrations"])
router.include_router(integrations_hub.router,     prefix="/integrations-hub",      tags=["Integrations Hub"])
router.include_router(jira.router,                 prefix="/jira",                  tags=["Jira"])
router.include_router(jira_integration.router,                                     tags=["Jira Integration"])
router.include_router(grc.router,                  prefix="/grc",                   tags=["GRC"])
router.include_router(salesforce_sync.router,      prefix="/salesforce-sync",       tags=["Salesforce Sync"])
router.include_router(slack_block_kit.router,                                   tags=["Slack Block Kit"])
router.include_router(currency_sync.router,                                      tags=["Currency Sync"])
router.include_router(currency_rates.router,                                     tags=["Currency Rates"])

# ── Identity, access & compliance ─────────────────────────────────────────────
router.include_router(scim.router,                 tags=["SCIM"])
router.include_router(governance.router,           tags=["Governance"])
router.include_router(abac.router,                 prefix="/abac",                  tags=["ABAC"])
router.include_router(abac_admin.router,                                        tags=["ABAC Admin"])
router.include_router(security_observability.router, prefix="/security-observability", tags=["Security Observability"])
# 23-11-2026: políticas de cuenta (docs/seguridad/politicas_de_cuenta.md).
router.include_router(seguridad_de_cuentas.router, prefix="/security",          tags=["Seguridad de cuentas"])
# 30-11-2026: empresa elegida del superadmin (docs/seguridad/multitenant.md §5.1). Ruta de plataforma.
router.include_router(acceso_de_superadmin.router, prefix="/plataforma",       tags=["Plataforma"])
# PENDIENTE 53: actualizaciones de la instalación (solo superadmin de plataforma).
router.include_router(actualizaciones.router,      prefix="/plataforma",       tags=["Plataforma"])
# PENDIENTE 54 (09-12-2026): elevación temporal (JIT) y cifrado en reposo con KMS por empresa.
from app.api.v1.endpoints import pam as _pam, cifrado as _cifrado, clasificacion as _clasificacion  # noqa: E402
from app.api.v1.endpoints import cierre_de_periodos as _cierre  # noqa: E402
router.include_router(_pam.router,                 prefix="/pam",              tags=["Elevación temporal"])
router.include_router(_cifrado.router,             prefix="/cifrado",          tags=["Cifrado en reposo"])
router.include_router(_clasificacion.router,       prefix="/clasificacion",    tags=["Clasificación de la información"])
router.include_router(_cierre.router,              prefix="/cierre",           tags=["Cierre de periodos"])

# ── Public-facing & developer surfaces ────────────────────────────────────────
router.include_router(public_forms.router,                                          tags=["Public Forms"])
router.include_router(developer_portal.router,                                          tags=["Developer Portal"])

# ── Customisation & platform tooling ──────────────────────────────────────────
router.include_router(branding.router,                                      tags=["Branding"])
# 09-12-2026 (PENDIENTE 42): `GET /labels` respondía 501 y no lo usaba nadie: retirado.
router.include_router(translations.router,         prefix="/translations",          tags=["Translations"])
# 18-11-2026: `/ui` (accessibility, keyboard-nav, labels) era un endpoint de
# relleno con textos fijos que no usaba nadie (ni el frontend ni otro servicio):
# retirado. Las etiquetas de la interfaz viven en `frontend/src/i18n`.
router.include_router(resource_demand.router,      prefix="/resource-demand",       tags=["Resource Demand"])
router.include_router(lecciones.router,            prefix="/lessons",               tags=["Lecciones aprendidas"])
router.include_router(politicas.router,            prefix="/policies",              tags=["Políticas y reglas"])
router.include_router(errores_del_frontend.router, prefix="/client-errors",         tags=["Errores del frontend"])
# Revisión posterior a la implantación (PIR) de cambios y proyectos (migración 206, docs/PIR.md)
from app.api.v1.endpoints import pir  # noqa: E402
router.include_router(pir.router,                  prefix="/pir",                   tags=["PIR"])
# Certificaciones y cumplimiento continuo (migración 212, docs/CERTIFICACIONES.md)
from app.api.v1.endpoints import certificaciones  # noqa: E402
router.include_router(certificaciones.router,      prefix="/certificaciones",       tags=["Certificaciones"])
# Motor de formularios común de Auditorías, F1: constructor, versiones, biblioteca, bancos, norma y
# traducción (migración 225, 30-11-2026, docs/AUDITORIAS.md §10)
from app.api.v1.endpoints import formularios  # noqa: E402
router.include_router(formularios.router,          prefix="/formularios",           tags=["Formularios (auditorías)"])
# Auditorías F2: ejecución, puntuación, hallazgos y acciones, informe y bandeja única (30-11-2026,
# docs/AUDITORIAS.md §11)
from app.api.v1.endpoints import auditorias  # noqa: E402
router.include_router(auditorias.router,           prefix="/auditorias",            tags=["Auditorías"])
# Identidad externa: vínculo con el bot de Teams e identificadores reclamables
# (migración 217, 29-11-2026, docs/seguridad/multitenant.md §6.1-§6.2)
from app.api.v1.endpoints import identidad_externa  # noqa: E402
router.include_router(identidad_externa.router,    prefix="/identidad-externa",     tags=["Identidad externa"])
