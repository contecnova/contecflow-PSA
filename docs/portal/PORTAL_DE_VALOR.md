# Portal de valor (PENDIENTE 76, bloques 1 a 4)

**Fecha:** 13-12-2026. **Propuesta:** [`docs/propuestas/PORTAL_DE_VALOR.md`](../propuestas/PORTAL_DE_VALOR.md). Los bloques
5, 6 y 7 de la propuesta van aparte. Depende del FDE ([`docs/FDE.md`](../FDE.md), migración 313): usa sus resultados
publicados, despliegues y necesidades de producto tal cual, sin duplicarlos.

El portal del cliente deja de ser solo de servicio: el cliente entra porque ve lo conseguido, decide (aprueba y firma),
paga, sabe cómo está su servicio y su proyecto, pregunta por su cuenta y vota lo que necesita.

## 1. Piezas

| Pieza | Dónde |
|---|---|
| Migración | `alembic/versions/330_portal_de_valor.py` (ida y vuelta; tablas con `organization_id`, RLS y numeración `INF-`, `APC-`, `PAG-`) |
| Modelos | `app/models/portal_valor.py`: `InformeEjecutivo`, `DestinatarioDeInforme`, `AprobacionDelCliente`, `PagoDelPortal`, `VotoDelPortal`; columnas nuevas en `maintenance_windows` (cliente, despliegue, visible, impacto, nota), `risks` (`visible_en_portal`, `descripcion_cliente`), `deliverables.demo_url` y `approval_decisions.approver_client_user_id` |
| Servicios | `app/services/portal_valor/` (`portada`, `informes`, `aprobaciones`, `facturas`, `pasarelas`, `estado`, `proyecto`, `asistente`, `votos`, `equipo`, `tareas`, `comun`) y `app/services/approval_engine/externo.py` |
| API del cliente | `app/api/v1/endpoints/portal_valor.py`, prefijo `/api/v1/portal/valor`, sesión del portal (`get_current_client`) |
| API del equipo | `app/api/v1/endpoints/portal_valor_equipo.py`, prefijo `/api/v1/portal-valor`, capacidad `fde.trabajo` y solo las cuentas que la persona ve (`fde.comun.clientes_visibles`/`exigir_cuenta`) |
| Portal | `frontend/src/pages/portal-client/`: `PortalValor`, `PortalAprobaciones`, `PortalFacturas`, `PortalEstado`, `PortalProyectoEnVivo`, `PortalAsistenteCuenta`, `PortalVotaciones` y `portalValorApi.ts`; claves `pv.*` en los 8 diccionarios del portal |
| Equipo | `/fde?pestana=portal` (`frontend/src/components/fde/PortalFde.tsx`, `services/api/portalValorEquipo.ts`); claves `pve.*` en es/en/zh |
| Tarea | `app.worker.portal_valor` cada hora (minuto 15): informes del mes, envío programado, avisos de votos entregados y purgas |
| Ajustes | grupo en vivo `portal_valor` (10 claves, [`REFERENCIA_DE_AJUSTES.md`](../REFERENCIA_DE_AJUSTES.md)) |
| Textos de salida | `app/services/textos_de_salida_portal_valor.py` (PDF, correos y avisos en los 8 idiomas; avisos al equipo en es/en/zh) |
| Demo | `app/db/seed_parts/historia/p71_portal_valor.py` (orden 71) |

En el menú del portal: «Lo conseguido» (Resumen), «Proyecto en vivo», «Aprobaciones» y «Votaciones» (Entrega), «Estado
del servicio» y «Pregunta a tu cuenta» (Soporte); «Facturas» amplía la sección de siempre. Los avisos llevan a cada
sección con `?seccion=` (`valor`, `aprobaciones`, `invoices`, `estado`, `proyecto`, `votaciones`, `asistente_cuenta`).

## 2. Permisos del usuario del portal

Los de siempre de `client_users`, que el servidor exige (la pantalla solo los refleja):

| Permiso | Qué abre |
|---|---|
| ninguno especial | portada (sin dinero), informes publicados, estado, proyecto (sin presupuesto), asistente (sin gasto ni facturas), votar |
| `can_view_budget` | ahorro y ROI de la portada, cobro, previsión y pago de facturas, presupuesto del proyecto, herramientas de gasto y facturas del asistente, importe de las aprobaciones |
| `can_approve_deliverables` | firmar aprobaciones y elegir los destinatarios del informe |

Todo se acota a la **empresa cliente** del usuario (`client_org_id`) y, en los proyectos, a los suyos
(`get_project_ids()`); lo de otra empresa responde 404. Cada lectura con dato sensible y cada escritura deja rastro en
la cadena `audit_logs` (`comun.auditar_cliente`, actor = usuario del portal).

