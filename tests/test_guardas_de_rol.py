"""Toda ruta que escribe lleva guarda de rol, o una exención con motivo escrito.

Auditoría 2026-09. Al cerrar las 24 rutas `DELETE` de §3.trigies salió que el
problema era mucho más ancho: el detector de ABAC sólo miraba rutas que llaman
a `enforce_abac`, y eso es casi todo `DELETE`. Contando **todas** las rutas de
escritura —`POST`, `PUT`, `PATCH`, `DELETE`— aparecieron **563 sin ningún
control de rol**, frente a 603 que sí lo tenían: casi la mitad de la capa de
escritura de la API no comprobaba quién eras más allá de estar autenticado.

`TenantSession` seguía impidiendo el acceso entre organizaciones. Lo que
faltaba era quién, **dentro** de la misma empresa, puede hacer cada cosa.

## Por qué esto es un test y no una nota en un documento

Porque el número vuelve solo. Cada endpoint nuevo nace sin guarda si nadie la
exige, y un `POST` sin control funciona perfectamente: no falla, no avisa, y
sólo se nota el día que alguien hace algo que no debía.

## Qué cuenta como exención

Ponerle guarda a las 563 habría sido la chapuza que este test existe para
evitar. Hay cuatro motivos por los que una ruta puede no llevarla, y los cuatro
se comprueban, no se suponen:

- **Otra superficie de autenticación.** El portal de cliente
  (`get_current_client`), las API key y los webhooks de proveedor no tienen
  usuario interno: un cliente no tiene rol de empleado y Twilio no tiene rol.
  Exigirles `require_internal_user` sería romperlos, no protegerlos.
- **Sin sujeto autenticado**: login, recuperación de contraseña, callbacks de
  SSO, formularios públicos. Por definición se llaman antes de tener usuario.
- **Acotada al propio usuario**, detectado con `_acota_por_propiedad`, el mismo
  comprobador ya validado de `test_abac_coverage`.
- **Revisada a mano** (`EXENTAS_REVISADAS`): el control existe pero vive dentro
  del endpoint, donde ningún detector lo ve. Cada una lleva su motivo.

## Las 32 pruebas que corrigieron la primera pasada

La primera aplicación puso 372 guardas y dejó **32 tests en rojo**. Todos
señalaban lo mismo: rutas de autoservicio restringidas de más. Y lo decían con
sus propios nombres —`test_un_empleado_puede_editar_sus_propios_datos_de_perfil`,
`test_user_can_create_own_plan`—, que es la intención escrita del producto.
Ahí el test tiene razón y la guarda no. De ahí salió `EXENTAS_REVISADAS`.
"""
from __future__ import annotations

import inspect
import re

from tests.test_abac_coverage import _acota_por_propiedad, _api_routes, _source

ESCRITURA = {"POST", "PUT", "PATCH", "DELETE"}

# `require_worker` (externos como internos, 16-11-2026) es guarda de rol: deja
# fuera a quien no tiene rol de trabajo. `test_guardas_deniegan` no la sondea
# porque ningún rol de usuario queda fuera de ella.
# `requiere_capacidad("x")` (19-11-2026) es guarda de rol leída de la matriz de
# permisos (`app/core/capacidades.py`): cuenta igual que las `require_*`.
GUARDA = re.compile(
    r"require_(admin_or_pm|admin_or_hr|any_manager|internal_user|worker|superadmin|admin)\b"
    r"|\brequiere_capacidad\(\s*[\"'][\w.]+[\"']\s*\)")
#: `requiere_capacidad(CONSTANTE)` (cierre 01-12-2026, 3r): la capacidad en una
#: constante del módulo (`VER = "documentos.ver"`). Cuenta como guarda sólo si el
#: nombre resuelve, en los globales del módulo del endpoint, a una capacidad del
#: catálogo: un nombre que no resuelve no es una guarda que se pueda comprobar.
GUARDA_CONSTANTE = re.compile(r"\brequiere_capacidad\(\s*([A-Za-z_]\w*)\s*\)")


