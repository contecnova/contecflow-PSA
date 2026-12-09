# Integraciones sin credenciales: qué hay, qué se ha probado y cómo (PENDIENTE 47)

09-12-2026, agente W. Decisión del usuario ([DECISIONES §8](../DECISIONES.md)): no hay cuentas ni servidores de
proveedores; se prueba **con emuladores en Docker** cuando existen y, si no, **con dobles fieles y el código listo** para
que baste con meter la credencial en el registro cifrado de la empresa (Ajustes > Credenciales o la conexión del módulo).

Todo lo de esta página sale de leer el código y de ejecutar los tests en esta fecha. Cuando un dato no se ha medido, se
dice. La prueba de conexión de cada conector está en [pruebas_de_conexion.md](pruebas_de_conexion.md), y la guía de los
emuladores en [`tests/docker/README.md`](../../tests/docker/README.md).

## Entorno de esta medición

- Docker 29.9.3 en el entorno del agente. Docker Hub devolvía `429 Too Many Requests` a las descargas anónimas, así que
  las imágenes se bajaron de `mirror.gcr.io`, el espejo de Docker Hub de Google, con el mismo contenido. El compose ya
  lleva ese prefijo.
- Sin red pública hacia los proveedores. El proxy del entorno devolvía 403 a `ecb.europa.eu`, `services.nvd.nist.gov`,
  `api.osv.dev`, `api.first.org`, `cisa.gov`, `huggingface.co` y `quay.io`. Los tests `red_publica` y el STT con
  Whisper quedan **escritos y sin ejecutar aquí**; falta solo ejecutarlos en la máquina del usuario.

## Tabla por integración

Columnas:

- **Credencial:** dónde se guarda. «Empresa» quiere decir el almacén cifrado de esa empresa; «global» quiere decir el
  `.env`.
- **Prueba:** la prueba de conexión que existe.
- **Límites:** cómo trata 429, `Retry-After` y los reintentos.
- **Pág.:** si recorre todas las páginas.
- **Dobles / emulador:** con qué se prueba.
- **Estado:** el estado a 09-12.

