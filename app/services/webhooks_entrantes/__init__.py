"""Webhooks entrantes en un solo sitio (01-12-2026, DUPLICADOS.md D-17; migración 251).

- **Registro**: `app.models.webhooks_entrantes.WebhookEntrante` (los disparadores de flujos de CAB y
  los webhooks de los canales del chat, una sola tabla con `destino`).
- **Verificación de firma**: `firma` (HMAC hex/base64, token compartido, huella), la única
  implementación; la usan todos los adaptadores de proveedor.
- **Recepción, reintentos y auditoría**: `recepciones` (`anotar`, `rechazar`, `procesar`,
  `reintentar_pendientes`), con cada llamada en `webhooks_entrantes_recepciones` y su entrada en la
  cadena común `audit_logs` (resource `webhook.entrante`).
- **Procesadores** de los webhooks del registro: `procesadores` (`disparador`, `chat`).

Documentación: docs/integraciones/WEBHOOKS_ENTRANTES.md.
"""
from app.services.webhooks_entrantes.recepciones import (  # noqa: F401
    RECURSO_DE_AUDITORIA,
    anotar,
    cabecera_sensible,
    cabeceras_sin_secretos,
    historial,
    marcar_fallo,
    marcar_procesada,
    procesar,
    procesar_de_proveedor,
    procesar_en_segundo_plano,
    rechazar,
    reintentar_pendientes,
)
from app.services.webhooks_entrantes.registro import procesador  # noqa: F401
