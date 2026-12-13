"""Proveedor y modelo por funcion (`MODULOS_DE_IA` y sus rutas por empresa).

Parte de `app.services.ai_provider_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

# Funciones de la aplicacion que llaman a la IA (el `module` de `call_ai`).
MODULOS_DE_IA = {
    "nexusassist": "Asistente (NexusAssist) y editor en línea",
    "nexusagent": "Agente (NexusAgent)",
    "ai_planning": "Planificación y estimación",
    "smart_schedule": "Planificación inteligente de tareas",
    "service_desk": "Service Desk: borradores de respuesta",
    "auto_resolution": "Service Desk: autorresolución",
    "change_management": "Gestión de cambios",
    "knowledge_base": "Base de conocimiento",
    "document_summary": "Resumen de documentos",
    "contract_intelligence": "Contratos",
    "meeting_assistant": "Reuniones",
    "notebook": "Mi cuaderno: resumir, extraer tareas y ordenar ideas",
    "ticket_pr": "Del ticket al PR: agente de código (plan y build)",
    "bi_storytelling": "Narrativa de BI",
    "analitica": "Motor analítico: preguntar a los datos (métricas certificadas y SQL validado)",
    # F2 del gestor documental (30-11-2026): lo confidencial nunca sale a un proveedor externo (D6).
    "conocimiento": "Documentos: preguntas con cita (lo confidencial solo con IA local)",
    "semantic_assign": "Asignación semántica (desempate)",
    "client_portal": "Chat del portal de cliente",
    "portal_assistant": "Asistente del portal: entender y actuar (tickets, KB, catálogo)",
    "voice": "Comandos de voz",
    "v16": "Módulos de IA (RCA, KB, previsiones)",
    "lessons_learned": "Lecciones aprendidas: borrador desde los hechos",
    # Auditorías F7 (30-11-2026, D11): proponer preguntas, resumir y proponer hallazgos (lo confidencial, solo local).
    "auditorias": "Auditorías: proponer preguntas, respuestas, resumir y proponer hallazgos (siempre propuesta)",
    # PENDIENTE 49 (09-12-2026): respuestas propuestas en la PIR (la persona acepta o edita).
    "pir": "Revisión posterior a la implantación (PIR): proponer respuestas (siempre propuesta)",
    "translation": "Traducción en tiempo real (operador ↔ cliente)",
    # PENDIENTE 76 (portal de valor): informe ejecutivo mensual y asistente sobre los datos de la cuenta del cliente.
    "portal_valor": "Portal de valor: informe ejecutivo y asistente de la cuenta del cliente",
}
_CLAVE_RUTAS = "ai_routing"


def rutas_por_modulo(db: Session, organization_id) -> dict:
    """{modulo: {"provider_id", "model"}} de la empresa (o las globales)."""
    from sqlalchemy import or_
    from app.models.settings import AppSetting
    # 10-12-2026: la de la empresa y la global en UNA consulta (antes dos en cada llamada a la IA sin ruta propia);
    # gana la de la empresa, como antes.
    q = db.query(AppSetting.organization_id, AppSetting.value).filter(AppSetting.key == _CLAVE_RUTAS)
    q = q.filter(or_(AppSetting.organization_id == organization_id, AppSetting.organization_id.is_(None))) \
        if organization_id else q.filter(AppSetting.organization_id.is_(None))
    filas = q.all()
    fila = next((f for f in filas if f.organization_id is not None), None) or next(iter(filas), None)
    try:
        datos = json.loads(fila.value) if fila and fila.value else {}
    except ValueError:
        datos = {}
    return {k: v for k, v in datos.items() if k in MODULOS_DE_IA and isinstance(v, dict)}


def guardar_rutas(db: Session, organization_id, rutas: dict) -> dict:
    from app.models.settings import AppSetting
    limpias = {k: {"provider_id": v.get("provider_id") or None, "model": (v.get("model") or "").strip() or None}
               for k, v in (rutas or {}).items() if k in MODULOS_DE_IA and (v.get("provider_id") or v.get("model"))}
    fila = db.query(AppSetting).filter(AppSetting.key == _CLAVE_RUTAS,
                                       AppSetting.organization_id == organization_id).first()
    if fila is None:
        fila = AppSetting(key=_CLAVE_RUTAS, organization_id=organization_id,
                          description="IA: proveedor y modelo por funcion")
        db.add(fila)
    fila.value = json.dumps(limpias)
    db.commit()
    return limpias
