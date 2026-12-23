# Seguridad transversal de entrada y salida

Arreglos del 23-11-2026 sobre la auditoría del 22-11-2026 (`docs/auditoria/`):
01 M4, M5, M6, M7, M10 y B8; 02 C4, A18–A21, A27, A28, A37–A39, M59, M67, M80 y M94;
03 A-RZ2, A-RZ4, A-SD8 y «marketplace en claro».

Pruebas: `tests/test_seguridad_entrada_salida_2026_11_23.py` y `tests/test_subidas_validador_central.py`.

## 1. Llamadas salientes (SSRF)

### Un solo guardia

`app/core/outbound_url.py` es el **único** validador SSRF. Antes había cuatro más:

- `enterprise_service/webhooks._BLOCKED_NETWORKS`;
- `automations_service/acciones._motivo_de_rechazo_ssrf`, que dejaba pasar si fallaba el DNS;
- `bookings_service._validate_provision_url`, que no resolvía el nombre;
- `auth_service/sso.validate_https_discovery_url` y `core/network.assert_safe_outbound_url`.

Hoy todos delegan en el central y conservan su nombre para no romper a quien los llama.

El guardia:

- **Rechaza** todo lo que no sea una IP global: privadas, loopback, link-local (metadatos de nube), CGN 100.64/10, reservadas, multicast, NAT64 o IPv4-mapeadas con IP interna. También `localhost`, `*.local`, `*.internal`, los nombres de metadatos y las URL con usuario y contraseña.
- **Permite** los hosts internos legítimos (un Jira on-premise, un SMTP o un IMAP de la casa) solo si están declarados en `OUTBOUND_PRIVATE_HOSTS_ALLOWED`.
- **Cierra el DNS rebinding.** `cliente_httpx()`, `cliente_httpx_async()`, `peticion()` y `abrir()` validan la URL de cada petición y de cada redirección. Además comprueban la IP a la que el socket se ha conectado de verdad (`comprobar_conexion`) antes de enviar un byte. Si es interna lanzan `ConexionBloqueada` (no es un `OSError`, para que no se confunda con un destino caído). La única excepción es el proxy de salida del entorno (`HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY`), y por **destino exacto**, host y puerto (`_destinos_de_proxy`): desde el 11-12-2026 un proxy en `127.0.0.1:3128` ya no exime el resto de puertos de loopback, y las listas `NO_PROXY` no cuentan como proxy.
- **Fija el origen al paginar.** Con `mismo_origen(base, siguiente)`, un `next` o un `@odata.nextLink` de la respuesta no puede llevarse el token a otro host.
- **Valida hosts sin URL** (SMTP, IMAP) con `validar_host_saliente(host)`.

### Dónde se aplica

| Salida | Origen de la URL | Cambio |
|---|---|---|
| Proveedor de IA (`ai_provider_service/clientes.py`, `gestion.py`, `ai_tools.py`) | `api_base_url` del admin de empresa | Se valida al guardar y al «probar sin guardar». La llamada pasa por `_http`: si el destino es el de plataforma (`settings.*_API_URL`, `OLLAMA_BASE_URL`), directo; si no, por el guardia con IP conectada. El cuerpo remoto ya no vuelve en el error salvo que el destino sea de plataforma (era un oráculo). **D-30 (30-11-2026):** destino, cabeceras y POST por familia en un solo sitio (`clientes.destino_de`, `cabeceras_de`, `post_json`); el *tool use* del agente (`ai_tools`) y la prueba de conexión ya no tienen URL ni cabeceras propias (test `test_ESTRUCTURAL_nadie_mas_escribe_la_version_de_anthropic`). |
| Webhooks salientes (`entrega_de_webhooks.py`, `enterprise_service/webhooks.py`) | Empresa | `cliente_httpx`, de modo que se comprueba la IP conectada (antes, `httpx.Client` tras validar: TOCTOU). La prueba ya no devuelve el cuerpo remoto. |
| Automatizaciones y flujos de reservas | Regla o flujo de empresa | Guardia central con HTTPS obligatorio y `abrir`/`cliente_httpx`. |
| Probar conexión (`integration_test_service.py`) | Empresa | Todas las sondas con `cliente_httpx`; el host SMTP con `validar_host_saliente`. |
| Credenciales de integración (`integration_credentials_service.set_credential`) | Empresa | Todo campo `*url*` o `host` se valida al guardar (02 M94). |
| Salesforce | `instance_url` de empresa | HTTPS, guardia e IP conectada. |
| CMDB de software: escaneos, fuentes, riesgo de terceros, escáneres | Empresa | `peticion`/`cliente_httpx`, paginación con el mismo origen y redirecciones solo sin credenciales. Las credenciales SSH/WinRM solo se usan contra los hosts que configuró el admin: un `hosts` de la petición fuera de esa lista se rechaza (`cmdb_host_no_configurado`, 02 A21). Esos hosts sí pueden ser privados, porque escanear la red propia es la función del módulo. |
| CMDB discovery (`cmdb/discovery.py`) | Empresa | Sin credenciales propias no se usan las del servidor: cadena por defecto de boto3, kubeconfig local o in-cluster, `DefaultAzureCredential`, ADC de GCP o un fichero de cuenta de servicio (02 A18). Se admite `kubeconfig` (YAML) y `service_account_json` dentro de la configuración cifrada. Se reactiva con `CMDB_DISCOVERY_ALLOW_PLATFORM_CREDENTIALS=1`. SNMP y vSphere apuntan a los hosts que configuró el admin con su propia credencial. |
| GitHub/GitLab de colaboración y del CAB | `api_base`/`base_url` de integración | `cliente_httpx_async`; en el CAB (GitHub Enterprise Server), desde el 23-11-2026 `cliente_httpx` en `cab_service.integraciones._pedir_github` (URL, redirecciones e **IP conectada**). Antes era `httpx.get` tras validar la URL, y el nombre se resolvía dos veces. El error ya no repite el cuerpo remoto ni el texto de la excepción. `tests/test_integraciones_reales.py` sustituye ahora `_pedir_github` en vez de `httpx.get` global, y comprueba además que la petición sale por `cliente_httpx` y que una conexión bloqueada no filtra la IP. |
| Buzón IMAP del service desk, SMTP de empresa | Empresa | Desde el 23-11-2026, **IP fijada** (§10): se valida el host, se conecta a esa IP sin volver a resolver y TLS verifica el nombre. El SMTP de plataforma (`SMTP_HOST`) no se toca. |
| Webhook de Teams (`m365.py`) | Empresa | `cliente_httpx_async`. |
| Región de Recall.ai y de Azure Speech | Ajuste de empresa | Solo una etiqueta DNS (`[a-z0-9-]`): la región iba dentro del host. |
| Metadatos de Bot Framework (`integrations_hub.py`) | Configuración | `abrir()` en vez de `urlopen`. |

