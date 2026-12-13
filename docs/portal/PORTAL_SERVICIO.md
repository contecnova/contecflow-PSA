# Portal de servicio del cliente — bloques 5 y 6 (PENDIENTE 76)

Diseño: [docs/propuestas/PORTAL_DE_VALOR.md](../propuestas/PORTAL_DE_VALOR.md). Bloques 1-4: [PORTAL_DE_VALOR.md](PORTAL_DE_VALOR.md).
Formación del portal (bloque 7): [FORMACION_DEL_PORTAL.md](FORMACION_DEL_PORTAL.md). Almacenamiento: [ALMACENAMIENTO.md §5 bis](../ALMACENAMIENTO.md).

Migración `340_portal_alertas_formacion_y_autoservicio` (cabeza única, tras la 350). Código: `app/services/portal_servicio/`,
rutas `app/api/v1/endpoints/portal_servicio.py` (portal, `/api/v1/portal/servicio/*`, sesión del portal) y
`portal_servicio_equipo.py` (equipo: `/portal-alertas`, `/formacion-portal`, `/portal-autoservicio`). Demo:
`app/db/seed_parts/historia/p72_portal_alertas_formacion.py` (ORDEN 72).

## 1. Bloque 5: autoservicio y servicio

| Pieza | Portal (sección `?seccion=`) | Equipo | Detalle |
|---|---|---|---|
| Documentación viva | `documentacion` | `/portal-autoservicio` › Comentarios | documentos visibles del portal y actas de sus reuniones, versiones, descarga por URL firmada, búsqueda semántica (`conocimiento.buscar`, fuentes del portal, con citas) y comentarios con respuesta del equipo |
| Reuniones | `reuniones` | `/portal-autoservicio?pestana=agenda` | agenda (reuniones del cliente, decisiones y tareas de las actas, que pasan a petición), reservas en huecos libres del equipo asignado (FDE y PM; `PORTAL_RESERVAS_*`); al confirmarla se crea la reunión (`ai_meetings`, origen `portal`) y se reutiliza la grabación y el acta de siempre |
| Autoservicio | `autoservicio` | `/portal-autoservicio` › Peticiones | papeles (`PORTAL_PAPELES`: administrador, usuario clave, responsable de formación), alta y baja de usuarios (con su SSO si la empresa lo tiene), catálogo de servicios con precio y plazo, horas y bolsas; **aprobación interna del cliente** por otro administrador (quien pide no aprueba; sin administradores va directa al equipo; `PORTAL_AUTOSERVICIO_IMPORTE_SIN_APROBACION`) |
| Adopción y comparativa | `autoservicio` › Adopción | — | % de cuentas activas en `PORTAL_ADOPCION_DIAS`; comparativa **anónima** con el mismo sector (mediana y cuartiles) solo con `PORTAL_COMPARATIVA_MINIMO` empresas o más |
| Integraciones | `integraciones` | — | Teams, Slack o webhook firmado (`X-Contecflow-Firma`, HMAC), URL validada contra SSRF (`validate_outbound_url`); claves de API `cfp_…` (solo se guarda la huella; se ve una vez) para `GET /api/v1/portal/servicio/api/exportar` con `X-Api-Key`; exportación JSON/CSV (peticiones, alertas agregadas, formación por curso) |
| Cumplimiento | `cumplimiento` | — | SLA de 12 meses, **certificado de SLA** mensual en PDF con huella SHA-256 auditada, evidencias de alertas (CSV) y de formación (PDF/CSV), retención y enlace a «Mis datos» |
| Marca blanca | todo el portal | Configuración › Marca | `GET /marca` (logotipo, colores y nombre de la empresa proveedora si el cliente no tiene los suyos) |
| Primer acceso guiado | portada | — | 5 pasos marcables (`idioma`, `avisos`, `formacion`, `alertas`, `documentacion`) y «lo que te espera» para que nada salga vacío |
| PWA y notificaciones | portada | — | suscripción push del portal (`portal_push`, clave VAPID de `collaboration._push`); los avisos de la campana también van por push; `sw.js` abre `?seccion=` |
| Modo demostración | — | `/portal-autoservicio` › Demostración | con `PORTAL_MODO_DEMO` y solo fuera de producción: el equipo abre el portal como un cliente de demo (cookie del portal, auditado) |

## 2. Bloque 6: centro de alertas

Circuito obligatorio (proceso `portal_security_alert`):

1. **Redacción** (`portal.alertas.gestionar`): tipo, gravedad, idioma, título, cuerpo, pasos, enlaces, vigencia, si pide
   «medida aplicada», curso vinculado y destino: `todos`, `clientes`, `afectados` (productos de la CMDB instalados
   —`sw_instances`— o despliegues FDE activos), `rol` (papeles del portal) o `personas`.
