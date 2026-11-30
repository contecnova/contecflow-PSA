// Textos de los procesos lineales del catálogo BPM — es. Misma forma en los tres
// idiomas (ver tipos.ts): nombre, descripción y un texto por paso. El castellano
// es el de PROCESS_CATALOGUE (backend); un test comprueba que no se desvían.
import type { TextosLineales } from '../tipos'

const textos: TextosLineales = {
  "ticket_assignment_ml": {
    "name": "Asignación Inteligente (ML)",
    "description": "Routing automático del ticket al agente óptimo.",
    "steps": [
      "Ticket creado",
      "Extraer features",
      "Predecir agente",
      "Validar carga",
      "Asignar"
    ]
  },
  "auto_resolution": {
    "name": "Auto-Resolución",
    "description": "Sugerencia y aplicación automática de resolución vía IA.",
    "steps": [
      "Ticket entrante",
      "Buscar similares",
      "Confidence score",
      "Sugerir respuesta",
      "Auto-cerrar"
    ]
  },
  "alert_correlation": {
    "name": "Correlación de Alertas",
    "description": "Agrupación de alertas relacionadas en un único incidente.",
    "steps": [
      "Alerta entrante",
      "Buscar correlación",
      "Agrupar",
      "Crear incidente padre",
      "Notificar"
    ]
  },
  "voice_agent_ivr": {
    "name": "Agente de Voz / IVR",
    "description": "Flujo conversacional del agente de voz para soporte.",
    "steps": [
      "Llamada entrante",
      "Identificar usuario",
      "Intent detection",
      "Resolver / escalar",
      "Cierre llamada"
    ]
  },
  "multichannel_intake": {
    "name": "Intake Multi-Canal",
    "description": "Recepción de tickets desde email, chat, portal, móvil. Sin empresa destinataria (dirección o número de ninguna empresa, con varias empresas) el mensaje se ignora y no se abre ticket. Una dirección o número declarado por varias empresas va a la única que ha verificado su propiedad; si ninguna, se ignora.",
    "steps": [
      "Mensaje entrante",
      "Identificar empresa destinataria (sin ella, se ignora)",
      "Normalizar canal",
      "Extraer datos",
      "Crear ticket",
      "Confirmación"
    ]
  },
  "escalation_routing": {
    "name": "Escalado",
    "description": "Reglas de escalado por SLA, prioridad y on-call.",
    "steps": [
      "Threshold check",
      "Identificar destino",
      "Notificar",
      "Re-asignar",
      "Auditar"
    ]
  },
  "sla_monitoring": {
    "name": "Monitorización de SLA",
    "description": "Vigilancia continua de plazos SLA del ticket.",
    "steps": [
      "Ticket abierto",
      "OK",
      "At risk",
      "Breach",
      "Reportar"
    ]
  },
  "oncall_scheduling": {
    "name": "Planificación On-Call",
    "description": "Rotación y asignación de guardias.",
    "steps": [
      "Definir rotación",
      "Asignar turno",
      "Notificar",
      "Activar guardia",
      "Cierre turno"
    ]
  },
  "cab_review": {
    "name": "Comité CAB",
    "description": "Reunión de revisión y aprobación del CAB.",
    "steps": [
      "Cambios pendientes",
      "Convocar CAB",
      "Debate",
      "Votación",
      "Decisión registrada"
    ]
  },
  "change_impact_analysis": {
    "name": "Análisis de Impacto",
    "description": "Evaluación de impacto en CMDB y servicios.",
    "steps": [
      "Cambio propuesto",
      "Identificar CIs afectados",
      "Calcular riesgo",
      "Documentar",
      "Adjuntar al RFC"
    ]
  },
  "change_rollout": {
    "name": "Despliegue Escalonado",
    "description": "Rollout por fases con puntos de control.",
    "steps": [
      "Aprobado",
      "Piloto",
      "Wave 1",
      "Wave 2",
      "Producción",
      "Cierre"
    ]
  },
  "rca_wizard": {
    "name": "Asistente RCA",
    "description": "Investigación guiada de causa raíz (5 Whys).",
    "steps": [
      "Definir problema",
      "Recopilar datos",
      "5 Whys",
      "Causa raíz",
      "Plan acción"
    ]
  },
  "kedb_lookup": {
    "name": "Base de Errores Conocidos",
    "description": "Consulta y sugerencia de soluciones existentes.",
    "steps": [
      "Síntomas detectados",
      "Buscar KEDB",
      "Match score",
      "Aplicar workaround",
      "Feedback"
    ]
  },
  "kb_authoring": {
    "name": "Creación de Artículos KB",
    "description": "Ciclo editorial de artículos de la base de conocimiento (también los generados por IA, que nacen en borrador); lo publicado se indexa en el índice común.",
    "steps": [
      "Borrador",
      "Revisión",
      "Publicado",
      "Mantenimiento",
      "Archivado"
    ]
  },
  "smart_catalog": {
    "name": "Catálogo Inteligente",
    "description": "Catálogo de servicios con sugerencias contextuales.",
    "steps": [
      "Cliente busca",
      "Recomendaciones IA",
      "Selección",
      "Solicitud",
      "Tracking"
    ]
  },
  "project_lifecycle": {
    "name": "Ciclo de Vida de Proyecto",
    "description": "Estados de un proyecto desde planificación a cierre.",
    "steps": [
      "Planificación",
      "Activo",
      "On hold",
      "Pausado",
      "Completado",
      "Cerrado"
    ]
  },
  "task_workflow": {
    "name": "Workflow de Tareas",
    "description": "Estados estándar de una tarea ágil.",
    "steps": [
      "Backlog",
      "To-do",
      "En progreso",
      "Bloqueada",
      "Revisión",
      "Hecha"
    ]
  },
  "project_phase": {
    "name": "Fases de Proyecto",
    "description": "Hitos por fase y aprobación de paso de gate.",
    "steps": [
      "Inicio",
      "Diseño",
      "Construcción",
      "Pruebas",
      "Aceptación",
      "Cierre"
    ]
  },
  "task_auto_assignment": {
    "name": "Auto-Asignación de Tareas",
    "description": "ML asigna la tarea al miembro más adecuado del equipo.",
    "steps": [
      "Tarea creada",
      "Extraer skills requeridos",
      "Score por usuario",
      "Capacidad",
      "Asignar"
    ]
  },
  "multi_level_approval": {
    "name": "Aprobación Multinivel",
    "description": "Cadena de aprobaciones con escalado y delegación.",
    "steps": [
      "Solicitud",
      "Nivel 1",
      "Nivel 2",
      "Decisión final",
      "Notificación"
    ]
  },
  "invoice_workflow": {
    "name": "Workflow de Facturas",
    "description": "Emisión, envío y conciliación de facturas.",
    "steps": [
      "Borrador",
      "Emitida",
      "Enviada",
      "Pagada",
      "Cerrada"
    ]
  },
  "churn_prediction": {
    "name": "Predicción de Churn",
    "description": "Detección temprana de clientes en riesgo.",
    "steps": [
      "Recoger features",
      "Inferencia ML",
      "Score",
      "Alerta CSM",
      "Plan retención"
    ]
  },
  "anomaly_detection": {
    "name": "Detección de Anomalías de Login",
    "description": "Identificación de patrones inusuales de acceso.",
    "steps": [
      "Login event",
      "Baseline check",
      "Anomaly score",
      "Alertar SecOps",
      "Bloquear"
    ]
  },
  "revenue_forecast": {
    "name": "Forecasting de Ingresos",
    "description": "Proyección de ingresos basada en pipeline.",
    "steps": [
      "Snapshot pipeline",
      "Ponderar oportunidades",
      "Modelo predictivo",
      "Generar forecast",
      "Publicar"
    ]
  },
  "incident_predictions": {
    "name": "Predicciones de Incidencias",
    "description": "Predicción de MTTR y volumen de tickets.",
    "steps": [
      "Datos históricos",
      "Entrenar",
      "Inferencia",
      "Dashboard",
      "Reentrenar"
    ]
  },
  "semantic_feedback": {
    "name": "Loop de Feedback Semántico",
    "description": "Aprendizaje continuo a partir del feedback del usuario.",
    "steps": [
      "Predicción IA",
      "Recibir feedback",
      "Etiquetar",
      "Reentrenar",
      "Desplegar v+1"
    ]
  },
  "project_overrun_ml": {
    "name": "Predicción de Sobrecoste",
    "description": "ML para anticipar desviaciones de proyecto.",
    "steps": [
      "Snapshot proyecto",
      "Inferencia",
      "Riesgo",
      "Alerta PM",
      "Mitigación"
    ]
  },
  "resource_forecast": {
    "name": "Forecast de Recursos",
    "description": "Proyección de capacidad vs. demanda.",
    "steps": [
      "Capacidad actual",
      "Demanda prevista",
      "Gap analysis",
      "Plan staffing",
      "Publicar"
    ]
  },
  "training_plan": {
    "name": "Plan de Formación",
    "description": "Asignación y seguimiento de cursos.",
    "steps": [
      "Detectar gap",
      "Asignar curso",
      "En progreso",
      "Completado",
      "Certificado"
    ]
  },
  "onboarding": {
    "name": "Onboarding de Empleado",
    "description": "Alta y formación inicial.",
    "steps": [
      "Pre-boarding",
      "Día 1",
      "Semana 1",
      "Mes 1",
      "Confirmación"
    ]
  },
  "governance_compliance": {
    "name": "Compliance de Gobernanza",
    "description": "Verificación periódica de controles de gobernanza.",
    "steps": [
      "Definir control",
      "Auditar",
      "Hallazgos",
      "Remediación",
      "Cierre"
    ]
  },
  "esign_workflow": {
    "name": "Firma Electrónica",
    "description": "Solicitud, firma y archivo de documento.",
    "steps": [
      "Preparar",
      "Enviar a firmar",
      "Firmado",
      "Archivar",
      "Notificar"
    ]
  },
  "uat_acceptance": {
    "name": "UAT — User Acceptance Testing",
    "description": "Aceptación de entregables por el cliente.",
    "steps": [
      "Plan UAT",
      "Ejecución",
      "Defectos",
      "Re-test",
      "Aceptado"
    ]
  },
  "workflow_blueprint": {
    "name": "Blueprint de Workflow",
    "description": "Diseño visual de workflows declarativos del Service Desk.",
    "steps": [
      "Borrador",
      "Compilar reglas",
      "Publicar",
      "En uso",
      "Archivado"
    ]
  },
  "automation_workflow": {
    "name": "Workflow de Automatización",
    "description": "Triggers + condiciones + acciones programáticas.",
    "steps": [
      "Borrador",
      "Activo",
      "Disparado",
      "Pausado",
      "Archivado"
    ]
  },
  "data_import": {
    "name": "Importación de Datos",
    "description": "Carga masiva CSV / Excel.",
    "steps": [
      "Subir archivo",
      "Validación",
      "Procesando",
      "Completado",
      "Reporte"
    ]
  },
  "jira_sync": {
    "name": "Sincronización con Jira",
    "description": "Sync continuo bidireccional con Jira.",
    "steps": [
      "Pull Jira",
      "Diff",
      "Push local",
      "Reconciliar",
      "Próximo ciclo"
    ]
  },
  "etl_pipeline": {
    "name": "Pipeline ETL",
    "description": "Extracción, transformación y carga en el data warehouse.",
    "steps": [
      "Extract",
      "Transform",
      "Validate",
      "Load",
      "Quality check"
    ]
  },
  "data_governance_review": {
    "name": "Revisión Data Governance",
    "description": "Aprobación de datasets y políticas de acceso. Catalogar y clasificar incluye la sensibilidad de las columnas de la capa semántica del motor analítico (pública, interna, personal, salarial).",
    "steps": [
      "Catalogar",
      "Clasificar",
      "Aprobación",
      "Publicado",
      "Auditoría"
    ]
  },
  "portal_conversation": {
    "name": "Conversación del portal (chat y llamadas)",
    "description": "Chat operador-cliente (conversaciones formales, chat de colaboración y chat en vivo de Soporte): adjuntos validados (contenido, AV/DLP, tipos y tamaño por empresa); llamada o videollamada solo iniciada por el operador, el cliente acepta o rechaza; grabación solo si la empresa la permite, la propone el operador y el cliente consiente (puede retirarlo).",
    "steps": [
      "Mensaje del cliente",
      "Validar adjuntos (contenido, AV/DLP)",
      "Política GRC y aprobación",
      "Respuesta del operador",
      "Operador inicia llamada o videollamada",
      "Cliente acepta o rechaza",
      "Consentimiento de grabación del cliente (opcional; retirable)",
      "Llamada y cierre",
      "Conversación atendida"
    ]
  },
  "cert_program": {
    "name": "Programa de certificación",
    "description": "Alcance, declaración de aplicabilidad, implantación, pruebas independientes, auditorías y certificado (ISO 27001, TISAX, NIS2, SOX, J-SOX, IEC 62443).",
    "steps": [
      "Alcance y objetivos",
      "Análisis de carencias y riesgos",
      "Declaración de aplicabilidad",
      "Implantación de controles",
      "Pruebas de eficacia (otra persona)",
      "Auditoría interna",
      "Revisión por la dirección",
      "Auditoría de certificación",
      "Certificado vigente"
    ]
  },
  "cert_audit_capa": {
    "name": "Auditoría, hallazgo y acción correctiva",
    "description": "De la auditoría al cierre del hallazgo: acción correctiva como tarea, verificación de eficacia y cierre por otra persona.",
    "steps": [
      "Auditoría planificada",
      "Muestras y trabajo de campo",
      "Hallazgo registrado",
      "Acción correctiva (tarea)",
      "Acción hecha",
      "Verificación de eficacia (otra persona)",
      "Hallazgo corregido",
      "Cierre (no quien corrigió)"
    ]
  },
  "nis2_incident": {
    "name": "Incidente notificable NIS2",
    "description": "Incidente significativo desde el Service Desk con los relojes de 24 h, 72 h y 1 mes y el registro de comunicaciones a la autoridad.",
    "steps": [
      "Incidente detectado (ticket)",
      "Evaluación de significatividad",
      "Alerta temprana (24 h)",
      "Notificación (72 h)",
      "Informes intermedios",
      "Informe final (1 mes)",
      "Cierre y lecciones"
    ]
  },
  "product_release": {
    "name": "Versión del producto: revisión independiente → SBOM → firma → despliegue",
    "description": "Paso a producción de contecflow por versión: otra persona revisa todos los commits, se generan el SBOM y el análisis de dependencias, se firma la etiqueta con su manifiesto y se despliega la etiqueta (sin hooks ni CI).",
    "steps": [
      "Cambios en main con prueba general",
      "Estado de la versión",
      "Revisión independiente (otra persona)",
      "SBOM y análisis de dependencias",
      "Manifiesto y etiqueta firmada",
      "Despliegue de la etiqueta",
      "Evidencias en Certificaciones"
    ]
  },
  "bot_identity_link": {
    "name": "Vincular persona con el bot de Teams",
    "description": "El bot de Teams reconoce a quien escribe solo por el vínculo de su identidad de Entra ID (tenant + aadObjectId, firmados por Microsoft), nunca por su nombre visible. La persona pide un código de un solo uso en su perfil y lo escribe al bot; sin vínculo, el bot no identifica a nadie y explica cómo vincularse.",
    "steps": [
      "Pedir código en el perfil (30 min; solo se guarda su huella)",
      "Escribir «vincular <código>» al bot",
      "Comprobar firma de Microsoft, código y tenant de la empresa",
      "Guardar vínculo tenant + aadObjectId (auditado)",
      "El bot reconoce por el vínculo (sin él, pide vincular)",
      "Quitar vínculo (persona, administrador o RGPD)"
    ]
  },
  "superadmin_company_access": {
    "name": "Acceso del superadmin a los datos de una empresa",
    "description": "El superadmin de la plataforma solo ve o cambia datos de una empresa tras elegirla con un motivo y una caducidad; su sesión queda filtrada y vigilada como la de cualquier usuario de esa empresa, con su propia identidad. La elección, el cambio y la salida quedan en la auditoría de la empresa y en la de la plataforma, y sus lecturas en un registro agregado por franja que ve la administración de la empresa.",
    "steps": [
      "Elegir empresa en el selector (solo superadmin)",
      "Indicar motivo y duración (con tope)",
      "Auditar la elección en la empresa y en la plataforma",
      "Trabajar con la sesión filtrada a esa empresa (identidad propia)",
      "Registrar lecturas agregadas por franja (SUPERADMIN_READ)",
      "Salir, cambiar o caducar (auditado)",
      "Revisión por la administración de la empresa (auditoría e informe de cumplimiento)"
    ]
  },
  "metric_certification": {
    "name": "Certificación de métricas",
    "description": "Una métrica del catálogo analítico pasa de propuesta a certificada: ensayo contra los datos, revisión de negocio y certificación por un administrador distinto del autor (separación de funciones). Solo las certificadas responden en las preguntas, los informes y las alertas; se revisan cada cierto tiempo y se retiran si dejan de valer.",
    "steps": [
      "Propuesta (autor)",
      "Ensayo y validación contra los datos",
      "Revisión de negocio",
      "Certificación (administrador distinto del autor)",
      "Publicada en el catálogo",
      "Revisión periódica",
      "Retirada (auditada)"
    ]
  },
  "analytics_question_review": {
    "name": "Revisión de preguntas analíticas",
    "description": "Una pregunta valorada en negativo, o respondida con confianza frágil, se revisa: se corrige la capa semántica o el catálogo, o se valida como ejemplo del banco de preguntas; después se vigila la deriva de la confianza.",
    "steps": [
      "Valoración negativa o confianza frágil",
      "Triaje",
      "Corrección del catálogo o ejemplo validado",
      "Publicado en el banco de ejemplos",
      "Deriva vigilada"
    ]
  },
  "document_periodic_review": {
    "name": "Revisión periódica de documento",
    "description": "Los documentos vigentes cuyo tipo fija una revisión cada N meses se revisan a tiempo: la tarea diaria avisa a su autor cuando vence, quien lo revisa lo marca como revisado (auditado) o sube una versión nueva, que vuelve a pasar por la aprobación del tipo.",
    "steps": [
      "Versión vigente con revisión del tipo (meses)",
      "Aviso al autor al vencer (tarea diaria)",
      "Revisar el contenido",
      "Marcar revisado o subir versión nueva",
      "Aprobación de la versión nueva si el tipo la pide",
      "Siguiente plazo de revisión"
    ]
  },
  "document_retention_disposition": {
    "name": "Disposición al fin de la retención",
    "description": "Cuando vence la retención de un documento (la mayor de su tipo y su carpeta), según el tipo va a la papelera, queda pendiente de decisión de la dirección (eliminar o conservar más días) o se conserva. Lo que coincide con un bloqueo legal no se toca; la papelera se purga pasados los días de la empresa, salvo lo bloqueado.",
    "steps": [
      "Retención vencida (tipo y carpeta)",
      "Comprobar bloqueo legal (también por carpeta)",
      "Disposición del tipo: papelera, decisión o conservar",
      "Decisión de la dirección (eliminar o conservar)",
      "Papelera con restauración",
      "Purga pasados los días de la empresa (salvo bloqueo)",
      "Auditoría encadenada de cada paso"
    ]
  },
  "audit_execution": {
    "name": "Ciclo de una auditoría",
    "description": "Una auditoría de cualquier tipo (5S, LPA, ISO, proveedor, inspección, certificación…) desde que se planifica hasta que se cierra: se asigna a un auditor independiente del ámbito si el tipo lo exige, se ejecuta con la versión congelada del formulario (en el móvil, también sin conexión), se envía, la revisa otra persona y se cierra con nota y semáforo; nunca como favorable con una no conformidad mayor abierta.",
    "steps": [
      "Planificada (plan, programa o a mano)",
      "Asignada (auditor independiente si el tipo lo exige)",
      "En curso con la versión congelada del formulario",
      "Respuestas y evidencias (fotos, firma, ubicación solo si el tipo la pide)",
      "Enviada (obligatorias y evidencias completas)",
      "Revisión (otra persona)",
      "Hallazgos propuestos de cada respuesta que falla",
      "Cerrada con nota y semáforo (no favorable con NC mayor abierta)"
    ]
  },
  "audit_nonconformity_capa": {
    "name": "Hallazgo, no conformidad y acción",
    "description": "Del hallazgo al cierre en cualquier auditoría (generaliza el de Certificaciones): clasificación, contención inmediata, análisis de causa con el método elegido (simple, 5 porqués, Ishikawa, 8D), acción correctiva o preventiva que nace como tarea, verificación de eficacia por otra persona pasado el plazo y cierre por quien no corrigió; o destino a riesgo o idea de mejora.",
    "steps": [
      "Hallazgo registrado y clasificado",
      "Contención o corrección en el sitio",
      "Análisis de causa (simple, 5 porqués, Ishikawa, 8D)",
      "Acción correctiva o preventiva (tarea)",
      "Acción hecha",
      "Verificación de eficacia (otra persona, pasado el plazo)",
      "Destino: acción, riesgo o mejora",
      "Cierre (no quien corrigió)"
    ]
  },
  "audit_template_publication": {
    "name": "Publicación de una plantilla de formulario",
    "description": "Una plantilla de formulario (auditorías y, más adelante, el resto de formularios) pasa de borrador a publicada: se diseña en el constructor, se traduce, se valida entera y la publica una persona (otra distinta si la empresa separa diseño y publicación). La versión publicada queda congelada con su huella y es la que usan las auditorías nuevas; para cambiarla se abre una versión nueva y se compara con la anterior, que se conserva.",
    "steps": [
      "Borrador (nuevo, duplicado, importado o generado desde una norma)",
      "Constructor: secciones, preguntas, lógica, pesos y evidencias",
      "Traducción de los textos a los idiomas de la versión (la revisa una persona)",
      "Validación completa (tipos, lógica sin ciclos, pesos, textos)",
      "Publicación (otra persona si la empresa separa diseño y publicación)",
      "Versión congelada con huella SHA-256 y vigente",
      "Cambios en una versión nueva, con diferencias; la anterior se conserva"
    ]
  }
}

export default textos
