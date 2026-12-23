# Webhooks entrantes: un solo sitio

**Fecha:** 01-12-2026 (D-17 de [DUPLICADOS.md](../propuestas/DUPLICADOS.md); migración `251_webhooks_entrantes_comunes`).
Probado en la prueba general del 01-12-2026.

## 1. Qué es

Todo lo que un sistema externo empuja hacia la herramienta pasa por el mismo sitio:
`app/services/webhooks_entrantes/`.

| Pieza | Dónde | Qué hace |
|---|---|---|
| Registro | `webhooks_entrantes` (`WebhookEntrante`) | Los webhooks que da de alta la empresa. `destino = flujo` (antes `webhook_triggers`, CAB → Disparadores: URL `/api/v1/webhooks/fire/{slug}`, firma HMAC) o `destino = canal_chat` (antes `collaboration_webhooks`: un sistema externo escribe en un canal del chat con su token). |
| Verificación de firma | `webhooks_entrantes/firma.py` | La única implementación: `verificar_hmac` (hex o base64, con prefijo), `alguna_igual` (varias firmas en la cabecera), `verificar_token` (token compartido) y `huella`. Siempre en tiempo constante; sin secreto, nunca vale. |
| Recepción | `webhooks_entrantes_recepciones` (`WebhookEntranteRecepcion`), `recepciones.anotar` | Cada llamada con empresa conocida: proveedor, evento, id de entrega del emisor, cuerpo recortado (2 000), cabeceras **sin credenciales**, estado, intentos. |
| Auditoría | `audit_logs`, resource `webhook.entrante` | Una entrada en la cadena común por llamada aceptada (`WEBHOOK_RECEIVED`), rechazada (`WEBHOOK_REJECTED`), fallida (`WEBHOOK_FAILED`) o abandonada (`WEBHOOK_GAVE_UP`). No copia el cuerpo. |
| Reintentos | `recepciones.procesar`, `reintentar_pendientes`; beat `webhooks-entrantes-reintentar` (cada minuto) | Los webhooks del registro guardan el cuerpo y se procesan con su procesador (`procesadores.py`: `disparador` encola el flujo, `chat` publica en el canal). Si falla, `status = error` y se reintenta con espera doble (`WEBHOOK_ENTRANTE_REINTENTO_BASE_SEGUNDOS`, por defecto 60) hasta `WEBHOOK_ENTRANTE_REINTENTOS_MAX` (5); luego `agotada`. Los proveedores externos procesan en su ruta y, si fallan, responden error y **reintenta el emisor**; su reenvío (mismo id de entrega) se procesa otra vez, y uno ya procesado no se duplica. |

## 2. Quién entra por aquí

| Proveedor (`proveedor`) | Ruta | Verificación | Id de entrega (reenvíos) |
|---|---|---|---|
| `disparador` | `POST /webhooks/fire/{slug}` | HMAC-SHA256 hex `X-Contecflow-Signature: sha256=…` | `X-Contecflow-Delivery` (opcional, nuevo) |
| `chat` | `POST /collaboration/webhooks/incoming/{token}` | huella SHA-256 del token | — |
| `github` | `POST /git/webhooks/github[/{empresa}]` | HMAC-SHA256 `X-Hub-Signature-256` | `X-GitHub-Delivery` |
| `gitlab` | `POST /git/webhooks/gitlab[/{empresa}]` | token `X-Gitlab-Token` | `X-Gitlab-Event-UUID` |
| `stripe` | `POST /invoices/stripe/webhook` | `Stripe-Signature` (t + v1, HMAC-SHA256) | id del evento |
| `jira` y `jira_tickets` | `POST /jira/webhook`, `POST /integrations/jira/webhook` | token `X-Atlassian-Webhook-Token` o HMAC `X-Hub-Signature-256` | `X-Atlassian-Webhook-Identifier` |
| `docusign` | `POST /esign/webhooks/docusign` | HMAC-SHA256 base64 `X-DocuSign-Signature-N` | — |
| `adobe_sign` | `POST /esign/webhooks/adobe` | client id `X-AdobeSign-ClientId` (y estado confirmado con la API) | `webhookNotificationId` |
| `slack` | `POST /sd/channels/slack/events` | HMAC `X-Slack-Signature` (v0) | `event_id` |
| `slack_comandos` | comandos `/contecflow` | HMAC `X-Slack-Signature` (v0) | — |
| `whatsapp` | `POST /sd/channels/whatsapp/webhook` | HMAC `X-Hub-Signature-256` | (deduplicación propia por mensaje) |
| `sms` | SMS entrante de Twilio | `X-Twilio-Signature` (HMAC-SHA1 base64) | `MessageSid` |
| `voz` | llamadas de Twilio (agente de voz) | `X-Twilio-Signature` | — |
| `monitorizacion` | `POST /sd/events/{origen}` | token `X-Contecflow-Event-Token` | — |
| `correo_entrante` | `POST /sd/inbound-email` | secreto `X-Contecflow-Email-Secret` | (deduplicación propia por `Message-Id`) |
| `recall` | `POST /webhooks/meetings/recall/{empresa}` | Svix (HMAC-SHA256 base64) | `webhook-id`/`svix-id` |
| `zoom` | `POST /webhooks/meetings/zoom/{empresa}` | HMAC `x-zm-signature` (v0) | — |
| `teams_reuniones` | `POST /webhooks/meetings/teams/{empresa}` | `clientState` de Graph | — |

El antiguo `POST /m365/teams/webhooks/incoming` (ruta con sesión de usuario que contestaba textos fijos) se
retiró el 22-12-2026 (PENDIENTE 133): el bot de Teams es `POST /integrations/teams/commands` (token de Bot
Framework, `app/services/teams_bot.py`).

## 3. GRC

- **Auditoría:** cada llamada aceptada o rechazada con empresa conocida, en la cadena común (`audit_logs`).
  Las rechazadas sin empresa atribuible solo van al log del servidor (no hay empresa a la que anotarlas).
- **RGPD y retención:** el cuerpo puede llevar datos de terceros. Tipo de retención y bloqueo legal
  `webhooks_entrantes_recepciones` (`app/db/bloqueo_legal.TIPOS`; solo las ya resueltas, no las que esperan
  reintento). `webhook_trigger_logs` no tenía retención: **arreglo**. El correo entrante y los comandos de Slack
  y de voz no guardan el cuerpo (minimización: el contenido ya está en el ticket o en la sesión de voz).
- **Secretos:** los de los disparadores siguen cifrados (`encrypt_value`) y en la rotación de clave
  (`key_management`, `WebhookEntrante.secret`); los del chat, solo en huella.
- **Multitenant:** la recepción siempre lleva la empresa del webhook o del proveedor; el beat procesa cada
  recepción en su empresa (`como_organizacion`).

## 4. Cambios visibles

- La lista de llamadas de un disparador (CAB) muestra también «En cola», «Rechazada» y «Sin más reintentos».
- `POST /collaboration/webhooks/incoming/{token}`: si la publicación falla, responde `{"ok": true, "pendiente": true}`
  y se reintenta (antes, 500).
- `POST /webhooks/fire/{slug}` admite `X-Contecflow-Delivery` para que un reenvío no dispare el flujo dos veces.
- Una firma mala de un disparador queda anotada (antes no dejaba rastro).

**17-12-2026 (PENDIENTE 88).** La dirección de un webhook se cambia en su tarjeta con «Cambiar la dirección»: la anterior
deja de valer en el acto. Cada llamada recibida se abre con su contenido.
