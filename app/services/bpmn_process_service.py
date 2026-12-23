"""
BPMN Process Service — CRUD + versioning + seeding for the in-app BPMN editor.

Seed catalogue: every business process the tool already implements is registered
here as a BPMN 2.0 diagram so users can open it in the editor, inspect it, or
redesign it. Adding a new entry to PROCESS_CATALOGUE auto-creates a new editable
process on the next seed run.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional
from xml.sax.saxutils import escape

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.bpmn_process import BPMNProcess, BPMNProcessVersion, BPMNProcessStatus
from app.core.asignacion import es_asignable
from app.core.codigos_de_error import error
import json
from app.db.bloqueo_de_fila import bloquear_fila
from app.db.contexto_de_tenant import con_empresa
from app.db.session import sin_filtro_de_tenant
from app.models.bpmn_process import BPMNInstance
from defusedxml.ElementTree import fromstring


# ── Seed catalogue ────────────────────────────────────────────────────────────
# Each entry: (key, category, name, description, [steps...])
# `steps` is the linear flow: states/stages/activities. The first becomes the
# StartEvent, the last becomes the EndEvent, and middle items become Tasks.
#
# Revision BPM 2026-11-16: `category` usa los mismos identificadores que el
# catalogo del frontend (`frontend/src/pages/bpm/catalogo/estructura*.ts`:
# proyectos, finanzas, rrhh, servicedesk, crm, admin). Antes eran otros
# (incident, ai-ml, governance…): lo sembrado no caia en ninguna categoria de
# la barra lateral. `tests/test_bpm_catalogo_traducible.py` lo comprueba.
PROCESS_CATALOGUE: list[dict] = [
    # ── Incident & Ticket Management ──────────────────────────────────────────
    {"key": "incident_management", "category": "servicedesk", "icon": "🎫",
     "name": "Gestión de Incidencias",
     "description": "Ciclo de vida estándar de un ticket de incidencia.",
     "steps": ["Nuevo (portal, correo, voz u otro canal)", "Asignación automática (reglas, motor semántico y enrutado) o manual", "En curso", "Pendiente del cliente o de un tercero (el SLA se pausa)", "Resuelto (la auto-resolución nunca resuelve sola un P1 ni un posible incidente de seguridad)", "Cerrado tras la encuesta de satisfacción, o cancelado"]},
    {"key": "service_request", "category": "servicedesk", "icon": "📥",
     "name": "Petición de Servicio",
     "description": "Petición de un servicio del catálogo: si el servicio pide aprobación, el ticket nace pendiente y no se puede empezar, resolver ni cerrar hasta que decide su aprobador (o un administrador); rechazar cancela el ticket con el motivo y el solicitante recibe la decisión.",
     "steps": ["Petición desde el catálogo de servicios", "Aprobación si el servicio la pide (su aprobador o un administrador)", "En curso (no se puede empezar mientras la aprobación está pendiente)", "Resuelta", "Cerrada, o cancelada con motivo si se rechaza"]},
    {"key": "ticket_assignment_ml", "category": "servicedesk", "icon": "🤖",
     "name": "Asignación Inteligente (ML)",
     "description": "Routing automático del ticket al agente óptimo.",
     "steps": ["Ticket creado", "Extraer features", "Predecir agente", "Validar carga", "Asignar"]},
    {"key": "auto_resolution", "category": "servicedesk", "icon": "✨",
     "name": "Auto-Resolución",
     "description": "Sugerencia y aplicación automática de resolución vía IA.",
     "steps": ["Ticket entrante", "Buscar similares", "Confidence score", "Sugerir respuesta", "Auto-cerrar"]},
    {"key": "alert_correlation", "category": "servicedesk", "icon": "🔗",
     "name": "Correlación de Alertas",
     "description": "Agrupación de alertas relacionadas en un único incidente.",
     "steps": ["Alerta entrante", "Buscar correlación", "Agrupar", "Crear incidente padre", "Notificar"]},
    {"key": "voice_agent_ivr", "category": "servicedesk", "icon": "📞",
     "name": "Agente de Voz / IVR",
     "description": "Flujo conversacional del agente de voz para soporte.",
     "steps": ["Llamada entrante", "Identificar usuario", "Intent detection", "Resolver / escalar", "Cierre llamada"]},
    {"key": "multichannel_intake", "category": "servicedesk", "icon": "📨",
     "name": "Intake Multi-Canal",
     "description": "Recepción de tickets desde email, chat, portal, móvil. Sin empresa destinataria (dirección o número de ninguna empresa, con varias empresas) el mensaje se ignora y no se abre ticket. Una dirección o número declarado por varias empresas va a la única que ha verificado su propiedad; si ninguna, se ignora.",
     # 24-11-2026 (migración 208, docs/seguridad/empresa_obligatoria.md §6): paso de empresa destinataria.
     "steps": ["Mensaje entrante", "Identificar empresa destinataria (sin ella, se ignora)", "Normalizar canal", "Extraer datos", "Crear ticket", "Confirmación"]},
    # 24-11-2026 (docs/portal/CHAT_DEL_PORTAL.md): chat del portal con adjuntos y llamadas que
    # solo inicia el operador (el cliente acepta o rechaza; 403 si intenta llamar).
    # 24-11-2026 (migración 214): paso de consentimiento de grabación (CHAT_DEL_PORTAL §11).
    {"key": "portal_conversation", "category": "servicedesk", "icon": "💬",
     "name": "Conversación del portal (chat y llamadas)",
     "description": "Chat operador-cliente (conversaciones formales, chat de colaboración y chat en vivo de Soporte): adjuntos validados (contenido, AV/DLP, tipos y tamaño por empresa); llamada o videollamada solo iniciada por el operador, el cliente acepta o rechaza; grabación solo si la empresa la permite, la propone el operador y el cliente consiente (puede retirarlo).",
     "steps": ["Mensaje del cliente", "Validar adjuntos (contenido, AV/DLP)", "Política GRC y aprobación", "Respuesta del operador", "Operador inicia llamada o videollamada", "Cliente acepta o rechaza", "Consentimiento de grabación del cliente (opcional; retirable)", "Grabación en el servidor y transcripción (egress de la empresa; lo confidencial, solo STT local)", "Llamada y cierre", "Conversación atendida"]},
    {"key": "escalation_routing", "category": "servicedesk", "icon": "🚨",
     "name": "Escalado",
     "description": "Reglas de escalado por SLA, prioridad y on-call.",
     "steps": ["Threshold check", "Identificar destino", "Notificar", "Re-asignar", "Auditar"]},
    {"key": "sla_monitoring", "category": "servicedesk", "icon": "⏱️",
     "name": "Monitorización de SLA",
     "description": "Vigilancia continua de plazos SLA del ticket.",
     "steps": ["Ticket abierto", "OK", "At risk", "Breach", "Reportar"]},
    {"key": "major_incident", "category": "servicedesk", "icon": "🔥",
     "name": "Incidencia Mayor",
     "description": "Incidente crítico declarado (P1 o P2) con su impacto: responsable del incidente y de la comunicación, cronología y avisos, resolución con su resumen y cierre.",
     "steps": ["Declarar (P1 o P2) con su impacto", "Responsable del incidente y de la comunicación", "Cronología y avisos a los afectados", "Resolver con resumen de la resolución", "Cerrar"]},
    {"key": "oncall_scheduling", "category": "servicedesk", "icon": "📅",
     "name": "Planificación On-Call",
     "description": "Rotación y asignación de guardias.",
     "steps": ["Definir rotación", "Asignar turno", "Notificar", "Activar guardia", "Cierre turno"]},

    # ── Change Management ─────────────────────────────────────────────────────
    {"key": "change_management", "category": "servicedesk", "icon": "🔄",
     "name": "Gestión de Cambios",
     "description": "Proceso ITIL para la solicitud, evaluación, aprobación e implementación de cambios en TI. El riesgo del cambio es una sola puntuación (reglas e histórico de incidentes de los CI); la IA la explica y propone mitigaciones, no la sustituye.",
     "steps": ["Borrador", "Enviado", "Revisión CAB (votación; el solicitante no vota)", "Aprobado (quórum, dirección fuera del CAB o estándar de bajo riesgo)", "Programado (ventana libre del calendario)", "En ejecución", "Implementado", "Revisión posterior (PIR)", "Cerrado (éxito o fallo) o cancelado"]},
    {"key": "cab_review", "category": "servicedesk", "icon": "🧑‍⚖️",
     "name": "Comité CAB",
     "description": "Revisión y aprobación de un cambio por el comité: de proyecto o ITIL, con las mismas reglas de quórum, votos en una sola tabla y quien pidió el cambio sin voto (segregación de funciones registrada).",
     "steps": ["Cambios pendientes", "Convocar CAB (sin quien pidió el cambio)", "Debate", "Votación (quórum común; quien pidió no vota)", "Decisión registrada"]},
    {"key": "change_impact_analysis", "category": "servicedesk", "icon": "📊",
     "name": "Análisis de Impacto",
     "description": "Evaluación de impacto en CMDB y servicios.",
     "steps": ["Cambio propuesto", "Identificar CIs afectados", "Calcular riesgo", "Documentar", "Adjuntar al RFC"]},
    {"key": "change_rollout", "category": "servicedesk", "icon": "🚀",
     "name": "Despliegue Escalonado",
     "description": "Rollout por fases con puntos de control.",
     "steps": ["Aprobado", "Piloto", "Wave 1", "Wave 2", "Producción", "Cierre"]},
    # 30-11-2026 (docs/integraciones/TICKET_A_PR.md §1 y §7): del ticket al PR. Diagrama propio en el
    # catálogo del frontend (`estructura.ts`, `ticket_to_pr`) con las salidas de rechazo, bloqueo y
    # cancelación; se configura en /settings/ticket-a-pr.
    {"key": "ticket_to_pr", "category": "servicedesk", "icon": "🔀",
     "name": "Del ticket al PR (agente de código)",
     "description": "Desde un ticket, un bug o una tarea, un agente de código propone el arreglo como pull request: plan en un contenedor de solo lectura que aprueba una persona, construcción aislada, diff y tests comprobados, PR en una rama nueva unido a un cambio ITSM que pasa por el CAB. contecflow nunca fusiona: lo hace siempre una persona. Rechazo del plan, bloqueo por el diff o los tests y cancelación terminan la ejecución sin PR. Se configura en Configuración › Del ticket al PR (/settings/ticket-a-pr).",
     "steps": ["Lanzar desde el ticket o la tarea (instrucción sin datos personales)", "Plan en un contenedor de solo lectura", "Aprobación humana del plan (opcionalmente, otra persona)", "Construcción aislada desde el mismo commit", "Comprobación del diff y de los tests (bloqueo si falla)", "PR en una rama nueva", "Cambio ITSM enlazado al ticket y al PR", "CAB (quien lanzó no vota)", "Fusión siempre por una persona"]},

    # ── Problem Management & Knowledge ────────────────────────────────────────
    {"key": "problem_management", "category": "servicedesk", "icon": "🧩",
     "name": "Gestión de Problemas",
     "description": "Problema detrás de incidentes repetidos: se investiga la causa raíz; si aún no hay solución definitiva se registra como error conocido con su solución temporal y fecha de revisión (al caducar vuelve a investigación); después se resuelve y se cierra.",
     "steps": ["Abierto", "Investigando", "Error conocido", "Resuelto", "Cerrado"]},
    {"key": "rca_wizard", "category": "servicedesk", "icon": "🔍",
     "name": "Asistente RCA",
     "description": "Investigación guiada de causa raíz (5 Whys).",
     "steps": ["Definir problema", "Recopilar datos", "5 Whys", "Causa raíz", "Plan acción"]},
    {"key": "kedb_lookup", "category": "servicedesk", "icon": "📚",
     "name": "Base de Errores Conocidos",
     "description": "Consulta y sugerencia de soluciones existentes.",
     "steps": ["Síntomas detectados", "Buscar KEDB", "Match score", "Aplicar workaround", "Feedback"]},
    {"key": "kb_authoring", "category": "servicedesk", "icon": "✍️",
     "name": "Creación de Artículos KB",
     "description": "Artículo de la base de conocimiento: borrador, revisión por un revisor (publicar o devolver con motivo), publicado e indexado; un barrido avisa de caducados y contradicciones y recoge preguntas sin respuesta; al final, archivado.",
     "steps": ["Borrador", "Enviado a revisión", "Revisión: publicar o devolver con motivo", "Publicado e indexado", "Revisión de caducados, contradicciones y huecos (barrido)", "Archivado"]},
    {"key": "smart_catalog", "category": "servicedesk", "icon": "🛍️",
     "name": "Catálogo Inteligente",
     "description": "Catálogo de servicios con sugerencias contextuales.",
     "steps": ["Cliente busca", "Recomendaciones IA", "Selección", "Solicitud", "Tracking"]},

    # ── Project Delivery & Tasks ──────────────────────────────────────────────
    {"key": "project_lifecycle", "category": "proyectos", "icon": "📋",
     "name": "Ciclo de Vida de Proyecto",
     "description": "Estados de un proyecto desde planificación a cierre.",
     "steps": ["Planificación", "Activo", "On hold", "Pausado", "Completado", "Cerrado"]},
    {"key": "task_workflow", "category": "proyectos", "icon": "✅",
     "name": "Workflow de Tareas",
     "description": "Estados estándar de una tarea ágil.",
     "steps": ["Backlog", "To-do", "En progreso", "Bloqueada", "Revisión", "Hecha"]},
    {"key": "project_phase", "category": "proyectos", "icon": "🏁",
     "name": "Fases de Proyecto",
     "description": "Hitos por fase y aprobación de paso de gate.",
     "steps": ["Inicio", "Diseño", "Construcción", "Pruebas", "Aceptación", "Cierre"]},
    {"key": "task_auto_assignment", "category": "proyectos", "icon": "🎯",
     "name": "Auto-Asignación de Tareas",
     "description": "ML asigna la tarea al miembro más adecuado del equipo.",
     "steps": ["Tarea creada", "Extraer skills requeridos", "Score por usuario", "Capacidad", "Asignar"]},
    {"key": "sprint_planning", "category": "proyectos", "icon": "🏃",
     "name": "Planificación de Sprint",
     "description": "Sprint Scrum del proyecto: se planifica con sus tareas y puntos, se inicia (solo uno activo por proyecto), se ejecuta y al cerrarlo se calculan los puntos completados y la velocidad; lo que no se terminó vuelve al backlog.",
     "steps": ["Sprint en planificación (tareas y puntos)", "Iniciar (un solo sprint activo por proyecto)", "En curso", "Cerrar: puntos completados y velocidad", "Lo no terminado vuelve al backlog"]},

    # ── Approvals & Finance ───────────────────────────────────────────────────
    {"key": "multi_level_approval", "category": "admin", "icon": "✔️",
     "name": "Aprobación Multinivel",
     "description": "Cadena de aprobaciones con escalado y delegación.",
     "steps": ["Solicitud", "Nivel 1", "Nivel 2", "Decisión final", "Notificación"]},
    {"key": "timesheet_approval", "category": "rrhh", "icon": "🕒",
     "name": "Aprobación de Timesheets",
     "description": "Parte semanal de horas: se imputa en borrador, se envía la semana y la revisa otra persona (nunca el propio parte), que lo aprueba o lo devuelve o rechaza para corregirlo; lo aprobado queda como imputaciones aprobadas.",
     "steps": ["Imputar horas (borrador)", "Enviar la semana", "Revisión (nunca el propio parte)", "Aprobar, o devolver o rechazar para corregir", "Imputaciones aprobadas"]},
    {"key": "expense_approval", "category": "finanzas", "icon": "🧾",
     "name": "Aprobación de Gastos",
     "description": "Gasto con su justificante: al enviarlo se aplican las políticas y el control presupuestario; lo aprueba otra persona (nunca el propio gasto), el rechazado vuelve a borrador y el reembolso queda auditado.",
     "steps": ["Borrador", "Enviar (políticas y control presupuestario)", "Aprobación (nunca el propio gasto)", "Aprobado o rechazado (el rechazado vuelve a borrador)", "Reembolsado (auditado; nunca el propio)"]},
    # 30-11-2026 (gestor documental F1, docs/DOCUMENTOS.md §5): sobre los estados de versión.
    {"key": "document_approval", "category": "admin", "icon": "📄",
     "name": "Aprobación de documento",
     "description": "Una versión nueva de un documento cuyo tipo (o él mismo) pide aprobación nace en borrador, va al flujo del tipo y, aprobada por alguien que no la subió ni la envió, pasa a vigente; la anterior queda obsoleta.",
     "steps": ["Versión en borrador", "Enviar a aprobación (flujo del tipo)", "Aprobar o rechazar (nunca quien la subió)", "Vigente (la anterior, obsoleta)", "Próxima revisión según el tipo"]},
    {"key": "invoice_workflow", "category": "finanzas", "icon": "💶",
     "name": "Workflow de Facturas",
     "description": "Ciclo de la factura: borrador, aprobación previa si la empresa tiene flujo de facturas, enviada, vencida si no se cobra y pagada o cancelada (la cancelación libera lo facturado). Todo cambio queda auditado.",
     "steps": ["Borrador", "Aprobación (si la empresa tiene flujo de facturas)", "Enviada", "Vencida (si no se cobra a tiempo)", "Pagada o cancelada"]},
    {"key": "milestone_billing", "category": "finanzas", "icon": "🎯",
     "name": "Facturación por Hitos",
     "description": "Hito del proyecto con su importe: se completa, se pide su aprobación, lo aprueba otra persona (nunca quien la pidió) y solo entonces se genera su factura, una sola vez.",
     "steps": ["Hito del proyecto (pendiente)", "Completar (se puede deshacer hasta aprobarlo)", "Pedir aprobación", "Aprobar o rechazar (nunca quien la pidió)", "Generar la factura del hito (solo aprobado y con importe)"]},
    {"key": "revenue_recognition", "category": "finanzas", "icon": "📈",
     "name": "Reconocimiento de Ingresos (ASC606)",
     "description": "Ingresos por contrato según ASC 606: obligaciones de desempeño con su método de reconocimiento, cálculo mensual de lo reconocido, diferido y no facturado, reversiones y cierre contable del mes, que bloquea las entradas del periodo.",
     "steps": ["Contrato de ingresos (ASC 606)", "Obligaciones de desempeño con su método (tiempo, hito, consumo, lineal, avance o contrato completado)", "Reconocimiento mensual (programado o manual): reconocido, diferido o no facturado", "Revertir entradas si hace falta", "Cierre del periodo (bloquea sus entradas)"]},

    # ── AI/ML & Analytics Workflows ───────────────────────────────────────────
    {"key": "churn_prediction", "category": "crm", "icon": "📉",
     "name": "Predicción de Churn",
     "description": "Detección temprana de clientes en riesgo.",
     "steps": ["Recoger features", "Inferencia ML", "Score", "Alerta CSM", "Plan retención"]},
    {"key": "anomaly_detection", "category": "admin", "icon": "🛡️",
     "name": "Detección de Anomalías de Login",
     "description": "Los eventos de seguridad pasan por reglas de detección (fuerza bruta, credenciales, MFA, país nuevo, Tor, VPN, escalada, abuso de API); se registra la anomalía con su severidad y una detección que un analista convierte en incidente, contiene o descarta y resuelve. No bloquea cuentas por sí misma.",
     "steps": ["Evento de seguridad (acceso, MFA, ABAC, límite de peticiones)", "Reglas de detección (umbral por ventana o histórico de 30 días)", "Anomalía de acceso con su severidad", "Abrir o acumular la detección (MITRE, cadena de ataque)", "Incidente abierto por un analista (investigando)", "Contener o marcar falso positivo", "Resolver"]},
    {"key": "revenue_forecast", "category": "finanzas", "icon": "🔮",
     "name": "Forecasting de Ingresos",
     "description": "Proyección de ingresos basada en pipeline.",
     "steps": ["Snapshot pipeline", "Ponderar oportunidades", "Modelo predictivo", "Generar forecast", "Publicar"]},
    {"key": "incident_predictions", "category": "servicedesk", "icon": "📊",
     "name": "Predicciones de Incidencias",
     "description": "Predicción de MTTR y volumen de tickets.",
     "steps": ["Datos históricos", "Entrenar", "Inferencia", "Dashboard", "Reentrenar"]},
    {"key": "semantic_feedback", "category": "servicedesk", "icon": "🧠",
     "name": "Loop de Feedback Semántico",
     "description": "Aprendizaje continuo a partir del feedback del usuario.",
     "steps": ["Predicción IA", "Recibir feedback", "Etiquetar", "Reentrenar", "Desplegar v+1"]},
    {"key": "project_overrun_ml", "category": "proyectos", "icon": "⚠️",
     "name": "Predicción de Sobrecoste",
     "description": "Riesgo de proyecto con una sola fuente: estado actual y previsión, semáforo único y alerta al nivel que fija la empresa.",
     "steps": ["Snapshot proyecto", "Estado actual y previsión", "Semáforo único", "Alerta al nivel de la empresa", "Mitigación"]},

    # ── Workforce & HR ────────────────────────────────────────────────────────
    {"key": "performance_review", "category": "rrhh", "icon": "🌟",
     "name": "Ciclo de Performance Review",
     "description": "Ciclo de evaluación (trimestral, anual…): cuestionario en borrador, activación, evaluaciones de la propia persona, pares, responsable y ascendentes según lo que incluya el ciclo, envío, cierre y planes de desarrollo con objetivos.",
     "steps": ["Ciclo en borrador con su cuestionario", "Activar el ciclo", "Evaluaciones: la propia persona, pares, responsable y ascendentes (según el ciclo)", "Enviar cada evaluación", "Cerrar el ciclo y planes de desarrollo con objetivos"]},
    {"key": "review_360", "category": "rrhh", "icon": "🔄",
     "name": "Review 360°",
     "description": "Campaña 360 de una persona dentro de un ciclo: la lanza su responsable (o administración y RR. HH.) con sus evaluadores y umbral de anonimato; cada evaluador recibe su evaluación, hay recordatorios y al cerrar los resultados quedan congelados en un panel y un PDF que respetan el anonimato.",
     "steps": ["Lanzar la campaña de una persona (solo a reportes directos, salvo administración y RR. HH.)", "Evaluadores: la propia persona, responsable, pares y ascendentes (umbral de anonimato)", "Activar: cada evaluador recibe su evaluación pendiente", "Responder, con recordatorios", "Cerrar (resultados congelados) y panel o PDF respetando el anonimato"]},
    {"key": "absence_request", "category": "rrhh", "icon": "🏖️",
     "name": "Solicitud de Ausencia",
     "description": "Ausencia por días u horas: se validan las políticas, el saldo y el cupo (con lista de espera si está lleno); la aprueba el flujo del tipo (nunca el propio solicitante), la aprobada reserva cupo y al cancelar se suelta la plaza y se promueve al siguiente de la lista.",
     "steps": ["Solicitud (días u horas)", "Validar políticas, saldo y cupo (lista de espera si está lleno)", "Aprobación por el flujo del tipo (nunca el propio solicitante)", "Aprobada o rechazada (reserva de cupo)", "Cancelar, ampliar o promover desde la lista de espera"]},
    {"key": "resource_forecast", "category": "rrhh", "icon": "📆",
     "name": "Forecast de Recursos",
     "description": "Proyección de capacidad vs. demanda.",
     "steps": ["Capacidad actual", "Demanda prevista", "Gap analysis", "Plan staffing", "Publicar"]},
    {"key": "training_plan", "category": "rrhh", "icon": "🎓",
     "name": "Plan de Formación",
     "description": "Asignación y seguimiento de cursos.",
     "steps": ["Detectar gap", "Asignar curso", "En progreso", "Completado", "Certificado"]},
    {"key": "onboarding", "category": "rrhh", "icon": "🚪",
     "name": "Onboarding de Empleado",
     "description": "Alta y formación inicial.",
     "steps": ["Pre-boarding", "Día 1", "Semana 1", "Mes 1", "Confirmación"]},

    # ── Governance, GDPR, Compliance ──────────────────────────────────────────
    {"key": "gdpr_request", "category": "admin", "icon": "🔐",
     "name": "Solicitud GDPR",
     "description": "Solicitud RGPD (acceso, portabilidad, supresión, rectificación o limitación) en un solo registro, también la de BI, que registra la administración, o la propia persona desde «Mis datos personales» (también contactos del portal, por su correo; avisa a los administradores), con su plazo legal: se comprueba la persona y que no haya bloqueo legal, se procesa en una sola transacción y la copia se guarda cifrada y caduca; la limitación queda vigente hasta que se levanta con motivo; el rechazo lleva motivo y no lo hace el interesado ni quien la registró (segregación de funciones).",
     "steps": ["Registrar solicitud (administración o la propia persona) y fijar plazo (máximo configurable)", "Comprobar la persona en la empresa y los bloqueos legales", "Procesar: copia, supresión, rectificación o limitación según el tipo", "Completar, o rechazar con motivo (art. 12.4)", "Copia cifrada y con caducidad (acceso y portabilidad)", "Descarga auditada, purga de la copia caducada y levantamiento motivado de la limitación"]},
    {"key": "governance_compliance", "category": "admin", "icon": "🏛️",
     "name": "Compliance de Gobernanza",
     "description": "Verificación periódica de controles de gobernanza.",
     "steps": ["Definir control", "Auditar", "Hallazgos", "Remediación", "Cierre"]},
    {"key": "esign_workflow", "category": "admin", "icon": "🖋️",
     "name": "Firma Electrónica",
     "description": "Solicitud, firma y archivo de documento.",
     "steps": ["Preparar", "Enviar a firmar", "Firmado", "Archivar", "Notificar"]},
    {"key": "grc_audit", "category": "admin", "icon": "📋",
     "name": "Segregación de funciones y permisos (GRC)",
     "description": "Gobierno de accesos del GRC: matriz de permisos por rol, reglas de segregación de funciones (con su riesgo y el flujo que las mitiga), comprobación de violaciones por rol, resolución con nota e informe de evidencias medido sobre el sistema con su historial auditado. Las auditorías de cumplimiento se ejecutan en el módulo de Auditorías.",
     "steps": ["Matriz de permisos por rol (cambios auditados)", "Reglas SoD (riesgo y flujo que las mitiga; se retiran, no se borran)", "Comprobar violaciones por rol (matriz y roles declarados)", "Resolver la violación con nota y quién (una sola vez)", "Informe de evidencias e historial de auditoría GRC"]},
    {"key": "uat_acceptance", "category": "proyectos", "icon": "🧪",
     "name": "UAT — User Acceptance Testing",
     "description": "Aceptación de entregables por el cliente en el portal: el equipo prepara la sesión con sus casos y el entorno (las credenciales de prueba se guardan cifradas), el cliente con permiso de aprobar ejecuta los casos (pendiente, superado, fallido u omitido), reporta defectos y firma con superada, fallida o condicionada; cualquier otro resultado se rechaza.",
     "steps": ["Plan UAT", "Ejecución", "Defectos", "Re-test", "Aceptado"]},

    # ── Configuration, Integration, Data ──────────────────────────────────────
    {"key": "workflow_blueprint", "category": "servicedesk", "icon": "🧱",
     "name": "Blueprint de Workflow",
     "description": "Diseño visual de workflows declarativos del Service Desk.",
     "steps": ["Borrador", "Compilar reglas", "Publicar", "En uso", "Archivado"]},
    {"key": "automation_workflow", "category": "admin", "icon": "⚙️",
     "name": "Workflow de Automatización",
     "description": "Triggers + condiciones + acciones programáticas.",
     "steps": ["Borrador", "Activo", "Disparado", "Pausado", "Archivado"]},
    {"key": "data_import", "category": "admin", "icon": "📥",
     "name": "Importación de Datos",
     "description": "Carga masiva CSV / Excel.",
     "steps": ["Subir archivo", "Validación", "Procesando", "Completado", "Reporte"]},
    {"key": "jira_sync", "category": "admin", "icon": "🔁",
     "name": "Sincronización con Jira",
     "description": "Sync continuo bidireccional con Jira.",
     "steps": ["Pull Jira", "Diff", "Push local", "Reconciliar", "Próximo ciclo"]},
    {"key": "etl_pipeline", "category": "admin", "icon": "🛠️",
     "name": "Pipeline ETL",
     "description": "Extracción, transformación y carga en el data warehouse.",
     "steps": ["Extract", "Transform", "Validate", "Load", "Quality check"]},
    {"key": "data_governance_review", "category": "admin", "icon": "📊",
     "name": "Revisión Data Governance",
     "description": "Aprobación de datasets y políticas de acceso. Catalogar y clasificar incluye la sensibilidad de las columnas de la capa semántica del motor analítico (pública, interna, personal, salarial).",
     "steps": ["Catalogar", "Clasificar", "Aprobación", "Publicado", "Auditoría"]},
    # Motor analítico, fase F6 (30-11-2026; docs/MOTOR_ANALITICO.md, decisión D9): la métrica certificada no la certifica quien la creó.
    {"key": "metric_certification", "category": "admin", "icon": "✅",
     "name": "Certificación de métricas",
     "description": "Una métrica del catálogo analítico pasa de propuesta a certificada: ensayo contra los datos, revisión de negocio y certificación por un administrador distinto del autor (separación de funciones). Solo las certificadas responden en las preguntas, los informes y las alertas; se revisan cada cierto tiempo y se retiran si dejan de valer.",
     "steps": ["Propuesta (autor)", "Ensayo y validación contra los datos", "Revisión de negocio", "Certificación (administrador distinto del autor)", "Publicada en el catálogo", "Revisión periódica", "Retirada (auditada)"]},
    {"key": "analytics_question_review", "category": "admin", "icon": "🧪",
     "name": "Revisión de preguntas analíticas",
     "description": "Una pregunta valorada en negativo, o respondida con confianza frágil, se revisa: se corrige la capa semántica o el catálogo, o se valida como ejemplo del banco de preguntas; después se vigila la deriva de la confianza.",
     "steps": ["Valoración negativa o confianza frágil", "Triaje", "Corrección del catálogo o ejemplo validado", "Publicado en el banco de ejemplos", "Deriva vigilada"]},
    # ── Certificaciones (migración 212, docs/CERTIFICACIONES.md) ──────────────
    {"key": "cert_program", "category": "admin", "icon": "🏅",
     "name": "Programa de certificación",
     "description": "Alcance, declaración de aplicabilidad, implantación, pruebas independientes, auditorías y certificado (ISO 27001, TISAX, NIS2, SOX, J-SOX, IEC 62443).",
     "steps": ["Alcance y objetivos", "Análisis de carencias y riesgos", "Declaración de aplicabilidad", "Implantación de controles", "Pruebas de eficacia (otra persona)", "Auditoría interna", "Revisión por la dirección", "Auditoría de certificación", "Certificado vigente"]},
    {"key": "cert_audit_capa", "category": "admin", "icon": "🔎",
     "name": "Auditoría, hallazgo y acción correctiva",
     "description": "De la auditoría al cierre del hallazgo: acción correctiva como tarea, verificación de eficacia y cierre por otra persona.",
     "steps": ["Auditoría planificada", "Muestras y trabajo de campo", "Hallazgo registrado", "Acción correctiva (tarea)", "Acción hecha", "Verificación de eficacia (otra persona)", "Hallazgo corregido", "Cierre (no quien corrigió)"]},
    {"key": "nis2_incident", "category": "admin", "icon": "🚨",
     "name": "Incidente notificable NIS2",
     "description": "Incidente significativo desde el Service Desk con los relojes de 24 h, 72 h y 1 mes y el registro de comunicaciones a la autoridad.",
     "steps": ["Incidente detectado (ticket)", "Evaluación de significatividad", "Alerta temprana (24 h)", "Notificación (72 h)", "Informes intermedios", "Informe final (1 mes)", "Cierre y lecciones"]},
    # Certificar contecflow (propuesta §5, 29-11-2026; docs/seguridad/ciclo_de_desarrollo_seguro.md)
    {"key": "product_release", "category": "admin", "icon": "🏷️",
     "name": "Versión del producto: revisión independiente → SBOM → firma → despliegue",
     "description": "Paso a producción de contecflow por versión: otra persona revisa todos los commits, se generan el SBOM y el análisis de dependencias, se firma la etiqueta con su manifiesto y se despliega la etiqueta (sin hooks ni CI).",
     "steps": ["Cambios en main con prueba general", "Estado de la versión", "Revisión independiente (otra persona)", "SBOM y análisis de dependencias", "Manifiesto y etiqueta firmada (obligatoria en producción)", "Despliegue de la etiqueta", "Evidencias en Certificaciones"]},
    # 29-11-2026 (migración 217, docs/seguridad/multitenant.md §6.2): el bot de Teams ya no
    # identifica por nombre visible; solo por el vínculo de la persona.
    {"key": "bot_identity_link", "category": "admin", "icon": "🔗",
     "name": "Vincular persona con el bot de Teams",
     "description": "El bot de Teams reconoce a quien escribe solo por el vínculo de su identidad de Entra ID (tenant + aadObjectId, firmados por Microsoft), nunca por su nombre visible. La persona pide un código de un solo uso en su perfil y lo escribe al bot; sin vínculo, el bot no identifica a nadie y explica cómo vincularse.",
     "steps": ["Pedir código en el perfil (30 min; solo se guarda su huella)", "Escribir «vincular <código>» al bot", "Comprobar firma de Microsoft, código y tenant de la empresa", "Guardar vínculo tenant + aadObjectId (auditado)", "El bot reconoce por el vínculo (sin él, pide vincular)", "Quitar vínculo (persona, administrador o RGPD)"]},
    # 30-11-2026 (migración 220, docs/seguridad/multitenant.md §5.1 y §7): el superadmin elige
    # empresa con motivo y caducidad; sus lecturas, en un registro agregado por franja.
    {"key": "superadmin_company_access", "category": "admin", "icon": "🛡️",
     "name": "Acceso del superadmin a los datos de una empresa",
     "description": "El superadmin de la plataforma solo ve o cambia datos de una empresa tras elegirla con un motivo y una caducidad; su sesión queda filtrada y vigilada como la de cualquier usuario de esa empresa, con su propia identidad. La elección, el cambio y la salida quedan en la auditoría de la empresa y en la de la plataforma, y sus lecturas en un registro agregado por franja que ve la administración de la empresa.",
     "steps": ["Elegir empresa en el selector (solo superadmin)", "Indicar motivo y duración (con tope)", "Auditar la elección en la empresa y en la plataforma", "Trabajar con la sesión filtrada a esa empresa (identidad propia)", "Registrar lecturas agregadas por franja (auditadas)", "Salir, cambiar o caducar (auditado)", "Revisión por la administración de la empresa (auditoría e informe de cumplimiento)"]},
    # 30-11-2026 (gestor documental F1, migración 222, docs/DOCUMENTOS.md §7).
    {"key": "document_periodic_review", "category": "admin", "icon": "🔁",
     "name": "Revisión periódica de documento",
     "description": "Los documentos vigentes cuyo tipo fija una revisión cada N meses se revisan a tiempo: la tarea diaria avisa a su autor cuando vence, quien lo revisa lo marca como revisado (auditado) o sube una versión nueva, que vuelve a pasar por la aprobación del tipo.",
     "steps": ["Versión vigente con revisión del tipo (meses)", "Aviso al autor al vencer (tarea diaria)", "Revisar el contenido", "Marcar revisado o subir versión nueva", "Aprobación de la versión nueva si el tipo la pide", "Siguiente plazo de revisión"]},
    {"key": "document_retention_disposition", "category": "admin", "icon": "🗄️",
     "name": "Disposición al fin de la retención",
     "description": "Cuando vence la retención de un documento (la mayor de su tipo y su carpeta), según el tipo va a la papelera, queda pendiente de decisión de la dirección (eliminar o conservar más días) o se conserva. Lo que coincide con un bloqueo legal no se toca; la papelera se purga pasados los días de la empresa, salvo lo bloqueado.",
     "steps": ["Retención vencida (tipo y carpeta)", "Comprobar bloqueo legal (también por carpeta)", "Disposición del tipo: papelera, decisión o conservar", "Decisión de la dirección (eliminar o conservar)", "Papelera con restauración", "Purga pasados los días de la empresa (salvo bloqueo)", "Auditoría encadenada de cada paso"]},
    # Auditorías de todo tipo (migración 225, 30-11-2026; docs/AUDITORIAS.md §8): ciclo de la auditoría
    # y ciclo hallazgo → acción (generaliza `cert_audit_capa`, que se conserva como variante).
    {"key": "audit_execution", "category": "admin", "icon": "📋",
     "name": "Ciclo de una auditoría",
     "description": "Una auditoría de cualquier tipo (5S, LPA, ISO, proveedor, inspección, certificación…) desde que se planifica hasta que se cierra: se asigna a un auditor que no es el responsable del ámbito si el tipo exige independencia; un solo auditor la ejecuta con la versión congelada del formulario, evaluada al momento con la misma lógica en el navegador y en el servidor; fotos y adjuntos van a Documentos y las firmas se hacen en pantalla; también se puede hacer en el móvil sin conexión (PWA): se descarga la auditoría, lo hecho queda cifrado en el dispositivo y se sincroniza al volver la red, y si otra persona la tomó entretanto se guarda como copia para resolver; se envía completa con nota y semáforo, la revisa otra persona (los hallazgos propuestos pasan a hallazgos), sale el informe PDF con la marca de la empresa y se cierra con conclusión; nunca como favorable con una no conformidad mayor abierta.",
     "steps": ["Planificada (plan, programa o a mano)", "Asignada (el auditor no es el responsable del ámbito si el tipo exige independencia)", "En curso: un auditor la bloquea y responde con la versión congelada del formulario (también sin conexión en el móvil)", "Respuestas evaluadas al momento; fotos y adjuntos en Documentos; firma en pantalla (ubicación solo si el tipo la pide); sin conexión, cola cifrada que se sincroniza al volver la red (conflictos guardados como copia); fotos revisadas antes de guardarlas (caras difuminadas) y vídeo comprimido en el dispositivo; QR del ámbito leído con la cámara para comprobar el sitio; también sin conexión para quien la hace desde fuera", "Enviada (completa, con nota y semáforo del tipo)", "Revisión por otra persona: hallazgos propuestos → hallazgos", "Firma del auditado si el tipo la pide e informe PDF con la marca de la empresa", "Cerrada con conclusión (nunca favorable con NC mayor abierta)"]},
    {"key": "audit_nonconformity_capa", "category": "admin", "icon": "🛠️",
     "name": "Hallazgo, no conformidad y acción",
     "description": "Del hallazgo al cierre en cualquier auditoría (generaliza el de Certificaciones y los dos salen en la misma bandeja): clasificación permitida por el tipo, contención inmediata o corrección en el sitio, análisis de causa con el método elegido (simple, 5 porqués, Ishikawa, 8D), acción de contención, correctiva, preventiva o de mejora que nace como tarea, verificación de eficacia por otra persona a partir de la fecha programada y cierre por quien no corrigió; o destino a un riesgo o a una lección aprendida existentes.",
     "steps": ["Hallazgo registrado y clasificado (según el tipo)", "Contención o corrección en el sitio", "Análisis de causa (simple, 5 porqués, Ishikawa, 8D)", "Acción de contención, correctiva, preventiva o de mejora (tarea)", "Acción hecha (la tarea se cierra y se programa la verificación)", "Verificación de eficacia (otra persona, a partir de la fecha)", "Destino: acción, riesgo o lección aprendida", "Cierre (no quien corrigió ni hizo sus acciones)"]},
    # Auditorías F1 (30-11-2026, docs/AUDITORIAS.md §10.5): ciclo de una plantilla de formulario.
    {"key": "audit_template_publication", "category": "admin", "icon": "📝",
     "name": "Publicación de una plantilla de formulario",
     "description": "Una plantilla de formulario (auditorías y los cuestionarios de PIR, ciclos de evaluación, actas de ALM, formularios públicos y Service Desk, cada uno con las reglas de su módulo) pasa de borrador a publicada: se diseña en el constructor común, se traduce con el traductor del motor, se valida entera y la publica una persona (otra distinta si la empresa separa diseño y publicación). La versión publicada queda congelada con su huella y es la que usan las auditorías nuevas; para cambiarla se abre una versión nueva y se compara con la anterior, que se conserva.",
     "steps": ["Borrador (nuevo, duplicado, importado o generado desde una norma)", "Constructor: secciones, preguntas, lógica, pesos y evidencias", "Traducción de los textos a los idiomas de la versión (la revisa una persona)", "Validación completa (tipos, lógica sin ciclos, pesos, textos)", "Publicación (otra persona si la empresa separa diseño y publicación)", "Versión congelada con huella SHA-256 y vigente", "Cambios en una versión nueva, con diferencias; la anterior se conserva"]},
    # Auditorías F3 (30-11-2026, docs/AUDITORIAS.md §12): planificación, LPA y escalado.
    {"key": "audit_program", "category": "admin", "icon": "🗓️",
     "name": "Programa anual de auditorías y planes recurrentes",
     "description": "Programa anual de auditorías (ISO 19011) con sus planes recurrentes: se propone con objetivos, riesgos y alcance, lo aprueba la dirección y sus planes (tipo, ámbitos del árbol sede › planta › área › línea › puesto, recurrencia, ventana, auditores y estrategia de asignación) generan solas las auditorías por el planificador común, sin duplicar aunque corran dos procesos; la asignación rota, salta ausencias y respeta la independencia del tipo; el cumplimiento del plan se sigue en el calendario.",
     "steps": ["Programa propuesto (objetivos, riesgos y alcance)", "Aprobación del programa (quien lo propone no lo aprueba)", "Planes recurrentes: tipo, ámbitos, recurrencia, ventana, auditores y estrategia", "Generación automática por el planificador común (sin duplicados)", "Asignación con rotación, sin ausencias y con la independencia del tipo", "Aviso previo al auditor", "Seguimiento del cumplimiento (también en el panel del catálogo analítico): a tiempo, tarde, vencidas y pendientes", "Cierre y revisión del programa"]},
    {"key": "layered_process_audit", "category": "admin", "icon": "🧅",
     "name": "Auditoría por capas (LPA)",
     "description": "El mismo proceso lo auditan varios niveles de la empresa (jefe de equipo, supervisión, jefatura, dirección), cada uno con su rol y su frecuencia: cada auditoría lleva preguntas cortas del banco elegidas al azar o rotando para que no se respondan de memoria, lo que se pueda se corrige en el sitio y la cobertura por capa mide el cumplimiento del plan, el porcentaje de NOK y los NOK que se repiten.",
     "steps": ["Niveles de la empresa: rol, frecuencia y a quién escalan", "Plan LPA por nivel y ámbito (línea, puesto…)", "Preguntas del banco en cada ejecución (al azar o rotando)", "Ejecución por la persona del nivel; corrección en el sitio", "Hallazgos y acciones de los NOK", "Cobertura por capa (métrica del catálogo): cumplimiento, % de NOK y NOK repetidos", "Escalado al nivel superior si no se hace o sale en rojo"]},
    {"key": "lpa_escalation", "category": "admin", "icon": "📣",
     "name": "Escalado de auditorías",
     "description": "Reglas de escalado de la empresa sobre las auditorías: auditoría vencida sin hacer, acción vencida, no conformidad mayor abierta o auditoría con semáforo rojo, tras las horas que fije cada regla, avisan por el sistema común de avisos a quien corresponda (responsable, auditado, nivel superior, un rol o una persona), quedan registradas una vez por regla y objeto y, si la empresa tiene el proceso publicado, abren su seguimiento en el BPM; se dan por resueltas al hacerse o cerrarse.",
     "steps": ["Regla de la empresa: evento, horas y destino", "Tarea periódica: auditoría o acción vencida, NC mayor, nota roja", "Aviso a la persona de destino por el sistema común", "Registro del escalado (una vez por regla y objeto)", "Seguimiento en el BPM si la empresa tiene el proceso publicado", "Nivel siguiente si sigue sin resolverse", "Resuelto al hacerse o cerrarse (registro encadenado)"]},
    # Auditorías F5 (30-11-2026, docs/AUDITORIAS.md §14): auditor externo que ejecuta por enlace y autoevaluación
    # de proveedores y clientes desde sus portales.
    {"key": "external_audit", "category": "admin", "icon": "🔗",
     "name": "Auditoría por un auditor externo",
     "description": "Un auditor externo (de la ficha de auditores, con NDA, independencia declarada y sin conflictos si el tipo exige independencia) ejecuta una auditoría o las de un plan con un enlace personal: alcance mínimo, plazo con tope de la empresa, revocable, solo se guarda la huella del token y, si la empresa lo pide, entra con un código de un solo uso que llega a su correo (intentos limitados). Ejecuta con la misma pantalla y la misma evaluación que dentro, sube evidencias a Documentos y firma; cada consulta y cada acción quedan registradas. La revisa y la cierra una persona de la empresa.",
     "steps": ["Conceder el enlace (auditor con NDA e independencia; el auditado no lo concede)", "Correo al auditor en su idioma con el enlace", "Código de un solo uso por correo si la empresa lo exige (intentos limitados)", "Ejecución con la evaluación común: respuestas, evidencias y firma", "Envío (completa, con nota y semáforo) y aviso al responsable", "Revisión interna: hallazgos propuestos → hallazgos y acciones", "Cierre y revocación o caducidad del enlace (registro de cada acceso)"]},
    {"key": "supplier_audit", "category": "admin", "icon": "🤝",
     "name": "Autoevaluación de proveedor o cliente por el portal",
     "description": "La empresa asigna un formulario publicado a proveedores o clientes: nace una auditoría por destinatario y sus contactos reciben aviso y correo en su idioma. La responden en su portal con evidencias y firma (misma evaluación que dentro; solo ven lo suyo); la empresa la revisa y la convierte en hallazgos y acciones; la de un proveedor puede pasar a su evaluación de riesgo de Proveedores (propuesta desde los criterios de riesgo de las preguntas, que confirma una persona) y, si hace falta, nace la auditoría in situ desde la autoevaluación (a mano, o sola si llega en rojo y la empresa lo pide), con el mismo formulario y ámbito.",
     "steps": ["Asignar el formulario publicado a proveedores o clientes", "Aviso y correo a sus contactos del portal en su idioma", "Respuesta en el portal con evidencias y firma", "Envío y aviso al responsable", "Revisión: hallazgos propuestos → hallazgos y acciones", "Proveedor: evaluación de riesgo desde la autoevaluación (la confirma una persona)", "Auditoría in situ desde la autoevaluación (a mano o sola si llega en rojo; mismo formulario y ámbito) y cierre"]},
    # Auditorías F7 (30-11-2026, docs/AUDITORIAS.md §16.4): IA opcional, siempre como propuesta (D11).
    {"key": "audit_ai_assist", "category": "admin", "icon": "✨",
     "name": "Propuestas de IA en auditorías",
     "description": "Con la IA de auditorías activada por la empresa, una persona pide una propuesta: preguntas desde una norma de la biblioteca o un texto, el resumen de una auditoría o hallazgos con su causa raíz y acción al revisar. Va por el Hub de IA (proveedor y modelo por función, guardarraíles, redacción de datos personales, presupuesto, uso y coste registrados); lo que pase del tope de clasificación de la empresa solo va a una IA local y, sin ella, no se manda. Nada se guarda hasta que la persona lo confirma por las rutas de siempre.",
     "steps": ["Petición de una persona (constructor o revisión)", "Comprobar que la empresa tiene la IA activada", "Clasificación: interno o la más alta de las evidencias; tope y proveedor local", "Llamada por el Hub de IA (guardarraíles, presupuesto, uso y coste)", "Propuesta limpia (solo preguntas válidas; hallazgos solo de lo que falló)", "La persona revisa, cambia o descarta", "Lo aceptado se guarda por las rutas de siempre (registro encadenado con la huella)"]},
    # PENDIENTE 49 (09-12-2026, docs/AUDITORIAS.md §16.9 y docs/PIR.md §11): la IA propone respuestas, la persona decide.
    {"key": "form_ai_answers", "category": "admin", "icon": "✨",
     "name": "IA que propone respuestas (PIR y auditorías)",
     "description": "En una PIR o en la ejecución de una auditoría, con la IA activada por la empresa, la persona pide respuestas propuestas para las preguntas aún sin responder. Nunca en evaluaciones de desempeño, actas ni formularios públicos (bloqueado en el servidor). Va por el punto único de IA (función del Hub, tope de gasto, uso registrado); lo confidencial solo a una IA local y, sin ella, no se manda; sin nombres de personas y sin las de quien limitó el tratamiento o no consintió. Nada se guarda: la persona acepta o edita y guarda; la cadena de auditoría registra qué propuso la IA y qué se aceptó o editó.",
     "steps": ["Petición de quien puede rellenar (responsable de la PIR o auditor que la ejecuta)", "Comprobar uso permitido (PIR o auditoría), IA activada y RGPD (finalidad IA)", "Clasificación y regla D6: tope de IA externa o proveedor local", "Llamada por el punto único de IA (tope de gasto, uso y coste)", "Propuesta validada pregunta a pregunta con la evaluación común; rastro en la cadena", "La persona acepta, edita o descarta (nada se guarda solo)", "Guardado por la ruta de siempre: la cadena dice qué se aceptó y qué se editó"]},
    # Gestor documental F5 (30-11-2026, docs/DOCUMENTOS.md §27): medios transcritos y preguntas del portal.
    {"key": "document_media_transcription", "category": "admin", "icon": "🎙️",
     "name": "Transcripción de vídeo y audio",
     "description": "Una versión de vídeo o audio del gestor se transcribe con el STT propio para que el índice la cite por segundo: primero lo local; un proveedor externo solo si la clasificación no pasa del tope de la IA externa; si no hay proveedor permitido, queda pendiente con estado visible. La voz es dato personal: se puede borrar la transcripción a petición, salvo bloqueo legal.",
     "steps": ["Versión de vídeo o audio subida", "Transcripción pendiente (cola de documentos o tarea periódica)", "Elegir proveedor: local primero; externo solo hasta el tope (D6)", "Sin proveedor permitido: pendiente con estado visible", "Transcripción hecha (segmentos con segundos)", "Indexar con cita por segundo", "Borrar a petición (RGPD) salvo bloqueo legal"]},
    # PENDIENTE 50 (09-12-2026, docs/DOCUMENTOS.md §29): visión de imágenes y fotogramas y datos personales al indexar.
    {"key": "document_image_analysis", "category": "admin", "icon": "🖼️",
     "name": "Análisis de imágenes y datos personales al indexar",
     "description": "Antes de indexar un documento se detectan sus datos personales (se cuentan y, si la empresa lo pide, se enmascaran en el índice) y se analizan sus imágenes y los fotogramas de sus vídeos: una descripción con IA de visión y un vector de imagen local para buscarlas por lo que se ve. Lo confidencial, y lo que lleva datos personales sin enmascarar, solo va a una IA local; sin ella no se manda a nadie y queda un aviso visible.",
     "steps": ["Documento con texto, imágenes o vídeo para indexar", "Detectar datos personales (contar; enmascarar si la empresa lo pide)", "Clasificación para la IA: la del documento o la de los datos personales", "Elegir IA de visión: la de la empresa hasta el tope; por encima, solo local (D6)", "Sin IA permitida: sin descripción y con aviso visible", "Descripción de cada imagen o fotograma (tope de gasto y uso registrados)", "Vector de imagen local para buscar por lo que se ve", "Indexar con cita por página o segundo; análisis visible en la ficha"]},
    # PENDIENTE 52 (09-12-2026, docs/ALMACENAMIENTO.md): almacenamiento S3 por empresa y migración entre destinos.
    {"key": "storage_destination_change", "category": "admin", "icon": "🗄️",
     "name": "Cambio de destino del almacenamiento de ficheros",
     "description": "La empresa pasa a guardar sus ficheros en su propio S3 compatible (o vuelve al de la plataforma): las claves se guardan cifradas, la conexión se prueba de verdad (escribir cifrado, leer y borrar) antes de activarlo, y los ficheros existentes se trasladan por lotes reanudables; lo que retiene un bloqueo legal no se toca y el origen se borra tras copiar. Todo queda en la cadena de auditoría.",
     "steps": ["Destino propio: bucket, región, endpoint y claves cifradas de la empresa", "Probar la conexión: bucket, escribir con cifrado, leer el cifrado aplicado y borrar", "Activar el destino propio (exige la prueba buena tras el último cambio)", "Migrar los ficheros existentes por lotes, con progreso y cursor", "Bloqueo legal: lo retenido no se toca y sigue legible donde está", "Copiar cifrado, comprobar el tamaño y borrar del origen (RGPD)", "Interrumpida o con fallos: reanudar desde el cursor", "Terminada: cada paso en la cadena de auditoría"]},
    # PENDIENTE 22 (06-12-2026): invitación al portal sin contraseña por correo (docs/seguridad/politicas_de_cuenta.md).
    {"key": "portal_user_access", "category": "admin", "icon": "🔑",
     "name": "Acceso de un usuario del portal (invitación)",
     "description": "El equipo da acceso al portal a una persona del cliente (alta, «Reenviar acceso» o «Establecer contraseña» con envío). Nunca se manda una contraseña por correo: el titular recibe una invitación con un enlace de un solo uso y con caducidad, elige su contraseña con la política de la empresa y se cierran sus sesiones anteriores. Todo queda auditado sin el enlace ni la contraseña.",
     "steps": ["Alta, reenvío o contraseña puesta por el equipo", "Contraseña aleatoria que nadie conoce (o la puesta a mano, con la política)", "Invitación por correo con enlace de un solo uso y caducidad", "El titular elige su contraseña con la política de la empresa", "Cierre de las sesiones anteriores del portal", "Auditoría sin enlace ni contraseña"]},
    # PENDIENTE 63 [M4] (09-12-2026): entrada y alta por SSO (Entra ID) en la aplicación y en el portal.
    {"key": "sso_federated_access", "category": "admin", "icon": "🪪",
     "name": "Entrada y alta por SSO (Entra ID)",
     "description": "La persona de la empresa entra en la aplicación, o el usuario del portal (cliente o unidad interna) en el portal, con su cuenta de Entra ID u otro proveedor OIDC. Se valida el inquilino, el emisor, la audiencia y la firma; según el ajuste se da de alta sola (rol por grupo; en el portal, cliente o unidad por grupo o dominio) o solo entran las cuentas existentes. La entrada y el alta quedan auditadas; la baja es desactivar la cuenta y al salir se cierra también la sesión del proveedor.",
     "steps": ["Configurar el proveedor (inquilino, certificado o secreto, aplicación o portal)", "Entrar con la cuenta de la empresa (MFA de Entra si se confía en ella)", "Validar inquilino, emisor, audiencia, firma y dominio", "Alta automática por grupo o dominio, o solo cuentas existentes", "Sesión y entrada auditadas en la cadena", "Baja: desactivar la cuenta; al salir se cierra también en el proveedor"]},
    # PENDIENTE 53 (09-12-2026): actualización de la plataforma (docs/DECISIONES.md §4, docs/DESPLIEGUE.md «I»).
    {"key": "platform_update", "category": "admin", "icon": "⬆️",
     "name": "Actualización de la plataforma",
     "description": "La versión es de la instalación y solo la decide el superadministrador de plataforma. Se consultan las versiones publicadas (auditado); se propone una permitida por la política N-1 (nunca se salta una versión mayor) con motivo y, si se exige, referencia del CAB; la aprueba otra persona (quien propone no aprueba). Lo demás es automático: orden firmada, descarga con firma y huella verificadas, copia previa de la base y los ficheros, instalación, migraciones, reinicio y comprobación de salud; si algo falla, vuelve atrás sola. Cada paso queda en la cadena de auditoría de la plataforma.",
     "steps": ["Consulta de las versiones publicadas (auditada)", "Propuesta de una versión permitida por N-1 con motivo (y CAB si se exige)", "Aprobación por otra persona (SoD) o rechazo", "Orden firmada, descarga y verificación de firma y huella", "Copia previa de la base y los ficheros", "Instalación y migraciones (scripts/migrar.py)", "Reinicio y comprobación de salud", "Completada o vuelta atrás automática; cada paso en la cadena de auditoría"]},
    # PENDIENTE 54 (09-12-2026): elevación temporal de privilegios (JIT), docs/seguridad/elevacion_temporal.md.
    {"key": "pam_elevacion", "category": "admin", "icon": "🔐",
     "name": "Elevación temporal de privilegios (JIT)",
     "description": "Nadie tiene privilegios de más de forma permanente. Una persona pide capacidades concretas que su rol no le da, con motivo y minutos; otra persona con permiso de aprobar la aprueba o la rechaza (quien pide no aprueba). La ventana caduca sola y cada lectura o cambio hecho con la elevación queda en la cadena de auditoría con su código.",
     "steps": ["Petición con capacidades, motivo y minutos", "Aviso a quien puede aprobar", "Aprobación por otra persona (SoD) o rechazo", "Ventana activa: cada uso queda en la cadena de auditoría", "Fin: caducidad automática, terminada por quien la pidió o revocada"]},
    # PENDIENTE 54 (09-12-2026): clasificación de la información y prototipos, docs/seguridad/clasificacion_de_la_informacion.md.
    {"key": "information_classification", "category": "admin", "icon": "🏷️",
     "name": "Clasificación de la información y prototipos",
     "description": "La empresa define sus niveles sobre los cuatro de D6 (público, interno, confidencial, restringido), con nombre, color, si se exportan y si son de prototipo. Proyectos, tickets y documentos llevan su nivel con marca visible; las exportaciones dejan fuera lo que pasa del máximo y la IA externa no recibe lo que pasa del tope; cada lectura de lo marcado como prototipo queda registrada.",
     "steps": ["Catálogo de niveles de la empresa sobre D6", "Nivel en el proyecto, el ticket o el documento", "Marca visible en pantalla y en las exportaciones", "Exportación: fuera lo que pasa del máximo", "IA externa: por encima del tope, solo IA local", "Prototipo: cada lectura registrada en la auditoría"]},
    # PENDIENTE 54 (09-12-2026): cifrado en reposo con KMS por empresa, docs/seguridad/cifrado_en_reposo.md.
    {"key": "encryption_key_rotation", "category": "admin", "icon": "🔑",
     "name": "Claves de cifrado y rotación (KMS)",
     "description": "La empresa da de alta su clave de datos envuelta por su KMS (local, AWS, Azure o Google Cloud). Rotar crea una versión nueva y deja la anterior retirada (sigue descifrando lo suyo); después se recifran los secretos, se comprueba cada versión con su KMS y se emite un informe firmado que el auditor verifica sin acceso al sistema.",
     "steps": ["Alta de la clave con su KMS", "Rotación: versión nueva y la anterior retirada", "Recifrado de los secretos con la activa", "Comprobación de cada versión con su KMS", "Informe firmado para el auditor"]},
    # PENDIENTE 54 (09-12-2026): cierre de periodos común, docs/CIERRE_DE_PERIODOS.md.
    {"key": "period_close", "category": "finanzas", "icon": "🔒",
     "name": "Cierre de periodos",
     "description": "Un responsable cierra un mes por ámbito (imputaciones, gastos, facturas, ingresos). Desde ese momento nada de ese mes se crea, cambia ni borra, venga de donde venga (solo el cobro de una factura). Para corregir se pide la reapertura con motivo; la aprueba otra persona (quien la pide no aprueba) y todo queda en la cadena de auditoría.",
     "steps": ["Cierre del mes por ámbito", "Bloqueo: nada se crea, cambia ni borra en el periodo", "Petición de reapertura con motivo", "Aprobación por otra persona (SoD) o rechazo", "Reapertura con rastro y nuevo cierre"]},
    # PENDIENTE 54 (09-12-2026): zonas y conductos de la CMDB (IEC 62443-3-2), docs/CMDB_ZONAS_Y_CONDUCTOS.md.
    # PENDIENTE 54 (09-12-2026): prueba de recuperación ante desastres, docs/seguridad/plan_de_dr.md.
    {"key": "dr_drill", "category": "admin", "icon": "🛟",
     "name": "Prueba de recuperación ante desastres",
     "description": "Una vez al año como mínimo (y tras cada cambio de infraestructura) se restaura la última copia en un entorno limpio y desechable, sin tocar la base real: se verifican las huellas de la copia, se restauran la base y los ficheros, se comprueba que la revisión, las tablas, los ficheros y la cadena de auditoría cuadran y se miden el RTO y el RPO frente a sus objetivos. El acta con su huella es la evidencia del control de continuidad.",
     "steps": ["Elección de la copia más reciente e íntegra (huellas del manifiesto)", "Entorno limpio y desechable (base y volúmenes propios)", "Restauración de la base y los ficheros", "Comprobaciones: revisión, filas, ficheros y cadena de auditoría", "RTO y RPO medidos frente a sus objetivos", "Acta con huella adjunta como evidencia; si no es apta, acción correctiva"]},
    # PENDIENTE 54 (09-12-2026): pruebas de intrusión automáticas, docs/seguridad/pruebas_de_intrusion.md.
    {"key": "pentest_automatico", "category": "admin", "icon": "🛡️",
     "name": "Pruebas de intrusión automáticas",
     "description": "Antes de cada versión mayor y al menos una vez al año se lanzan OWASP ZAP y nuclei en Docker contra la instalación (con permiso y en una ventana acordada): plantillas propias del producto, escaneo pasivo y escaneo activo de todas las operaciones de la API. El informe con su huella recoge los hallazgos por gravedad; los de media en adelante se abren como acción correctiva y se vuelve a probar hasta que desaparecen.",
     "steps": ["Ventana acordada y objetivo autorizado", "nuclei con las plantillas del producto (y las oficiales si las hay)", "ZAP pasivo sobre la URL y activo sobre el OpenAPI", "Informe con recuento por gravedad y huella", "Acción correctiva por hallazgo de media en adelante; aceptación con motivo de los de baja", "Nueva prueba hasta que no queden hallazgos por encima del umbral"]},
    {"key": "cmdb_zones_conduits", "category": "servicedesk", "icon": "🧱",
     "name": "Zonas y conductos (IEC 62443-3-2)",
     "description": "La red se divide en zonas con su nivel de seguridad objetivo por requisito fundamental (SL-T) y el alcanzado (SL-A); cada elemento de la CMDB pertenece a una zona y los conductos unen zonas con sus protocolos y su cifrado. La brecha entre objetivo y alcanzado guía las medidas y es la evidencia para IEC 62443.",
     "steps": ["Zonas con SL objetivo por requisito fundamental", "Elementos de la CMDB asignados a su zona", "Conductos entre zonas con protocolos y cifrado", "SL alcanzado y brecha por zona y conducto", "Revisión y evidencia para IEC 62443-3-2"]},
    {"key": "portal_knowledge_question", "category": "admin", "icon": "💬",
     "name": "Pregunta del cliente a la documentación",
     "description": "Un cliente pregunta en el portal sobre lo que ya tiene publicado (base de conocimiento pública, wiki del portal y documentos del portal de sus proyectos). Los permisos se aplican antes de buscar; la respuesta lleva citas y, si no hay información o el cliente la marca como no útil, la pregunta pasa a los huecos de la base de conocimiento para que alguien la responda y la publique.",
     "steps": ["Pregunta del cliente en su idioma", "Comprobar portal activo, ritmo y tope de gasto", "Buscar solo en lo publicado para ese cliente", "Responder con citas (IA local o extractos si pasa del tope)", "Valoración del cliente", "Hueco de la KB si no hay respuesta o no es útil", "Artículo publicado que cierra el hueco"]},
    # Inventario GRC/BPM (30-11-2026, docs/INVENTARIO_GRC_BPM.md): módulos que
    # funcionaban sin proceso en el BPM. Los primeros ya tenían diagrama propio en el catálogo del
    # frontend (estructura.ts) y no se sembraban; los demás son lineales nuevos. Los pasos salen de
    # los estados y funciones reales de cada servicio.
    {"key": "risk_management", "category": "admin", "icon": "⚠️",
     "name": "Gestión de Riesgos de Proyecto",
     "description": "Registro de riesgos del proyecto con probabilidad, impacto y puntuación: se identifica, analiza, mitiga y vigila hasta cerrarlo o darlo por materializado.",
     "steps": ["Identificado (código y puntuación)", "En análisis", "Mitigación en curso", "En seguimiento", "Cerrado o materializado"]},
    {"key": "okr_cycle", "category": "rrhh", "icon": "🎯",
     "name": "Ciclo de OKR",
     "description": "Objetivo por periodo con sus resultados clave; avance por check-ins del responsable o sincronizado desde las tareas, progreso recalculado y cierre.",
     "steps": ["Definir objetivo (periodo, año y responsable)", "Añadir resultados clave (meta y unidad)", "Activar", "Check-ins de avance o sincronizar con tareas", "Completar o cancelar"]},
    {"key": "contract_management", "category": "finanzas", "icon": "📑",
     "name": "Gestión de Contratos",
     "description": "Contrato con cliente y proyecto (precio fijo, T&M, retainer o bolsa de horas): borrador, firma y activación, órdenes de trabajo y consumo, vencimiento o cancelación y baja lógica. El consumo son las imputaciones vivas del proyecto dentro de la vigencia; cada día cuenta para un solo contrato (el vigente más reciente) y los contratos en borrador o dados de baja no consumen.",
     "steps": ["Alta en borrador (tipo e importes)", "Vincular proyecto y cliente", "Firma y activación", "Órdenes de trabajo y consumo de horas", "Seguimiento de bolsa o retainer", "Vencimiento o cancelación", "Baja (sin órdenes ni vínculos activos)"]},
    {"key": "budget_management", "category": "finanzas", "icon": "💰",
     "name": "Gestión de Presupuesto de Proyecto",
     "description": "Presupuesto con partidas, versiones y techo del padre: se envía, lo aprueba otra persona (nunca quien lo creó), se sigue con pedidos y traspasos (también con segregación) y se cierra mes a mes con reprevisión.",
     "steps": ["Campaña presupuestaria (opcional)", "Borrador con partidas y techo", "Enviar a aprobación", "Aprobar o rechazar (nunca el autor)", "Pedidos comprometidos y traspasos (nunca el solicitante)", "Cierre mensual con desviaciones explicadas", "Reprevisión o versión nueva"]},
    {"key": "asset_lifecycle", "category": "admin", "icon": "💻",
     "name": "Ciclo de Vida de Activos y Licencias",
     "description": "Equipos y licencias: alta y recepción, asignación o préstamo (con aprobación si hay flujo; quien pide no aprueba), entrega con acta que firma la persona, avería, devolución, baja y disposición, con historial inmutable.",
     "steps": ["Alta y recepción en almacén", "Asignación o préstamo (aprobación si hay flujo)", "Entrega y acta firmada por la persona", "Uso, avería y reparación", "Devolución (acta de devolución)", "Baja y disposición (reciclar, donar, vender, destruir)"]},
    {"key": "tenant_lifecycle", "category": "admin", "icon": "🏢",
     "name": "Alta y Baja de Empresa (Tenant)",
     "description": "El superadmin pide la baja con motivo: la empresa se suspende y entra en cuarentena, se puede deshacer o exportar entera; al vencer se purga salvo bloqueo legal. La petición, la anulación, la exportación y la purga quedan auditadas.",
     "steps": ["Pedir baja con motivo (superadmin)", "Suspensión inmediata", "Cuarentena: deshacer o exportar todo", "Vencimiento de la cuarentena", "Comprobar bloqueo legal (si lo hay, no se purga)", "Purga de la empresa (auditada en la plataforma)"]},
    {"key": "user_onboarding", "category": "admin", "icon": "👤",
     "name": "Onboarding de Usuario (Alta)",
     "description": "Alta de una persona desde la ficha o por SCIM: validación (únicos, política de contraseña, cupo del plan), rol y empresas, kit de equipos y licencias propuesto por ALM y alta auditada.",
     "steps": ["Solicitar alta (ficha o SCIM)", "Validar (únicos, contraseña, cupo del plan)", "Asignar rol, responsable y empresas", "Kit de equipos y licencias (ALM)", "Alta auditada", "Cambios de rol, responsable o correo auditados (el correo propio, confirmado por enlace)"]},
    {"key": "user_offboarding", "category": "admin", "icon": "🚪",
     "name": "Offboarding de Usuario (Baja)",
     "description": "Desactivación de una persona: se revocan sesiones y dispositivos de confianza, se abre la baja en ALM (licencias y devoluciones), se aplica la política de cuadernos y, si se borra, se anonimiza lo que tiene historial protegido.",
     "steps": ["Desactivar (bloquea si hay equipo sin devolver, salvo confirmación)", "Revocar sesiones y dispositivos de confianza", "Baja en ALM: liberar licencias y abrir devoluciones", "Traspaso, papelera o conservación de cuadernos", "Reactivar o eliminar (anonimiza si hay historial)"]},
    {"key": "subcontractor_onboarding", "category": "finanzas", "icon": "🤝",
     "name": "Onboarding y Gestión de Subcontratistas",
     "description": "Ficha ÚNICA del tercero (D-19: subcontrata, fabricante de ALM, entidad de certificación u otro proveedor, por roles; dar de alta con un nombre que ya existe añade el rol en vez de repetir la ficha) con sus evaluaciones (riesgo y due diligence, certificación/NIS2, desempeño como fabricante) y documentación GRC (DPA, NDA, certificaciones, seguro); el contrato solo se activa con la documentación completa; accesos y contactos del portal, paquetes de trabajo, suspensión y baja.",
     "steps": ["Alta y clasificación del tercero (roles, sin repetir la ficha)", "Riesgo, due diligence y documentos GRC", "Contrato y activación (sin documentos pendientes)", "Accesos y contactos del portal del proveedor", "Servicios y paquetes de trabajo (entrega y aceptación)", "Suspender, reactivar o dar de baja"]},
    {"key": "subcontractor_invoice", "category": "finanzas", "icon": "🧾",
     "name": "Validación y Pago de Factura de Subcontratista",
     "description": "Estado de cuenta del proveedor: cierre del periodo, conciliación con la factura y aprobación (por flujo o directa) por alguien distinto de quien cerró el periodo o registró la factura; o disputa.",
     "steps": ["Cierre del periodo de consumo", "Registrar la factura del proveedor", "Conciliar factura y consumo", "Aprobar (nunca quien cerró o registró) o disputar"]},
    {"key": "sales_process", "category": "crm", "icon": "📈",
     "name": "Proceso de Ventas (Pipeline)",
     "description": "Oportunidad por etapas con actividades y probabilidad: lead, cualificación, propuesta (SOW desde plantilla), negociación y ganada (se convierte en proyecto), perdida o cancelada; las perdidas pueden reabrirse.",
     "steps": ["Lead", "Cualificación", "Propuesta (generar y enviar el SOW)", "Negociación", "Ganada: convertir en proyecto", "Perdida o cancelada (las perdidas se reabren como lead)"]},
    {"key": "meeting_followup", "category": "proyectos", "icon": "🎙️",
     "name": "Reunión y Seguimiento de Acuerdos",
     "description": "Reunión grabada, subida, importada o con bot: aviso y consentimiento de cada asistente, transcripción con el STT permitido, análisis con IA, acciones convertidas en tareas o tickets y acta; el audio y la transcripción caducan salvo bloqueo legal.",
     "steps": ["Alta de la reunión (grabación, texto, bot o importación)", "Aviso y consentimiento de los asistentes", "Transcripción (se tacha a quien no consiente)", "Análisis con IA: resumen, decisiones y acciones", "Tareas, tickets y acta", "Retención: audio y transcripción caducan (salvo bloqueo legal)"]},
    {"key": "security_incident", "category": "admin", "icon": "🛡️",
     "name": "Respuesta a Incidente de Seguridad",
     "description": "Detecciones del SOC (fuerza bruta, credenciales, MFA, escalada, abuso) que un analista convierte en incidente, investiga, contiene o descarta como falso positivo y resuelve.",
     "steps": ["Detección abierta (regla y severidad)", "Abrir incidente", "Investigar", "Contener", "Resolver o falso positivo", "Resolver detecciones y anomalías relacionadas"]},
    {"key": "scope_change", "category": "proyectos", "icon": "🔀",
     "name": "Control de Cambios de Alcance",
     "description": "Solicitud de cambio de proyecto con impacto en coste y plazo: se envía a la bandeja de aprobaciones, se revisa (quien la pidió no la aprueba) y solo una aprobada se implanta; la rechazada vuelve a borrador.",
     "steps": ["Borrador con impacto en coste y plazo", "Enviar (abre la aprobación)", "En revisión", "Aprobar o rechazar (nunca quien la pidió)", "Implantar la aprobada"]},
    {"key": "public_form_intake", "category": "crm", "icon": "📝",
     "name": "Captación por Formulario Público",
     "description": "Un formulario público con token crea, en la empresa del formulario y su proyecto o grupo, un ticket o una tarea con lo enviado, guarda el envío y avisa por correo a los destinatarios.",
     "steps": ["Publicar el formulario (token)", "Envío anónimo", "Guardar el envío", "Crear ticket o tarea en la empresa del formulario", "Aviso por correo a los destinatarios"]},
    {"key": "portfolio_review", "category": "proyectos", "icon": "🗂️",
     "name": "Portfolio Review",
     "description": "Propuesta de la cartera por fases con criterios: borrador, en revisión, decisión de fase (pantalla o bandeja) hasta aprobada o rechazada, y conversión de la aprobada en proyecto.",
     "steps": ["Propuesta en borrador", "Enviar a la fase", "Evaluación con criterios", "Decisión de fase (siguiente, aprobada o rechazada)", "Convertir en proyecto"]},
    {"key": "access_review_campaign", "category": "admin", "icon": "🔍",
     "name": "Recertificación de accesos",
     "description": "Campaña que fotografía los accesos de cada usuario (rol, capacidades, MFA, último acceso) y los reparte a su responsable; cada acceso se mantiene, revoca o modifica con comentario (nadie decide sobre sí mismo) y al cerrar se aplican las revocaciones y se exportan las evidencias.",
     "steps": ["Abrir campaña con vencimiento", "Fotografiar accesos y asignar revisor", "Mis revisiones pendientes", "Decidir cada acceso (nunca sobre uno mismo)", "Cerrar la campaña", "Aplicar revocaciones (desactiva cuentas)", "Exportar evidencias (auditado)"]},
    {"key": "security_change_request", "category": "admin", "icon": "🔐",
     "name": "Cambio de seguridad con segundo administrador",
     "description": "Con la regla de dos administradores activa, un cambio de la política de cuentas o un restablecimiento de MFA queda como solicitud que debe aprobar otro administrador (nunca quien la pidió ni la persona afectada); caduca a los 7 días y todo queda auditado.",
     "steps": ["Proponer el cambio (política o restablecer MFA)", "Validar (la lista de IP no deja fuera al actor)", "Solicitud pendiente y aviso a los administradores", "Otro administrador revisa (caduca a los 7 días)", "Aprobar o rechazar con comentario", "Aplicar el cambio (auditado)"]},
    {"key": "legal_hold_ediscovery", "category": "admin", "icon": "⚖️",
     "name": "Retención, bloqueo legal y eDiscovery",
     "description": "Políticas de retención por tipo de registro (nacen apagadas, con vista previa y mínimo de días) y bloqueos legales por tipo, campo y valor que impiden borrar por retención, a mano, por RGPD o por baja de empresa; el chat tiene además sus custodias y la exportación de eDiscovery.",
     "steps": ["Definir la política de retención del tipo", "Vista previa: lo que borraría y lo que salva un bloqueo", "Abrir bloqueo legal con referencia del caso", "Pasada diaria: borra lo vencido no bloqueado", "Exportación de eDiscovery del chat", "Levantar el bloqueo (auditado)"]},
    {"key": "ai_governance", "category": "admin", "icon": "🧭",
     "name": "Gobierno de la IA",
     "description": "La empresa registra proveedores de IA (cualquiera del catálogo: en la nube, locales o compatibles con OpenAI; para chat, vectores, voz a texto y visión) con su clave cifrada, enruta modelos por función, fija el tope de gasto, activa módulos y define salvaguardas (datos personales, palabras prohibidas, tokens); cada petición pasa por ellas y queda en los registros de evaluación, uso y acciones.",
     "steps": ["Registrar proveedor del catálogo (nube o local) y clave cifrada", "Enrutar modelos y fijar el tope diario", "Activar los módulos de IA", "Definir salvaguardas", "Evaluar cada petición (permitir, ocultar o bloquear)", "Registrar evaluación, uso y acciones", "Revisar registros y estadísticas"]},
    {"key": "ai_assistant_action", "category": "admin", "icon": "🤖",
     "name": "Acción propuesta por el asistente de IA",
     "description": "El asistente, un agente externo por MCP o el asistente del portal leen sin más; para escribir proponen la acción, una persona la confirma o la rechaza (por MCP, en la bandeja de aprobaciones, donde nadie aprueba lo suyo) y se ejecuta exactamente lo propuesto con los permisos del dueño, auditado.",
     "steps": ["Petición (chat, MCP o portal)", "Guardas: inyección, módulo, límites, capacidad, GRC y ABAC", "Elegir herramienta y validar argumentos", "Lectura: se responde", "Escritura: queda propuesta pendiente", "Confirmar o rechazar (persona; MCP por la bandeja)", "Ejecutar lo propuesto con los permisos del dueño (auditado)"]},
    {"key": "integration_connection", "category": "admin", "icon": "🔌",
     "name": "Conexión de una integración",
     "description": "Un administrador conecta Slack, Teams/M365, Jira, Salesforce, Git, webhooks, OAuth, IA, SSO, e-firma o un conector del catálogo: credenciales cifradas en el almacén común (un solo sitio para todas, una rotación de clave y la auditoría de cada cambio; nunca vuelven en claro), prueba, sincronización y eventos firmados; se supervisa, se rota el secreto o se desconecta borrando sus secretos.",
     "steps": ["Elegir integración o conector", "Credenciales cifradas en el almacén común (y guardia SSRF en las URL)", "Guardar la conexión", "Probar la conexión", "Sincronizar (a mano o según su frecuencia; conflictos por la regla de la instalación) y recibir eventos firmados", "Supervisar registros y estado", "Rotar el secreto o desconectar (borra sus secretos)"]},
    {"key": "overtime_request", "category": "rrhh", "icon": "⏰",
     "name": "Autorización de horas extra",
     "description": "Petición previa o declaración posterior de horas extra, evaluada por políticas y horario, aprobada por el flujo o el responsable (nunca el propio trabajador ni quien la pidió por él), compensada en la bolsa de horas o pagada y liquidada.",
     "steps": ["Pedir o declarar horas", "Evaluar políticas y horario", "Pendiente de aprobación", "Aprobar (puede recortar horas) o rechazar; nunca el propio", "Compensar en bolsa o pagar", "Liquidar con referencia de pago (con segregación)", "Regularizar excesos imputados"]},
    {"key": "internal_chargeback", "category": "finanzas", "icon": "🏷️",
     "name": "Cargo interno entre unidades",
     "description": "Cargo de showback, chargeback o intercompañía de una unidad interna por periodo (horas, catálogo y costes compartidos): se emite, pasa por aprobación si supera el presupuesto anual (nunca quien lo creó o emitió), la intercompañía genera factura y se exporta el asiento.",
     "steps": ["Unidad, responsables y presupuesto anual", "Generar el cargo del periodo", "Emitir", "Aprobación si supera el presupuesto (nunca quien lo creó o emitió)", "Emitido (la intercompañía genera factura)", "Exportar el asiento", "Anular si procede"]},
    {"key": "lessons_learned", "category": "proyectos", "icon": "💡",
     "name": "Lecciones aprendidas",
     "description": "Lección capturada desde un cierre (proyecto, ticket, problema, incidente, sprint, PIR) con sus hechos medidos y borrador opcional por IA; pasa a revisión, la valida otra persona (cuatro ojos), se recomienda en trabajos nuevos y se valora su utilidad con acciones de mejora.",
     "steps": ["Detectar cierres sin lección", "Capturar con los hechos del origen", "Editar el borrador", "Enviar a revisión", "Validar (nunca el autor)", "Recomendar en proyectos y tickets nuevos", "Valorar utilidad y cerrar acciones de mejora", "Archivar"]},
    {"key": "software_license_compliance", "category": "admin", "icon": "📊",
     "name": "Cumplimiento de licencias de software",
     "description": "Uso real de cada licencia medido desde fuentes externas, posición de cumplimiento exportable para el fabricante, software no controlado, recuperación de licencias sin uso (con aprobación), ajuste de nivel, conciliación de facturas con contrato y gasto, y decisiones de renovación.",
     "steps": ["Fuentes y mapeos de productos", "Sincronizar el uso", "Posición de cumplimiento (exportable)", "Software no controlado: alta o descarte", "Recuperar licencias sin uso (aviso y aprobación)", "Conciliar factura, contrato y gasto", "Decidir la renovación (renovar, reducir o cancelar)"]},
    {"key": "software_vulnerability_management", "category": "servicedesk", "icon": "🐞",
     "name": "Vulnerabilidades del software",
     "description": "Los avisos de vulnerabilidad (OSV, NVD, GHSA, EPSS, KEV, EOL, escáneres) se correlacionan con el software de la CMDB en hallazgos priorizados con SLA: triaje, remediación por ticket, problema, cambio o tarea, control compensatorio o excepción aprobada por dirección (nunca la propia) e índice de riesgo.",
     "steps": ["Importar software, instancias y avisos", "Correlacionar: hallazgos con prioridad y SLA", "Triaje y responsable", "Remediación (ticket, problema, cambio o tarea)", "Control compensatorio o excepción (dirección; nunca la propia)", "Intentos de explotación e índice de riesgo", "Cerrar: mitigado, resuelto o falso positivo"]},
    {"key": "post_implementation_review", "category": "servicedesk", "icon": "🔎",
     "name": "Revisión posterior a la implantación (PIR)",
     "description": "Revisión común de cambios ITSM y proyectos: se programa sola cuando es obligatoria, se rellena el cuestionario de criterios de éxito, se envía, la aprueba alguien que no esté implicado (segregación), se cierra y sus acciones de mejora pasan a tareas y lecciones.",
     "steps": ["Programada (automática o a mano)", "Rellenar el cuestionario (en curso)", "Enviar (resultado y criterios contestados)", "Aprobar o devolver (nunca un implicado)", "Cerrar (o descartar las opcionales)", "Acciones de mejora: tareas y lecciones"]},
    # 30-11-2026 (D-01, docs/propuestas/FLUJOS_EN_BPM.md paso 2): el núcleo común de los motores de flujo.
    {"key": "workflow_common_core", "category": "admin", "icon": "⚙️",
     "name": "Núcleo común de los flujos",
     "description": "Todos los motores de flujo (BPMN, aprobaciones, reglas y flujos de automatización, diseñador del Service Desk y demanda) comparten un reloj que despierta cada minuto lo que vence, un lenguaje de condiciones con traza, la segregación de funciones y el quórum al decidir, un catálogo de acciones y un registro de ejecuciones con su duración. Los flujos de automatización y el diseñador del Service Desk se traducen al guardar a un proceso BPMN y se ejecutan en el motor BPMN común; su motor viejo se retira cuando no le queda nada en curso.",
     "steps": ["Latido del reloj común (cada minuto)", "Despertar lo vencido de cada motor (plazo de reloj o laborable)", "Evaluar condiciones con el lenguaje común (con traza)", "Decidir el paso: segregación de funciones y quórum comunes", "Ejecutar la acción del catálogo común (automatización y diseñador, en el motor BPMN)", "Registrar la ejecución con su duración"]},
    # 09-12-2026 (PENDIENTE 38, docs/BPM.md §13): 11 de las 29 plantillas de diagrama propio del catálogo del
    # frontend que el backend no sembraba describen flujos que la herramienta SÍ hace. Se siembran con los pasos
    # de sus estados y funciones reales (las otras 18 se retiraron: duplicadas o sin código detrás).
    # `change_calendar_service.guardar_version`: una versión solo se libera sin cambios pendientes.
    {"key": "release_mgmt", "category": "servicedesk", "icon": "📦",
     "name": "Gestión de Versiones",
     "description": "Versión que agrupa cambios ITSM que salen juntos, con fecha prevista y responsable, visible en el calendario de cambios. Solo se marca liberada cuando todos sus cambios están implantados, cerrados o cancelados; si no, sigue en curso o se cancela. Quitar una versión deja sus cambios sin versión.",
     "steps": ["Versión planificada (fecha prevista y responsable)", "Asignar cambios a la versión", "En curso", "Liberada (solo con todos sus cambios implantados, cerrados o cancelados)", "Cancelada o quitada (sus cambios quedan sin versión)"]},
    # `status_page_service`: el impacto marca el componente; resolver lo devuelve a operativo.
    {"key": "status_page_comms", "category": "servicedesk", "icon": "📢",
     "name": "Comunicación en la Página de Estado",
     "description": "Incidente público de un componente de la página de estado de la empresa: al publicarlo, su impacto marca el estado del componente; cada actualización (investigando, identificado, en observación, resuelto) queda con su mensaje en la cronología pública, y al resolverlo el componente vuelve a operativo.",
     "steps": ["Publicar el incidente en un componente (su impacto marca el estado del componente)", "Investigando", "Identificado", "En observación", "Resuelto: el componente vuelve a operativo"]},
    # `service_desk/monitoring_ingest.procesar`: distinto de `alert_correlation` (agrupa tickets ya abiertos).
    {"key": "event_mgmt", "category": "servicedesk", "icon": "📡",
     "name": "Gestión de Eventos de Monitorización",
     "description": "Alertas de los sistemas de monitorización que entran con el token de la empresa: una alerta nueva abre una incidencia con la prioridad que la empresa asigna a su gravedad, enlazada al CI si su código o nombre casa; mientras sigue abierta, sus repeticiones solo suman; al recuperarse se anota en la incidencia y, si la empresa lo permite y ninguna persona la ha tocado, se resuelve sola. La correlación de alertas, en cambio, agrupa tickets ya abiertos.",
     "steps": ["Alerta recibida con el token de la empresa", "Si ya está abierta, solo suma repeticiones", "Alerta nueva: incidencia con la prioridad de su gravedad, enlazada al CI", "Al recuperarse: nota en la incidencia", "Resolución automática si la empresa la permite y ninguna persona la ha tocado"]},
    # `service_desk/autonomous_agent_service`: agente de playbooks, distinto de `auto_resolution` (IA y KB).
    {"key": "autonomous_resolution", "category": "servicedesk", "icon": "🤖",
     "name": "Resolución Autónoma de Tickets",
     "description": "Agente autónomo de la empresa (si lo enciende en su configuración): en un barrido periódico revisa una sola vez cada ticket nuevo o asignado. Nunca actúa en un P1 ni en un posible incidente de seguridad. Calcula la confianza (puntuación de IA más el playbook que encaja) frente a los umbrales de la empresa: en modo sugerir deja la propuesta para que un agente la aplique o la descarte; en modo ejecutar, con confianza alta resuelve con el playbook y con confianza media comenta sus pasos; con confianza baja el ticket queda para una persona. Todo queda en su registro.",
     "steps": ["Barrido de tickets nuevos o asignados (una sola vez por ticket)", "Nunca un P1 ni un posible incidente de seguridad", "Confianza: puntuación de IA y playbook que encaja, frente a los umbrales de la empresa", "Modo sugerir: propuesta que un agente aplica o descarta", "Modo ejecutar: confianza alta resuelve con el playbook; media comenta sus pasos", "Confianza baja: lo atiende una persona"]},
    # `client_portal_service/peticiones`: la aprobación del cliente crea la petición de cambio ENVIADA.
    {"key": "feature_request", "category": "crm", "icon": "💡",
     "name": "Solicitud de Funcionalidad del Cliente",
     "description": "Petición de mejora de un cliente en el portal, siempre sobre un proyecto suyo: el equipo la revisa y la presupuesta con su explicación (mientras está nueva o en revisión, el cliente puede editarla o retirarla); el cliente con permiso de aprobar decide: aprobarla crea la petición de cambio del proyecto enviada a aprobación interna y rechazarla la cierra. El equipo inicia el desarrollo con la aprobación interna decidida y la da por hecha. Cada decisión queda auditada con su actor.",
     "steps": ["Solicitud del cliente en el portal (sobre un proyecto suyo)", "Revisión del equipo (el cliente puede editarla o retirarla)", "Presupuesto con su explicación", "Decisión del cliente: aprobar crea la petición de cambio; rechazar la cierra", "En desarrollo (tras la aprobación interna de la petición de cambio)", "Hecha: la petición de cambio queda implantada"]},
    # `deliverable_service` y `endpoints/deliverables.py`: aceptar o rechazar solo lo entregado.
    {"key": "deliverable_management", "category": "proyectos", "icon": "📬",
     "name": "Gestión de Entregables",
     "description": "Entregable formal de un proyecto con su código y fecha prevista: se planifica, se trabaja, se revisa y se marca entregado (con su fecha y documento). Solo un entregable entregado se acepta o se rechaza con motivo, por un responsable del proyecto que no sea quien lo entregó (segregación de funciones); si pasa la fecha prevista sin entregar, se ve vencido. Las pruebas de aceptación con el cliente son el proceso de UAT y la facturación por hito, el suyo.",
     "steps": ["Planificado (código y fecha prevista)", "En curso", "En revisión", "Entregado (fecha y documento)", "Aceptado, o rechazado con motivo (solo si está entregado)"]},
    # `bookings_service/reservas.comprobar_capacidad` y `create_booking_record`.
    {"key": "resource_allocation", "category": "rrhh", "icon": "📅",
     "name": "Asignación de Recursos a Proyecto",
     "description": "Reserva de una persona para un proyecto (fechas y horas al día): no se repite la misma persona en el mismo proyecto con fechas que se solapan; un externo no se reserva fuera de su contrato ni por encima de sus horas contratadas restantes; una reserva firme no pasa de la capacidad de ninguna de sus semanas (según su horario, ausencias aprobadas y festivos) y una tentativa se ve en el mapa de calor sin bloquear.",
     "steps": ["Reservar a una persona en un proyecto (fechas y horas al día)", "Sin repetir persona y proyecto en fechas que se solapan", "Externos: dentro de su contrato y de sus horas restantes", "Firme: sin pasar la capacidad de ninguna semana (horario, ausencias y festivos)", "Tentativa: se ve en el mapa de calor y no bloquea", "Reserva registrada"]},
    # `dev_plan_service`: el plan se completa solo al hacer todos sus objetivos.
    {"key": "development_plan", "category": "rrhh", "icon": "🌱",
     "name": "Plan de Desarrollo Individual",
     "description": "Plan de desarrollo de una persona, libre o derivado de un 360° o de un ciclo de evaluación, con sus objetivos (fecha y avance): nace en borrador, se activa y cada objetivo se sigue (pendiente, en curso, bloqueado, hecho o cancelado); cuando todos sus objetivos están hechos el plan queda completado; si no, se puede archivar. Solo lo ven y lo editan la persona, su responsable, RR. HH. y administración.",
     "steps": ["Plan en borrador (libre o desde un 360° o un ciclo de evaluación)", "Objetivos con fecha y avance", "Activar el plan", "Seguir cada objetivo (pendiente, en curso, bloqueado, hecho o cancelado)", "Completado al hacer todos sus objetivos, o archivado"]},
    # `services/cmdb/models.py` (reconcile_cis, aprobar_linea_base, deduplicate_candidates, auto_merge_duplicates).
    {"key": "cmdb_management", "category": "servicedesk", "icon": "🗄️",
     "name": "Gestión de la CMDB: Descubrimiento y Reconciliación",
     "description": "Los CI entran a mano o por descubrimiento (nube, Kubernetes, vSphere, SNMP o agente local, con la cadencia de cada proveedor): la reconciliación crea lo nuevo con su código, actualiza lo que cambia (queda en el historial del CI y, si cambian sus atributos, marca la deriva de configuración) y retira lo que su proveedor ya no devuelve (el aviso de un agente local no retira a los demás). La deriva se resuelve aprobando la línea base; los duplicados probables se revisan con su confianza y se retiran, nunca entre empresas.",
     "steps": ["CI a mano o por descubrimiento (nube, Kubernetes, vSphere, SNMP o agente local)", "Reconciliar: crear lo nuevo con su código y actualizar lo que cambia (historial del CI)", "Retirar lo que su proveedor ya no devuelve", "Deriva de configuración frente a la línea base", "Aprobar la línea base (limpia la deriva)", "Duplicados probables: revisar y retirar (nunca entre empresas)"]},
    # `git_service` (handle_github_pr, handle_gitlab_mr, despliegues): la revisión y la fusión son del repositorio.
    {"key": "devops_release", "category": "proyectos", "icon": "🔀",
     "name": "Integración y Despliegue (Git)",
     "description": "Pull requests y despliegues de GitHub o GitLab llegan por webhook firmado y se enlazan a la tarea de la empresa cuyo código aparece en la rama o el título: la pull request se sigue en borrador, abierta, fusionada o cerrada; al fusionarla, la tarea enlazada pasa a hecha si su flujo lo permite; cada despliegue guarda su entorno y su estado (pendiente, en curso, éxito, fallo o cancelado) enlazado a la tarea. La revisión y la fusión se hacen en el repositorio, no en contecflow.",
     "steps": ["Pull request o merge request por webhook firmado (GitHub o GitLab)", "Enlazar a la tarea cuyo código aparece en la rama o el título", "Seguir su estado: borrador, abierta, fusionada o cerrada", "Al fusionar: la tarea enlazada pasa a hecha si su flujo lo permite", "Despliegue: entorno y estado (pendiente, en curso, éxito, fallo o cancelado) enlazado a la tarea"]},
    # `epics_service`: épicas del roadmap; el estado lo pone el equipo.
    {"key": "epic_management", "category": "proyectos", "icon": "🗺️",
     "name": "Gestión de Épicas",
     "description": "Épica del roadmap de un proyecto, con prioridad y fechas: agrupa tareas del proyecto y puede depender de otras épicas (nunca de sí misma); su avance en el roadmap son sus tareas hechas sobre el total. Su estado (abierta, en curso, hecha o cancelada) lo pone el equipo; solo se puede quitar sin tareas ni dependencias.",
     "steps": ["Crear la épica en el proyecto (prioridad y fechas)", "Agrupar tareas del proyecto", "Dependencias con otras épicas (nunca de sí misma)", "Avance en el roadmap: tareas hechas sobre el total", "Abierta, en curso, hecha o cancelada (solo se quita sin tareas ni dependencias)"]},
    # PENDIENTE 75 (13-12-2026): contecflow para FDE, docs/FDE.md.
    {"key": "fde_deployment_onboarding", "category": "proyectos", "icon": "🚀",
     "name": "Alta de un despliegue en cliente",
     "description": "Gestión asigna el FDE a la cuenta. El FDE da de alta el despliegue (entorno, alojamiento, versión y URL sin secretos); las credenciales solo como referencia al PAM, nunca el secreto. Enlaza las integraciones del hub y el runbook (markdown o artículo de KB). Cada cambio de versión queda en la cadena de auditoría o sale de los despliegues de Git, y el estado (activo, degradado, caído o retirado) se sigue desde «Mis cuentas».",
     "steps": ["Asignación del FDE a la cuenta (gestión)", "Alta del despliegue: entorno, alojamiento, versión y URL sin secretos", "Credenciales solo como referencia al PAM", "Integraciones del hub y runbook enlazados", "Cada cambio de versión en la cadena o desde Git", "Seguimiento del estado desde «Mis cuentas»"]},
    {"key": "fde_value_tracking", "category": "proyectos", "icon": "📈",
     "name": "Seguimiento del valor entregado",
     "description": "El FDE compromete con el cliente un resultado medible (indicador, partida, objetivo y fecha) con un responsable del cliente y su evidencia. Registra mediciones periódicas (manual, BI o integración); la herramienta calcula el progreso, el % de objetivos cumplidos, los días hasta el primer valor y el ROI frente al coste del proyecto. Lo que el FDE publica llega al portal del cliente, y la salud de la cuenta se fotografía cada mes y avisa al líder y a su responsable si pasa a rojo.",
     "steps": ["Resultado comprometido: indicador, partida, objetivo y fecha", "Responsable del cliente y evidencia enlazada", "Mediciones periódicas (manual, BI o integración)", "Progreso, % cumplidos y ROI frente al coste", "Publicación en el portal del cliente si el FDE lo decide", "Foto mensual de la salud y alerta si pasa a rojo"]},
    {"key": "fde_data_onboarding", "category": "proyectos", "icon": "🔌",
     "name": "Incorporación de los datos del cliente",
     "description": "Cada fuente de datos del cliente se da de alta con su responsable del cliente y avanza por fases en orden: acceso pedido, acceso concedido, conectada, calidad revisada (con resultado y notas), mapeo hecho y validada por el cliente, que la firma un contacto suyo. Cada fase deja fecha y quién en la cadena de auditoría; el avance por fuente y por cliente se ve en «Mis cuentas».",
     "steps": ["Alta de la fuente con su responsable del cliente", "Acceso pedido y concedido", "Fuente conectada", "Calidad revisada con resultado y notas", "Mapeo hecho", "Validada: firma del contacto del cliente"]},
    {"key": "fde_field_to_product", "category": "proyectos", "icon": "🧭",
     "name": "Del campo al producto",
     "description": "El FDE registra lo que el cliente necesita como petición de campo (la misma petición del portal, con origen campo) en un proyecto del cliente. Gestión agrupa las peticiones equivalentes en una necesidad, cuyo peso sale de la urgencia, el número de clientes y sus ingresos. La decisión es aceptarla (enlazando una épica existente o creando una), descartarla o darla por entregada. Lo hecho solo para un cliente se marca en tareas y PR para medir la deuda de fork.",
     "steps": ["Petición de campo del FDE en un proyecto del cliente", "Agrupación en una necesidad (gestión)", "Peso: urgencia, clientes e ingresos", "Decisión: aceptada con épica, descartada o entregada", "Parches solo para un cliente marcados como deuda de fork"]},
    {"key": "fde_client_stay", "category": "proyectos", "icon": "🧳",
     "name": "Estancias en cliente",
     "description": "El FDE (o gestión) registra cada estancia en un cliente con fechas, modalidad (in situ o remoto) y lugar; no puede solaparse con otra de la misma persona. El calendario común muestra dónde está cada FDE, por cliente y por persona. La ficha reúne los gastos del viaje (por el código de la estancia) y las ausencias de esos días. La estancia es dato personal: tiene retención y bloqueo legal.",
     "steps": ["Registro: persona, cliente, fechas, modalidad y lugar", "Sin solape con otra estancia de la misma persona", "Calendario común: dónde está cada FDE", "Gastos del viaje enlazados por el código de la estancia", "Ausencias de esos días a la vista", "Retención y bloqueo legal de la estancia"]},
    # PENDIENTE 76 (13-12-2026): portal de valor, docs/portal/PORTAL_DE_VALOR.md.
    {"key": "portal_client_approval", "category": "proyectos", "icon": "✍️",
     "name": "Aprobación por el cliente con firma",
     "description": "El equipo pide al cliente que apruebe un presupuesto, un cambio de alcance, un hito, un acta o un pase a producción. La solicitud entra en el motor de aprobaciones común con un paso cuyo aprobador es el cliente (aprobador externo): le llega a su bandeja del portal y a su campana. Un usuario del portal con permiso de aprobar entregables aprueba o rechaza firmando con su nombre, su cargo y la aceptación expresa; la firma guarda la huella del contenido, la fecha y la IP. La decisión cierra la solicitud del motor y avisa a quien la pidió. Todo queda en la cadena de auditoría.",
     "steps": ["Petición del equipo: tipo, proyecto, importe y fecha límite", "Paso del cliente en el motor de aprobaciones común", "Aviso en la bandeja y la campana del portal", "Firma: nombre, cargo, aceptación y huella del contenido", "Aprobada o rechazada (con motivo) en el motor", "Aviso a quien la pidió y rastro en la auditoría"]},
    {"key": "portal_online_payment", "category": "proyectos", "icon": "💳",
     "name": "Pago online de una factura",
     "description": "El cliente con permiso de presupuesto ve sus facturas con su estado de cobro (pendiente, vencida con sus días o pagada), las descarga en PDF y ve la previsión de lo que se facturará. Si la empresa configura una pasarela (Stripe o, fuera de producción, el doble de pruebas), puede pagar online: se crea un pago del portal en curso y se le lleva a la pasarela. La confirmación llega por el webhook de la pasarela (o, con el doble, al volver), marca la factura como pagada y cierra el pago. Nunca se guardan datos de tarjeta.",
     "steps": ["Facturas con su estado de cobro y PDF", "Previsión de facturación por hitos", "Pagar: pago del portal en curso y pasarela configurada", "Confirmación por el webhook de la pasarela", "Factura pagada y pago completado", "Sin datos de tarjeta en la plataforma"]},
    {"key": "portal_executive_report", "category": "proyectos", "icon": "📊",
     "name": "Informe ejecutivo mensual",
     "description": "Cada mes, el día configurado, se prepara en borrador el informe del mes anterior de cada cuenta: valor conseguido (lo que el FDE publica), servicio (incidencias y SLA) y avance del proyecto. El texto lo redacta la IA elegida en el catálogo (o una plantilla si no hay IA). El FDE lo revisa, lo corrige y lo publica: el cliente lo ve en su portal y, a la hora configurada, se envía por correo a los destinatarios que el cliente eligió, con un enlace firmado al PDF que caduca. Se puede retirar.",
     "steps": ["Borrador del mes anterior el día configurado", "Cifras: valor publicado, servicio y proyecto", "Texto con la IA del catálogo o plantilla", "Revisión y corrección del FDE", "Publicación en el portal", "Correo a los destinatarios con enlace firmado que caduca"]},
    {"key": "portal_request_voting", "category": "proyectos", "icon": "🗳️",
     "name": "Votación de peticiones del cliente",
     "description": "Los usuarios del portal ven las peticiones de los proyectos de su empresa y votan (una vez por persona y petición; pueden quitar el voto). Los votos suben el peso de la necesidad de producto del FDE que agrupa esas peticiones (peso por voto configurable). Cuando la petición se entrega, quien la votó recibe un aviso. Los votos se borran pasado el plazo de retención tras cerrarse la petición, salvo bloqueo legal.",
     "steps": ["Peticiones de los proyectos de la empresa", "Voto (o quitarlo), uno por persona y petición", "Peso de la necesidad de producto del FDE", "Aviso a quien votó cuando se entrega", "Retención y bloqueo legal de los votos"]},
    # PENDIENTE 76, bloques 5-7 (13-12-2026, docs/portal/PORTAL_SERVICIO.md, FORMACION_DEL_PORTAL.md y ALMACENAMIENTO.md §5 bis).
    {"key": "portal_security_alert", "category": "proyectos", "icon": "🛡️",
     "name": "Alerta de seguridad a los clientes",
     "description": "El equipo redacta la alerta (o entra como borrador desde la fuente CVE/NVD o del CERT), la traduce a los idiomas del portal y la envía a revisión. Un aprobador distinto de quien la redactó la aprueba o rechaza en el motor común (SoD). Publicada, llega a los destinatarios elegidos (todos, clientes, afectados por la CMDB o por despliegues, papel o persona) como banner, campana, push y por sus integraciones; cada usuario marca «leída» y «medida aplicada». El equipo sigue los acuses, reenvía a quien no la leyó y la alerta caduca o se retira; los acuses se borran al vencer su retención, salvo bloqueo legal.",
     "steps": ["Redacción o borrador automático (CVE/CERT)", "Traducción a los idiomas del portal", "Envío a revisión", "Aprobación o rechazo por otra persona (SoD)", "Publicación: banner, campana, push e integraciones", "Acuses «leída» y «medida aplicada»", "Seguimiento, reenvío y caducidad o retirada", "Retención y bloqueo legal de los acuses"]},
    {"key": "portal_training_assignment", "category": "proyectos", "icon": "🎓",
     "name": "Formación del portal: publicar y asignar",
     "description": "El equipo de formación crea el contenido (curso, documento, presentación, vídeo, enlace, cuestionario o ruta) con sus ficheros en el almacén y otra persona lo aprueba (SoD) antes de publicarlo. Se asigna a todos, a un cliente, a un papel o a una persona, recomendado u obligatorio con plazo, a mano o con reglas (alta de usuario, alerta, despliegue). El usuario lo hace en «Mi formación» con el visor; el cuestionario aprobado emite el certificado. Hay recordatorios antes del plazo, aviso al responsable de formación del cliente por lo vencido, informe por cliente en CSV/PDF y retención con bloqueo legal.",
     "steps": ["Contenido y ficheros en el almacén", "Aprobación por otra persona (SoD) y publicación", "Asignación en 4 niveles o por reglas", "Avance en el visor y cuestionario", "Certificado y renovación al caducar", "Recordatorios, informe por cliente y retención"]},
    {"key": "portal_self_service", "category": "proyectos", "icon": "🧾",
     "name": "Autoservicio del cliente",
     "description": "Un usuario del portal pide el alta o la baja de un usuario (con su SSO), un servicio del catálogo con precio y plazo, horas, una bolsa de horas o formación. Si su empresa tiene administradores y el pedido lo exige, otro administrador del cliente lo aprueba (quien pide no aprueba). La petición llega al equipo, que la pone en curso y la resuelve: el alta crea la cuenta con su papel y su formación de bienvenida; la baja la archiva. El solicitante recibe cada cambio en la campana y las integraciones de su empresa.",
     "steps": ["Petición en el portal", "Aprobación interna del cliente (otro administrador)", "Recepción por el equipo", "En curso", "Hecha (aplica alta o baja) o rechazada con nota", "Aviso al solicitante e integraciones"]},
    {"key": "local_storage_migration", "category": "admin", "icon": "🗄️",
     "name": "Migración del almacén local a S3",
     "description": "Sin S3 los ficheros van al respaldo local con límite por tipo y cuota total; Configuración › Almacenamiento avisa al pasar el porcentaje y, lleno, se rechaza la subida con su código. Se configura S3/MinIO y se ejecuta `setup migrar-almacen-s3`: cada fichero se descifra, se sube con la misma clave, se relee y se compara el SHA-256; se olvidan las URL firmadas locales y solo entonces se borra lo local. Es idempotente y reanudable, deja un informe JSON y una entrada por empresa en la cadena de auditoría.",
     "steps": ["Aviso de cuota del almacén local", "Configuración de S3/MinIO", "Ejecución de setup migrar-almacen-s3 (o simulación)", "Copia y verificación SHA-256 releyendo de S3", "Referencias al día (URL firmadas)", "Borrado local verificado, informe y auditoría"]},
]


# ── BPMN XML generator ────────────────────────────────────────────────────────
#: `targetNamespace` de los diagramas generados; el frontend usa el mismo
#: (`frontend/src/constants/bpmn.ts`). Barrido 2026-11.
BPMN_TARGET_NAMESPACE = "http://contecflow/bpmn"


def _filtro_de_claves_visibles(organization_id):
    """Las filas cuya clave ocupa el espacio de nombres de esa organizacion.

    PENDIENTE 38 (09-12-2026, decision del usuario en docs/DECISIONES.md): ya no
    hay procesos globales del catalogo (`organization_id` NULL); todo proceso es
    de una empresa y cada empresa tiene su espacio de claves. La migracion 280
    copio las antiguas plantillas globales a cada empresa y las borro.
    """

    return BPMNProcess.organization_id == organization_id


def exigir_empresa(organization_id) -> None:
    """Todo proceso BPM pertenece a una empresa (PENDIENTE 38): sin empresa, error con codigo."""
    if not organization_id:
        raise error(400, "bpm_proceso_sin_empresa")


def clave_unica(db, clave: str, organization_id) -> str:
    """Una clave de proceso libre en esa organizacion, con sufijo si hace falta.

    Auditoria 2026-08 (hallazgo 22): estaba en el endpoint. La unicidad de la
    clave es **por organizacion**, no global, asi que dos clientes pueden tener
    cada uno un proceso `aprobacion`.

    PENDIENTE 38: sin procesos globales, la regla es la de
    `_filtro_de_claves_visibles` (solo las filas de la organizacion).
    """

    base = clave
    n = 1
    while (db.query(BPMNProcess.id)
             .filter(BPMNProcess.key == clave, _filtro_de_claves_visibles(organization_id))
             .first()):
        n += 1
        clave = f"{base}_{n}"
    return clave


#: Tamaños de los elementos del diagrama, en píxeles. Los eventos son círculos
#: pequeños; las tareas, cajas.
_TAMANO_EVENTO = (36, 36)
_TAMANO_TAREA = (110, 80)

#: Separación horizontal entre elementos.
_SEPARACION = 60


def _elementos_bpmn(steps: list[str]) -> list[tuple[str, str, str]]:
    """Convierte la lista de pasos en `(id, tipo, etiqueta)`.

    El primero es el evento de inicio y el último el de fin; los de en medio,
    tareas. Es una convención de esta función, no de BPMN: el formato admite
    grafos, y aquí se genera siempre una cadena lineal.
    """
    elementos = []
    for idx, etiqueta in enumerate(steps):
        if idx == 0:
            tipo, eid = "startEvent", f"StartEvent_{idx + 1}"
        elif idx == len(steps) - 1:
            tipo, eid = "endEvent", f"EndEvent_{idx + 1}"
        else:
            tipo, eid = "task", f"Activity_{idx + 1}"
        elementos.append((eid, tipo, etiqueta))
    return elementos


def _proceso_bpmn(elementos: list[tuple[str, str, str]],
                  flujos: list[tuple[str, str, str]]) -> str:
    """Los nodos y las transiciones del proceso.

    Cada nodo declara sus flujos de entrada y salida: BPMN lo exige aunque la
    información esté también en el propio `sequenceFlow`.
    """
    partes = []
    for eid, tipo, etiqueta in elementos:
        entradas = "".join(f"<bpmn:incoming>{f[0]}</bpmn:incoming>" for f in flujos if f[2] == eid)
        salidas = "".join(f"<bpmn:outgoing>{f[0]}</bpmn:outgoing>" for f in flujos if f[1] == eid)
        partes.append(
            f'<bpmn:{tipo} id="{eid}" name="{escape(etiqueta)}">{entradas}{salidas}</bpmn:{tipo}>'
        )
    partes += [
        f'<bpmn:sequenceFlow id="{fid}" sourceRef="{src}" targetRef="{tgt}" />'
        for fid, src, tgt in flujos
    ]
    return "".join(partes)


def _diagrama_bpmn(elementos: list[tuple[str, str, str]],
                   flujos: list[tuple[str, str, str]]) -> tuple[str, str]:
    """Las formas y las líneas del diagrama, colocadas en una fila horizontal.

    Sin esto el diagrama se abre sin posiciones y el editor lo apila todo en la
    esquina, que es lo mismo que no tener diagrama.

    Los eventos se bajan 22 px para que su centro quede alineado con el de las
    tareas, que son más altas.
    """
    y = 120
    formas, lineas = [], []
    x = 180

    for indice, (eid, tipo, _) in enumerate(elementos):
        ancho, alto = _TAMANO_EVENTO if tipo in ("startEvent", "endEvent") else _TAMANO_TAREA
        forma_y = y + 22 if tipo in ("startEvent", "endEvent") else y
        formas.append(
            f'<bpmndi:BPMNShape id="{eid}_di" bpmnElement="{eid}">'
            f'<dc:Bounds x="{x}" y="{forma_y}" width="{ancho}" height="{alto}" />'
            f"</bpmndi:BPMNShape>"
        )

        if indice < len(flujos):
            fid = flujos[indice][0]
            centro_y = y + 60 if tipo == "task" else y + 40
            lineas.append(
                f'<bpmndi:BPMNEdge id="{fid}_di" bpmnElement="{fid}">'
                f'<di:waypoint x="{x + ancho}" y="{centro_y}" />'
                f'<di:waypoint x="{x + ancho + _SEPARACION}" y="{centro_y}" />'
                f"</bpmndi:BPMNEdge>"
            )
        x += ancho + _SEPARACION

    return "".join(formas), "".join(lineas)


def build_bpmn_xml(process_key: str, process_name: str, steps: list[str]) -> str:
    """Diagrama BPMN 2.0 válido a partir de una lista lineal de pasos.

    El primer paso es el evento de inicio, el último el de fin, y los de en
    medio tareas. Incluye la capa de diagrama (BPMNDI) para que se abra
    colocado y no haya que maquetarlo a mano.
    """
    # Un proceso necesita al menos un principio y un final: con menos, el XML
    # sería válido y el diagrama no diría nada.
    if not steps:
        steps = ["Start", "End"]
    if len(steps) == 1:
        steps = [steps[0], "Done"]

    proc_id = f"Process_{process_key}"
    elementos = _elementos_bpmn(steps)
    flujos = [
        (f"Flow_{i + 1}", elementos[i][0], elementos[i + 1][0])
        for i in range(len(elementos) - 1)
    ]
    formas, lineas = _diagrama_bpmn(elementos, flujos)

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"
                  xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI"
                  xmlns:dc="http://www.omg.org/spec/DD/20100524/DC"
                  xmlns:di="http://www.omg.org/spec/DD/20100524/DI"
                  id="Definitions_{process_key}"
                  targetNamespace="{BPMN_TARGET_NAMESPACE}">
  <bpmn:process id="{proc_id}" name="{escape(process_name)}" isExecutable="false">
    {_proceso_bpmn(elementos, flujos)}
  </bpmn:process>
  <bpmndi:BPMNDiagram id="BPMNDiagram_1">
    <bpmndi:BPMNPlane id="BPMNPlane_1" bpmnElement="{proc_id}">
      {formas}
      {lineas}
    </bpmndi:BPMNPlane>
  </bpmndi:BPMNDiagram>
</bpmn:definitions>"""


