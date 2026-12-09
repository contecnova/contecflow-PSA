# Conectores del marketplace con código (PENDIENTE 42, 09-12-2026)

Decisión del usuario (09-12-2026): los 7 conectores que el catálogo prometía sin código no bastaba con retirarlos
(primera parte, migración 277): se han programado de verdad, y Salesforce hace salida y bidireccional. La migración
**279** los devuelve al catálogo (`is_certified`: tienen código y test) en las bases ya sembradas.

Código: `app/services/conectores_marketplace/` (`base.py`, `http.py`, `oauth.py`, `sincronizacion.py`, `rgpd.py` y
un módulo por proveedor en `proveedores/`); Salesforce en `app/services/salesforce_service.py`. Pantalla:
**Enterprise › Mercado de conectores** (`frontend/src/pages/EnterpriseMarketplace.tsx`, kit de componentes).

## Qué hace cada uno

| Conector | API oficial | Autenticación | Trae (entidades) | Sentidos |
|---|---|---|---|---|
| SAP S/4HANA (`sap_s4`) | OData v2: `API_BUSINESS_PARTNER/A_Customer`, `API_BILLING_DOCUMENT_SRV/A_BillingDocument`, `API_JOURNALENTRYITEMBASIC_SRV/A_JournalEntryItemBasic` | Usuario de comunicación (básica) u OAuth 2.0 `client_credentials` contra la `token_url` | clientes, facturas, asientos | entrada |
| Oracle NetSuite (`netsuite`) | SuiteTalk REST, SuiteQL (`/services/rest/query/v1/suiteql`, `Prefer: transient`) | TBA (OAuth 1.0a HMAC-SHA256, `realm` = cuenta) u OAuth 2.0 con refresh token | clientes, facturas (`CustInvc`), asientos (`Journal`) | entrada |
| Workday (`workday`) | REST `ccx/api/v1/{tenant}/workers` y `absenceManagement/v1/{tenant}/workers/{id}/timeOffDetails` | OAuth 2.0 refresh token del «API Client for Integrations» (`ccx/oauth2/{tenant}/token`) | personas, ausencias | entrada |
| BambooHR (`bamboohr`) | `employees/directory`, `time_off/requests` | Clave de API por HTTP Basic | personas, ausencias aprobadas | entrada |
| Greenhouse (`greenhouse`) | Harvest API `jobs`, `candidates` (paginación `Link`) | Clave de Harvest por HTTP Basic | vacantes abiertas, candidatos | entrada |
| Azure DevOps (`azure_devops`) | WIQL + `workitemsbatch` (lotes de 200), `git/repositories` | PAT por HTTP Basic | elementos de trabajo, repositorios | entrada |
| Google Workspace (`google_workspace`) | Admin SDK Directory `users`, Calendar `events`, Drive `files` (solo metadatos) | Cuenta de servicio con delegación de dominio (JWT RS256), solo lectura | usuarios, eventos, archivos | entrada |
| Salesforce (`salesforce`) | REST `query` (con `nextRecordsUrl`), `sobjects/Opportunity` | Token de acceso; con `refresh_token` + `client_id` se renueva solo | oportunidades | entrada, salida, bidireccional |

Los 7 de `proveedores/` son **solo de entrada**: lo que leen de RR. HH., ERP, DevOps o Google es la fuente de verdad;
instalar con `outbound` o `bidirectional` da 422 (`sentidos_del_conector`).

## Credenciales (por empresa, nunca en código ni en `.env`)

La configuración entera de cada instalación (con sus secretos y los tokens renovados) va cifrada al almacén común de
credenciales (`integration_credentials`, proveedor `conexion.marketplace`, clave `config`, una por instalación), con su
rastro (`settings_audit`). `GET …/config` devuelve los campos no secretos y, de cada secreto, solo si está puesto; un
secreto vacío al guardar conserva el guardado. Cambiar una credencial descarta el token guardado.

Del `.env` solo salen las direcciones públicas de cada API y los límites (`CONECTOR_*`,
[REFERENCIA_DE_AJUSTES](../REFERENCIA_DE_AJUSTES.md)).

## Tokens, reintentos, límites de ritmo y errores

- **Tokens** (`oauth.py`): se guardan con su caducidad y se renuevan al faltar 60 s o tras un **401** (una vez); si el
  proveedor rota el `refresh_token` (Workday, NetSuite, Salesforce con rotación), se guarda el nuevo.
- **Reintentos** (`http.py`): 429, 502, 503, 504 y fallos de red o de tiempo, hasta `CONECTOR_REINTENTOS`.
- **Límite de ritmo**: `Retry-After` se respeta hasta `CONECTOR_ESPERA_MAXIMA_SEGUNDOS`; sin cabecera, 1, 2, 4… s.
- **Errores con código** (`ErrorDeConector`): `AUTH_FAILED`, `FORBIDDEN`, `NOT_FOUND`, `RATE_LIMITED`, `TIMEOUT`,
  `NETWORK`, `BAD_RESPONSE`, `BAD_CREDENTIALS`, `SERVER_ERROR`, `BAD_REQUEST`, `CONFLICT`, `URL_NOT_ALLOWED`; la
  pantalla los traduce (`pagina_ent.mk_err_*`, es/en/zh). Nunca se devuelve el token ni la cabecera de autorización.
