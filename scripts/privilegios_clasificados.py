"""Lo que `scripts/revision_de_privilegios.py` encuentra y se acepta, cada cosa con su motivo (PENDIENTE 59, 09-12-2026).

Clave: «MÉTODO /ruta» sin el prefijo de versión. Cada motivo se comprobó leyendo el cuerpo del endpoint o su servicio.
Los que empiezan por «DECISIÓN PENDIENTE» son huecos medidos cuyo arreglo cambia quién puede ver o aprobar algo: no se
aplican sin decisión del usuario (CLAUDE.md, docs/DECISIONES.md); al decidirse, se corrige la ruta y sale de aquí.
"""

#: Escrituras con sesión pero sin `requiere_capacidad`: el control es de objeto (lo propio, alcance) o la ruta es anónima con credencial propia.
ESCRITURAS_SIN_CAPACIDAD: dict[str, str] = {
    "DELETE /absences/my/{absence_id}":
        "Ausencia propia: `get_absence_for_user(..., current_user.id)` o la del usuario de la sesión",
    "DELETE /ai/conversations":
        "Conversaciones propias con el asistente (`current_user.id`)",
    "DELETE /ai/conversations/{conv_id}":
        "Conversaciones propias con el asistente (`current_user.id`)",
    "DELETE /auth/mfa/webauthn/credentials/{credential_id}":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "DELETE /auth/sessions/{session_id}":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "DELETE /bi/bookmarks/{bookmark_id}":
        "Marcador de BI propio: el servicio lo busca por empresa y propietario",
    "DELETE /bi/bookmarks/{bookmark_id}/share":
        "Marcador de BI propio: el servicio lo busca por empresa y propietario",
    "DELETE /bookings/api-keys/{key_id}":
        "Clave de API propia: `ApiKey.user_id == user_id` en el servicio",
    "DELETE /collaboration/conversations/{conversation_id}/members/{user_id}":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "DELETE /collaboration/messages/{message_id}":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "DELETE /collaboration/push/unsubscribe":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "DELETE /collaboration/saved/{message_id}":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "DELETE /collaboration/search/saved/{saved_id}":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "DELETE /collaboration/tus/{uid}":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "DELETE /dashboard-widgets/reset":
        "Disposición del panel o aviso propio (`current_user.id`)",
    "DELETE /enterprise/notifications/clear-old":
        "Avisos o menciones propias (`current_user`)",
    "DELETE /epics/comments/{comment_id}":
        "Comentario o filtro guardado propio (el servicio compara con `cu.id`)",
    "DELETE /epics/filters/{filter_id}":
        "Comentario o filtro guardado propio (el servicio compara con `cu.id`)",
    "DELETE /expenses/my/{expense_id}":
        "Gasto propio: el servicio filtra por `current_user.id`",
    "DELETE /imputations/{imputation_id}":
        "Imputación o temporizador propio: `get_imputation_by_id(..., current_user)` y `validate_imputation_edit_allowed`, o la del usuario de la sesión",
    "DELETE /performance/dev-goals/{goal_id}":
        "Plan de desarrollo: `can_edit_plan` (la persona, su responsable directo, RRHH o admin)",
    "DELETE /scim/v2/{org_id}/Users/{user_id}":
        "SCIM: anónima con el token SCIM de la empresa (`_require_scim_token`, contexto de sistema `scim:`); docs/seguridad/rutas_anonimas.md",
    "DELETE /security/me/devices/{device_id}":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "DELETE /training/certifications/{cert_id}":
        "Certificación propia, o RRHH/admin (comprobación mixta de objeto, como decidió la revisión del 23-11-2026)",
    "PATCH /absences/my/{absence_id}":
        "Ausencia propia: `get_absence_for_user(..., current_user.id)` o la del usuario de la sesión",
    "PATCH /auth/mfa/webauthn/credentials/{credential_id}":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "PATCH /bi/bookmarks/{bookmark_id}":
        "Marcador de BI propio: el servicio lo busca por empresa y propietario",
    "PATCH /collaboration/channels/{channel_id}":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "PATCH /collaboration/messages/{message_id}":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "PATCH /collaboration/tus/{uid}":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "PATCH /dashboard/widgets/reorder":
        "Widgets del panel propio en memoria del proceso por id de usuario (no escribe en base)",
    "PATCH /demand/requests/{req_id}/fields":
        "Demanda: expediente propio o visible (`_visible`); el solicitante no ve lo interno",
    "PATCH /epics/comments/{comment_id}":
        "Comentario o filtro guardado propio (el servicio compara con `cu.id`)",
    "PATCH /expenses/my/{expense_id}":
        "Gasto propio: el servicio filtra por `current_user.id`",
    "PATCH /imputations/{imputation_id}":
        "Imputación o temporizador propio: `get_imputation_by_id(..., current_user)` y `validate_imputation_edit_allowed`, o la del usuario de la sesión",
    "PATCH /performance/dev-goals/{goal_id}":
        "Plan de desarrollo: `can_edit_plan` (la persona, su responsable directo, RRHH o admin)",
    "PATCH /performance/dev-plans/{plan_id}":
        "Plan de desarrollo: `can_edit_plan` (la persona, su responsable directo, RRHH o admin)",
    "PATCH /performance/reviews/{review_id}":
        "Evaluación: solo su evaluador (`reviewer_id == cu.id`) y con el ciclo abierto",
    "PATCH /scim/v2/{org_id}/Groups/{group_id}":
        "SCIM: anónima con el token SCIM de la empresa (`_require_scim_token`, contexto de sistema `scim:`); docs/seguridad/rutas_anonimas.md",
    "PATCH /scim/v2/{org_id}/Users/{user_id}":
        "SCIM: anónima con el token SCIM de la empresa (`_require_scim_token`, contexto de sistema `scim:`); docs/seguridad/rutas_anonimas.md",
    "PATCH /sd/tickets/{ticket_id}":
        "Ticket en el alcance de quien edita (`get_scoped_ticket_or_404`)",
    "PATCH /tasks/{task_id}":
        "Tarea visible (`task_query_for_user`) y `_autorizar_edicion_de_tarea`",
    "PATCH /training/certifications/{cert_id}":
        "Certificación propia, o RRHH/admin (comprobación mixta de objeto, como decidió la revisión del 23-11-2026)",
    "PATCH /users/me":
        "Perfil y preferencias propios: solo el usuario de la sesión",
    "PATCH /users/me/preferences":
        "Perfil y preferencias propios: solo el usuario de la sesión",
    "PATCH /users/{user_id}":
        "Ficha de usuario: `_autorizar_edicion` (admin todo; el resto solo su ficha y campos autoeditables) + `ensure_same_org_user_access`",
    "POST /absences/my":
        "Ausencia propia: `get_absence_for_user(..., current_user.id)` o la del usuario de la sesión",
    "POST /absences/preview":
        "Ausencia propia: `get_absence_for_user(..., current_user.id)` o la del usuario de la sesión",
    "POST /absences/{absence_id}/documents":
        "Justificante de una ausencia visible para quien sube (`consultas.visible`)",
    "POST /alm/acts/{act_id}/sign":
        "Autoservicio de licencias y equipos: solo sobre las asignaciones y actas de la propia persona",
    "POST /alm/integracion/mio/actas/{acta_id}/firmar":
        "Autoservicio de licencias y equipos: solo sobre las asignaciones y actas de la propia persona",
    "POST /alm/integracion/mio/asignaciones/{aid}/averia":
        "Autoservicio de licencias y equipos: solo sobre las asignaciones y actas de la propia persona",
    "POST /alm/integracion/mio/asignaciones/{aid}/dejar":
        "Autoservicio de licencias y equipos: solo sobre las asignaciones y actas de la propia persona",
    "POST /alm/integracion/mio/asignaciones/{aid}/devolver":
        "Autoservicio de licencias y equipos: solo sobre las asignaciones y actas de la propia persona",
    "POST /alm/integracion/mio/peticiones":
        "Autoservicio de licencias y equipos: solo sobre las asignaciones y actas de la propia persona",
    "POST /alm/integracion/proyectos/{project_id}/asignaciones/{aid}/liberar":
        "Asignar o liberar en un proyecto: `puede_gestionar(viewer, proyecto)` (PM del proyecto o gestor)",
    "POST /alm/integracion/proyectos/{project_id}/asignar":
        "Asignar o liberar en un proyecto: `puede_gestionar(viewer, proyecto)` (PM del proyecto o gestor)",
    "POST /alm/uso/recuperaciones/{rec_id}/conservar":
        "Conservar una licencia propia en recuperación (el titular) o gestor (`es_gestor`)",
    "POST /approvals/requests":
        "Pedir o cancelar una aprobación propia (el servicio exige ser el solicitante para cancelar)",
    "POST /approvals/requests/{request_id}/cancel":
        "Pedir o cancelar una aprobación propia (el servicio exige ser el solicitante para cancelar)",
    "POST /approvals/requests/{request_id}/decide":
        "Decidir: el motor exige ser el aprobador del paso y aplica «quien pide no aprueba»",
    "POST /auth/change-password":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "POST /auth/logout":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "POST /auth/mfa/disable":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "POST /auth/mfa/setup":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "POST /auth/mfa/verify-setup":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "POST /auth/mfa/webauthn/register/finish":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "POST /auth/mfa/webauthn/register/start":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "POST /auth/saml/{config_id}/logout":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "POST /auth/sessions/revoke-all":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "POST /auth/switch-organization":
        "Autoservicio de la propia cuenta (contraseña, MFA, passkeys, sesiones, dispositivos): solo actúa sobre el usuario de la sesión",
    "POST /bi/bookmarks/{bookmark_id}/share":
        "Marcador de BI propio: el servicio lo busca por empresa y propietario",
    "POST /client-errors":
        "Registro de errores del frontend: solo escribe en el log técnico, sin base ni datos de empresa; rutas_anonimas.md",
    "POST /collaboration/bots/invoke":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/calls/{call_id}/join":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/calls/{call_id}/leave":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/channels":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/conversations/{conversation_id}/read":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/messages":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/messages/{message_id}/reactions":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/notifications/mark-all-read":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/notifications/{notif_id}/read":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/presence/me":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/push/subscribe":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/push/test":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/saved":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/search/saved/{saved_id}/run":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /collaboration/slash":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "POST /dashboard-widgets":
        "Disposición del panel o aviso propio (`current_user.id`)",
    "POST /dashboard/widgets":
        "Widgets del panel propio en memoria del proceso por id de usuario (no escribe en base)",
    "POST /demand/mine":
        "Demanda: expediente propio o visible (`_visible`); el solicitante no ve lo interno",
    "POST /demand/requests/{req_id}/comments":
        "Demanda: expediente propio o visible (`_visible`); el solicitante no ve lo interno",
    "POST /demand/requests/{req_id}/documents":
        "Demanda: expediente propio o visible (`_visible`); el solicitante no ve lo interno",
    "POST /demand/requests/{req_id}/submit":
        "Demanda: expediente propio o visible (`_visible`); el solicitante no ve lo interno",
    "POST /demand/requests/{req_id}/withdraw":
        "Demanda: expediente propio o visible (`_visible`); el solicitante no ve lo interno",
    "POST /developer/token":
        "OAuth del portal de desarrolladores: credencial propia (client_id+secret o el propio token por huella); rutas_anonimas.md",
    "POST /developer/token/revoke":
        "OAuth del portal de desarrolladores: credencial propia (client_id+secret o el propio token por huella); rutas_anonimas.md",
    "POST /enterprise/notifications/read-all":
        "Avisos o menciones propias (`current_user`)",
    "POST /enterprise/notifications/{notif_id}/read":
        "Avisos o menciones propias (`current_user`)",
    "POST /epics/mentions/read-all":
        "Avisos o menciones propias (`current_user`)",
    "POST /expenses/my/{expense_id}/recall":
        "Gasto propio: el servicio filtra por `current_user.id`",
    "POST /expenses/my/{expense_id}/submit":
        "Gasto propio: el servicio filtra por `current_user.id`",
    "POST /imputations":
        "Imputación o temporizador propio: `get_imputation_by_id(..., current_user)` y `validate_imputation_edit_allowed`, o la del usuario de la sesión",
    "POST /imputations/alerts/{alert_id}/dismiss":
        "Imputación o temporizador propio: `get_imputation_by_id(..., current_user)` y `validate_imputation_edit_allowed`, o la del usuario de la sesión",
    "POST /imputations/timer/cancel":
        "Imputación o temporizador propio: `get_imputation_by_id(..., current_user)` y `validate_imputation_edit_allowed`, o la del usuario de la sesión",
    "POST /imputations/timer/pause":
        "Imputación o temporizador propio: `get_imputation_by_id(..., current_user)` y `validate_imputation_edit_allowed`, o la del usuario de la sesión",
    "POST /imputations/timer/resume":
        "Imputación o temporizador propio: `get_imputation_by_id(..., current_user)` y `validate_imputation_edit_allowed`, o la del usuario de la sesión",
    "POST /imputations/timer/start":
        "Imputación o temporizador propio: `get_imputation_by_id(..., current_user)` y `validate_imputation_edit_allowed`, o la del usuario de la sesión",
    "POST /imputations/timer/stop":
        "Imputación o temporizador propio: `get_imputation_by_id(..., current_user)` y `validate_imputation_edit_allowed`, o la del usuario de la sesión",
    "POST /mis-datos-rgpd/solicitudes":
        "Derechos RGPD de la propia persona (art. 15-22)",
    "POST /onboarding/dismiss":
        "Disposición del panel o aviso propio (`current_user.id`)",
    "POST /performance/dev-plans":
        "Plan de desarrollo: `can_edit_plan` (la persona, su responsable directo, RRHH o admin)",
    "POST /performance/dev-plans/{plan_id}/goals":
        "Plan de desarrollo: `can_edit_plan` (la persona, su responsable directo, RRHH o admin)",
    "POST /performance/reviews/{review_id}/submit":
        "Evaluación: solo su evaluador (`reviewer_id == cu.id`) y con el ciclo abierto",
    "POST /portal/auth/logout":
        "Cierre de sesión del portal: revoca el `jti` del propio token del cliente; rutas_anonimas.md",
    "POST /scim/v2/{org_id}/Bulk":
        "SCIM: anónima con el token SCIM de la empresa (`_require_scim_token`, contexto de sistema `scim:`); docs/seguridad/rutas_anonimas.md",
    "POST /scim/v2/{org_id}/Users":
        "SCIM: anónima con el token SCIM de la empresa (`_require_scim_token`, contexto de sistema `scim:`); docs/seguridad/rutas_anonimas.md",
    "POST /sd/kb/{article_id}/deflected":
        "Voto o desvío de un artículo de la KB por su lector (`lector_de_la_kb`: empleado o cliente del portal con acceso al artículo)",
    "POST /sd/kb/{article_id}/helpful":
        "Voto o desvío de un artículo de la KB por su lector (`lector_de_la_kb`: empleado o cliente del portal con acceso al artículo)",
    "POST /skills/users/{user_id}":
        "Competencias propias, o RRHH/admin (comprobación mixta de objeto, como decidió la revisión del 23-11-2026)",
    "POST /tasks/bulk-update":
        "Edición masiva: cada tarea pasa `_puede_modificar_la_tarea` (las demás se saltan como `forbidden`)",
    "POST /tasks/suggest-assignee":
        "Solo sugiere (no guarda nada); ruta obsoleta con sucesora `/semantic/suggest/task`",
    "POST /timesheets/my/{week_start}/submit":
        "Parte semanal propio (`current_user.id`)",
    "POST /translation/messages":
        "Traducir para uno mismo con el proveedor de su empresa; el externo solo mensajes del chat",
    "POST /translation/text":
        "Traducir para uno mismo con el proveedor de su empresa; el externo solo mensajes del chat",
    "PUT /approvals/out-of-office":
        "Ausencia y delegado propios del aprobador",
    "PUT /collaboration/notification-rules":
        "Colaboración: el servicio exige acceso a la conversación o canal (`assert_conversation_access`) o actúa sobre lo propio (mensajes, guardados, avisos, presencia, suscripciones)",
    "PUT /scim/v2/{org_id}/Users/{user_id}":
        "SCIM: anónima con el token SCIM de la empresa (`_require_scim_token`, contexto de sistema `scim:`); docs/seguridad/rutas_anonimas.md",
    "PUT /users/me/notification-preferences":
        "Perfil y preferencias propios: solo el usuario de la sesión",
}