def capacidad_de_constante(nombre: str, *funciones) -> str | None:
    """La capacidad a la que apunta `nombre` en el módulo de alguna de `funciones`."""
    from app.core.capacidades import CAPACIDADES
    for fn in funciones:
        valor = getattr(fn, "__globals__", {}).get(nombre)
        if isinstance(valor, str) and valor in CAPACIDADES:
            return valor
    return None


#: `Depends(_LECTOR)` con `_LECTOR = requiere_capacidad("documentos.ver")` en el módulo (10-12-2026, PENDIENTE 62):
#: la guarda ya construida y guardada en una constante. Cuenta sólo si el nombre resuelve, en los globales del
#: módulo, a una instancia de `RequiereCapacidad` (la misma que devuelve `requiere_capacidad`).
GUARDA_EN_DEPENDS = re.compile(r"\bDepends\(\s*([A-Za-z_]\w*)\s*\)")


def _es_guarda_construida(nombre: str, *funciones) -> bool:
    from app.core.deps import RequiereCapacidad
    return any(isinstance(getattr(fn, "__globals__", {}).get(nombre), RequiereCapacidad) for fn in funciones)


def tiene_guarda(fuente: str, *funciones) -> bool:
    """¿Lleva la firma una guarda de rol, en literal, por constante del módulo o ya construida en una constante?"""
    if GUARDA.search(fuente):
        return True
    if any(capacidad_de_constante(n, *funciones) for n in GUARDA_CONSTANTE.findall(fuente)):
        return True
    return any(_es_guarda_construida(n, *funciones) for n in GUARDA_EN_DEPENDS.findall(fuente))


PORTAL = re.compile(r"get_current_client|get_current_portal_user|portal_user")
APIKEY = re.compile(r"require_api_key|require_scim_token|verify_api_key|x_api_key")
USUARIO = re.compile(r"get_current_user|get_current_active_user")


