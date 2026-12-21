# Chat del portal (operador ↔ cliente)

24-11-2026. Las conversaciones formales del portal (las «gobernadas»: política GRC por tema, ocultación de datos
sensibles, aprobación previa, SLA de primera respuesta) pasan a tener lo mismo que el chat interno. Migración
`209_chat_del_portal_completo` (padre `208_empresa_obligatoria_y_portal`) y, para la pestaña «Chat» (§9),
`210_chat_del_portal_colaboracion` (padre 209) y, para el chat en vivo de Soporte (§10),
`211_chat_en_vivo_completo` (padre 210). Los tres chats usan la MISMA pantalla que el chat interno (§11).

- Operador: **Clientes → ficha → Portal → Conversaciones** y **Portal de clientes → Solicitudes**
  (`TeamGovernedConversationInbox`, `frontend/src/components/portal/GovernedConversations*.tsx`).
- Cliente: **Portal → Mensajes → Formal** (`ClientGovernedConversationInbox`).
- Backend: `app/api/v1/endpoints/portal_conversations.py` y `app/services/portal_conversation_service/`
  (`adjuntos`, `interaccion`, `llamadas`, `en_vivo`, `ajustes`, `rgpd`).

## 1. Qué hay en cada lado

| Función | Operador | Cliente |
|---|---|---|
| Texto con enlaces (se abren en otra pestaña, `noopener`, URL saneada) | sí | sí |
| Imágenes (miniatura y ampliación) y ficheros (descarga) | sí | sí |
| Emojis en el texto (selector del kit) y reacciones | sí | sí |
| Responder citando un mensaje | sí | sí (solo cita lo que puede ver) |
| Editar y borrar el propio mensaje (plazo por empresa) | sí | sí |
| Ver el historial de ediciones y borrados de un mensaje | sí | no |
| «Escribiendo…» y «Leído» | sí | sí |
| Tiempo real (mensajes, reacciones, leído, llamadas) | sí | sí |
| Notas internas | sí | no (nunca las ve) |
| Aprobar o rechazar mensajes pendientes | sí | no |
| **Iniciar** llamada o videollamada | sí (`clientes.llamar`) | **no** |
| Aceptar, rechazar, colgar | colgar y unirse | aceptar, rechazar y colgar |

Reutilizado del chat interno: la validación de subidas (`app/core/uploads.py`), el antivirus y DLP
(`collaboration.files.escanear`), el almacén de objetos (`collaboration._storage`), la firma de tokens de LiveKit
(`collaboration.livekit`), la conexión a la sala (`livekit-client`, como `CallPage.tsx`), el transporte en vivo
(`service_desk.canales_en_vivo._empujar` sobre los WebSocket `/ws/notifications` y `/ws/portal-notifications`) y,
en el kit, `SelectorDeEmoji` (con `REACCIONES_RAPIDAS`) y `TextoConEnlaces`.

Las conversaciones del **chat anterior** (`legacy:*`) siguen como estaban: texto y notas internas; sin adjuntos,
reacciones, edición ni llamadas (devuelven 422 con código).

## 2. «Solo el operador llama»

Se impone en el servidor, no solo en la interfaz:

1. **No hay vía de servicio** por la que un cliente cree una llamada. `llamadas.iniciar` recibe un usuario del
   equipo y su ruta (`POST /portal/conversations/team/{id}/calls`) exige la capacidad **`clientes.llamar`**
   (dirección, PM, jefes de equipo y RRHH por defecto; un rol personalizado puede quitarla).
2. La ruta del portal **`POST /portal/conversations/{id}/calls` existe a propósito y siempre responde 403
   `portal_llamada_solo_operador`**, y el intento queda en la auditoría (`call_start_denied`).
3. El cliente solo **acepta** (si suena o está en curso; es la única forma de recibir su token de LiveKit),
   **rechaza** (si suena) o **cuelga**. Aceptar comprueba además que la llamada la inició alguien del equipo.
4. La interfaz del cliente no tiene botón de llamar: solo el aviso de llamada entrante con *Aceptar* y *Rechazar*.

Por empresa (**Configuración › Portal › Chat del portal**, `org.administrar`):

| Ajuste | Defecto | Efecto |
|---|---|---|
| `PORTAL_CHAT_CALLS_ENABLED` | sí | Apagado: llamar da 403 `portal_llamadas_desactivadas` |
| `PORTAL_CHAT_VIDEO_ENABLED` | sí | Apagado: videollamar da 403 `portal_videollamadas_desactivadas` (voz sigue) |
| `PORTAL_CHAT_CALL_RING_SECONDS` | 60 | Sin respuesta en ese tiempo, la llamada pasa a `missed` |

Otras reglas: una llamada viva por conversación (409 `portal_llamada_en_curso`); la conversación tiene que tener
un cliente (422 `portal_llamada_sin_cliente`); para llamar o entrar hay que participar en la conversación o
administrar la empresa (403 `portal_llamada_sin_acceso`); cerrada o archivada, 409 `conversacion_cerrada`.

**Grabación.** Las llamadas del portal **no se graban ni se transcriben**: el token no lleva permiso de grabador y
no pasan por el asistente de reuniones. El cliente lo ve en el aviso de llamada y dentro de la llamada («Esta
llamada no se graba ni se transcribe»). Si algún día se graban, hará falta consentimiento previo del cliente y
entrar en retención y RGPD como `meetings`.

## 3. Seguridad de los ficheros

- **Activación, tipos y tamaño por empresa:** `PORTAL_CHAT_ATTACHMENTS_ENABLED`, `PORTAL_CHAT_ALLOWED_EXTENSIONS`
  (solo acotan el catálogo aprobado de la plataforma; el SVG queda siempre fuera porque puede llevar script) y
  `PORTAL_CHAT_MAX_FILE_MB` (nunca más que `MAX_FILE_SIZE_MB`). Se lee por trozos y se corta al pasarse.
- **Contenido, no solo extensión:** `validate_upload` (extensión, MIME declarado, ejecutables, comprimidos,
  coherencia declarado/real por bytes mágicos) y, además, que la extensión case con lo que dicen los bytes
  (`adjuntos.MIME_POR_EXTENSION`): un PNG renombrado a `.pdf` se rechaza (415 `portal_adjunto_contenido_no_coincide`).