#: Lecturas de tema sensible cuya audiencia incluye al empleado o al subcontratado (o solo piden sesión).
LECTURAS_SENSIBLES_ABIERTAS: dict[str, str] = {
    "GET /abac/attribute-definitions":
        "DECISIÓN PENDIENTE (PENDIENTE 59): definición de las políticas ABAC abierta a toda sesión (sin pantalla); sus escrituras piden `gobierno.administrar`. Recomendado: `gobierno.administrar`",
    "GET /abac/policies":
        "DECISIÓN PENDIENTE (PENDIENTE 59): definición de las políticas ABAC abierta a toda sesión (sin pantalla); sus escrituras piden `gobierno.administrar`. Recomendado: `gobierno.administrar`",
    "GET /abac/policies/{policy_id}":
        "DECISIÓN PENDIENTE (PENDIENTE 59): definición de las políticas ABAC abierta a toda sesión (sin pantalla); sus escrituras piden `gobierno.administrar`. Recomendado: `gobierno.administrar`",
    "GET /abac/users/{user_id}/attributes":
        "Atributos ABAC propios o de cualquiera solo para admin (comprobación mixta en el cuerpo)",
    "GET /alm/cost-centers":
        "Lista de centros de coste (nombres) para elegir al pedir equipos; sin importes",
    "GET /auditorias/autoevaluaciones":
        "Autoevaluaciones y riesgo de auditorías para quien tiene `auditorias.ver` (lectores del módulo)",
    "GET /auditorias/{auditoria_id}/evaluacion-de-riesgo":
        "Autoevaluaciones y riesgo de auditorías para quien tiene `auditorias.ver` (lectores del módulo)",
    "GET /auth/mfa/status":
        "Datos de la propia cuenta (MFA, passkeys, sesiones, dispositivos) o ticket de WebSocket propio",
    "GET /auth/mfa/webauthn/credentials":
        "Datos de la propia cuenta (MFA, passkeys, sesiones, dispositivos) o ticket de WebSocket propio",
    "GET /auth/sessions/active":
        "Datos de la propia cuenta (MFA, passkeys, sesiones, dispositivos) o ticket de WebSocket propio",
    "GET /bi/platform/governance/field-sensitivity":
        "Metadatos del catálogo de datos (linaje, clasificación de campos), sin datos; sus escrituras piden `bi.administrar`",
    "GET /bi/platform/governance/field-sensitivity/summary":
        "Metadatos del catálogo de datos (linaje, clasificación de campos), sin datos; sus escrituras piden `bi.administrar`",
    "GET /bi/platform/governance/lineage":
        "Metadatos del catálogo de datos (linaje, clasificación de campos), sin datos; sus escrituras piden `bi.administrar`",
    "GET /bookings/api-keys":
        "Claves de API propias (filtradas por el usuario de la sesión)",
    "GET /collaboration/integrations/security/rotation-status":
        "Fechas de la última rotación de secretos de integración, sin secretos (aviso de vencimiento)",
    "GET /internal-portal/units/{cid}/cost":
        "Coste de su propia unidad para el cliente interno (`interno.portal`, el servicio acota a sus unidades)",
    "GET /mis-datos-rgpd/solicitudes":
        "Solicitudes RGPD y copia de la propia persona",
    "GET /mis-datos-rgpd/solicitudes/{solicitud_id}/copia":
        "Solicitudes RGPD y copia de la propia persona",
    "GET /performance/campaigns/{campaign_id}/dashboard":
        "Evaluaciones: control de objeto en el cuerpo (`_can_view_review`, `_can_view_campaign`, `_can_view_subject`, `can_view_plan`, lo propio); la lista de ciclos solo da nombre y recuentos",
    "GET /performance/cycles":
        "Evaluaciones: control de objeto en el cuerpo (`_can_view_review`, `_can_view_campaign`, `_can_view_subject`, `can_view_plan`, lo propio); la lista de ciclos solo da nombre y recuentos",
    "GET /performance/cycles/{cycle_id}/campaigns":
        "Evaluaciones: control de objeto en el cuerpo (`_can_view_review`, `_can_view_campaign`, `_can_view_subject`, `can_view_plan`, lo propio); la lista de ciclos solo da nombre y recuentos",
    "GET /performance/cycles/{cycle_id}/formulario":
        "Evaluaciones: control de objeto en el cuerpo (`_can_view_review`, `_can_view_campaign`, `_can_view_subject`, `can_view_plan`, lo propio); la lista de ciclos solo da nombre y recuentos",
    "GET /performance/cycles/{cycle_id}/questions":
        "Evaluaciones: control de objeto en el cuerpo (`_can_view_review`, `_can_view_campaign`, `_can_view_subject`, `can_view_plan`, lo propio); la lista de ciclos solo da nombre y recuentos",
    "GET /performance/cycles/{cycle_id}/reviews":
        "Evaluaciones: control de objeto en el cuerpo (`_can_view_review`, `_can_view_campaign`, `_can_view_subject`, `can_view_plan`, lo propio); la lista de ciclos solo da nombre y recuentos",
    "GET /performance/dev-plans/{plan_id}":
        "Evaluaciones: control de objeto en el cuerpo (`_can_view_review`, `_can_view_campaign`, `_can_view_subject`, `can_view_plan`, lo propio); la lista de ciclos solo da nombre y recuentos",
    "GET /performance/my-reviews":
        "Evaluaciones: control de objeto en el cuerpo (`_can_view_review`, `_can_view_campaign`, `_can_view_subject`, `can_view_plan`, lo propio); la lista de ciclos solo da nombre y recuentos",
    "GET /performance/users/{user_id}/360-history":
        "DECISIÓN PENDIENTE (PENDIENTE 59): el histórico 360 de cualquier persona lo ve cualquier PM o jefe de equipo; el resto del módulo usa `_can_view_subject` (la persona, su responsable, RRHH, admin). Recomendado: `_can_view_subject`",
    "GET /performance/users/{user_id}/dev-plans":
        "Evaluaciones: control de objeto en el cuerpo (`_can_view_review`, `_can_view_campaign`, `_can_view_subject`, `can_view_plan`, lo propio); la lista de ciclos solo da nombre y recuentos",
    "GET /performance/users/{user_id}/history":
        "Evaluaciones: control de objeto en el cuerpo (`_can_view_review`, `_can_view_campaign`, `_can_view_subject`, `can_view_plan`, lo propio); la lista de ciclos solo da nombre y recuentos",
    "GET /profitability/{project_id}/milestones":
        "DECISIÓN PENDIENTE (PENDIENTE 59): hitos de rentabilidad abiertos a toda sesión; las pantallas de rentabilidad piden `finanzas.gestionar`. Recomendado: `finanzas.gestionar`",
    "GET /rate-cards":
        "DECISIÓN PENDIENTE (PENDIENTE 59): tarifas de venta abiertas a toda sesión; la pantalla es de Ajustes con `tarifas.config` (admin, PM) y las escrituras piden `tarifas.gestionar`. Recomendado: `tarifas.gestionar`",
    "GET /rate-cards/effective":
        "DECISIÓN PENDIENTE (PENDIENTE 59): tarifas de venta abiertas a toda sesión; la pantalla es de Ajustes con `tarifas.config` (admin, PM) y las escrituras piden `tarifas.gestionar`. Recomendado: `tarifas.gestionar`",
    "GET /rate-cards/{table_id}":
        "DECISIÓN PENDIENTE (PENDIENTE 59): tarifas de venta abiertas a toda sesión; la pantalla es de Ajustes con `tarifas.config` (admin, PM) y las escrituras piden `tarifas.gestionar`. Recomendado: `tarifas.gestionar`",
    "GET /sd/governance/metrics/catalog":
        "Catálogo fijo de métricas (texto), sin datos de nadie",
    "GET /sd/metrics/agent-performance":
        "DECISIÓN PENDIENTE (PENDIENTE 59): rendimiento por agente (resueltos, CSAT, SLA por persona) para cualquiera del service desk; el widget lo puede añadir cualquiera a su panel. Recomendado: `sd.gestionar`",
    "GET /sd/voice/sessions":
        "DECISIÓN PENDIENTE (PENDIENTE 59): sesiones de llamada (huella del llamante y transcripción) para cualquier sesión; todas sus acciones piden `sd.administrar` y el panel está en Herramientas. Recomendado: `sd.administrar`",
    "GET /sd/voice/sessions/{session_id}":
        "DECISIÓN PENDIENTE (PENDIENTE 59): sesiones de llamada (huella del llamante y transcripción) para cualquier sesión; todas sus acciones piden `sd.administrar` y el panel está en Herramientas. Recomendado: `sd.administrar`",
    "GET /security-observability/soc/detections":
        "DECISIÓN PENDIENTE (PENDIENTE 59): telemetría de seguridad (IP, anomalías de acceso, incidentes) abierta a toda sesión; las escrituras del SOC ya piden `soc.administrar` y no hay pantalla que la lea. Recomendado: `soc.administrar`",
    "GET /security-observability/soc/detections/{detection_id}":
        "DECISIÓN PENDIENTE (PENDIENTE 59): telemetría de seguridad (IP, anomalías de acceso, incidentes) abierta a toda sesión; las escrituras del SOC ya piden `soc.administrar` y no hay pantalla que la lea. Recomendado: `soc.administrar`",
    "GET /security-observability/soc/events":
        "DECISIÓN PENDIENTE (PENDIENTE 59): telemetría de seguridad (IP, anomalías de acceso, incidentes) abierta a toda sesión; las escrituras del SOC ya piden `soc.administrar` y no hay pantalla que la lea. Recomendado: `soc.administrar`",
    "GET /security-observability/soc/incidents":
        "DECISIÓN PENDIENTE (PENDIENTE 59): telemetría de seguridad (IP, anomalías de acceso, incidentes) abierta a toda sesión; las escrituras del SOC ya piden `soc.administrar` y no hay pantalla que la lea. Recomendado: `soc.administrar`",
    "GET /security-observability/soc/incidents/{incident_id}":
        "DECISIÓN PENDIENTE (PENDIENTE 59): telemetría de seguridad (IP, anomalías de acceso, incidentes) abierta a toda sesión; las escrituras del SOC ya piden `soc.administrar` y no hay pantalla que la lea. Recomendado: `soc.administrar`",
    "GET /security-observability/soc/login-anomalies":
        "DECISIÓN PENDIENTE (PENDIENTE 59): telemetría de seguridad (IP, anomalías de acceso, incidentes) abierta a toda sesión; las escrituras del SOC ya piden `soc.administrar` y no hay pantalla que la lea. Recomendado: `soc.administrar`",
    "GET /security-observability/soc/metrics/attack-indicators":
        "DECISIÓN PENDIENTE (PENDIENTE 59): telemetría de seguridad (IP, anomalías de acceso, incidentes) abierta a toda sesión; las escrituras del SOC ya piden `soc.administrar` y no hay pantalla que la lea. Recomendado: `soc.administrar`",
    "GET /security-observability/soc/metrics/auth-heatmap":
        "DECISIÓN PENDIENTE (PENDIENTE 59): telemetría de seguridad (IP, anomalías de acceso, incidentes) abierta a toda sesión; las escrituras del SOC ya piden `soc.administrar` y no hay pantalla que la lea. Recomendado: `soc.administrar`",
    "GET /security-observability/soc/metrics/mttd-mttr":
        "DECISIÓN PENDIENTE (PENDIENTE 59): telemetría de seguridad (IP, anomalías de acceso, incidentes) abierta a toda sesión; las escrituras del SOC ya piden `soc.administrar` y no hay pantalla que la lea. Recomendado: `soc.administrar`",
    "GET /security-observability/soc/metrics/timeline":
        "DECISIÓN PENDIENTE (PENDIENTE 59): telemetría de seguridad (IP, anomalías de acceso, incidentes) abierta a toda sesión; las escrituras del SOC ya piden `soc.administrar` y no hay pantalla que la lea. Recomendado: `soc.administrar`",
    "GET /security-observability/soc/metrics/top-ips":
        "DECISIÓN PENDIENTE (PENDIENTE 59): telemetría de seguridad (IP, anomalías de acceso, incidentes) abierta a toda sesión; las escrituras del SOC ya piden `soc.administrar` y no hay pantalla que la lea. Recomendado: `soc.administrar`",
    "GET /security-observability/soc/overview":
        "DECISIÓN PENDIENTE (PENDIENTE 59): telemetría de seguridad (IP, anomalías de acceso, incidentes) abierta a toda sesión; las escrituras del SOC ya piden `soc.administrar` y no hay pantalla que la lea. Recomendado: `soc.administrar`",
    "GET /security/me/devices":
        "Datos de la propia cuenta (MFA, passkeys, sesiones, dispositivos) o ticket de WebSocket propio",
    "GET /supplier-portal/autoevaluaciones":
        "Autoevaluaciones del propio proveedor en su portal",
    "GET /supplier-portal/autoevaluaciones/{auditoria_id}":
        "Autoevaluaciones del propio proveedor en su portal",
    "GET /supplier-portal/autoevaluaciones/{auditoria_id}/evidencias/{evidencia_id}":
        "Autoevaluaciones del propio proveedor en su portal",
    "GET /supplier-portal/autoevaluaciones/{auditoria_id}/imagenes/{document_id}":
        "Autoevaluaciones del propio proveedor en su portal",
    "GET /ws/token":
        "Datos de la propia cuenta (MFA, passkeys, sesiones, dispositivos) o ticket de WebSocket propio",
}