#: Rutas sin guarda de rol, decididas a mano, con el motivo de cada una.
#:
#: No son un hueco: son sitios donde el control existe y vive **dentro** del
#: endpoint —«¿eres tú el aprobador designado?», «¿es tu propio perfil?»—, que
#: es justo lo que un barrido no puede ver.
EXENTAS_REVISADAS = {
    # (2026-11: `POST /auth/mfa/setup` y `verify-setup` salen de aqui: ahora tocan
    # los codigos de respaldo de `current_user.id` y el detector las ve acotadas.)
    "PUT /api/v1/approvals/out-of-office": "fijar la propia ausencia y su delegado (solo toca al usuario de la sesion; el delegado ha de ser de su empresa y activo)",
    # Perfil propio. `PATCH /users/{user_id}` se queda fuera a propósito: el
    # endpoint YA distingue perfil propio de ficha ajena y rechaza los campos
    # reservados, y eso lo prueban los cuatro tests de
    # `test_user_update_authorization`. Una guarda de rol encima romperia que
    # un empleado edite sus propios datos.
    "PATCH /api/v1/users/me": "editar el perfil propio",
    # 21-12-2026 (PENDIENTE 99): importar desde Excel imputaciones PROPIAS, como `POST /imputations` (solo sesión):
    # cada fila pasa por `crear_imputacion_validada` con el usuario de la sesión (nadie imputa en nombre de otro).
    "POST /api/v1/imputations/import/preview": "vista previa (no guarda) de la importación de imputaciones propias",
    "POST /api/v1/imputations/import/confirm": "importar imputaciones propias (cada fila por el alta común, como POST /imputations)",
    # 23-11-2026 (SAML SLO): cierra la sesión propia como `POST /auth/logout` (llama a
    # esa misma función con `current_user`) y devuelve la URL de SLO de su IdP.
    "POST /api/v1/auth/saml/{config_id}/logout": "cerrar la sesión propia (la de current_user) y obtener la URL de SLO del IdP",
    "PUT /api/v1/users/me/notification-preferences": "elegir los propios avisos (solo toca las preferencias del usuario de la sesion)",
    # 10-12-2026 (PENDIENTE 62, tras fusionar PENDIENTE 55 [A2] y el autoservicio RGPD del 04-12-2026).
    "POST /api/v1/users/me/confirmar-correo": (
        "confirmar el cambio del correo propio: exige el token del enlace enviado al buzón nuevo y la sesión de la "
        "misma persona (cambio_de_correo.confirmar con current_user); cierra sus demás sesiones"),
    "POST /api/v1/mis-datos-rgpd/solicitudes": (
        "derecho RGPD sobre uno mismo: el sujeto sale de la sesión, nunca del cuerpo (rgpd_autoservicio.pedir con "
        "current_user); una abierta por tipo, 5/min; la tramita el administrador"),
    "PATCH /api/v1/users/{user_id}": (
        "el endpoint ya distingue perfil propio de ficha ajena; lo prueban los "
        "cuatro tests de test_user_update_authorization"),
    # Cosas de uno mismo en la interfaz.
    "POST /api/v1/dashboard/widgets": "los widgets del propio panel",
    "PATCH /api/v1/dashboard/widgets/reorder": "reordenar los widgets propios",
    "POST /api/v1/epics/mentions/read-all": "marcar por leídas las menciones propias",
    # Aprobaciones: presenta cualquiera, decide el designado. El endpoint
    # comprueba que lo eres; una guarda de rol dejaría fuera al aprobador que
    # no sea admin, que es el caso normal.
    "POST /api/v1/approvals/requests": "cualquiera presenta algo a aprobación",
    "POST /api/v1/approvals/requests/{request_id}/decide": (
        "decide el aprobador designado, y el endpoint comprueba que lo eres"),
    "POST /api/v1/approvals/requests/{request_id}/cancel": (
        "cancela quien la presentó, y el endpoint lo comprueba"),
    # Ausencias (tarea #25, rev. 167): la ausencia se crea SIEMPRE para el usuario
    # de la sesión (`solicitudes.construir` pone `user_id=usuario.id`; no hay
    # campo para pedirla por otro). Antes el endpoint comparaba `current_user.id`
    # en su cuerpo y el detector lo veía; ahora lo hace el servicio.
    "POST /api/v1/absences/my": "pedir la ausencia propia (el servicio la crea para current_user)",
    # Evaluación y desarrollo propios.
    "PATCH /api/v1/performance/reviews/{review_id}": "rellenar la evaluación propia",
    "POST /api/v1/performance/reviews/{review_id}/submit": "enviar la evaluación propia",
    "POST /api/v1/performance/dev-plans": "el plan de desarrollo propio",
    "PATCH /api/v1/performance/dev-plans/{plan_id}": "el plan de desarrollo propio",
    "POST /api/v1/performance/dev-plans/{plan_id}/goals": "los objetivos del plan propio",
    "PATCH /api/v1/performance/dev-goals/{goal_id}": "los objetivos del plan propio",
    "DELETE /api/v1/performance/dev-goals/{goal_id}": "los objetivos del plan propio",
    # Licencias y hardware (16-11-2026, 1b80248f). «Mis equipos y licencias» es
    # de toda persona con sesión (también subcontratas): una guarda de rol la
    # dejaría sin su propio equipo. El control es de PROPIEDAD y vive en el
    # servicio, con columnas que el detector no conoce (`holder_user_id`,
    # `signer_user_id`).
    "POST /api/v1/alm/acts/{act_id}/sign": (
        "firma solo la persona del acta: alm_actas.firmar compara signer_user_id con el usuario (403)"),
    "POST /api/v1/alm/integracion/mio/actas/{acta_id}/firmar": (
        "firma solo la persona del acta (alm_actas.firmar, signer_user_id; 403)"),
    "POST /api/v1/alm/integracion/mio/asignaciones/{aid}/averia": (
        "solo sobre una asignación propia activa: autoservicio._mia exige holder_user_id == user.id (404)"),
    "POST /api/v1/alm/integracion/mio/asignaciones/{aid}/dejar": (
        "solo sobre una asignación propia activa: autoservicio._mia exige holder_user_id == user.id (404)"),
    "POST /api/v1/alm/integracion/mio/asignaciones/{aid}/devolver": (
        "solo sobre una asignación propia activa: autoservicio._mia exige holder_user_id == user.id (404)"),
    "POST /api/v1/alm/integracion/mio/peticiones": (
        "cualquiera pide para sí; pedir para otro exige ser su responsable, admin o RRHH "
        "(catalogo.pedir, 403), y el proyecto ha de ser visible"),
    "POST /api/v1/alm/integracion/proyectos/{project_id}/asignar": (
        "decide el PM del proyecto o admin (proyecto.puede_gestionar, 403), sobre un proyecto visible"),
    "POST /api/v1/alm/integracion/proyectos/{project_id}/asignaciones/{aid}/liberar": (
        "decide el PM del proyecto o admin (proyecto.puede_gestionar, 403), sobre un proyecto visible"),
    "POST /api/v1/alm/uso/recuperaciones/{rec_id}/conservar": (
        "«la sigo necesitando»: la persona titular (r.user_id) o un gestor; si no, 404 (recuperacion.conservar)"),
    # Traducción en tiempo real (16-11-2026, e2a94c61): traducir un texto suelto
    # del editor o del chat interno. No escribe datos de negocio, solo la cache
    # de la empresa de quien pide; el gasto lo frena el tope diario de IA.
    "POST /api/v1/translation/text": (
        "traducir un texto propio: solo escribe la cache de traducción de la empresa del usuario; tope de gasto de IA"),
    # Flujo de demanda (22-11-2026, docs/FLUJO_DE_DEMANDA.md §4). Lo usa toda persona
    # con sesión (empleado, cliente interno, proveedor) para SUS solicitudes: una
    # guarda de rol dejaría fuera al proveedor. El control es de objeto: `_visible`
    # da 404 si no eres el solicitante ni tienes `demanda.ver`, y el servicio exige
    # ser el solicitante (403 `dem_solo_solicitante`) o el responsable del paso.
    "POST /api/v1/demand/mine": (
        "alta de la solicitud propia: el solicitante es siempre el usuario de la sesión (se descarta requester_user_id)"),
    "PATCH /api/v1/demand/requests/{req_id}/fields": (
        "editar la ficha: expediente visible (_visible, 404) y campo editable por su papel (expediente.editar, 403)"),
    "POST /api/v1/demand/requests/{req_id}/submit": (
        "enviar: solo el solicitante o quien la creó / gestiona (expediente.enviar, 403 dem_solo_solicitante)"),
    "POST /api/v1/demand/requests/{req_id}/withdraw": (
        "retirar: solo el solicitante (expediente.retirar, 403 dem_solo_solicitante)"),
    "POST /api/v1/demand/requests/{req_id}/comments": (
        "comentar un expediente visible (_visible, 404); el solicitante no puede comentar en interno"),
    "POST /api/v1/demand/requests/{req_id}/documents": (
        "adjuntar a un expediente visible (_visible, 404); el solicitante no puede subir documentos internos"),
}