## 3. «Lo que hemos conseguido juntos» (portada)

`GET /portal/valor/portada`. Solo los resultados que el FDE publica (`valor_resultados.publicado_en_portal`): indicador,
partida, objetivo, real (última medición), progreso y su serie. Indicadores calculados solo con lo publicado:

- **% de objetivos cumplidos** entre los vivos.
- **Tiempo hasta el primer valor**: días desde la primera asignación FDE de la cuenta hasta la primera medición que
  alcanza su objetivo.
- **Ahorro anual y ROI acumulado** (solo con `can_view_budget`): ROI = (ahorro de los conseguidos − coste de los
  proyectos del cliente, el cálculo único del FDE) / coste. Sin ahorro conseguido no se calcula.

Además, lo pendiente: aprobaciones, facturas por pagar, semáforo del servicio y último informe.

## 4. Informe ejecutivo mensual

1. **Borrador**: el día `PORTAL_INFORME_DIA_PREPARACION` (por defecto 3; 0 = solo a mano) la tarea prepara el del mes
   anterior de cada cuenta con proyectos; el FDE puede prepararlo o rehacerlo a mano mientras sea borrador
   (`POST /portal-valor/informes`; publicado → 409 `portal_informe_ya_publicado`).
2. **Cifras** (`datos_del_mes`, foto guardada en el informe): valor publicado, servicio (incidencias resueltas, a tiempo
   según SLA, abiertas) y proyecto (avance, horas del mes, hitos cumplidos y próximos).
3. **Texto**: lo redacta la IA de la ruta `portal_valor` del AI Hub (modelo del catálogo, IA agnóstica; tope de tokens
   `PORTAL_INFORME_MAX_TOKENS`) en el idioma del cliente; sin IA, o si la IA falla o está bloqueada por RGPD, una
   plantilla en ese idioma. `motor` dice cuál.
4. **Revisión del FDE**: corrige el texto (`PUT …/texto`), ve el PDF y publica (`POST …/publicar`). El PDF lleva la
   marca de la empresa (`_pdf_marca`), se guarda **siempre** por `app/services/s3_service.py` con su huella SHA-256.
5. **Publicación**: el cliente lo ve ya (aviso en su campana); el correo sale desde `PORTAL_INFORME_HORA_ENVIO` a los
   destinatarios activos con un **enlace firmado** (JWT con `kid`, tipo `portal_informe`, empresa y huella del PDF) que
   caduca a los `PORTAL_INFORME_ENLACE_DIAS`. El enlace no necesita sesión y se resuelve **en la empresa del enlace**;
   si caducó, se retiró o el PDF cambió, 410 `portal_enlace_caducado`.
6. **Retirar** (`POST …/retirar`): deja de verse en el portal; el enlace deja de valer.

**Destinatarios**: los elige el cliente con `can_approve_deliverables` (`POST/DELETE /portal/valor/informes/destinatarios`).
La baja es lógica (`activo = false`) y se borra a los `PORTAL_DESTINATARIOS_RETENCION_DIAS`, salvo bloqueo legal.

## 5. Aprobaciones con firma, facturas y pagos

### 5.1 Aprobaciones (motor común con aprobador externo)

- El FDE pide la aprobación (`POST /portal-valor/aprobaciones`: tipo `presupuesto`, `cambio_alcance`, `hito`, `acta` o
  `pase_produccion`; proyecto, importe y fecha límite opcionales). Se crea la ficha `APC-` y una solicitud del
  **motor de aprobaciones común** (`approval_engine.requests.create_approval_request`, tipo de entidad
  `portal_aprobacion`) con el flujo por defecto de la empresa (`asegurar_flujo`: un paso con aprobador tipo
  **`cliente`**, plazo de 14 días).
- El tipo de aprobador `cliente` es nuevo en el motor (`approval_engine/externo.py`, `diagrama.APROBADORES`): el aviso
  va a la campana del portal de los usuarios de esa empresa con permiso de aprobar, no a un usuario interno.
- El cliente decide en su bandeja (`POST /portal/valor/aprobaciones/{codigo}/decision`) con **firma**: nombre,
  cargo, nota (obligatoria para rechazar) y aceptación expresa (`acepto: true`). Se guarda la firma (huella SHA-256
  del contenido, fecha, IP y agente; IP y agente no se devuelven al cliente) y, si la aprobación lleva documento, se
  registra como sobre firmado en `esign`. La decisión entra en el motor como `ApprovalDecision` con
  `approver_client_user_id` y lo cierra por sus caminos de siempre (`_apply_approved_decision`/`_apply_rejected_decision`).
- Sin permiso → 403 `portal_sin_permiso`; ya decidida o de otra empresa → error; doble voto → `voto_ya_emitido`.
- Quien la pidió recibe el aviso en su idioma. El FDE puede retirar una pendiente (cierra la solicitud del motor como
  cancelada).