#: Decisiones sin la regla «quien pide no aprueba» en el código que alcanzan.
APROBACIONES_SIN_SOD: dict[str, str] = {
    "POST /ai-planning/estimate/{task_id}/accept":
        "Aceptar o validar una propuesta de la IA: no hay solicitante humano",
    "POST /ai-planning/triage/{ticket_id}/accept":
        "Aceptar o validar una propuesta de la IA: no hay solicitante humano",
    "POST /alm/integracion/mio/actas/{acta_id}/firmar":
        "Firma de la propia persona (acta de entrega, participante de la auditoría): no aprueba lo de otro",
    "POST /alm/integracion/propuestas/{pid}/confirmar":
        "Decisión sobre una propuesta que genera el sistema (ajuste, recuperación, descubrimiento): no hay solicitante humano",
    "POST /alm/invoices/{fid}/accept":
        "DECISIÓN PENDIENTE (PENDIENTE 59): aceptar la discrepancia de una factura de proveedor la puede hacer quien la registró (pago sin cuatro ojos). Recomendado: `exigir_que_no_sea_suyo` con quien registró la factura",
    "POST /alm/uso/ajuste/decidir":
        "Decisión sobre una propuesta que genera el sistema (ajuste, recuperación, descubrimiento): no hay solicitante humano",
    "POST /alm/uso/recuperaciones/{rec_id}/decidir":
        "Decisión sobre una propuesta que genera el sistema (ajuste, recuperación, descubrimiento): no hay solicitante humano",
    "POST /auditorias/{auditoria_id}/firmas":
        "Firma de la propia persona (acta de entrega, participante de la auditoría): no aprueba lo de otro",
    "POST /certificaciones/catalogo/correspondencias/{correspondencia_id}/revisada":
        "Revisar una correspondencia del catálogo de controles (sembrada o sugerida): no hay solicitante",
    "POST /cmdb/software/baselines/{baseline_id}/approve":
        "DECISIÓN PENDIENTE (PENDIENTE 59): quien crea la línea base (`created_by`) la puede aprobar; las excepciones ya lo impiden. Recomendado: `exigir_que_no_sea_suyo` con `created_by`",
    "POST /cmdb/software/instances/{instance_id}/approve-baseline":
        "DECISIÓN PENDIENTE (PENDIENTE 59): quien crea la línea base (`created_by`) la puede aprobar; las excepciones ya lo impiden. Recomendado: `exigir_que_no_sea_suyo` con `created_by`",
    "POST /deliverables/{project_id}/{del_id}/accept":
        "DECISIÓN PENDIENTE (PENDIENTE 59): el entregable no guarda quién lo entregó; el responsable que lo entrega puede aceptarlo. Recomendado: guardar `delivered_by` y aplicar la regla",
    "POST /deliverables/{project_id}/{del_id}/reject":
        "DECISIÓN PENDIENTE (PENDIENTE 59): el entregable no guarda quién lo entregó; el responsable que lo entrega puede aceptarlo. Recomendado: guardar `delivered_by` y aplicar la regla",
    "POST /gdpr/requests/{request_id}/reject":
        "DECISIÓN PENDIENTE (PENDIENTE 59): un administrador puede rechazar su propia solicitud RGPD (`subject_user_id`). Recomendado: que la tramite otra persona",
    "POST /portal/autoevaluaciones/{auditoria_id}/firmas":
        "Decide el cliente o el proveedor (tercero) sobre lo que le presenta la empresa: quien pide no es quien decide",
    "POST /portal/collaboration/calls/{call_id}/accept":
        "Decide el cliente o el proveedor (tercero) sobre lo que le presenta la empresa: quien pide no es quien decide",
    "POST /portal/conversations/team/{conversation_id}/messages/{message_id}/review":
        "Decide el cliente o el proveedor (tercero) sobre lo que le presenta la empresa: quien pide no es quien decide",
    "POST /portal/conversations/{conversation_id}/calls/{call_id}/accept":
        "Decide el cliente o el proveedor (tercero) sobre lo que le presenta la empresa: quien pide no es quien decide",
    "POST /portal/documents/{doc_id}/sign":
        "Decide el cliente o el proveedor (tercero) sobre lo que le presenta la empresa: quien pide no es quien decide",
    "POST /portal/feature-requests/{fr_id}/decide":
        "Decide el cliente o el proveedor (tercero) sobre lo que le presenta la empresa: quien pide no es quien decide",
    "POST /portal/invoices/{invoice_id}/approve":
        "Decide el cliente o el proveedor (tercero) sobre lo que le presenta la empresa: quien pide no es quien decide",
    "POST /sd/channels/livechat/{conv_id}/calls/{call_id}/accept":
        "Decide el cliente o el proveedor (tercero) sobre lo que le presenta la empresa: quien pide no es quien decide",
    "POST /sd/cmdb/discovery/providers/{provider_id}/approve-baseline":
        "Decisión sobre una propuesta que genera el sistema (ajuste, recuperación, descubrimiento): no hay solicitante humano",
    "POST /sd/portal-assistant/actions/{action_id}/confirm":
        "Decide el cliente o el proveedor (tercero) sobre lo que le presenta la empresa: quien pide no es quien decide",
    "POST /sd/problems/{problem_id}/approve-rca":
        "DECISIÓN PENDIENTE (PENDIENTE 59): el responsable del problema (`owner_user_id`) aprueba su propio análisis de causa. Recomendado: `exigir_que_no_sea_suyo` con `owner_user_id`",
    "POST /sd/tickets/{ticket_id}/auto-resolution/validate":
        "Aceptar o validar una propuesta de la IA: no hay solicitante humano",
    "POST /supplier-portal/autoevaluaciones/{auditoria_id}/firmas":
        "Decide el cliente o el proveedor (tercero) sobre lo que le presenta la empresa: quien pide no es quien decide",
    "POST /suppliers/reports/{rid}/review":
        "Revisión o aprobación interna de lo que envía el proveedor (el solicitante es el proveedor, nunca la persona interna)",
    "POST /suppliers/statements/{stid}/approve":
        "Revisión o aprobación interna de lo que envía el proveedor (el solicitante es el proveedor, nunca la persona interna)",
    "POST /suppliers/work-packages/{wid}/reject":
        "Revisión o aprobación interna de lo que envía el proveedor (el solicitante es el proveedor, nunca la persona interna)",
}