### Salidas que quedan con `httpx` directo, y por qué son seguras

Medido el 23-11-2026 con `rg "httpx\.(get|post|…)\(|urlopen\("`: quedaban 19 ficheros. **22-12-2026 (PENDIENTE 134):** el vigilante es `tests/test_ssrf_validador_unico.py` (por AST: `httpx.*`, `requests.*`, `urllib.request.urlopen`, `aiohttp.ClientSession` y sus `from … import`), con la lista `REVISADOS` (fichero → motivo) y aviso de las entradas que sobran; quedan 18. `reuniones/conectores` sale de la lista: seguía URLs de las respuestas (`@odata.nextLink` de Graph, `download_url` de Zoom) con redirecciones, y ahora va por `cliente_httpx` (URL, cada salto y la IP final validadas).

- **Hosts fijos de plataforma** (`settings.*`, constantes del proveedor):
  - `bi_o365_service`, `m365_bi_embed_service` y `m365_service`: Microsoft OAuth y Graph; el tenant va en la ruta, no en el host;
  - `collaboration/_integrations` (token URL de `settings`) y `_integrations_clients` (Atlassian, Google y Graph);
  - `_transcription` (`OPENAI_API_URL`);
  - `exchange_rate_service` (BCE y OpenExchangeRates);
  - `stripe_service`;
  - `stt/google_stt` y `stt/openai_stt`;
  - `buzones` (Graph; el IMAP sale por `Imap4SslFijado`, §10).
  - `actualizaciones/origen` (PENDIENTE 53; anotado el 10-12-2026, PENDIENTE 62): el origen de versiones que fija la plataforma en `.env` (`ACTUALIZACIONES_ORIGEN`), nunca una empresa; el paquete se verifica con firma SSHSIG y huella. Solo biblioteca estándar porque el actualizador corre también con la aplicación parada.
- **Host acotado:**
  - `teams_bot`: el `serviceUrl` debe coincidir con el del token firmado y estar en `TEAMS_BOT_ALLOWED_SERVICE_HOSTS`;
  - `canal_slack`: el `response_url` solo puede ser `hooks.slack.com`;
  - `recall` y `azure_stt`: la región se valida como etiqueta DNS.
  - `conocimiento/medios` (01-12-2026): el servidor de transcripción **local** de la empresa (`CONOCIMIENTO_STT_URL_LOCAL` o la dirección de un proveedor local del Hub de IA). Solo se llama si la dirección es literalmente local (`localhost`, bucle, privada o enlace local, sin resolver nombres), que es justo lo que el guardia prohíbe. La clasificación de IP es la del guardia (`outbound_url.es_ip_de_red_local`), no una copia.
  - `actualizaciones/ejecutor` (PENDIENTE 53; anotado el 10-12-2026, PENDIENTE 62): la salud de la **propia** instalación tras actualizar (`ACTUALIZACIONES_URL_SALUD` o `BACKEND_URL/health`), un host local que el guardia rechaza por diseño; solo lo lanza el superadmin.
- **Ya validado:** `cab_service/integraciones` (GHES por `cliente_httpx`; el `httpx` que queda es Google Calendar, host fijo) y `conectores/anfitrion` (su `httpx` es la salida segura).
- `core/outbound_url`: el propio guardia.

~~Riesgo residual: imaplib y smtplib resuelven el nombre por su cuenta.~~ Resuelto el 23-11-2026 (§10). Además, imaplib usaba por defecto un contexto TLS que **no** verificaba el certificado. Ahora usa `contexto_tls()`, como el SMTP.

## 2. Subidas y tamaño del cuerpo

- **Límite global:** `app/core/limite_de_cuerpo.py` es un middleware ASGI puro y el más externo. Si `Content-Length` supera `MAX_REQUEST_BODY_MB` (110 por defecto), responde 413 sin leer nada. Sin cabecera, o si la cabecera miente, cuenta los bytes según llegan y corta con 413 (`cuerpo_demasiado_grande`). nginx mantiene su `client_max_body_size`.
- **Todos los endpoints con `UploadFile`** leen con tope y validan tipo, bytes mágicos y nombre con `app/core/uploads.py` *antes* de procesar. Esto incluye el portal de demanda, el portal de proveedores (usuarios externos, perfil DOCUMENT), ausencias, demanda, proveedores, las importaciones de CMDB (perfil nuevo `DATA_IMPORT`, 25 MB), políticas, documentos y audio (`validate_audio_upload`). Un test estático con `ast` impide un `.read()` sin tope.
- **Antivirus en todas las subidas (PENDIENTE 121, 22-12-2026):** `validate_upload` termina con `app/core/antivirus.exigir_fichero_limpio` (clamd con `CLAMAV_ENABLED`; sin él solo la firma EICAR). Infectado → 422 `antivirus_bloqueado`; clamd sin veredicto → `CLAMAV_SI_NO_RESPONDE` (`rechazar` = 503 `antivirus_no_disponible`, por defecto; `aceptar` = se guarda con aviso en el log). El bloqueo queda en `audit_logs` como `UPLOAD_BLOCKED` (auditoría común de la API). Quien tiene su propio tratamiento (cuarentena del chat, auditoría con el recurso) llama con `antivirus=False` y escanea con `scan_with_av`: un solo análisis. Vigilante: `tests/test_antivirus_en_subidas_121.py` (toda ruta con `UploadFile` llega al escáner).
- **Adjuntos del correo entrante del SD:** cada adjunto pasa por `safe_filename`, el tope `min(SD_MAIL_MAX_ATTACHMENT_MB, CHANNEL)` y `validate_upload(..., CHANNEL)`. Uno rechazado se anota en la nota de «no guardados» y el correo sigue; en el log solo quedan el id del ticket y el código.