- **SSRF**: toda llamada sale por `cliente_httpx` (IP conectada validada, también en redirecciones), con HTTPS
  obligatorio; la paginación por `Link`/`nextRecordsUrl` solo sigue URLs del mismo origen.

## Sincronización

`POST /integrations/instances/{id}/sync` (con cola: 202 y el resultado en el estado de la instalación). Por entidad:

1. lee la fuente (tope `CONECTOR_MAX_PAGINAS` × `CONECTOR_TAM_PAGINA`; si se corta, aviso `TRUNCATED`);
2. guarda en `registros_de_conector` (una fila por objeto, clave `instalación + entidad + id externo`); con la misma
   **huella** no se escribe;
3. **personas**: se casan con su usuario de contecflow por el correo (`user_id`);
4. **clientes** (SAP, NetSuite): se concilian con `clients` por NIF o, si no, por nombre; los que faltan se crean si la
   instalación lo permite (`crear_clientes`, «sí» por defecto), cada uno con su `audit_log` `CREATE client`;
5. lo que la fuente **ya no tiene** se borra, solo si la lectura de esa entidad fue completa y salvo **bloqueo legal**.

Un fallo en una entidad no para las demás (estado `partial`). La tarea `conectores_marketplace_programados` (cada hora)
sincroniza según `sync_frequency`: `hourly`/`realtime` cada hora, `daily` cada día, `manual` nunca.

## Salesforce: salida, bidireccional y conflictos

- **Entrada**: oportunidades abiertas y, desde la última sincronización, también las cerradas que cambiaron.
- **Salida**: las oportunidades de contecflow enlazadas que cambiaron se actualizan (`PATCH`); las no enlazadas se
  crean (`POST`, si `crear_en_salesforce` = «sí» y no están perdidas ni canceladas) y se enlazan con el id devuelto. La
  fase se traduce con `FASE_DE_SALIDA`.
- **Conflicto** = cambió en los dos lados desde `last_sync_at`. Regla de la instalación (`conflictos`):
  `salesforce` (por defecto: el CRM es el sistema de registro de las oportunidades), `contecflow` o `mas_reciente`
  (gana el cambio más reciente, comparando `LastModifiedDate` con `updated_at`). Cada conflicto va en el resultado y
  en la auditoría (código, nombre y quién ganó). La primera sincronización no tiene conflictos.
- La prueba dice si el usuario puede crear y editar oportunidades (`salida`, de `sobjects/Opportunity/describe`).

## GRC, BPM y RGPD

- **Guardas**: las 5 rutas `…/instances/{id}/{config,test,sync,records}` piden `integraciones.administrar` y ABAC sobre
  la instalación; todo por la empresa de la sesión (`TenantSession` y filtros explícitos).
- **Auditoría** (cadena HMAC): `UPDATE integration_instance` al configurar (qué claves cambiaron, nunca valores
  secretos), `SYNC integration_instance` en cada sincronización (recuentos por entidad, errores y conflictos),
  `CREATE client` por cliente creado, `DELETE integration_instance` al desinstalar (filas borradas).
- **BPM**: proceso `integration_connection` (módulo `integrations`), [BPM.md](../BPM.md).
- **RGPD** (datos personales: nombre y correo de empleados, candidatos, usuarios y asignados):
  - minimización: solo código, nombre, correo, fechas, importe y estado; sin teléfonos, direcciones, CV ni asistentes;
    Drive solo metadatos;
  - retención y bloqueo legal: tipo `registros_de_conector` (fecha `visto_en`; campos `correo`, `instance_id`,
    `proveedor`, `entidad`…);
  - copia (art. 15/20) y supresión (art. 17) por correo, tenga o no cuenta: `conectores_marketplace/rgpd.py`, enlazado
    en la solicitud RGPD (`cab_service/gdpr.py`); 409 si algo está bajo bloqueo legal. La supresión borra la copia: el
    dato original sigue en el sistema del proveedor, donde la empresa debe tramitarlo también;
  - desinstalar borra lo traído y las credenciales (salvo bloqueo legal).

## Lo que no se ha podido probar aquí

En este entorno no hay credenciales reales de ningún proveedor: todo está probado con **dobles HTTP**
(`tests/test_conectores_marketplace_proveedores_2026_12_09.py`, `tests/test_conectores_marketplace_servicio_2026_12_09.py`).
La prueba con credenciales reales de cada proveedor es el **punto 47** de PENDIENTE. Lo que más importa confirmar:
la firma TBA de NetSuite contra una cuenta real, los campos de `workers` y `timeOffDetails` de la versión de Workday
del cliente, los servicios OData activados en el Communication Arrangement de SAP y la versión de la Harvest API de
Greenhouse (`CONECTOR_GREENHOUSE_API_BASE`).