### 5.2 Facturas y cobro

`GET /portal/valor/facturas` (con `can_view_budget`): facturas emitidas de la empresa (por cliente o por sus proyectos)
con su **estado de cobro** (`pendiente`, `vencida` con días, `pagada`), resumen por moneda (pendiente, vencido, pagado
este año), **previsión** (hitos con importe aún sin facturar) y si hay pago online. PDF por `GET …/facturas/pdf` (el
generador de facturas de siempre; la descarga queda auditada). Sin `can_view_budget`, la sección sigue siendo la
revisión de siempre (aprobar o rechazar facturas).

### 5.3 Pago online (pasarela configurable)

`PORTAL_PASARELA_DE_PAGO`: vacío (Stripe si está configurado; si no, sin pago online), `stripe` o `doble`.

- Interfaz `Pasarela` (`portal_valor/pasarelas.py`) con `PasarelaStripe` (Checkout del `stripe_service` de siempre) y
  `PasarelaDoble` (de pruebas, sin credenciales; **rechazada en producción**: 403 `portal_pasarela_de_pruebas`).
- `POST /portal/valor/facturas/pagar?numero=` crea un pago `PAG-` en curso y devuelve la URL de la pasarela. La
  confirmación llega por el **webhook** de la pasarela (`payments_service` marca la factura pagada y llama a
  `facturas.cobro_confirmado`); con el doble, al volver (`?pago_doble=PAG-…` → `POST /portal/valor/pagos/{codigo}/confirmar`).
- La plataforma nunca ve datos de tarjeta.

## 6. Página de estado privada

`GET /portal/valor/estado`: despliegues del cliente (`cliente_despliegues` del FDE) con semáforo (`activo` verde,
`degradado` ámbar, `caido` rojo; con un mantenimiento en curso, «mantenimiento»); disponibilidad de los últimos
`PORTAL_DISPONIBILIDAD_DIAS` = 1 − tiempo con alguna incidencia crítica (P1) abierta / periodo (los tramos solapados
cuentan una vez); incidencias abiertas con su resolución estimada (SLA de siempre; solo número, título, prioridad y
estado); mantenimientos visibles (de la cuenta, de uno de sus despliegues o generales), próximos y en curso, e historial.
El FDE anuncia y cambia los mantenimientos desde `/fde?pestana=portal`.

## 7. Proyecto en vivo

`GET /portal/valor/proyecto`, por proyecto visible:
- **Roadmap** en tres columnas (entregado, en curso, próximo) con entregas e hitos, y la **demo** de cada entrega
  (`deliverables.demo_url`, solo http/https, la pone el FDE).
- **Presupuesto** (con `can_view_budget`): horas previstas frente a consumidas, por fase, y **previsión al cierre** =
  consumidas / avance (avance por horas estimadas de las tareas hechas; < 5 % de avance → lo previsto); contrato frente
  a facturado.
- **Riesgos en lenguaje de negocio**: solo los que el equipo marca visibles **con** texto para el cliente
  (`descripcion_cliente`), abiertos, con su nivel. Nunca el texto interno.

## 8. Asistente de la cuenta

`POST /portal/valor/asistente`. Responde a preguntas sobre la cuenta **solo** con herramientas de lectura acotadas a la
empresa del usuario y a sus permisos: `cuenta_incidencias`, `cuenta_gasto` (presupuesto), `cuenta_decisiones` (de las
reuniones), `cuenta_aprobaciones`, `cuenta_facturas` (presupuesto) y `cuenta_valor`. Son herramientas MCP
(`mcp_herramientas.Herramienta`, argumentos validados) con su política en `POLITICAS_DEL_PORTAL` (falla cerrado).

- La IA (ruta `portal_valor`, tope `PORTAL_ASISTENTE_CUENTA_MAX_TOKENS`) elige herramientas y redacta con sus datos.
- Sin IA responde «reglas»: tarjetas de datos de incidencias, aprobaciones y valor, sin texto inventado.
- Si pide algo nuevo, **propone** una petición (acción pendiente del asistente del portal de siempre); se crea solo si
  el cliente la confirma (`…/confirmar`; `…/cancelar` la descarta).
- Cada pregunta queda auditada (herramientas usadas, motor y si propuso algo); el texto de la pregunta no se guarda.

## 9. Votación de peticiones

`GET /portal/valor/votaciones` y `POST …/votaciones/{codigo}/voto` (pone o quita): peticiones de los proyectos de la
empresa (sin las rechazadas). Un voto por persona y petición; no se vota una entregada. Los votos suben el peso de la
**necesidad de producto** del FDE que agrupa esas peticiones: peso × (1 + votos × `PORTAL_VOTOS_PESO`)
(`fde/campo.py`). Al entregarse, quien votó recibe un aviso (una vez). Retención: `PORTAL_VOTOS_RETENCION_DIAS` tras
cerrarse la petición, salvo bloqueo legal.