- **Antivirus y DLP** como el chat interno; si cualquiera lo rechaza, el adjunto queda en cuarentena: se ve en el
  chat pero no se descarga (409 `portal_adjunto_en_cuarentena`).
- **Almacén:** clave `portal-chat/<empresa>/<conversación>/<marca>_<nombre seguro>`.
- **Descarga solo por la API con sesión** (nunca enlaces firmados al portador): equipo, si participa en la
  conversación o administra la empresa; cliente, si participa (él o su cliente), es de la misma empresa, ve el
  proyecto y ve el mensaje (no nota interna, no bloqueado, no pendiente de aprobación ajeno). Se sirve como
  `attachment`, con el tipo real, `X-Content-Type-Options: nosniff` y `Cache-Control: private, no-store`. La vista
  previa de imágenes la hace la pantalla desde un blob.
- **Aislamiento de empresa:** todas las consultas filtran por `organization_id` de la conversación, además del
  filtro de tenant de la sesión y la RLS; el acceso del cliente comprueba explícitamente su empresa.

## 4. Edición, borrado y rastro

- Solo el autor, solo texto o pie de adjunto, dentro de `PORTAL_CHAT_EDIT_WINDOW_MINUTES` (60; 0 = sin plazo).
- **Editar** vuelve a pasar la política GRC del tema: se ocultan los datos sensibles y, si la política exige
  aprobación para ese lado, el mensaje vuelve a «pendiente de revisión» (editar no salta una aprobación).
- **Borrar** es lógico: el mensaje queda como «Mensaje eliminado» para todos, sus reacciones se van y sus adjuntos
  se quitan del almacén al confirmar. Bajo bloqueo legal de un adjunto, 409 `portal_mensaje_bajo_bloqueo_legal`.
- **Rastro:** el texto anterior de cada cambio en `portal_conversation_message_versions` (solo lo ve el equipo:
  *Ver historial*) y la entrada en la auditoría común (`audit_logs`, `resource` = `portal_conversation`).
- **Reacciones:** una por (empresa, mensaje, autor, emoji): los únicos `uq_portal_conv_reaction_user` y
  `_client` llevan `organization_id` delante, como el resto de tablas con empresa (24-11-2026, prueba general;
  `tests/test_unicos_por_organizacion.py`).
- **Ficheros al borrar:** los oyentes que quitan del almacén el fichero de un adjunto borrado (después de
  confirmar; nada si se deshace) viven en `app/db/adjuntos_de_modulo.py` (antes `portal_chat_borrado.py`) y los
  registra `app/models/__init__.py` (24-11-2026: un modelo no importa servicios).
- **Adjuntos en el gestor (01-12-2026, D-27, migración 257):** cada imagen o fichero del chat del portal (y del chat
  en vivo) es un documento del gestor propiedad del módulo `chat_portal` (`chat_en_vivo`) con el **mismo id**: su
  versión apunta a la misma clave del almacén del chat, se enlaza con la conversación y el mensaje, y antivirus,
  DLP, cuarentena y quién lo subió son metadatos; la retirada con el mensaje es `eliminado_en`. Vistas:
  `portal_conversation_service/vista_de_adjuntos.AdjuntoDelPortal` y `service_desk/chat_en_vivo.AdjuntoDelChatEnVivo`.
  El gestor no los lista ni los indexa; solo los descargan los participantes, por la API y con la marca de agua del
  gestor si su clasificación la pide ([DOCUMENTOS.md](../DOCUMENTOS.md) §28). Rutas y respuestas sin cambios.
- **Respuestas de la API:** las listas (mensajes, conversaciones, llamadas, «suenan», versiones) van en el sobre
  de listas `{"items": [...], "meta": {...}}`; los objetos sueltos, en `{"data": ...}`.

## 5. GRC

**Auditoría** (desde el 30-11-2026, D-15: la auditoría común encadenada `audit_logs`, `resource` =
`portal_conversation`, `resource_id` = la conversación, objetivo, estado, cliente y detalle en `metadata`; antes
`portal_conversation_audits`, sin cadena y borrada en cascada con la conversación; migración 230): `message_sent`, `message_sent_by_client`,
`message_edited`, `message_deleted`, `attachment_uploaded`, `attachment_quarantined`, `attachment_downloaded`,
`attachment_deleted`, `call_started`, `call_accepted`, `call_declined`, `call_missed`, `call_joined`, `call_ended`
y `call_start_denied`. Los cambios de ajustes del grupo `portal_chat` quedan en la auditoría de ajustes.

**Retención y bloqueo legal** (GRC → Retención, `app/db/bloqueo_legal.py`):

| Tipo | Desde | Bloqueo por |
|---|---|---|
| `portal_conversation_attachments` | la subida (borrar el documento borra el fichero al confirmar; D-27: documentos del gestor del módulo `chat_portal`) | id, conversación, subido por (cliente o equipo) |
| `portal_conversation_message_versions` | el cambio | id, mensaje, editado por (cliente o equipo) |
| `portal_conversation_calls` | el final (solo terminadas, rechazadas o perdidas) | id, conversación, iniciada por, contestada por |

**RGPD** (Empresa → RGPD, `cab_service/gdpr.py` → `portal_conversation_service/rgpd.py`), para la persona que es
usuario del portal:

- **Acceso y portabilidad:** sus mensajes (texto original), el rastro de sus ediciones, sus adjuntos (nombre, tipo,
  tamaño, fecha y huella SHA-256), sus reacciones y las llamadas que contestó, rechazó o colgó.
- **Supresión:** «[ERASED]» en el texto de sus mensajes, se borran sus versiones, adjuntos (fila y fichero) y
  reacciones; las llamadas quedan como metadatos de servicio, con la cuenta ya anonimizada. Se hace antes de
  anonimizar la cuenta (se la encuentra por el correo). Bajo bloqueo legal de un adjunto suyo, 409 antes de tocar
  nada.