#: Exenciones detectadas automáticamente, por motivo y en su número medido.
#:
#: Trinquete de dos direcciones, como los demás de este repositorio: si sube,
#: alguien ha dejado de poner una guarda; si baja, una exención dejó de hacer
#: falta y la foto se quedó vieja. Las dos cosas hay que mirarlas.
EXENCIONES_ESPERADAS = {
    # 92 desde 2026-11-03: POST y DELETE /reports/templates pasan a admin o PM,
    # como su pantalla (el generador de informes).
    # 93 desde 2026-11-04: PATCH /auth/mfa/webauthn/credentials/{id} (renombrar
    # una passkey propia).
    # 93 desde 2026-11-09: fuera PATCH/DELETE /sd/tickets/{id}/internal-comments (las
    # notas internas viven en los comentarios del ticket) y POST /capacity/plans
    # pasa a exigir gestor.
    # 94 desde 2026-11-16: +1 POST /translation/messages (e2a94c61), mensajes
    # guardados en el idioma de quien mira, acotados a `current_user.id`.
    # 93 desde 2026-11-20: POST /ai/chat sale de aquí (la conversación ya se acotaba a
    # `current_user.id` en `prepare_chat`) y gana `require_internal_user` en la firma.
    # 94 desde 2026-11-23: +1 DELETE /security/me/devices/{device_id} (olvidar un
    # dispositivo de confianza propio: `mfa.revocar_dispositivo(db, current_user.id, ...)`).
    # 95 medido el 2026-11-23 (prueba global): la de arriba no se veía acotada (el
    # servicio no recibía `current_user.id` desde la ruta) y el 94 se había puesto sin
    # medir; ahora la ruta pasa `current_user.id` a `mfa.revocar_dispositivo`.
    # 81 desde el 10-12-2026 (PENDIENTE 62, MEDIDO con _clasificar): -14 rutas de escritura de /documents (PENDIENTE
    # 2–33) que pasaron de `get_current_user` acotado a `Depends(_LECTOR)` con `_LECTOR = requiere_capacidad(
    # "documentos.ver")`; el detector ya reconoce la guarda construida en una constante (GUARDA_EN_DEPENDS) y
    # cuentan como guardadas.
    "acotada al propio usuario": 81,  # antes 95; +1 medido, tarea #25 (rev. 167): rutas nuevas de /absences que `_acota_por_propiedad` ve acotadas al usuario (vista previa y adjuntar documento; POST /absences/my va en EXENTAS_REVISADAS); 2026-11 un solo TOTP: -4 rutas /mfa/* (setup, verify, validate, disable) retiradas, +2 /auth/mfa/setup y verify-setup (antes en EXENTAS_REVISADAS);  # +1 2026-11: cambio de empresa en la sesión; +2: reservar y liberar un documento (decide el permiso del documento, como el resto de /documents); +1 auditoria 2026-11 #22: change-password (antes en EXENTAS_REVISADAS) revoca las sesiones de `current_user.id` y el detector ya la ve acotada
    "superficie: API key": 6,  # 2026-11: fuera POST /bookings/api-keys/verify (oraculo)
    # 20 desde 2026-11-09: fuera la copia de /clients/{cid}/portal-users (POST y
    # PATCH) que no exigía el máximo de usuarios del portal.
    # 21 desde 2026-11-16: +1 POST /portal/collaboration/notifications/{id}/read
    # (campana del portal), acotada al cliente que llama (404 si es de otro).
    # 28 desde 2026-11-22 (+7, medido con _clasificar): flujo de demanda en el portal
    # (docs/FLUJO_DE_DEMANDA.md): POST /portal/demand/requests y, sobre una solicitud
    # propia, PATCH, /comments, /decide, /documents, /submit y /withdraw, con la sesión
    # del cliente del portal y acotadas a su cliente (404 si es de otro).
    # 43 desde 2026-11-24 (+15, medido con _clasificar e identificadas con el diff de rutas frente a
    # HEAD): chat del portal completo con la sesión del cliente (docs/portal/CHAT_DEL_PORTAL.md):
    # en /portal/conversations/{id}/ adjuntos, editar y borrar el propio mensaje, reacción, llamar
    # (siempre 403 `portal_llamada_solo_operador`), aceptar, rechazar y colgar (8); y en
    # /portal/collaboration/ adjuntos, editar y borrar el propio mensaje, llamar (siempre 403),
    # aceptar, rechazar y colgar (7). Todas acotadas al cliente participante (404/403 si no lo es).
    "superficie: portal de cliente": 83,  # 18-12-2026 (PENDIENTE 91, asistente único del portal; CONTADO LEYENDO EL CÓDIGO, sin ejecutar: medir en la prueba final): -3 de /portal/valor (POST /asistente, /asistente/{accion_id}/confirmar y /cancelar), -2 de /portal (POST /ai-chat y /ai-chat/messages/{message_id}/feedback) y +4 de /portal/asistente con `Depends(get_current_client)` (POST /portal/asistente, /acciones/{accion_id}/confirmar y /cancelar, /mensajes/{mensaje_id}/valoracion); antes 84; 13-12-2026 (PENDIENTE 76, bloques 5-7, MEDIDO con _clasificar): +19 de /portal/servicio con `Depends(get_current_client)` y la empresa cliente de la sesión (POST /primer-acceso, /push, /push/baja, /alertas/{codigo}/acuse, /formacion/{codigo}/avance y /cuestionario, /usuarios/papel, /peticiones, /peticiones/{codigo}/decision y /cancelar, /agenda/reservas, /agenda/reservas/{clave}/cancelar, /agenda/acciones, /documentacion/{doc}/comentarios, /integraciones y /integraciones/{clave}/probar, /claves-api; DELETE /integraciones/{clave} y /claves-api/{clave}); antes 65; 13-12-2026 (PENDIENTE 76, MEDIDO con _clasificar): +9 de /portal/valor con la sesión del cliente del portal y su empresa cliente: POST y DELETE /informes/destinatarios, POST /aprobaciones/{codigo}/decision, POST /facturas/pagar, POST /pagos/{codigo}/confirmar, POST /asistente, POST /asistente/{accion_id}/confirmar y /cancelar y POST /votaciones/{codigo}/voto; antes 56; 10-12-2026 (PENDIENTE 62, MEDIDO con _clasificar): +2 POST /portal/autoevaluaciones/{auditoria_id}/sin-conexion/copias y …/copias/{copia_id}/ficheros (PENDIENTE 37, sesión del cliente del portal y su empresa cliente) y +1 POST /portal/mis-datos-rgpd/solicitudes (autoservicio RGPD del contacto, el sujeto sale de la sesión); antes 53; 01-12-2026: MEDIDO en la prueba general (53); los recuentos de debajo desde 28 se pusieron leyendo ficheros, sin ejecutar (las 6 de autoevaluaciones están en la lista medida); 30-11-2026 (Auditorías F5, docs/AUDITORIAS.md §14): +6 de /portal/autoevaluaciones/{auditoria_id}/ (empezar, respuestas, evidencias, quitar evidencia, firmas, enviar) con la sesión del cliente del portal y acotadas a su empresa cliente (404 si no); contadas leyendo el fichero, sin ejecutar; antes 43; antes 28 (+1: valorar una respuesta del chat del portal, 2026-11)
    # 38 desde 2026-11-02: POST /sd/events/{source} autentica el token de la
    # organizacion y POST /sd/kb/{id}/deflected exige `lector_de_la_kb`
    # (cliente del portal o usuario); el clasificador no reconoce ninguno.
    # 42 desde 2026-11-09: POST /git/webhooks/{github|gitlab}/{slug}, firmados con
    # el secreto de cada empresa.
    # 52 desde 2026-11-16 (+8, medido con git blame de cada ruta, todas de 1b80248f):
    # chat en vivo del portal (POST /sd/channels/livechat, .../{id}/messages y
    # .../{id}/agent) y asistente del portal (POST /sd/portal-assistant/intent,
    # .../actions/{id}/confirm y .../cancel), con la sesion del cliente del portal
    # (`get_current_portal_client`, que el clasificador no reconoce, como las
    # demas de /sd/tickets/client); y los webhooks firmados de Slack (POST
    # /sd/channels/slack/interactions) y WhatsApp (POST /sd/channels/whatsapp/webhook).
    # 53 desde 2026-11-17 (+1, medido con _clasificar): POST /sd/channels/slack/events
    # (Events API de Slack, rev. 179). Sin sesion: `canal_slack.leer_evento` exige la
    # firma `X-Slack-Signature` (HMAC-SHA256 con el signing secret de la empresa del
    # `team_id`, marca de tiempo de 5 min como mucho) y responde 403 si no cuadra o si
    # el workspace no es de una sola empresa; `url_verification` vale con cualquier
    # signing secret conocido. El evento se procesa en la empresa del workspace.
    # 56 desde 2026-11-20 (+3, medido con _clasificar): avisos del asistente de reuniones,
    # POST /webhooks/meetings/{recall|teams|zoom}/{org_id}. Sin sesión: `reuniones/webhooks.py`
    # exige la firma de cada proveedor (Svix de Recall, clientState de Graph, HMAC de Zoom)
    # con el secreto de la empresa del {org_id} y responde 403 si falta o no cuadra
    # (test_asistente_de_reuniones::test_webhooks_sin_secreto_o_con_firma_mala_dan_403).
    # 62 desde 2026-11-23 (+6, medido con _clasificar): restablecimiento de contraseña
    # (POST /auth/password/reset/policy y, en el portal, /portal/auth/password/forgot,
    # /policy y /reset: límite por minuto, token de un solo uso y misma respuesta exista
    # o no la cuenta) y SAML (POST /auth/saml/callback, firma de la aserción del IdP, y
    # /auth/saml/canjear, ticket de un solo uso emitido tras validarla).
    "superficie: sin sujeto autenticado": 79,  # 18-12-2026 (PENDIENTE 91; CONTADO LEYENDO EL CÓDIGO, sin ejecutar: medir en la prueba final): -3 POST /sd/portal-assistant/intent, /actions/{action_id}/confirm y /cancel y -1 POST /portal-ai/chat, que iban con `get_current_portal_client` (el clasificador no la reconoce) y se retiran por el asistente único del portal; antes 83; 10-12-2026 (PENDIENTE 62, MEDIDO con _clasificar): +1 POST /portal/auth/sso/{config_id}/callback (PENDIENTE 63 [M4]: state de un solo uso, PKCE, firma JWKS), +2 POST /auditorias/externo/{token}/auditorias/{auditoria_id}/sin-conexion/copias y …/ficheros (PENDIENTE 37, token del auditor externo) y +1 POST /webhooks/livekit-egress/{org_id} (PENDIENTE 51, firma JWT de LiveKit de la empresa); el 97 que dio la primera medida incluía las 14 de /documents con `Depends(_LECTOR)`, que sí tienen guarda; antes 79; 01-12-2026 (cierre, 3r): MEDIDO, 79 = 85 - 6 rutas que SÍ tenían guarda, `requiere_capacidad(CONSTANTE)`, y ahora se reconocen (`tiene_guarda` resuelve la constante con los globales del módulo) y se sondean en test_guardas_deniegan: POST /conocimiento/preguntar, /conocimiento/preguntas/{id}/valorar, /conocimiento/reindexar y /conocimiento/documentos/{id}/reindexar, POST /certificaciones/programas/contecflow y /certificaciones/contecflow/avisos-seguridad; las 8 del auditor externo están en la lista medida; 30-11-2026 (Auditorías F5, docs/AUDITORIAS.md §14): +8 del enlace del auditor externo (/auditorias/externo/{token}/codigo y /codigo/verificar, y en /auditorias/{auditoria_id}/ empezar, respuestas, evidencias, quitar evidencia, firmas y enviar): credencial = token (huella en aud_accesos) y, si se exige, la sesión del código por correo; límite por IP e intentos; contadas leyendo el fichero, sin ejecutar; antes 71; 24-11-2026: +9 rutas del cliente del portal en el chat en vivo (/sd/channels/livechat/{id}/…: adjuntos, editar, borrar, reacciones, aceptar/rechazar/colgar llamada), con la sesión del portal; antes 62; +1 elegir empresa tras la contraseña; +1 decidir desde el correo; +1 webhook de Stripe (firma); +1 POST /client-errors (solo log)
}