def empty_bpmn_xml(process_name: str = "New Process") -> str:
    """Minimal empty BPMN diagram for newly created custom processes."""
    return build_bpmn_xml("new_process", process_name, ["Start", "End"])


def slugify(text: str) -> str:
    """Clave estable a partir de un nombre (estaba en el endpoint)."""
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower())
    return s.strip("_")[:120] or "process"


def validar_xml(db: Session, organization_id, xml: str) -> None:
    """Rechaza un diagrama que no es BPMN 2.0 o que pasa del tamaño maximo.

    Revision BPM 2026-11-16: `POST /versions` guardaba cualquier texto, sin
    tope. Un XML roto se guardaba como ultima version y el editor ya no podia
    abrir el proceso. Se parsea con `defusedxml` (sin DTD ni entidades). No se
    exige que sea *ejecutable*: un diagrama puede ser solo documentacion; eso
    se exige al publicar (`publish_version`) y al arrancar.
    """
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int

    tope = get_runtime_int(db, "BPMN_MAX_XML_BYTES", organization_id)
    tamano = len((xml or "").encode("utf8"))
    if tope and tamano > tope:
        raise error(413, "bpm_diagrama_demasiado_grande", bytes=tamano, max=tope)
    try:
        # Revision 23-11-2026: tambien sin DTD (antes solo sin entidades): un
        # BPMN no necesita DOCTYPE y asi no hay ni XXE ni expansiones.
        raiz = fromstring(xml or "", forbid_dtd=True, forbid_entities=True, forbid_external=True)
    except Exception as exc:   # ParseError y los rechazos de defusedxml
        raise error(422, "bpm_xml_no_valido", detail=f"El diagrama no es un XML válido: {exc}") from exc
    if raiz.tag != "{http://www.omg.org/spec/BPMN/20100524/MODEL}definitions":
        raise error(422, "bpm_no_es_bpmn")
    if raiz.find("{http://www.omg.org/spec/BPMN/20100524/MODEL}process") is None \
            and raiz.find("{http://www.omg.org/spec/BPMN/20100524/MODEL}collaboration") is None:
        raise error(422, "bpm_sin_procesos")