**Privilegios por capacidad:** el equipo usa las rutas con `clientes.gestionar`; llamar y unirse a una llamada,
`clientes.llamar`; los ajustes, `org.administrar`. El cliente, solo con su sesión del portal y sobre lo suyo.

**Arreglos de paso (GRC):** el cliente veía mensajes del equipo **pendientes de aprobación** (solo se ocultaban
los bloqueados) y, en la lista de conversaciones, el último mensaje aunque fuera una **nota interna**; además
recibía `raw_body` (texto sin ocultar) y notas de moderación. Ahora no. El cliente podía mandar cualquier
`message_type` del enum por la ruta de texto; ahora solo `text` (422 `portal_tipo_de_mensaje_no_valido`), y el
mensaje citado tiene que ser de la misma conversación y visible para quien cita.

## 6. Tiempo real

Por los WebSocket que ya existen. El servidor empuja `{"type": "portal_conv", "event": ..., "conversation_id"}`
solo a los participantes (equipo por id de usuario; cliente por `client:<id>`, incluidos los usuarios del cliente
participante). Eventos: `message`, `reaction`, `read`, `typing` (con nombre) y `call` (`call_id`, `status`,
`kind`). Nunca viaja el contenido: cada lado lo pide por la API, que aplica sus permisos (el cliente no se entera de
notas internas ni de mensajes pendientes de aprobación). La pantalla manda `{"type": "portal_conv_typing",
"conversation_id"}` como mucho cada 3 s; el servidor comprueba que quien lo manda participa. Sin socket, las
pantallas siguen con su sondeo.

## 7. Errores con código

`portal_adjunto_tipo_no_permitido`, `portal_adjunto_contenido_no_coincide`, `portal_adjunto_no_disponible`,
`portal_adjuntos_desactivados`, `portal_adjunto_no_encontrado`, `portal_adjunto_en_cuarentena`,
`portal_adjunto_sin_acceso`, `portal_mensaje_citado_no_valido`, `portal_tipo_de_mensaje_no_valido`,
`portal_mensaje_no_editable`, `portal_mensaje_no_propio`, `portal_mensaje_ya_borrado`,
`portal_mensaje_fuera_de_plazo`, `portal_mensaje_bajo_bloqueo_legal`, `portal_reaccion_no_valida`,
`portal_llamada_tipo_no_valido`, `portal_llamada_no_disponible`, `portal_llamadas_desactivadas`,
`portal_videollamadas_desactivadas`, `portal_llamada_sin_cliente`, `portal_llamada_sin_acceso`,
`portal_llamada_en_curso`, `portal_llamada_no_encontrada`, `portal_llamada_terminada` y
`portal_llamada_solo_operador`. Están en `app/core/codigos_de_error.py` (catálogo del portal), en los 8
diccionarios del portal y en es/en/zh del operador. Los de subida (`subida_*`, `fichero_demasiado_grande`) tienen
ahora también su texto en los 8 idiomas del portal.

## 8. BPM

El catálogo de procesos sembrados (`app/services/bpmn_process_service.py`, `PROCESS_CATALOGUE`) tiene
**Conversación del portal (chat y llamadas)** (`portal_conversation`, service desk), con textos en es/en/zh en
`frontend/src/pages/bpm/catalogo/textosLineales/`: mensaje del cliente → validar adjuntos → política GRC y
aprobación → respuesta del operador → el operador inicia llamada o videollamada → el cliente acepta o rechaza →
llamada sin grabación y cierre. Cubre las dos (conversaciones formales y pestaña «Chat»). Ver docs/BPM.md §10.

## 9. Pestaña «Chat» del portal (dominio de colaboración)

24-11-2026, migración `210_chat_del_portal_colaboracion` (padre 209). Son las conversaciones a las que el equipo
invita al cliente desde el chat interno (directos, grupos y canales con miembros del portal). El operador las
atiende en el **chat interno** (`/chat`), que ya tenía adjuntos, reacciones, edición, hilos y llamadas; el cliente,
en **Portal → Mensajes → Chat** (`frontend/src/components/portal/ChatColaboracionDelPortal.tsx`), ahora con lo
mismo que las conversaciones formales. Servicio: `app/services/collaboration/portal_chat.py`; rutas en
`app/api/v1/endpoints/collaboration_portal.py` (`/portal/collaboration/*`).

| Función | Operador (chat interno) | Cliente (pestaña Chat) |
|---|---|---|
| Imágenes y ficheros | sí; con clientes en la conversación, **las mismas reglas de la empresa** (tipos, tamaño, contenido por bytes; `files.crear_adjunto`) | sí (`POST …/conversations/{id}/attachments`; descarga solo por la API, participante y misma empresa) |
| Emojis y reacciones | sí | sí (validadas, auditadas y en vivo) |
| Citar / responder | hilos; la cita sale también en la burbuja (`reply_to`) | responde citando; ve las respuestas del equipo en hilo en su lista, con la cita (antes no las veía) |
| Editar y borrar con rastro | sí; el borrado ahora también guarda el texto anterior (`change_type=delete`) | el propio, con plazo `PORTAL_CHAT_EDIT_WINDOW_MINUTES`, versión con `edited_by_client_id` |
| Enlaces seguros | `TextoConEnlaces` en la burbuja | igual |
| Escribiendo / leído | ve «escribiendo» del cliente | ve «escribiendo» del equipo y «Leído» (última lectura del equipo) |
| Tiempo real | bus de colaboración | el WebSocket del portal reenvía los avisos del bus de sus conversaciones (`portal_collab`, sin contenido) |
| Llamar / videollamar | sí, con `clientes.llamar` y si la empresa lo permite (`calls.start_call`) | **nunca**: `POST /portal/collaboration/calls` siempre 403 `portal_llamada_solo_operador` (auditado); acepta, rechaza o cuelga |