## 3. Secretos en reposo

- **Todos los secretos de integración en un solo almacén (D-16 hecho completo, 01-12-2026, migración 258):** además de
  los de Slack/Teams (232) y las integraciones con varias conexiones (253), la clave de los proveedores de IA, el
  secreto OIDC del SSO, el de firma de los webhooks salientes (la semilla lo dejaba en claro), la configuración del
  discovery de la CMDB, los secretos de los ajustes JSON (BI ETL, BI O365, reuniones), las credenciales y tokens OAuth
  de e-firma (una sola fuente con la pantalla de credenciales), el secreto del webhook de Jira y los ajustes de respaldo
  con secretos viven en `integration_credentials`: mismo cifrado, una sola rotación, auditoría de cada cambio
  (`record_change`, en la transacción) y borrado de los secretos al borrar la conexión (servicios y, de red, el oyente
  `app/db/secretos_de_conexiones.py`). En los modelos, `api_key`/`oidc_client_secret`/`secret`/`config_json` son de solo
  lectura (`SecretoDeConexion`): escribirlos falla. La API de ajustes generales rechaza un ajuste que es un secreto de
  integración (`ajuste_secreto_en_credenciales`, también al superadmin) y `secreto_propio_de_la_organizacion` ya no lee
  un secreto de un ajuste. Tests: `tests/test_d16_secretos_restantes.py`.
- **Slack `bot_token` y webhooks de Slack/Teams (D-16 residual, 30-11-2026, migración 232):** ya no son columnas de `slack_configs`. Son la credencial cifrada de la empresa (`integration_credentials`: `slack.bot_token`, `slack.webhook_url`, `microsoft.teams_webhook`), la misma que leen el canal de Slack del service desk y los avisos de cambios: una sola fuente, con rotación de clave, auditoría del cambio (`set_credential`) y guardia SSRF de la URL al guardar. Sin el campo en el formulario se conserva el guardado; vacío lo borra. `slack_service.secreto_de` lee la de SU empresa (sin caer a otra).
- **Comunidad SNMP:** ya no se escribe en los atributos del CI (`snmp_auth: community|usm`). Sigue cifrada en la configuración del proveedor. Los CIs existentes la pierden en el próximo descubrimiento, porque `reconcile` reescribe los atributos.
- **Webhooks entrantes (D-17, 01-12-2026, migración 251):** verificación de firma, registro de cada llamada,
  reintentos y auditoría en un solo sitio (`app/services/webhooks_entrantes/`;
  [integraciones/WEBHOOKS_ENTRANTES.md](../integraciones/WEBHOOKS_ENTRANTES.md)). Cabeceras guardadas sin credenciales.
- **Secreto HMAC de los webhooks entrantes del CAB:** se guarda cifrado. Sin secreto y sin firma se devuelve el mismo 401, así que ya no se pueden enumerar slugs (01 B8).
- **Marketplace:** si el cifrado falla, ya no se guarda la configuración en claro como respaldo.
- **Rotación** (`key_management._secretos_a_recifrar`): ahora cubre todas las columnas cifradas:
  - `IntegrationCredential` (también los secretos de Slack/Teams desde la migración 232 y, desde la 253 —D-16 resto, 01-12-2026—, los de las conexiones de Jira, `integration_configs`, el chat, el marketplace y NVD/GHSA, con `conexion_id`) y `WebhookEntrante` (D-17, migración 251: antes `WebhookTrigger`);
  - `ALMLicense`, `User.mfa_secret`, `CMDBDiscoveryProvider.config_json`, `GDPRRequest.export_data`;
  - los ajustes con secretos anidados (BI ETL, BI O365, reuniones).
  - (Desde la migración 253 ya no hay columnas propias en `JiraConfig`, `SoftwareConfig`, `IntegrationInstance`,
    `IntegrationConfig` ni en los tokens de colaboración, que tenían un MultiFernet propio: todo es
    `IntegrationCredential.value_encrypted`.)

  Cada columna tiene su modo: `valor`, `prefijo`, `json` o `colab`. La rotación lee las filas de todas las empresas en un contexto de sistema declarado. Lo que no se puede descifrar no se toca y se avisa, sin escribir el valor.
- **Caché del llavero JWT:** dura `JWT_KEYRING_CACHE_SECONDS` (60 s) y un `kid` desconocido fuerza la recarga. Así, una rotación hecha en Celery llega a los procesos web sin reiniciar.

## 4. Redis y Celery

- **Contraseña:** `REDIS_PASSWORD` se pasa como `--requirepass` en docker-compose (también al exportador de métricas). La aplicación la inyecta en `REDIS_URL` si la URL no lleva credenciales (`app/core/redis_url.py`), y eso cubre Celery, rate limit, WebSocket y pub/sub. `setup docker` y `setup.sh` la generan si falta. Vacía, Redis arranca como antes.
- **`maxmemory-policy noeviction`:** Redis es el broker de Celery. Con `allkeys-lru` expulsaba en silencio tareas encoladas; ahora una escritura que no cabe falla y se ve en el log.
- **`ejecutar_en_segundo_plano`:** solo ejecuta `FUNCIONES_ENCOLABLES`, una lista blanca explícita de 18 funciones en `app/core/segundo_plano.py`. Antes valía cualquier `app.*`. `encolar` con una función fuera de la lista la ejecuta en línea, para no perderla, y lo avisa.

