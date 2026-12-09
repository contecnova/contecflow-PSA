"""
AI domain — all artificial intelligence and machine-learning stack modules.
"""
from app.api.v1.routers._agregado import RouterAgregado

from app.api.v1.endpoints import (
    ai_chat, ai_modules, ai_providers, semantic_engine,
    ai_governance, ai_suggestions, traduccion, reuniones,
)

# PENDIENTE 55: agregador sin construir rutas (la app incluye cada router de endpoint una sola vez; ver _agregado).
router = RouterAgregado()

# D-08 (DUPLICADOS.md, 30-11-2026): un prefijo por router. Los de verdad son los
# montajes SIN prefijo de abajo (`/ai/...`, `/contracts-ai`, `/voice/...`,
# `/smart-schedule`...), que es lo que llama el frontend. PENDIENTE 33 (07-12-2026):
# los alias `/ai-chat` y `/ai-modules` se retiraron (0 llamadas medidas;
# docs/integraciones/RUTAS_OBSOLETAS.md, «Rutas retiradas»).
router.include_router(ai_providers.router,   prefix="/ai-providers",   tags=["AI Providers"])
router.include_router(semantic_engine.router, prefix="/semantic",      tags=["Semantic Engine"])
router.include_router(ai_governance.router,  prefix="/ai-governance",  tags=["AI Governance"])
router.include_router(ai_suggestions.router, prefix="/ai/suggestions", tags=["AI Suggestions"])
router.include_router(traduccion.router,     prefix="/translation",    tags=["Translation"])
# Asistente de reuniones (19-11-2026, docs/ASISTENTE_DE_REUNIONES.md) y sus avisos firmados.
router.include_router(reuniones.router,      prefix="/meeting-assistant", tags=["Meeting Assistant"])
router.include_router(reuniones.router_webhooks, prefix="/webhooks/meetings", tags=["Meeting Assistant"])

# ── Montajes canónicos (D-08) ─────────────────────────────────────────────────
# ai_chat routes embed "/ai/" in their paths (e.g. /ai/agent/history): sin
# prefijo, la URL es /ai/agent/history y /ai/conversations.
router.include_router(ai_chat.router,    prefix="", tags=["AI Assistant"])
# ai_modules routes embed their resource name (e.g. /oracle/predictions,
# /meetings, /kb, /contracts-ai): sin prefijo.
router.include_router(ai_modules.router, prefix="", tags=["AI Modules"])