**Llamadas.** Iniciar en una conversación con clientes exige `clientes.llamar` (403 `portal_llamada_sin_capacidad`)
y los ajustes `PORTAL_CHAT_CALLS_ENABLED` / `PORTAL_CHAT_VIDEO_ENABLED`. El cliente ve la llamada sonar durante
`PORTAL_CHAT_CALL_RING_SECONDS` desde su inicio; al aceptar recibe su token de LiveKit (identidad `client:<id>`),
al rechazar queda como participante `declined`. **Grabación solo con consentimiento** (24-11-2026, §12): grabar,
activar el asistente de reuniones o transcribir trozos de audio en una llamada con clientes da 409
`portal_grabacion_desactivada` si la empresa no lo permite y `portal_grabacion_sin_consentimiento` si no han
consentido todos los clientes de la llamada.

**GRC.**
- Auditoría en la auditoría común encadenada (`audit_logs`, resource `collaboration`; D-15, migración 243): `attachment.uploaded` / `quarantined` / `downloaded` / `deleted`,
  `message.edited` / `deleted`, `reaction.added` / `removed`, `call.started`, `call.accepted`, `call.declined`,
  `call.left`, `call.start_denied`, con `actor_client_id` cuando es el cliente.
- Retención y bloqueo legal: los del chat de colaboración (Administración del chat, `compliance`): la retención
  borra mensajes, sus versiones y adjuntos con fichero; un bloqueo legal (usuario, **cliente** o canal) impide la
  retención y el borrado del cliente (409 `portal_mensaje_bajo_bloqueo_legal`).
- RGPD: la copia incluye sus mensajes, ediciones, adjuntos, reacciones y participaciones en llamadas
  (`portal_collaboration_chat`); la supresión deja «[ERASED]» y borra versiones, adjuntos con fichero y
  reacciones; bajo bloqueo legal de sus mensajes, 409 antes de tocar nada.

## 10. Chat en vivo de Soporte

24-11-2026, migración `211_chat_en_vivo_completo` (padre `210_chat_del_portal_colaboracion`). Es el tercer chat del
portal: **Portal → Soporte → Chat en vivo** (`PortalChatEnVivo` en
`frontend/src/pages/portal-client/PortalAsistenteYChat.tsx`): empieza con el asistente (artículos de la base de
conocimiento) y pasa a una persona del equipo. Desde el 21-12-2026 (PENDIENTE 91) también se llega desde el asistente
único del portal (icono de la barra superior, [PORTAL_DE_VALOR.md §8](PORTAL_DE_VALOR.md)) con «Hablar con una persona»: abre
esta pestaña, envía como primer mensaje un resumen de lo preguntado al asistente y pide persona directamente; el operador lo atiende en **Service Desk → Bandeja de canales**
(`frontend/src/components/servicedesk/BandejaDeCanales.tsx`). Cada mensaje sigue siendo también comentario público
del ticket. Backend: `app/services/service_desk/chat_en_vivo.py` (nuevo), `conversaciones.py`, `canales_en_vivo.py`
y las rutas de `app/api/v1/endpoints/service_desk/canales.py`. Solo para conversaciones `livechat` (WhatsApp, Slack y
Teams siguen con lo suyo: 422 con código).

| Función | Operador (bandeja de canales) | Cliente (Soporte → Chat en vivo) |
|---|---|---|
| Imágenes y ficheros | `POST /sd/channels/conversations/{id}/files`; descarga `GET …/files/{adj}` | `POST /sd/channels/livechat/{id}/attachments`; descarga `GET …/attachments/{adj}` |
| Emojis y reacciones | `POST …/messages/{m}/reactions` | igual en `/livechat/{id}/…` |
| Responder citando | `reply_to_message_id` en `POST …/reply` y en la subida | en `POST /livechat/{id}/messages` y en la subida |
| Editar y borrar lo propio (plazo `PORTAL_CHAT_EDIT_WINDOW_MINUTES`) | `PUT`/`DELETE …/messages/{m}`; historial `GET …/messages/{m}/versions` | `PUT`/`DELETE /livechat/{id}/messages/{m}` |
| Enlaces seguros | `TextoConEnlaces` / texto traducido | `TextoConEnlaces` |
| Escribiendo / Leído | como antes, y «Leído» en cada mensaje propio | igual |
| Tiempo real | `sd_channel`: `message` (con `change` = `edited`/`deleted`), `reaction`, `call` | `livechat`: los mismos eventos |
| Llamar / videollamar | `POST …/calls` con `clientes.llamar` (y `sd.completo`), `…/join`, `…/end` | **nunca**: `POST /livechat/{id}/calls` siempre 403 `portal_llamada_solo_operador` (auditado); `GET /livechat/calls/ringing`, `…/accept`, `…/decline`, `…/end` |
| Grabar / transcribir | con consentimiento (§12); `POST …/calls/{c}/recording` devuelve el estado o 409 `portal_grabacion_desactivada` / `portal_grabacion_sin_consentimiento` | igual |
| Ajustes | `GET /sd/channels/chat-settings` (`can_call` según capacidad y empresa) | `GET /sd/channels/livechat/settings` (`can_call` siempre `false`) |

Reutiliza, sin duplicar: ajustes `portal_chat`, `adjuntos.validar_fichero` (contenido por bytes, catálogo de la
plataforma sin SVG, tamaño por empresa), `collaboration.files.escanear` (AV/DLP → cuarentena, 409
`portal_adjunto_en_cuarentena`), el almacén `collaboration._storage` (clave `livechat/<empresa>/<conversación>/…`), la
regla de emojis de `interaccion` y la sala y los tokens de LiveKit sin permiso de grabador. Descarga solo por la API,
como `attachment`, con `nosniff` y `private, no-store`.

**«Solo el operador llama».** (1) La única vía de servicio que crea una `ChannelCall` es
`chat_en_vivo.iniciar_llamada`, que recibe un usuario del equipo; su ruta exige `clientes.llamar` y el servicio,
además, `sd.completo`, llamadas (y vídeo) activadas en la empresa, conversación abierta con cliente y ninguna llamada
viva. (2) La ruta del cliente para iniciar existe y siempre responde 403 `portal_llamada_solo_operador` (auditoría
`livechat.call_start_denied`). (3) El cliente solo acepta (único modo de recibir su token; se comprueba que la inició
el equipo), rechaza o cuelga. (4) La pantalla del cliente no tiene botón de llamar y su cliente de API rechaza
`llamar` sin pedirlo.