# ── Service helpers ───────────────────────────────────────────────────────────
def serialize_process(p: BPMNProcess, include_versions: bool = False) -> dict:
    out = {
        "id": p.id,
        "key": p.key,
        "name": p.name,
        "description": p.description,
        "category": p.category,
        "icon": p.icon,
        "owner": p.owner,
        "sla": p.sla,
        "variables_schema": _esquema(p),
        "source_kind": p.source_kind,
        "source_ref": p.source_ref,
        "latest_version": p.latest_version,
        "published_version": getattr(p, "_published_version", None),
        "status": p.status.value if p.status else "draft",
        "is_seeded": p.is_seeded,
        "is_active": p.is_active,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }
    if include_versions:
        out["versions"] = [serialize_version(v, include_xml=False) for v in p.versions]
        publicadas = [v.version for v in p.versions if v.is_published]
        out["published_version"] = max(publicadas) if publicadas else None
    return out


def anotar_versiones(db: Session, procesos: list[BPMNProcess], *, con_xml: bool = False) -> dict[str, str]:
    """Version publicada de cada proceso (y el XML de su ultima version).

    Revision BPM 2026-11-16: el frontend pedia `GET /bpmn-processes/{id}` uno
    por uno para tener el XML (N+1: 56 peticiones con el catalogo sembrado).
    Dos consultas para toda la lista. Devuelve `{process_id: xml}`.
    """
    ids = [p.id for p in procesos]
    if not ids:
        return {}
    publicadas = dict(
        db.query(BPMNProcessVersion.process_id, func.max(BPMNProcessVersion.version))
        .filter(BPMNProcessVersion.process_id.in_(ids), BPMNProcessVersion.is_published.is_(True))
        .group_by(BPMNProcessVersion.process_id).all())
    for p in procesos:
        p._published_version = publicadas.get(p.id)
    if not con_xml:
        return {}
    filas = (db.query(BPMNProcessVersion.process_id, BPMNProcessVersion.bpmn_xml)
             .join(BPMNProcess, BPMNProcess.id == BPMNProcessVersion.process_id)
             .filter(BPMNProcessVersion.process_id.in_(ids),
                     BPMNProcessVersion.version == BPMNProcess.latest_version)
             .all())
    return dict(filas)