| Integración | Código que llama a la API | Credencial | Prueba | Límites | Pág. | Dobles / emulador | Estado 09-12 |
|---|---|---|---|---|---|---|---|
| **Alertmanager / Prometheus** (entrante) | `monitoring_ingest.leer/procesar`, `POST /sd/events/{source}` | Empresa (`monitoring.ingest_token`) | Pasiva (llega el primer evento) | No aplica (es entrante) | No aplica | **Emulador:** Alertmanager v0.27.0 real (`tests/docker/test_alertmanager_docker.py`). Su carga capturada en `tests/docker/muestras/` también la usa un test sin Docker | **Hecho y ejecutado aquí** (1 test con Docker en 7,4 s; 7 tests sin Docker en verde). Ahora acepta `Authorization: Bearer` (el nativo de Alertmanager) y avisa si `version` ≠ `"4"` |
| IMAP (buzón del service desk) | `buzones._leer_imap` (IMAPS, IP fijada) | Empresa (`sd_mailbox`) | `probar_buzon` | Sin reintentos (lo reintenta el siguiente ciclo) | Tope `SD_MAIL_MAX_PER_RUN` | Doble de `_leer_imap`. **Emulador:** GreenMail 2.1.2 (`tests/docker/test_imap_greenmail_docker.py`) | **Hecho y ejecutado aquí** (2 tests con Docker, 7,3 s): IMAPS, `UNSEEN`, `BODY.PEEK[]` no marca, `+FLAGS (\Seen)`, el tope por pasada, la prueba de conexión y la contraseña mala. Un `SELECT` fallido ahora da `IMAP select` (antes fallaba luego, en el `SEARCH`) |
| SSH (escaneo de software) | `escaneos._ssh` (paramiko) | Empresa (conexión `sw_ssh`) | `escaneos.probar` (`uname -sr`) | Timeout por orden | No aplica | Doble del ejecutor. **Emulador:** OpenSSH 10.3 sobre Alpine (`tests/docker/test_ssh_openssh_docker.py`) | **Hecho y ejecutado aquí** (3 tests, 6,1 s): inventario real (sistema con su CPE y paquetes `apk` con su purl), orden de la prueba de conexión, `known_hosts` con `RejectPolicy`, clave de equipo desconocida o distinta rechazada y contraseña mala. Si la conexión falla, el cliente se cierra (antes quedaba abierto) |
| WinRM | `escaneos._winrm` (pywinrm) | Empresa (`sw_winrm`) | `escaneos.probar` | `operation_timeout` | No aplica | Solo el parser. No hay emulador fiel (DECISIONES §8) | Sin emulador por decisión |
| k8s (descubrimiento CMDB) | `cmdb/discovery.py` `list_node`/`list_namespace` con un `ApiClient` propio | Empresa (`kubeconfig` cifrado) | **Nueva:** `POST /sd/cmdb/discovery/providers/{id}/test` (`probar_proveedor`: versión y permiso de listar) | El error se anota en el job; la prueba devuelve la clase y el estado HTTP | **`limit`/`continue`** (`CONECTOR_TAM_PAGINA`, tope `CONECTOR_MAX_PAGINAS`) | **Emulador:** k3s v1.30.4 (`tests/docker/test_k8s_k3s_docker.py`); sin Docker, `tests/test_cmdb_discovery_prueba_2026_12_09.py` | **Hecho y ejecutado aquí** (3 tests con Docker en 6,4 s y 3 sin Docker). Antes `load_kube_config_from_dict` cambiaba la configuración global del paquete, lo que con dos empresas a la vez era un riesgo multitenant; ahora cada empresa usa su cliente. `kubernetes==36.0.3` entra en `requirements.txt` (la 37 choca con `typing-extensions` del lock) |
| vSphere, Azure, GCP (descubrimiento) | `cmdb/discovery.py` (pyVmomi, SDK de Azure, `compute_v1`) | Empresa | No hay | Los SDK reintentan solos | Los iteradores del SDK paginan | Sin tests de llamada. Dependencias fuera de `requirements.txt` | Pendiente |
| NVD | `cmdb_software/fuentes.sincronizar_nvd` | Empresa (`nvd_api_key`, opcional) | `fuentes.probar` | **Pausa entre peticiones** (`NVD_PAUSA_SIN_CLAVE_SEGUNDOS` de 6 s / `NVD_PAUSA_CON_CLAVE_SEGUNDOS` de 0,6 s) y 429/503 con `Retry-After` (`app/core/reintentos_http.py`) | `startIndex`; `max_queries` ahora corta también el bucle de productos | Doble HTTP fiel de la CVE API 2.0 (`tests/test_reintentos_y_fuentes_de_vulnerabilidades_2026_12_09.py`); red pública: `tests/test_fuentes_red_publica.py` | **Código y dobles hechos** (8 tests en verde). Red pública: **falta solo ejecutar** `pytest -m red_publica` con internet (aquí el proxy da 403) |
| OSV | `fuentes.py` `querybatch` + `vulns/{id}` | Sin clave | `fuentes.probar` | Reintentos comunes | **Sigue `next_page_token`** por paquete (`page_token`) | Doble fiel de `querybatch`; red pública | Igual que NVD |
| EPSS (FIRST), KEV (CISA) | `fuentes.py` | Sin clave | `fuentes.probar` | Reintentos comunes | EPSS en lotes de 100 | Red pública (`tests/test_fuentes_red_publica.py`) | **Falta solo ejecutar** con internet |
| BCE | `exchange_rate_service.sync_ecb_rates` | Sin clave | No hay propia | Reintentos comunes. URL en `TIPOS_BCE_URL` (antes fija) | No aplica | XML fiel con el formato Cube (`test_exchange_rates.py`); red pública | **Falta solo ejecutar** con internet |
| OpenExchangeRates | `exchange_rate_service.sync_openexchangerates` | Empresa (si falta, cae a global) | `_test_open_exchange_rates` | Reintentos comunes; devuelve el código del proveedor (`invalid_app_id`, `not_allowed_on_this_plan`) y no el texto de la excepción | No aplica | `httpx.MockTransport` con las respuestas documentadas (`tests/test_tipos_de_cambio_oxr_2026_12_09.py`) | **Hecho con dobles**. La fecha sale del `timestamp` de la respuesta (antes era la de hoy). URL en `OPEN_EXCHANGE_RATES_URL` |
| Jira | `jira_service.llamar_a_jira_crudo` (único cliente, `cliente_jira`) | Empresa (`conexion.jira`) | `probar_conexion` y comprobaciones (proyecto, búsqueda, estados) | **429/503 con `Retry-After`** (Jira Cloud limita por coste) | `search/jql` con `nextPageToken` hasta `isLast` | `httpx.MockTransport` detrás de `cliente_jira` (`tests/test_jira_paginas_y_limites_2026_12_09.py`) | **Hecho con dobles**. El docstring decía «Celery reintenta» y la tarea no reintentaba; ahora reintenta el cliente |
| Xero | `integrations._xero_request` | Empresa (`config_de_conexion`) | `POST /accounting/xero/test` | Renueva tras un 401 y **guarda el refresh token rotado** (`accounting_hub_service.config_contable`, cifrado y con auditoría). 429/503 con `Retry-After` | **Contactos paginados** (`page`, `pageSize`) | Doble fiel de `abrir` (`tests/test_xero_quickbooks_dobles_2026_12_09.py`) | **Hecho con dobles**. El filtro pasa a `IsCustomer==true`, que es la sintaxis de `where` de Xero (antes llevaba `=`). Falta solo la credencial |
| QuickBooks | `integrations._qb_request` (`minorversion`) | Empresa | `POST /accounting/qb/test` | **Renovación nueva** tras un 401 (`QB_TOKEN_URL`); guarda el refresh token rotado. 429/503 con `Retry-After` | Sin paginar (las consultas que hace son de un registro) | Doble fiel de `abrir` | **Hecho con dobles**. Sin verificar aquí: si `QB_MINOR_VERSION=65` sigue aceptándose (Intuit anunció que retiraba las versiones menores antiguas); hay que mirarlo con una cuenta *sandbox* |
| Qualys | `riesgo/terceros.recoger_qualys` | Empresa (`sw_vm_qualys`) | `probar_conexion` | Sin tratar 409 ni `X-RateLimit` | `id_min` (WARNING 1980) | Solo el parser | ver fila al cerrar |
| Tenable | `terceros.recoger_tenable` (`vulns/export`) | Empresa (`sw_vm_tenable`) | `probar_conexion` (lanza una exportación) | Retroceso al consultar el estado | Por trozos | Solo el parser | ver fila al cerrar |
| EDR (Defender, Trend, Rapid7, genérico) | `terceros.py`, `escaneos.recoger_api` | Empresa | `probar_conexion` | Sin 429 | `@odata.nextLink`, `nextLink`, `page` | Monkeypatch `_http` | ver fila al cerrar |
| Salesforce | `salesforce_service._Sesion` con `ClienteConReintentos` | Empresa (instancia) | `probar_conexion` | **Sí:** 429, `Retry-After` y retroceso | `nextRecordsUrl` | Doble propio (renueva tras 401 y pagina) | Completo (PENDIENTE 42); solo dobles |
| Graph / M365 | `m365_service.graph_get/post/delete` (+ `_sync`) | Empresa (`ms_graph`) | `probar_conexion` (`/organization`) | **429 con `Retry-After`** (también los 502/503/504), síncrono y asíncrono | **`@odata.nextLink`** (`todas_las_paginas*`, mismo origen, tope `CONECTOR_MAX_PAGINAS`) en el calendario y en Planner | `httpx.MockTransport` con las respuestas documentadas (`tests/test_graph_paginas_y_limites_2026_12_09.py`) | **Hecho con dobles**. Falta solo la credencial y los permisos de la aplicación de Azure |
| Twilio | `sms_service.send_sms` (SDK `twilio` 9.10) | **Empresa** (`twilio`: SID, token y número, cifrados). Si la empresa no la tiene completa, la de la plataforma (`.env`) | `_test_twilio` | El SDK no reintenta; un fallo devuelve `False` y queda en el log | No aplica | SDK real con doble de `TwilioHttpClient.request` (`tests/test_twilio_por_empresa_2026_12_09.py`): `Messages.json`, Basic SID:token | **Hecho con dobles**. Antes todas las empresas enviaban con la cuenta y el número del `.env` |
| Bot de Teams | `teams_bot.enviar`, JWT en `integrations_hub` | Global (`TEAMS_BOT_APP_ID/PASSWORD`); la identidad se resuelve por empresa | No hay | No aplica | No aplica | `_Resp` propios | ver fila al cerrar |
| Reuniones (Teams, Zoom, Meet, Recall) | `reuniones/conectores/*`, `reuniones/bots/recall.py` | Empresa | `POST /reuniones/config/test/{conector}` | Sin 429 | Teams `calendarView` sin `nextLink`; Meet con `nextPageToken` | `httpx.MockTransport` | ver fila al cerrar |
| STT (Whisper local / servidor compatible con OpenAI) | `stt/*` | Empresa (centro de IA) o global | No hay | Timeouts, cadena de proveedores de reserva | No aplica | Dobles de proveedor; **emulador:** servidor Whisper (perfil `stt`) | ver fila al cerrar |