**Edición y rastro.** El texto anterior de cada edición o borrado queda en `sd_channel_message_versions`; el borrado
es lógico («Mensaje eliminado», sin texto para nadie), quita sus reacciones y sus adjuntos (el fichero se borra al
confirmar; 409 `portal_mensaje_bajo_bloqueo_legal` si alguno está bajo bloqueo). El comentario del ticket que es el
mensaje se actualiza al editar y pasa a «[mensaje eliminado]» al borrar (el rastro queda en las versiones). Un mensaje
del agente editado se envía tal cual, sin volver a traducir.

**Aislamiento de empresa.** Toda consulta filtra por el `organization_id` de la conversación; el cliente, además, por
`client_user_id` y su empresa; el operador, por la empresa de su sesión (404 si no).

**GRC.**
- Auditoría (`audit_logs`, recurso `livechat`, con `organization_id` y `actor_client_id` si es el cliente):
  `LIVECHAT.ATTACHMENT_UPLOADED` / `_QUARANTINED` / `_DOWNLOADED` / `_DELETED`, `MESSAGE_EDITED`, `MESSAGE_DELETED`,
  `REACTION_ADDED` / `_REMOVED`, `CALL_STARTED`, `CALL_ACCEPTED`, `CALL_DECLINED`, `CALL_MISSED`, `CALL_JOINED`,
  `CALL_ENDED`, `CALL_START_DENIED` y `CALL_RECORDING_DENIED`.
- Retención y bloqueo legal (`app/db/bloqueo_legal.py`): `sd_channel_attachments` (desde la subida; bloqueo por id,
  conversación o quien lo subió), `sd_channel_message_versions` (desde el cambio; por id, conversación, mensaje o quien
  editó) y `sd_channel_calls` (terminadas, rechazadas o perdidas, desde el final). Borrar un adjunto borra
  su fichero al confirmar (`app/db/adjuntos_de_modulo.py`; D-27: documentos del gestor del módulo `chat_en_vivo`).
- RGPD (`cab_service/gdpr.py` → `chat_en_vivo.copia_rgpd` / `suprimir_rgpd`, clave `livechat`): copia de sus mensajes
  del chat en vivo, ediciones, adjuntos (metadatos y huella), reacciones y llamadas; la supresión deja «[ERASED]» en
  sus mensajes y en el nombre del visitante y borra versiones, adjuntos (con fichero) y reacciones; bajo bloqueo legal
  de un adjunto suyo, 409 antes de tocar nada. Antes el chat en vivo no entraba en el RGPD.
- Errores: los códigos `portal_*` del §7 (sin códigos nuevos), con texto en los 8 idiomas del portal y en es/en/zh.

**Tablas (211)**, todas con `organization_id` NOT NULL: `sd_channel_message_versions`, `sd_channel_attachments` (D-27,
migración 257: hoy documentos del gestor del módulo `chat_en_vivo`, mismos ids),
`sd_channel_reactions` (únicos con la empresa delante) y `sd_channel_calls`; en `sd_channel_messages`:
`reply_to_message_id`, `edited_at`, `deleted_at`, `deleted_by_user_id` y `deleted_by_client_id`. Idempotente, SQLite y
Postgres (`batch_alter_table`), deshacer real.

**BPM.** El proceso sembrado `portal_conversation` cubre ahora los tres chats (descripción en la semilla y en es/en/zh).

Tests (ejecutados en la prueba general del 01-12-2026): `tests/test_chat_en_vivo_completo_2026_11_24.py`; frontend
`src/__tests__/chatEnVivoYChatUnico.test.ts`.

## 11. Un solo chat: las mismas piezas en el interno y en el portal

24-11-2026 (petición del usuario: «todos los chats iguales en comportamiento y diseño que el chat interno»). Las
piezas del chat interno se extrajeron a `frontend/src/components/chat/` (su CSS, `chat.css`, sale tal cual de
`pages/ChatPage.css`) y las usan el chat interno y los tres chats del portal en los dos lados:

| Pieza | Qué es | Dónde se usa |
|---|---|---|
| `PantallaDeChat` | la raíz: lista a la izquierda y panel (`incrustada` dentro de otra página) | formales (equipo y cliente), pestaña «Chat», chat en vivo (cliente y bandeja de canales) |
| `ListaDeChats`, `GrupoDeChats`, `FilaDeConversacion` | la columna de conversaciones: buscador, grupos y filas (avatar o icono + nombre, no leídos) | chat interno (`ListaDeConversaciones`), formales, pestaña «Chat», bandeja de canales |
| `PanelDeChat`, `CabeceraDeConversacion`, `ZonaDeMensajes`, `PanelVacio` | el panel con su barra superior (título, subtítulo, acciones a la derecha) y la zona de mensajes | chat interno (`PanelDeConversacion`) y los tres del portal |
| `FilaDeMensaje` | burbuja (propia a la derecha, ajena a la izquierda con avatar y nombre; §11.1): cita, texto, adjuntos, hora y estado dentro, reacciones debajo; las acciones en una **barra flotante junto a la burbuja** (al pasar el ratón o al enfocar con teclado; si no cabe, encima y hacia dentro; no cambia la altura de la fila) | chat interno (`MessageBubble`), formales, pestaña «Chat», chat en vivo (`MensajeDelChatEnVivo`) |
| `EditorDeChat`, `AvisoDelEditor` | un único cuadro: el texto; arriba a la derecha la @ (solo donde hay menciones) y el emoji; abajo, el clip a la izquierda y enviar a la derecha | todos (el interno gana el emoji) |
| `BotonesDeLlamada`, `BotonDeChat` | llamar y videollamar en la cabecera, como en el interno | interno; en el portal solo el operador con `clientes.llamar` |
| `EtiquetaDeAutor`, `EstadoDeEntrega`, `Escribiendo`, `IndicadorDeCabecera` | etiqueta junto al nombre (estilo de la de bot: «Cliente», «Interna»), Enviado/Leído, «escribiendo…», indicador discreto de la cabecera | los tres del portal |