2. **Traducción** a los 8 idiomas del portal (`traduccion.servicio`, canal `portal`), corregible.
3. **Revisión**: abre la solicitud del motor común (`approval_engine`, tipo `portal_alerta`) si la empresa tiene flujo;
   si no, avisa a quien tiene `portal.alertas.aprobar`.
4. **Aprobación con SoD**: quien la redactó o envió no la aprueba (`exigir_que_no_sea_suyo`); rechazada vuelve a borrador.
5. **Publicación** (solo aprobada): acuses por destinatario, **banner** (las críticas vigentes sin leer), **campana**
   (`notifications`), **sección** `alertas`, push e integraciones del cliente; reglas de formación por alerta.
6. **Acuses** «leída» y «medida aplicada» (con nota); **seguimiento** en el back por cliente y persona; reenvío a mano
   o automático una vez a las críticas sin leer (`PORTAL_ALERTAS_REENVIO_DIAS`); caduca a su fin o se retira.

**Fuentes automáticas** (opcionales, `PORTAL_ALERTAS_FUENTES=nvd,cert`; `alertas_fuentes.py`): NVD API 2.0 con CVSS ≥
`PORTAL_ALERTAS_CVSS_MINIMO` (sus CPE se cruzan con `sw_products` para **proponer** los afectados) y RSS de un CERT
(sin DTD ni entidades). **Solo crean borradores** sin autor (`automatica`); nunca llegan al cliente sin aprobar. No se
repiten (`fuente_ref`). Se leen cada `PORTAL_ALERTAS_FUENTES_HORAS` desde el worker (`app.worker.portal_servicio`, a
los :25 de cada hora).

## 3. Privilegios

| Capacidad | Roles | Qué abre |
|---|---|---|
| `portal.alertas.gestionar` | admin, PM, jefe | redactar, enviar, publicar, retirar, reenviar, seguimiento |
| `portal.alertas.aprobar` | admin | aprobar o rechazar (además del SoD) |
| `formacion.gestionar` | admin, RRHH | formación del portal (y la interna, como antes) |
| `clientes.gestionar` | gestores | peticiones, reservas, comentarios y modo demostración |

En el portal: el cliente solo ve su empresa; los papeles `administrador` (usuarios, integraciones, claves, aprobar
peticiones) y `responsable_formacion` (formación del equipo, evidencias) acotan lo demás. 24 rutas de escritura del
equipo con guarda (`RUTAS_ESPERADAS` 1646 → 1670); las del portal van con su sesión.

## 4. Auditoría, RGPD y retención

- **Auditoría** (cadena HMAC): crear, editar, traducir, enviar, aprobar/rechazar (con SoD), publicar, retirar, reenviar,
  acuses del cliente, peticiones y su resolución, papeles, reservas, comentarios, integraciones, claves, exportaciones,
  certificados de SLA (con huella) y la sesión de demostración. Las fuentes automáticas firman como «fuente automática».
- **RGPD**: `portal_servicio/rgpd.py` entra en la copia («Mis datos») y la supresión de `cab_service/gdpr.py`.

| Dato personal | Tabla | Retención | Bloqueo legal |
|---|---|---|---|
| Acuses de alertas | `portal_alerta_acuses` | `PORTAL_ALERTAS_ACUSES_RETENCION_DIAS` tras caducar/retirar | `portal_alerta_acuses` |
| Comentarios | `portal_doc_comentarios` | `PORTAL_COMENTARIOS_RETENCION_DIAS` | `portal_doc_comentarios` |
| Avance, notas y certificados | `training_enrollments`, `user_certifications` | `PORTAL_FORMACION_RETENCION_DIAS` tras archivar la cuenta | `portal_formacion`, `portal_formacion_certificados` |
| Peticiones, reservas, papeles, primer acceso, push | sus tablas | con la cuenta; la supresión desvincula las peticiones (son de la empresa) | — |

## 5. Ajustes

Grupo `portal_servicio` (en vivo, por empresa; [REFERENCIA_DE_AJUSTES.md](../REFERENCIA_DE_AJUSTES.md)): 21 claves
`PORTAL_*` (alertas, formación, papeles, autoservicio, reservas, comentarios, adopción, comparativa, modo demo).

## 6. Pruebas

`tests/test_portal_servicio_p76.py`: circuito de la alerta con SoD y acuses, aislamiento entre empresas, formación con
SoD → certificado PDF, autoservicio, SSRF y clave de API, fuente NVD (solo borrador, sin repetir), límites del almacén
local y registro de retenciones.
