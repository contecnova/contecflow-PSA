---
titulo: Configurar el portal de clientes
resumen: Formularios para recibir peticiones sin cuenta, traducciones que ven los clientes y normas del chat.
---
## Antes de empezar

| Apartado | Quién |
|---|---|
| Formularios públicos | Dirección y jefes de proyecto |
| Traducciones y chat del portal | Dirección |

Aquí se ponen las normas. Dar acceso a un cliente, publicar avisos y responder está en [Gestionar el portal](manual:gestionar-el-portal).

## {{ajustes.s_public_forms}}: recibir peticiones de quien no tiene cuenta

Ejemplo: un formulario de soporte en la web de tu empresa. Cada envío crea un ticket.

1. Abre [{{ajustes.s_public_forms}}](app:/settings/public-forms) y pulsa {{public_forms.new_form}}.
2. Escribe el {{public_forms.name_label}}, «Soporte técnico».
3. En {{public_forms.type_label}}, elige {{public_forms.type_ticket}}.
4. Elige la {{public_forms.default_priority_label}} y escribe la {{public_forms.default_category_label}}.
5. En {{public_forms.success_message_label}}, escribe lo que verá quien lo envíe: «Gracias. Te contestamos hoy mismo».
6. Si necesitas preguntar algo más, añádelo en {{public_forms.extra_fields_label}}, por ejemplo «Número de contrato».
7. Deja marcado {{public_forms.active_form_label}} y pulsa {{public_forms.create_form}}.

El formulario sale en la lista como {{public_forms.status_active}}.

![La lista de formularios públicos](captura:admin-portal-formularios)

### Que cree tareas en vez de tickets

En {{public_forms.type_label}}, elige {{public_forms.type_task}}. Tendrás que decir en qué proyecto se crean: es obligatorio. Sirve, por ejemplo, para que Acme pida mejoras de su web directamente al proyecto de Ana.

### Compartirlo

1. Pulsa {{public_forms.copy_link}} y envía el enlace por correo.
2. O pulsa {{public_forms.copy_widget}} y dáselo a quien lleva tu web: el formulario se verá dentro de la página.

Ábrelo tú antes y haz un envío de prueba. Tiene que salir un ticket nuevo en [Tickets](app:/service-desk).

### Ver lo que ha llegado

Pulsa el número de {{public_forms.submissions}} del formulario. En {{public_forms.submissions_title}} ves la fecha, quién lo envió, el asunto y el ticket que se creó.

> [!importante] Al eliminar un formulario, su enlace deja de funcionar al momento. Si solo quieres parar una temporada, edítalo y desmarca {{public_forms.active_form_label}}.

Pulsa un envío para leer todas las respuestas y abrir el ticket o la tarea que se creó.

## {{ajustes.s_portal_translations}}: revisar lo que lee el cliente

Los avisos y el catálogo se traducen solos a los idiomas del portal. Mientras nadie revisa una versión, el cliente la ve marcada como traducción automática. Conviene revisar las importantes.

1. Abre [{{ajustes.s_portal_translations}}](app:/settings/portal-translations).
2. Deja el filtro en {{traduccion_admin.portal_filtro_pendientes}}.
3. Busca el contenido, por ejemplo el aviso «Corte programado del sábado», y pulsa {{traduccion_admin.portal_revisar}}.
4. Lee cada idioma y corrige lo que haga falta.
5. Publica la versión, o recházala si no vale.

El aviso deja de salir en pendientes y el cliente ve el texto publicado en su idioma. Si cambias el original, la traducción vuelve a la lista como desactualizada.

Para que un nombre de producto no se traduzca nunca, añádelo al glosario en [IA e idiomas](manual:admin-ia-e-idiomas).

## {{ajustes.s_portal_chat}}: qué se puede hacer en el chat

Ejemplo: que tu equipo no pueda llamar por vídeo a los clientes, y que los adjuntos no pesen más de 10 MB.

1. Abre [{{ajustes.s_portal_chat}}](app:/settings/portal-chat).
2. Apaga el ajuste de las videollamadas. Pulsa {{common.save}} en ese ajuste.
3. En el tamaño máximo de los adjuntos, escribe 10. Pulsa {{common.save}}.

El cambio vale desde ese momento, sin reiniciar nada. Si vacías un ajuste, vuelve a su valor de fábrica.

| Qué ajustas | Qué cambia |
|---|---|
| Llamadas y videollamadas | Si el equipo puede llamar a los clientes. El cliente nunca empieza una llamada |
| Adjuntos | Si se permiten, qué tipos de fichero y cuánto pueden pesar |
| Plazo para editar o borrar | Cuántos minutos hay para corregir un mensaje ya enviado |
| Tono de llamada | Cuántos segundos suena antes de darla por perdida |
| Grabación y transcripción | Si se puede grabar, cuánto se conserva y el aviso que lee el cliente |

> [!ojo] Antes de permitir que se graben llamadas, consulta con quien lleva la protección de datos y escribe el aviso que verá el cliente.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| El enlace del formulario no funciona | Mira que esté {{public_forms.status_active}} |
| {{public_forms.save_error}} | Si crea tareas, elige el proyecto: es obligatorio |
| {{traduccion_admin.portal_desactivado}} | Enciéndela en [Traducción](app:/settings/traduccion) |
| {{traduccion_admin.portal_revision_vacia}} | Está todo revisado. Cambia el filtro a {{traduccion_admin.portal_filtro_todo}} para ver lo publicado |
| No admite un tamaño de adjunto mayor | La plataforma tiene un máximo. Pide a quien lleva el servidor que lo suba |