## 5. RGPD

- **Geo-IP (ipapi.co) apagado por defecto** (`GEOIP_LOOKUP_ENABLED=false`). Encenderlo transfiere la IP de cada inicio de sesión a un tercero fuera del EEE. Antes de hacerlo hacen falta:
  - base legal (interés legítimo con evaluación);
  - entrada en el registro de actividades de tratamiento;
  - contrato de encargo;
  - aviso de privacidad.

  Apagado, el riesgo de sesión usa solo las cabeceras `cf-ipcountry`/`x-asn` del proxy.
- **Fuentes (RGPD), resuelto 23-11-2026:** las tipografías (Geist 400-800 y Geist Mono 400-500; DM Sans retirada el 09-12-2026, PENDIENTE 56) se sirven desde el propio host con los paquetes `@fontsource/geist` y `@fontsource/geist-mono` (importados en `frontend/src/fuentes.ts`, que carga `main.tsx`). El navegador ya no pide nada a `fonts.googleapis.com` ni a `fonts.gstatic.com`, así que **la IP del visitante (operadores y clientes del portal) ya no llega a Google**. La CSP de `app/main.py`, `frontend/nginx.frontend.conf` y `vite.config.js` deja `font-src 'self' data:` y `style-src` sin Google. Se retira `VITE_FONTS_CSS_URL`. El chino sigue cayendo a la fuente del sistema, como antes (ninguna de las dos familias trae CJK).

## 6. Exportaciones CSV/XLSX

`app/core/celdas_seguras.py` antepone `'` a los textos que empiezan por `= + - @`, tabulador o salto de línea (también sus formas de ancho completo). Se aplica en:

- el exportador único (`app/services/analitica/salida/exportar.py`, CSV, XLSX y PDF; F5 del motor analítico, 29-11-2026: sustituye a `exportador_tabular.py` y a los CSV/Excel propios del constructor de informes, `analytics_extended` y las entregas de BI);
- el Excel de gastos;
- el CSV del constructor de informes.

Los números, también los negativos, siguen siendo números.

**Segunda ronda (23-11-2026).** Medido: los «~30 generadores» eran sobre todo filas JSON de `services/metrics/*` que no se escriben a fichero. Los ficheros de `app/` que escriben CSV/XLSX son 10. Antes neutralizaban 3 y ahora neutralizan los 10:

- `analytics_extended` (CSV de recursos);
- `bi_export_service` y `bi_report_delivery_service` (Excel BI);
- `clientes_internos/cargos` (CSV contable, solo los campos de texto: los importes ya son cadenas con formato y un negativo ganaría la comilla);
- `cmdb_software/analisis` (2 CSV);
- `m365_bi_embed_service`;
- `presupuestos_seguir`.

Ninguno pasa por el exportador común porque cambiaría su formato (`;`, `QUOTE_ALL`, hojas con estilo). `tests/test_exportaciones_sin_formulas.py` es estático: falla si un fichero de `app/` escribe CSV/XLSX (`csv.writer`, `DictWriter`, `Workbook(`, `ws.append`, `.cell(value=)`, `to_csv`/`to_excel`) sin importar `celdas_seguras` ni usar el exportador común. Su lista blanca solo contiene `celdas_seguras.py`. Límite conocido: una hoja con otro nombre de variable (`hoja.append`) en un fichero sin `Workbook(` ni `csv.writer(` no se detectaría.

## 7. Copia antes de migrar

`scripts/migrar.py`, que usan `setup.bat` y `setup.sh`, llama antes de `alembic upgrade head` a `scripts/copia_antes_de_migrar.py`:

- calcula las revisiones pendientes y detecta las destructivas en su `upgrade()` (`drop_table`, `drop_column`, `DELETE FROM`, `TRUNCATE`, `DROP`). Hay 14 de 147 en la cadena actual;
- **SQLite:** copia consistente con la API de backup de sqlite3, válida con la app arrancada y en modo WAL;
- **PostgreSQL:** `pg_dump -Fc` si está en el PATH, con la contraseña por `PGPASSWORD`. Si no está, avisa y sigue;
- si la copia falla, no migra (salida 1);
- se controla con `MIGRATION_BACKUP_MODE` (`destructive` por defecto, `always` u `off`) y `MIGRATION_BACKUP_DIR` (`backups/`, ignorado por git).

**GRC:** las copias contienen datos personales. Deben tener el mismo control de acceso que la base y retención limitada: borrar las copias de migración cuando la nueva versión esté validada (recomendado ≤ 30 días). Quedan fuera de la supresión RGPD por persona hasta que se borran, así que esa retención debe figurar en el registro de tratamientos.

## 8. Ajustes nuevos

Están en `app/core/config_groups/seguridad_salida_config.py`, docs/REFERENCIA_DE_AJUSTES.md y `.env.example`:

- `MAX_REQUEST_BODY_MB`
- `CMDB_DISCOVERY_ALLOW_PLATFORM_CREDENTIALS`
- `JWT_KEYRING_CACHE_SECONDS`
- `MIGRATION_BACKUP_MODE`
- `MIGRATION_BACKUP_DIR`
- `REDIS_PASSWORD`
- `M365_PLATFORM_CREDENTIALS_ENABLED` (23-11-2026, §11)
- `MAX_TEXT_FIELD_CHARS` (10-12-2026, §14)

Cambia el valor por defecto de `GEOIP_LOOKUP_ENABLED`, que ahora es `false`.

## 9. Auditoría, privilegios y retención

- **Auditoría:** los cambios de credenciales de integración siguen en `record_change`, que guarda el hash del valor cifrado. Las salidas bloqueadas por el guardia quedan en el log con el host y el motivo, nunca con el secreto. En los webhooks también quedan en `WebhookDelivery` como `blocked`.
- **Privilegios:**
  - las credenciales de plataforma de la CMDB pasan a ser opt-in del operador, no del admin de empresa;
  - el relé SSH/WinRM queda limitado a los hosts del admin;
  - el worker ya no ejecuta funciones arbitrarias.
