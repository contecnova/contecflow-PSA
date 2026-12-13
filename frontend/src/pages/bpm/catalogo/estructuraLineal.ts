// Procesos del catálogo que son una cadena lineal de pasos (los que el backend
// siembra con `PROCESS_CATALOGUE` en app/services/bpmn_process_service.py y que
// no tienen diagrama propio en ./estructura.ts). Aquí solo va lo que NO depende
// del idioma; los textos (nombre, descripción y pasos) están en
// ./textosLineales/{es,en,zh}.ts y se cargan por idioma con import().
//
// El diagrama es el que genera el backend: el primer paso es el evento de inicio,
// el último el de fin y los de en medio, tareas.
import type { EstructuraLineal } from './tipos'

export const ESTRUCTURA_LINEAL: readonly EstructuraLineal[] = [
  { id: 'ticket_assignment_ml', category: 'servicedesk', pasos: 5 },
  { id: 'auto_resolution', category: 'servicedesk', pasos: 5 },
  { id: 'alert_correlation', category: 'servicedesk', pasos: 5 },
  { id: 'voice_agent_ivr', category: 'servicedesk', pasos: 5 },
  { id: 'multichannel_intake', category: 'servicedesk', pasos: 6 },
  { id: 'portal_conversation', category: 'servicedesk', pasos: 10 },  // PENDIENTE 51: + grabación en el servidor
  { id: 'escalation_routing', category: 'servicedesk', pasos: 5 },
  { id: 'sla_monitoring', category: 'servicedesk', pasos: 5 },
  { id: 'oncall_scheduling', category: 'servicedesk', pasos: 5 },
  { id: 'cab_review', category: 'servicedesk', pasos: 5 },
  { id: 'change_impact_analysis', category: 'servicedesk', pasos: 5 },
  { id: 'change_rollout', category: 'servicedesk', pasos: 6 },
  { id: 'rca_wizard', category: 'servicedesk', pasos: 5 },
  { id: 'kedb_lookup', category: 'servicedesk', pasos: 5 },
  { id: 'kb_authoring', category: 'servicedesk', pasos: 6 },
  { id: 'smart_catalog', category: 'servicedesk', pasos: 5 },
  { id: 'project_lifecycle', category: 'proyectos', pasos: 6 },
  { id: 'task_workflow', category: 'proyectos', pasos: 6 },
  { id: 'project_phase', category: 'proyectos', pasos: 6 },
  { id: 'task_auto_assignment', category: 'proyectos', pasos: 5 },
  { id: 'multi_level_approval', category: 'admin', pasos: 5 },
  { id: 'invoice_workflow', category: 'finanzas', pasos: 5 },
  { id: 'churn_prediction', category: 'crm', pasos: 5 },
  { id: 'anomaly_detection', category: 'admin', pasos: 7 },
  { id: 'revenue_forecast', category: 'finanzas', pasos: 5 },
  { id: 'incident_predictions', category: 'servicedesk', pasos: 5 },
  { id: 'semantic_feedback', category: 'servicedesk', pasos: 5 },
  { id: 'project_overrun_ml', category: 'proyectos', pasos: 5 },
  { id: 'resource_forecast', category: 'rrhh', pasos: 5 },
  { id: 'training_plan', category: 'rrhh', pasos: 5 },
  { id: 'onboarding', category: 'rrhh', pasos: 5 },
  { id: 'governance_compliance', category: 'admin', pasos: 5 },
  { id: 'esign_workflow', category: 'admin', pasos: 5 },
  { id: 'uat_acceptance', category: 'proyectos', pasos: 5 },
  { id: 'workflow_blueprint', category: 'servicedesk', pasos: 5 },
  { id: 'automation_workflow', category: 'admin', pasos: 5 },
  { id: 'data_import', category: 'admin', pasos: 5 },
  { id: 'jira_sync', category: 'admin', pasos: 5 },
  { id: 'etl_pipeline', category: 'admin', pasos: 5 },
  { id: 'data_governance_review', category: 'admin', pasos: 5 },
  { id: 'cert_program', category: 'admin', pasos: 9 },
  { id: 'cert_audit_capa', category: 'admin', pasos: 8 },
  { id: 'nis2_incident', category: 'admin', pasos: 7 },
  { id: 'product_release', category: 'admin', pasos: 7 },  // 29-11-2026: proceso de versión (Certificaciones §5)
  { id: 'bot_identity_link', category: 'admin', pasos: 6 },  // 29-11-2026: vínculo con el bot de Teams (multitenant §6.2)
  { id: 'superadmin_company_access', category: 'admin', pasos: 7 },  // 30-11-2026: superadmin con empresa elegida (multitenant §5.1)
  { id: 'metric_certification', category: 'admin', pasos: 7 },  // 30-11-2026: motor analítico F6 (D9)
  { id: 'analytics_question_review', category: 'admin', pasos: 5 },  // 30-11-2026: motor analítico F6
  { id: 'document_periodic_review', category: 'admin', pasos: 6 },  // 30-11-2026: gestor documental F1 (docs/DOCUMENTOS.md §7)
  { id: 'document_retention_disposition', category: 'admin', pasos: 7 },  // 30-11-2026: gestor documental F1 (docs/DOCUMENTOS.md §7)
  { id: 'audit_execution', category: 'admin', pasos: 8 },  // 30-11-2026: auditorías F0 (docs/AUDITORIAS.md §8)
  { id: 'audit_nonconformity_capa', category: 'admin', pasos: 8 },  // 30-11-2026: auditorías F0 (docs/AUDITORIAS.md §8)
  { id: 'audit_template_publication', category: 'admin', pasos: 7 },  // 30-11-2026: auditorías F1 (docs/AUDITORIAS.md §10.5)
  { id: 'audit_program', category: 'admin', pasos: 8 },  // 30-11-2026: auditorías F3 (docs/AUDITORIAS.md §12)
  { id: 'layered_process_audit', category: 'admin', pasos: 7 },  // 30-11-2026: auditorías F3 (docs/AUDITORIAS.md §12)
  { id: 'lpa_escalation', category: 'admin', pasos: 7 },  // 30-11-2026: auditorías F3 (docs/AUDITORIAS.md §12)
  { id: 'external_audit', category: 'admin', pasos: 7 },  // 30-11-2026: auditorías F5 (docs/AUDITORIAS.md §14)
  { id: 'supplier_audit', category: 'admin', pasos: 7 },  // 30-11-2026: auditorías F5 (docs/AUDITORIAS.md §14)
  { id: 'audit_ai_assist', category: 'admin', pasos: 7 },  // 30-11-2026: auditorías F7, IA como propuesta (docs/AUDITORIAS.md §16.4)
  { id: 'form_ai_answers', category: 'admin', pasos: 7 },  // 09-12-2026: PENDIENTE 49, la IA propone respuestas en PIR y auditorías
  { id: 'document_media_transcription', category: 'admin', pasos: 7 },  // 30-11-2026: gestor documental F5 (docs/DOCUMENTOS.md §27.2)
  { id: 'document_image_analysis', category: 'admin', pasos: 8 },  // 09-12-2026: PENDIENTE 50, visión y datos personales al indexar (docs/DOCUMENTOS.md §29)
  { id: 'storage_destination_change', category: 'admin', pasos: 8 },  // 09-12-2026: PENDIENTE 52, S3 por empresa (docs/ALMACENAMIENTO.md)
  { id: 'portal_knowledge_question', category: 'admin', pasos: 7 },  // 30-11-2026: gestor documental F5 (docs/DOCUMENTOS.md §27.1)
  { id: 'access_review_campaign', category: 'admin', pasos: 7 },  // 30-11-2026: inventario GRC/BPM
  { id: 'security_change_request', category: 'admin', pasos: 6 },  // 30-11-2026: inventario GRC/BPM
  { id: 'legal_hold_ediscovery', category: 'admin', pasos: 6 },  // 30-11-2026: inventario GRC/BPM
  { id: 'ai_governance', category: 'admin', pasos: 7 },  // 30-11-2026: inventario GRC/BPM
  { id: 'ai_assistant_action', category: 'admin', pasos: 7 },  // 30-11-2026: inventario GRC/BPM
  { id: 'integration_connection', category: 'admin', pasos: 7 },  // 30-11-2026: inventario GRC/BPM
  { id: 'overtime_request', category: 'rrhh', pasos: 7 },  // 30-11-2026: inventario GRC/BPM
  { id: 'internal_chargeback', category: 'finanzas', pasos: 7 },  // 30-11-2026: inventario GRC/BPM
  { id: 'lessons_learned', category: 'proyectos', pasos: 8 },  // 30-11-2026: inventario GRC/BPM
  { id: 'software_license_compliance', category: 'admin', pasos: 7 },  // 30-11-2026: inventario GRC/BPM
  { id: 'software_vulnerability_management', category: 'servicedesk', pasos: 7 },  // 30-11-2026: inventario GRC/BPM
  { id: 'post_implementation_review', category: 'servicedesk', pasos: 6 },  // 30-11-2026: inventario GRC/BPM
  { id: 'workflow_common_core', category: 'admin', pasos: 6 },  // 30-11-2026: D-01, núcleo común de los flujos (FLUJOS_EN_BPM paso 2)
  { id: 'portal_user_access', category: 'admin', pasos: 6 },  // 06-12-2026: PENDIENTE 22, invitación al portal sin contraseña por correo
  { id: 'sso_federated_access', category: 'admin', pasos: 6 },  // 09-12-2026: PENDIENTE 63 [M4], entrada y alta por SSO (Entra ID)
  { id: 'platform_update', category: 'admin', pasos: 8 },  // 09-12-2026: PENDIENTE 53, actualización de la plataforma (N-1, SoD, vuelta atrás)
  { id: 'pam_elevacion', category: 'admin', pasos: 5 },  // 09-12-2026: PENDIENTE 54
  { id: 'information_classification', category: 'admin', pasos: 6 },  // 09-12-2026: PENDIENTE 54
  { id: 'encryption_key_rotation', category: 'admin', pasos: 5 },  // 09-12-2026: PENDIENTE 54
  { id: 'period_close', category: 'finanzas', pasos: 5 },  // 09-12-2026: PENDIENTE 54
  { id: 'cmdb_zones_conduits', category: 'servicedesk', pasos: 5 },  // 09-12-2026: PENDIENTE 54
  { id: 'dr_drill', category: 'admin', pasos: 6 },  // 09-12-2026: PENDIENTE 54, prueba de recuperación
  { id: 'pentest_automatico', category: 'admin', pasos: 6 },  // 09-12-2026: PENDIENTE 54, intrusión automática
  { id: 'fde_deployment_onboarding', category: 'proyectos', pasos: 6 },  // 13-12-2026: PENDIENTE 75, FDE
  { id: 'fde_value_tracking', category: 'proyectos', pasos: 6 },  // 13-12-2026: PENDIENTE 75, FDE
  { id: 'fde_data_onboarding', category: 'proyectos', pasos: 6 },  // 13-12-2026: PENDIENTE 75, FDE
  { id: 'fde_field_to_product', category: 'proyectos', pasos: 5 },  // 13-12-2026: PENDIENTE 75, FDE
  { id: 'fde_client_stay', category: 'proyectos', pasos: 6 },  // 13-12-2026: PENDIENTE 75, FDE
  { id: 'portal_client_approval', category: 'proyectos', pasos: 6 },  // 13-12-2026: PENDIENTE 76, portal de valor
  { id: 'portal_online_payment', category: 'proyectos', pasos: 6 },  // 13-12-2026: PENDIENTE 76, portal de valor
  { id: 'portal_executive_report', category: 'proyectos', pasos: 6 },  // 13-12-2026: PENDIENTE 76, portal de valor
  { id: 'portal_request_voting', category: 'proyectos', pasos: 5 },  // 13-12-2026: PENDIENTE 76, portal de valor
  { id: 'portal_security_alert', category: 'proyectos', pasos: 8 },  // 13-12-2026: PENDIENTE 76, centro de alertas
  { id: 'portal_training_assignment', category: 'proyectos', pasos: 6 },  // 13-12-2026: PENDIENTE 76, formación del portal
  { id: 'portal_self_service', category: 'proyectos', pasos: 6 },  // 13-12-2026: PENDIENTE 76, autoservicio
  { id: 'local_storage_migration', category: 'admin', pasos: 6 },  // 13-12-2026: PENDIENTE 76, almacén local → S3
]
