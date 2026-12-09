# RGPD: consentimiento y limitación aplicados en los tratamientos (PENDIENTE 7b, 09-12-2026)

Hasta ahora, el consentimiento (pantalla de BI › RGPD) y la limitación del tratamiento (art. 18, `rgpd_limitaciones`,
migración 263) se registraban, pero ningún tratamiento los consultaba. Desde el 7b todos preguntan a un solo punto:
`app/services/rgpd_tratamiento.py`.

## Regla

| Situación de la persona | Analítica | IA | Grabación y transcripción |
|---|---|---|---|
| Limitación vigente (por id o por correo) | fuera | fuera | fuera (cuenta como un «no») |
| Retiró el consentimiento `analytics` | fuera | — | — |
| Retiró el consentimiento `ai` | — | fuera | — |
| La empresa exige consentimiento expreso (`RGPD_CONSENT_REQUIRED_ANALYTICS` / `_AI`) y no lo dio | fuera | fuera | — |

- Por defecto no se exige consentimiento expreso: la base es el contrato o el interés legítimo, y solo cuenta quien lo
  **retira**. Los dos ajustes son por empresa (Configuración › Ajustes, grupo Auditoría; `docs/REFERENCIA_DE_AJUSTES.md`).
- La grabación tiene su propio consentimiento por reunión o llamada (sus flujos de siempre); aquí solo se suma la
  limitación.
- Una limitación por correo de una persona interna la saca también por su id.
- Las finalidades son un catálogo (`FINALIDADES`); la pantalla de consentimientos lee las suyas del servidor
  (`GET /api/v1/bi/gdpr/purposes`) y un propósito desconocido da 422 `rgpd_proposito_no_valido`.
- La decisión se calcula una vez por sesión de base de datos (petición o tarea): dos consultas pequeñas, sin caché entre
  peticiones; registrar un consentimiento o una limitación la recalcula en la misma sesión (`olvidar`).

## Dónde se aplica

**Analítica**

- Motor analítico (`analitica/sql/politica.py`): la ficha de la persona (`ana_v_personas`) no sale y su referencia en
  el resto de vistas (`columna_usuario` de `entidades.yaml`) se anonimiza a NULL. Los totales de las métricas cuentan
  las filas, pero no se pueden atribuir a la persona.
- Routers de BI de siempre (`analytics`, `analytics_extended`, `resources`, `resource_forecast`, `capacity`,
  `dashboard`, `bi_o365`): clase de ruta `RutaConRgpd` (`app/api/v1/ruta_rgpd.py`). Tras responder, quita de las listas
  JSON las filas con `user_id` / `usuario_id` de una persona fuera. Solo en lecturas (GET). Las lecturas operativas se
  marcan con `@uso_operativo`.
- Routers mixtos (`planificacion /workload`, `bookings /heatmap`, mesa de servicio `/groups/{id}/workload`):
  `RutaConRgpdSoloMarcadas`, que filtra solo las rutas marcadas con `@analitica_de_personas`.
- En origen, para que los recuentos no la incluyan: riesgo de agotamiento (`raci_service`, consulta y cálculo
  guardado), carga por agente del panel de asignación (`incident_assignment_service`), alerta inteligente
  `overloaded_users`, filas del PDF de informes programados y el CSV de ocupación por persona
  (`/exports/resources-csv`).
- Sin cambios, por decisión: el CSV de imputaciones es una exportación de registros (nómina, facturación), no
  analítica, y las pantallas de desempeño de RR. HH. son un proceso de RR. HH. con su propia base.

**IA**

- Contexto del chat (sección de equipo), herramientas del agente (`_personas`, `buscar_persona`) y candidatos del
  clasificador semántico: sin las personas fuera. Quien pregunta siempre ve lo suyo, porque tratar sus propios datos a
  petición propia no es la finalidad que se limitó.
- Tickets cuyo solicitante (interno por id, externo o cliente por correo) está fuera:
  - la auto-resolución devuelve el aviso `rgpd.ia_excluida` sin llamar al modelo;
  - el triaje se queda con las reglas;
  - la sugerencia de respuesta y el artículo KB desde el ticket dan 422 `rgpd_ia_excluida`.
- Portal: el chat de IA responde con el aviso `ia_rgpd_excluida` (en los 8 idiomas del portal); el asistente de
  autoservicio sigue sin modelo.
- Reuniones:
  - el análisis, las preguntas y la traducción no reciben las palabras de los participantes fuera;
  - con solo una transcripción plana no se pueden separar sus palabras, así que no se analiza (`rgpd_ia_excluida`);
  - el módulo heredado no analiza si alguien de la lista de participantes está fuera;
  - el resumen de llamadas quita los trozos de quien está fuera.
- Sin cambios: la IA sobre el contenido propio (voz, OCR de recibos, bot de Teams, cuaderno), porque es una acción de
  la propia persona.

**Grabación**

- En el asistente de reuniones, un participante limitado cuenta como un «no»: sus segmentos se tachan y su voz en la
  llamada no se transcribe ni se guarda.
- La transcripción por trozos de una llamada no se hace para quien está limitado.
- Llamadas con clientes del portal: no se puede proponer grabar, ni grabar o transcribir, si un cliente está limitado
  (409 `rgpd_grabacion_limitada`).
- Grabación y transcripción en el servidor de esas llamadas (PENDIENTE 51, 09-12-2026,
  [CHAT_DEL_PORTAL.md](../portal/CHAT_DEL_PORTAL.md) §12.1): se vuelve a comprobar la limitación de cada cliente
  justo antes de arrancar el egress de LiveKit (cuando ya consintieron todos). Si uno está limitado, 409
  `rgpd_grabacion_limitada`, no se graba nada y su respuesta no se guarda. Retirar el consentimiento para el egress
  al momento. Lo grabado es un documento del gestor (módulo `grabacion_portal`) con retención, bloqueo legal
  (`portal_call_server_recordings`), copia (`server_recordings`: audio con nombre, tamaño y huella, y el texto de la
  transcripción) y supresión con el bloqueo por delante. D6: lo clasificado por encima del tope de IA externa solo se
  transcribe con un STT local.

## Auditoría y minimización

Cada exclusión deja en la cadena HMAC la acción `RGPD_TRATAMIENTO_EXCLUIDO`:

- recurso `rgpd.tratamiento`, con la finalidad y el sitio;
- **cuántas** personas, filas o trozos se excluyeron, **nunca quiénes**;
- una entrada por sesión, finalidad y sitio, para no repetirla cuando una herramienta consulta varias veces.

Multitenant: todo va por la empresa de la sesión o la que se pasa.

## Pruebas

`tests/test_rgpd_tratamiento_7b.py` cubre la regla, el motor, la clase de ruta y sus marcas, los filtros en origen, el
bloqueo por ticket, las reuniones y los textos en sus idiomas.
