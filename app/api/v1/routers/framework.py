"""
Framework domain — infrastructure concerns: health checks, websockets,
and notifications.
"""
from app.api.v1.routers._agregado import RouterAgregado

from app.api.v1.endpoints import (
    health_composite, ws, notifications,
)

# PENDIENTE 55: agregador sin construir rutas (la app incluye cada router de endpoint una sola vez; ver _agregado).
router = RouterAgregado()

router.include_router(health_composite.router, tags=["Health Composite"])
router.include_router(ws.router,               tags=["WebSocket"])
router.include_router(notifications.router,    tags=["Notifications"])