**Ficha de la petición** (14-12-2026): `GET …/votaciones/{codigo}`; en pantalla, al pulsar la fila (ratón o teclado).
Trae la explicación entera (la lista la corta a 400 caracteres), la justificación de negocio, el área, la prioridad,
el estado, los votos y la respuesta del equipo con la entrega estimada en semanas; se vota desde la propia ficha.
Mismo alcance que la lista (proyectos de la empresa, sin rechazadas; otra empresa → 404). Las **horas y el coste
estimados solo los ve quien hizo la petición**, como en «Solicitudes y cambios». Nunca sale quién la pidió ni quién
votó. Solo lectura: sin escrituras ni rastro nuevo en la auditoría. En la demo, tanto las peticiones del portal como las de campo
(FDE) traen explicación, justificación y área.
La misma ficha (`frontend/src/pages/portal-client/FichaDePeticion.tsx`) se abre con «Ver ficha» en cada tarjeta
de «Solicitudes y cambios» (allí con los datos que ya trae la lista de peticiones propias).

## 10. Lado del equipo (`/fde?pestana=portal`)

Con la cuenta elegida: **informes** (preparar el de un mes, revisar, corregir, vista previa, publicar, retirar),
**aprobaciones** (pedir y retirar, con la firma y fecha de cada decisión) y **lo que ve el cliente** (mantenimientos,
riesgos visibles con su texto y demos de entregas).

### Todo se abre (PENDIENTE 88, 17-12-2026)

- **Cliente**: los indicadores llevan a su sección; la solicitud de aprobación se lee entera antes de firmar, con quién la
  pidió y, después, quién la aprobó; hitos y entregables abren su ficha. Se envía la **descripción del entregable**; la del
  hito no, porque puede ser texto interno. Las incidencias propias se abren en Soporte; las de otras personas, en texto.
- **Equipo** (`/client-portal`, `clientes.gestionar`): sesiones UAT y documentos se editan hasta que el cliente los firma
  (`PATCH /portal/uat/{id}`, `PATCH /portal/documents/{id}`; 409 si ya están firmados); un documento se retira y se vuelve a
  publicar; la respuesta a una petición se corrige mientras el cliente no decida.
- **Enlaces de seguimiento**: el estado público de un proyecto (`/portal/view/:token`) se crea, copia y revoca en su
  pestaña. La dirección solo se enseña al crearla.

## 11. GRC, RGPD y privilegios

- **Auditoría**: todo cambio (y la descarga del PDF de una factura) a `audit_logs` con su actor (usuario interno o del portal).
- **RGPD**: votos (`client_user_id`), destinatarios (correo y nombre), pagos (`client_user_id`) y firmas (nombre, cargo,
  IP) son datos personales de usuarios del cliente. Entran en la copia genérica del art. 15/20
  (`rgpd_cobertura`, por sus columnas de persona) y en la supresión de siempre. Retención en ajustes y **bloqueo legal**
  (`app/db/bloqueo_legal.py`: tipos `portal_votos` y `portal_informe_destinatarios`). La IA pasa por
  `rgpd_tratamiento.bloqueado` antes de cada llamada.
- **Privilegios**: el cliente solo ve lo de su empresa (404 si no) y lo que sus permisos abren; el equipo, solo sus
  cuentas (`fde.trabajo`; con `fde.gestionar`, todas). El enlace firmado del informe no da acceso a nada más que a ese
  PDF. La pasarela de pruebas no funciona en producción.

## 12. Procesos BPM

`portal_client_approval`, `portal_online_payment`, `portal_executive_report` y `portal_request_voting`
([`docs/BPM.md`](../BPM.md), catálogo `bpmn_process_service.PROCESS_CATALOGUE`, módulos `portal` y `portal-valor`).

## 13. Demo (p71)

Para cada cliente con proyectos y usuarios del portal: informes mensuales desde su primer proyecto (el último mes en
borrador), destinatarios, aprobaciones con firma a lo largo de los años (las recientes pendientes) con su solicitud y
decisión en el motor, pagos online de facturas pagadas (2 años), mantenimientos (y uno próximo), riesgos visibles con
texto de negocio, demos de entregas, de 3 a 6 peticiones del portal (origen `portal`) y sus votos. Medido en un PostgreSQL vacío sembrado entero el 13-12-2026:
8.038 informes, 279 destinatarios, 2.967 aprobaciones (47 pendientes) y 244 pagos; el paso de peticiones y votos,
repetido después en esa base, creó 618 peticiones y 341 votos.