Lo que cambia por contexto son las props: las acciones de la barra (el cliente no fija, guarda ni enlaza a tareas;
notas internas, aprobar e historial, solo el operador), los textos (cada lado con su diccionario) y lo que va bajo el
texto (adjuntos por la API, botones de revisión). **«Con supervisión» nunca se enseña al cliente**; al operador, una
sola vez, como indicador en la cabecera con su explicación según la política del tema
(`governedconversations.supervision_*`). El estado GRC y «ocultado» de cada mensaje solo los ve el equipo.

Se quitaron `ConversationListItem` y el CSS propio sin uso (`chat-portal-burbuja`, `-acciones`, `-reaccion*`, `-cita`,
`-contexto`, `-herramientas`, `-escribiendo`, `-estado`, `-texto`, `-adjunto…` de `ChatDelPortal.css` y 41 clases
`goveconv-*`/`governed-*` de `GovernedConversations.css`); los adjuntos del portal usan las clases del interno
(`chat-att*`). Vigilante: `frontend/scripts/kit_pendientes.mjs` (`comprobarChatUnico`) y el test
`chatEnVivoYChatUnico.test.ts` fallan si un chat del portal deja de importar `components/chat` o vuelve a pintar su
propia lista, burbuja o editor. Regla de diseño: `docs/GUIA_DE_DISENO.md` §17.

### 11.1 Cómo se ve: burbujas como en WhatsApp o Teams

24-11-2026 (pedido del usuario). En los tres chats del portal, en los dos lados, **lo que escribes tú aparece a la
derecha** (burbuja con el color del tema, sin foto) y **lo que escribe el otro, a la izquierda** (burbuja gris con
su inicial y su nombre):

- **El cliente** ve sus mensajes a la derecha y los del equipo (y los del asistente) a la izquierda.
- **El operador** ve los suyos a la derecha; el cliente, el asistente y los compañeros del equipo, a la izquierda
  (con su nombre, como en Teams).
- Dentro de cada burbuja, abajo a la derecha: la hora, «editado» si se cambió y, en los propios, ✓ (enviado) o ✓✓
  (leído). Las etiquetas «Cliente», «Interna» o el estado GRC (solo el equipo) van ahí mismo, en pequeño.
- Mensajes seguidos de la misma persona van juntos, sin repetir la foto ni el nombre. Entre días, un separador
  («Hoy», «Ayer» o la fecha). Los avisos del sistema («El cliente pide hablar con una persona») salen centrados en
  una pastilla.
- Las reacciones van en pastillas bajo la burbuja; al pasar el ratón (o con el teclado) aparece la barra de
  acciones al lado de la burbuja (a la izquierda de las tuyas, a la derecha de las de los demás).
- El asistente único del portal (`PortalAsistente.tsx`, PENDIENTE 91) usa las mismas piezas: tu pregunta a la
  derecha y la respuesta del asistente a la izquierda, con el mismo cuadro de escribir.

Regla de diseño: `docs/GUIA_DE_DISENO.md` §17.1.

## 12. Grabación con aviso y consentimiento (24-11-2026, migración 214)

Decisión del 24-11-2026: las llamadas y videollamadas con clientes **se pueden grabar**, con aviso y
consentimiento, si la empresa lo activa. Sustituye a la regla anterior (409 `portal_llamada_no_se_graba`, retirado).
Servicio único para los tres chats: `app/services/portal_conversation_service/grabacion.py`; rutas
`app/api/v1/endpoints/grabacion_con_clientes.py`; interfaz `components/chat/GrabacionDeLlamada.tsx` (en
`LlamadaDelPortal` y en `CallPage` cuando la conversación tiene clientes).

**Ajustes** (grupo `portal_chat`, Configuración › Portal › Chat del portal, `org.administrar`, auditados):

| Clave | Por defecto | Qué hace |
|---|---|---|
| `PORTAL_CHAT_RECORDING_ENABLED` | `false` | El operador puede proponer grabar. Apagado → 409 `portal_grabacion_desactivada` |
| `PORTAL_CHAT_TRANSCRIPTION_ENABLED` | `false` | Se puede proponer «grabar y transcribir». Apagado → 409 `portal_transcripcion_desactivada` |
| `PORTAL_CHAT_RECORDING_RETENTION_DAYS` | `90` | Días que se guardan las grabaciones (desde que acaban) |
| `PORTAL_CHAT_TRANSCRIPT_RETENTION_DAYS` | `365` | Días que se guardan las transcripciones |
| `PORTAL_CHAT_RECORDING_NOTICE` | vacío | Texto del aviso que acepta el cliente (vacío: el texto por defecto en su idioma) |

**Flujo** (`{canal}` = `colaboracion` | `conversacion` | `en_vivo`):

1. El **operador** (`clientes.llamar`, participante de la conversación, misma empresa) pulsa «Grabar»:
   `POST /portal-call-recording/{canal}/{call}/propose` (`{transcribe}`). Nace una **ronda** con una fila
   pendiente por cada cliente de la llamada. El cliente **no** tiene ninguna vía para iniciar una grabación.
2. El **cliente** ve el diálogo de consentimiento con el aviso (Acepto / No acepto):
   `POST /portal-call-recording/portal/{canal}/{call}/consent` (`{accept, lang}`). Si no consiente, no se graba
   (la ronda se cancela). Cuando han consentido **todos**, empieza la grabación.
3. Mientras se graba, operador y cliente ven el indicador **«Grabando»** (`GET …/{call}` cada 5 s y aviso en
   tiempo real `call.recording` / `call_recording`).
4. El cliente puede **retirar** el consentimiento (`POST …/portal/{canal}/{call}/withdraw`): la grabación se para
   al momento. El operador puede pararla o retirar la propuesta (`POST …/{call}/stop`). Al colgar se para sola.

**Evidencia** (`portal_call_recording_consents`, una fila por cliente y ronda): quién (cliente y operador que
propone), cuándo (propuesta, respuesta, retirada, inicio y fin de la grabación), para qué llamada y finalidad
(`recording` / `recording_transcript`), texto aceptado y su SHA-256, idioma en que se mostró, IP (proxy de
confianza, `ip_del_cliente`) y navegador. `GET …/{call}/evidence` (`clientes.gestionar`).