def _esquema(p: BPMNProcess) -> list:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.bpmn_engine import esquema
    return esquema(p)


def estado_de_version(v: BPMNProcessVersion) -> str:
    """Ciclo de una version: draft (borrador) -> published -> retired."""
    if v.is_published:
        return "published"
    return "retired" if v.retired_at else "draft"


def serialize_version(v: BPMNProcessVersion, include_xml: bool = True) -> dict:
    out = {
        "id": v.id,
        "process_id": v.process_id,
        "version": v.version,
        "is_published": v.is_published,
        "state": estado_de_version(v),
        "notes": v.notes,
        "published_at": v.published_at.isoformat() if v.published_at else None,
        "published_by_user_id": v.published_by_user_id,
        "retired_at": v.retired_at.isoformat() if v.retired_at else None,
        "created_at": v.created_at.isoformat() if v.created_at else None,
        "created_by_user_id": v.created_by_user_id,
    }
    if include_xml:
        out["bpmn_xml"] = v.bpmn_xml
    return out


def list_processes(db: Session, organization_id: Optional[str] = None,
                   category: Optional[str] = None,
                   include_inactive: bool = False) -> list[BPMNProcess]:
    q = db.query(BPMNProcess)
    if organization_id is not None:
        q = q.filter(_filtro_de_claves_visibles(organization_id))
    if category:
        q = q.filter(BPMNProcess.category == category)
    if not include_inactive:
        q = q.filter(BPMNProcess.is_active.is_(True))
    return q.order_by(BPMNProcess.category, BPMNProcess.name).all()


