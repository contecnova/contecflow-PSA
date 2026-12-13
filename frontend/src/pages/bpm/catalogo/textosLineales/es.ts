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
    "description": "Revisión y aprobación de un cambio por el comité: de proyecto o ITIL, con las mismas reglas de quórum, votos en una sola tabla y quien pidió el cambio sin voto (segregación de funciones registrada).",
    "steps": [
      "Cambios pendientes",
      "Convocar CAB (sin quien pidió el cambio)",
      "Debate",
      "Votación (quórum común; quien pidió no vota)",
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
    "description": "Artículo de la base de conocimiento: borrador, revisión por un revisor (publicar o devolver con motivo), publicado e indexado; un barrido avisa de caducados y contradicciones y recoge preguntas sin respuesta; al final, archivado.",
    "steps": [
      "Borrador",
      "Enviado a revisión",
      "Revisión: publicar o devolver con motivo",
      "Publicado e indexado",
      "Revisión de caducados, contradicciones y huecos (barrido)",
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
    "description": "Ciclo de la factura: borrador, aprobación previa si la empresa tiene flujo de facturas, enviada, vencida si no se cobra y pagada o cancelada (la cancelación libera lo facturado). Todo cambio queda auditado.",
    "steps": [
      "Borrador",
      "Aprobación (si la empresa tiene flujo de facturas)",
      "Enviada",
      "Vencida (si no se cobra a tiempo)",
      "Pagada o cancelada"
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
    "description": "Los eventos de seguridad pasan por reglas de detección (fuerza bruta, credenciales, MFA, país nuevo, Tor, VPN, escalada, abuso de API); se registra la anomalía con su severidad y una detección que un analista convierte en incidente, contiene o descarta y resuelve. No bloquea cuentas por sí misma.",
    "steps": [
      "Evento de seguridad (acceso, MFA, ABAC, límite de peticiones)",
      "Reglas de detección (umbral por ventana o histórico de 30 días)",
      "Anomalía de acceso con su severidad",
      "Abrir o acumular la detección (MITRE, cadena de ataque)",
      "Incidente abierto por un analista (investigando)",
      "Contener o marcar falso positivo",
      "Resolver"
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
    "description": "Riesgo de proyecto con una sola fuente: estado actual y previsión, semáforo único y alerta al nivel que fija la empresa.",
    "steps": [
      "Snapshot proyecto",
      "Estado actual y previsión",
      "Semáforo único",
      "Alerta al nivel de la empresa",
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
    "description": "Aceptación de entregables por el cliente en el portal: el equipo prepara la sesión con sus casos y el entorno (las credenciales de prueba se guardan cifradas), el cliente con permiso de aprobar ejecuta los casos (pendiente, superado, fallido u omitido), reporta defectos y firma con superada, fallida o condicionada; cualquier otro resultado se rechaza.",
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
      "Grabación en el servidor y transcripción (egress de la empresa; lo confidencial, solo STT local)",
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
      "Manifiesto y etiqueta firmada (obligatoria en producción)",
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
      "Registrar lecturas agregadas por franja (auditadas)",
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
    "description": "Una auditoría de cualquier tipo (5S, LPA, ISO, proveedor, inspección, certificación…) desde que se planifica hasta que se cierra: se asigna a un auditor que no es el responsable del ámbito si el tipo exige independencia; un solo auditor la ejecuta con la versión congelada del formulario, evaluada al momento con la misma lógica en el navegador y en el servidor; fotos y adjuntos van a Documentos y las firmas se hacen en pantalla; también se puede hacer en el móvil sin conexión (PWA): se descarga la auditoría, lo hecho queda cifrado en el dispositivo y se sincroniza al volver la red, y si otra persona la tomó entretanto se guarda como copia para resolver; se envía completa con nota y semáforo, la revisa otra persona (los hallazgos propuestos pasan a hallazgos), sale el informe PDF con la marca de la empresa y se cierra con conclusión; nunca como favorable con una no conformidad mayor abierta.",
    "steps": [
      "Planificada (plan, programa o a mano)",
      "Asignada (el auditor no es el responsable del ámbito si el tipo exige independencia)",
      "En curso: un auditor la bloquea y responde con la versión congelada del formulario (también sin conexión en el móvil)",
      "Respuestas evaluadas al momento; fotos y adjuntos en Documentos; firma en pantalla (ubicación solo si el tipo la pide); sin conexión, cola cifrada que se sincroniza al volver la red (conflictos guardados como copia); fotos revisadas antes de guardarlas (caras difuminadas) y vídeo comprimido en el dispositivo; QR del ámbito leído con la cámara para comprobar el sitio; también sin conexión para quien la hace desde fuera",
      "Enviada (completa, con nota y semáforo del tipo)",
      "Revisión por otra persona: hallazgos propuestos → hallazgos",
      "Firma del auditado si el tipo la pide e informe PDF con la marca de la empresa",
      "Cerrada con conclusión (nunca favorable con NC mayor abierta)"
    ]
  },
  "audit_nonconformity_capa": {
    "name": "Hallazgo, no conformidad y acción",
    "description": "Del hallazgo al cierre en cualquier auditoría (generaliza el de Certificaciones y los dos salen en la misma bandeja): clasificación permitida por el tipo, contención inmediata o corrección en el sitio, análisis de causa con el método elegido (simple, 5 porqués, Ishikawa, 8D), acción de contención, correctiva, preventiva o de mejora que nace como tarea, verificación de eficacia por otra persona a partir de la fecha programada y cierre por quien no corrigió; o destino a un riesgo o a una lección aprendida existentes.",
    "steps": [
      "Hallazgo registrado y clasificado (según el tipo)",
      "Contención o corrección en el sitio",
      "Análisis de causa (simple, 5 porqués, Ishikawa, 8D)",
      "Acción de contención, correctiva, preventiva o de mejora (tarea)",
      "Acción hecha (la tarea se cierra y se programa la verificación)",
      "Verificación de eficacia (otra persona, a partir de la fecha)",
      "Destino: acción, riesgo o lección aprendida",
      "Cierre (no quien corrigió ni hizo sus acciones)"
    ]
  },
  "audit_template_publication": {
    "name": "Publicación de una plantilla de formulario",
    "description": "Una plantilla de formulario (auditorías y los cuestionarios de PIR, ciclos de evaluación, actas de ALM, formularios públicos y Service Desk, cada uno con las reglas de su módulo) pasa de borrador a publicada: se diseña en el constructor común, se traduce con el traductor del motor, se valida entera y la publica una persona (otra distinta si la empresa separa diseño y publicación). La versión publicada queda congelada con su huella y es la que usan las auditorías nuevas; para cambiarla se abre una versión nueva y se compara con la anterior, que se conserva.",
    "steps": [
      "Borrador (nuevo, duplicado, importado o generado desde una norma)",
      "Constructor: secciones, preguntas, lógica, pesos y evidencias",
      "Traducción de los textos a los idiomas de la versión (la revisa una persona)",
      "Validación completa (tipos, lógica sin ciclos, pesos, textos)",
      "Publicación (otra persona si la empresa separa diseño y publicación)",
      "Versión congelada con huella SHA-256 y vigente",
      "Cambios en una versión nueva, con diferencias; la anterior se conserva"
    ]
  },
  "document_media_transcription": {
    "name": "Transcripción de vídeo y audio",
    "description": "Una versión de vídeo o audio del gestor se transcribe con el STT propio para que el índice la cite por segundo: primero lo local; un proveedor externo solo si la clasificación no pasa del tope de la IA externa; si no hay proveedor permitido, queda pendiente con estado visible. La voz es dato personal: se puede borrar la transcripción a petición, salvo bloqueo legal.",
    "steps": [
      "Versión de vídeo o audio subida",
      "Transcripción pendiente (cola de documentos o tarea periódica)",
      "Elegir proveedor: local primero; externo solo hasta el tope (D6)",
      "Sin proveedor permitido: pendiente con estado visible",
      "Transcripción hecha (segmentos con segundos)",
      "Indexar con cita por segundo",
      "Borrar a petición (RGPD) salvo bloqueo legal"
    ]
  },
  "storage_destination_change": {
    "name": "Cambio de destino del almacenamiento de ficheros",
    "description": "La empresa pasa a guardar sus ficheros en su propio S3 compatible (o vuelve al de la plataforma): las claves se guardan cifradas, la conexión se prueba de verdad (escribir cifrado, leer y borrar) antes de activarlo, y los ficheros existentes se trasladan por lotes reanudables; lo que retiene un bloqueo legal no se toca y el origen se borra tras copiar. Todo queda en la cadena de auditoría.",
    "steps": [
      "Destino propio: bucket, región, endpoint y claves cifradas de la empresa",
      "Probar la conexión: bucket, escribir con cifrado, leer el cifrado aplicado y borrar",
      "Activar el destino propio (exige la prueba buena tras el último cambio)",
      "Migrar los ficheros existentes por lotes, con progreso y cursor",
      "Bloqueo legal: lo retenido no se toca y sigue legible donde está",
      "Copiar cifrado, comprobar el tamaño y borrar del origen (RGPD)",
      "Interrumpida o con fallos: reanudar desde el cursor",
      "Terminada: cada paso en la cadena de auditoría"
    ]
  },
  "document_image_analysis": {
    "name": "Análisis de imágenes y datos personales al indexar",
    "description": "Antes de indexar un documento se detectan sus datos personales (se cuentan y, si la empresa lo pide, se enmascaran en el índice) y se analizan sus imágenes y los fotogramas de sus vídeos: una descripción con IA de visión y un vector de imagen local para buscarlas por lo que se ve. Lo confidencial, y lo que lleva datos personales sin enmascarar, solo va a una IA local; sin ella no se manda a nadie y queda un aviso visible.",
    "steps": [
      "Documento con texto, imágenes o vídeo para indexar",
      "Detectar datos personales (contar; enmascarar si la empresa lo pide)",
      "Clasificación para la IA: la del documento o la de los datos personales",
      "Elegir IA de visión: la de la empresa hasta el tope; por encima, solo local (D6)",
      "Sin IA permitida: sin descripción y con aviso visible",
      "Descripción de cada imagen o fotograma (tope de gasto y uso registrados)",
      "Vector de imagen local para buscar por lo que se ve",
      "Indexar con cita por página o segundo; análisis visible en la ficha"
    ]
  },
  "portal_knowledge_question": {
    "name": "Pregunta del cliente a la documentación",
    "description": "Un cliente pregunta en el portal sobre lo que ya tiene publicado (base de conocimiento pública, wiki del portal y documentos del portal de sus proyectos). Los permisos se aplican antes de buscar; la respuesta lleva citas y, si no hay información o el cliente la marca como no útil, la pregunta pasa a los huecos de la base de conocimiento para que alguien la responda y la publique.",
    "steps": [
      "Pregunta del cliente en su idioma",
      "Comprobar portal activo, ritmo y tope de gasto",
      "Buscar solo en lo publicado para ese cliente",
      "Responder con citas (IA local o extractos si pasa del tope)",
      "Valoración del cliente",
      "Hueco de la KB si no hay respuesta o no es útil",
      "Artículo publicado que cierra el hueco"
    ]
  },
  "audit_program": {
    "name": "Programa anual de auditorías y planes recurrentes",
    "description": "Programa anual de auditorías (ISO 19011) con sus planes recurrentes: se propone con objetivos, riesgos y alcance, lo aprueba la dirección y sus planes (tipo, ámbitos del árbol sede › planta › área › línea › puesto, recurrencia, ventana, auditores y estrategia de asignación) generan solas las auditorías por el planificador común, sin duplicar aunque corran dos procesos; la asignación rota, salta ausencias y respeta la independencia del tipo; el cumplimiento del plan se sigue en el calendario.",
    "steps": [
      "Programa propuesto (objetivos, riesgos y alcance)",
      "Aprobación del programa (quien lo propone no lo aprueba)",
      "Planes recurrentes: tipo, ámbitos, recurrencia, ventana, auditores y estrategia",
      "Generación automática por el planificador común (sin duplicados)",
      "Asignación con rotación, sin ausencias y con la independencia del tipo",
      "Aviso previo al auditor",
      "Seguimiento del cumplimiento (también en el panel del catálogo analítico): a tiempo, tarde, vencidas y pendientes",
      "Cierre y revisión del programa"
    ]
  },
  "layered_process_audit": {
    "name": "Auditoría por capas (LPA)",
    "description": "El mismo proceso lo auditan varios niveles de la empresa (jefe de equipo, supervisión, jefatura, dirección), cada uno con su rol y su frecuencia: cada auditoría lleva preguntas cortas del banco elegidas al azar o rotando para que no se respondan de memoria, lo que se pueda se corrige en el sitio y la cobertura por capa mide el cumplimiento del plan, el porcentaje de NOK y los NOK que se repiten.",
    "steps": [
      "Niveles de la empresa: rol, frecuencia y a quién escalan",
      "Plan LPA por nivel y ámbito (línea, puesto…)",
      "Preguntas del banco en cada ejecución (al azar o rotando)",
      "Ejecución por la persona del nivel; corrección en el sitio",
      "Hallazgos y acciones de los NOK",
      "Cobertura por capa (métrica del catálogo): cumplimiento, % de NOK y NOK repetidos",
      "Escalado al nivel superior si no se hace o sale en rojo"
    ]
  },
  "lpa_escalation": {
    "name": "Escalado de auditorías",
    "description": "Reglas de escalado de la empresa sobre las auditorías: auditoría vencida sin hacer, acción vencida, no conformidad mayor abierta o auditoría con semáforo rojo, tras las horas que fije cada regla, avisan por el sistema común de avisos a quien corresponda (responsable, auditado, nivel superior, un rol o una persona), quedan registradas una vez por regla y objeto y, si la empresa tiene el proceso publicado, abren su seguimiento en el BPM; se dan por resueltas al hacerse o cerrarse.",
    "steps": [
      "Regla de la empresa: evento, horas y destino",
      "Tarea periódica: auditoría o acción vencida, NC mayor, nota roja",
      "Aviso a la persona de destino por el sistema común",
      "Registro del escalado (una vez por regla y objeto)",
      "Seguimiento en el BPM si la empresa tiene el proceso publicado",
      "Nivel siguiente si sigue sin resolverse",
      "Resuelto al hacerse o cerrarse (registro encadenado)"
    ]
  },
  "external_audit": {
    "name": "Auditoría por un auditor externo",
    "description": "Un auditor externo (de la ficha de auditores, con NDA, independencia declarada y sin conflictos si el tipo exige independencia) ejecuta una auditoría o las de un plan con un enlace personal: alcance mínimo, plazo con tope de la empresa, revocable, solo se guarda la huella del token y, si la empresa lo pide, entra con un código de un solo uso que llega a su correo (intentos limitados). Ejecuta con la misma pantalla y la misma evaluación que dentro, sube evidencias a Documentos y firma; cada consulta y cada acción quedan registradas. La revisa y la cierra una persona de la empresa.",
    "steps": [
      "Conceder el enlace (auditor con NDA e independencia; el auditado no lo concede)",
      "Correo al auditor en su idioma con el enlace",
      "Código de un solo uso por correo si la empresa lo exige (intentos limitados)",
      "Ejecución con la evaluación común: respuestas, evidencias y firma",
      "Envío (completa, con nota y semáforo) y aviso al responsable",
      "Revisión interna: hallazgos propuestos → hallazgos y acciones",
      "Cierre y revocación o caducidad del enlace (registro de cada acceso)"
    ]
  },
  "supplier_audit": {
    "name": "Autoevaluación de proveedor o cliente por el portal",
    "description": "La empresa asigna un formulario publicado a proveedores o clientes: nace una auditoría por destinatario y sus contactos reciben aviso y correo en su idioma. La responden en su portal con evidencias y firma (misma evaluación que dentro; solo ven lo suyo); la empresa la revisa y la convierte en hallazgos y acciones; la de un proveedor puede pasar a su evaluación de riesgo de Proveedores (propuesta desde los criterios de riesgo de las preguntas, que confirma una persona) y, si hace falta, nace la auditoría in situ desde la autoevaluación (a mano, o sola si llega en rojo y la empresa lo pide), con el mismo formulario y ámbito.",
    "steps": [
      "Asignar el formulario publicado a proveedores o clientes",
      "Aviso y correo a sus contactos del portal en su idioma",
      "Respuesta en el portal con evidencias y firma",
      "Envío y aviso al responsable",
      "Revisión: hallazgos propuestos → hallazgos y acciones",
      "Proveedor: evaluación de riesgo desde la autoevaluación (la confirma una persona)",
      "Auditoría in situ desde la autoevaluación (a mano o sola si llega en rojo; mismo formulario y ámbito) y cierre"
    ]
  },
  "audit_ai_assist": {
    "name": "Propuestas de IA en auditorías",
    "description": "Con la IA de auditorías activada por la empresa, una persona pide una propuesta: preguntas desde una norma de la biblioteca o un texto, el resumen de una auditoría o hallazgos con su causa raíz y acción al revisar. Va por el Hub de IA (proveedor y modelo por función, guardarraíles, redacción de datos personales, presupuesto, uso y coste registrados); lo que pase del tope de clasificación de la empresa solo va a una IA local y, sin ella, no se manda. Nada se guarda hasta que la persona lo confirma por las rutas de siempre.",
    "steps": [
      "Petición de una persona (constructor o revisión)",
      "Comprobar que la empresa tiene la IA activada",
      "Clasificación: interno o la más alta de las evidencias; tope y proveedor local",
      "Llamada por el Hub de IA (guardarraíles, presupuesto, uso y coste)",
      "Propuesta limpia (solo preguntas válidas; hallazgos solo de lo que falló)",
      "La persona revisa, cambia o descarta",
      "Lo aceptado se guarda por las rutas de siempre (registro encadenado con la huella)"
    ]
  },
  "form_ai_answers": {
    "name": "IA que propone respuestas (PIR y auditorías)",
    "description": "En una PIR o en la ejecución de una auditoría, con la IA activada por la empresa, la persona pide respuestas propuestas para las preguntas aún sin responder. Nunca en evaluaciones de desempeño, actas ni formularios públicos (bloqueado en el servidor). Va por el punto único de IA (función del Hub, tope de gasto, uso registrado); lo confidencial solo a una IA local y, sin ella, no se manda; sin nombres de personas y sin las de quien limitó el tratamiento o no consintió. Nada se guarda: la persona acepta o edita y guarda; la cadena de auditoría registra qué propuso la IA y qué se aceptó o editó.",
    "steps": [
      "Petición de quien puede rellenar (responsable de la PIR o auditor que la ejecuta)",
      "Comprobar uso permitido (PIR o auditoría), IA activada y RGPD (finalidad IA)",
      "Clasificación y regla D6: tope de IA externa o proveedor local",
      "Llamada por el punto único de IA (tope de gasto, uso y coste)",
      "Propuesta validada pregunta a pregunta con la evaluación común; rastro en la cadena",
      "La persona acepta, edita o descarta (nada se guarda solo)",
      "Guardado por la ruta de siempre: la cadena dice qué se aceptó y qué se editó"
    ]
  },
  "access_review_campaign": {
    "name": "Recertificación de accesos",
    "description": "Campaña que fotografía los accesos de cada usuario (rol, capacidades, MFA, último acceso) y los reparte a su responsable; cada acceso se mantiene, revoca o modifica con comentario (nadie decide sobre sí mismo) y al cerrar se aplican las revocaciones y se exportan las evidencias.",
    "steps": [
      "Abrir campaña con vencimiento",
      "Fotografiar accesos y asignar revisor",
      "Mis revisiones pendientes",
      "Decidir cada acceso (nunca sobre uno mismo)",
      "Cerrar la campaña",
      "Aplicar revocaciones (desactiva cuentas)",
      "Exportar evidencias (auditado)"
    ]
  },
  "security_change_request": {
    "name": "Cambio de seguridad con segundo administrador",
    "description": "Con la regla de dos administradores activa, un cambio de la política de cuentas o un restablecimiento de MFA queda como solicitud que debe aprobar otro administrador (nunca quien la pidió ni la persona afectada); caduca a los 7 días y todo queda auditado.",
    "steps": [
      "Proponer el cambio (política o restablecer MFA)",
      "Validar (la lista de IP no deja fuera al actor)",
      "Solicitud pendiente y aviso a los administradores",
      "Otro administrador revisa (caduca a los 7 días)",
      "Aprobar o rechazar con comentario",
      "Aplicar el cambio (auditado)"
    ]
  },
  "legal_hold_ediscovery": {
    "name": "Retención, bloqueo legal y eDiscovery",
    "description": "Políticas de retención por tipo de registro (nacen apagadas, con vista previa y mínimo de días) y bloqueos legales por tipo, campo y valor que impiden borrar por retención, a mano, por RGPD o por baja de empresa; el chat tiene además sus custodias y la exportación de eDiscovery.",
    "steps": [
      "Definir la política de retención del tipo",
      "Vista previa: lo que borraría y lo que salva un bloqueo",
      "Abrir bloqueo legal con referencia del caso",
      "Pasada diaria: borra lo vencido no bloqueado",
      "Exportación de eDiscovery del chat",
      "Levantar el bloqueo (auditado)"
    ]
  },
  "ai_governance": {
    "name": "Gobierno de la IA",
    "description": "La empresa registra proveedores de IA (cualquiera del catálogo: en la nube, locales o compatibles con OpenAI; para chat, vectores, voz a texto y visión) con su clave cifrada, enruta modelos por función, fija el tope de gasto, activa módulos y define salvaguardas (datos personales, palabras prohibidas, tokens); cada petición pasa por ellas y queda en los registros de evaluación, uso y acciones.",
    "steps": [
      "Registrar proveedor del catálogo (nube o local) y clave cifrada",
      "Enrutar modelos y fijar el tope diario",
      "Activar los módulos de IA",
      "Definir salvaguardas",
      "Evaluar cada petición (permitir, ocultar o bloquear)",
      "Registrar evaluación, uso y acciones",
      "Revisar registros y estadísticas"
    ]
  },
  "ai_assistant_action": {
    "name": "Acción propuesta por el asistente de IA",
    "description": "El asistente, un agente externo por MCP o el asistente del portal leen sin más; para escribir proponen la acción, una persona la confirma o la rechaza (por MCP, en la bandeja de aprobaciones, donde nadie aprueba lo suyo) y se ejecuta exactamente lo propuesto con los permisos del dueño, auditado.",
    "steps": [
      "Petición (chat, MCP o portal)",
      "Guardas: inyección, módulo, límites, capacidad, GRC y ABAC",
      "Elegir herramienta y validar argumentos",
      "Lectura: se responde",
      "Escritura: queda propuesta pendiente",
      "Confirmar o rechazar (persona; MCP por la bandeja)",
      "Ejecutar lo propuesto con los permisos del dueño (auditado)"
    ]
  },
  "integration_connection": {
    "name": "Conexión de una integración",
    "description": "Un administrador conecta Slack, Teams/M365, Jira, Salesforce, Git, webhooks, OAuth, IA, SSO, e-firma o un conector del catálogo: credenciales cifradas en el almacén común (un solo sitio para todas, una rotación de clave y la auditoría de cada cambio; nunca vuelven en claro), prueba, sincronización y eventos firmados; se supervisa, se rota el secreto o se desconecta borrando sus secretos.",
    "steps": [
      "Elegir integración o conector",
      "Credenciales cifradas en el almacén común (y guardia SSRF en las URL)",
      "Guardar la conexión",
      "Probar la conexión",
      "Sincronizar (a mano o según su frecuencia; conflictos por la regla de la instalación) y recibir eventos firmados",
      "Supervisar registros y estado",
      "Rotar el secreto o desconectar (borra sus secretos)"
    ]
  },
  "overtime_request": {
    "name": "Autorización de horas extra",
    "description": "Petición previa o declaración posterior de horas extra, evaluada por políticas y horario, aprobada por el flujo o el responsable (nunca el propio trabajador ni quien la pidió por él), compensada en la bolsa de horas o pagada y liquidada.",
    "steps": [
      "Pedir o declarar horas",
      "Evaluar políticas y horario",
      "Pendiente de aprobación",
      "Aprobar (puede recortar horas) o rechazar; nunca el propio",
      "Compensar en bolsa o pagar",
      "Liquidar con referencia de pago (con segregación)",
      "Regularizar excesos imputados"
    ]
  },
  "internal_chargeback": {
    "name": "Cargo interno entre unidades",
    "description": "Cargo de showback, chargeback o intercompañía de una unidad interna por periodo (horas, catálogo y costes compartidos): se emite, pasa por aprobación si supera el presupuesto anual (nunca quien lo creó o emitió), la intercompañía genera factura y se exporta el asiento.",
    "steps": [
      "Unidad, responsables y presupuesto anual",
      "Generar el cargo del periodo",
      "Emitir",
      "Aprobación si supera el presupuesto (nunca quien lo creó o emitió)",
      "Emitido (la intercompañía genera factura)",
      "Exportar el asiento",
      "Anular si procede"
    ]
  },
  "lessons_learned": {
    "name": "Lecciones aprendidas",
    "description": "Lección capturada desde un cierre (proyecto, ticket, problema, incidente, sprint, PIR) con sus hechos medidos y borrador opcional por IA; pasa a revisión, la valida otra persona (cuatro ojos), se recomienda en trabajos nuevos y se valora su utilidad con acciones de mejora.",
    "steps": [
      "Detectar cierres sin lección",
      "Capturar con los hechos del origen",
      "Editar el borrador",
      "Enviar a revisión",
      "Validar (nunca el autor)",
      "Recomendar en proyectos y tickets nuevos",
      "Valorar utilidad y cerrar acciones de mejora",
      "Archivar"
    ]
  },
  "software_license_compliance": {
    "name": "Cumplimiento de licencias de software",
    "description": "Uso real de cada licencia medido desde fuentes externas, posición de cumplimiento exportable para el fabricante, software no controlado, recuperación de licencias sin uso (con aprobación), ajuste de nivel, conciliación de facturas con contrato y gasto, y decisiones de renovación.",
    "steps": [
      "Fuentes y mapeos de productos",
      "Sincronizar el uso",
      "Posición de cumplimiento (exportable)",
      "Software no controlado: alta o descarte",
      "Recuperar licencias sin uso (aviso y aprobación)",
      "Conciliar factura, contrato y gasto",
      "Decidir la renovación (renovar, reducir o cancelar)"
    ]
  },
  "software_vulnerability_management": {
    "name": "Vulnerabilidades del software",
    "description": "Los avisos de vulnerabilidad (OSV, NVD, GHSA, EPSS, KEV, EOL, escáneres) se correlacionan con el software de la CMDB en hallazgos priorizados con SLA: triaje, remediación por ticket, problema, cambio o tarea, control compensatorio o excepción aprobada por dirección (nunca la propia) e índice de riesgo.",
    "steps": [
      "Importar software, instancias y avisos",
      "Correlacionar: hallazgos con prioridad y SLA",
      "Triaje y responsable",
      "Remediación (ticket, problema, cambio o tarea)",
      "Control compensatorio o excepción (dirección; nunca la propia)",
      "Intentos de explotación e índice de riesgo",
      "Cerrar: mitigado, resuelto o falso positivo"
    ]
  },
  "post_implementation_review": {
    "name": "Revisión posterior a la implantación (PIR)",
    "description": "Revisión común de cambios ITSM y proyectos: se programa sola cuando es obligatoria, se rellena el cuestionario de criterios de éxito, se envía, la aprueba alguien que no esté implicado (segregación), se cierra y sus acciones de mejora pasan a tareas y lecciones.",
    "steps": [
      "Programada (automática o a mano)",
      "Rellenar el cuestionario (en curso)",
      "Enviar (resultado y criterios contestados)",
      "Aprobar o devolver (nunca un implicado)",
      "Cerrar (o descartar las opcionales)",
      "Acciones de mejora: tareas y lecciones"
    ]
  },
  "workflow_common_core": {
    "name": "Núcleo común de los flujos",
    "description": "Todos los motores de flujo (BPMN, aprobaciones, reglas y flujos de automatización, diseñador del Service Desk y demanda) comparten un reloj que despierta cada minuto lo que vence, un lenguaje de condiciones con traza, la segregación de funciones y el quórum al decidir, un catálogo de acciones y un registro de ejecuciones con su duración. Los flujos de automatización y el diseñador del Service Desk se traducen al guardar a un proceso BPMN y se ejecutan en el motor BPMN común; su motor viejo se retira cuando no le queda nada en curso.",
    "steps": [
      "Latido del reloj común (cada minuto)",
      "Despertar lo vencido de cada motor (plazo de reloj o laborable)",
      "Evaluar condiciones con el lenguaje común (con traza)",
      "Decidir el paso: segregación de funciones y quórum comunes",
      "Ejecutar la acción del catálogo común (automatización y diseñador, en el motor BPMN)",
      "Registrar la ejecución con su duración"
    ]
  },
  "portal_user_access": {
    "name": "Acceso de un usuario del portal (invitación)",
    "description": "El equipo da acceso al portal a una persona del cliente (alta, «Reenviar acceso» o «Establecer contraseña» con envío). Nunca se manda una contraseña por correo: el titular recibe una invitación con un enlace de un solo uso y con caducidad, elige su contraseña con la política de la empresa y se cierran sus sesiones anteriores. Todo queda auditado sin el enlace ni la contraseña.",
    "steps": [
      "Alta, reenvío o contraseña puesta por el equipo",
      "Contraseña aleatoria que nadie conoce (o la puesta a mano, con la política)",
      "Invitación por correo con enlace de un solo uso y caducidad",
      "El titular elige su contraseña con la política de la empresa",
      "Cierre de las sesiones anteriores del portal",
      "Auditoría sin enlace ni contraseña"
    ]
  },
  "sso_federated_access": {
    "name": "Entrada y alta por SSO (Entra ID)",
    "description": "La persona de la empresa entra en la aplicación, o el usuario del portal (cliente o unidad interna) en el portal, con su cuenta de Entra ID u otro proveedor OIDC. Se valida el inquilino, el emisor, la audiencia y la firma; según el ajuste se da de alta sola (rol por grupo; en el portal, cliente o unidad por grupo o dominio) o solo entran las cuentas existentes. La entrada y el alta quedan auditadas; la baja es desactivar la cuenta y al salir se cierra también la sesión del proveedor.",
    "steps": [
      "Configurar el proveedor (inquilino, certificado o secreto, aplicación o portal)",
      "Entrar con la cuenta de la empresa (MFA de Entra si se confía en ella)",
      "Validar inquilino, emisor, audiencia, firma y dominio",
      "Alta automática por grupo o dominio, o solo cuentas existentes",
      "Sesión y entrada auditadas en la cadena",
      "Baja: desactivar la cuenta; al salir se cierra también en el proveedor"
    ]
  },
  "platform_update": {
    "name": "Actualización de la plataforma",
    "description": "La versión es de la instalación y solo la decide el superadministrador de plataforma. Se consultan las versiones publicadas (auditado); se propone una permitida por la política N-1 (nunca se salta una versión mayor) con motivo y, si se exige, referencia del CAB; la aprueba otra persona (quien propone no aprueba). Lo demás es automático: orden firmada, descarga con firma y huella verificadas, copia previa de la base y los ficheros, instalación, migraciones, reinicio y comprobación de salud; si algo falla, vuelve atrás sola. Cada paso queda en la cadena de auditoría de la plataforma.",
    "steps": [
      "Consulta de las versiones publicadas (auditada)",
      "Propuesta de una versión permitida por N-1 con motivo (y CAB si se exige)",
      "Aprobación por otra persona (SoD) o rechazo",
      "Orden firmada, descarga y verificación de firma y huella",
      "Copia previa de la base y los ficheros",
      "Instalación y migraciones (scripts/migrar.py)",
      "Reinicio y comprobación de salud",
      "Completada o vuelta atrás automática; cada paso en la cadena de auditoría"
    ]
  },
  "pentest_automatico": {
    "name": "Pruebas de intrusión automáticas",
    "description": "Antes de cada versión mayor y al menos una vez al año se lanzan OWASP ZAP y nuclei en Docker contra la instalación (con permiso y en una ventana acordada): plantillas propias del producto, escaneo pasivo y escaneo activo de todas las operaciones de la API. El informe con su huella recoge los hallazgos por gravedad; los de media en adelante se abren como acción correctiva y se vuelve a probar hasta que desaparecen.",
    "steps": [
      "Ventana acordada y objetivo autorizado",
      "nuclei con las plantillas del producto (y las oficiales si las hay)",
      "ZAP pasivo sobre la URL y activo sobre el OpenAPI",
      "Informe con recuento por gravedad y huella",
      "Acción correctiva por hallazgo de media en adelante; aceptación con motivo de los de baja",
      "Nueva prueba hasta que no queden hallazgos por encima del umbral"
    ]
  },
  "dr_drill": {
    "name": "Prueba de recuperación ante desastres",
    "description": "Una vez al año como mínimo (y tras cada cambio de infraestructura) se restaura la última copia en un entorno limpio y desechable, sin tocar la base real: se verifican las huellas de la copia, se restauran la base y los ficheros, se comprueba que la revisión, las tablas, los ficheros y la cadena de auditoría cuadran y se miden el RTO y el RPO frente a sus objetivos. El acta con su huella es la evidencia del control de continuidad.",
    "steps": [
      "Elección de la copia más reciente e íntegra (huellas del manifiesto)",
      "Entorno limpio y desechable (base y volúmenes propios)",
      "Restauración de la base y los ficheros",
      "Comprobaciones: revisión, filas, ficheros y cadena de auditoría",
      "RTO y RPO medidos frente a sus objetivos",
      "Acta con huella adjunta como evidencia; si no es apta, acción correctiva"
    ]
  },
  "pam_elevacion": {
    "name": "Elevación temporal de privilegios (JIT)",
    "description": "Nadie tiene privilegios de más de forma permanente. Una persona pide capacidades concretas que su rol no le da, con motivo y minutos; otra persona con permiso de aprobar la aprueba o la rechaza (quien pide no aprueba). La ventana caduca sola y cada lectura o cambio hecho con la elevación queda en la cadena de auditoría con su código.",
    "steps": [
      "Petición con capacidades, motivo y minutos",
      "Aviso a quien puede aprobar",
      "Aprobación por otra persona (SoD) o rechazo",
      "Ventana activa: cada uso queda en la cadena de auditoría",
      "Fin: caducidad automática, terminada por quien la pidió o revocada"
    ]
  },
  "information_classification": {
    "name": "Clasificación de la información y prototipos",
    "description": "La empresa define sus niveles sobre los cuatro de D6 (público, interno, confidencial, restringido), con nombre, color, si se exportan y si son de prototipo. Proyectos, tickets y documentos llevan su nivel con marca visible; las exportaciones dejan fuera lo que pasa del máximo y la IA externa no recibe lo que pasa del tope; cada lectura de lo marcado como prototipo queda registrada.",
    "steps": [
      "Catálogo de niveles de la empresa sobre D6",
      "Nivel en el proyecto, el ticket o el documento",
      "Marca visible en pantalla y en las exportaciones",
      "Exportación: fuera lo que pasa del máximo",
      "IA externa: por encima del tope, solo IA local",
      "Prototipo: cada lectura registrada en la auditoría"
    ]
  },
  "encryption_key_rotation": {
    "name": "Claves de cifrado y rotación (KMS)",
    "description": "La empresa da de alta su clave de datos envuelta por su KMS (local, AWS, Azure o Google Cloud). Rotar crea una versión nueva y deja la anterior retirada (sigue descifrando lo suyo); después se recifran los secretos, se comprueba cada versión con su KMS y se emite un informe firmado que el auditor verifica sin acceso al sistema.",
    "steps": [
      "Alta de la clave con su KMS",
      "Rotación: versión nueva y la anterior retirada",
      "Recifrado de los secretos con la activa",
      "Comprobación de cada versión con su KMS",
      "Informe firmado para el auditor"
    ]
  },
  "period_close": {
    "name": "Cierre de periodos",
    "description": "Un responsable cierra un mes por ámbito (imputaciones, gastos, facturas, ingresos). Desde ese momento nada de ese mes se crea, cambia ni borra, venga de donde venga (solo el cobro de una factura). Para corregir se pide la reapertura con motivo; la aprueba otra persona (quien la pide no aprueba) y todo queda en la cadena de auditoría.",
    "steps": [
      "Cierre del mes por ámbito",
      "Bloqueo: nada se crea, cambia ni borra en el periodo",
      "Petición de reapertura con motivo",
      "Aprobación por otra persona (SoD) o rechazo",
      "Reapertura con rastro y nuevo cierre"
    ]
  },
  "cmdb_zones_conduits": {
    "name": "Zonas y conductos (IEC 62443-3-2)",
    "description": "La red se divide en zonas con su nivel de seguridad objetivo por requisito fundamental (SL-T) y el alcanzado (SL-A); cada elemento de la CMDB pertenece a una zona y los conductos unen zonas con sus protocolos y su cifrado. La brecha entre objetivo y alcanzado guía las medidas y es la evidencia para IEC 62443.",
    "steps": [
      "Zonas con SL objetivo por requisito fundamental",
      "Elementos de la CMDB asignados a su zona",
      "Conductos entre zonas con protocolos y cifrado",
      "SL alcanzado y brecha por zona y conducto",
      "Revisión y evidencia para IEC 62443-3-2"
    ]
  },
  "fde_deployment_onboarding": {
    "name": "Alta de un despliegue en cliente",
    "description": "Gestión asigna el FDE a la cuenta. El FDE da de alta el despliegue (entorno, alojamiento, versión y URL sin secretos); las credenciales solo como referencia al PAM, nunca el secreto. Enlaza las integraciones del hub y el runbook (markdown o artículo de KB). Cada cambio de versión queda en la cadena de auditoría o sale de los despliegues de Git, y el estado (activo, degradado, caído o retirado) se sigue desde «Mis cuentas».",
    "steps": [
      "Asignación del FDE a la cuenta (gestión)",
      "Alta del despliegue: entorno, alojamiento, versión y URL sin secretos",
      "Credenciales solo como referencia al PAM",
      "Integraciones del hub y runbook enlazados",
      "Cada cambio de versión en la cadena o desde Git",
      "Seguimiento del estado desde «Mis cuentas»"
    ]
  },
  "fde_value_tracking": {
    "name": "Seguimiento del valor entregado",
    "description": "El FDE compromete con el cliente un resultado medible (indicador, partida, objetivo y fecha) con un responsable del cliente y su evidencia. Registra mediciones periódicas (manual, BI o integración); la herramienta calcula el progreso, el % de objetivos cumplidos, los días hasta el primer valor y el ROI frente al coste del proyecto. Lo que el FDE publica llega al portal del cliente, y la salud de la cuenta se fotografía cada mes y avisa al líder y a su responsable si pasa a rojo.",
    "steps": [
      "Resultado comprometido: indicador, partida, objetivo y fecha",
      "Responsable del cliente y evidencia enlazada",
      "Mediciones periódicas (manual, BI o integración)",
      "Progreso, % cumplidos y ROI frente al coste",
      "Publicación en el portal del cliente si el FDE lo decide",
      "Foto mensual de la salud y alerta si pasa a rojo"
    ]
  },
  "fde_data_onboarding": {
    "name": "Incorporación de los datos del cliente",
    "description": "Cada fuente de datos del cliente se da de alta con su responsable del cliente y avanza por fases en orden: acceso pedido, acceso concedido, conectada, calidad revisada (con resultado y notas), mapeo hecho y validada por el cliente, que la firma un contacto suyo. Cada fase deja fecha y quién en la cadena de auditoría; el avance por fuente y por cliente se ve en «Mis cuentas».",
    "steps": [
      "Alta de la fuente con su responsable del cliente",
      "Acceso pedido y concedido",
      "Fuente conectada",
      "Calidad revisada con resultado y notas",
      "Mapeo hecho",
      "Validada: firma del contacto del cliente"
    ]
  },
  "fde_field_to_product": {
    "name": "Del campo al producto",
    "description": "El FDE registra lo que el cliente necesita como petición de campo (la misma petición del portal, con origen campo) en un proyecto del cliente. Gestión agrupa las peticiones equivalentes en una necesidad, cuyo peso sale de la urgencia, el número de clientes y sus ingresos. La decisión es aceptarla (enlazando una épica existente o creando una), descartarla o darla por entregada. Lo hecho solo para un cliente se marca en tareas y PR para medir la deuda de fork.",
    "steps": [
      "Petición de campo del FDE en un proyecto del cliente",
      "Agrupación en una necesidad (gestión)",
      "Peso: urgencia, clientes e ingresos",
      "Decisión: aceptada con épica, descartada o entregada",
      "Parches solo para un cliente marcados como deuda de fork"
    ]
  },
  "fde_client_stay": {
    "name": "Estancias en cliente",
    "description": "El FDE (o gestión) registra cada estancia en un cliente con fechas, modalidad (in situ o remoto) y lugar; no puede solaparse con otra de la misma persona. El calendario común muestra dónde está cada FDE, por cliente y por persona. La ficha reúne los gastos del viaje (por el código de la estancia) y las ausencias de esos días. La estancia es dato personal: tiene retención y bloqueo legal.",
    "steps": [
      "Registro: persona, cliente, fechas, modalidad y lugar",
      "Sin solape con otra estancia de la misma persona",
      "Calendario común: dónde está cada FDE",
      "Gastos del viaje enlazados por el código de la estancia",
      "Ausencias de esos días a la vista",
      "Retención y bloqueo legal de la estancia"
    ]
  },
  "portal_client_approval": {
    "name": "Aprobación por el cliente con firma",
    "description": "El equipo pide al cliente que apruebe un presupuesto, un cambio de alcance, un hito, un acta o un pase a producción. La solicitud entra en el motor de aprobaciones común con un paso cuyo aprobador es el cliente (aprobador externo): le llega a su bandeja del portal y a su campana. Un usuario del portal con permiso de aprobar entregables aprueba o rechaza firmando con su nombre, su cargo y la aceptación expresa; la firma guarda la huella del contenido, la fecha y la IP. La decisión cierra la solicitud del motor y avisa a quien la pidió. Todo queda en la cadena de auditoría.",
    "steps": [
      "Petición del equipo: tipo, proyecto, importe y fecha límite",
      "Paso del cliente en el motor de aprobaciones común",
      "Aviso en la bandeja y la campana del portal",
      "Firma: nombre, cargo, aceptación y huella del contenido",
      "Aprobada o rechazada (con motivo) en el motor",
      "Aviso a quien la pidió y rastro en la auditoría"
    ]
  },
  "portal_online_payment": {
    "name": "Pago online de una factura",
    "description": "El cliente con permiso de presupuesto ve sus facturas con su estado de cobro (pendiente, vencida con sus días o pagada), las descarga en PDF y ve la previsión de lo que se facturará. Si la empresa configura una pasarela (Stripe o, fuera de producción, el doble de pruebas), puede pagar online: se crea un pago del portal en curso y se le lleva a la pasarela. La confirmación llega por el webhook de la pasarela (o, con el doble, al volver), marca la factura como pagada y cierra el pago. Nunca se guardan datos de tarjeta.",
    "steps": [
      "Facturas con su estado de cobro y PDF",
      "Previsión de facturación por hitos",
      "Pagar: pago del portal en curso y pasarela configurada",
      "Confirmación por el webhook de la pasarela",
      "Factura pagada y pago completado",
      "Sin datos de tarjeta en la plataforma"
    ]
  },
  "portal_executive_report": {
    "name": "Informe ejecutivo mensual",
    "description": "Cada mes, el día configurado, se prepara en borrador el informe del mes anterior de cada cuenta: valor conseguido (lo que el FDE publica), servicio (incidencias y SLA) y avance del proyecto. El texto lo redacta la IA elegida en el catálogo (o una plantilla si no hay IA). El FDE lo revisa, lo corrige y lo publica: el cliente lo ve en su portal y, a la hora configurada, se envía por correo a los destinatarios que el cliente eligió, con un enlace firmado al PDF que caduca. Se puede retirar.",
    "steps": [
      "Borrador del mes anterior el día configurado",
      "Cifras: valor publicado, servicio y proyecto",
      "Texto con la IA del catálogo o plantilla",
      "Revisión y corrección del FDE",
      "Publicación en el portal",
      "Correo a los destinatarios con enlace firmado que caduca"
    ]
  },
  "portal_request_voting": {
    "name": "Votación de peticiones del cliente",
    "description": "Los usuarios del portal ven las peticiones de los proyectos de su empresa y votan (una vez por persona y petición; pueden quitar el voto). Los votos suben el peso de la necesidad de producto del FDE que agrupa esas peticiones (peso por voto configurable). Cuando la petición se entrega, quien la votó recibe un aviso. Los votos se borran pasado el plazo de retención tras cerrarse la petición, salvo bloqueo legal.",
    "steps": [
      "Peticiones de los proyectos de la empresa",
      "Voto (o quitarlo), uno por persona y petición",
      "Peso de la necesidad de producto del FDE",
      "Aviso a quien votó cuando se entrega",
      "Retención y bloqueo legal de los votos"
    ]
  },
  "portal_security_alert": {
    "name": "Alerta de seguridad a los clientes",
    "description": "El equipo redacta la alerta (o entra como borrador desde la fuente CVE/NVD o del CERT), la traduce a los idiomas del portal y la envía a revisión. Un aprobador distinto de quien la redactó la aprueba o rechaza en el motor común (SoD). Publicada, llega a los destinatarios elegidos (todos, clientes, afectados por la CMDB o por despliegues, papel o persona) como banner, campana, push y por sus integraciones; cada usuario marca «leída» y «medida aplicada». El equipo sigue los acuses, reenvía a quien no la leyó y la alerta caduca o se retira; los acuses se borran al vencer su retención, salvo bloqueo legal.",
    "steps": [
      "Redacción o borrador automático (CVE/CERT)",
      "Traducción a los idiomas del portal",
      "Envío a revisión",
      "Aprobación o rechazo por otra persona (SoD)",
      "Publicación: banner, campana, push e integraciones",
      "Acuses «leída» y «medida aplicada»",
      "Seguimiento, reenvío y caducidad o retirada",
      "Retención y bloqueo legal de los acuses"
    ]
  },
  "portal_training_assignment": {
    "name": "Formación del portal: publicar y asignar",
    "description": "El equipo de formación crea el contenido (curso, documento, presentación, vídeo, enlace, cuestionario o ruta) con sus ficheros en el almacén y otra persona lo aprueba (SoD) antes de publicarlo. Se asigna a todos, a un cliente, a un papel o a una persona, recomendado u obligatorio con plazo, a mano o con reglas (alta de usuario, alerta, despliegue). El usuario lo hace en «Mi formación» con el visor; el cuestionario aprobado emite el certificado. Hay recordatorios antes del plazo, aviso al responsable de formación del cliente por lo vencido, informe por cliente en CSV/PDF y retención con bloqueo legal.",
    "steps": [
      "Contenido y ficheros en el almacén",
      "Aprobación por otra persona (SoD) y publicación",
      "Asignación en 4 niveles o por reglas",
      "Avance en el visor y cuestionario",
      "Certificado y renovación al caducar",
      "Recordatorios, informe por cliente y retención"
    ]
  },
  "portal_self_service": {
    "name": "Autoservicio del cliente",
    "description": "Un usuario del portal pide el alta o la baja de un usuario (con su SSO), un servicio del catálogo con precio y plazo, horas, una bolsa de horas o formación. Si su empresa tiene administradores y el pedido lo exige, otro administrador del cliente lo aprueba (quien pide no aprueba). La petición llega al equipo, que la pone en curso y la resuelve: el alta crea la cuenta con su papel y su formación de bienvenida; la baja la archiva. El solicitante recibe cada cambio en la campana y las integraciones de su empresa.",
    "steps": [
      "Petición en el portal",
      "Aprobación interna del cliente (otro administrador)",
      "Recepción por el equipo",
      "En curso",
      "Hecha (aplica alta o baja) o rechazada con nota",
      "Aviso al solicitante e integraciones"
    ]
  },
  "local_storage_migration": {
    "name": "Migración del almacén local a S3",
    "description": "Sin S3 los ficheros van al respaldo local con límite por tipo y cuota total; Configuración › Almacenamiento avisa al pasar el porcentaje y, lleno, se rechaza la subida con su código. Se configura S3/MinIO y se ejecuta `setup migrar-almacen-s3`: cada fichero se descifra, se sube con la misma clave, se relee y se compara el SHA-256; se olvidan las URL firmadas locales y solo entonces se borra lo local. Es idempotente y reanudable, deja un informe JSON y una entrada por empresa en la cadena de auditoría.",
    "steps": [
      "Aviso de cuota del almacén local",
      "Configuración de S3/MinIO",
      "Ejecución de setup migrar-almacen-s3 (o simulación)",
      "Copia y verificación SHA-256 releyendo de S3",
      "Referencias al día (URL firmadas)",
      "Borrado local verificado, informe y auditoría"
    ]
  }
}

export default textos