#: Rutas de escritura que sí llevan guarda de rol. Sólo puede subir.
# 1356 desde 2026-11-23 (M9): medido con `_clasificar` importando la app. Las guardas por
# rol pasaron a capacidades (`requiere_capacidad`, que GUARDA reconoce): mismas funciones
# guardadas; el salto desde 929 es el trabajo acumulado de las rondas desde 2026-09 que nadie
# había subido aquí, más las rutas nuevas del día (seguridad de cuentas, cambios estándar).
# 1609 desde 2026-12-01 (cierre, 3r): MEDIDO con `_clasificar`, incluidas las 6 de
# `requiere_capacidad(CONSTANTE)` (/conocimiento/* y /certificaciones/…contecflow…).
# 1643 desde el 10-12-2026 (PENDIENTE 62): MEDIDO con `_clasificar`, incluidas las 14 de /documents con la
# guarda construida en una constante (`Depends(_LECTOR)`) y las rutas nuevas de PENDIENTE 54 y 63.
CON_GUARDA_MINIMO = 1643


def _desenvolver(fn):
    """El endpoint real: `slowapi` y compañía lo envuelven en un decorador."""
    visto = set()
    while hasattr(fn, "__wrapped__") and id(fn) not in visto:
        visto.add(id(fn))
        fn = fn.__wrapped__
    return fn