def get_process(db: Session, process_id: str) -> Optional[BPMNProcess]:
    return db.query(BPMNProcess).filter(
        BPMNProcess.id == process_id,
        BPMNProcess.is_active.is_(True),
    ).first()


def get_latest_version(db: Session, process_id: str) -> Optional[BPMNProcessVersion]:
    p = get_process(db, process_id)
    if not p:
        return None
    return (db.query(BPMNProcessVersion)
              .filter(BPMNProcessVersion.process_id == process_id,
                      BPMNProcessVersion.version == p.latest_version)
              .first())


def get_version(db: Session, process_id: str, version: int) -> Optional[BPMNProcessVersion]:
    if get_process(db, process_id) is None:
        return None   # borrado o de otra organizacion: 404 como el detalle
    return (db.query(BPMNProcessVersion)
              .filter(BPMNProcessVersion.process_id == process_id,
                      BPMNProcessVersion.version == version)
              .first())


def create_process(db: Session, *, name: str, category: str, key: str,
                   description: Optional[str] = None, icon: Optional[str] = None,
                   owner: Optional[str] = None, sla: Optional[str] = None,
                   bpmn_xml: Optional[str] = None,
                   organization_id: Optional[str] = None,
                   created_by_user_id: Optional[str] = None,
                   is_seeded: bool = False, source_kind: str = "custom",
                   source_ref: Optional[str] = None) -> BPMNProcess:
    exigir_empresa(organization_id)
    if bpmn_xml:
        validar_xml(db, organization_id, bpmn_xml)
    proc = BPMNProcess(
        organization_id=organization_id, key=key, name=name,
        description=description, category=category, icon=icon, owner=owner, sla=sla,
        is_seeded=is_seeded, source_kind=source_kind, source_ref=source_ref,
        created_by_user_id=created_by_user_id, latest_version=1,
        status=BPMNProcessStatus.draft,
    )
    db.add(proc)
    try:
        db.flush()
    except IntegrityError as exc:
        # Carrera perdida: `clave_unica` miro antes y otra alta ocupo la clave
        # entre medias; la rechazan los indices unicos (#33). Es un conflicto
        # (409), no un fallo del servidor.
        db.rollback()
        raise error(409, "bpm_clave_proceso_duplicada", detail=f"Ya existe un proceso con la clave '{key}'. Reintenta la operación.", clave=key) from exc
    xml = bpmn_xml or empty_bpmn_xml(name)
    v = BPMNProcessVersion(
        process_id=proc.id, version=1, bpmn_xml=xml,
        notes="initial", created_by_user_id=created_by_user_id,
    )
    db.add(v)
    db.commit()
    db.refresh(proc)
    return proc