- **Datos personales:** los adjuntos rechazados se registran sin nombre de fichero ni remitente.

## 10. Correo: IP fijada (anti DNS rebinding, 23-11-2026)

`app/core/conexion_fijada.py`:

- `ip_fijada(host)` valida el host con el guardia y devuelve una de sus IPs.
  - Si el host **no resuelve**, se rechaza (`host_no_resuelve`). Antes pasaba, y la resolución de la conexión podía dar una IP interna.
  - Un host de `OUTBOUND_PRIVATE_HOSTS_ALLOWED` devuelve `None` y se conecta por nombre, como antes.
- `socket_fijado` abre el socket contra esa IP y comprueba la IP del otro extremo (`comprobar_conexion`).
- `Imap4SslFijado` (buzón del service desk: lectura y «probar») y `SmtpFijado`/`SmtpSslFijado` conectan a la IP. Los dos SMTP viven en `notification_service`, el único módulo que importa `smtplib`.
- La negociación TLS usa el **nombre** configurado: SNI, certificado y STARTTLS siguen siendo los del host, y un servidor que no presente un certificado válido para su nombre se rechaza.
- El IMAP pasa además `contexto_tls()`. Antes imaplib no verificaba el certificado.
- `SMTP_TLS_VERIFY=false` relaja la verificación en los dos protocolos, solo para un relay interno autofirmado.

El SMTP de plataforma (`SMTP_HOST` del entorno) no pasa por aquí: es configuración del operador.

## 11. Microsoft 365 / Graph por empresa (03 A-MP3, 23-11-2026)

Antes, todo Graph salía con los `AZURE_TENANT_ID/CLIENT_ID/CLIENT_SECRET` globales: calendario, presencia, Planner, pestañas y tarjetas de Teams, páginas de SharePoint y OneDrive. Una única aplicación de Azure, con permisos de aplicación sobre **todo** su tenant, servía a todas las empresas. Ahora (`app/services/m365_service.py`):

- **Credencial por empresa:** cada empresa guarda la suya en el almacén cifrado (`ms_graph`: `tenant_id`, `client_id`, `client_secret` cifrado). `credenciales_de_graph(db, empresa)` la lee sin caer al entorno.
- **Credencial a medias:** no se completa con la de plataforma, porque mezclaría tenants. Cuenta como no configurada (503).
- **Token por credencial:** se cachea por (tenant, client id, huella del secreto) hasta 2 minutos antes de caducar. Cambiar el secreto invalida la entrada.
- **Credencial de plataforma:** los `AZURE_*` solo se usan si el operador activa `M365_PLATFORM_CREDENTIALS_ENABLED`, y solo para una empresa sin credencial propia. El estado (`GET /m365/status`, `credential_source`) dice si se usa la de la `empresa` o la de `plataforma`.
- **Empresa activa:** todos los endpoints de `m365.py` y `m365_bi.py` usan la empresa activa del usuario. También la usan el buzón Graph del service desk (`buzones._token_graph`, antes `get_provider_config`, que caía al entorno) y el informe de uso de O365 (`bi_o365_service`).
- **Entradas validadas:**
  - `tenant_id` (va en la ruta del token) solo admite un GUID o un dominio;
  - los identificadores de equipo, canal, sitio y plan pasan por `id_de_graph`, de modo que no pueden cambiar la ruta de Graph (`m365_id_no_valido`).
- **Errores sin texto remoto:** el error de OneDrive y el de registrar una pestaña ya no repiten la respuesta remota.
- **Probar conexión** (`POST /settings/integrations/ms_graph/test`): pide el token con la credencial de la empresa y lee `/organization`, el propio tenant.

Con credencial propia, los equipos, canales y sitios alcanzables son los del tenant de esa empresa, que es justo lo que su aplicación de Azure autoriza. Con la de plataforma, sigue valiendo para todo el tenant del operador. Por eso es opt-in, y en esa configuración el aislamiento depende de la validación de UPN (`buzon_de_la_organizacion`).

**Pendiente (dato, no código):** las empresas que hoy funcionan con los `AZURE_*` globales dejan de tener Graph al actualizar hasta que guarden su credencial o el operador active `M365_PLATFORM_CREDENTIALS_ENABLED`. Es intencionado y está avisado en el CHANGELOG («Avisos al actualizar», PENDIENTE 12, 04-12-2026).

## 12. Pruebas de conexión: qué verifican de verdad

Cada prueba dice qué ha comprobado contra el servicio real (`verificado`): `nada`, `configuracion`, `alcance`, `credencial`, `credencial_y_uso` o `pasivo`. La tabla por conector, y lo que solo se puede verificar con las credenciales reales del usuario, está en [docs/integraciones/pruebas_de_conexion.md](../integraciones/pruebas_de_conexion.md).

## 13. Anexo técnico: credenciales globales y bloques `AppSetting` (auditoría 22-11-2026, informe 03 §7)

Base medida para la auditoría final (PENDIENTE 25 y 55). Estado a 23-11-2026; lo pendiente de cada punto está en [`auditoria/PENDIENTE.md`](../auditoria/PENDIENTE.md).