def _clasificar():
    con_guarda = 0
    exentas: dict[str, list[str]] = {}
    revisadas: list[str] = []
    sin_control: list[str] = []
    vistas: set[tuple] = set()

    for _route, path, methods, _dep, endpoint in _api_routes():
        escritoras = methods & ESCRITURA
        if not escritoras:
            continue
        real = _desenvolver(endpoint)

        # `main.py` monta los routers en v1 y en v2, así que cada endpoint sale
        # dos veces con dos paths. Se cuenta la FUNCIÓN, que es lo que se guarda.
        try:
            clave = (inspect.getsourcefile(real) or "?", inspect.getsourcelines(real)[1])
        except OSError:
            clave = (real.__module__, id(real))
        if clave in vistas:
            continue
        vistas.add(clave)

        fuente = _source(endpoint) + _source(real)
        etiqueta = f"{','.join(sorted(escritoras))} {path}"

        if tiene_guarda(fuente, real, endpoint):
            con_guarda += 1
        elif PORTAL.search(fuente):
            exentas.setdefault("superficie: portal de cliente", []).append(etiqueta)
        elif APIKEY.search(fuente):
            exentas.setdefault("superficie: API key", []).append(etiqueta)
        elif not USUARIO.search(fuente):
            exentas.setdefault("superficie: sin sujeto autenticado", []).append(etiqueta)
        elif _acota_por_propiedad(real) or _acota_por_propiedad(endpoint):
            exentas.setdefault("acotada al propio usuario", []).append(etiqueta)
        elif etiqueta in EXENTAS_REVISADAS:
            revisadas.append(etiqueta)
        else:
            sin_control.append(etiqueta)

    return con_guarda, exentas, revisadas, sin_control


