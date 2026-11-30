"""
AI domain — all artificial intelligence and machine-learning stack modules.
"""
from fastapi import APIRouter

from app.api.v1.endpoints import (
    ai_chat, ai_modules, ai_providers, semantic_engine,
    ai_governance, ai_suggestions, traduccion, reuniones,
)

router = APIRouter()

# D-08 (DUPLICADOS.md, 30-11-2026): un prefijo por router. Los de verdad son los
# montajes SIN prefijo de abajo (`/ai/...`, `/contracts-ai`, `/voice/...`,
# `/smart-schedule`...), que es lo que llama el frontend. `/ai-chat` y
# `/ai-modules` quedan como alias OBSOLETOS, fuera de OpenAPI, por si los usa
# alguien externo (docs/integraciones/RUTAS_OBSOLETAS.md).
router.include_router(ai_chat.router,        prefix="/ai-chat",        tags=["AI Assistant"],
                      include_in_schema=False, deprecated=True)
router.include_router(ai_modules.router,     prefix="/ai-modules",     tags=["AI Modules"],
                      include_in_schema=False, deprecated=True)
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