1. **El estado del ticket no tiene una vía única.** `apply_ticket_update` es el camino central, pero 13 módulos escriben `status` directamente: SLA, ops, comentarios, CSAT, fusión, conversaciones, Jira, los dos motores de IA, catálogo, carga de trabajo, voz y escalado. Los cambios tampoco tienen máquina de estados. Hace falta una función de transición con validación, historial, SLA, auditoría y eventos. — 🟡 parcial (otro agente, service_desk, 23-11-2026): `cambiar_estado_por_automatismo` para los automatismos (A-SD11) y máquina de estados de cambios `TRANSICIONES_DE_CAMBIO` (C-SD3); los demás escritores directos siguen en su zona.
2. **El reloj del SLA está implementado en 6 sitios con criterios distintos:** `_vencido`, `vencimiento_efectivo`, `sla_event.resume`, el filtro de consulta, `predictive` y `comment_service`. — 🟡 parcial (otro agente, 23-11-2026): pausas en minutos del calendario y `vencimiento_efectivo` común (A-SD2); queda `billing_reports_service/sla.py` (zona a-l).
3. **Funciones duplicadas.** — ⏸ pendiente (refactor de arquitectura, sin cambio funcional en esta ronda): unificar exige elegir la implementación buena de cada fila y migrar llamantes de varias zonas. Hecho de paso: la RCA con LLM ya no está rota en ninguno de los dos sitios (A-SD10) y el blast radius va en el mismo sentido (A-SD20).

   | Función | Implementaciones |
   |---|---|
   | Auto-resolución | 2 motores (playbooks y LLM) que no se hablan |
   | Búsqueda semántica en el KB | 3 |
   | Asignación de agente | 4 (`ml_routing`, `workload`, `incident_assignment`, `SemanticAssigner`) |
   | Puntuación de riesgo de cambios | 4 |
   | Seguimiento de despliegue | 3 |
   | Blast radius | 2, con resultados opuestos |
   | RCA con LLM | 2 (las dos rotas igual) |
   | CRUD de hitos | 3 |
   | Paginación | 2 |
   | Funciones de tareas | 5, copiadas en `task_service` y `tasks/` |
   | Caminos de Slack | 3 (`slack_service`, `integrations`, `entrega_saliente`) |
   | Programadores de informes | 2 (`scheduled_reports`, `bi_report_delivery_service`) |
   | Motores de flujo | 5 |

   Además, dos módulos llamados `change_service.py` y dos CAB.
4. **Credenciales globales en una plataforma multiempresa.** — 🟡 parcial 23-11-2026: por empresa ya `TEAMS_WEBHOOK_URL` (A-MP4), `STRIPE_SECRET_KEY` (A-RZ6), Slack de cambios (service_desk) y SCIM (token por empresa cableado; el global solo vale con `SCIM_ALLOWED_ORG_ID` o en desarrollo). ✅ `AZURE_*`/Graph (A-MP3, 23-11-2026, segunda ronda); ⏸ SMTP de los avisos, Twilio de envío y S3 (migración).
   - Del `.env`: `AZURE_*`, `TEAMS_WEBHOOK_URL`, `STRIPE_SECRET_KEY`, `SCIM_BEARER_TOKEN`, el SMTP de los avisos, el Twilio de envío y el Slack de cambios.
   - Hay registro de credenciales por empresa (`integration_credentials_service`), pero estos módulos no lo usan.
5. **El aislamiento depende del contexto.** `get_fx_rate`, `seguimiento`, `_centros_de_coste`, la creación de tickets y `workflow_triggers` funcionan bien en una petición, pero fugan en el worker o con org None. Arreglo de raíz: pasar `org_id` explícito en todos los servicios que llama el worker y rechazar org None en los canales.
   - 🟡 parcial 23-11-2026: la red de debajo ya está. `TENANT_SESION_SIN_CONTEXTO=cerrar` es el defecto: una sesión sin empresa ni contexto de sistema declarado lanza `TenantIsolationError` en vez de leer sin filtro. Las tareas de Celery declaran `tarea:<nombre>`, `segundo_plano` declara lo que ejecuta en línea, y las `SessionLocal()` a mano de `app/` (50 sitios)
 y las 93 rutas anónimas declaran su contexto o publican su empresa (docs/seguridad/rutas_anonimas.md). Falta lo que este punto pide servicio a servicio: pasar `org_id` explícito en `get_fx_rate`, `seguimiento`, `_centros_de_coste` y `workflow_triggers` cuando corren en una tarea declarada de sistema (ahí siguen sin filtro, pero declarados y con nombre). Son servicios de este informe que arreglan otros agentes.

6. **Datos de negocio y personales en blobs JSON de `AppSetting`:** voz, aprovisionamiento con secretos, despliegues, formularios, campos dinámicos, snapshots y cuotas. No tienen esquema ni integridad referencial, quedan fuera de retención y supresión, y las escrituras se pisan. — ⏸ pendiente: migración (ver A-MOD3 en §3.2, con las tablas propuestas). Las cuotas (`traffic_control`) siguen en `AppSetting` pero ya en sesión propia con `FOR UPDATE` (no se pisan ni confirman la sesión del llamante).
7. **Gobernanza de IA desigual.** Solo `ai_suggest` pasa `user_id` a `call_ai`. El resto pierde guardrails y redacción de datos personales sin que se note. Arreglo: hacer `user_id` (o un usuario de sistema) obligatorio en `call_ai`. — ✅ 23-11-2026 (otro agente, C-SD2): `call_ai` sin usuario aplica las políticas de la empresa con `SujetoDeSistema` (guardarraíles y redacción); RCA, catálogo y riesgo pasan el usuario.
8. **Commits dentro de servicios auxiliares** (`traffic_control`, `security_observability.record`, `teams_bot`, `reglas_sla`, `status_compat`), incluso en GET. Rompen la atomicidad del llamante. — ✅ 23-11-2026: `traffic_control.consume_quota` y `security_observability.emit` en sesión propia (no confirman la del llamante); `reglas_sla` y `status_compat`, otro agente (service_desk). ⏸ `teams_bot.respuesta_de_la_base`: su commit es el fin de la petición del webhook del bot (hace de endpoint), se deja.
9. **Dinero en float de punta a punta:** 89 columnas `Float`, 98 campos de esquema `float`, y `round(...,2)` repartido por el código, sin `Decimal`. — ✅ 10-12-2026 (PENDIENTE 69): recontado, 14 columnas de dinero en `Float` → `Money` (migración 310) y 88 campos de esquema → `Dinero`/`Tarifa`, con vigilante; ver §15.
10. **Excepciones silenciadas:** 101 `except Exception` solo en m–p. `metrics` y `olap` devuelven `[]`/`{}` sin distinguir «sin datos» de «error». — 🟡 parcial 23-11-2026: el PDF BI distingue «error de OLAP» (503 `informe_bi_sin_datos`) de «sin datos». ⏸ `metrics` y `olap` siguen devolviendo `[]`/`{}`: cambiarlo afecta a todos los paneles (decidir el contrato `{datos, error}` con frontend).