**Reutiliza** la grabación y la transcripción del chat interno: en `colaboracion` la ronda abre una
`collaboration_recordings` (y `call.is_recorded`) y los subtítulos/el asistente de reuniones escriben en
`collaboration_transcripts` / reuniones, solo con consentimiento de «grabar y transcribir». En `conversacion` y
`en_vivo` la ronda guarda inicio y fin; la grabación y la transcripción en el servidor de los tres canales están en
§12.1 (PENDIENTE 51). `GET …/{call}/transcript` descarga la transcripción (`clientes.gestionar`, misma empresa, auditada).

**GRC.**
- Auditoría (`audit_logs`, recurso `portal_call_recording`, acción `portal_recording.*`): `proposed`,
  `proposal_cancelled`, `consent_granted`, `consent_denied`, `consent_withdrawn`, `recording_started`,
  `recording_stopped` (motivo: `operator_stopped`, `consent_withdrawn`, `call_ended`), `transcript_downloaded`,
  `evidence_viewed`, `retention_purge`; la ruta antigua del chat en vivo deja `livechat.call_recording_denied`.
- Retención: `grabacion.purgar_caducadas` en la pasada diaria (`retencion.pasada_diaria`) con los días del grupo
  `portal_chat`; los consentimientos se guardan lo que dure la mayor de las dos. Tipos de retención y bloqueo legal
  nuevos (`app/db/bloqueo_legal.py`): `portal_call_recording_consents`, `collaboration_recordings`,
  `collaboration_transcripts`. Lo bloqueado no se borra ni por retención ni a mano.
- RGPD (`cab_service/gdpr.py`): la copia del usuario del portal incluye `portal_call_recordings.consents`; la
  supresión borra sus consentimientos y las grabaciones y transcripciones de las llamadas en que consintió, y
  responde 409 `bloqueo_legal_no_suprimible` si algo está bajo bloqueo legal.
- Aislamiento: todo se busca por la empresa de la llamada; el cliente, además, tiene que ser cliente de esa llamada
  (si no, 404).
- Migración `214_grabacion_con_consentimiento` (padre `213_certificaciones_id_semilla`): idempotente, SQLite y
  Postgres, `organization_id` NOT NULL, único `uq_portal_rec_consent_round` con la empresa delante, downgrade real.
- BPM: el proceso sembrado `portal_conversation` tiene el paso «Consentimiento de grabación del cliente (opcional;
  retirable)» en es/en/zh.

### 12.1 Grabación y transcripción en el servidor (PENDIENTE 51, 09-12-2026, migración 286)

Con `PORTAL_CHAT_RECORDING_SERVER_ENABLED` la ronda con el consentimiento de **todos** graba además **en el
servidor**, en los tres canales, con el **egress de LiveKit de la empresa**, y transcribe con su STT. Servicio
`app/services/portal_conversation_service/grabacion_en_servidor.py`; cliente de LiveKit `egress.py`; las reglas
del consentimiento de §12 no cambian.

**Ajustes** (mismo grupo `portal_chat`, auditados):

| Clave | Por defecto | Qué hace |
|---|---|---|
| `PORTAL_CHAT_RECORDING_SERVER_ENABLED` | `false` | Grabar en el servidor las rondas consentidas |
| `PORTAL_CHAT_RECORDING_AUDIO_ONLY` | `true` | Solo audio (OGG); apagado, audio y vídeo (MP4) |
| `PORTAL_CHAT_RECORDING_CLASSIFICATION` | `confidencial` | Clasificación de audio y transcripción en el gestor (D6) |
| `PORTAL_CHAT_RECORDING_MAX_MB` | `500` | Tamaño máximo que se descarga del egress |
| `PORTAL_CHAT_TRANSCRIPT_MAX_ATTEMPTS` | `3` | Intentos de transcribir antes de darla por fallida |

**Credenciales por empresa** (Configuración › Integraciones, proveedor `livekit_egress`, secretos cifrados, **sin
respaldo de la fila global**): `api_url` (vacía: `LIVEKIT_URL` con `wss` → `https`), `api_key` y `api_secret` (vacías:
las del LiveKit de la plataforma, donde están las salas) y el S3 intermedio donde el egress deja el fichero
(`s3_bucket`, `s3_region`, `s3_endpoint`, `s3_access_key`, `s3_secret_key`, `s3_prefix`, `s3_force_path_style`).
**Probar la conexión** (10-12-2026): Configuración › Integraciones › `livekit_egress` › Probar lista los egress del
servidor (`ListEgress`) y hace `head_bucket` del S3 intermedio; no graba ni escribe nada.
Nada de esto está en el código. Peticiones con la guardia SSRF (`outbound_url.cliente_httpx`; un LiveKit interno se
declara en `OUTBOUND_PRIVATE_HOSTS_ALLOWED`).

**Flujo.**
1. Todos consienten (`grabacion._iniciar`): se vuelve a mirar la limitación RGPD de cada cliente (finalidad
   `grabacion`); limitado → 409 `rgpd_grabacion_limitada`, la respuesta no se guarda y no se graba nada. Si no,
   `StartRoomCompositeEgress` (Twirp, JWT HS256 con `video.roomRecord`) de la sala de la llamada hacia
   `<s3_prefix><empresa>/<grabación>.ogg`. Nace la fila `portal_call_server_recordings` (`active`, id del egress).
   Sin credenciales o con LiveKit caído, la fila queda `failed` con su código (`portal_grabacion_servidor_sin_configurar`,
   `portal_grabacion_egress_fallo`) y el consentimiento sigue valiendo; el operador lo ve.
2. Retirada del consentimiento, «Parar» del operador o colgar (`grabacion._parar`): `StopEgress` → `ending`, con el
   motivo (`consent_withdrawn`, `operator_stopped`, `call_ended`).
