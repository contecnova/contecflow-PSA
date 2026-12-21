"""
Service Desk ITSM/ITIL API — modular aggregator.

Sub-domains:
  tickets     — ticket CRUD, comments, SLA events, watchers, merge/split, links
  kb          — knowledge base articles, KEDB
  cmdb        — configuration item inventory and relations
  sla         — SLA policies, escalation rules, holidays, priority matrix
  oncall      — on-call schedules and entries
  templates   — ticket templates, canned responses, agent workspace, inbound email
  analytics   — stats, ITIL metrics, agent performance
  misc        — catalog, groups, problems, announcements, routing, changes,
                 major incidents, status page
  smart_catalog — ML recommendations, dynamic forms, provisioning automation
  predictive  — severity prediction, resolution time, SLA breach probability
  autonomous  — bot-driven resolution, playbooks, execution audit
  multichannel — email/SMS inbound webhooks, multi-channel notifications
"""
from fastapi import APIRouter

from app.api.v1.endpoints.service_desk import (
    tickets,
    kb,
    cmdb,
    sla,
    oncall,
    templates,
    analytics,
    misc,
    workflow_designer,
    connectors_marketplace,
    governance_ops,
    ai_auto_resolution,
    smart_catalog,
    predictive,
    autonomous,
    multichannel,
    change_impact,
    problem_management,
    cab_workflow,
    alert_correlation,
    incident_assignment,
    change_rollout,
    cmdb_3d,
    voice_agent,
    dynamic_forms,
    notification_templates,
    canal_correo,
    change_calendar,
    monitorizacion,
    ia_del_ticket,
    sla_y_ciclos,
    canales,
    cmdb_mercado,
    cambios_estandar,
)

router = APIRouter()

router.include_router(tickets.router)
router.include_router(kb.router)
router.include_router(cmdb.router)
router.include_router(sla.router)
router.include_router(oncall.router)
router.include_router(templates.router)
router.include_router(analytics.router)
# Auditoria 2026-08: `change_rollout` va ANTES de `misc` a proposito.
# `misc` declara `/changes/{change_id}` y `change_rollout`
# `/changes/rollout-plans`; en FastAPI gana la primera que encaja, asi que con
# el orden anterior la peticion acababa en el detalle de un CR y respondia
# **404 «Change request no encontrado»** — endpoint inalcanzable y mensaje que
# manda a buscar un CR que falta. Es el unico caso de tapado ENTRE MODULOS, y
# por eso no se arregla reordenando dentro de un fichero sino aqui.
router.include_router(change_rollout.router)
# `change_impact` cuelga de `/changes` y declara `/changes/cab-dashboard`, de un
# solo segmento: detras de `misc` lo atraparia `/changes/{change_id}`.
router.include_router(change_impact.router)
router.include_router(misc.router)
router.include_router(workflow_designer.router)
router.include_router(connectors_marketplace.router)
router.include_router(governance_ops.router)
router.include_router(ai_auto_resolution.router)
router.include_router(smart_catalog.router)
router.include_router(predictive.router)
router.include_router(autonomous.router)
router.include_router(multichannel.router)
router.include_router(problem_management.router)
router.include_router(cab_workflow.router)
router.include_router(alert_correlation.router)
router.include_router(incident_assignment.router)
router.include_router(cmdb_3d.router)
router.include_router(voice_agent.router)
router.include_router(dynamic_forms.router)
router.include_router(notification_templates.router)
router.include_router(canal_correo.router)
router.include_router(change_calendar.router)
router.include_router(monitorizacion.router)
# Mejoras de mercado 16-11-2026: IA del ticket, SLA condicionales y ciclos de
# vida, canales (Slack, Teams, WhatsApp, chat en vivo) y clases de CI. El asistente del
# portal que actua (`/portal-assistant`) se retiro el 18-12-2026 (PENDIENTE 91): lo sirve
# el asistente unico del portal, `/portal/asistente`.
router.include_router(ia_del_ticket.router)
router.include_router(sla_y_ciclos.router)
router.include_router(canales.router)
router.include_router(cmdb_mercado.router)
# 23-11-2026 (A-SD19): catalogo de cambios estandar del CAB.
router.include_router(cambios_estandar.router)