**Sin verificar**
- Si `Session.get` pasa por el filtro de tenant cuando el objeto no está en el mapa de identidad. ⏸ sin verificar (no ejecutado en esta ronda).
- La FK de `approved_by` en la migración. ✅ M-MOD5: ya no se escribe un texto en `approved_by`.
- El valor real de `SD_CHANGE_AUTO_APPROVE_MAX_RISK`. ⏸ sin verificar (valor por empresa en producción).
- Si hay tickets con `organization_id` NULL en producción. ⏸ sin verificar (dato de producción; M-MOD1 describe la cuarentena).
- Si `PRAGMA foreign_keys` está activo en SQLite. ⏸ sin verificar.
- Si `baja_de_empresa_service.purgar` cubre las 353 FK a `organizations` sin `ondelete`. ⏸ sin verificar (A-MOD1 describe la migración `ondelete`).

## 14. Tope de longitud de todo texto de entrada (PENDIENTE 68, auditoría 55 [A3], 10-12-2026)

**Problema.** Medido recorriendo los cuerpos de petición de todas las rutas (`APIRoute.dependant.body_params`, con
los esquemas anidados): 817 esquemas, 2.702 campos `str` (incluidos los elementos de las listas de texto) y **1.755
sin `max_length`** (1.717 escalares o listas sin ningún tope y 38 listas cuyo `Field(max_length=N)` limitaba el número
de elementos, no el texto de cada uno). Un texto más largo que su columna `String(n)` llegaba a PostgreSQL y salía un
**500** («value too long for type character varying»), sin decir qué campo. SQLite (la suite) no comprueba la
longitud, así que ningún test lo veía. El tope del cuerpo (§2, `MAX_REQUEST_BODY_MB`) evita el agotamiento, no esto.

**Criterio** (`app/core/topes_de_texto.py`, un solo sitio):

| Clase | Cuándo | Tope | Campos |
|---|---|---|---|
| a | el campo va a una columna `String(n)` | `max_length=largo_de_columna("tabla.columna")`: sale de la propia columna (si cambia la columna, cambia el tope; si la columna no existe o no tiene longitud, la aplicación no arranca) | 861 |
| b | va a una columna sin longitud (`Text`, `JSON`) o a una `Enum`/fecha guardada desde texto | `TextoLargo` (`MAX_TEXT_FIELD_CHARS`, 100.000 por defecto); `TextoDocumento` para contenidos enteros (XML de BPMN, HTML, CSV, transcripciones, imágenes en base64), acotado por `MAX_REQUEST_BODY_MB`; `TextoCodigo` para `Enum` y fechas en texto | 322 |
| c | no va a ninguna columna | su tipo anotado: `TextoId` (64), `TextoCodigo` (100), `TextoNombre` (255), `TextoEmail` (320), `TextoUrl` (2.048), `TextoBusqueda` (1.000), `TextoSecreto` (4.096), `TextoToken` (16.384); listas de texto con el tipo en el elemento (`list[TextoId]`) | 505 + 38 listas |

Los enlaces (`EnlaceSeguro`, `UrlHttp`, `UrlHttpOpcional` de `app/schemas/_enlaces.py`) llevan `TextoUrl` dentro.
Los topes de la clase c son reglas del producto (constantes con nombre en el módulo, no ajustes); `TextoLargo` y
`TextoDocumento` salen de `Settings` y se leen al arrancar.

**Cómo se derivó el destino de cada campo** (generador de una vez, sobre `model_fields` ↔ `__table__`): 1) modelo
con el mismo nombre que el esquema sin sufijos (`RiskIn` → `Risk`); 2) si no, los modelos que alcanza cada ruta que
usa el esquema (siguiendo las funciones que llama hasta tres niveles), el que más campos del esquema tiene como
columnas; con varios candidatos, la columna más corta. Revisado a mano lo dudoso: 4 ambiguos, 18 correspondencias
débiles (2 descartadas: guardaban en JSON, no en la columna homónima) y los nombres de las clases b/c.

**Topes que ya había y superaban la columna** (eran 500 igual): `ExplicacionIn.tipo`, `PedidoIn.tipo`,
`PedidoEstadoIn.estado`, `TraspasoIn.hacia_tipo` (presupuestos), `AccesoIn.idioma` (auditores externos, 10 → 5),
`WebAuthnRegisterFinishIn.name` (120 → 100), `FeatureRequestIn/UpdateIn.affected_area` (120 → 100) y
`UserUpdate.avatar_url` (1.000 → 500): pasan a `largo_de_columna`. Tres que el generador señaló eran falsos positivos
(el campo no va a la columna homónima) y se dejan: `MotivoIn.motivo` de PIR y de auditorías sin conexión, y
`ConvertirIn.name` de cartera (va a `projects.name`).

**Respuesta.** 422 con el contrato de siempre (`code: validacion`, `params.errores[]` con `campo`,
`tipo: longitud_maxima` y `max`), traducido en la interfaz y sin devolver el valor enviado.

**Vigilante** `tests/test_esquemas_con_max_length.py`: falla si un campo `str` de un cuerpo de petición (o el
elemento de una lista de `str`) no tiene `max_length`, o si su tope supera la columna `String(n)` del modelo homónimo
(la correspondencia segura, más de 300 campos comprobados); excepciones: ninguna. Más tres pruebas de 422 (una por
clase): título de riesgo más largo que `risks.title`, descripción de riesgo más larga que `MAX_TEXT_FIELD_CHARS`, id
de `tasks/bulk-update` más largo que `TextoId`. Tests de lo tocado (10-12-2026, `-n 2`, SQLite): 235 ficheros, 2.762 passed,
8 skipped, 0 fallos.