3. LiveKit avisa (`POST /api/v1/webhooks/livekit-egress/{empresa}`, anónima): JWT HS256 en `Authorization` con la
   pareja de ESA empresa, emisor = `api_key`, vigencia y reclamación `sha256` = huella del cuerpo; si algo no cuadra,
   401 `portal_grabacion_firma_no_valida` y no se toca nada. Se anota en los webhooks entrantes (D-17) y un reenvío
   con el mismo id no se procesa otra vez. `egress_ended` con fichero: se descarga del S3 intermedio (tope en MB), se
   guarda en el **gestor documental de la empresa** como documento del módulo `grabacion_portal` (tipo de sistema
   `sistema_grabacion_de_llamada_del_portal`, clasificación del ajuste, huella SHA-256) y se borra del intermedio
   (`stored`). `EGRESS_FAILED`/`EGRESS_ABORTED` o sin fichero: `failed`.
4. Si la ronda era «grabar y transcribir» y la empresa transcribe: STT de la empresa
   (`reuniones.transcripcion.transcribir`: los locales siempre; los externos solo con `allow_external_stt` y
   contrato). **D6**: si la clasificación pasa de `CONOCIMIENTO_MAX_CLASIF_EXTERNA` («interno»), **solo STT local**
   (whisper local o el del centro de IA con dirección local); sin ninguno, `no_stt` y nada sale fuera. El texto es
   otro documento del módulo con la misma clasificación. Corre en segundo plano (`encolar`; sin cola, en la misma
   petición) y la pasada `documentos-transcribir` reintenta `pending`/`no_stt` hasta el tope.
5. Operador (`clientes.gestionar`): `GET …/{call}/server-recordings` (rondas, estados; sin ids técnicos del egress),
   `GET …/server-recordings/{id}/audio` y `/transcript` (marca de agua del gestor si toca), y la transcripción por
   `GET …/{call}/transcript` de siempre. La interfaz (`GrabacionDeLlamada`, kit: `StatusBadge`, `Button`) enseña
   «En el servidor: grabando / guardada / falló» y el estado de la transcripción, con las descargas; a todos, el
   indicador **«Grabando»** de §12.

**GRC.**
- Auditoría (`portal_recording.*`, recurso `portal_call_recording`): `server_recording_started`,
  `server_recording_failed` (paso `start`, `egress` o `download`), `server_recording_stop_requested`,
  `server_recording_stored` (documento, bytes, SHA-256, clasificación, intermedio borrado),
  `server_transcript_done` (proveedor, si fue local, clasificación), `server_transcript_no_stt`,
  `server_transcript_failed`, `server_recording_downloaded`, `server_transcript_downloaded`; y la anotación del
  aviso en los webhooks entrantes.
- Retención y bloqueo legal: tipo nuevo `portal_call_server_recordings` (documentos del módulo `grabacion_portal`;
  bloqueo por documento, por grabación `server_recording_id` o por llamada `call_id`). `purgar_caducadas` borra el
  audio a los `PORTAL_CHAT_RECORDING_RETENTION_DAYS` y la transcripción a los `PORTAL_CHAT_TRANSCRIPT_RETENTION_DAYS`
  desde que acabó la grabación, salvo bloqueo.
- RGPD: la copia del cliente lleva `server_recordings` (estado, audio con nombre, tamaño y huella, y el texto de la
  transcripción); la supresión borra audio, transcripción y la fila de las rondas que consintió, con 409
  `bloqueo_legal_no_suprimible` por delante. La limitación impide empezar (409 `rgpd_grabacion_limitada`).
- Multitenant: `organization_id` NOT NULL con RLS; únicas `uq_portal_call_server_rec_egress` (empresa, egress) y
  `uq_portal_call_server_rec_round` (empresa, canal, llamada, ronda); el aviso se resuelve con la empresa de la ruta
  y se aplica en su contexto (`como_organizacion`).
- Migración `286_grabacion_de_llamadas_en_el_servidor` (padre `282_analisis_del_indice`): solo crea la tabla,
  idempotente, deshacer real (probada ida y vuelta en `tests/test_grabacion_en_servidor_p51.py`).

Tests: `tests/test_grabacion_en_servidor_p51.py` (dobles de LiveKit —egress y S3 intermedio— y del STT). La
prueba con un LiveKit real (egress, S3 y webhooks) queda para la prueba general (PENDIENTE 62).

## 13. Conversaciones de ejemplo de la demo

`app/db/seed_parts/chats_demo.py` (lo llama `python -m app.db.seed`, el modo demo de `setup.bat`/`setup.sh`, sin
pasos extra). Para la empresa demo: un grupo del **chat interno** («Demo · Equipo de entrega»), un grupo de la
**pestaña Chat** con un cliente («Demo · Seguimiento con el cliente»), una **conversación formal con supervisión**
(«Demo · Cambio de alcance (con supervisión)», política `governance` que exige aprobar lo del cliente, con un
mensaje pendiente de aprobación) y un **chat en vivo** con traspaso a agente y su ticket enlazado. En todos:
mensajes en los dos sentidos de los últimos días, una imagen (PNG válido generado), reacciones, una cita y un
mensaje editado con su versión. Idempotente (marca fija por conversación). Si la empresa no tiene usuarios del
portal crea `marta.ruiz@cliente-demo.example.com` y `jorge.lima@cliente-demo.example.com` con
`DEFAULT_USER_PASSWORD`, que también alinea `scripts/sincronizar_contrasenas_demo.py`.

## 14. Pendiente

- Hecho el 09-12-2026 (PENDIENTE 51, §12.1): grabación en el servidor con el egress de LiveKit y transcripción en
  los tres canales. Queda la prueba con un LiveKit real (PENDIENTE 62). En `colaboracion` la fila
  `collaboration_recordings` de la ronda sigue marcando el periodo grabado; el fichero de verdad es el del gestor.

Tests (ejecutados en la prueba general del 01-12-2026): `tests/test_chat_del_portal_2026_11_24.py`,
`tests/test_chat_del_portal_colaboracion_2026_11_24.py`, `tests/test_grabacion_con_consentimiento_2026_11_24.py`; frontend `src/__tests__/chatDelPortal.test.ts`.