def save_new_version(db: Session, *, process_id: str, bpmn_xml: str,
                     notes: Optional[str] = None,
                     created_by_user_id: Optional[str] = None) -> BPMNProcessVersion:
    proc = get_process(db, process_id)
    if not proc:
        raise error(404, "no_encontrado", detail="Process not found", que="proceso")
    validar_xml(db, proc.organization_id, bpmn_xml)
    # Auditoría 22-11-2026 (baja): la fila del proceso se bloquea antes de
    # numerar (dos guardados a la vez daban la misma versión).
    bloquear_fila(db, proc)
    next_version = (proc.latest_version or 0) + 1
    v = BPMNProcessVersion(
        process_id=process_id, version=next_version, bpmn_xml=bpmn_xml,
        notes=notes, created_by_user_id=created_by_user_id,
    )
    db.add(v)
    proc.latest_version = next_version
    proc.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(v)
    return v


def update_metadata(db: Session, process_id: str, **fields) -> Optional[BPMNProcess]:
    proc = get_process(db, process_id)
    if not proc:
        return None
    for k, val in fields.items():
        if val is None:
            continue
        if k == "variables_schema":
            proc.variables_schema = validar_esquema(val)
            continue
        if k == "status":
            proc.status = BPMNProcessStatus(val)
        elif es_asignable(proc, k):
            setattr(proc, k, val)
    proc.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(proc)
    return proc