def test_ninguna_ruta_de_escritura_se_queda_sin_control():
    """Ni una sola ruta que escribe sin guarda de rol y sin motivo escrito."""
    _con, _ex, _rev, sin_control = _clasificar()
    assert not sin_control, (
        f"{len(sin_control)} rutas que escriben sin guarda de rol y sin motivo de "
        "exención. Pon la guarda que corresponda en la firma del endpoint o, si de "
        "verdad no la necesita, deja escrito por qué en EXENTAS_REVISADAS — con el "
        "motivo, no sólo la ruta.\n  - " + "\n  - ".join(sorted(sin_control))
    )


def test_las_exenciones_revisadas_siguen_existiendo():
    """Una exención escrita para una ruta que ya no existe es ruido.

    Falla también cuando una ruta de `EXENTAS_REVISADAS` ha ganado guarda por
    otro camino: entonces la entrada sobra y hay que quitarla, porque si no la
    lista deja de describir el código y pasa a describir el pasado.
    """
    _con, _ex, revisadas, _sin = _clasificar()
    huerfanas = sorted(set(EXENTAS_REVISADAS) - set(revisadas))
    assert not huerfanas, (
        "Estas entradas de EXENTAS_REVISADAS ya no corresponden a una ruta sin "
        "guarda: o la ruta desapareció, o alguien le puso una guarda y la entrada "
        "sobra. Quítalas.\n  - " + "\n  - ".join(huerfanas)
    )