**Fuera de alcance, medido:** los parámetros de consulta (`Query`) no son esquemas y no entran; en `app/schemas` quedan
436 campos `str` sin tope en clases que no son cuerpo de ninguna ruta (respuestas, y 6 esquemas de entrada sin ningún
uso: `AutomationRuleCreate/Update`, `SLAScheduleCreate`, `CapacityPlanIn`, `ExportRequest`, `StaffingQuery`).

**Auditoría, RGPD y privilegios:** sin cambios (no hay rutas, permisos ni datos nuevos; el 422 no registra el valor).

## 15. Dinero en decimal, nunca en coma flotante (PENDIENTE 69, auditoría 55 [A3], 10-12-2026)

**Problema (recontado).** El 09-12 se contaron 89 columnas `Float` y 80 campos `float` de dinero, pero 108 columnas ya
estaban en `Money`/`Rate` (`app/models/money.py`, NUMERIC(18, 2) y NUMERIC(18, 6), migración 200). Medido sobre
`Base.metadata` y los `model_fields` de todas las clases de `app/schemas`:

- **Columnas:** 254 `Float`; **14 de dinero**: `evm_snapshots.bac/pv/ev/ac` (valor ganado en importe),
  `budgets.techo`, `budget_lines.salario_anual`, `supplier_contracts.committed_minimum/expenses_cap`,
  `supplier_statements.credits/bonus/adjustments/difference`, `alm_facturas_proveedor.difference`,
  `alm_uso_ajustes.ahorro_estimado`. Las otras 240 no son dinero: horas (`*_hours`, `horas`, `total_hours`),
  porcentajes (`*_pct`), puntuaciones (`*score*`, `nota`, `puntos`), probabilidades (`*_prob`, `probability`),
  confianzas, pesos y umbrales, cantidades y unidades (`quantity`, `unidades`, `included_units`,
  `absences.amount` = días u horas), segundos y minutos, días de vacaciones, puntos de historia, coordenadas de
  tiempo de transcripciones, `project_benefits.baseline/target/actual` (indicador con su `unit`, no siempre dinero),
  `okr_*`, `notifications.valor/umbral`, `tabla_de_referencia_filas.valor` (genéricos).
- **Esquemas:** 243 `float`; **88 de dinero** (85 por nombre + `ContractIn/ContractUpdate.monthly_retainer` y
  `InvoiceSummaryOut.sin_tipo_de_cambio`); 4 falsos positivos por nombre que se quedan `float`:
  `AgentPerformanceOut.total_mttr` (horas), `SmartMatchScoresOut.cost` (puntuación 0-1),
  `ProductivityStats.completion_rate` (%), `HealthSnapshotCreate.budget_component` (ratio). Quedan 155 `float`.

**Convención (una sola definición).** Columnas: `Money` (importes) y `Rate` (tarifas por hora, precios unitarios con
más decimales, tipos de cambio, IVA), las de siempre. Esquemas: `Dinero` y `Tarifa` de `app/schemas/_dinero.py`, que
toman precisión y escala de `Money`/`Rate` (ningún número repetido). Cada campo usa la escala de la columna que
recibe: 63 `Dinero` y 25 `Tarifa` (`hourly_rate`, `cost_rate`, `sell_rate`, `billing_rate`, `tax_rate`, el tipo de
cambio, y `unit_price`/`overage_price`/`Tramo.price` de subcontrata).

**Qué hacen.** El valor se lee como `Decimal` (un JSON `0.1` es exactamente 0,1; también vale el texto «12.50»), se
rechaza NaN e infinito (antes un `float` los aceptaba y PostgreSQL guarda `NaN` en un NUMERIC), se redondea a la
escala de la columna (mitad hacia arriba) y se rechaza con 422 lo que no cabe (`NUMERIC(18, 2)`: 16 cifras enteras)
en vez de un 500. El servicio recibe un `float` con ese valor ya redondeado: la capa Python sigue en `float`, igual
que `Money(asdecimal=False)`, así que ningún servicio mezcla `float` y `Decimal` (`TypeError`) ni hubo que tocar las
sumas y conversiones de moneda (`get_fx_rate`/`convertir` siguen igual); la base guarda y suma el importe exacto.
Un `float` representa sin error importes de hasta 15 cifras significativas (9,9 billones con céntimos).

**API y frontend.** Al serializar sale **número JSON**, no texto (`PlainSerializer(float)`): la forma de la API no
cambia y el frontend no se toca (medido: `model_dump_json()` → `{"importe":0.3}`). Sí cambia el valor en dos casos
que eran errores: importes con más decimales de los de su columna salen y se guardan redondeados (`12.345` →
`12.35`), y un valor no finito da 422. El OpenAPI de entrada declara `number | string` (lo que admite `Decimal`).

**Migración `310_dinero_en_decimal`.** PostgreSQL: `ALTER TABLE ... ALTER COLUMN ... TYPE NUMERIC(18, 2) USING
round(col::numeric, 2)` (una sentencia por tabla). SQLite: redondeo y `batch_alter_table` (ninguna vista `ana_v_*`
usa estas tablas; `env.py` ya pone `legacy_alter_table`). Deshacer: vuelven a `DOUBLE PRECISION`/`Float`. Probada
ida y vuelta en SQLite (base nueva: `upgrade head` → `downgrade -1` → `upgrade head`, tipos comprobados).

**Vigilante.** `tests/test_dinero_sin_float.py`: falla con una columna `Float` o un campo `float` de esquema cuyo
nombre es de dinero (patrones en inglés y castellano), con excepciones nombradas y su motivo
(`absences.amount`, `project_risk_scores.budget_risk`, `security_metric_snapshots.auth_failure_rate` y los 3
campos de esquema de arriba; `budget_component` lo excluye el patrón `_component`); una excepción que el patrón
ya no marca o que ya no existe también falla. Más una prueba del redondeo, los 422 y el número JSON.

**Auditoría, RGPD y privilegios:** sin cambios (no hay rutas, permisos ni datos nuevos).