def validar_esquema(campos) -> Optional[str]:
    """Las variables declaradas de un proceso (lista), validadas; JSON para guardar."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.bpmn_engine import leer_formulario
    if not campos:
        return None
    try:
        lista = leer_formulario(json.dumps(campos))
    except (ValueError, TypeError) as exc:
        raise error(422, "bpm_esquema_no_valido", detail=f"Variables declaradas no válidas: {exc}") from exc
    nombres = [c["name"] for c in lista or []]
    if len(nombres) != len(set(nombres)):
        raise error(422, "bpm_esquema_no_valido", detail="Variables declaradas repetidas")
    return json.dumps(lista)


def publish_version(db: Session, process_id: str, version: int,
                    user_id: Optional[str] = None) -> Optional[BPMNProcessVersion]:
    """Publica una version: la que ejecutan las instancias nuevas.

    Revision BPM 2026-11-16:
    - solo se publica un diagrama **ejecutable** (422 con los problemas): la
      version publicada es la que arranca el motor, y publicar una que no
      arranca dejaba el proceso sin poder iniciarse;
    - queda **una** publicada: se despublican las demas (antes se acumulaban
      y la vigente solo se deducia por ser la mayor);
    - un proceso de otra organizacion o borrado da 404 como el resto.
    """
    from app.services import bpmn_engine as motor

    if get_process(db, process_id) is None:
        return None
    v = get_version(db, process_id, version)
    if not v:
        return None
    problemas = motor.leer(v.bpmn_xml).problemas
    if problemas:
        raise error(422, "bpm_diagrama_no_ejecutable", problemas="; ".join(map(str, problemas[:20])))
    (db.query(BPMNProcessVersion)
     .filter(BPMNProcessVersion.process_id == process_id, BPMNProcessVersion.id != v.id,
             BPMNProcessVersion.is_published.is_(True))
     .update({BPMNProcessVersion.is_published: False}, synchronize_session="fetch"))
    v.is_published = True
    v.published_at = datetime.now(timezone.utc)
    v.published_by_user_id = user_id
    v.retired_at = None
    v.retired_by_user_id = None
    proc = v.process
    proc.status = BPMNProcessStatus.published
    proc.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(v)
    return v


def retire_version(db: Session, process_id: str, version: int,
                   user_id: Optional[str] = None) -> Optional[BPMNProcessVersion]:
    """Retira una version: no arranca instancias nuevas; las que corren en ella siguen.

    Si era la publicada, el proceso se queda sin version que arrancar hasta
    que se publique otra (`version_ejecutable` da 409).
    """
    v = get_version(db, process_id, version)
    if not v:
        return None
    if v.retired_at and not v.is_published:
        raise error(409, "bpm_version_ya_retirada")
    v.is_published = False
    v.retired_at = datetime.now(timezone.utc)
    v.retired_by_user_id = user_id
    proc = v.process
    db.flush()
    if not any(x.is_published for x in proc.versions):
        proc.status = BPMNProcessStatus.draft
    proc.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(v)
    return v


def delete_process(db: Session, process_id: str) -> bool:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.bpmn_engine import _cancelar_instancia
    proc = get_process(db, process_id)
    if not proc:
        return False
    proc.is_active = False
    proc.updated_at = datetime.now(timezone.utc)
    # M75 (auditoría 22-11-2026): borrar un proceso cancela sus instancias en
    # curso (como Camunda con «cascade»); antes seguían vivas y con tareas en
    # bandejas de un proceso que ya no existía.
    # Revision 23-11-2026: con el motor (cierra tambien aprobaciones abiertas
    # e instancias hijas) y tambien las suspendidas.
    for inst in db.query(BPMNInstance).filter(BPMNInstance.process_id == proc.id,
                                              BPMNInstance.status.in_(("running", "suspended"))).all():
        _cancelar_instancia(db, inst)
    db.commit()
    return True


def duplicate_process(db: Session, process_id: str, *, new_name: str,
                      organization_id: Optional[str] = None,
                      created_by_user_id: Optional[str] = None) -> Optional[BPMNProcess]:
    """Copia un proceso (su ultima version) como proceso propio.

    Revision BPM 2026-11-16: la copia heredaba la organizacion del ORIGEN (una
    copia de un proceso global del catalogo quedaba global, visible para todas
    las organizaciones), la clave era `<clave>_copy_<timestamp>` sin pasar por
    `clave_unica`, y se perdian responsable y SLA.
    """
    src = get_process(db, process_id)
    if not src:
        return None
    src_xml = get_latest_version(db, process_id)
    copia = create_process(
        db, name=new_name, category=src.category,
        key=clave_unica(db, slugify(new_name), organization_id),
        description=src.description, icon=src.icon, owner=src.owner, sla=src.sla,
        bpmn_xml=src_xml.bpmn_xml if src_xml else None,
        organization_id=organization_id,
        created_by_user_id=created_by_user_id,
        is_seeded=False, source_kind="custom", source_ref=src.key,
    )
    if src.variables_schema:
        copia.variables_schema = src.variables_schema
        db.commit()
    return copia


# ── Seeding ───────────────────────────────────────────────────────────────────
def _sin_tocar_y_desfasado(db: Session, proc, xml: str) -> bool:
    """¿La última versión de `proc` la escribió el sistema (sin autor) y difiere de `xml`?"""
    v = (db.query(BPMNProcessVersion)
         .filter(BPMNProcessVersion.process_id == proc.id)
         .order_by(BPMNProcessVersion.version.desc()).first())
    return v is not None and v.created_by_user_id is None and v.bpmn_xml != xml


def sincronizar_catalogo_sembrado(db: Session) -> int:
    """Pone al día los procesos sembrados sin editar de cada empresa que ya sembró el catálogo.

    Se llama al arrancar (24-11-2026): antes, un cambio del catálogo solo llegaba
    a una base existente si alguien pulsaba «sembrar» con `force`.
    """
    with sin_filtro_de_tenant(db):
        orgs = [r[0] for r in db.query(BPMNProcess.organization_id)
                .filter(BPMNProcess.is_seeded.is_(True), BPMNProcess.organization_id.isnot(None))
                .distinct().all()]
    total = 0
    for org in orgs:
        with con_empresa(db, org):
            total += seed_catalogue(db, organization_id=org)["updated"]
    return total


def seed_catalogue(db: Session, organization_id: Optional[str] = None,
                   *, force: bool = False) -> dict:
    """
    Insert/update every process from PROCESS_CATALOGUE for the given org.
    - When `force=False`, existing seeded processes are left alone.
    - When `force=True`, the BPMN XML of each seeded process is regenerated
      (creating a new version). User-customised processes are never touched.
    PENDIENTE 38: sin empresa no se siembra nada (error con codigo antes de
    tocar la base, en vez de fallar a medias al crear la version).
    """
    exigir_empresa(organization_id)
    created = 0
    updated = 0
    skipped = 0
    for entry in PROCESS_CATALOGUE:
        existing = (db.query(BPMNProcess)
                    .filter(BPMNProcess.key == entry["key"],
                            BPMNProcess.organization_id == organization_id)
                    .first())
        xml = build_bpmn_xml(entry["key"], entry["name"], entry["steps"])
        if existing is None:
            create_process(
                db, name=entry["name"], category=entry["category"],
                key=entry["key"], description=entry.get("description"),
                icon=entry.get("icon"), bpmn_xml=xml,
                organization_id=organization_id, is_seeded=True,
                source_kind="seeded",
            )
            created += 1
        elif force and existing.is_seeded:
            save_new_version(db, process_id=existing.id, bpmn_xml=xml,
                             notes="re-seeded from catalogue")
            updated += 1
        elif existing.is_seeded and _sin_tocar_y_desfasado(db, existing, xml):
            # 24-11-2026: el BPM tiene que estar siempre al día. Un proceso
            # sembrado que nadie ha editado (su última versión no tiene autor)
            # se pone al día con el catálogo sin `force`; si alguien lo editó,
            # no se toca.
            save_new_version(db, process_id=existing.id, bpmn_xml=xml,
                             notes="actualizado desde el catálogo")
            updated += 1
        else:
            skipped += 1
    return {"created": created, "updated": updated, "skipped": skipped,
            "total": len(PROCESS_CATALOGUE)}