def test_el_reparto_de_exenciones_no_cambia_en_silencio():
    """El trinquete de las exenciones automáticas, en su número medido."""
    _con, exentas, _rev, _sin = _clasificar()
    medido = {motivo: len(rutas) for motivo, rutas in exentas.items()}

    desvios = [
        f"{motivo}: esperado {EXENCIONES_ESPERADAS.get(motivo, 0)}, medido {medido.get(motivo, 0)}"
        for motivo in sorted(set(medido) | set(EXENCIONES_ESPERADAS))
        if EXENCIONES_ESPERADAS.get(motivo, 0) != medido.get(motivo, 0)
    ]
    assert not desvios, (
        "El reparto de exenciones ha cambiado. Si es una mejora, actualiza "
        "EXENCIONES_ESPERADAS; si no, mira qué ruta ha perdido su guarda:\n  - "
        + "\n  - ".join(desvios)
    )


def test_las_guardas_de_rol_no_retroceden():
    """De 603 rutas guardadas a 929, y a 1356 el 23-11-2026. Sólo puede subir."""
    con_guarda, _ex, _rev, _sin = _clasificar()
    assert con_guarda >= CON_GUARDA_MINIMO, (
        f"Había {CON_GUARDA_MINIMO} rutas de escritura con guarda de rol y ahora "
        f"hay {con_guarda}. Alguien ha quitado una."
    )
