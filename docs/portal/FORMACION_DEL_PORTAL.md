# Formación del portal — bloque 7 (PENDIENTE 76)

Resto del portal: [PORTAL_SERVICIO.md](PORTAL_SERVICIO.md). Proceso BPM `portal_training_assignment` ([BPM.md §27](../BPM.md)).

## 1. Modelo

Se **amplía** la formación existente (`app/models/training.py`), sin tablas paralelas:

- `training_courses`: `destinatario` (`interno` | `portal`), `codigo` (`CUR-0001`), `tipo_contenido` (curso, documento,
  presentación, vídeo, enlace, cuestionario, ruta), idioma, nivel, etiquetas, versión, caducidad, `estado_publicacion`
  (borrador → aprobado → publicado → retirado), fichero en el almacén (`contenido_clave`, nombre, MIME, SHA-256),
  `cuestionario` (`{preguntas:[{texto, opciones, correcta}]}`), `ruta` (códigos en orden), certificado y validez,
  quién lo creó, aprobó y publicó.
- `training_enrollments`: `user_id` admite nulo; `client_user_id`/`client_id` para el usuario del portal (única por
  curso y persona), asignación, obligatoria, plazo, avance, posición del visor, intentos, completado, recordado.
- `user_certifications`: `client_user_id`, `client_id`, `course_id`, PDF en el almacén (`pdf_clave`, `pdf_sha256`);
  el código `CER-0001` va en `cert_id`.
- Nuevas: `portal_formacion_asignaciones` (nivel `todos` | `cliente` | `rol` | `persona`, obligatoria con
  `plazo_dias` o `plazo`, origen manual/regla/alerta) y `portal_formacion_reglas` (eventos `alta_usuario`, `alerta`
  —opcionalmente de un tipo— y `despliegue`).

La formación interna (`/training`, `training_service`) no ve lo del portal (filtra `destinatario = interno` y
`client_user_id` nulo), ni las métricas de formación.

## 2. Circuito

1. Contenido (`formacion.gestionar`) y fichero subido por `s3_service` (URL firmada al verlo; vídeo incluido).
2. **Aprobación por otra persona** (quien lo creó no aprueba) y publicación; editar lo devuelve a borrador; nueva
   versión y retirada.
3. **Asignación en 4 niveles**, recomendada u obligatoria con plazo; se materializa en inscripciones (y las altas nuevas
   cada día a las 6:00). Reglas: alta de usuario, alerta publicada (por tipo) y despliegue FDE.
4. **Mi formación** (sección `formacion`): pendientes, recomendadas, completadas y certificados; **visor** (vídeo con
   posición, PDF/presentación por página, enlace, cuestionario sin enviar la respuesta correcta, ruta con pasos).
5. **Cuestionario**: nota y aprobado con `PORTAL_FORMACION_APROBADO_PCT`; aprobado → **certificado** PDF `CER-` con la
   marca, validez del curso o `PORTAL_FORMACION_CERTIFICADO_MESES`; caducado → se vuelve a asignar.
6. **Recordatorios** `PORTAL_FORMACION_RECORDATORIO_DIAS` antes del plazo; el **responsable de formación** del cliente
   (papel `responsable_formacion`) ve a su equipo y recibe las vencidas.
7. **Informe por cliente** en el back (resumen, por curso, por persona, adopción) en CSV y PDF; evidencia de formación
   para el cliente en Cumplimiento.

## 3. GRC

Auditoría de cada paso (crear, editar, subir, aprobar, publicar, asignar, quitar, reglas, completar, certificado).
RGPD: avance, notas y certificados en la copia y la supresión (`portal_servicio/rgpd.py`); retención
`PORTAL_FORMACION_RETENCION_DIAS` para cuentas archivadas con bloqueo legal (`portal_formacion`,
`portal_formacion_certificados`). Privilegios: `formacion.gestionar` (admin y RRHH); opciones de destino propias
(`GET /formacion-portal/opciones`) para no depender del permiso de alertas.

## Cambiar el plazo (17-12-2026, PENDIENTE 88)

`PATCH /formacion-portal/asignaciones/{clave}` con días o con una fecha, no las dos; sin ninguna, sin plazo. Cambia también el de
quien aún no la ha terminado, reinicia su recordatorio y queda auditado con el plazo anterior. Los días cuentan desde que se
asignó a cada persona, no desde hoy. Quien ya la terminó no cambia. Guarda: `formacion.gestionar`.
