# Referencia de ajustes

Referencia completa de la configuración de contecflow: cada variable de entorno de `Settings` y cada ajuste editable en vivo desde la aplicación. La guía de uso (qué ajustar para implantar, en qué orden y por qué) está en el [README](GUIA_DE_IMPLANTACION.md#6-configuración-y-variables-de-entorno); aquí está la lista exhaustiva.

Este documento lo comprueba `tests/test_readme_ajustes_completo.py`: cada campo de `Settings` y cada clave de `RUNTIME_FLAG_GROUPS` tiene su fila, y las cifras de los encabezados son las reales. Quien añada un ajuste añade aquí su fila.

- [1. Las dos capas de configuración](#1-las-dos-capas-de-configuración)
- [2. Variables de entorno (`Settings`)](#2-variables-de-entorno-settings)
- [3. Ajustes en vivo (Configuración → Sistema → Config. dinámica)](#3-ajustes-en-vivo-configuración--sistema--config-dinámica)
- [4. Variables leídas fuera de `Settings`](#4-variables-leídas-fuera-de-settings)

## 1. Las dos capas de configuración


1. **Entorno (`.env` → `app.core.config.Settings`, pydantic-settings, `extra="ignore"`).** 724 campos (medidos el 2026-11-23; el desglose que sigue es del 2026-11-16, con 475): 244 en `config.py` y 231 en diez mixins de `app/core/config_groups/` (`ai_config` 41, `sla_config` 20, `health_config` 25, `semantic_config` 10, `service_desk_config` 36, `automations_config` 13, `proceso_config` 74, `escalas_config` 5, `empresa_config` 4, `politicas_config` 3). Se leen una sola vez al importar, así que un cambio requiere reiniciar. Los validadores detienen el arranque ante: un `SECRET_KEY` débil o de marcador de posición; un `JWT_ALGORITHM` distinto de HS256/HS384/HS512; un `ENVIRONMENT` que no sea `development`, `test`, `staging` o `production` ni uno de sus alias (`dev`, `local`, `demo`, `testing`, `stage`, `pre`, `preprod`, `prod`, `prd`, que se normalizan al canónico desde el 23-11-2026); un `DEFAULT_USER_PASSWORD`, `CLIENT_PORTAL_SECRET` o `SUPERADMIN_PASSWORD` de marcador de posición. En staging/production exigen además `WEBHOOK_SECRET`/`INBOUND_EMAIL_SECRET` (≥ 24 caracteres) y rechazan localhost en `ALLOWED_ORIGINS`, `FRONTEND_URL`, `BACKEND_URL`, `BASE_URL`, `WEBAUTHN_ORIGIN` y `WEBAUTHN_RP_ID`.
2. **Ajustes en vivo (tabla de BD `app_settings`, se editan en Configuración).** `app/services/settings_service/`::RUNTIME_FLAG_GROUPS declara **443 claves en 32 grupos** (medido el 2026-11-23 en `_catalogo.py`): `sla`, `service_desk`, `automations`, `tenants`, `audit`, `risk`, `health`, `proyectos`, `semantic`, `password_policy`, `account_security`, `locale`, `tokens`, `key_rotation`, `ai`, `conectores`, `lecciones`, `gastos`, `licencias_uso`, `licencias_integracion`, `politicas`, `presupuestos`, `alm`, `traduccion`, `feature_flags`, `storage`, `security_network`, `ui_branding`, `observability`, `informes`, `timeouts`, `semaforos`. Dos claves existen solo ahí y no tienen campo en `Settings`: `SLACK_TEAM_ID` y `TEAMS_TENANT_ID` (vinculan un espacio de trabajo de Slack o un tenant de Teams a una empresa). La resolución es **fila de la organización → fila global (`organization_id IS NULL`) → `settings.<KEY>` del entorno**. Las lecturas se cachean en proceso durante 60 s; las escrituras invalidan en local y entre workers mediante pub/sub de Redis (`app/core/settings_pubsub.py`, no hace nada sin `REDIS_URL`). No toda variable de entorno tiene un ajuste en vivo: solo son editables las claves listadas ahí.


Algunos módulos guardan su configuración por empresa en una tabla propia, fuera de estas dos capas, y la documentan en su manual: PIR (`pir_configuracion`, docs/PIR.md) y Certificaciones (`cert_configuracion`, [docs/CERTIFICACIONES.md](CERTIFICACIONES.md) §8: avisos, caducidad y aprobación de evidencias, acceso de auditores, plazos NIS2, proyecto de las CAPA).

## 2. Variables de entorno (`Settings`)

Total medido: **1122 campos de `Settings`**. Contado el 25-12-2026 importando `Settings` con todos los cambios del día (+72 sobre los 1049 que constaban: 58 de plazos y límites de peticiones de los PENDIENTE 122/123/141, 5 del 130 —`REDIS_CACHE_URL` y `MONITOR_DB_*`—, 4 de antivirus y WebSocket del 121/135, 2 de particionado del 148, `AUDITORIA_ENCADENAR` del 128, `FIELD_ENCRYPTION_KEYS` del 140 y `ANALITICA_METRICAS_AL_MODELO` del 157; antes, (PENDIENTE 147: +8 `RESUMENES_PRECALCULADOS_*`, con su fila; antes 1041; PENDIENTE 118: +2 `DB_A_TRAVES_DE_PGBOUNCER` y `DATABASE_DIRECT_URL`, con su fila; antes 1039; PENDIENTE 117: +9 `CELERY_TAREA_LIMITE_S`, `CELERY_TAREA_AVISO_S`, `CELERY_TAREA_PESADA_LIMITE_S`, `CELERY_TAREA_PESADA_AVISO_S`, `CELERY_COLA_PESADAS`, `CELERY_CONFIRMAR_AL_TERMINAR`, `CELERY_PREFETCH`, `CELERY_GUARDAR_RESULTADOS` y `CELERY_RESULTADOS_CADUCAN_S`, con su fila; antes 1030, medido importando `Settings`; PENDIENTE 100 y 101: +11 `DB_STATEMENT_TIMEOUT_MS`, `DB_IDLE_IN_TRANSACTION_TIMEOUT_MS`, `DB_TAREAS_STATEMENT_TIMEOUT_MS`, `DB_TAREAS_IDLE_IN_TRANSACTION_TIMEOUT_MS`, `ADMISION_ACTIVA`, `ADMISION_MAX_PETICIONES`, `ADMISION_ESPERA_MAX_MS`, `ADMISION_REINTENTAR_TRAS_S`, `ADMISION_RUTAS_EXCLUIDAS`, `ADMISION_AVISO_CADA_S` y `API_HILOS`, con su fila; antes 1019, medido el 21-12-2026; PENDIENTE 99: +1 `IMPORTAR_ERRORES_EN_HISTORIAL`, con su fila; contado leyendo `config.py`, sin ejecutar; antes 1018; PENDIENTE 96: +2 `MARCA_LOGOTIPO_MAX_MB` y `MARCA_LOGOTIPO_CACHE_S`, con su fila; antes 1016; PENDIENTE 97: +2 `PORTAL_LANGUAGES` y `PORTAL_DEFAULT_LANGUAGE`, con su fila; antes 1014; PENDIENTE 98: +2 `IMPORTAR_MAX_FILAS` y `IMPORTAR_MAX_MB`, con su fila; antes 1012; PENDIENTE 94: −1 `SD_PORTAL_ASSISTANT_MAX_TOKENS`, del asistente antiguo del portal, retirado; antes 1013; caché hasta que cambie: +1 `PANEL_CACHE_SIN_CAMBIOS_S`, con su fila; antes 1012; Gantt en una petición: +1 `GANTT_MAX_TASKS`, con su fila; antes 1011; espera al encolar con Redis caído: +1 `CELERY_SEGUNDOS_SIN_COLA`, con su fila; antes 1010; ficha de aprobaciones: +1 `APPROVAL_DETAIL_MAX_NAMES`, con su fila; antes 1009; enlaces de S3 por la API: +1 `AWS_S3_DESCARGA_DIRECTA`, con su fila; antes 1008; vista previa en tabla: +2 `DOCUMENTOS_VISTA_TABLA_FILAS` y `DOCUMENTOS_VISTA_TABLA_COLUMNAS`, con su fila; antes 1006; revisión multitenant: +1 `TICKET_PR_ALLOW_SHARED_AI_PROVIDER`, con su fila; antes 1005, medido el 14-12-2026; PENDIENTE 79, pieza 4: +1 `ARCHIVADO_TRAS_ANIOS`, con su fila; recontado por el agente de la pieza 4: 1005 incluyéndolo; antes 1004; PENDIENTE 79, pieza 8: +7 `DATABASE_READ_URL`, `DATABASE_READ_MAX_LAG_S`, `DATABASE_READ_CHECK_S`, `DATABASE_READ_CONNECT_TIMEOUT_S`, `DATABASE_READ_POOL_SIZE`, `DATABASE_READ_MAX_OVERFLOW`, `DATABASE_READ_POOL_TIMEOUT`, con su fila; +17 de la pieza 7 (mantenimiento de la base, otro agente a la vez: `MIGRATION_LOCK_*`, `AUTOVACUUM_*`, `REINDEX_*`, `CRECIMIENTO_*`, `ANALIZAR_TRAS_CARGA_MIN_FILAS`), con su fila; antes 980; PENDIENTE 79, pieza 2: +1 `RESUMEN_IMPUTACIONES_ACTIVO`, con su fila; antes 976; PENDIENTE 78, plataforma de rendimiento: +7 `CACHE_COMPARTIDA_ACTIVA`, `CACHE_COMPARTIDA_TTL_S`, `CACHE_COMPARTIDA_MAX_MEMORIA`, `RESPUESTA_GZIP_MIN_BYTES`, `RESPUESTA_GZIP_NIVEL`, `RESPUESTA_GZIP_TIPOS`, `RESPUESTA_API_CACHE_CONTROL`, con su fila; +2 `PREDICCIONES_CACHE_TTL_S` y `PANEL_CACHE_TTL_S` de los otros agentes del 78, con su fila a cargo de ellos; antes 967; PENDIENTE 76, bloques 5-7: +24 de `config_groups/portal_servicio_config.py` (21 `PORTAL_*` y 3 `ALMACEN_LOCAL_*`), con su fila; PENDIENTE 76: las 10 `PORTAL_*` del portal de valor ya estaban en la cuenta y ahora tienen fila; PENDIENTE 77: +7 `BUDGET_AI_LINE_TYPE`, `BUDGET_AI_UNATTRIBUTED_RULE`, `BUDGET_AI_FORECAST_METHOD`, `BUDGET_TEMPLATE_DEFAULT_TYPES`, `EXCHANGE_RATES_STALE_DAYS`, `EXCHANGE_RATES_HISTORY_FROM`, `TIPOS_BCE_HISTORICO_URL`; los otros +22 desde el 11-12-2026 son de otros agentes (PENDIENTE 75 y otros), cada uno con su fila o pendiente de ella; antes 913, medido el 11-12-2026; PENDIENTE 72: +1 `RUTAS_RESUELTAS_EN_CACHE`; antes 912; PENDIENTE 71: +3 `AUDIT_CHAIN_CHECKPOINT_HOUR`, `AUDIT_CHAIN_CHECKPOINT_MINUTE`, `AUDIT_CHAIN_CHECKPOINT_MAX_AGE_HOURS`, y +1 `MAX_TEXT_FIELD_CHARS` de otro agente el mismo día, ya con su fila; antes 908; PENDIENTE 67: +6 `VIGIA_BUCLE_ACTIVO`, `VIGIA_BUCLE_UMBRAL_S`, `VIGIA_BUCLE_INTERVALO_S`, `VIGIA_BUCLE_VOLCADO_S`, `VIGIA_GC_UMBRAL_S`, `GC_CONGELAR_TRAS_ARRANQUE`; antes 902; PENDIENTE 55 [A1]: +3 `DB_POOL_RECYCLE`, `DB_APPLICATION_NAME`, `PREDICTIONS_BATCH_MAX`; antes 899; PENDIENTE 55 [A3]: +1 `CSV_SEPARADOR`; antes 898; +6 de otros agentes el mismo día, ya con su fila; PENDIENTE 44 y 46: +9 `TICKET_PR_DOCKER_*`, `TICKET_PR_EGRESS_NETWORK`, `TICKET_PR_EGRESS_PROXY_USER`, `TICKET_PR_ORPHAN_MAX_AGE_MIN`, `TICKET_PR_UPSTREAM_PROXY`, `TICKET_PR_EXTRA_CA_FILE`; antes 883; PENDIENTE 45: +2 `TICKET_PR_DOWNLOAD_MODE`, `TICKET_PR_CLONE_TIMEOUT_S`; antes 881; PENDIENTE 54: +17 de `config_groups/certificacion_config.py`; antes 864; PENDIENTE 51: +5 `PORTAL_CHAT_RECORDING_*`/`PORTAL_CHAT_TRANSCRIPT_MAX_ATTEMPTS`; +2 de otros cambios del mismo día que ya tenían fila; antes 852; PENDIENTE 53: +20 `ACTUALIZACIONES_*`; PENDIENTE 50: +15 del índice: visión, vectores de imagen, tablas de PDF y datos personales; PENDIENTE 42: +16 `CONECTOR_*`; los otros +6 desde el 01-12-2026 ya tenían fila y faltaba subir el número; antes 795, medido el 01-12-2026; antes: 755; 30-11-2026: -8 con la retirada del conector con el gestor documental externo; +1 `DOCUMENTOS_MARCA_DESDE`, F4 del gestor documental; +12 de la F5 del gestor documental: 2 de marca de agua, 9 del índice y `CELERY_COLA_DOCUMENTOS`; contados leyendo `config.py`, sin ejecutar).

Los valores por defecto son los del código, nunca valores del `.env`. Los significados se toman del nombre del campo, de su comentario en línea y del código que lo lee; el comportamiento descrito en negrita se comprobó en el código que consume la variable.

**Núcleo (`app/core/config.py`) — 162 variables**

| Nombre | Defecto | Significado |
|---|---|---|
| `PROJECT_NAME` | `'Contecflow'` | Título de la aplicación (OpenAPI, /health). |
| `VERSION` | `'23.10.0'` | Cadena de versión que informan /health y OpenAPI. |
| `API_V1_STR` | `'/api/v1'` | Prefijo de montaje de la API v1 (también de las URL de documentación). |
| `ENVIRONMENT` | `'production'` | `development`/`test`/`staging`/`production`. Alias admitidos y normalizados al arrancar (23-11-2026): `dev`, `local` y `demo` → development; `testing` → test; `stage`, `pre`, `preprod` → staging; `prod`, `prd` → production. Cualquier otro valor no arranca. Sin definir equivale a production; `setup.sh` y `setup.bat` escriben `development` cuando falta y rechazan un valor desconocido. Determina el endurecimiento de secretos, las cookies Secure, HSTS, la exposición de la documentación y la exigencia de coherencia del esquema. |
| `LOG_LEVEL` | `'INFO'` | Nivel de log de la raíz/uvicorn. |
| `SECRET_KEY` | *(required)* | **Obligatoria.** Clave heredada de JWT y raíz del cifrado a nivel de campo (PBKDF2/HKDF). ≥32 caracteres, ≥10 caracteres distintos, sin marcadores de posición. |
| `SECRET_KEY_PREVIOUS` | `''` | Claves anteriores separadas por comas, usadas solo para **descifrar** tras una rotación; las rellena `scripts/rotate_keys.sh` (README, «Rotación de claves»). |
| `AUDIT_CHAIN_KEYS` | `''` (lo crea el setup) | Llavero de la cadena de auditoría: claves HMAC de 32 bytes en base64, separadas por comas; la primera firma las filas nuevas y la exportación (Ed25519), todas verifican. Independiente de `SECRET_KEY`. Rotar: `python scripts/llavero_de_auditoria.py rotar`; no quitar las anteriores. Vacío: se deriva de `SECRET_KEY` (como antes del 06-12-2026). |
| `FIELD_ENCRYPTION_KEYS` | `''` (lo crea el setup) | PENDIENTE 140: llavero del cifrado de campos (secretos de integraciones, MFA, licencias…): claves de 32 bytes en base64, separadas por comas; la primera cifra (formato `v3:`), todas descifran. Independiente de `SECRET_KEY`. Rotar: poner la nueva DELANTE, `python scripts/recifrar_campos.py --aplicar` y, con la cuenta a 0, quitar la vieja. Vacío: clave derivada de `SECRET_KEY` (formato `v2:`, como antes). Con KMS (`KMS_PROVIDER=aws`) manda el KMS. |
| `AUDIT_CHAIN_CHECKPOINT_HOUR` | `3` | Hora (0-23, `DEFAULT_TIMEZONE`) de la verificación completa programada de la cadena de auditoría de cada empresa (tarea `auditoria_verificar_cadena`), que deja el punto de control del informe de cumplimiento (PENDIENTE 71). Se lee al arrancar el beat. |
| `AUDIT_CHAIN_CHECKPOINT_MINUTE` | `5` | Minuto (0-59) de esa verificación. |
| `AUDIT_CHAIN_CHECKPOINT_MAX_AGE_HOURS` | `48` | Si la última verificación completa programada tiene más horas que esto (beat parado), el informe de cumplimiento vuelve a verificar la cadena entera en vez de solo el tramo nuevo. `0` = sin límite. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | TTL del access token; el TTL efectivo es `min(este valor, ACCESS_TOKEN_MAX_MINUTES)`. Sobrescribible en vivo. |
| `ACCESS_TOKEN_MAX_MINUTES` | `30` | Tope superior del TTL del access token. Sobrescribible en vivo. |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `30` | TTL del refresh token y de su cookie. Sobrescribible en vivo. |
| `KEY_ROTATION_ENABLED` | `True` | Activa el llavero JWT y la rotación de secretos de integración. |
| `JWT_KEY_ROTATION_DAYS` | `30` | Rota la clave de firma JWT cada N días. |
| `JWT_KEY_RETENTION_COUNT` | `3` | Claves JWT antiguas que se conservan para verificar. |
| `INTEGRATION_SECRET_ROTATION_DAYS` | `60` | Recifra los secretos de integración cada N días. |
| `KEY_ROTATION_RUN_HOUR` | `2` | Hora del trabajo de rotación, en `DEFAULT_TIMEZONE` (ambos planificadores usan esa zona). El nombre antiguo `KEY_ROTATION_RUN_HOUR_UTC` se sigue leyendo de `.env`. |
| `KMS_PROVIDER` | `''` | `aws` activa el cifrado de sobre con AWS KMS. |
| `AWS_KMS_KEY_ID` | `''` | Id de la clave KMS. |
| `AWS_KMS_REGION` | `''` | Región de KMS. |
| `DATABASE_URL` | *(required)* | **Obligatoria.** URL de SQLAlchemy (SQLite o `postgresql+psycopg2://`). |
| `DEFAULT_PROJECT_TYPE` | `'consulting'` | Tipo de proyecto por defecto de los proyectos nuevos. |
| `DEFAULT_BILLING_TYPE` | `'time_material'` | Tipo de facturación por defecto. |
| `ALLOWED_ORIGINS` | `localhost:3000/5173/8000/8080, 127.0.0.1:8000/8080` | Lista de orígenes permitidos de CORS **y** de CSRF (lista JSON). Debe ser explícita, sin `*`, y sin localhost en staging/production. |
| `SUPERADMIN_EMAIL` | *(required)* | **Obligatoria.** Correo del superadmin inicial (lo usan `default_seed_users()` y `reset_to_admin_only.py`). |
| `SUPERADMIN_PASSWORD` | *(required)* | **Obligatoria.** Contraseña del superadmin inicial; se reaplica en cada siembra. ≥16 caracteres fuera de entornos locales. |
| `CLIENT_PORTAL_SECRET` | *(required)* | **Obligatoria.** Secreto de firma de los tokens del portal de clientes; ≥32 caracteres en staging/production. |
| `SCIM_BEARER_TOKEN` | `''` | Bearer estático para el aprovisionamiento SCIM. |
| `SCIM_ALLOWED_ORG_ID` | `''` | Organización que ese token SCIM puede aprovisionar. |
| `WEBHOOK_SECRET` | `''` | Secreto HMAC de los webhooks entrantes; obligatorio (≥24 caracteres) en staging/production. |
| `INBOUND_EMAIL_SECRET` | `''` | Secreto del canal de correo entrante; mismas reglas que WEBHOOK_SECRET (production no arranca sin él; figura en `.env.example` desde el 13-11-2026, igual que `WEBAUTHN_RP_ID`/`WEBAUTHN_ORIGIN`). |
| `TRUST_PROXY_HEADERS` | `False` | Confía en `X-Forwarded-For` procedente de TRUSTED_PROXY_CIDRS (app/core/network.py). |
| `TRUSTED_PROXY_CIDRS` | `'127.0.0.1/32,::1/128'` | Proxies cuyas cabeceras reenviadas son de confianza. |
| `GITHUB_WEBHOOK_SECRET` | `''` | HMAC del webhook de GitHub. |
| `GITLAB_WEBHOOK_SECRET` | `''` | Token del webhook de GitLab. |
| `JIRA_WEBHOOK_SECRET` | `''` | **Ya no autentica nada** (auditoría 2026-11 n.º 14): cada organización genera su propio secreto de webhook de Jira con `POST /api/v1/jira/webhook-secret` (guardado en `app_settings`, clave `jira_webhook_secret`). El código no lee este campo. |
| `DOCUSIGN_INTEGRATION_KEY` | `''` | Alternativa por entorno de DocuSign (la configuración en BD tiene prioridad). |
| `DOCUSIGN_SECRET_KEY` | `''` | Secreto de DocuSign. |
| `DOCUSIGN_ACCOUNT_ID` | `''` | Cuenta de DocuSign. |
| `DOCUSIGN_BASE_URL` | `''` | Base de la API de DocuSign. |
| `DOCUSIGN_DEMO` | `None` | Entorno demo de DocuSign; sin definir = demo fuera de staging/production y real dentro de ellos (19-11-2026). `true` impide arrancar en production. |
| `DOCUSIGN_AUTH_BASE_DEMO` | `'https://account-d.docusign.com'` | Base OAuth de DocuSign (demo). |
| `DOCUSIGN_AUTH_BASE_PROD` | `'https://account.docusign.com'` | Base OAuth de DocuSign (producción). |
| `DOCUSIGN_API_BASE_DEMO` | `'https://demo.docusign.net'` | Base de la API de DocuSign en demo y sin DOCUSIGN_BASE_URL. |
| `DOCUSIGN_API_BASE_PROD` | `'https://na1.docusign.net'` | Base de la API de DocuSign en real y sin DOCUSIGN_BASE_URL (cuentas de la UE: https://eu.docusign.net). |
| `DOCUSIGN_CONNECT_HMAC_KEY` | `''` | HMAC de DocuSign Connect. |
| `ADOBE_SIGN_CLIENT_ID` | `''` | Cliente OAuth de Adobe Sign. |
| `ADOBE_SIGN_CLIENT_SECRET` | `''` | Secreto de Adobe Sign. |
| `ADOBE_SIGN_BASE_URL` | `''` | Base de la API de Adobe Sign de la región de la cuenta (19-11-2026: vacío = ADOBE_SIGN_DEV_BASE_URL fuera de production; con Adobe configurado y vacío, production no arranca). |
| `ADOBE_SIGN_DEV_BASE_URL` | `'https://api.na1.adobesign.com/api/rest/v6'` | Base de Adobe Sign usada solo fuera de staging/production cuando ADOBE_SIGN_BASE_URL está vacía. |
| `PROVISIONING_ENABLED` | `False` | Activa los runners de Terraform/Ansible. |
| `PROVISIONING_ROOT_DIR` | `''` | Directorio de trabajo de los runners de aprovisionamiento. |
| `MICROSOFT_OAUTH_BASE` | `'https://login.microsoftonline.com'` | Endpoint de identidad de Microsoft (SSO, credenciales de cliente de Graph, OAuth de M365). |
| `MICROSOFT_GRAPH_BASE` | `'https://graph.microsoft.com'` | Base de Microsoft Graph (sin `/v1.0`); también el ámbito del token `<base>/.default`. Nubes soberanas: `https://graph.microsoft.us`… |
| `GOOGLE_OAUTH_BASE` | `'https://accounts.google.com'` | Endpoint OAuth de Google. |
| `GOOGLE_TOKEN_URL` | `'https://oauth2.googleapis.com/token'` | Endpoint de tokens de Google. |
| `WEBAUTHN_RP_ID` | `'localhost'` | Id de la parte confiante (relying party) de las passkeys; requiere dominio real en staging/production. |
| `WEBAUTHN_RP_NAME` | `'Contecflow PSA'` | Nombre visible de la RP de las passkeys. |
| `WEBAUTHN_ORIGIN` | `'http://localhost:5173'` | Origen WebAuthn esperado (sin localhost en producción). |
| `XERO_API_BASE` | `'https://api.xero.com/api.xro/2.0'` | Base de la API de Xero. |
| `XERO_TOKEN_URL` | `'https://identity.xero.com/connect/token'` | Endpoint OAuth 2.0 de Xero para renovar el access token. |
| `QB_API_BASE` | `'https://quickbooks.api.intuit.com/v3/company'` | Base de la API de QuickBooks. |
| `QB_TOKEN_URL` | `https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer` | Renovación del token OAuth de QuickBooks (PENDIENTE 47). |
| `BASE_URL` | `'http://localhost:8000'` | URL pública del backend (enlaces); sin localhost en producción. |
| `CONNECTOR_LOGO_BASE_URL` | `'https://cdn.contecflow.app/connectors'` | Base de los logotipos de los conectores del marketplace (19-11-2026); una instalación aislada puede servirlos ella misma. |
| `OTEL_ENABLED` | `False` | Activa la trazabilidad OpenTelemetry (necesita también el endpoint). |
| `OTEL_SERVICE_NAME` | `'contecflow-api'` | `service.name` de OTel. |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `''` | Endpoint OTLP/HTTP. |
| `OTEL_EXPORTER_OTLP_HEADERS` | `''` | Cabeceras OTLP. |
| `METRICS_ENABLED` | `False` | Registra `/metrics` y la instrumentación HTTP. |
| `METRICS_AUTH_TOKEN` | `None` | Bearer de `/metrics` (la clave en vivo con el mismo nombre tiene prioridad). |
| `METRICS_MULTIPROC_DIR` | `None` | Directorio multiproceso de Prometheus (fija PROMETHEUS_MULTIPROC_DIR). |
| `METRICS_TENANT_LABEL` | `"slug"` | Valor de la etiqueta `empresa` en las métricas: `slug` o `id` de la organización (nunca datos personales). Véase docs/OBSERVABILIDAD.md. |
| `METRICS_TENANT_MAX` | `50` | Solo las primeras N organizaciones (por fecha de creación) tienen etiqueta `empresa` propia; el resto se agrupa como `otras` (cardinalidad de Prometheus acotada). |
| `METRICS_BUSINESS_ENABLED` | `True` | Métricas de negocio por organización (tickets, SLA, proyectos…) leídas de la base de datos en cada scrape. |
| `METRICS_BUSINESS_CACHE_SECONDS` | `60` | Caché (s) del recolector de métricas de negocio entre scrapes. |
| `CELERY_METRICS_PORT` | `0` | Puerto del servidor de métricas del worker/beat de Celery (0 = desactivado). Solo en la red interna de compose, no se publica en el host. |
| `FRONTEND_URL` | `'http://localhost:5173'` | URL pública de la SPA (correos, redirecciones). |
| `BACKEND_URL` | `'http://localhost:8000'` | URL pública de la API (enlace de documentación en el log). |
| `PDF_STORAGE_PATH` | `'./storage/pdfs'` | Directorio local de los PDF generados. |
| `AWS_S3_BUCKET` | `'contecflow-documents'` | Bucket de documentos de la plataforma. S3 solo se usa si están definidas AWS_ACCESS_KEY y AWS_SECRET_KEY (app/services/s3_service.py); si no, los ficheros van a UPLOAD_DIR. PENDIENTE 52: una empresa puede usar su propio S3 (credenciales en su registro cifrado, nunca aquí): docs/ALMACENAMIENTO.md. |
| `AWS_REGION` | `'eu-west-1'` | Región de S3 (debe coincidir con `VGW_REGION` de versitygw). |
| `AWS_ACCESS_KEY` | `None` | Clave de acceso de S3. |
| `AWS_SECRET_KEY` | `None` | Clave secreta de S3. |
| `AWS_S3_ENDPOINT_URL` | `None` | Endpoint compatible con S3 (versitygw/MinIO). |
| `AWS_S3_FORCE_PATH_STYLE` | `None` | Fuerza el direccionamiento path-style (None = automático). |
| `S3_URL_EXPIRATION_HOURS` | `24` | Duración de las URL prefirmadas. |
| `AWS_S3_DESCARGA_DIRECTA` | `False` | 15-12-2026: con `False` los enlaces de descarga y vista previa de S3 pasan por la API (`/api/v1/documents/file/…` con token corto), como con disco: el endpoint interno (`http://s3:9000` en Docker) no lo alcanza el navegador. `True` solo si el endpoint S3 es alcanzable desde los navegadores (AWS). |
| `AWS_S3_SSE` | `''` | PENDIENTE 52: cifrado en reposo de cada objeto que escribe la plataforma: `AES256` (SSE-S3), `aws:kms` (SSE-KMS) o vacío (sin cabecera: el cifrado por defecto del bucket; versitygw no acepta la cabecera). |
| `AWS_S3_SSE_KMS_KEY_ID` | `None` | Clave KMS de la plataforma con `AWS_S3_SSE=aws:kms`. |
| `ALMACEN_CIFRADO_POR_DEFECTO` | `'AES256'` | Cifrado en reposo propuesto al configurar el destino S3 propio de una empresa (docs/ALMACENAMIENTO.md). Cada empresa lo cambia en Configuración › Empresa › Almacenamiento. |
| `ALMACEN_MIGRACION_LOTE` | `50` | Ficheros por lote de una migración entre destinos de almacenamiento; cada lote confirma su progreso y su cursor (lo que hace la migración reanudable). |
| `ALMACEN_CACHE_SEGUNDOS` | `60` | Segundos que cada proceso recuerda el destino de almacenamiento de una empresa (se olvida al guardar en ese proceso; los demás, al caducar). |
| `MAX_FILE_SIZE_MB` | `100` | Tamaño máximo de subida. |
| `MARCA_LOGOTIPO_MAX_MB` | `1` | Logotipo de la empresa (PENDIENTE 96): tamaño máximo de la imagen en MB (PNG, JPEG o WebP; nunca por encima de `MAX_FILE_SIZE_MB`). También por empresa en Configuración. |
| `MARCA_LOGOTIPO_CACHE_S` | `86400` | Logotipo de la empresa: segundos que el navegador guarda la imagen servida (caché privada; la URL cambia con cada subida). |
| `SLACK_WEBHOOK_URL` | `None` | Webhook entrante de Slack para notificaciones. |
| `NOTIFICATION_EMAIL_FROM` | `'alerts@contecflow.local'` | Dirección de remitente del correo de alertas. 19-11-2026: en staging/production, un remitente `.local` o de ejemplo sin SMTP_FROM impide arrancar (`app/core/comprobacion_de_produccion.py`). |
| `DEFAULT_IMPUTATION_LOCKOUT_DAYS` | `14` | Días tras los cuales se bloquean las imputaciones de horas. |
| `EXTERNOS_UMBRAL_CONSUMO_PCT` | `80.0` | Personal externo (rev. 178): avisa al responsable interno y al PM cuando una asignación consume este % de sus horas contratadas o del importe del pedido (y de nuevo al 100 %). En vivo (`proyectos`). |
| `EXTERNOS_AVISO_CADUCIDAD_DIAS` | `14` | Personal externo (rev. 178): días de antelación con que el trabajo diario `externos_caducidad` avisa de que caduca el acceso de un externo. En vivo (`proyectos`). |
| `PROVEEDORES_TOLERANCIA_CONCILIACION_PCT` | `2.0` | Proveedores (rev. 189): diferencia aceptada (%) entre la factura del proveedor y la previsión del periodo; dentro de ella el extracto queda `reconciled`, fuera `disputed`. En vivo (`proyectos`). |
| `PROVEEDORES_AVISO_DOCUMENTO_DIAS` | `30` | Proveedores (rev. 189): días de antelación con que el trabajo diario avisa al responsable interno de que caduca un documento o certificación de un proveedor. En vivo (`proyectos`). |
| `PROVEEDORES_REVISION_RIESGO_MESES` | `12` | Proveedores (rev. 189): meses hasta la siguiente revisión de riesgo tras una evaluación (la mitad si el riesgo es alto o crítico). En vivo (`proyectos`). |
| `DEFAULT_TIMEZONE` | `'Europe/Madrid'` | Zona horaria de reserva; también es la **zona horaria de Celery beat y de APScheduler**. |
| `DEFAULT_LANGUAGE` | `'en'` | Idioma de la instalación: último eslabón de la cadena elegido a mano → navegador → empresa → instalación (PENDIENTE 64; de fábrica `en` desde el 10-12-2026). |
| `DEFAULT_CURRENCY` | `'EUR'` | Moneda de reserva. |
| `DEFAULT_COUNTRY` | `'ES'` | País por defecto (ISO 3166-1 alfa-2) de clientes y proveedores nuevos; clave en vivo por empresa (19-11-2026). |
| `SUPPORTED_CURRENCIES` | `'EUR,USD,GBP,PLN,CHF,SEK,DKK,NOK,JPY,CAD,AUD,MXN,BRL'` | Monedas ofrecidas en las pantallas. |
| `CURRENCY_SYMBOLS` | `'EUR:€,USD:$,GBP:£'` | Símbolos de moneda en los documentos. |
| `DEFAULT_TAX_RATE` | `21.0` | % de IVA de reserva. |
| `TAX_NAME` | `''` | Nombre del impuesto en las facturas (VAT, IVA, GST...); vacío = el habitual del idioma de la factura (18-11-2026). |
| `INVOICE_PAYMENT_TERMS_DAYS` | `30` | Plazo de pago (días) de las facturas de cuota que se crean solas (PENDIENTE 171, 25-12-2026). |
| `INVOICE_ISSUER_NAME` | `''` | Emisor de la factura — razón social impresa en las facturas (auditoría 22-11-2026, A54). |
| `INVOICE_ISSUER_TAX_ID` | `''` | Emisor de la factura — identificación fiscal (NIF/VAT) impresa en las facturas (auditoría 22-11-2026, A54). |
| `INVOICE_ISSUER_ADDRESS` | `''` | Emisor de la factura — domicilio social impreso en las facturas (auditoría 22-11-2026, A54). |
| `INVOICE_ISSUER_IBAN` | `''` | Emisor de la factura — IBAN de pago impreso en las facturas (auditoría 22-11-2026, A54). |
| `COMPANY_SECTOR` | `''` | Sector de la empresa para la narrativa de IA del BI; vacío = no se asume ninguno (18-11-2026). |
| `MIN_PASSWORD_LENGTH` | `8` | Política de contraseñas. |
| `BCRYPT_ROUNDS` | `12` | Coste de bcrypt. |
| `PASSWORD_REQUIRE_UPPERCASE` | `True` | Política de contraseñas. |
| `PASSWORD_REQUIRE_LOWERCASE` | `True` | Política de contraseñas. |
| `PASSWORD_REQUIRE_DIGIT` | `True` | Política de contraseñas. |
| `PASSWORD_REQUIRE_SPECIAL` | `True` | Política de contraseñas. |
| `LOGIN_MAX_ATTEMPTS` | `5` | Inicios de sesión fallidos antes del bloqueo. |
| `LOGIN_ATTEMPT_WINDOW_SECONDS` | `900` | Ventana para contar los fallos. |
| `LOGIN_LOCKOUT_SECONDS` | `900` | Duración del bloqueo. |
| `DEFAULT_USER_PASSWORD` | *(required)* | **Obligatoria.** Contraseña de los usuarios semilla que no son superadmin; se rechaza si es `CHANGE_ME*` o (fuera de entornos locales) el valor histórico por defecto. |
| `DEFAULT_WORKING_HOURS_PER_DAY` | `8.0` | Capacidad por defecto. |
| `DEFAULT_WEEKLY_CAPACITY_HOURS` | `40.0` | Capacidad por defecto. |
| `DEFAULT_PRODUCTIVE_HOURS_YEAR` | `1700.0` | Coste de personal: horas productivas al año de reserva (prevalecen el perfil de coste y el preset del país); clave en vivo `locale`. |
| `DEFAULT_EMPLOYER_COST_PCT` | `0.32` | Coste de personal: coste de empresa sobre el salario bruto de reserva; clave en vivo `locale`. |
| `DEFAULT_SIMULATION_HOURLY_RATE` | `80.0` | Tarifa usada en las simulaciones «y si». |
| `DEFAULT_VACATION_DAYS_PER_YEAR` | `23` | Ausencia por defecto. |
| `DEFAULT_WORKDAY_START` | `09:00` | Inicio de la jornada de la empresa para personas sin turno ni horario laboral (rev. 180); clave en vivo `locale`. |
| `ABSENCE_BALANCE_CARRY_PERIODS` | `2` | Periodos de saldo que se miran hacia atrás para arrastrar los sobrantes (rev. 180); clave en vivo `locale`. |
| `HOUR_BANK_RECALC_DAYS` | `35` | Días hacia atrás que el pase diario recalcula la bolsa de horas (rev. 180); clave en vivo `locale`. |
| `PLANNING_SCHEDULE_HORIZON_DAYS` | `400` | Días hacia delante del planificador con el horario efectivo de cada persona (rev. 180); clave en vivo `proyectos`. |
| `REDIS_URL` | `None` | Broker **y** backend de resultados de Celery, almacenamiento del límite de tasa, tickets de WS, pub/sub de ajustes. Sin definir = alternativas en proceso. |
| `WS_ENVIO_PLAZO_S` | `5.0` | PENDIENTE 135: segundos que puede tardar un envío por el WebSocket de avisos; el cliente que no lee en ese tiempo se desconecta (el navegador reconecta solo). |
| `WS_SUSCRIPTOR_ESPERA_INICIAL_S` | `1.0` | PENDIENTE 135: primera espera antes de reiniciar el suscriptor de Redis del WebSocket si cae; se dobla en cada fallo seguido. |
| `WS_SUSCRIPTOR_ESPERA_MAX_S` | `60.0` | PENDIENTE 135: tope de esa espera creciente. |
| `CACHE_COMPARTIDA_ACTIVA` | `True` | PENDIENTE 78: caché común con TTL por empresa (`app/core/cache_compartida.py`, docs/RENDIMIENTO.md §5); `0` la apaga (siempre calcula). |
| `CACHE_COMPARTIDA_TTL_S` | `60` | PENDIENTE 78: TTL por defecto (segundos) de la caché común cuando quien guarda no da el suyo. |
| `CACHE_COMPARTIDA_MAX_MEMORIA` | `5000` | PENDIENTE 78: entradas máximas de la copia en memoria del proceso (sin Redis); se expulsa la menos usada. |
| `RESPUESTA_GZIP_MIN_BYTES` | `1024` | PENDIENTE 78: la API comprime con gzip las respuestas de texto desde este tamaño (`app/core/compresion.py`); `0` = no comprime (en Docker comprime nginx y `docker-compose.yml` lo fija a 0). |
| `RESPUESTA_GZIP_NIVEL` | `5` | PENDIENTE 78: nivel de gzip de la API (1-9). Medido en `/projects` de la demo: 91 kB → 15,7 kB en 1,5 ms. |
| `RESPUESTA_GZIP_TIPOS` | `application/json,text/,application/javascript,application/xml,application/problem+json` | PENDIENTE 78: prefijos de `Content-Type` que se comprimen (nunca PDF, imágenes ni ZIP; nunca respuestas 206 ni flujos con `X-Accel-Buffering: no`). |
| `RESPUESTA_API_CACHE_CONTROL` | `no-store` | PENDIENTE 78: `Cache-Control` de las respuestas de `/api/` que no traen el suyo (datos privados: ni proxy ni navegador los guardan). Vacío = no se pone. |
| `RATE_LIMIT_REQUIRE_REDIS_IN_PRODUCTION` | `True` | Impide arrancar en production si Redis no es accesible para el limitador. |
| `SENTRY_DSN` | `None` | Activa Sentry. |
| `SENTRY_ENVIRONMENT` | `'development'` | Etiqueta de entorno de Sentry. |
| `AZURE_TENANT_ID` | `None` | Aplicación M365/Azure AD (Graph). |
| `AZURE_CLIENT_ID` | `None` | Id de la aplicación M365. |
| `AZURE_CLIENT_SECRET` | `None` | Secreto de la aplicación M365. |
| `M365_PLATFORM_CREDENTIALS_ENABLED` | `False` | Permite que una empresa sin credencial propia de *Microsoft 365 / Graph* use los `AZURE_*` de la plataforma (instalaciones de una sola empresa). Desactivado: cada empresa guarda su propia aplicación de Azure (2026-11-23, auditoría 03 A-MP3). |
| `M365_CALENDAR_SYNC_ENABLED` | `False` | Activa la sincronización del calendario. |
| `M365_TEAMS_NOTIFICATIONS_ENABLED` | `False` | Activa las notificaciones de Teams. |
| `TEAMS_WEBHOOK_URL` | `None` | Webhook entrante de Teams. |
| `SHAREPOINT_SITE_ID` | `None` | Sitio de SharePoint para documentos. |
| `FRONTEND_EMBED_BASE_URL` | `''` | URL base de los embeds de BI en Teams/SharePoint. |
| `BI_EMBED_FRAME_ANCESTORS` | `"'self' https://teams.microsoft.com https://*.teams.microsoft.com https://*.cloud.microsoft https://*.sharepoint.com"` | Página de embed de BI — quién puede mostrarla en un iframe (CSP frame-ancestors, separados por espacios) |
| `SMTP_HOST` | `''` | Host SMTP de salida. |
| `SMTP_USER` | `''` | Usuario SMTP. |
| `SMTP_PORT` | `587` | Puerto SMTP. |
| `SMTP_PASS` | `''` | Contraseña SMTP. |
| `SMTP_FROM` | `''` | Remitente (From) SMTP. |
| `TWILIO_ACCOUNT_SID` | `None` | Twilio (SMS/voz). |
| `TWILIO_AUTH_TOKEN` | `None` | Token de Twilio. |
| `OUTBOUND_PRIVATE_HOSTS_ALLOWED` | `""` | Hosts internos (separados por comas) a los que pueden llegar las llamadas salientes aunque resuelvan a una red privada (p. ej. un Jira local). Véase `app/core/outbound_url.py`. |
| `MAX_REQUEST_BODY_MB` | `110` | Tope duro (MB) del cuerpo de cualquier petición: Content-Length y bytes en streaming, 413 por encima (`app/core/limite_de_cuerpo.py`). Mantener >= MAX_FILE_SIZE_MB más la sobrecarga del formulario. 0 lo desactiva. |
| `MAX_TEXT_FIELD_CHARS` | `100000` | Máximo de caracteres de un texto libre de entrada que no va a una columna con longitud (descripciones, notas, comentarios: columnas `Text`); 422 por encima (PENDIENTE 68, `app/core/topes_de_texto.py`). Los campos que van a una columna `String(n)` toman `n`; los contenidos enteros (XML, HTML, CSV, base64) los acota `MAX_REQUEST_BODY_MB`. Se lee al arrancar. |
| `CMDB_DISCOVERY_ALLOW_PLATFORM_CREDENTIALS` | `False` | Permite que el descubrimiento de la CMDB recurra a las credenciales de nube del propio servidor (cadena de boto3, kubeconfig local o del clúster, DefaultAzureCredential, GCP ADC/fichero). Desactivado: solo credenciales explícitas por empresa. |
| `JWT_KEYRING_CACHE_SECONDS` | `60` | Caché por proceso del llavero de claves JWT; un `kid` desconocido también fuerza la recarga, de modo que una rotación hecha por Celery llega a los workers web. 0 = hasta el reinicio. |
| `MIGRATION_BACKUP_MODE` | `'destructive'` | Copia de seguridad antes de que `scripts/migrar.py` migre: `destructive` (una revisión pendiente borra o elimina datos), `always` u `off`. Copia del fichero en SQLite; pg_dump si está en el PATH, si no, un aviso. |
| `MIGRATION_BACKUP_DIR` | `'backups'` | Carpeta de las copias previas a la migración (datos personales: mismo acceso y retención que la base de datos). |
| `MIGRATION_BACKUP_KEEP` | `3` | Copias previas a la migración que se conservan; tras cada copia nueva se borran las más antiguas (0 = nunca). |
| `MIGRATION_LOCK_TIMEOUT_MS` | `5000` | PENDIENTE 79 (pieza 6): espera máxima (ms) de `scripts/migrar.py` por el bloqueo de una tabla (`lock_timeout` de PostgreSQL, vía `PGOPTIONS`): una migración nunca deja la aplicación en cola detrás de ella. Si se agota, Alembic deshace y se reintenta. 0 = sin límite. SQLite: no aplica. |
| `MIGRATION_LOCK_RETRIES` | `5` | Reintentos de `alembic upgrade` tras agotar `MIGRATION_LOCK_TIMEOUT_MS` (cada uno desde la última revisión aplicada); otro error no se reintenta. |
| `MIGRATION_LOCK_RETRY_WAIT_S` | `15` | Segundos de espera antes del primer reintento; se doblan en cada uno (15, 30, 60…). |
| `ANALIZAR_TRAS_CARGA_MIN_FILAS` | `10000` | PENDIENTE 79 (pieza 7): `ANALYZE` al momento de las tablas tocadas tras una carga en bloque de al menos estas filas (histórico del BCE → `exchange_rates`; resumen mensual de imputaciones → sus dos tablas), sin esperar al autovacuum (`app/db/estadisticas.analizar_tablas`). 0 = nunca. Solo PostgreSQL. |
| `AUTOVACUUM_TABLAS_GRANDES` | `imputations,exchange_rates,notifications,timesheets,tasks,audit_logs,…` | Tablas con autovacuum propio (migración 374, `app/db/mantenimiento.py`). Las particionadas se saltan (no lo admiten; cada partición es pequeña). Tras cambiar este ajuste o los tres siguientes: `python -m app.db.mantenimiento autovacuum`. |
| `AUTOVACUUM_VACUUM_SCALE_FACTOR` | `0.02` | Fracción de filas muertas que dispara el VACUUM de las tablas grandes (PostgreSQL: 0,2). |
| `AUTOVACUUM_ANALYZE_SCALE_FACTOR` | `0.01` | Fracción de filas cambiadas que dispara el ANALYZE de las tablas grandes (PostgreSQL: 0,1). |
| `AUTOVACUUM_INSERT_SCALE_FACTOR` | `0.02` | Fracción de filas nuevas que dispara el VACUUM de inserción (mapa de visibilidad, recorridos solo de índice) en las tablas grandes (PostgreSQL: 0,2). |
| `REINDEX_ACTIVO` | `True` | Reindexado concurrente semanal (tarea `mantenimiento_reindexar`): `REINDEX INDEX CONCURRENTLY` de los índices inválidos y de los que tienen hinchazón medida por encima del umbral. |
| `REINDEX_DIA_SEMANA` | `0` | Reindexado semanal — día (0 = domingo … 6 = sábado). Lo lee el beat al arrancar. |
| `REINDEX_HORA` | `4` | Reindexado semanal — hora (`DEFAULT_TIMEZONE`). |
| `REINDEX_MINUTO` | `30` | Reindexado semanal — minuto. |
| `REINDEX_HINCHAZON_MIN_PCT` | `40` | Reindexado semanal — hinchazón estimada (% del índice que es hueco respecto a como quedaría rehecho con su fillfactor) desde la que se rehace. |
| `REINDEX_TAMANO_MIN_MB` | `50` | Reindexado semanal — los índices más pequeños no se rehacen nunca (no compensa). |
| `REINDEX_MAX_INDICES` | `10` | Reindexado semanal — máximo de índices por pasada (los más hinchados primero; los inválidos antes). |
| `CRECIMIENTO_UMBRAL_TABLA_MB` | `2048` | Aviso de crecimiento: una tabla (con sus índices) por encima de este tamaño sale marcada en Ajustes → Estado del sistema (solo superadmin) y en el registro de la tarea semanal. 0 = sin aviso. |
| `CRECIMIENTO_TABLAS_MOSTRAR` | `15` | Aviso de crecimiento: tablas más grandes que lista el panel (además de las que superan el umbral). |
| `REDIS_PASSWORD` | `None` | `requirepass` de Redis (docker-compose); se inyecta en REDIS_URL cuando esta no lleva credenciales. Lo genera setup. |
| `COUNTRY_EMPLOYER_COSTS_PATH` | `""` | Fichero JSON que sustituye los presets de coste social del empleador por país (`app/core/country_employer_costs.json`). |
| `TWILIO_FROM_NUMBER` | `None` | Remitente de Twilio. |
| `CLIENT_TOKEN_EXPIRE_HOURS` | `72` | TTL del token del portal de clientes. |
| `PORTAL_SHARE_LINK_EXPIRE_HOURS` | `72` | TTL del enlace compartido del portal. |
| `PORTAL_INVITE_TTL_HOURS` | `72` | Validez del enlace de invitación del portal (alta y «Reenviar acceso»), de un solo uso. El correo ya no lleva contraseña (PENDIENTE 22). |
| `JWT_ALGORITHM` | `'HS256'` | Firma de los tokens del personal y del portal de clientes. Las claves son simétricas, así que solo se aceptan HS256, HS384 o HS512. |
| `WS_TICKET_TTL_SECONDS` | `60` | Vida (s) del ticket de un solo uso que abre un WebSocket. |
| `PBKDF2_ITERATIONS` | `260000` | Iteraciones de la derivación de clave v1 heredada. |
| `MAX_APPS_PER_USER` | `10` | Aplicaciones OAuth del portal de desarrolladores por usuario. |
| `WEBHOOK_CB_THRESHOLD` | `5` | Fallos consecutivos antes de suspender un webhook saliente. |
| `AI_REVENUE_HOURLY_RATE_FALLBACK` | `85.0` | Tarifa horaria que usan las estimaciones de ingresos de IA cuando no se conoce ninguna. |
| `UPLOAD_DIR` | `'uploads'` | Directorio local de subidas. |
| `COLLAB_CALL_START_PER_MIN` | `8` | Límite de tasa de la colaboración. |
| `COLLAB_CALL_JOIN_PER_MIN` | `20` | Límite de tasa de la colaboración. |
| `COLLAB_CALL_HISTORY_LIMIT` | `50` | Tamaño de página del historial de llamadas. |
| `COLLAB_WEBHOOK_INCOMING_PER_MIN` | `120` | Límite de tasa del webhook entrante de colaboración. |
| `WEBHOOK_ENTRANTE_REINTENTOS_MAX` | `5` | Reintentos propios de un webhook entrante cuyo proceso falló (D-17). |
| `WEBHOOK_ENTRANTE_REINTENTO_BASE_SEGUNDOS` | `60` | Espera base entre reintentos de un webhook entrante; se dobla en cada intento. |
| `COLLAB_CALENDAR_MAX_EVENTS` | `20` | Eventos de calendario devueltos. |
| `COLLAB_PORTAL_MESSAGE_PER_MIN` | `25` | Límite de tasa de mensajes del portal. |
| `PORTAL_CHAT_CALLS_ENABLED` | `True` | Chat del portal: el equipo puede llamar a clientes (por empresa, grupo `portal_chat`; docs/portal/CHAT_DEL_PORTAL.md). |
| `PORTAL_CHAT_VIDEO_ENABLED` | `True` | Chat del portal: el equipo puede hacer videollamadas (requiere llamadas activas). |
| `PORTAL_CHAT_ATTACHMENTS_ENABLED` | `True` | Chat del portal: imágenes y adjuntos. |
| `PORTAL_CHAT_ALLOWED_EXTENSIONS` | `'.pdf,.png,.jpg,.jpeg,.gif,.webp,.txt,.csv,.docx,.xlsx,.pptx,.odt,.ods'` | Chat del portal: extensiones permitidas (CSV); solo acota el catálogo aprobado de `core/uploads.py` (sin SVG). |
| `PORTAL_CHAT_MAX_FILE_MB` | `20` | Chat del portal: tamaño máximo de un adjunto (MB); nunca más que `MAX_FILE_SIZE_MB`. |
| `PORTAL_CHAT_EDIT_WINDOW_MINUTES` | `60` | Chat del portal: minutos para editar o borrar el propio mensaje (0 = sin límite). |
| `PORTAL_CHAT_CALL_RING_SECONDS` | `60` | Chat del portal: segundos que suena una llamada antes de darla por perdida. |
| `PORTAL_CHAT_RECORDING_ENABLED` | `False` | Chat del portal: se pueden grabar llamadas con clientes (lo propone el operador, el cliente consiente; migración 214). |
| `PORTAL_CHAT_TRANSCRIPTION_ENABLED` | `False` | Chat del portal: se pueden transcribir las llamadas grabadas (con el mismo consentimiento). |
| `PORTAL_CHAT_RECORDING_RETENTION_DAYS` | `90` | Chat del portal: días que se guardan las grabaciones (prevalece el bloqueo legal). |
| `PORTAL_CHAT_TRANSCRIPT_RETENTION_DAYS` | `365` | Chat del portal: días que se guardan las transcripciones (prevalece el bloqueo legal). |
| `PORTAL_CHAT_RECORDING_NOTICE` | `''` | Chat del portal: texto del aviso de grabación que acepta el cliente (vacío: texto por defecto en su idioma). |
| `PORTAL_CHAT_RECORDING_SERVER_ENABLED` | `False` | Chat del portal: grabar en el servidor las llamadas con consentimiento (egress de LiveKit de la empresa; PENDIENTE 51, docs/portal/CHAT_DEL_PORTAL.md §12.1). |
| `PORTAL_CHAT_RECORDING_AUDIO_ONLY` | `True` | Chat del portal: la grabación en el servidor es solo audio (OGG); apagado, audio y vídeo (MP4). |
| `PORTAL_CHAT_RECORDING_CLASSIFICATION` | `'confidencial'` | Chat del portal: clasificación de grabaciones y transcripciones en el gestor (D6: por encima del tope de IA externa, solo STT local). |
| `PORTAL_CHAT_RECORDING_MAX_MB` | `500` | Chat del portal: tamaño máximo (MB) que se descarga del egress. |
| `PORTAL_CHAT_TRANSCRIPT_MAX_ATTEMPTS` | `3` | Chat del portal: intentos de transcribir una grabación en el servidor antes de darla por fallida. |
| `STT_PROVIDER` | `''` | Proveedor de voz a texto: `ia` (un proveedor del centro de IA), `whisper_local`, `openai`, `azure`, `google`; vacío = el primero disponible en ese orden (desde el 04-12-2026 ya no es `openai`). |
| `STT_PROVEEDOR_ID` | `''` | Proveedor del centro de IA que transcribe (vacío: el primero activo con voz a texto, los locales primero). |
| `STT_MODELO` | `''` | Modelo de voz a texto de ese proveedor (sin él solo vale el predeterminado de un proveedor únicamente de voz a texto). |
| `STT_FALLBACK_PROVIDERS` | `''` | Lista separada por comas de alternativas. |
| `AZURE_SPEECH_KEY` | `''` | Clave de STT de Azure. |
| `AZURE_SPEECH_REGION` | `'westeurope'` | Región de STT de Azure. |
| `ML_FACTOR_DE_SOBRECOSTE` | `1.10` | Modelo de sobrecoste (`ml_features`): coste real > presupuesto × factor = sobrecoste (23-11-2026; antes fijo). Cambiarlo cambia las etiquetas: reentrenar. |
| `STT_COSTE_USD_POR_MINUTO` | `0.006` | Coste estimado de la voz por minuto de audio (23-11-2026): cuenta para el tope diario de gasto en IA; sin duración del proveedor se estima por tamaño (16 kB/s). |
| `AZURE_STT_LANGUAGE` | `''` | Idioma de STT de Azure. Vacío (19-11-2026) = idioma del usuario o de la empresa; un valor fija la variante regional. |
| `GOOGLE_STT_API_KEY` | `''` | Clave de STT de Google. |
| `GOOGLE_STT_LANGUAGE` | `''` | Idioma de STT de Google. Vacío (19-11-2026) = idioma del usuario o de la empresa. |
| `SLACK_API_BASE` | `'https://slack.com/api'` | Base de la API de Slack. |
| `SALESFORCE_API_VERSION` | `'v57.0'` | Versión de la API REST de Salesforce (23-11-2026; antes fija en la URL). |
| `WEBHOOK_OUTBOUND_PER_MIN` | `120` | Entregas de webhooks salientes por webhook y minuto (23-11-2026; antes fijo en `webhooks.py`). |
| `SLACK_CANAL_POR_DEFECTO` | `'#contecflow-alerts'` | Canal de Slack si la configuración de la empresa no fija uno (23-11-2026; antes `#general`/`#contecflow-alerts` fijos). Sin token ni webhook, el envío falla (`slack_sin_configurar`), ya no «simula» éxito. |
| `SLACK_SIGNING_SECRET` | `''` | Secreto de firma de las peticiones de Slack. |
| `TEAMS_BOT_APP_ID` | `''` | Id de la aplicación del bot de Teams. |
| `TEAMS_BOT_OPENID_METADATA_URL` | `'https://login.botframework.com/v1/.well-known/openidconfiguration'` | Metadatos OpenID de Bot Framework. |
| `TEAMS_BOT_ISSUER` | `'https://api.botframework.com'` | Emisor (issuer) de Bot Framework. |
| `STRIPE_SECRET_KEY` | `None` | Stripe. |
| `STRIPE_PUBLISHABLE_KEY` | `None` | Stripe. |
| `STRIPE_WEBHOOK_SECRET` | `None` | Firma del webhook de Stripe. |
| `OPEN_EXCHANGE_RATES_APP_ID` | `None` | Proveedor de tipos de cambio. |
| `EXCHANGE_RATES_AUTO_UPDATE` | `False` | Actualiza automáticamente los tipos de cambio (recomendado; activado en la demo). |
| `EXCHANGE_RATES_STALE_DAYS` | `5` | Aviso de tipos de cambio antiguos: días sin tipos nuevos (PENDIENTE 77). |
| `EXCHANGE_RATES_HISTORY_FROM` | `''` | Primer día que se carga del histórico del BCE (vacío: desde 1999; PENDIENTE 77). |
| `RATE_LIMIT_DEFAULT` | `'200/minute'` | Límite de toda ruta sin su propio `@limiter.limit`, por ruta y por usuario (o IP). |
| `RUTAS_RESUELTAS_EN_CACHE` | `4096` | Rutas ya resueltas (método y ruta concreta) que recuerda cada proceso de la API para el límite de peticiones y las métricas; al llenarse olvida las menos usadas (PENDIENTE 72). |
| `CELERY_AGENT_TASK_TIME_LIMIT` | `300` | Límite duro de las tareas de agente (s). |
| `CELERY_AGENT_TASK_SOFT_TIME_LIMIT` | `280` | Límite blando (s). |
| `OUTBOUND_HTTP_TIMEOUT_SECONDS` | `10.0` | Timeout HTTP saliente por defecto (sobrescribible en vivo). |
| `OUTBOUND_AI_TIMEOUT_SECONDS` | `60.0` | Timeout de las llamadas salientes de IA (sobrescribible en vivo). |

**Límites de peticiones por tipo de operación (`config_groups/limites_de_peticiones_config.py`, 22-12-2026, PENDIENTE 141) — 21 variables**

Cada `@limiter.limit(...)` de las rutas lee el ajuste de su tipo de operación (sintaxis de slowapi, `N/minute`). Antes eran 153 literales en 22+ ficheros; los defectos son los valores que tenía cada ruta.

| Nombre | Defecto | Significado |
|---|---|---|
| `RATE_LIMIT_LOGIN` | `'5/minute'` | Login, recuperar/cambiar contraseña y alta/baja de MFA (staff y portal).  |
| `RATE_LIMIT_VERIFICACION` | `'10/minute'` | Verificar códigos y restablecer contraseña: MFA, WebAuthn (alta), cambio de organización.  |
| `RATE_LIMIT_PASSKEY` | `'15/minute'` | Autenticación con passkey / WebAuthn.  |
| `RATE_LIMIT_ENVIO_CODIGO` | `'3/minute'` | Envío de un código por correo (acceso del auditor externo).  |
| `RATE_LIMIT_RGPD_SOLICITUD` | `'5/minute'` | Pedir un derecho RGPD, ejecutar un borrado o procesar una solicitud.  |
| `RATE_LIMIT_RGPD_GESTION` | `'10/minute'` | Gestión RGPD: copia de datos, portabilidad, crear/rechazar solicitudes, levantar restricciones.  |
| `RATE_LIMIT_LECTURA` | `'60/minute'` | Consultas de lectura de detalle y configuración.  |
| `RATE_LIMIT_CONSULTA` | `'30/minute'` | Búsquedas, listados pesados, grafos e informes.  |
| `RATE_LIMIT_ESCRITURA` | `'30/minute'` | Escrituras habituales (actualizar, enlazar, cerrar, registrar).  |
| `RATE_LIMIT_ESCRITURA_FRECUENTE` | `'60/minute'` | Escrituras que la pantalla repite a menudo (convertir notas, abrir sesiones de voz).  |
| `RATE_LIMIT_ESCRITURA_SENSIBLE` | `'20/minute'` | Altas, aprobaciones, votos, borrados y configuración que cambian el estado de la empresa.  |
| `RATE_LIMIT_PROCESO_PESADO` | `'10/minute'` | Sincronizaciones, pruebas de conector y recálculos masivos.  |
| `RATE_LIMIT_FORMULARIO_PUBLICO` | `'10/minute'` | Envío de formularios públicos (sin sesión).  |
| `RATE_LIMIT_SUBIDA` | `'60/minute'` | Subida de adjuntos, evidencias, dibujos y ficheros.  |
| `RATE_LIMIT_EXPORTACION` | `'30/minute'` | Exportación de páginas y datos.  |
| `RATE_LIMIT_INTERACTIVO` | `'120/minute'` | Peticiones de uso interactivo continuo (responder un cuestionario, turnos de voz, buscar referencias).  |
| `RATE_LIMIT_GUARDADO_AUTOMATICO` | `'240/minute'` | Guardado automático del cuaderno, resolución de chips y trozos de audio.  |
| `RATE_LIMIT_IA_PREGUNTA` | `'20/minute'` | Preguntas y resúmenes con IA, transcripción y previsiones por lotes.  |
| `RATE_LIMIT_IA_ANALISIS` | `'30/minute'` | Análisis con IA o estadística: anomalías, previsión, recomendación de asignación, preguntas sobre reuniones.  |
| `RATE_LIMIT_WEBHOOK_ENTRANTE` | `'600/minute'` | Avisos entrantes de terceros: Recall, Zoom, Teams, LiveKit.  |
| `RATE_LIMIT_WEBHOOK_VOZ` | `'120/minute'` | Webhooks de voz de Twilio (IVR).  |

**Plazos y ventanas de negocio (`config_groups/plazos_de_negocio_config.py`, 22-12-2026, PENDIENTE 122) — 37 variables**

Antes eran `timedelta(...)` escritos en el código; cada ajuste conserva el valor que tenía.

| Nombre | Defecto | Significado |
|---|---|---|
| `ABAC_ATRIBUTO_AVISO_DIAS` | `7` | Atributos de usuario (ABAC) que caducan en este plazo se cuentan como «por caducar».  |
| `ALM_VENCIMIENTO_CORTO_DIAS` | `60` | Panel de licencias y contratos: ventana corta de vencimientos próximos (días).  |
| `ALM_VENCIMIENTO_LARGO_DIAS` | `90` | Panel de licencias y contratos: ventana larga de vencimientos próximos (días).  |
| `ALM_USO_HISTORIAL_DIAS` | `730` | Uso de licencias: cuánto historial hacia atrás se mira para saber desde cuándo hay uso (días).  |
| `ALM_CONCILIACION_TOLERANCIA_DIAS` | `15` | Conciliación de contratos: días de holgura entre el periodo del contrato y el de su factura.  |
| `DOCUMENTOS_URL_FIRMADA_HORAS` | `24` | Horas que se recuerda la URL firmada de una versión de documento antes de pedir otra.  |
| `DOCUMENTOS_DISPOSICION_PENDIENTE_DIAS` | `30` | Un documento con la disposición final pendiente más de estos días hace que el control de cumplimiento pida atención.  |
| `KEY_ROTATION_AVISO_CADA_HORAS` | `24` | Horas mínimas entre dos avisos de rotación de secretos de integración.  |
| `AI_CHAT_CONTRATOS_VENCEN_DIAS` | `120` | Asistente: contratos que acaban dentro de estos días se consideran próximos a vencer.  |
| `AI_CHAT_HITOS_PROXIMOS_DIAS` | `60` | Asistente: hitos con fecha dentro de estos días se consideran próximos.  |
| `AI_ORACULO_FIN_PROXIMO_DIAS` | `14` | Oráculo: un proyecto con poco avance y fin previsto dentro de estos días suma riesgo.  |
| `CERT_EVIDENCIA_SISTEMA_VALIDEZ_DIAS` | `31` | Certificaciones: días de validez de una evidencia generada por el sistema con resultado correcto.  |
| `CERT_INCIDENTE_AVISO_PREVIO_HORAS` | `6` | Certificaciones: horas antes del plazo de un incidente significativo a las que se avisa.  |
| `PORTAL_FORMACION_PLAZO_RENOVACION_DIAS` | `30` | Portal: plazo (días) que se da para repetir una formación obligatoria cuando caduca su certificación.  |
| `PORTAL_SLA_VENTANA_DIAS` | `90` | Portal: días hacia atrás con los que se calcula el cumplimiento de SLA mostrado en la ficha del cliente.  |
| `REUNIONES_RENOVAR_SUSCRIPCION_MIN` | `20` | Reuniones: minutos antes de caducar a los que se renueva la suscripción de Graph (Teams).  |
| `REUNIONES_AVISO_PREVIO_HORAS` | `1` | Reuniones: se buscan los eventos de calendario que empiezan dentro de estas horas para enviar el bot.  |
| `REUNIONES_VINCULACION_MARGEN_HORAS` | `2` | Reuniones: margen de horas para enlazar una grabación con un evento por su título.  |
| `SEC_MFA_FALLOS_VENTANA_MIN` | `15` | Detección de seguridad: ventana (minutos) para contar fallos repetidos de MFA.  |
| `SEC_ABAC_DENEGACIONES_VENTANA_MIN` | `30` | Detección de seguridad: ventana (minutos) para contar denegaciones ABAC repetidas.  |
| `SEC_ABUSO_API_VENTANA_MIN` | `5` | Detección de seguridad: ventana (minutos) para contar rechazos por límite de peticiones.  |
| `SEC_DETECCION_AGRUPAR_HORAS` | `24` | Detección de seguridad: horas durante las que una detección abierta con el mismo título absorbe los eventos nuevos.  |
| `SEC_PAIS_HABITUAL_DIAS` | `30` | Detección de seguridad: días de inicios de sesión que definen los países habituales de una persona.  |
| `SEGURIDAD_ALERTAS_VENTANA_MIN` | `15` | Seguridad de cuentas: ventana (minutos) de eventos que se revisan al evaluar una alerta de cuenta.  |
| `SD_AUTO_RESOLUCION_ANTIGUEDAD_MIN` | `15` | Autorresolución con IA: antigüedad mínima (minutos) de un ticket para analizarlo.  |
| `SD_PREDICTIVO_VENTANA_HORAS` | `1` | Analítica predictiva del service desk: horas de margen del corte con el que se revisan tickets abiertos.  |
| `TICKET_PR_RUN_ATASCADA_MIN` | `300` | Ticket a PR: minutos sin actividad tras los que una ejecución en planificación o construcción se da por atascada.  |
| `MFA_DESAFIO_MINUTOS` | `5` | Minutos de validez del desafío MFA tras la contraseña.  |
| `NOTIFICATIONS_DIGEST_HORAS` | `24` | Resumen de avisos: horas hacia atrás de las notificaciones no leídas que entran.  |
| `AUDITORIAS_PLAN_HORIZONTE_DIAS` | `400` | Planificación de auditorías: días hacia delante hasta los que se calculan las ocurrencias de una regla de recurrencia.  |
| `INTEGRACIONES_REFRESCO_MARGEN_S` | `120` | Integraciones de colaboración: segundos antes de caducar el token a los que ya se refresca.  |
| `SD_GOBIERNO_VENTANA_DIAS` | `30` | Gobierno del service desk: ventana corta (días) de las comprobaciones de cumplimiento.  |
| `SD_GOBIERNO_VENTANA_LARGA_DIAS` | `90` | Gobierno del service desk: ventana larga (días) de las comprobaciones de cumplimiento.  |
| `SD_CAMBIOS_HISTORIAL_DIAS` | `28` | Impacto de cambios: días de historial de incidencias que se usan para el riesgo y la matriz día-hora.  |
| `CMDB_RIESGO_VENTANA_DIAS` | `30` | Riesgo de software: días hacia atrás de los intentos de explotación que cuentan.  |
| `CMDB_RIESGO_TENDENCIA_DIAS` | `7` | Riesgo de software: días atrás de la foto con la que se compara la tendencia.  |
| `DEMANDA_VENTANA_DIAS` | `90` | Demanda: días hacia atrás de los cierres y saltos de proceso que se analizan.  |

**Políticas de cuenta (`app/core/config_groups/seguridad_de_cuentas_config.py`, 23-11-2026) — 26 variables**

| Nombre | Defecto | Significado |
|---|---|---|
| `PASSWORD_MAX_LENGTH` | `128` | Política de contraseñas — longitud máxima (NIST: permitir al menos 64). Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `PASSWORD_BLOCK_COMMON` | `True` | Política de contraseñas — rechaza contraseñas comunes o filtradas de la lista LOCAL (no se envía nada a terceros). Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `PASSWORD_BLOCK_PERSONAL` | `True` | Política de contraseñas — rechaza contraseñas que contengan el nombre de usuario, la parte local del correo o el nombre. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `PASSWORD_HISTORY_COUNT` | `5` | Política de contraseñas — las últimas N contraseñas no se pueden reutilizar (se guardan hashes bcrypt). 0 = sin historial. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `PASSWORD_MIN_AGE_HOURS` | `0` | Política de contraseñas — horas antes de poder cambiar de nuevo una contraseña (evita recorrer el historial). 0 = desactivado. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `PASSWORD_EXPIRY_DAYS` | `0` | Política de contraseñas — días hasta que caduca una contraseña y debe cambiarse al iniciar sesión. 0 = nunca (recomendación del NIST). Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `PASSWORD_EXPIRY_WARNING_DAYS` | `14` | Política de contraseñas — avisa tantos días antes de que caduque la contraseña. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `TEMP_PASSWORD_EXPIRY_HOURS` | `72` | Política de contraseñas — horas de validez de una contraseña temporal fijada por un administrador. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `LOGIN_LOCKOUT_NOTIFY_USER` | `True` | Bloqueo de cuenta — avisa al usuario cuando se bloquea su cuenta. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `MFA_REQUIRED_ROLES` | `'admin'` | MFA — roles base que deben usar un segundo factor (CSV). Vacío = ninguno (sigue aplicando el interruptor de toda la empresa). Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `MFA_REQUIRED_FOR_SENSITIVE` | `True` | MFA — obligatorio para quien tenga una capacidad sensible (administración, costes, personas, seguridad). Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `MFA_ALLOWED_METHODS` | `'totp,webauthn'` | MFA — segundos factores permitidos (CSV de totp, webauthn). Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `MFA_GRACE_DAYS` | `7` | MFA — días durante los que un usuario al que se acaba de exigir MFA aún puede iniciar sesión sin él. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `MFA_REMEMBER_DEVICE_DAYS` | `0` | MFA — días durante los que un dispositivo puede saltarse el desafío de MFA tras superar uno. 0 = desactivado. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `SESSION_MAX_HOURS` | `0` | Sesiones — duración máxima absoluta desde el inicio de sesión (horas). 0 = sin tope (NIST AAL2: 24). Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `SESSION_MAX_CONCURRENT` | `0` | Sesiones — máximo de sesiones simultáneas por usuario; se cierra la más antigua. 0 = ilimitadas. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `ACCESS_IP_ALLOWLIST` | `''` | Acceso — IP/CIDR autorizadas a iniciar sesión y usar la API (CSV). Vacío = cualquiera. El superadmin de la plataforma está exento. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `ACCESS_HOURS` | `''` | Acceso — franja horaria permitida HH:MM-HH:MM en la zona horaria de la empresa (puede cruzar la medianoche). Vacío = a cualquier hora. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `ACCESS_DAYS` | `'1,2,3,4,5,6,7'` | Acceso — días de la semana ISO permitidos (1 = lunes) cuando ACCESS_HOURS está definido. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `ACCESS_HOURS_EXEMPT_ROLES` | `'admin'` | Acceso — roles base exentos de la franja horaria (CSV). Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `ACCESS_BLOCKED_COUNTRIES` | `''` | Acceso — países ISO-3166 alfa-2 bloqueados (CSV). Solo actúa cuando se conoce el país (cabecera de proxy de confianza o GEOIP_LOOKUP_ENABLED). Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `ACCOUNT_INACTIVE_DISABLE_DAYS` | `0` | Cuentas — el trabajo diario desactiva las cuentas sin inicio de sesión durante estos días. 0 = desactivado. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `SECURITY_SOD_TWO_ADMINS` | `False` | Segregación de funciones — los cambios de política de seguridad y los restablecimientos de MFA requieren un segundo administrador. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `SECURITY_ALERT_FAILED_LOGINS` | `20` | Alertas — inicios de sesión fallidos en 15 minutos en la empresa que alertan a los administradores. 0 = desactivado. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `SOC_FUERZA_BRUTA_VENTANA_MIN` | `10` | SOC (`security_observability`) — ventana en minutos de fallos de login por IP (23-11-2026: antes constante). |
| `SOC_FUERZA_BRUTA_FALLOS` | `5` | SOC — fallos por IP en la ventana que abren una detección de fuerza bruta. |
| `SOC_CRED_STUFFING_USUARIOS` | `3` | SOC — usuarios distintos atacados por una IP que la convierten en credential stuffing (antes `CRED_STUFFING_THRESHOLD`=20 sin usar y `3` fijo). |
| `SOC_MFA_FALLOS` | `3` | SOC — fallos de MFA de una persona en 15 min que abren una detección. |
| `SECURITY_ALERT_NEW_IP` | `True` | Alertas — avisa a los administradores cuando un usuario inicia sesión desde una IP que nunca se había visto para él. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |
| `ACCESS_REVIEW_INTERVAL_DAYS` | `90` | Revisión de accesos — una campaña debe cerrarse al menos cada tantos días (informe de cumplimiento). 0 = no se exige. Por empresa (`account_security`/`password_policy`), docs/seguridad/politicas_de_cuenta.md. |

**IA (`config_groups/ai_config.py`) — 26 variables**

| Nombre | Defecto | Significado |
|---|---|---|
| `AI_PROVIDER` | `''` | Proveedor de IA a nivel de despliegue (último paso de la cadena org→global→env). |
| `AI_API_KEY` | `''` | Clave de AI_PROVIDER. |
| `AI_MODEL` | `''` | Modelo de AI_PROVIDER. |
| `AI_BASE_URL` | `''` | URL base (Ollama/Azure). |
| `ANTHROPIC_API_KEY` | `''` | Alias heredado de `AI_PROVIDER=anthropic` + `AI_API_KEY`. |
| `ANTHROPIC_API_URL` | `'https://api.anthropic.com/v1'` | URL base de la API del proveedor. |
| `ANTHROPIC_DOCS_URL` | `'https://www.anthropic.com/docs'` | Enlace a la documentación del proveedor que se muestra en la interfaz. |
| `OPENAI_API_URL` | `'https://api.openai.com/v1'` | URL base de la API del proveedor. |
| `OPENAI_DOCS_URL` | `'https://platform.openai.com/docs'` | Enlace a la documentación del proveedor que se muestra en la interfaz. |
| `GEMINI_API_URL` | `'https://generativelanguage.googleapis.com/v1beta'` | URL base de la API del proveedor. |
| `GEMINI_DOCS_URL` | `'https://developers.google.com/ai'` | Enlace a la documentación del proveedor que se muestra en la interfaz. |
| `DEEPSEEK_API_URL` | `'https://api.deepseek.com/v1'` | URL base de la API del proveedor. |
| `DEEPSEEK_DOCS_URL` | `'https://docs.deepseek.ai'` | Enlace a la documentación del proveedor que se muestra en la interfaz. |
| `GROQ_API_URL` | `'https://api.groq.com/openai/v1'` | URL base de la API del proveedor. |
| `GROQ_DOCS_URL` | `'https://docs.groq.com'` | Enlace a la documentación del proveedor que se muestra en la interfaz. |
| `MISTRAL_API_URL` | `'https://api.mistral.ai/v1'` | URL base de la API del proveedor. |
| `MISTRAL_DOCS_URL` | `'https://docs.mistral.ai'` | Enlace a la documentación del proveedor que se muestra en la interfaz. |
| `OLLAMA_BASE_URL` | `'http://localhost:11434'` | URL base de la API del proveedor. |
| `OLLAMA_DOCS_URL` | `'https://ollama.com/docs'` | Enlace a la documentación del proveedor que se muestra en la interfaz. |
| `AZURE_OPENAI_API_URL` | `''` | URL base de la API del proveedor. |
| `AZURE_OPENAI_DOCS_URL` | `'https://oai.azure.com'` | Enlace a la documentación del proveedor que se muestra en la interfaz. |
| `CONTECFLOW_AI_MODEL` | `''` | Modelo por defecto cuando el proveedor no tiene uno; vacío = el `predeterminado` del catálogo para ese proveedor (`app/core/ai_models.json`). |
| `SEMANTIC_EMBEDDINGS_BACKEND` | `'tfidf'` | `tfidf` (por defecto) o backend transformer (necesita requirements-ml.txt). |
| `SEMANTIC_RETRAIN_INTERVAL_HOURS` | `24` | Asignación por IA — cada cuántas horas se reconstruyen los perfiles de cada empresa (texto desde su historial + embeddings). La tarea `app.worker.semantic_reentrenar` corre cada hora (:23) y actúa cuando la hora UTC es múltiplo del intervalo (24 → 00:23 UTC; 168 → semanal); 0: nunca (23-11-2026). |
| `OPENAI_API_KEY` | `''` | Clave de OpenAI (STT y alternativa). |
| `OPENAI_STT_MODEL` | `'gpt-4o-mini-transcribe'` | Modelo de transcripción de OpenAI. |
| `AI_COST_ALERT_USD_PER_DAY` | `10.0` | Umbral de alerta del gasto diario en IA. |

**SLA (`config_groups/sla_config.py`) — 20 variables**

| Nombre | Defecto | Significado |
|---|---|---|
| `SLA_P1_RESPONSE_HOURS` | `1.0` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_P1_RESOLUTION_HOURS` | `4.0` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_P2_RESPONSE_HOURS` | `4.0` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_P2_RESOLUTION_HOURS` | `8.0` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_P3_RESPONSE_HOURS` | `8.0` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_P3_RESOLUTION_HOURS` | `24.0` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_P4_RESPONSE_HOURS` | `24.0` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_P4_RESOLUTION_HOURS` | `72.0` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_BUSINESS_HOURS_ONLY` | `True` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_BUSINESS_START_HOUR` | `8` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_BUSINESS_END_HOUR` | `18` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_BUSINESS_DAYS` | `'1,2,3,4,5'` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_PREDICTION_HOURS_CRITICAL` | `4` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_PREDICTION_HOURS_HIGH` | `8` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_PREDICTION_HOURS_MEDIUM` | `24` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_PREDICTION_HOURS_LOW` | `72` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_PREDICTION_WARNING_PCT` | `0.7` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_PREDICTION_SEVERITY_CRITICAL_H` | `1.0` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_PREDICTION_SEVERITY_HIGH_H` | `4.0` | Objetivos de SLA / horario laboral / predicción de incumplimiento (horas, %). |
| `SLA_AT_RISK_WINDOW_HOURS` | `2.0` | Ventana de riesgo del wallboard y del panel de SLA (horas); clave en vivo `sla`. |

**Puntuaciones de salud (`config_groups/health_config.py`) — 25 variables**

| Nombre | Defecto | Significado |
|---|---|---|
| `HEALTH_NPS_LOOKBACK_DAYS` | `90` | Pesos y umbrales de la puntuación de salud del cliente. |
| `HEALTH_TICKET_LOOKBACK_DAYS` | `30` | Pesos y umbrales de la puntuación de salud del cliente. |
| `HEALTH_DEFAULT_NO_DATA` | `70.0` | Pesos y umbrales de la puntuación de salud del cliente. |
| `HEALTH_PORTAL_BASE_SCORE` | `30.0` | Pesos y umbrales de la puntuación de salud del cliente. |
| `HEALTH_PORTAL_SCORE_PER_SESSION` | `7.0` | Pesos y umbrales de la puntuación de salud del cliente. |
| `HEALTH_WEIGHT_NPS` | `0.4` | Pesos y umbrales de la puntuación de salud del cliente. |
| `HEALTH_WEIGHT_DELIVERY` | `0.2` | Pesos y umbrales de la puntuación de salud del cliente. |
| `HEALTH_WEIGHT_BUDGET` | `0.15` | Pesos y umbrales de la puntuación de salud del cliente. |
| `HEALTH_WEIGHT_TICKETS` | `0.15` | Pesos y umbrales de la puntuación de salud del cliente. |
| `HEALTH_WEIGHT_PORTAL` | `0.1` | Pesos y umbrales de la puntuación de salud del cliente. |
| `HEALTH_THRESHOLD_EXCELLENT` | `80.0` | Pesos y umbrales de la puntuación de salud del cliente. |
| `HEALTH_THRESHOLD_GOOD` | `60.0` | Pesos y umbrales de la puntuación de salud del cliente. |
| `HEALTH_THRESHOLD_AT_RISK` | `40.0` | Pesos y umbrales de la puntuación de salud del cliente. |
| `FDE_SALUD_PESO_USO` | `0.1` | Salud de la cuenta FDE: peso del componente «uso del producto por el cliente» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. |
| `FDE_SALUD_PESO_INCIDENCIAS` | `0.15` | Salud de la cuenta FDE: peso del componente «incidencias abiertas» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. |
| `FDE_SALUD_PESO_SLA` | `0.15` | Salud de la cuenta FDE: peso del componente «cumplimiento de SLA» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. |
| `FDE_SALUD_PESO_NPS` | `0.15` | Salud de la cuenta FDE: peso del componente «NPS del cliente» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. |
| `FDE_SALUD_PESO_UAT` | `0.1` | Salud de la cuenta FDE: peso del componente «aceptación (UAT)» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. |
| `FDE_SALUD_PESO_VALOR` | `0.15` | Salud de la cuenta FDE: peso del componente «valor entregado» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. |
| `FDE_SALUD_PESO_HITOS` | `0.1` | Salud de la cuenta FDE: peso del componente «hitos cumplidos» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. |
| `FDE_SALUD_PESO_RIESGOS` | `0.1` | Salud de la cuenta FDE: peso del componente «riesgos abiertos» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. |
| `FDE_SALUD_PENALIZACION_INCIDENCIA` | `'25,10,4,1'` | Salud de la cuenta FDE: puntos que resta cada incidencia abierta según prioridad P1,P2,P3,P4. |
| `FDE_SALUD_PENALIZACION_RIESGO` | `10.0` | Salud de la cuenta FDE: puntos que resta cada riesgo abierto. |
| `FDE_SALUD_VERDE_DESDE` | `70.0` | Salud de la cuenta FDE: verde desde esta puntuación (0-100). |
| `FDE_SALUD_ROJO_POR_DEBAJO` | `45.0` | Salud de la cuenta FDE: rojo por debajo de esta puntuación; al pasar a rojo, alerta `fde_account_red`. |
| `PROJECT_HEALTH_WEIGHT_SCHEDULE` | `0.3` | Pesos y umbrales de la puntuación de salud del proyecto. |
| `PROJECT_HEALTH_WEIGHT_BUDGET` | `0.25` | Pesos y umbrales de la puntuación de salud del proyecto. |
| `PROJECT_HEALTH_WEIGHT_QUALITY` | `0.2` | Pesos y umbrales de la puntuación de salud del proyecto. |
| `PROJECT_HEALTH_WEIGHT_VELOCITY` | `0.15` | Pesos y umbrales de la puntuación de salud del proyecto. |
| `PROJECT_HEALTH_WEIGHT_CLIENT` | `0.1` | Pesos y umbrales de la puntuación de salud del proyecto. |
| `PROJECT_HEALTH_TRAFFIC_GREEN` | `70.0` | Pesos y umbrales de la puntuación de salud del proyecto. |
| `PROJECT_HEALTH_TRAFFIC_YELLOW` | `45.0` | Pesos y umbrales de la puntuación de salud del proyecto. |
| `PROJECT_HEALTH_BUDGET_RATIO_GOOD` | `0.8` | Pesos y umbrales de la puntuación de salud del proyecto. |
| `PROJECT_HEALTH_BUDGET_RATIO_OK` | `1.0` | Pesos y umbrales de la puntuación de salud del proyecto. |
| `PROJECT_HEALTH_BUDGET_RATIO_WARN` | `1.2` | Pesos y umbrales de la puntuación de salud del proyecto. |
| `EVM_INDEX_GREEN_MIN` | `0.9` | Semáforo EVM: CPI/SPI en verde desde este valor (TCPI por su inverso). |
| `EVM_INDEX_RED_BELOW` | `0.85` | Semáforo EVM: CPI/SPI en rojo por debajo de este valor (TCPI por su inverso). |
| `PLANNING_WORKDAYS` | `'1,2,3,4,5'` | Planificador de proyectos, nivelación, curva S y cartera (rev. 173): planificador — días laborables de la empresa (ISO, CSV); los festivos vienen de Configuración › Festivos. |
| `PLANNING_CRITICAL_FLOAT_DAYS` | `0.0` | Planificador de proyectos, nivelación, curva S y cartera (rev. 173): planificador — una tarea es crítica con una holgura total de hasta (días laborables). |
| `PLANNING_NEAR_CRITICAL_FLOAT_DAYS` | `3.0` | Planificador de proyectos, nivelación, curva S y cartera (rev. 173): planificador — casi crítica con una holgura total de hasta (días laborables). |
| `PLANNING_AUTO_RECALCULATE` | `True` | Planificador de proyectos, nivelación, curva S y cartera (rev. 173): planificador — recalcula la ruta crítica cuando cambian fechas, dependencias o estimaciones. |
| `LEVELING_OVERALLOCATION_PCT` | `100.0` | Planificador de proyectos, nivelación, curva S y cartera (rev. 173): nivelación — sobreasignado por encima de este % de la jornada de la persona. |
| `LEVELING_HORIZON_DAYS` | `120` | Planificador de proyectos, nivelación, curva S y cartera (rev. 173): nivelación — días hacia delante que mira. |
| `RESOURCE_UNDERUSE_PCT` | `50.0` | Planificador de proyectos, nivelación, curva S y cartera (rev. 173): recursos — infrautilizado por debajo de este % de la capacidad. |
| `RESOURCE_AVAILABILITY_WEEKS` | `8` | Planificador de proyectos, nivelación, curva S y cartera (rev. 173): recursos — semanas que se muestran en la disponibilidad y las alertas. |
| `EVM_SNAPSHOTS_ENABLED` | `True` | Planificador de proyectos, nivelación, curva S y cartera (rev. 173): valor ganado — guarda un punto diario de curva S por proyecto activo. |
| `EVM_CURVE_MAX_POINTS` | `365` | Planificador de proyectos, nivelación, curva S y cartera (rev. 173): valor ganado — puntos de curva S devueltos (los más recientes). |
| `PORTFOLIO_MIN_SCORE_TO_ADVANCE` | `50.0` | Planificador de proyectos, nivelación, curva S y cartera (rev. 173): cartera — puntuación mínima de la propuesta (0-100) para pasar una puerta (gate). |

**Motor semántico (`config_groups/semantic_config.py`) — 10 variables**

| Nombre | Defecto | Significado |
|---|---|---|
| `SEM_THRESHOLD_EXPERT_CACHE` | `0.92` | Pesos y umbrales del clasificador semántico. |
| `SEM_THRESHOLD_CRITICAL` | `0.9` | Pesos y umbrales del clasificador semántico. |
| `SEM_THRESHOLD_HIGH` | `0.72` | Pesos y umbrales del clasificador semántico. |
| `SEM_THRESHOLD_MEDIUM` | `0.58` | Pesos y umbrales del clasificador semántico. |
| `SEM_THRESHOLD_LOW` | `0.45` | Pesos y umbrales del clasificador semántico. |
| `SEM_WEIGHT_PROFILE` | `0.4` | Pesos y umbrales del clasificador semántico. |
| `SEM_WEIGHT_HISTORY` | `0.6` | Pesos y umbrales del clasificador semántico. |
| `SEM_TOP_K_HISTORY` | `3` | Pesos y umbrales del clasificador semántico. |
| `SEM_MULTI_ROLE_FACTOR` | `0.7` | Pesos y umbrales del clasificador semántico. |
| `EMBEDDING_MODEL_NAME` | `'all-MiniLM-L6-v2'` | Modelo sentence-transformers del backend `transformer` cuando la configuración semántica de la organización no fija ninguno. |

**Service desk (`config_groups/service_desk_config.py`) — 32 variables**

| Nombre | Defecto | Significado |
|---|---|---|
| `SD_NOTIFY_REQUESTER_ON_CREATE` | `True` | Interruptor de correo del service desk. |
| `SD_NOTIFY_REQUESTER_ON_REPLY` | `True` | Interruptor de correo del service desk. |
| `SD_NOTIFY_REQUESTER_ON_RESOLVE` | `True` | Interruptor de correo del service desk. |
| `SD_NOTIFY_AGENTS_BY_EMAIL` | `True` | Interruptor de correo del service desk. |
| `SD_INBOUND_ADDRESS` | `''` | Dirección del buzón de soporte. |
| `SD_INBOUND_REQUIRE_SENDER_AUTH` | `True` | Un correo entrante actúa como la persona de su `From` solo si SPF/DKIM/DMARC pasaron en `Authentication-Results`; si no, comenta como remitente externo (auditoría 2026-11-22, A-SD6). En vivo (`service_desk`). |
| `SD_INBOUND_AUTHSERV_ID` | `''` | Servidor de correo (authserv-id) cuya cabecera `Authentication-Results` es de confianza; vacío: la cabecera superior. En vivo (`service_desk`). |
| `TWILIO_PHONE_NUMBERS` | `''` | Números de Twilio de una organización (E.164, CSV), definidos por organización; el valor del entorno no enruta. |
| `SD_REOPEN_ON_REPLY` | `True` | Reabre el ticket resuelto al recibir una respuesta. |
| `SD_CHANNEL_TICKET_TYPE` | `'incident'` | Tipo de ticket de los tickets creados por canal. |
| `SD_MAIL_MAX_PER_RUN` | `50` | Correos leídos en cada ejecución del buzón. |
| `SD_MAIL_MAX_ATTACHMENT_MB` | `15` | Tope de adjuntos. |
| `SD_CAB_GROUP_ID` | `''` | Grupo aprobador del CAB. |
| `SD_CAB_APPROVAL_RULE` | `'majority'` | Regla del CAB `majority`/… |
| `SD_CHANGE_AUTO_APPROVE_MAX_RISK` | `30` | Aprueba automáticamente los cambios con riesgo igual o inferior a este. |
| `SD_STANDARD_CHANGE_MAX_FAILURE_PCT` | `20` | Suspende un modelo de cambio estándar por encima de esta tasa de fallos (%). |
| `SD_STANDARD_CHANGE_MIN_CLOSURES` | `5` | Cierres necesarios para que cuente la tasa de fallos de un modelo estándar. |
| `SD_STANDARD_CHANGE_REVIEW_DAYS` | `365` | Días que un modelo de cambio estándar permanece aprobado (revisión periódica). |
| `SD_EVENT_SEVERITY_MAP` | `JSON map (see code)` | Mapa JSON severidad de monitorización → prioridad. |
| `SD_EVENT_AUTO_RESOLVE` | `True` | Resuelve automáticamente al recibir el evento de recuperación. |
| `SD_ONCALL_PRIORITIES` | `'p1_critical,p2_high'` | Prioridades que avisan a la guardia. |
| `SD_ONCALL_SMS` | `True` | Envía SMS a la guardia. |
| `SD_KB_REQUIRE_REVIEW` | `False` | Los artículos de la KB necesitan revisión. |
| `SD_KB_REVIEWER_GROUP_ID` | `''` | Grupo revisor de la KB. |
| `SD_KB_RAG_MIN_SCORE_VECTOR` | `0.35` | Coseno mínimo para citar un artículo de la KB. |
| `SD_KB_RAG_MIN_SCORE_WORDS` | `0.5` | Sin modelo de frases: proporción de palabras para citar un artículo. |
| `SD_KB_RAG_MAX_SOURCES` | `3` | Artículos de la KB por respuesta de IA. |
| `SD_KB_CORRECTION_MATCH` | `0.8` | Similitud para que se aplique una corrección de un experto. |
| `SD_KB_STALE_DAYS` | `180` | Días antes de que un artículo publicado se marque como obsoleto (0: desactivado). |
| `SD_KB_CONTRADICTION_SIMILARITY` | `0.75` | Similitud para que dos artículos se comparen con IA. |
| `SD_KB_CONTRADICTION_MAX_PAIRS` | `10` | Pares de artículos comparados con IA en cada ejecución diaria (0: desactivado). |
| `SD_TIME_TO_TIMESHEET` | `True` | Las horas de los tickets se imputan a las hojas de horas. |
| `SD_ASSET_REFRESH_DAYS` | `7` | Cadencia de actualización de activos. |
| `SD_AUTO_CLOSE_HOURS_AFTER_RESOLUTION` | `72` (1-720) | Autorresolución con IA: horas por defecto tras la resolución antes del cierre automático; cada empresa lo sobrescribe en su configuración de autorresolución. |
| `SD_VALIDATION_WINDOW_HOURS` | `48` (1-720) | Autorresolución con IA: ventana por defecto (h) para detectar una reapertura; sobrescribible por empresa en la misma configuración. |
| `KEDB_DEFAULT_REVIEW_DAYS` | `90` (7-365) | Errores conocidos: periodo de revisión al publicar o revisar; clave en vivo `service_desk`. |
| `SD_EVENT_MAX_ATTEMPTS` | `5` | Tope de reintentos de eventos de ticket. |
| `SD_EVENT_KEEP_DAYS` | `30` | Días que un evento de ticket ya entregado sigue en la bandeja de salida antes de borrarse (lo auditable está en la auditoría común desde la 243). |
| `SD_EVENT_BATCH_SIZE` | `200` | Tamaño de lote de eventos de ticket. |


**Más ajustes** (generados a partir del código: valor por defecto de `Settings`, texto de la etiqueta del ajuste en vivo, de la descripción del campo o del comentario que lo precede):

| Variable | Defecto | Significado |
|---|---|---|
| `AUTOMATIONS_ENABLED` | `True` | Las reglas se ejecutan con los eventos y en el barrido periódico (desactivado: solo la simulación) |
| `AUTOMATIONS_MAX_CHAIN_DEPTH` | `3` | Una regla puede disparar otra hasta esta profundidad |
| `AUTOMATIONS_EVENT_BATCH_SIZE` | `200` | Eventos procesados por ejecución |
| `AUTOMATIONS_EVENT_MAX_ATTEMPTS` | `3` | Intentos por evento antes de dejarlo como fallido |
| `AUTOMATIONS_SCAN_MINUTES` | `15` | Barrido periódico de automatizaciones (tareas vencidas, presupuesto, hojas de horas sin enviar): cada cuántos minutos se ejecuta. |
| `AUTOMATIONS_DEADLINE_DAYS` | `2` | «Tarea próxima a vencer»: días antes del vencimiento |
| `AUTOMATIONS_TIMESHEET_WEEKDAY` | `5` | «Hoja de horas sin enviar»: a partir de este día de la semana (ISO, 1=lun … 7=dom) |
| `AUTOMATIONS_WEBHOOK_TIMEOUT_SECONDS` | `10` | Acción de webhook — timeout (s) |
| `NOTIFICATIONS_DIGEST_HOUR` | `8` | Resumen diario de avisos — hora local (0-23) a partir de la cual se envía por correo |
| `NOTIFICATIONS_DIGEST_MAX_ITEMS` | `20` | Resumen diario de avisos — máximo de avisos listados |
| `NOTIFICATIONS_ALERTS_TIME` | `08:00` | Motor de alertas — hora local (HH:MM) en la zona horaria de cada empresa (clave en vivo `automations`, 19-11-2026) |
| `NOTIFICATIONS_BUDGET_CAMPAIGN_TIME` | `08:30` | Recordatorio de la campaña de presupuesto — hora local (HH:MM) en la zona horaria de cada empresa |
| `NOTIFICATIONS_MISSING_IMPUTATIONS_TIME` | `18:00` | Recordatorio de imputaciones de horas pendientes — hora local (HH:MM); solo a las personas cuyo horario efectivo tiene trabajo ese día |
| `NOTIFICATIONS_PERF_REMINDERS_TIME` | `09:00` | Recordatorios de evaluaciones de desempeño — hora local (HH:MM) en la zona horaria de cada empresa (19-11-2026; antes 09:00 del worker) |
| `UMBRAL_PRESUPUESTO_AVISO_PCT` | `70.0` | Presupuesto consumido — aviso por encima de este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_PRESUPUESTO_CRITICO_PCT` | `90.0` | Presupuesto consumido — crítico por encima de este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_CARGA_AVISO_PCT` | `85.0` | Carga de recursos — alta por encima de este % de la capacidad. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_CARGA_CRITICO_PCT` | `100.0` | Carga de recursos — sobrecargado por encima de este % de la capacidad. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_SOBRECARGA_HORAS_SEMANA` | `42.0` | Burnout — una semana con más horas que esta cuenta como semana sobrecargada. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_SLA_AVISO_PCT` | `90.0` | Cumplimiento de SLA — aviso por debajo de este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_SLA_CRITICO_PCT` | `75.0` | Cumplimiento de SLA — crítico por debajo de este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_OKR_AVISO_PCT` | `60.0` | Progreso de OKR — aviso por debajo de este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_OKR_CRITICO_PCT` | `30.0` | Progreso de OKR — crítico por debajo de este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_NPS_AVISO` | `50.0` | NPS — aviso por debajo de este valor (-100..100). Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_NPS_CRITICO` | `0.0` | NPS — crítico por debajo de este valor (-100..100). Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_MARGEN_AVISO_PCT` | `50.0` | Margen — aviso por debajo de este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_MARGEN_CRITICO_PCT` | `30.0` | Margen — crítico por debajo de este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_SPRINT_COMPLETITUD_AVISO_PCT` | `80.0` | Finalización del sprint — aviso por debajo de este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_SPRINT_COMPLETITUD_CRITICO_PCT` | `50.0` | Finalización del sprint — crítico por debajo de este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_SPRINT_VELOCIDAD_AVISO_PCT` | `85.0` | Ratio de velocidad del sprint — aviso por debajo de este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_SPRINT_VELOCIDAD_CRITICO_PCT` | `50.0` | Ratio de velocidad del sprint — crítico por debajo de este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_APROBACION_RIESGO_SLA_AVISO_PCT` | `50.0` | Aprobaciones — aviso de riesgo de SLA del paso desde este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_APROBACION_RIESGO_SLA_CRITICO_PCT` | `80.0` | Aprobaciones — riesgo de SLA del paso crítico desde este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_APROBACION_RECHAZO_AVISO_PCT` | `10.0` | Aprobaciones — aviso de tasa de rechazo desde este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_APROBACION_RECHAZO_CRITICO_PCT` | `25.0` | Aprobaciones — tasa de rechazo crítica desde este %. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_APROBACION_PENDIENTES_CRITICO` | `3.0` | Aprobaciones — un paso con tantas solicitudes pendientes es crítico. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_APROBACION_DECISION_HORAS` | `24.0` | Aprobaciones — un paso que tarda en decidir estas horas o más es lento. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_VENCIMIENTO_HORIZONTE_DIAS` | `90` | Vencimientos — muestra lo que vence dentro de estos días. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_VENCIMIENTO_AVISO_DIAS` | `30` | Vencimientos — aviso cuando quedan estos días o menos. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_VENCIMIENTO_CRITICO_DIAS` | `14` | Vencimientos — crítico cuando quedan estos días o menos. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_HITOS_HORIZONTE_DIAS` | `60` | Portal de clientes — próximos hitos dentro de estos días. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `UMBRAL_HITOS_INMINENTE_DIAS` | `7` | Portal de clientes — un hito a menos de estos días es inminente. Umbral por métrica (19-11-2026, `app/core/umbrales.py`). En vivo (`semaforos`). |
| `BPMN_MAX_AUTOMATIC_STEPS` | `500` | BPM — pasos automáticos seguidos antes de que una instancia falle (protección contra bucles) |
| `BPMN_MAX_XML_BYTES` | `2000000` | BPM — tamaño máximo del XML de un diagrama (mayor: 413) |
| `BPMN_MAX_VARIABLES_BYTES` | `65536` | BPM — tamaño máximo de las variables de una instancia en JSON (mayor: 413) |
| `SMTP_TLS_VERIFY` | `True` | Verifica el certificado y el nombre del servidor SMTP (SMTP_SSL en 465 y STARTTLS). Apagarlo solo para un relé interno con certificado autofirmado: sin verificación, un intermediario puede leer el correo y la contraseña (`config_groups/seguridad_salida_config.py`). |
| `BPMN_SERVICE_RETRIES` | `3` | BPM — reintentos de una acción automática antes de abrir un incidente (0-20; docs/BPM.md). Sobrescribible en vivo por empresa. |
| `BPMN_STUCK_HOURS` | `72` | BPM — horas que un paso pendiente espera antes de contar su instancia como atascada (métricas de `/bpm`). Sobrescribible en vivo por empresa. |
| `BPMN_SEGREGACION_DE_FUNCIONES` | `False` | BPM — segregación de funciones: quien diseña o publica una versión no aprueba en sus instancias. Apagado de serie; por empresa en vivo. |
| `FLUJOS_PLAZOS_EN_HORARIO_LABORAL` | `False` | Flujos (paso 2 de FLUJOS_EN_BPM, P1) — el vencimiento de un paso de aprobación (`timeout_hours`, recordatorios) y el plazo de una fase de demanda cuentan horas laborables del calendario SLA de la empresa (jornada, días y festivos) en vez de horas de reloj. Apagado de serie (como antes); por empresa en vivo. |
| `FLUJOS_EN_MOTOR_BPMN` | `True` | Flujos (FLUJOS_EN_BPM P4, 30-11-2026) — las ejecuciones nuevas de los flujos de automatización y del diseñador del Service Desk arrancan en el motor BPMN común. Apagado en una empresa, lo nuevo de esa empresa vuelve al motor de antes mientras este no se haya retirado (P6); lo que ya corre termina donde empezó. Por empresa en vivo. |
| `BI_TOKEN_DAILY_REQUEST_LIMIT` | `10000` | Tokens BI — peticiones al día por token (0 = sin límite). |
| `BI_BOOKMARK_SHARE_DAYS` | `30` | Marcadores BI — días que vale un enlace compartido (0 = sin caducidad). |
| `RECURRING_TASKS_MAX_CATCHUP` | `10` | Tareas recurrentes — máximo de ocurrencias atrasadas que se crean al ponerse al día. |
| `COLLAB_TUS_TTL_HOURS` | `24` | Subidas del chat — horas antes de purgar una subida reanudable sin terminar. |
| `DOC_COLLAB_HISTORY_MAX` | `200` | Documentos coeditados — instantáneas que se guardan en el historial (0 = sin límite). |
| `AI_CONTRACT_MAX_PAGES` | `200` | Análisis de contratos con IA — máximo de páginas del PDF que se leen (0 = sin límite). |
| `QB_MINOR_VERSION` | `65` | QuickBooks — versión menor de la API cuando la integración no fija una. |
| `BI_DELIVERY_ALLOWED_DOMAINS` | `''` | Informes BI programados — dominios de correo externos admitidos como destinatarios (CSV; vacío = solo personas de la empresa). |
| `BI_DELIVERY_MAX_ROWS` | `5000` | Informes BI programados — filas por informe entregado. |
| `OVERTIME_LEGAL_ANNUAL_CAP_HOURS` | `80.0` | Horas extra — tope legal anual por persona (80 h, art. 35.2 del Estatuto de los Trabajadores; 0 = sin tope). |
| `SD_AUTONOMOUS_AGENT_ENABLED` | `False` | Agente autónomo — revisa los tickets nuevos cada 5 min (comenta y puede resolver) |
| `SD_AUTONOMY_RESOLVE_THRESHOLD` | `0.8` | Agente autónomo — confianza para resolver por sí solo (0-1) |
| `SD_AUTONOMY_SUGGEST_THRESHOLD` | `0.5` | Agente autónomo — confianza para comentar un playbook (0-1) |
| `SD_AUTONOMOUS_AGENT_MODE` | `suggest` | Agente autónomo — modo: suggest (un agente aplica la propuesta) o execute |
| `SD_AUTONOMOUS_DISABLED_PLAYBOOKS` | — | Agente autónomo — playbooks integrados desactivados para la empresa (CSV de ids) |
| `SD_QUEUE_SLA_RISK_WEIGHT` | `0.65` | Cola de riesgo — peso del riesgo de SLA frente al valor de negocio (0-1) |
| `SD_DUPLICATE_WINDOW_DAYS` | `14` | Duplicados — días hacia atrás desde el ticket para buscar similares (0: sin límite) |
| `SD_DUPLICATE_MIN_SIMILARITY` | `0.35` | Duplicados — similitud mínima (0-1) para proponer un ticket |
| `SD_DUPLICATE_MAX_CANDIDATES` | `5` | Duplicados — máximo de candidatos mostrados (0: todos) |
| `SD_PRESENCE_TTL_SECONDS` | `45` | Aviso de colisión — segundos sin latido tras los cuales un visor se da de baja |
| `SD_PORTAL_ASSISTANT_ACTION_TTL_MINUTES` | `15` | Asistente del portal — minutos durante los que se puede confirmar una acción propuesta |
| `SD_PORTAL_ASSISTANT_MIN_MATCH` | `0.2` | Asistente del portal — similitud mínima (0-1) para proponer un servicio del catálogo |
| `SD_PASSWORD_RESET_SERVICE_ID` | — | Asistente del portal — servicio del catálogo que restablece contraseñas (vacío: no se ofrece) |
| `SD_PORTAL_ASSISTANT_AI` | `true` | Asistente del portal — usar la IA (función 'portal_valor' del AI Hub; tope de tokens en `PORTAL_ASISTENTE_CUENTA_MAX_TOKENS`); desactivado: coincidencia por palabras clave |
| `SD_SLACK_TICKET_CHANNEL` | — | Slack — id del canal donde se publica la tarjeta de cada ticket nuevo (su hilo queda vinculado al ticket; vacío: desactivado) |
| `SD_SLACK_INTAKE_CHANNELS` | — | Slack — ids de los canales de entrada (CSV): cada mensaje de primer nivel abre un ticket vinculado a su hilo |
| `SD_CHANNEL_MAX_ATTACHMENT_MB` | `16` | Canales — tamaño máximo de adjunto recibido o enviado por WhatsApp/Slack (MB) |
| `AI_LOCAL_HTTP_TIMEOUT_SECONDS` | `120` | Llamada a Ollama (modelo local) — timeout (s) |
| `AI_PROVIDER_ERROR_COOLDOWN_SECONDS` | `300` | Un proveedor que falla se aparta durante (s) y luego se reintenta |
| `MCP_WRITE_MODE` | `'off'` | MCP — herramientas que escriben: off (ocultas), approval (una persona aprueba cada llamada) o direct |
| `MCP_RATE_LIMIT_PER_MINUTE` | `60` | MCP — llamadas por minuto de cada credencial (o sesión); por encima, 429 con Retry-After (0: sin límite propio) |
| `MCP_NOTEBOOK_ENABLED` | `False` | MCP — herramientas de «Mi cuaderno» para agentes de programación (cada persona sigue eligiendo qué cuadernos comparte) |
| `AI_DAILY_BUDGET_USD` | `0.0` | IA — tope de gasto diario por empresa en USD; las llamadas se detienen hasta las 00:00 UTC (0: sin tope) |
| `AI_DAILY_BUDGET_WARN_PCT` | `80.0` | IA — % del tope diario desde el que avisa el AI Hub |
| `AI_TEST_MAX_TOKENS` | `256` | Tope de tokens de la llamada «Probar» del proveedor; los modelos de razonamiento (Gemini 2.5, serie o) gastaban un tope de 10 tokens en pensar y no devolvían nada. |
| `AI_SHORT_ANSWER_MAX_TOKENS` | `256` | Tope de tokens de las llamadas de IA de respuesta corta (clasificar, elegir un id); los modelos de razonamiento necesitan margen para pensar antes de responder. |
| `AI_BRIEF_ANSWER_MAX_TOKENS` | `500` | Tope de tokens de las respuestas breves de IA (un JSON, una clasificación con motivo) (19-11-2026). |
| `AI_MEDIUM_ANSWER_MAX_TOKENS` | `800` | Tope de tokens de las respuestas medias de IA (resumen, narrativa). |
| `AI_LONG_ANSWER_MAX_TOKENS` | `1500` | Tope de tokens de las respuestas largas de IA (artículo, respuesta del asistente); valor por defecto de `call_ai_unified`. |
| `AI_CHAT_MAX_TOKENS` | `4000` | Tope de tokens de los turnos de chat con herramientas (NexusAssist, agente en segundo plano). |
| `AI_PROVIDER_DEFAULT_MAX_TOKENS` | `2000` | max_tokens de un proveedor configurado solo por .env. |
| `AI_DEFAULT_TEMPERATURE` | `0.7` | Temperatura de un proveedor configurado solo por .env. |
| `AI_AGENT_TURN_TIMEOUT_SECONDS` | `90` | NexusAgent — timeout por turno del modelo (s) |
| `AI_MODELS_LIST_TIMEOUT_SECONDS` | `30` | IA «Sincronizar modelos» — timeout (s) |
| `DEVELOPER_TOKEN_TTL_MINUTES` | `60` | TTL del token de aplicación del portal de desarrolladores (minutos) |
| `DATABASE_MIGRATIONS_URL` | `''` | Conexión del propietario para las migraciones y la configuración de RLS cuando `DATABASE_URL` usa el rol de aplicación sin privilegios (vacío: `DATABASE_URL`). |
| `DB_POOL_SIZE` | `10` | Conexiones fijas del pool principal por proceso (total = workers × (tamaño + extra)). |
| `DB_MAX_OVERFLOW` | `20` | Conexiones extra del pool principal por proceso. |
| `DB_POOL_TIMEOUT` | `10` | Segundos de espera de una conexión libre antes de fallar (mejor error rápido que cola). |
| `DB_POOL_RECYCLE` | `3600` | Segundos tras los que el pool recicla una conexión (PENDIENTE 55; antes fijo en el código). |
| `DB_APPLICATION_NAME` | `contecflow` | Nombre con el que el proceso se presenta a PostgreSQL (`application_name`): en `pg_stat_activity` se ve de quién es cada conexión. En Docker, `contecflow-api`, `contecflow-worker` y `contecflow-beat` (el motor analítico añade `-analitica`). |
| `DB_STATEMENT_TIMEOUT_MS` | `30000` | PENDIENTE 100: `statement_timeout` (ms) con el que se abre cada conexión de la API y de los scripts (motor principal, analítica y réplica; `app/db/tiempos_limite.py`). Una consulta que lo supera se cancela y la petición recibe 503 `operacion_demasiado_larga` (no un 500). `0` = la aplicación no lo fija (vale el del servidor o el del rol; con PgBouncer en modo transaction, `0` y `ALTER ROLE ... SET`). La analítica sigue fijando el suyo por transacción (`ANALITICA_TIEMPO_MAX_MS`). Alembic no lo lleva. |
| `AUDITORIA_ENCADENAR` | `al_confirmar` | PENDIENTE 128: `al_confirmar` inserta la fila de auditoría sin `seq` y la encadena justo antes del commit (el candado de la empresa dura solo eso); `al_insertar`, como antes: candado desde el INSERT hasta el commit |
| `REDIS_CACHE_URL` | `` | PENDIENTE 130: Redis solo de caché (`allkeys-lru`, sin persistencia; servicio `redis-cache` del compose). Lo usan la caché común y la de analítica; vacío: el Redis principal (broker, con `noeviction`) |
| `MONITOR_DB_USER` | `` | PENDIENTE 130: rol del exportador de PostgreSQL (`pg_monitor`, sin superusuario) que crea `python -m app.db.rls`; vacío: no se crea |
| `MONITOR_DB_PASSWORD` | `` | Contraseña de `MONITOR_DB_USER` (la genera `setup`) |
| `MONITOR_DB_STATEMENT_TIMEOUT_MS` | `15000` | `statement_timeout` del rol de monitorización |
| `MONITOR_DB_TEMP_FILE_LIMIT_MB` | `256` | `temp_file_limit` del rol de monitorización (0 = sin tope) |
| `DB_A_TRAVES_DE_PGBOUNCER` | `false` | PENDIENTE 118: la API conecta por PgBouncer en modo transaction; no manda `options` en el arranque (PgBouncer los rechaza): los tiempos del perfil «api» los fija PgBouncer (`connect_query`) |
| `DATABASE_DIRECT_URL` | `` | PENDIENTE 118: conexión directa a PostgreSQL (sin PgBouncer) para lo que necesita sesión propia: el cerrojo de arranque `solo_uno`. Vacía: la de `DATABASE_URL` |
| `DB_IDLE_IN_TRANSACTION_TIMEOUT_MS` | `300000` | PENDIENTE 100: `idle_in_transaction_session_timeout` (ms) de esas conexiones: PostgreSQL cierra la sesión que deja una transacción abierta sin hacer nada más de ese tiempo (por encima de las llamadas a IA más largas dentro de una petición, 120 s). `0` = no lo fija. |
| `DB_TAREAS_STATEMENT_TIMEOUT_MS` | `900000` | PENDIENTE 100: `statement_timeout` (ms) del perfil «tareas»: el worker de Celery (pasa a él al arrancar, señal `worker_init`) y las sesiones `worker_db_session` o de tareas de Celery que corren dentro de la API (lo fijan por transacción). `0` = sin límite. |
| `DB_TAREAS_IDLE_IN_TRANSACTION_TIMEOUT_MS` | `3600000` | PENDIENTE 100: `idle_in_transaction_session_timeout` (ms) del perfil «tareas». `0` = sin límite. |
| `ADMISION_ACTIVA` | `True` | PENDIENTE 101: control de admisión por proceso de la API (`app/core/admision.py`, middleware ASGI). Con `False`, todo entra como antes. |
| `ADMISION_MAX_PETICIONES` | `0` | PENDIENTE 101: peticiones HTTP dentro a la vez por proceso de la API; `0` = `DB_POOL_SIZE + DB_MAX_OVERFLOW` (en Docker, 5 + 15 = 20 por worker). El hueco se suelta al empezar la respuesta (un SSE o una descarga lenta no lo retienen). |
| `ADMISION_ESPERA_MAX_MS` | `2000` | PENDIENTE 101: lo que espera una petición sin hueco antes del 503 `servidor_ocupado`. `0` = 503 inmediato. |
| `ADMISION_REINTENTAR_TRAS_S` | `2` | PENDIENTE 101: valor de `Retry-After` (s) del 503 `servidor_ocupado`, tanto del control de admisión como del pool agotado (`sqlalchemy.exc.TimeoutError`). |
| `ADMISION_RUTAS_EXCLUIDAS` | `/health,/ready,/metrics,/static/,/favicon.ico` | PENDIENTE 101: rutas fuera del control de admisión, separadas por comas (`/health` excluye `/health` y `/health/...`). Los WebSocket nunca pasan por él. |
| `ADMISION_AVISO_CADA_S` | `10` | PENDIENTE 101: segundos entre avisos en el log por motivo de rechazo (`admision`, `pool`, `tiempo_limite`), con cuántos hubo; la métrica `contecflow_peticiones_rechazadas_por_carga_total` los cuenta todos. `0` = un aviso por rechazo. |
| `API_HILOS` | `0` | PENDIENTE 101: hilos del threadpool de anyio donde corren los endpoints `def` (se fija al arrancar). `0` = el mayor entre los 40 de anyio y el límite de admisión. |
| `GANTT_MAX_TASKS` | `5000` | Tareas que devuelve como mucho `GET /planning/gantt` en una petición; si hay más en el rango, la pantalla lo avisa (PENDIENTE 81). |
| `IMPORTAR_MAX_FILAS` | `2000` | PENDIENTE 98: filas de datos que admite como mucho un Excel de importación (clientes y contactos, personas, proyectos y tareas, activos de la CMDB y, desde el 99, imputaciones y gastos); con más, 422 `importacion_demasiadas_filas`. |
| `IMPORTAR_MAX_MB` | `5` | PENDIENTE 98: tamaño máximo (MB) de ese Excel; por encima, 413 `fichero_supera_mb`. |
| `IMPORTAR_ERRORES_EN_HISTORIAL` | `50` | PENDIENTE 99: errores que guarda como mucho el historial de cada importación (`import_jobs.errors`, Ajustes › Importar datos). |
| `PREDICTIONS_BATCH_MAX` | `100` | Máximo de proyectos por petición en `POST /predictions/overrun-risk` con `project_ids` (la lista de proyectos pide el riesgo de todas sus tarjetas en una sola petición; PENDIENTE 55). La respuesta lo devuelve como `lote_max` y el cliente reparte el resto en lotes de ese tamaño, en paralelo (PENDIENTE 78). |
| `PREDICCIONES_CACHE_TTL_S` | `120` | PENDIENTE 78: segundos que la caché común (por empresa) guarda la predicción de riesgo de cada proyecto; lo que falta se calcula en bloque. `0` = sin caché. Un cambio en el proyecto se ve en la predicción al caducar. |
| `PANEL_CACHE_TTL_S` | `60` | PENDIENTE 78: segundos de los KPIs (`/dashboard/kpis`), la salud de proyectos (`/dashboard/projects-health`), los KPIs y la evolución del margen del BI (`/analytics/olap/kpis`, `/analytics/olap/margin-evolution` y su desglose), el valor ganado de la cartera (`/projects/evm/portfolio`) y, desde el PENDIENTE 86, la lista, el resumen y el cuadro de presupuestos (`/budgets`) y la rentabilidad de la cartera (`/profitability`) en la caché común, por empresa que ve la sesión y día (antes 60 s fijos y por proceso). `0` = sin caché. |
| `PANEL_CACHE_SIN_CAMBIOS_S` | `3600` | PENDIENTE 87: segundos que vale lo guardado por esos paneles, la previsión de recursos y el cuadro de clientes internos si nadie ha escrito en las tablas que leyeron (marcas en Redis, `app/core/cache_hasta_que_cambie.py`). Pasado `PANEL_CACHE_TTL_S` se comprueba en cada petición. `0` o sin Redis = solo `PANEL_CACHE_TTL_S`. |
| `RESUMENES_PRECALCULADOS_ACTIVO` | `true` | PENDIENTE 147: la lista, el resumen y el cuadro de presupuestos, la rentabilidad de la cartera (`/profitability/summary` y `/projects`) y el informe de cumplimiento (`/governance/compliance/controls/status`, `/grc/compliance-report` sin firmar) leen su respuesta ya calculada de `resumenes_precalculados` (por empresa y parámetros) y la cabecera `X-Calculado-En` dice de cuándo es. Necesita Redis (las marcas de cambios). `false` = la caché del panel de siempre. |
| `RESUMENES_PRECALCULADOS_TIPOS` | `presupuestos.lista,presupuestos.resumen,presupuestos.cuadro,rentabilidad.cartera,cumplimiento.informe` | PENDIENTE 147: qué resúmenes se guardan (coma). Uno que falta se calcula como antes. |
| `RESUMENES_PRECALCULADOS_CADA_MIN` | `10` | PENDIENTE 147: minutos entre pasadas de la tarea `app.worker.resumenes_precalculados_recalcular` (cola pesada, `CELERY_COLA_PESADAS`). 1-59. |
| `RESUMENES_PRECALCULADOS_REFRESCO_S` | `900` | PENDIENTE 147: la tarea rehace cada resumen con más de estos segundos aunque no haya cambiado nada vigilado (así las horas y tareas, que no invalidan, entran antes de `MAX_EDAD_S`). |
| `RESUMENES_PRECALCULADOS_MAX_EDAD_S` | `1800` | PENDIENTE 147: la pantalla sirve lo guardado hasta esta edad; más viejo, calcula en vivo y guarda. Debe ser mayor que `REFRESCO_S` + `CADA_MIN` × 60 para que la tarea llegue antes. |
| `RESUMENES_PRECALCULADOS_SIN_USO_DIAS` | `7` | PENDIENTE 147: un resumen que ninguna pantalla lee en estos días lo borra la tarea (los de por defecto se quedan). |
| `RESUMENES_PRECALCULADOS_TABLAS_CONTINUAS` | `imputations,…,resumenes_precalculados` (ver `config.py`) | PENDIENTE 147: tablas que se escriben sin parar (imputaciones y su resumen, tareas, partes, auditoría, avisos, eventos de seguridad, uso de IA): escribir en ellas NO invalida el resumen; se ven como mucho a `MAX_EDAD_S`. Cualquier otra tabla que lea el cálculo lo invalida al confirmar. |
| `RESUMENES_PRECALCULADOS_SEMBRAR` | `true` | PENDIENTE 147: la tarea crea en cada empresa activa los de por defecto (presupuestos del año en curso, cartera sin filtros, informe de cumplimiento). `false` = solo los que pide una pantalla. |
| `RESUMEN_IMPUTACIONES_ACTIVO` | `True` | PENDIENTE 79 (pieza 2): KPIs y salud del panel y la lista de proyectos leen los meses cerrados del resumen mensual de imputaciones (`resumen_imputaciones_mes`/`_total`) y suman en vivo solo desde la frontera. `False` = todo en vivo, como antes. Se rehace con `python -m app.services.resumen_de_imputaciones actualizar\|reconstruir` y la tarea `resumen_imputaciones_actualizar` del worker. |
| `ARCHIVADO_TRAS_ANIOS` | `3` | PENDIENTE 79 (pieza 4, caliente y frío; `app/core/archivo.py`): proyectos terminados (`completed`, `closed`, `cancelled`, `archived`), tareas hechas o canceladas, tickets resueltos, cerrados o cancelados y avisos leídos hace más de estos años salen de las listas por defecto (`/projects`, `/tasks`, `/sd/tickets`, `/enterprise/notifications`); se ven con `archivo=archivados\|todos` (filtro «Archivado» del kit). Sin `archivo` y con la petición acotada (proyecto, fase, sprint, búsqueda o fechas) se incluye todo. `0` = nada se archiva, como antes. No borra ni mueve nada. |
| `ANALITICA_DATABASE_URL` | `''` | Réplica de lectura para el motor analítico (vacío: `DATABASE_READ_URL` si la hay; si no, la base principal con pool propio). Desde el PENDIENTE 79 (pieza 8) también se comprueba su retraso: atrasada o caída, el motor lee de la principal con su pool propio. |
| `ANALITICA_POOL_SIZE` | `5` | Conexiones fijas del pool propio del motor analítico por proceso. |
| `ANALITICA_MAX_OVERFLOW` | `5` | Conexiones extra del pool del motor analítico. |
| `ANALITICA_POOL_TIMEOUT` | `5` | Espera máxima (s); si se agota, la consulta responde `analitica_ocupada` (503) y el resto de la app sigue. |
| `DATABASE_READ_URL` | `''` | PENDIENTE 79 (pieza 8): réplica de lectura opcional para el BI, los informes y las exportaciones pesadas (`app/db/lectura.py`; rutas en docs/RENDIMIENTO.md «Réplica de lectura»). Mismo rol de aplicación con RLS que `DATABASE_URL`. Vacío: todo a la principal, como antes. El motor analítico también la usa si no tiene `ANALITICA_DATABASE_URL`. |
| `DATABASE_READ_MAX_LAG_S` | `30` | Retraso máximo (s) de la réplica; si va más atrasada (o no se sabe), esas rutas leen de la principal y queda un aviso en el registro (`contecflow.lectura`). |
| `DATABASE_READ_CHECK_S` | `5` | Segundos que cada proceso reutiliza la última comprobación de la réplica (una consulta cada tanto, no una por petición). |
| `DATABASE_READ_CONNECT_TIMEOUT_S` | `2` | Segundos para conectar con la réplica antes de darla por caída y leer de la principal. |
| `DATABASE_READ_POOL_SIZE` | `3` | Conexiones fijas del pool de lectura por proceso, abiertas en la réplica (no cuentan en la principal; vigilante `tests/test_presupuesto_de_conexiones.py`). |
| `DATABASE_READ_MAX_OVERFLOW` | `2` | Conexiones extra del pool de lectura por proceso. |
| `DATABASE_READ_POOL_TIMEOUT` | `3` | Espera máxima (s) de una conexión libre del pool de lectura; si se agota, esa lectura va a la principal con aviso. |
| `POLICY_CACHE_TTL_SECONDS` | `30` | Segundos que cada worker reutiliza el rol personalizado (módulos cerrados), la casilla de la matriz GRC y si la empresa tiene políticas ABAC activas (`app/core/cache_de_politicas.py`). Guardar un rol, la matriz o una política la vacía en el acto en ese worker y, con Redis, en los demás; sin Redis, los demás tardan como mucho este tiempo. 0 la apaga. |
| `DB_QUERIES_WARN_PER_REQUEST` | `100` | Aviso en el registro si una petición hace más consultas (consultas en bucle); cada línea de petición lleva «· N consultas» y la métrica `contecflow_http_db_queries` las recoge por ruta. 0 lo apaga. |
| `TENANT_ENTRY_MODE` | `'email_selector'` | Cómo entran los usuarios en su empresa: `email_selector` (elegir tras la contraseña) o `subdomain`. Un modo por despliegue. |
| `TENANT_ROOT_DOMAIN` | `''` | Modo subdominio: se accede a las empresas en `<slug>.TENANT_ROOT_DOMAIN` (además del dominio propio de cada empresa). |
| `TENANT_SELECTION_TOKEN_MINUTES` | `5` | Vida del token que solo permite elegir empresa tras la contraseña. |
| `TENANT_DELETION_QUARANTINE_DAYS` | `30` | Eliminación de empresa — cuarentena antes de borrar sus datos (días) |
| `AUDIT_EXPORT_MAX_ROWS` | `100000` | Registro de auditoría — máximo de filas de la exportación firmada (las más recientes) |
| `COMPLIANCE_STALE_ACCOUNT_DAYS` | `90` | Informe de cumplimiento — se señala una cuenta activa sin inicio de sesión durante más de estos días |
| `COMPLIANCE_GDPR_MAX_DAYS` | `30` | Plazo de las solicitudes RGPD (DSR) y comprobación del informe de cumplimiento |
| `COMPLIANCE_GDPR_EXPORT_TTL_DAYS` | `30` | Copia de acceso/portabilidad RGPD — días que se conserva (cifrada) tras completarse |
| `RGPD_CONSENT_REQUIRED_ANALYTICS` | `false` | RGPD — analítica de personas solo con su consentimiento expreso (si no, solo queda fuera quien lo retira o tiene el tratamiento limitado; PENDIENTE 7b) |
| `RGPD_CONSENT_REQUIRED_AI` | `false` | RGPD — IA sobre datos de una persona solo con su consentimiento expreso (si no, solo queda fuera quien lo retira o tiene el tratamiento limitado; PENDIENTE 7b) |
| `EXTERNAL_ACCESS_IP_RETENTION_DAYS` | `365` | Auditores externos por enlace — días que se guarda la IP de cada consulta (30-3650; fuera de la cadena de auditoría, migración 260; ver [seguridad/ip_de_accesos_externos.md](seguridad/ip_de_accesos_externos.md)) |
| `COMPLIANCE_MFA_MIN_COVERAGE_PCT` | `100.0` | Informe de cumplimiento — % mínimo de usuarios activos con segundo factor |
| `COMPLIANCE_MIN_PASSWORD_LENGTH` | `12` | Informe de cumplimiento — longitud mínima de contraseña que debe exigir la política |
| `RETENTION_MIN_DAYS` | `30` | Retención — ninguna política puede conservar un tipo de registro menos días que estos |
| `PARTICIONES_PERIODO` | `anual` | Particionado por tiempo (PostgreSQL; `security_events`, `ai_usage_logs` y, desde la 386, `audit_logs`, `notifications`, `imputations`; mantener `anual`: las búsquedas por `id` miran cada partición) — tamaño de cada partición nueva: `anual` o `mensual` (medido: cientos de filas al mes, anual). Cambiarlo afecta a las siguientes, sin solapes (`app/db/particiones.py`, migración 372) |
| `PARTICIONES_ANTELACION` | `2` | Particionado por tiempo — periodos por delante que dejan creados cada `alembic upgrade` y la pasada diaria de retención (además hay partición por defecto) |
| `PARTICIONES_ESPERA_BLOQUEO_MS` | `5000` | Particionado por tiempo — espera máxima (`lock_timeout`) de la retención por particiones para separar una partición vencida; si no la coge, lo deja para la noche siguiente |
| `PARTICIONES_ANIOS_AL_MIGRAR` | `25` | Particionado de `audit_logs`, `notifications` e `imputations` (migración 386, PENDIENTE 148) — años hacia atrás que reciben su propia partición al migrar; las filas anteriores van juntas a `<tabla>_historico` |
| `PARTICIONES_CONSERVAR_TABLA_ANTERIOR` | `0` | Migración 386 — `1` conserva la tabla de antes como `<tabla>_antes_386` en vez de borrarla tras comprobar recuento y suma de la copia. Ocupa lo mismo y queda fuera de la retención y de la purga de empresas: borrarla a mano en cuanto se compruebe |
| `CHANGE_CANARY_RAMP_PCT` | `1,5,25,50,100` | Despliegue canary — % de usuarios por fase (CSV, creciente, termina en 100). En vivo (`service_desk`, 19-11-2026). |
| `CHANGE_CANARY_FIRST_MINUTES` | `30` | Despliegue canary — minutos de la primera fase. En vivo (`service_desk`). |
| `CHANGE_CANARY_STEP_MINUTES` | `45` | Despliegue canary — minutos de cada fase intermedia. En vivo (`service_desk`). |
| `CHANGE_CANARY_LAST_MINUTES` | `60` | Despliegue canary — minutos de la última fase. En vivo (`service_desk`). |
| `CHAT_RETENTION_PROPOSED_MONTHS` | `24` | Chat — meses de retención propuestos para una política nueva. En vivo (`audit`, 19-11-2026). |
| `VACATION_MAX_DAYS_ENTITLED` | `60` | Vacaciones — máximo de días asignados a una persona en un año. En vivo (`locale`, 19-11-2026). |
| `PERF_REMINDER_WINDOW_DAYS` | `7` | Evaluaciones de desempeño — recuerda cuando el ciclo cierra en N días. En vivo (`automations`, 19-11-2026). |
| `PERF_REMINDER_UNDATED_CYCLE_DAYS` | `30` | Evaluaciones de desempeño — ciclo sin fecha recordado tras N días activo. En vivo (`automations`). |
| `PERF_STALLED_CYCLE_DAYS` | `45` | Evaluaciones de desempeño — estancado tras N días activo con baja finalización. En vivo (`automations`). |
| `PERF_STALLED_COMPLETION_PCT` | `50.0` | Evaluaciones de desempeño — estancado por debajo de este % de finalización. En vivo (`automations`). |
| `APPROVAL_EMAIL_LINK_HOURS` | `72` | Aprobaciones — horas de validez del enlace de aprobar/rechazar del correo |
| `APPROVAL_DETAIL_MAX_NAMES` | `6` | Aprobaciones — en la ficha de una solicitud, cuántos nombres de quién puede decidir cada paso se muestran (el resto se resume en «y N más») |
| `IMPERSONATION_ENABLED` | `True` | El soporte de la plataforma puede iniciar sesión como un usuario de una empresa (con motivo, auditado) |
| `IMPERSONATION_MAX_MINUTES` | `30` | Iniciar sesión como — duración máxima de la sesión (minutos) |
| `ORG_DEFAULT_MAX_USERS` | `25` | Empresa nueva: límite de usuarios por defecto; clave en vivo de la plataforma `tenants`. |
| `ORG_DEFAULT_MAX_PROJECTS` | `100` | Empresa nueva: límite de proyectos por defecto; clave en vivo de la plataforma `tenants`. |
| `SSO_HTTP_TIMEOUT_SECONDS` | `10.0` | SSO — timeout de la llamada al proveedor de identidad (segundos) |
| `SSO_CLOCK_SKEW_SECONDS` | `60` | SSO — desfase de reloj tolerado al validar el id_token (segundos) |
| `SSO_RATE_LIMIT` | `'20/minute'` | Límite de tasa de los endpoints de inicio de sesión SSO (sintaxis de slowapi). |
| `PASSKEY_PASSWORDLESS_ENABLED` | `True` | Permite iniciar sesión solo con una passkey (sin contraseña) |
| `DOCUMENT_CHECKOUT_HOURS` | `24` | Check-out de documentos — la reserva caduca por sí sola tras (h) |
| `DOCUMENTOS_PAPELERA_DIAS` | `30` | Gestor documental — días en la papelera antes de la purga diaria; lo que coincide con un bloqueo legal se queda (docs/DOCUMENTOS.md §6) |
| `DOCUMENTOS_CLASIFICACION_POR_DEFECTO` | `interno` | Gestor documental — clasificación de lo que no la indica (`publico`, `interno`, `confidencial`, `restringido`; D6) |
| `CONOCIMIENTO_MAX_CLASIF_EXTERNA` | `interno` | Gestor documental — clasificación más alta que puede salir a un proveedor de IA externo (resumen con IA; el índice de F2) |
| `DOCUMENTOS_MARCA_DESDE` | `confidencial` | Gestor documental — desde qué clasificación efectiva sale la marca de agua en la vista previa y en las descargas PDF (docs/DOCUMENTOS.md §26.7) |
| `DOCUMENTOS_MARCA_SIN_CONVERSOR` | `entregar` | Gestor documental F5 — imagen u ofimática que debe ir marcada y no se puede marcar: `entregar` (sin marca, avisado y auditado) o `bloquear` (409) (docs/DOCUMENTOS.md §27.3) |
| `DOCUMENTOS_CONVERSOR_OFIMATICA` | `soffice` | Gestor documental F5 — binario de LibreOffice para pasar la ofimática a PDF y marcarla (docs/DOCUMENTOS.md §27.3) |
| `DOCUMENTOS_VISTA_TABLA_FILAS` | `200` | Gestor documental — filas por hoja en la vista previa en tabla de Excel y CSV (docs/DOCUMENTOS.md §27.9) |
| `DOCUMENTOS_VISTA_TABLA_COLUMNAS` | `50` | Gestor documental — columnas por hoja en la vista previa en tabla (docs/DOCUMENTOS.md §27.9) |
| `CELERY_COLA_DOCUMENTOS` | `documentos` | Cola Celery propia del gestor y del índice (vacío: la general); el worker la consume con `-Q celery,documentos` (docs/DOCUMENTOS.md §27.5) |
| `CELERY_COLA_PESADAS` | `pesadas` | Cola de las tareas largas (`TAREAS_PESADAS` en `app/worker.py`); en docker-compose la consume `worker-pesadas` (vacío: la general). PENDIENTE 117 |
| `CELERY_TAREA_LIMITE_S` | `1800` | Tope duro de cualquier tarea: pasado, el proceso hijo se mata y se reemplaza |
| `CELERY_TAREA_AVISO_S` | `1740` | Tope blando: la tarea recibe `SoftTimeLimitExceeded` y puede cerrar ordenadamente |
| `CELERY_TAREA_PESADA_LIMITE_S` | `7200` | Tope duro de las tareas pesadas y de documentos |
| `CELERY_TAREA_PESADA_AVISO_S` | `7080` | Tope blando de las tareas pesadas y de documentos |
| `CELERY_CONFIRMAR_AL_TERMINAR` | `true` | `acks_late` y `reject_on_worker_lost`: si el worker muere a mitad, la tarea vuelve a la cola |
| `CELERY_PREFETCH` | `1` | Tareas que reserva cada proceso: 1 reparte las largas sin dejar cortas esperando detrás |
| `CELERY_GUARDAR_RESULTADOS` | `false` | Guardar el resultado de cada tarea en Redis (nadie lo lee: apagado) |
| `CELERY_RESULTADOS_CADUCAN_S` | `3600` | Si se guardan resultados, cuánto duran |
| `CELERY_SEGUNDOS_SIN_COLA` | `30` | Con Redis caído, segundos en que no se vuelve a intentar encolar tras un fallo: las peticiones no esperan; lo pendiente lo recogen las tareas periódicas (0: se intenta siempre) |
| `CONOCIMIENTO_VECTORES_PROVEEDOR` | `local` | Índice de documentos — vectores: `local` (modelo de frases) o `ia` (endpoint de vectores del proveedor) (D5) (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_VECTORES_PROVEEDOR_ID` | `''` | Índice de documentos — proveedor de IA para vectores (vacío: el de la empresa) (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_VECTORES_MODELO` | `''` | Índice de documentos — modelo de vectores del proveedor (p. ej. `text-embedding-3-small`) (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_PROVEEDORES_LOCALES` | `ollama` | Índice de documentos — tipos de proveedor que cuentan como locales (CSV); lo confidencial solo va a estos (D6) (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_INDEXAR_AL_SUBIR` | `true` | Índice de documentos — indexar cada versión al subirla (si no, solo la tarea periódica) (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_FRAGMENTO_CARACTERES` | `1200` | Índice de documentos — caracteres por fragmento (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_FRAGMENTO_SOLAPE` | `150` | Índice de documentos — solape entre fragmentos (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_FRAGMENTOS_MAX` | `3000` | Índice de documentos — fragmentos máximos por documento (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_PAGINAS_MAX` | `500` | Índice de documentos — páginas de PDF leídas como máximo (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_OCR_PAGINAS_MAX` | `50` | Índice de documentos — páginas escaneadas por OCR como máximo (0: sin OCR) (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_OCR_IDIOMAS` | `'spa+eng+chi_sim'` | Idiomas del OCR (tesseract, separados por «+») para PDF escaneados e imágenes del índice; se usan solo los instalados. |
| `CONOCIMIENTO_FICHERO_MB_MAX` | `50` | Índice de documentos — no se indexan ficheros más grandes (MB) (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_REINTENTOS_MAX` | `5` | Índice de documentos — intentos antes de «fallido» (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_LOTE_REINDEXADO` | `200` | Índice de documentos — documentos por pasada de `conocimiento-reintentar` (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_TOP_K` | `8` | Preguntas a documentos — fragmentos usados para responder (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_CANDIDATOS_MAX` | `2000` | Búsqueda — candidatos puntuados en Python sin texto completo ni pgvector (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_RRF_K` | `60` | Búsqueda — constante de la fusión por rango (texto y vectores) (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_UMBRAL_SIMILITUD` | `0.35` | Preguntas — similitud mínima de un acierto solo por vector; por debajo, abstención (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_EXTRACTO_CARACTERES` | `400` | Búsqueda — caracteres del extracto de cada cita (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_PREGUNTAS_POR_MINUTO` | `10` | Preguntas — por persona y minuto (0: sin límite) (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_GASTO_DIARIO_USD` | `0` | Preguntas — tope de gasto diario de IA de la empresa (USD; 0: sin tope propio) (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_TOKENS_MAX` | `1200` | Preguntas — tokens máximos de la respuesta (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_TEMPERATURA` | `0` | Preguntas — temperatura del modelo (0: lo más literal) (docs/DOCUMENTOS.md §23) |
| `CONOCIMIENTO_PORTAL_ACTIVO` | `true` | Portal F5 — los clientes preguntan sobre lo publicado para ellos, con cita (docs/DOCUMENTOS.md §27.1) |
| `CONOCIMIENTO_PORTAL_PREGUNTAS_POR_MINUTO` | `5` | Portal F5 — preguntas por minuto de cada usuario del portal |
| `CONOCIMIENTO_TRANSCRIBIR` | `true` | Medios F5 — transcribir vídeo y audio con el STT propio (docs/DOCUMENTOS.md §27.2) |
| `CONOCIMIENTO_MEDIO_MB_MAX` | `500` | Medios F5 — los vídeos y audios más grandes no se transcriben (MB) |
| `CONOCIMIENTO_LOTE_TRANSCRIPCION` | `3` | Medios F5 — transcripciones por pasada de `documentos-transcribir` |
| `CONOCIMIENTO_STT_URL_LOCAL` | (vacío) | Medios F5 — servidor de transcripción local compatible con OpenAI (`http://host:puerto/v1`; solo cuenta si la dirección es local o privada) |
| `CONOCIMIENTO_DOCLING` | `false` | Índice F5 — usar docling (extra opcional) con los PDF |
| `CONOCIMIENTO_TEXTO_POR_IDIOMA` | `es:spanish,en:english,pt:portuguese,fr:french,de:german,it:italian` | Índice F5 — configuración de texto completo de PostgreSQL por idioma (docs/DOCUMENTOS.md §27.9) |
| `CONOCIMIENTO_NEXUSASSIST_CITAS` | `true` | NexusAssist F5 — responder con citas numeradas del índice común (docs/DOCUMENTOS.md §27.9) |
| `CONOCIMIENTO_VISION` | `true` | Índice P50 — describir imágenes y fotogramas con un proveedor con visión (lo confidencial, solo local; docs/DOCUMENTOS.md §29) |
| `CONOCIMIENTO_VISION_PROVEEDOR_ID` | (vacío) | Índice P50 — proveedor de visión (vacío: el de la empresa si tiene visión, si no uno local) |
| `CONOCIMIENTO_VISION_MODELO` | (vacío) | Índice P50 — modelo de visión de ese proveedor (vacío: el suyo; local: `_locales_por_defecto.vision` del catálogo) |
| `CONOCIMIENTO_VISION_TOKENS_MAX` | `300` | Índice P50 — tokens máximos de cada descripción |
| `CONOCIMIENTO_VISION_LADO_MAX` | `1024` | Índice P50 — lado mayor (px) al que se reduce la imagen antes de la visión |
| `CONOCIMIENTO_IMAGENES_MAX` | `20` | Índice P50 — imágenes o fotogramas analizados por documento |
| `CONOCIMIENTO_FOTOGRAMAS_CADA_SEGUNDOS` | `30` | Índice P50 — un fotograma de vídeo cada N segundos |
| `CONOCIMIENTO_IMAGEN_VECTORES` | `true` | Índice P50 — vectores de imagen (modelo local) para buscar imágenes por texto |
| `CONOCIMIENTO_IMAGEN_MODELO` | (vacío) | Índice P50 — modelo local de imágenes (vacío: `_locales_por_defecto.imagen` del catálogo) |
| `CONOCIMIENTO_IMAGEN_MODELO_TEXTO` | (vacío) | Índice P50 — modelo local de texto alineado para las consultas (vacío: `_locales_por_defecto.imagen_texto`) |
| `CONOCIMIENTO_UMBRAL_IMAGEN` | `0.2` | Índice P50 — similitud mínima texto → imagen |
| `CONOCIMIENTO_TABLAS_PDF` | `true` | Índice P50 — filas de las tablas de PDF con sus columnas (pdfplumber opcional) |
| `CONOCIMIENTO_DATOS_PERSONALES` | `detectar` | Índice P50 — datos personales antes de indexar: `no`, `detectar` o `enmascarar` |
| `CONOCIMIENTO_DATOS_PERSONALES_CLASIFICACION` | `confidencial` | Índice P50 — clasificación de las llamadas de IA del indexado con datos personales detectados |
| `CONOCIMIENTO_DATOS_PERSONALES_TIPOS` | email,phone_es,… | Índice P50 — tipos del detector que cuentan (sin nombres ni IP: heurísticos) |
| `PORTAL_INFORME_DIA_PREPARACION` | `3` | Portal de valor (PENDIENTE 76) — Informe ejecutivo — día del mes en que se preparan los borradores del mes anterior (0: solo a mano) |
| `PORTAL_INFORME_HORA_ENVIO` | `8` | Portal de valor (PENDIENTE 76) — Informe ejecutivo — hora desde la que se envía por correo un informe publicado |
| `PORTAL_INFORME_ENLACE_DIAS` | `30` | Portal de valor (PENDIENTE 76) — Informe ejecutivo — días que vale el enlace firmado al PDF |
| `PORTAL_INFORME_MAX_TOKENS` | `900` | Portal de valor (PENDIENTE 76) — Informe ejecutivo — tokens máximos del borrador con IA (ruta `portal_valor` del AI Hub) |
| `PORTAL_PASARELA_DE_PAGO` | (vacío) | Portal de valor (PENDIENTE 76) — Pago online — pasarela: vacío (Stripe si está configurado; si no, apagado), `stripe` o `doble` (de pruebas; rechazada en producción) |
| `PORTAL_VOTOS_PESO` | `0.02` | Portal de valor (PENDIENTE 76) — Votos — peso extra de una necesidad de producto por cada voto del portal a sus peticiones |
| `PORTAL_VOTOS_RETENCION_DIAS` | `1095` | Portal de valor (PENDIENTE 76) — Votos — días que se guarda un voto tras cerrarse su petición (manda el bloqueo legal) |
| `PORTAL_ALERTAS_ACUSES_RETENCION_DIAS` | `730` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Portal alerts — days the read/applied acknowledgements of an alert are kept after it expires or is withdrawn (personal data; legal hold prevails; 0: keep) |
| `PORTAL_ALERTAS_REENVIO_DIAS` | `3` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Portal alerts — days after publication when a critical alert is re-sent once to whoever has not read it (0: only by hand) |
| `PORTAL_ALERTAS_FUENTES` | `(vacío)` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Portal alerts — automatic sources that create DRAFTS, comma separated: nvd, cert (empty: off) |
| `PORTAL_ALERTAS_FUENTE_NVD_URL` | `https://services.nvd.nist.gov/rest/json/cves/2.0` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Portal alerts — NVD CVE API 2.0 endpoint |
| `PORTAL_ALERTAS_FUENTE_CERT_URL` | `(vacío)` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Portal alerts — RSS feed of the CERT whose notices become drafts (empty: off) |
| `PORTAL_ALERTAS_CVSS_MINIMO` | `7.0` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Portal alerts — minimum CVSS score of an NVD vulnerability to become a draft |
| `PORTAL_ALERTAS_FUENTES_HORAS` | `6` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Portal alerts — hours between two reads of the automatic sources |
| `PORTAL_FORMACION_APROBADO_PCT` | `70` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Portal training — minimum % of right answers to pass a quiz |
| `PORTAL_FORMACION_CERTIFICADO_MESES` | `24` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Portal training — months a certificate is valid when the course does not say (0: no expiry) |
| `PORTAL_FORMACION_RECORDATORIO_DIAS` | `7` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Portal training — days before the deadline of a mandatory course when the reminder is sent (and every so many days once overdue) |
| `PORTAL_FORMACION_RETENCION_DIAS` | `1825` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Portal training — days the progress, quiz marks and certificates of an archived portal user are kept (personal data; legal hold prevails; 0: keep) |
| `PORTAL_PAPELES` | `administrador,usuario_clave,responsable_formacion` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Portal roles of the customer's users (comma separated); administrador and responsable_formacion have their own powers |
| `PORTAL_AUTOSERVICIO_IMPORTE_SIN_APROBACION` | `0.0` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Self-service — orders of hours, packs or services up to this amount need no approval by the customer's administrator (0: always) |
| `PORTAL_RESERVAS_MINUTOS` | `30` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Agenda — length of a slot booked from the portal (minutes) |
| `PORTAL_RESERVAS_HORA_INICIO` | `9` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Agenda — first hour offered (company time zone) |
| `PORTAL_RESERVAS_HORA_FIN` | `17` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Agenda — hour at which the last slot ends |
| `PORTAL_RESERVAS_DIAS` | `14` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Agenda — working days ahead offered for booking |
| `PORTAL_COMENTARIOS_RETENCION_DIAS` | `1095` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Shared documentation — days a comment is kept (personal data; legal hold prevails; 0: keep) |
| `PORTAL_ADOPCION_DIAS` | `30` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Adoption — a portal user counts as active if they entered in the last so many days |
| `PORTAL_COMPARATIVA_MINIMO` | `5` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Anonymous benchmark — minimum number of comparable customers for it to be shown (fewer: hidden, it would not be anonymous) |
| `PORTAL_MODO_DEMO` | `False` | Portal de servicio (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md) — Sales demo mode — lets the team open the portal as a customer of the demo data (refused in production) |
| `ALMACEN_LOCAL_CUOTA_MB` | `2048` | Almacén local (PENDIENTE 76, docs/ALMACENAMIENTO.md §local) — Local storage fallback (no S3) — total quota of uploads/ in MB; above it uploads are refused with almacen_local_lleno (0: no quota) |
| `ALMACEN_LOCAL_AVISO_PCT` | `80` | Almacén local (PENDIENTE 76, docs/ALMACENAMIENTO.md §local) — Local storage fallback — % of the quota from which Settings → Storage warns |
| `ALMACEN_LOCAL_MAX_MB_POR_TIPO` | `video:200,presentacion:50,documento:50,imagen:10,otro:25` | Almacén local (PENDIENTE 76, docs/ALMACENAMIENTO.md §local) — Local storage fallback — max MB per file by kind (video, presentacion, documento, imagen, otro); above it the upload is refused with almacen_local_fichero_grande |
| `PORTAL_DESTINATARIOS_RETENCION_DIAS` | `365` | Portal de valor (PENDIENTE 76) — Informe ejecutivo — días que se guarda un destinatario dado de baja antes de borrarlo (manda el bloqueo legal) |
| `PORTAL_ASISTENTE_CUENTA_MAX_TOKENS` | `700` | Portal de valor (PENDIENTE 76) — Asistente de la cuenta — tokens máximos por respuesta (ruta `portal_valor`) |
| `PORTAL_DISPONIBILIDAD_DIAS` | `30` | Portal de valor (PENDIENTE 76) — Página de estado — días sobre los que se mide la disponibilidad del servicio del cliente |
| `SCENARIO_CAPACITY_ROLES` | `'pm,team_lead,employee,subcontractor'` | Escenarios — roles cuya capacidad cuenta (separados por comas) |
| `RISK_WEIGHT_SCHEDULE` | `0.4` | Puntuación de riesgo — peso del calendario (0-1) |
| `RISK_WEIGHT_BUDGET` | `0.3` | Puntuación de riesgo — peso del presupuesto (0-1) |
| `RISK_WEIGHT_SCOPE` | `0.15` | Puntuación de riesgo — peso del alcance (0-1) |
| `RISK_WEIGHT_RESOURCE` | `0.15` | Puntuación de riesgo — peso de los recursos (0-1) |
| `RISK_LEVEL_CRITICAL` | `75.0` | Puntuación de riesgo — crítico desde (0-100) |
| `RISK_LEVEL_HIGH` | `50.0` | Puntuación de riesgo — alto desde (0-100) |
| `RISK_LEVEL_MEDIUM` | `25.0` | Puntuación de riesgo — medio desde (0-100) |
| `RISK_SCHEDULE_FACTOR` | `1.5` | Calendario — puntos por cada % de retraso sobre el plan |
| `RISK_BUDGET_WARN_PCT` | `85.0` | Presupuesto — % gastado en el que empieza el riesgo |
| `RISK_BUDGET_WARN_FACTOR` | `3.0` | Presupuesto — puntos por cada % por encima del aviso |
| `RISK_BUDGET_OVER_FACTOR` | `2.0` | Presupuesto — puntos por cada % por encima del 100 % |
| `RISK_POINTS_PER_OPEN_CR` | `20.0` | Alcance — puntos por cada solicitud de cambio abierta |
| `RISK_POINTS_PER_HIGH_RISK` | `25.0` | Recursos — puntos por cada riesgo abierto de alta probabilidad |
| `RISK_DELAY_FACTOR` | `0.8` | Probabilidad de retraso — % por punto de puntuación |
| `RISK_DELAY_MAX_PCT` | `95.0` | Probabilidad de retraso — máximo (%) |
| `RISK_DELAY_PCT_PER_WEEK` | `20.0` | Retraso previsto — % de probabilidad por semana |
| `RISK_CACHE_MINUTES` | `60` | Las puntuaciones se reutilizan durante (minutos) |
| `RISK_HISTORY_POINTS` | `12` | Detalle — puntos de historial mostrados |
| `TEAMS_BOT_APP_PASSWORD` | `''` | Secreto de la aplicación del bot de Teams. Necesario para **responder** en Teams: Bot Framework ignora el cuerpo de la respuesta HTTP de un mensaje, así que las respuestas se publican en el `serviceUrl` de la conversación con un token de aplicación. |
| `TEAMS_BOT_TOKEN_URL` | `'https://login.microsoftonline.com/botframework.com/oauth2/v2.0/token'` | De dónde obtiene el bot su token de aplicación (credenciales de cliente). Configurable para nubes soberanas. |
| `TEAMS_BOT_TOKEN_SCOPE` | `'https://api.botframework.com/.default'` | Ámbito (scope) de ese token. |
| `TEAMS_BOT_ALLOWED_SERVICE_HOSTS` | `'smba.trafficmanager.net,*.botframework.com,*.botframework.azure.us'` | Hosts a los que puede responder el bot (CSV, comodines `*`). El `serviceUrl` también debe coincidir con el del token firmado. |
| `TEAMS_KB_ANSWERS_ENABLED` | `True` | Bot de Teams — un mensaje que no es un comando se responde desde la base de conocimiento |
| `LIST_MAX_ROWS` | `5000` | **Tope de filas de un listado de la API (`app/core/paginacion.py`): `limit` máximo aceptado y tope aplicado cuando no se envía `limit`; si se alcanza sin `limit`, se marca `X-Truncated: true` / `meta.has_more` y se registra un aviso.** |
| `BI_ETL_PAGE_SIZE` | `100` | Conectores ETL de BI — registros pedidos por petición |
| `BI_ETL_HTTP_TIMEOUT_S` | `20.0` | Conectores ETL de BI — timeout de una petición a la fuente (s) |
| `BI_ETL_LOG_MAX_ENTRIES` | `100` | Conectores ETL de BI — entradas del registro de sincronización conservadas por conector |
| `BI_EXPLORER_MAX_ROWS` | `100000` | Data Explorer — filas leídas para agrupar y totalizar |
| `REPORT_EXPORT_MAX_ROWS` | `100000` | Generador de informes — filas de una exportación CSV |
| `CSV_SEPARADOR` | `'auto'` | Separador de los CSV descargados: `auto` (`;` y coma decimal en los idiomas con coma decimal —es, de, fr, it, pt, pl, nl—; `,` y punto en en/zh/ja, según el idioma de la petición o `DEFAULT_LANGUAGE`) o fijo `,`, `;`, `tab`. Los CSV de interfaz con otros programas (asientos al ERP, seguimiento de presupuestos) llevan su separador fijo (PENDIENTE 55). |
| `PERIODO_MAX_DIAS` | `1830` | Informes — periodo más largo que se puede solicitar (días) (`app/core/periodo.py`) |
| `PERIODO_MAX_PUNTOS_HORA` | `744` | Informes — máximo de puntos de una serie horaria (`app/core/periodo.py`) |
| `PERIODO_MAX_PUNTOS_DIA` | `1100` | Informes — máximo de puntos de una serie diaria (`app/core/periodo.py`) |
| `PERIODO_MAX_PUNTOS_SEMANA` | `530` | Informes — máximo de puntos de una serie semanal (`app/core/periodo.py`) |
| `PERIODO_MAX_PUNTOS_MES` | `240` | Informes — máximo de puntos de una serie mensual (`app/core/periodo.py`) |
| `PERIODO_AUTO_MAX_PUNTOS` | `120` | Informes — granularidad automática: la más fina que se mantenga dentro de estos puntos (`app/core/periodo.py`) |
| `LESSONS_CATEGORIES` | `'alcance,planificacion,estimacion,tecnica,calidad,comunicacion,cliente,proveedor,equipo,seguridad,operacion,coste'` | Lecciones — categorías (CSV) |
| `LESSONS_VALIDATOR_ROLES` | `'admin,pm,team_lead'` | Lecciones — roles que validan o archivan una lección (CSV) |
| `LESSONS_ONLY_VALIDATED` | `True` | Lecciones — solo se recomiendan las lecciones validadas |
| `LESSONS_AI_DRAFT_ENABLED` | `True` | Lecciones — la IA redacta la lección a partir de los hechos medidos de su origen |
| `LESSONS_AI_MAX_TOKENS` | `4000` | Lecciones — límite de tokens del borrador de la IA (los modelos de razonamiento gastan parte pensando) |
| `LESSONS_RECOMMENDATIONS_MAX` | `5` | Lecciones — máximo de recomendaciones mostradas |
| `LESSONS_RECOMMENDATIONS_MIN_SCORE` | `0.2` | Lecciones — similitud mínima (0-1) para recomendar una lección |
| `LESSONS_WEIGHT_CLIENT` | `0.3` | Lecciones — peso de «mismo cliente» |
| `LESSONS_WEIGHT_PROJECT_TYPE` | `0.15` | Lecciones — peso de «mismo tipo de proyecto» |
| `LESSONS_WEIGHT_TAGS` | `0.2` | Lecciones — peso de las etiquetas compartidas (por solapamiento) |
| `LESSONS_WEIGHT_CATEGORY` | `0.15` | Lecciones — peso de «mismo servicio del catálogo o CI» (tickets) |
| `LESSONS_WEIGHT_TEXT` | `0.2` | Lecciones — peso de la similitud de texto |
| `LESSONS_PENDING_LOOKBACK_DAYS` | `180` | Lecciones — los proyectos cerrados, problemas, incidentes y sprints de los últimos N días cuentan como pendientes |
| `EXPENSE_MILEAGE_RATE` | `0.26` | Gastos — tarifa de kilometraje por km (el importe de un gasto de kilometraje = km × tarifa) |
| `EXPENSE_ATTACHMENT_MAX_MB` | `10` | Gastos — tamaño máximo de un justificante o documento (MB) |
| `EXPENSE_MANAGER_ROLES` | `'admin,pm'` | Gastos — roles que ven y gestionan los gastos de todos y sus justificantes (CSV) |
| `POLICY_SIMULATION_DEFAULT_LAST_N` | `100` | Políticas — el simulador reproduce las últimas N entidades del dominio salvo que se indique un rango de fechas |
| `POLICY_SIMULATION_MAX_ENTITIES` | `1000` | Políticas — máximo de entidades que reproduce una simulación |
| `POLICY_DOCUMENT_TYPES` | `'receipt,invoice,ticket,attendees,other'` | Políticas — tipos de documento que puede pedir un resultado «exigir adjunto» (CSV) |
| `TRANSLATION_ENABLED` | `True` | Traducción — activada para la empresa: los mensajes de clientes se muestran en el idioma de cada operador y las respuestas salen en el del cliente (desactivada: no se envía nada a un traductor) |
| `TRANSLATION_PROVIDER` | `'ai'` | Traducción — proveedor: ai (el proveedor de IA de la empresa), deepl o azure (credenciales de la empresa) |
| `TRANSLATION_CHANNELS` | `'ticket,email,livechat,whatsapp,slack,teams,portal_assistant,internal_chat,kb,editor'` | Traducción — canales en los que se aplica (CSV): ticket, email, livechat, whatsapp, slack, teams, portal_assistant, internal_chat, kb, editor |
| `TRANSLATION_OUTBOUND_AUTO` | `True` | Traducción — una respuesta pública enviada sin vista previa (Slack, API) sale traducida al idioma del cliente |
| `TRANSLATION_INCLUDE_ORIGINAL` | `False` | Traducción — el cliente recibe también el texto original del operador debajo de la traducción |
| `TRANSLATION_DETECT_MIN_CONFIDENCE` | `0.6` | Traducción — la detección local de idioma decide a partir de esta confianza (0-1); por debajo, detecta el proveedor |
| `TRANSLATION_MAX_BATCH_CHARS` | `12000` | Traducción — caracteres enviados al proveedor por llamada (los lotes más largos se dividen) |
| `TRANSLATION_AI_MAX_TOKENS` | `8192` | Traducción — proveedor de IA: máximo de tokens de la respuesta por llamada |
| `TRANSLATION_COST_PER_MILLION_CHARS_USD` | `0.0` | Traducción — precio de DeepL/Azure por millón de caracteres (USD); cuenta para el tope diario de IA (0: no cuenta) |
| `TRANSLATION_CACHE_RETENTION_DAYS` | `180` | Traducción — las traducciones en caché sin usar durante más de N días se eliminan (0: nunca) |
| `TRANSLATION_KB_LANGUAGES` | `''` | Traducción — idiomas del portal en los que se generan los artículos de conocimiento (CSV; vacío: todos los del portal) |
| `PORTAL_LANGUAGES` | `''` | Portal de clientes (PENDIENTE 97) — idiomas que la empresa ofrece a sus clientes (CSV de es, en, fr, de, it, pt, pl, zh; vacío: los 8) |
| `PORTAL_DEFAULT_LANGUAGE` | `''` | Portal de clientes (PENDIENTE 97) — idioma por defecto, uno de los activos (vacío: el de la empresa si está activo; si no, el primero activo) |
| `ALM_USAGE_IDLE_DAYS` | `60` | Uso de licencias — sin uso durante más de N días: «sin uso» |
| `ALM_USAGE_UNDERUSED_DAYS` | `30` | Uso de licencias — sin uso durante más de N días (y hasta el límite de «sin uso»): «infrautilizada» |
| `ALM_USAGE_MIN_ACTIVE_DAYS` | `4` | Uso de licencias — cuando la fuente da frecuencia, menos días activos que estos en su periodo: «infrautilizada» |
| `ALM_USAGE_STALE_DATA_DAYS` | `7` | Uso de licencias — la evidencia leída hace más de N días está desactualizada (se muestra, nunca se usa para recuperar) |
| `ALM_USAGE_SYNC_INTERVAL_HOURS` | `24` | Uso de licencias — la sincronización programada lee cada fuente activa cada N horas |
| `ALM_USAGE_MAX_PAGES` | `200` | Uso de licencias — máximo de páginas que lee un conector por llamada (protege contra paginación descontrolada) |
| `ALM_USAGE_REPORT_PERIOD_DAYS` | `30` | Uso de licencias — periodo de los informes de uso y registros leídos (Microsoft 365 acepta 7, 30, 90 o 180) |
| `ALM_USAGE_INTUNE_MAX_APPS` | `500` | Uso de licencias — Intune: aplicaciones detectadas cuyos dispositivos se leen por sincronización |
| `ALM_USAGE_SYNC_LOG_RETENTION_DAYS` | `180` | Uso de licencias — los registros de sincronización de más de N días se eliminan |
| `ALM_USAGE_CREATE_ASSETS` | `True` | Uso de licencias — un dispositivo inventariado que aún no es un activo se crea como activo |
| `ALM_RECLAIM_GRACE_DAYS` | `30` | Recuperación — una asignación de menos de N días nunca se recupera |
| `ALM_RECLAIM_KEEP_DAYS` | `90` | Recuperación — cuando el titular dice que aún la necesita, se le deja en paz durante N días |
| `ALM_RIGHTSIZING_WINDOW_DAYS` | `90` | Dimensionamiento — un servicio cuenta como usado si se usó en los últimos N días |
| `ALM_UNMANAGED_LOOKBACK_DAYS` | `365` | Software no gestionado — se analizan los gastos de software de los últimos N días |
| `ALM_UNMANAGED_MIN_OCCURRENCES` | `2` | Software no gestionado — apariciones necesarias para proponerlo (gastos, usuarios o dispositivos) |
| `GOOGLE_ADMIN_API_BASE` | `'https://admin.googleapis.com'` | Uso de licencias — URL base de Google Admin SDK (Directory y Reports) |
| `GOOGLE_LICENSING_API_BASE` | `'https://licensing.googleapis.com'` | Uso de licencias — URL base de Google Enterprise License Manager |
| `BUDGET_LINE_TYPES` | `'personal,licencias,subcontratacion,material,viajes,otros'` | Presupuestos — tipos de línea (CSV); «personal» se valora a partir de las imputaciones de horas |
| `BUDGET_EXPENSE_TYPE_MAP` | `'travel:viajes,accommodation:viajes,meals:viajes,software:licencias,hardware:material,training:otros,subcontract:subcontratacion,other:otros'` | Presupuestos — en qué tipo de línea cuenta cada categoría de gasto (categoría:tipo, CSV) |
| `BUDGET_APPROVER_ROLES` | `'admin'` | Presupuestos — roles que aprueban o rechazan cuando no se aplica ningún flujo de aprobación (CSV) |
| `BUDGET_MANAGER_ROLES` | `'admin,pm,hr'` | Presupuestos — roles que crean y editan presupuestos (CSV) |
| `BUDGET_REVENUE_TYPES` | `'horas,hitos,cuotas,otros_ingresos'` | Presupuestos — tipos de línea de ingresos (CSV) |
| `BUDGET_CEILING_POLICY` | `'avisar'` | Presupuestos — avisar o bloquear cuando los presupuestos hijos superan el techo del padre |
| `BUDGET_JUSTIFICATION_MIN_AMOUNT` | `5000.0` | Presupuestos — las líneas de este importe o más necesitan una justificación para enviarse |
| `BUDGET_CAMPAIGN_REMINDER_DAYS` | `7` | Presupuestos — días antes del cierre de una campaña para recordar a los responsables los presupuestos sin enviar |
| `BUDGET_CONTROL_POLICY` | `'avisar'` | Presupuestos — aprobar un gasto o introducir un pedido por encima del importe disponible: no, avisar o bloquear |
| `BUDGET_VARIANCE_EXPLAIN_PCT` | `15.0` | Presupuestos — una desviación mensual por tipo de este % o más necesita una explicación antes de cerrar el mes |
| `BUDGET_VARIANCE_EXPLAIN_MIN_AMOUNT` | `1000.0` | Presupuestos — …y de este importe o más (deben cumplirse ambas) |
| `BUDGET_ALM_LINE_TYPE` | `'herramientas'` | Presupuestos — tipo de línea donde los contratos y licencias de ALM cuentan como comprometidos y, en meses pasados, como real (PENDIENTE 77; antes `'licencias'`) |
| `BUDGET_AI_LINE_TYPE` | `'ia'` | Presupuestos — tipo de partida del uso de IA del proyecto (PENDIENTE 77) |
| `BUDGET_AI_UNATTRIBUTED_RULE` | `'horas'` | Presupuestos — reparto del uso de IA sin proyecto: `ninguno` u `horas` (PENDIENTE 77) |
| `BUDGET_AI_FORECAST_METHOD` | `'ritmo'` | Presupuestos — previsión al cierre por defecto de la partida de IA (PENDIENTE 77) |
| `BUDGET_TEMPLATE_DEFAULT_TYPES` | `'ia,herramientas'` | Presupuestos — partidas que trae siempre una plantilla nueva (PENDIENTE 77) |
| `INTERNAL_IT_ERP_ACCOUNT` | `''` | Clientes internos (rev. 193): cuenta del ERP de TI o centro de coste que se abona en los asientos de cargo interno. En vivo (`presupuestos`); se edita en Configuración → Finanzas → Clientes internos. |
| `ALM_HANDOVER_ACT_ENABLED` | `True` | Licencias y hardware — emite un acta de entrega y devolución (firmada) cuando un activo cambia de manos |
| `ALM_HANDOVER_CHECKLIST` | `'charger,case,peripherals,no_visible_damage,data_wiped,accounts_removed'` | Licencias y hardware — elementos de la lista de comprobación de entrega/devolución (CSV de códigos) |
| `ALM_ACT_ESIGN_PROVIDER` | `'manual'` | Licencias y hardware — quién firma las actas: manual (en la aplicación), docusign o adobe_sign |
| `ALM_LOAN_DEFAULT_DAYS` | `14` | Licencias y hardware — duración por defecto de un préstamo (días) |
| `ALM_LOAN_REMINDER_DAYS` | `2` | Licencias y hardware — días antes del vencimiento de un préstamo en que se recuerda al titular |
| `ALM_RENEWAL_LEAD_DAYS` | `30` | Licencias y hardware — días antes del plazo de preaviso en que se anuncia una renovación |
| `ALM_LICENSE_NOTICE_DAYS` | `30` | Licencias y hardware — días de preaviso de una licencia sin contrato |
| `ALM_RENEWAL_NOTIFY_ROLES` | `'admin'` | Licencias y hardware — roles notificados de las renovaciones sin responsable (CSV) |
| `ALM_PERPETUAL_AMORTIZATION_MONTHS` | `36` | Licencias y hardware — meses en que se amortiza una licencia perpetua |
| `ALM_REBILL_MARKUP_PCT` | `0.0` | Licencias y hardware — margen (%) sobre el coste refacturado a clientes |
| `ALM_RECONCILIATION_TOLERANCE_PCT` | `2.0` | Licencias y hardware — tolerancia (%) entre contrato, factura y gasto |
| `ALM_RECONCILIATION_EXPENSE_WINDOW_DAYS` | `45` | Licencias y hardware — días en torno a una factura en que se buscan gastos coincidentes |
| `ALM_EXPENSE_CATEGORIES` | `'software,hardware'` | Licencias y hardware — categorías de gasto que pueden pagar una factura de proveedor (CSV) |
| `ALM_CONCURRENT_PEAK_WINDOW_DAYS` | `90` | Licencias y hardware — ventana (días) del pico concurrente medido |
| `ALM_OFFBOARDING_LICENSE_RELEASE_DAYS` | `0` | Baja de personal — días tras la fecha de salida para liberar las licencias de la persona (0: de inmediato) |
| `ALM_OFFBOARDING_PENDING_ASSETS` | `'avisar'` | Baja de personal — equipos aún no devueltos: avisar (advierte), confirmar (una desactivación manual debe confirmarlo) o bloquear (se rechaza una desactivación manual; SCIM y el fin de contrato nunca se bloquean) |
| `ALM_RETURN_DUE_DAYS` | `7` | Devoluciones — días de que dispone la persona para devolver cada equipo (0: sin plazo) |
| `ALM_RETURN_GROUP_ID` | `''` | Devoluciones — cola del service desk (id de grupo) para los tickets de devolución; vacío: reglas de enrutamiento |
| `ALM_PURCHASE_GROUP_ID` | `''` | Compras — cola (id de grupo) para las solicitudes de compra cuando no hay puesto o unidad libre; vacío: reglas de enrutamiento |
| `ALM_BREAKDOWN_GROUP_ID` | `''` | Averías — cola (id de grupo) para las averías comunicadas desde «Mi equipo»; vacío: reglas de enrutamiento |
| `ALM_KIT_ON_HIRE` | `True` | Alta de personal — propone el kit correspondiente al crear a una persona (manualmente o por SCIM) |
| `ALM_KIT_FALLBACK_ROLES` | `'admin,hr'` | Alta de personal — roles que confirman un kit cuando la persona nueva no tiene responsable (CSV) |
| `ALM_CONTRACT_END_OFFBOARDING` | `True` | Baja de personal — cuando termina el contrato de un subcontratista (disponible hasta), abre la baja automáticamente |

**Proceso, infraestructura y backends opcionales (`config_groups/proceso_config.py`) — 74 variables**

Hasta la segunda auditoría de 2026-11 (hallazgo 16) estas variables se leían con `os.getenv`/`os.environ` en 36 módulos (95 lecturas). Mismos nombres de entorno y valores por defecto; los booleanos ahora aceptan `1/true/yes/on` (antes solo contaba `1`) y un valor vacío significa el valor por defecto. **El arranque rechaza `DISABLE_CSRF_MIDDLEWARE=1` en staging/production** (y `ENABLE_SUPERADMIN_BYPASS=1` fuera de development, como antes); `TENANT_AUTO_*=0` registra ahí un CRITICAL. Los valores del `.env` ahora se aplican aunque el fichero no esté exportado al proceso.

| Nombre | Defecto | Significado |
|---|---|---|
| `ENABLE_APSCHEDULER` | `True` | Ejecuta el APScheduler en proceso. |
| `ENABLE_CELERY_BEAT` | `False` | Declara que Celery beat está en ejecución. |
| `CELERY_BEAT` | `False` | Alias heredado de ENABLE_CELERY_BEAT (cualquiera activado = beat). |
| `FAIL_ON_DUAL_SCHEDULER` | `True` | Impide arrancar con ambos planificadores activados. |
| `FAIL_ON_SCHEMA_DRIFT` | `None` | Aborta el arranque ante una deriva de Alembic; sin definir = activado en staging/production, desactivado en el resto. |
| `EXPECTED_ALEMBIC_REVISION` | `''` | Revisión de Alembic fijada adicionalmente que se comprueba al arrancar. |
| `EXPOSE_API_DOCS` | `False` | Expone Swagger/ReDoc/OpenAPI en producción y staging (PENDIENTE 150: desde el 22-12-2026 staging tampoco los expone por defecto). |
| `CSRF_DOUBLE_SUBMIT` | `False` | Exige además X-CSRF-Token == cookie csrf_token. |
| `DISABLE_CSRF_MIDDLEWARE` | `False` | Desactiva las comprobaciones CSRF (se rechaza en staging/production). |
| `ENABLE_SUPERADMIN_BYPASS` | `False` | Bypass de login solo para desarrollo (solo development + SQLite). |
| `TENANT_AUTO_FILTER_GLOBAL` | `True` | Filtro de tenant global del ORM (se lee al importar). |
| `TENANT_AUTO_STAMP_ON_INSERT` | `True` | Estampa organization_id en las filas nuevas (se lee al importar). |
| `TENANT_SESION_SIN_CONTEXTO` | `'cerrar'` | Sesión sin tenant, sin superadmin y sin contexto de sistema declarado: `cerrar` (por defecto desde el 23-11-2026: TenantIsolationError + RLS no devuelve filas) \| `avisar` (sin filtro, un WARNING por punto de llamada; solo para localizar un punto sin declarar). Véase docs/seguridad/rutas_anonimas.md. |

| `RLS_REQUIRED` | `None` | Aborta el arranque si el RLS de Postgres no está armado (rol de aplicación sin BYPASSRLS); sin definir = activado en staging/production. |
| `VIGIA_BUCLE_ACTIVO` | `True` | PENDIENTE 67: vigila el bucle de eventos de cada worker de la API y registra los bloqueos con su pila (`app/core/vigia_del_bucle.py`). |
| `VIGIA_BUCLE_UMBRAL_S` | `1.0` | Retraso del bucle (s) que se registra como WARNING con la pila de lo que lo bloquea. |
| `VIGIA_BUCLE_INTERVALO_S` | `0.25` | Periodo (s) del latido del vigía. |
| `VIGIA_BUCLE_VOLCADO_S` | `3.0` | Bucle parado (s) tras el que `faulthandler` vuelca a stderr la pila de todos los hilos (funciona con el GIL retenido); menor que `API_TIMEOUT_LATIDO_WORKER` del compose. 0 = apagado. |
| `VIGIA_GC_UMBRAL_S` | `0.5` | Pausa del recolector (s) que se registra como WARNING. 0 = apagado. |
| `GC_CONGELAR_TRAS_ARRANQUE` | `True` | `gc.freeze()` al acabar el arranque: la recolección completa deja de recorrer lo cargado al arrancar (1,48 s → 0,000 s medidos). |
| `REDIS_RECONNECT_BACKOFF_SECONDS` | `30.0` | Espera antes de reintentar Redis tras un fallo. |
| `PREDICTIVE_STATS_MAX_TICKETS` | `200` | Tickets analizados por petición de estadísticas predictivas. |
| `CHANGE_BATCH_SCORE_MAX` | `100` | Cambios puntuados por pasada de lote del CAB. |
| `DUCKDB_PATH` | `''` | Heredado (el OLAP compartido se retiró el 29-11-2026): solo da la carpeta base del almacén por empresa del motor si `ANALITICA_ALMACEN_DIR` está vacío. |
| `AI_MODELS_CATALOG_PATH` | `''` | JSON del catálogo de modelos y precios de IA; vacío = app/core/ai_models.json. |
| `APP_DB_USER` | `''` | Rol de BD que no es propietario, creado por `python -m app.db.rls`. |
| `APP_DB_PASSWORD` | `''` | Contraseña de APP_DB_USER. |
| `SEED_USERS_DATA_PATH` | `'seed_users_data.json'` | Siembra — JSON de usuarios. |
| `SEED_CLIENTS_DATA_PATH` | `'seed_clients_data.json'` | Siembra — JSON de clientes. |
| `SEED_EMAIL_TEMPLATES_PATH` | `'seed_email_templates.json'` | Siembra — JSON de plantillas de correo. |
| `SEED_API_KEY_DEMO` | `'nxpm_demo_integration_key_1234'` | Siembra — clave de API de demo (se guarda con hash al insertar). |
| `UPLOADS_DIR` | `'uploads'` | Raíz de las subidas de colaboración (distinta de UPLOAD_DIR). |
| `COLLAB_STORAGE_BACKEND` | `'local'` | local | s3 | minio. |
| `COLLAB_S3_BUCKET` | `None` | Bucket S3 de colaboración. |
| `COLLAB_S3_PREFIX` | `'collaboration/'` | Prefijo de claves S3 de colaboración. |
| `COLLAB_S3_REGION` | `'eu-west-1'` | Región S3 de colaboración. |
| `COLLAB_S3_ENDPOINT` | `None` | Endpoint compatible con S3 (MinIO, versitygw). |
| `CLAMAV_ENABLED` | `False` | Analiza con clamd **todas** las subidas (`app/core/antivirus.py`, PENDIENTE 121). Sin él solo se detecta la firma de prueba EICAR. |
| `CLAMAV_HOST` | `'localhost'` | Host de clamd. |
| `CLAMAV_PORT` | `3310` | Puerto de clamd. |
| `CLAMAV_SOCKET` | `None` | Socket UNIX de clamd (prevalece sobre host/puerto). |
| `CLAMAV_TIMEOUT` | `30.0` | Timeout de clamd (s). |
| `CLAMAV_SI_NO_RESPONDE` | `'rechazar'` | Si clamd no da veredicto (caído, sin respuesta a tiempo, límite de tamaño): `rechazar` (503 `antivirus_no_disponible`, falla cerrado) o `aceptar` (se guarda sin analizar, con aviso en el log). PENDIENTE 121. |
| `COLLAB_SEARCH_BACKEND` | `'auto'` | auto | simple | pg | opensearch. |
| `OPENSEARCH_URL` | `'http://localhost:9200'` | URL de OpenSearch. Con COLLAB_SEARCH_BACKEND=opensearch, localhost impide arrancar en production (19-11-2026). |
| `OPENSEARCH_USER` | `None` | Usuario de OpenSearch. |
| `OPENSEARCH_PASSWORD` | `None` | Contraseña de OpenSearch. |
| `COLLAB_BUS_BACKEND` | `'memory'` | memory | redis | nats. |
| `NATS_URL` | `'nats://localhost:4222'` | URL de NATS para el bus nats. |
| `COLLAB_QUEUE_WORKERS` | `4` | Workers de la cola en proceso de colaboración. |
| `LIVEKIT_URL` | `'wss://livekit.local'` | URL de LiveKit. |
| `LIVEKIT_API_KEY` | `None` | Clave de API de LiveKit. |
| `LIVEKIT_API_SECRET` | `None` | Secreto de API de LiveKit. |
| `VAPID_CONTACT` | `'mailto:noreply@contecflow.local'` | Contacto de web push. |
| `VAPID_PUBLIC_KEY` | `None` | Clave pública de web push. |
| `VAPID_PRIVATE_KEY` | `None` | Clave privada de web push. |
| `APP_PUBLIC_URL` | `''` | Base de los enlaces del resumen de chat por correo; vacío = FRONTEND_URL (19-11-2026, antes localhost:3000). localhost impide arrancar en production. |
| `MS365_TENANT_ID` | `'common'` | Tenant de Microsoft 365 para el OAuth de colaboración. |
| `MS365_CLIENT_ID` | `None` | OAuth de colaboración — id de cliente de Microsoft 365. Desde el 06-12-2026 (PENDIENTE 24) el token se refresca solo con el `refresh_token` (antes de caducar y tras un 401); si el proveedor lo rechaza, la integración queda «Hay que volver a autorizarla» en Ajustes › Administración del chat › Integraciones (botón «Autorizar») y quien la creó recibe un aviso. |
| `MS365_CLIENT_SECRET` | `None` | OAuth de colaboración — secreto de Microsoft 365. |
| `MS365_REDIRECT_URI` | `None` | OAuth de colaboración — redirección de Microsoft 365. |
| `JIRA_CLIENT_ID` | `None` | OAuth de colaboración — id de cliente de Jira. |
| `JIRA_CLIENT_SECRET` | `None` | OAuth de colaboración — secreto de Jira. |
| `JIRA_REDIRECT_URI` | `None` | OAuth de colaboración — redirección de Jira. |
| `GITHUB_CLIENT_ID` | `None` | OAuth de colaboración — id de cliente de GitHub. |
| `GITHUB_CLIENT_SECRET` | `None` | OAuth de colaboración — secreto de GitHub. |
| `GITHUB_REDIRECT_URI` | `None` | OAuth de colaboración — redirección de GitHub. |
| `GITLAB_CLIENT_ID` | `None` | OAuth de colaboración — id de cliente de GitLab. |
| `GITLAB_CLIENT_SECRET` | `None` | OAuth de colaboración — secreto de GitLab. |
| `GITLAB_REDIRECT_URI` | `None` | OAuth de colaboración — redirección de GitLab. |
| `GITHUB_WEB_BASE` | `'https://github.com'` | Base web/OAuth de GitHub; GitHub Enterprise Server: https://github.company.com (19-11-2026). |
| `GITHUB_API_BASE` | `'https://api.github.com'` | Base REST de GitHub; GHES: https://github.company.com/api/v3. Por integración: `config.api_base`. |
| `GITLAB_BASE_URL` | `'https://gitlab.com'` | Base de GitLab (autoalojado). Por integración: `config.base_url`. |
| `GOOGLE_CLIENT_ID` | `None` | OAuth de colaboración — id de cliente de Google. |
| `GOOGLE_CLIENT_SECRET` | `None` | OAuth de colaboración — secreto de Google. |
| `GOOGLE_REDIRECT_URI` | `None` | OAuth de colaboración — redirección de Google. |
| `WHISPER_LOCAL` | `False` | Los subtítulos del chat recurren a whisper local. |
| `WHISPER_BIN` | `'whisper'` | Binario de whisper. |
| `WHISPER_MODEL` | `'base'` | Modelo de whisper. |
| `WHISPER_LOCAL_BIN` | `''` | Binario del proveedor de STT (prevalece sobre WHISPER_BIN). |
| `WHISPER_LOCAL_MODEL` | `''` | Modelo del proveedor de STT (prevalece sobre WHISPER_MODEL). |
| `WHISPER_LOCAL_LANGUAGE` | `'es'` | Idioma por defecto del proveedor de STT. |
| `WHISPER_LOCAL_TIMEOUT_SEGUNDOS` | `300` | Tiempo máximo de Whisper local por audio (PENDIENTE 47; antes fijo en el código). |
| `WHISPER_LOCAL_TIPO` | `''` | Tipo del STT local: `whisper` (openai-whisper) o `whisper.cpp`; vacío = por el nombre del binario (`whisper-cli` es whisper.cpp). PENDIENTE 47. |
| `GEOIP_LOOKUP_ENABLED` | `False` | Envía la IP pública de cada inicio de sesión o refresco a GEOIP_LOOKUP_URL (tercero; desactivado por defecto desde el 23-11-2026 por el RGPD: requiere base jurídica, registro de actividades y contrato de encargado). |
| `GEOIP_LOOKUP_URL` | `'https://ipapi.co/{ip}/json/'` | Servicio de geolocalización por IP; se sustituye `{ip}`. |
| `GEOIP_CACHE_TTL_SECONDS` | `86400` | Caché por IP de las respuestas de geolocalización (s). |

**Escalas compartidas (`config_groups/escalas_config.py`, aplicadas por `app/core/escalas.py`) — 5 variables**

Sobrescribibles en vivo (grupos `risk` y `service_desk`).

| Nombre | Defecto | Significado |
|---|---|---|
| `RISK_PROBABILITY_CRITICAL` | `0.75` | Probabilidad prevista (0-1) — crítico desde. |
| `RISK_PROBABILITY_HIGH` | `0.5` | Probabilidad prevista (0-1) — alto desde. |
| `RISK_PROBABILITY_MEDIUM` | `0.25` | Probabilidad prevista (0-1) — medio desde. |
| `ALERT_CORRELATION_PROBLEM_SCORE` | `0.65` | Correlación de alertas — sugiere o crea un problema desde esta puntuación (y ≥3 tickets). |
| `ALERT_CORRELATION_REVIEW_SCORE` | `0.35` | Correlación de alertas — sugiere revisión desde esta puntuación. |

**Mi cuaderno (`app/core/config.py`, migración 202, docs/CUADERNO.md) — 3 variables**

Todo lo demás del cuaderno (etiquetas por defecto, plantillas, política de baja, días de papelera, IA y voz) es por empresa en Configuración › Mi cuaderno.

| Nombre | Defecto | Significado |
|---|---|---|
| `CUADERNO_PAGE_MAX_BYTES` | `2097152` | Tamaño máximo del contenido de una página (JSON del editor, bytes); el estado de colaboración acepta el doble. |
| `CUADERNO_COLLAB_HISTORY_MAX` | `20` | Instantáneas de colaboración (Yjs) conservadas por página (0 = sin límite). |
| `CUADERNO_VOICE_MAX_BYTES` | `26214400` | Tamaño máximo de una nota de voz enviada a transcripción (bytes). |
| `ANALITICA_SQL_LIBRE` | `true` | Motor analítico: permite SQL libre escrito por el modelo, siempre por la política de solo lectura (D3; por empresa). |
| `ANALITICA_FILAS_MAX` | `5000` | Motor analítico: filas máximas por consulta (LIMIT forzado; por empresa). |
| `ANALITICA_TIEMPO_MAX_MS` | `15000` | Motor analítico: tiempo máximo de ejecución por consulta en ms (por empresa). |
| `ANALITICA_COSTE_MAX` | `5000000.0` | Motor analítico: coste máximo del planificador de PostgreSQL (EXPLAIN) antes de rechazar (por empresa). |
| `ANALITICA_PREGUNTAS_POR_MINUTO` | `20` | Motor analítico: preguntas en lenguaje natural por persona y minuto (por empresa; F2). |
| `ANALITICA_GASTO_DIARIO_USD` | `0.0` | Motor analítico: tope diario de gasto en IA (USD) de la empresa para preguntas; 0 = sin tope propio (sigue valiendo `AI_DAILY_BUDGET_USD`). |
| `ANALITICA_REINTENTOS` | `2` | Motor analítico: intentos de corrección cuando el plan o el SQL del modelo se rechaza, falla o no responde a la pregunta. |
| `ANALITICA_UMBRAL_CLARIDAD` | `6` | Motor analítico: claridad (0-10) por debajo de la que se pregunta antes de contestar; 0 = nunca. |
| `ANALITICA_MEMORIA_TURNOS` | `6` | Motor analítico: turnos anteriores de la conversación que ve el modelo (preguntas de seguimiento). |
| `ANALITICA_FILAS_A_LA_IA` | `20` | Motor analítico: filas del resultado que ve el modelo para redactar; 0 = texto determinista sin enviar datos al modelo. |
| `ANALITICA_TOKENS_MAX` | `1500` | Motor analítico: tokens máximos de salida por llamada al modelo. |
| `ANALITICA_METRICAS_AL_MODELO` | `40` | Motor analítico: métricas certificadas que ve el modelo en cada pregunta, las más pertinentes (las de la conversación, el glosario y los ejemplos van siempre); 0 = todas (PENDIENTE 157). |
| `ANALITICA_ALMACEN_ACTIVO` | `true` | Motor analítico: usar el almacén DuckDB de la empresa para preguntas pesadas de histórico (D1; por empresa). |
| `ANALITICA_FRESCURA_RECIENTE_MIN` | `60` | Motor analítico: antigüedad máxima (min) de la carga del almacén para responder datos recientes desde él. |
| `ANALITICA_FRESCURA_HISTORICO_HORAS` | `26` | Motor analítico: antigüedad máxima (h) de la última carga COMPLETA para preguntas de histórico. |
| `ANALITICA_UMBRAL_FILAS_ALMACEN` | `200000` | Motor analítico: filas de las entidades consultadas a partir de las que se va al almacén. |
| `ANALITICA_UMBRAL_DIAS_ALMACEN` | `365` | Motor analítico: ventana temporal (días) a partir de la que se va al almacén. |
| `ANALITICA_CARGA_SOLAPE_DIAS` | `7` | Motor analítico: días que relee cada carga incremental del almacén (ediciones tardías). |
| `ANALITICA_CARGA_COMPLETA_HORAS` | `24` | Motor analítico: horas tras las que la carga del almacén es completa. |
| `ANALITICA_ALMACEN_DIR` | `''` | Motor analítico (despliegue): carpeta de los ficheros DuckDB por empresa; vacío = «analitica» junto a `DUCKDB_PATH`. |
| `ANALITICA_CLAVE_FIRMA` | `''` | Motor analítico (despliegue, secreto): clave privada Ed25519 de firma de recibos (base64 de 32 bytes o PEM); vacío = recibos con firma null (D8). |
| `ANALITICA_CLAVES_ANTERIORES` | `''` | Motor analítico (despliegue): claves públicas anteriores aceptadas al verificar tras una rotación (CSV `kid:base64`). |

**Ticket a PR (`app/core/config.py`, migración 203, docs/integraciones/TICKET_A_PR.md) — 17 variables**

Valores por defecto de la plataforma. Cada empresa activa el módulo (desactivado por defecto) y ajusta motor, modelo, límites, ficheros protegidos, pruebas y plantillas en Configuración › Ticket a PR (clave de `app_settings` `ticket_pr.config`); las credenciales de Git viven cifradas en el almacén de integraciones (proveedor `ticket_pr`).

| Nombre | Defecto | Significado |
|---|---|---|
| `TICKET_PR_ENGINE_IMAGE` | `ghcr.io/anomalyco/opencode` | Imagen del motor del agente de programación (OpenCode). |
| `TICKET_PR_ENGINE_VERSION` | — | Versión fijada del motor (etiqueta o digest `sha256:`). Vacía o `latest`: no se ejecuta nada. |
| `TICKET_PR_ENGINE_EGRESS_HOSTS` | *(vacío)* | Hosts que el motor necesita al arrancar (lista de permitidos del proxy de salida, además de la API del modelo). Con OpenCode 1.2.10, ninguno (verificado 14-12-2026); antes `models.dev,registry.npmjs.org`. |
| `TICKET_PR_ALLOW_SHARED_AI_PROVIDER` | `false` | Aislamiento (15-12-2026): el agente solo usa un proveedor de IA de la propia empresa, porque la clave del modelo entra en su contenedor (imagen y salidas las elige la empresa). `true` admite también el global o el del `.env` (compartidos por todas las empresas); solo para instalaciones de un solo cliente. |
| `TICKET_PR_EGRESS_PROXY_IMAGE` | `ubuntu/squid:6.6-24.04_beta` | Proxy de salida (squid) con la lista de permitidos; la única salida del contenedor del agente. |
| `TICKET_PR_HELPER_IMAGE` | `busybox:1.36.1` | Imagen auxiliar (sh + tar) para llenar y vaciar el volumen del espacio de trabajo, sin red. |
| `TICKET_PR_DOCKER_BIN` | `docker` | CLI de Docker. Sin Docker no se ejecuta nada. |
| `TICKET_PR_CPUS` | `2.0` | Límite de CPU por contenedor. |
| `TICKET_PR_MEMORY_MB` | `4096` | Límite de memoria por contenedor (sin swap). |
| `TICKET_PR_PIDS_LIMIT` | `512` | Límite de procesos por contenedor. |
| `TICKET_PR_PLAN_TIMEOUT_MIN` | `15` | Tiempo máximo de la fase de plan (min); después `docker kill`. |
| `TICKET_PR_BUILD_TIMEOUT_MIN` | `45` | Tiempo máximo de la fase de compilación y de las pruebas (min). |
| `TICKET_PR_MAX_RUNS_PER_DAY` | `20` | Ejecuciones del agente por empresa y día (UTC). |
| `TICKET_PR_MAX_COST_PER_DAY_USD` | `20.0` | Coste de IA del agente por empresa y día (USD; 0: sin tope propio, sigue aplicando el tope de IA de la empresa). |
| `TICKET_PR_MAX_CONCURRENT` | `2` | Ejecuciones del agente en curso a la vez por empresa. |
| `TICKET_PR_MAX_REPO_MB` | `200` | Tamaño máximo del repositorio sin comprimir entregado al agente (MB). |
| `TICKET_PR_MAX_CHANGED_FILES` | `50` | Por encima de este número de ficheros modificados se bloquea la PR. |
| `TICKET_PR_MAX_DIFF_KB` | `512` | Por encima de este tamaño de contenido modificado se bloquea la PR (KB). |
| `TICKET_PR_DOWNLOAD_MODE` | `archive` | Cómo se baja el código (PENDIENTE 45): `archive` (archivo del commit por la API del proveedor) o `partial_clone` (git sin historia ni contenidos y solo las rutas de cada repositorio; para repositorios grandes). La empresa lo cambia en Configuración › Del ticket al PR y cada repositorio puede tener el suyo. |
| `TICKET_PR_CLONE_TIMEOUT_S` | `300` | Tiempo máximo del clonado parcial (s); al pasarlo se para y la ejecución falla con `ticket_pr_git_clonado_tiempo`. La empresa lo ajusta entre 10 y 3600 (`limits.clone_timeout_s`). |
| `TICKET_PR_DOCKER_HOST` | *(vacío)* | Anfitrión Docker **dedicado** de los agentes (PENDIENTE 46, [DESPLIEGUE §J](DESPLIEGUE.md)): `tcp://agentes:2376` con TLS mutuo. Vacío: el Docker local del worker (solo desarrollo). El worker y la API nunca reciben el socket de Docker en producción. |
| `TICKET_PR_DOCKER_TLS_VERIFY` | `true` | Verifica el certificado del anfitrión dedicado y presenta el de cliente (`DOCKER_TLS_VERIFY`). En `false` la variable se quita: el cliente `docker` toma cualquier valor como verdadero. |
| `TICKET_PR_DOCKER_CERT_PATH` | *(vacío)* | Carpeta con `ca.pem`, `cert.pem` y `key.pem` del cliente para el anfitrión dedicado (en el compose, el volumen `agentes_certs`, subcarpeta `client`, de solo lectura). |
| `TICKET_PR_DOCKER_HOST_REQUIRED` | `false` | `true` (producción, lo pone `deploy/docker-compose.agentes.yml`): sin anfitrión dedicado, o con el socket local, no se ejecuta ningún agente (`ticket_pr_anfitrion_no_dedicado`). |
| `TICKET_PR_EGRESS_NETWORK` | `bridge` | Red del anfitrión por la que sale el proxy de la lista blanca (la única con salida; los agentes van en una red interna propia). Con `bridge` o vacía, desde el 15-12-2026 cada ejecución crea su propia red de salida (`cf-tpr-out-…`, se borra al terminar) y los proxies de distintas empresas no comparten red; una red con nombre se usa tal cual. |
| `TICKET_PR_EGRESS_PROXY_USER` | `proxy` | Usuario sin privilegios con el que arranca el proxy de la lista blanca (el de su imagen); sin capacidades y con la raíz de solo lectura. |
| `TICKET_PR_ORPHAN_MAX_AGE_MIN` | `300` | Contenedores, redes y volúmenes del agente más viejos que esto (min) se borran en la sincronización periódica (restos de un worker caído). Nunca menos que el BUILD más largo admitido + 5 (245). |
| `TICKET_PR_UPSTREAM_PROXY` | *(vacío)* | Proxy corporativo (PENDIENTE 44): `http://proxy.empresa:8080`. El proxy de la lista blanca reenvía a él y nunca sale directo. Vacío: sale directo. |
| `TICKET_PR_EXTRA_CA_FILE` | *(vacío)* | Paquete PEM **completo** (raíces públicas + CA del proxy que inspecciona TLS) que el agente usa como almacén de confianza (`SSL_CERT_FILE`, `NODE_EXTRA_CA_CERTS`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `GIT_SSL_CAINFO`), en un volumen de solo lectura. Sin él, detrás de un proxy así, el agente falla con `ticket_pr_tls_no_confiable`. |

**Conectores del marketplace (`config_groups/conectores_config.py`, 09-12-2026, PENDIENTE 42, docs/integraciones/CONECTORES_MARKETPLACE.md) — 16 variables**

Las credenciales nunca van aquí: son de cada empresa, cifradas en el almacén común (`conexion.marketplace`, una por instalación). Aquí las direcciones públicas de cada API (cambiables para un proxy o un entorno de pruebas del proveedor) y los límites de la sincronización.

| Nombre | Defecto | Significado |
|---|---|---|
| `CONECTOR_REINTENTOS` | `3` | Reintentos ante 429, 502, 503, 504 y fallos de red o de tiempo. |
| `CONECTOR_ESPERA_MAXIMA_SEGUNDOS` | `30.0` | Tope de espera por reintento: `Retry-After` se respeta hasta aquí; sin él, 1, 2, 4… s. |
| `CONECTOR_MAX_PAGINAS` | `50` | Páginas que se leen como mucho por entidad y sincronización (más: aviso `TRUNCATED` y no se borra lo no visto). También es el tope de páginas del descubrimiento de Kubernetes de la CMDB (PENDIENTE 47). |
| `CONECTOR_TAM_PAGINA` | `100` | Tamaño de página pedido a la fuente (también el `limit` de las listas de Kubernetes de la CMDB). |
| `NVD_PAUSA_SIN_CLAVE_SEGUNDOS` | `6.0` | Pausa entre peticiones a NVD sin clave (límite público: 5 cada 30 s). PENDIENTE 47. |
| `NVD_PAUSA_CON_CLAVE_SEGUNDOS` | `0.6` | Pausa entre peticiones a NVD con `nvd_api_key` (50 cada 30 s). |
| `TIPOS_BCE_URL` | `https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml` | Tipos de referencia diarios del BCE (antes fija en el código). |
| `TIPOS_BCE_HISTORICO_URL` | `https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml` | Histórico completo de tipos del BCE desde 1999, gratuito («Cargar histórico»; PENDIENTE 77). |
| `OPEN_EXCHANGE_RATES_URL` | `https://openexchangerates.org/api` | Base de la API de OpenExchangeRates (sincronización y prueba de conexión). |
| `CONECTOR_DIAS_ATRAS` | `90` | Ventana hacia atrás de ausencias, candidatos, facturas, asientos, elementos de trabajo y eventos. |
| `CONECTOR_DIAS_ADELANTE` | `180` | Ventana hacia delante de ausencias y eventos de calendario. |
| `CONECTOR_WORKDAY_MAX_PERSONAS_AUSENCIAS` | `500` | Personas de Workday cuyas ausencias se leen (una llamada por persona). |
| `CONECTOR_BAMBOOHR_API_BASE` | `'https://api.bamboohr.com/api/gateway.php'` | API de BambooHR (se añade `/{subdominio}/v1`). |
| `CONECTOR_GREENHOUSE_API_BASE` | `'https://harvest.greenhouse.io/v1'` | Harvest API de Greenhouse. |
| `CONECTOR_AZURE_DEVOPS_API_BASE` | `'https://dev.azure.com'` | Azure DevOps Services (se añade `/{organizacion}`). |
| `CONECTOR_AZURE_DEVOPS_API_VERSION` | `'7.1'` | `api-version` de Azure DevOps. |
| `CONECTOR_NETSUITE_DOMINIO` | `'suitetalk.api.netsuite.com'` | Dominio de SuiteTalk REST (`https://{cuenta}.{dominio}`). |
| `CONECTOR_GOOGLE_DIRECTORY_BASE` | `'https://admin.googleapis.com/admin/directory/v1'` | Admin SDK Directory de Google Workspace. |
| `CONECTOR_GOOGLE_CALENDAR_BASE` | `'https://www.googleapis.com/calendar/v3'` | Google Calendar API. |
| `CONECTOR_GOOGLE_DRIVE_BASE` | `'https://www.googleapis.com/drive/v3'` | Google Drive API (solo metadatos). |
| `CONECTOR_SALESFORCE_LOGIN_URL` | `'https://login.salesforce.com'` | Renovación del token de Salesforce (`/services/oauth2/token`); `https://test.salesforce.com` para sandbox. |

**Actualizaciones de la plataforma (`config_groups/actualizaciones_config.py`, 09-12-2026, PENDIENTE 53, docs/DESPLIEGUE.md «Actualizaciones desde Configuración»; defectos en `app/core/actualizaciones_ajustes.py`) — 20 variables**

| Nombre | Defecto | Significado |
|---|---|---|
| `ACTUALIZACIONES_ORIGEN` | `'https://api.github.com/repos/contecnova/contecflow-psa/releases'` | Origen de las versiones publicadas: API de GitHub Releases o carpeta con versiones/<v>/. |
| `ACTUALIZACIONES_TOKEN` | `''` | Token de lectura del origen (repositorio privado). Secreto: solo en .env. |
| `ACTUALIZACIONES_PREPUBLICACIONES` | `false` | Ofrecer también prepublicaciones (-rc). |
| `ACTUALIZACIONES_DIR` | `'backups/actualizaciones'` | Carpeta de trabajo: órdenes, descargas, copias previas, diario y versión instalada. |
| `ACTUALIZACIONES_FIRMANTES` | `'versiones/firmantes_permitidos'` | Firmantes permitidos de la instalación (allowed_signers) para la firma del manifiesto. |
| `ACTUALIZACIONES_MODO` | `'docker'` | docker o local: cómo se copian la base, se migra y se reinicia. |
| `ACTUALIZACIONES_EJECUTOR` | `'anfitrion'` | anfitrion (setup actualizar / actualizar.py vigilar) o proceso (la API lo lanza al aprobar). |
| `ACTUALIZACIONES_CMD_MIGRAR` | `''` | Orden de migración en modo local (vacío: python scripts/migrar.py). |
| `ACTUALIZACIONES_CMD_PARAR` | `''` | Orden que para la aplicación antes de la copia previa (vacío: api, worker y beat en Docker; setup dev stop en local). |
| `ACTUALIZACIONES_CMD_REINICIO` | `''` | Orden de reinicio (vacío: setup dev stop/start en local, docker_stack.py reconstruir en Docker). |
| `ACTUALIZACIONES_URL_SALUD` | `''` | URL de salud tras reiniciar (vacío: BACKEND_URL/health). |
| `ACTUALIZACIONES_SALUD_INTENTOS` | `30` | Intentos de la comprobación de salud. |
| `ACTUALIZACIONES_SALUD_ESPERA_S` | `10` | Segundos entre intentos de salud. |
| `ACTUALIZACIONES_TIMEOUT_S` | `60` | Tiempo máximo de cada consulta o descarga del origen. |
| `ACTUALIZACIONES_PASO_TIMEOUT_S` | `3600` | Tiempo máximo de la migración y del reinicio. |
| `ACTUALIZACIONES_MAX_MB` | `2048` | Tamaño máximo de cada descarga (MB). |
| `ACTUALIZACIONES_CONSULTA_CADA_S` | `21600` | Segundos que vale la última consulta al origen antes de repetirla. |
| `ACTUALIZACIONES_EXIGIR_CAB` | `false` | Exigir referencia del cambio aprobado por el CAB para proponer. |
| `ACTUALIZACIONES_COPIAS_CONSERVAR` | `3` | Copias previas que se conservan (llevan datos personales). |
| `ACTUALIZACIONES_CONSERVAR` | `'.env,.git,backups,uploads,.venv,venv,frontend/node_modules,logs'` | Rutas que la instalación de una versión nunca toca (separadas por comas). |
| `ACTUALIZACIONES_VIGILAR_CADA_S` | `60` | Segundos entre comprobaciones de `scripts/actualizar.py vigilar`. |

**Certificar contecflow (`app/core/config_groups/certificacion_config.py`, PENDIENTE 54) — 17 variables**

| Nombre | Defecto | Significado |
|---|---|---|
| `PAM_ELEVACION_ACTIVA` | `True` | Elevación temporal de privilegios (JIT) disponible en la empresa. |
| `PAM_MINUTOS_POR_DEFECTO` | `60` | Minutos que dura una elevación si la petición no indica otros. |
| `PAM_MINUTOS_MAX` | `240` | Máximo de minutos de una elevación. |
| `PAM_SOLICITUD_CADUCA_HORAS` | `24` | Horas que espera una petición sin decidir antes de caducar. |
| `PAM_CAPACIDADES_ELEVABLES` | `''` | Capacidades que se pueden pedir (CSV del catálogo); vacío: todas las de empresa que la persona no tiene. |
| `PAM_MOTIVO_MIN_CARACTERES` | `10` | Longitud mínima del motivo de una elevación. |
| `CLASIFICACION_MAX_EXPORTACION` | `'confidencial'` | Nivel D6 más alto que sale en una exportación; por encima, las filas no se exportan. |
| `KMS_LOCAL_MASTER_KEY` | `''` | Clave maestra del proveedor KMS «local» (32 bytes en base64). Secreto: solo en .env. |
| `KMS_LOCAL_MASTER_KEY_PREVIOUS` | `''` | Claves maestras locales anteriores (CSV), para desenvolver tras rotarla. |
| `KMS_AZURE_ALGORITMO` | `'RSA-OAEP-256'` | Algoritmo de envoltura de Azure Key Vault. |
| `KMS_CACHE_SEGUNDOS` | `300` | Segundos que una clave de datos desenvuelta se guarda en memoria. |
| `CIFRADO_FICHEROS_LOCALES` | `True` | Cifrar con la clave de la empresa los ficheros del almacén local (si la empresa tiene clave). |
| `CIFRADO_INFORME_MAX_FICHEROS` | `500` | Ficheros que el informe de cifrado comprueba como muestra. |
| `CIFRADO_BD_EVIDENCIA` | `''` | Evidencia declarada del cifrado en reposo de la base de datos (p. ej. «RDS con KMS arn:...»). |
| `CIERRE_FACTURAS_CAMPOS_LIBRES` | `'status,paid_date,updated_at'` | Campos de una factura de periodo cerrado que sí se pueden cambiar (cobro). |
| `CIERRE_REAPERTURA_CADUCA_HORAS` | `72` | Horas que espera una petición de reapertura sin decidir antes de caducar. |
| `CMDB_ZONA_SL_OBJETIVO_POR_DEFECTO` | `2` | Nivel de seguridad objetivo (SL-T, 1-4) de cada requisito fundamental de una zona nueva. |

## 3. Ajustes en vivo (Configuración → Sistema → Config. dinámica)


La fuente es `RUNTIME_FLAG_GROUPS` en `app/services/settings_service/`: **39 grupos, 591 claves** (medido el 25-12-2026; PENDIENTE 171: +1 `INVOICE_PAYMENT_TERMS_DAYS`; PENDIENTE 157: +1 `ANALITICA_METRICAS_AL_MODELO` en `analitica`; antes 589; PENDIENTE 96: +1 `MARCA_LOGOTIPO_MAX_MB` en `ui_branding`; antes 588; PENDIENTE 97: +1 grupo `portal_idiomas` con 2 claves; antes 38 grupos y 586 claves; PENDIENTE 94: −1 `SD_PORTAL_ASSISTANT_MAX_TOKENS`, retirado; antes 587, medido el 13-12-2026; PENDIENTE 76, bloques 5-7: +1 grupo `portal_servicio` con 21 claves; PENDIENTE 76: +1 grupo `portal_valor` con 10 claves; las otras +18 desde el 09-12-2026 son de otros agentes (las 12 `FDE_SALUD_*` del grupo `health`, PENDIENTE 75, con su fila desde el 13-12-2026); antes 36 grupos y 538 claves, medido el 09-12-2026; PENDIENTE 54: +1 grupo `certificacion` con 10 claves; antes 35 grupos y 528 claves; PENDIENTE 51: +5 del grupo `portal_chat`; +2 de otros cambios del mismo día que ya tenían fila; antes 521; PENDIENTE 50: +15 del grupo `conocimiento`; antes 506; antes 504: las 2 de más ya tenían fila). «Defecto» es el valor por defecto del código en `Settings` (`app/core/config.py` más `config_groups/*`); un valor del `.env` lo sobrescribe. Ejemplo medido: el `.env` local define `ACCESS_TOKEN_EXPIRE_MINUTES=60`.

«Uso» es lo que encontró un grep de `app/`:
- **en vivo**: se lee en ejecución mediante `get_runtime_*`, de modo que un cambio en la interfaz surte efecto en 60 s.
- **estático**: solo se lee `settings.<KEY>`, de modo que un cambio en la interfaz **no tiene efecto**.
- **ninguno**: no hay ningún lector.

| Grupo | Clave | Tipo | Defecto | Significado | Uso |
|---|---|---|---|---|---|
| analitica | ANALITICA_SQL_LIBRE | bool | True | Motor analítico — SQL libre del modelo (siempre por la política) | en vivo, por empresa (`app/services/analitica/ajustes.py`) |
| analitica | ANALITICA_FILAS_MAX | int | 5000 | Motor analítico — filas máximas por consulta | en vivo, por empresa (`app/services/analitica/ajustes.py`) |
| analitica | ANALITICA_TIEMPO_MAX_MS | int | 15000 | Motor analítico — tiempo máximo por consulta (ms) | en vivo, por empresa (`app/services/analitica/ajustes.py`) |
| analitica | ANALITICA_COSTE_MAX | float | 5000000.0 | Motor analítico — coste máximo del planificador | en vivo, por empresa (`app/services/analitica/ajustes.py`) |
| analitica | ANALITICA_PREGUNTAS_POR_MINUTO | int | 20 | Motor analítico — preguntas por persona y minuto | en vivo, por empresa (`app/services/analitica/ajustes.py`) |
| analitica | ANALITICA_GASTO_DIARIO_USD | float | 0.0 | Motor analítico — tope diario de gasto en IA de las preguntas (USD; 0 = sin tope propio) | en vivo, por empresa (`app/services/analitica/pregunta/limites.py`) |
| analitica | ANALITICA_REINTENTOS | int | 2 | Motor analítico — intentos de corrección del plan o del SQL del modelo | en vivo, por empresa (`app/services/analitica/pregunta/flujo.py`) |
| analitica | ANALITICA_UMBRAL_CLARIDAD | int | 6 | Motor analítico — claridad por debajo de la que se pregunta antes (0 = nunca) | en vivo, por empresa (`app/services/analitica/pregunta/aclarar.py`) |
| analitica | ANALITICA_MEMORIA_TURNOS | int | 6 | Motor analítico — turnos anteriores que ve el modelo | en vivo, por empresa (`app/services/analitica/pregunta/conversaciones.py`) |
| analitica | ANALITICA_FILAS_A_LA_IA | int | 20 | Motor analítico — filas del resultado que ve el modelo para redactar (0 = ninguna) | en vivo, por empresa (`app/services/analitica/salida/narrativa.py`) |
| analitica | ANALITICA_TOKENS_MAX | int | 1500 | Motor analítico — tokens máximos de salida por llamada al modelo | en vivo, por empresa (`app/services/analitica/pregunta/ia.py`) |
| analitica | ANALITICA_METRICAS_AL_MODELO | int | 40 | Motor analítico — métricas certificadas que ve el modelo por pregunta; 0 = todas | en vivo, por empresa (`app/services/analitica/pregunta/contexto.py`) |
| analitica | ANALITICA_ALMACEN_ACTIVO | bool | True | Motor analítico — usar el almacén DuckDB de la empresa | en vivo, por empresa (`app/services/analitica/ajustes.py`) |
| analitica | ANALITICA_FRESCURA_RECIENTE_MIN | int | 60 | Motor analítico — antigüedad máxima del almacén para datos recientes (min) | en vivo, por empresa (`app/services/analitica/ajustes.py`) |
| analitica | ANALITICA_FRESCURA_HISTORICO_HORAS | int | 26 | Motor analítico — antigüedad máxima de la carga completa para histórico (h) | en vivo, por empresa (`app/services/analitica/ajustes.py`) |
| analitica | ANALITICA_UMBRAL_FILAS_ALMACEN | int | 200000 | Motor analítico — filas a partir de las que se va al almacén | en vivo, por empresa (`app/services/analitica/ajustes.py`) |
| analitica | ANALITICA_UMBRAL_DIAS_ALMACEN | int | 365 | Motor analítico — días de ventana a partir de los que se va al almacén | en vivo, por empresa (`app/services/analitica/ajustes.py`) |
| analitica | ANALITICA_CARGA_SOLAPE_DIAS | int | 7 | Motor analítico — días que relee cada carga incremental | en vivo, por empresa (`app/services/analitica/ajustes.py`) |
| analitica | ANALITICA_CARGA_COMPLETA_HORAS | int | 24 | Motor analítico — horas tras las que la carga es completa | en vivo, por empresa (`app/services/analitica/ajustes.py`) |
| sla | SLA_P1_RESPONSE_HOURS | float | 1.0 | P1 Crítica, horas de respuesta | en vivo (`sla_service`); además, valor por defecto de columna de las políticas de SLA al importar |
| sla | SLA_P1_RESOLUTION_HOURS | float | 4.0 | P1, horas de resolución | en vivo (igual) |
| sla | SLA_P2_RESPONSE_HOURS | float | 4.0 | P2 Alta, horas de respuesta | en vivo |
| sla | SLA_P2_RESOLUTION_HOURS | float | 8.0 | P2, horas de resolución | en vivo |
| sla | SLA_P3_RESPONSE_HOURS | float | 8.0 | P3 Media, horas de respuesta | en vivo |
| sla | SLA_P3_RESOLUTION_HOURS | float | 24.0 | P3, horas de resolución | en vivo |
| sla | SLA_P4_RESPONSE_HOURS | float | 24.0 | P4 Baja, horas de respuesta | en vivo |
| sla | SLA_P4_RESOLUTION_HOURS | float | 72.0 | P4, horas de resolución | en vivo |
| sla | SLA_BUSINESS_HOURS_ONLY | bool | true | Sin política de SLA: cuenta solo las horas laborables | en vivo |
| sla | SLA_BUSINESS_START_HOUR | int | 8 | Sin política: inicio de la jornada (0-23) | en vivo |
| sla | SLA_BUSINESS_END_HOUR | int | 18 | Sin política: fin de la jornada (1-24) | en vivo |
| sla | SLA_BUSINESS_DAYS | str | `1,2,3,4,5` | Sin política: días laborables ISO (1=lun … 7=dom) | en vivo |
| sla | SLA_PREDICTION_WARNING_PCT | float | 0.7 | «En riesgo» cuando se ha consumido esta fracción del SLA (0-1) | en vivo |
| sla | SLA_PREDICTION_HOURS_CRITICAL | int | 4 | Ventana de horas de la predicción, crítica | en vivo |
| sla | SLA_PREDICTION_HOURS_HIGH | int | 8 | Ventana de horas de la predicción, alta | en vivo |
| sla | SLA_PREDICTION_HOURS_MEDIUM | int | 24 | Ventana de horas de la predicción, media | en vivo |
| sla | SLA_PREDICTION_HOURS_LOW | int | 72 | Ventana de horas de la predicción, baja | en vivo |
| sla | SLA_PREDICTION_SEVERITY_CRITICAL_H | float | 1.0 | Umbral de severidad, crítica (h) | en vivo |
| sla | SLA_PREDICTION_SEVERITY_HIGH_H | float | 4.0 | Umbral de severidad, alta (h) | en vivo |
| sla | SLA_AT_RISK_WINDOW_HOURS | float | 2.0 | Wallboard y panel de SLA: un ticket abierto que vence dentro de estas horas está en riesgo (el panel de SLA cuenta una segunda banda hasta el doble) | en vivo |
| service_desk | SD_NOTIFY_REQUESTER_ON_CREATE | bool | true | Envía un correo al solicitante al crear un ticket | en vivo (`ticket_event_processor`) |
| service_desk | SD_NOTIFY_REQUESTER_ON_REPLY | bool | true | Envía un correo al solicitante en las respuestas públicas del agente | en vivo |
| service_desk | SD_NOTIFY_REQUESTER_ON_RESOLVE | bool | true | Envía un correo al solicitante al resolverse | en vivo |
| service_desk | SD_NOTIFY_AGENTS_BY_EMAIL | bool | true | Envía también correo a los agentes (las alertas en la aplicación siempre se generan) | en vivo |
| service_desk | SD_INBOUND_ADDRESS | str | `''` | Dirección de soporte; identifica la organización y es el Reply-To. Único entre empresas (409 `identificador_ya_reclamado`) y verificable (docs/seguridad/multitenant.md §6.1) | en vivo |
| service_desk | TWILIO_PHONE_NUMBERS | str | `''` | Números de Twilio de la empresa (E.164, CSV); una llamada o SMS entrante a uno de ellos le pertenece, y se rechaza una llamada a un número que ninguna empresa declara. Único entre empresas (409 `identificador_ya_reclamado`) y verificable (docs/seguridad/multitenant.md §6.1) | fila por organización (`sms_service.organizacion_del_numero_de_twilio`) |
| service_desk | SD_REOPEN_ON_REPLY | bool | true | Una respuesta entrante reabre un ticket resuelto | en vivo |
| service_desk | SD_INBOUND_REQUIRE_SENDER_AUTH | bool | true | Un correo entrante actúa como su remitente solo si pasan SPF/DKIM/DMARC (`Authentication-Results`) | en vivo (`inbound_mail.remitente_fiable`) |
| service_desk | SD_INBOUND_AUTHSERV_ID | str | `''` | authserv-id del servidor de correo cuyo `Authentication-Results` es de confianza (vacío: la cabecera superior) | en vivo |
| service_desk | SD_CHANNEL_TICKET_TYPE | str | `incident` | Tipo de ticket de los correos entrantes nuevos (incident, service_request, question) | en vivo |
| service_desk | SD_MAIL_MAX_PER_RUN | int | 50 | Correos entrantes leídos por ejecución | en vivo |
| service_desk | SD_MAIL_MAX_ATTACHMENT_MB | int | 15 | Tamaño máximo del adjunto entrante (MB) | en vivo |
| service_desk | SD_CAB_GROUP_ID | str | `''` | Cola (id de grupo) que actúa como CAB | en vivo |
| service_desk | SD_CAB_APPROVAL_RULE | str | `majority` | Regla del CAB: majority, all, any | en vivo |
| service_desk | SD_CHANGE_AUTO_APPROVE_MAX_RISK | int | 30 | Los cambios estándar hasta esta puntuación de riesgo se autoaprueban | en vivo |
| service_desk | SD_STANDARD_CHANGE_MAX_FAILURE_PCT | int | 20 | Modelo de cambio estándar suspendido por encima de esta tasa de fallos (%) | en vivo |
| service_desk | SD_STANDARD_CHANGE_MIN_CLOSURES | int | 5 | Cierres necesarios para que cuente la tasa de fallos de un modelo estándar | en vivo |
| service_desk | SD_STANDARD_CHANGE_REVIEW_DAYS | int | 365 | Días que un modelo estándar permanece aprobado antes de revisarse | en vivo |
| service_desk | CHANGE_CANARY_RAMP_PCT | str | `1,5,25,50,100` | Cambios — despliegue canary: % de usuarios por fase (CSV, creciente, termina en 100; 2-10 fases, 1-100) | en vivo (`/org-defaults` → `propuestas` → ChangeRolloutPanel; `valores_de_negocio`, 19-11-2026) |
| service_desk | CHANGE_CANARY_FIRST_MINUTES | int | 30 | Cambios — despliegue canary: minutos de la primera fase (5-1440) | en vivo (`/org-defaults` → ChangeRolloutPanel) |
| service_desk | CHANGE_CANARY_STEP_MINUTES | int | 45 | Cambios — despliegue canary: minutos de cada fase intermedia (5-1440) | en vivo (`/org-defaults` → ChangeRolloutPanel) |
| service_desk | CHANGE_CANARY_LAST_MINUTES | int | 60 | Cambios — despliegue canary: minutos de la última fase (5-1440) | en vivo (`/org-defaults` → ChangeRolloutPanel) |
| service_desk | SD_EVENT_SEVERITY_MAP | str (JSON) | `{"critical":"p1_critical","high":"p2_high","error":"p2_high","warning":"p3_medium","info":"p4_low"}` | Severidad de la alerta de monitorización → prioridad del ticket | en vivo |
| service_desk | SD_EVENT_AUTO_RESOLVE | bool | true | Resuelve el incidente cuando la alerta se recupera, si nadie lo ha tocado | en vivo |
| service_desk | SD_ONCALL_PRIORITIES | str | `p1_critical,p2_high` | Prioridades que avisan al agente de guardia | en vivo |
| service_desk | SD_ONCALL_SMS | bool | true | Avisa también por SMS (necesita las variables de entorno `TWILIO_*`) | en vivo |
| service_desk | SD_KB_REQUIRE_REVIEW | bool | false | Los artículos de la KB necesitan un revisor antes de publicarse | en vivo |
| service_desk | SD_KB_REVIEWER_GROUP_ID | str | `''` | Cola de revisores (vacío: administradores) | en vivo |
| service_desk | SD_KB_RAG_MIN_SCORE_VECTOR | float | 0.35 | Coseno mínimo para citar un artículo | en vivo |
| service_desk | SD_KB_RAG_MIN_SCORE_WORDS | float | 0.5 | Sin modelo de frases: proporción de palabras para citar un artículo | en vivo |
| service_desk | SD_KB_RAG_MAX_SOURCES | int | 3 | Artículos entregados a la IA y citados por respuesta | en vivo |
| service_desk | SD_KB_CORRECTION_MATCH | float | 0.8 | Similitud para que se aplique una corrección de un experto | en vivo |
| service_desk | SD_KB_STALE_DAYS | int | 180 | Días sin tocar antes de marcar un artículo (0: desactivado) | en vivo |
| service_desk | SD_KB_CONTRADICTION_SIMILARITY | float | 0.75 | Similitud para que dos artículos se comparen con IA | en vivo |
| service_desk | SD_KB_CONTRADICTION_MAX_PAIRS | int | 10 | Pares comparados con IA en cada ejecución diaria (0: desactivado) | en vivo |
| service_desk | SD_TIME_TO_TIMESHEET | bool | true | Las horas de los tickets con proyecto van a la hoja de horas del agente | en vivo |
| service_desk | SD_ASSET_REFRESH_DAYS | int | 7 | Días antes del vencimiento de un activo que abren un ticket de renovación (0 = desactivado) | en vivo |
| service_desk | KEDB_DEFAULT_REVIEW_DAYS | int | 90 | Errores conocidos: días hasta la revisión al publicar o revisar uno, si la petición no indica ninguno (7-365) | en vivo (empresa) |
| service_desk | SD_EVENT_MAX_ATTEMPTS | int | 5 | Entrega de eventos, máximo de intentos | en vivo (solo global) |
| service_desk | SD_EVENT_KEEP_DAYS | int | 30 | Entrega de eventos, días que un evento entregado sigue en la bandeja | en vivo (solo global) |
| service_desk | SD_EVENT_BATCH_SIZE | int | 200 | Entrega de eventos, eventos por ejecución | en vivo (solo global) |
| health | HEALTH_NPS_LOOKBACK_DAYS | int | 90 | Salud del cliente: retrospectiva de NPS y de hitos de entrega (días) | en vivo |
| health | HEALTH_TICKET_LOOKBACK_DAYS | int | 30 | Salud del cliente: retrospectiva de tickets (días) | en vivo |
| health | HEALTH_DEFAULT_NO_DATA | float | 70.0 | Puntuación cuando NINGÚN componente tiene datos (0-100); un componente sin datos no puntúa y su peso se reparte | en vivo |
| health | FDE_SALUD_PESO_USO | float | 0.1 | Salud de la cuenta FDE: peso del componente «uso del producto por el cliente» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. | en vivo |
| health | FDE_SALUD_PESO_INCIDENCIAS | float | 0.15 | Salud de la cuenta FDE: peso del componente «incidencias abiertas» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. | en vivo |
| health | FDE_SALUD_PESO_SLA | float | 0.15 | Salud de la cuenta FDE: peso del componente «cumplimiento de SLA» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. | en vivo |
| health | FDE_SALUD_PESO_NPS | float | 0.15 | Salud de la cuenta FDE: peso del componente «NPS del cliente» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. | en vivo |
| health | FDE_SALUD_PESO_UAT | float | 0.1 | Salud de la cuenta FDE: peso del componente «aceptación (UAT)» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. | en vivo |
| health | FDE_SALUD_PESO_VALOR | float | 0.15 | Salud de la cuenta FDE: peso del componente «valor entregado» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. | en vivo |
| health | FDE_SALUD_PESO_HITOS | float | 0.1 | Salud de la cuenta FDE: peso del componente «hitos cumplidos» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. | en vivo |
| health | FDE_SALUD_PESO_RIESGOS | float | 0.1 | Salud de la cuenta FDE: peso del componente «riesgos abiertos» (se normaliza; sin datos reparte su peso). docs/FDE.md §3. | en vivo |
| health | FDE_SALUD_PENALIZACION_INCIDENCIA | str | 25,10,4,1 | Salud de la cuenta FDE: puntos que resta cada incidencia abierta según prioridad P1,P2,P3,P4. | en vivo |
| health | FDE_SALUD_PENALIZACION_RIESGO | float | 10.0 | Salud de la cuenta FDE: puntos que resta cada riesgo abierto. | en vivo |
| health | FDE_SALUD_VERDE_DESDE | float | 70.0 | Salud de la cuenta FDE: verde desde esta puntuación (0-100). | en vivo |
| health | FDE_SALUD_ROJO_POR_DEBAJO | float | 45.0 | Salud de la cuenta FDE: rojo por debajo de esta puntuación; al pasar a rojo, alerta `fde_account_red`. | en vivo |
| health | HEALTH_PORTAL_BASE_SCORE | float | 30.0 | Puntuación base del componente de portal | en vivo |
| health | HEALTH_PORTAL_SCORE_PER_SESSION | float | 7.0 | Puntuación añadida por cada sesión del portal | en vivo |
| health | HEALTH_WEIGHT_NPS | float | 0.4 | Peso, NPS | en vivo |
| health | HEALTH_WEIGHT_DELIVERY | float | 0.2 | Peso, entrega | en vivo |
| health | HEALTH_WEIGHT_BUDGET | float | 0.15 | Peso, presupuesto | en vivo |
| health | HEALTH_WEIGHT_TICKETS | float | 0.15 | Peso, tickets | en vivo |
| health | HEALTH_WEIGHT_PORTAL | float | 0.1 | Peso, portal | en vivo |
| health | HEALTH_THRESHOLD_EXCELLENT | float | 80.0 | Umbral de banda, Excelente | en vivo |
| health | HEALTH_THRESHOLD_GOOD | float | 60.0 | Umbral de banda, Buena | en vivo |
| health | HEALTH_THRESHOLD_AT_RISK | float | 40.0 | Umbral de banda, En riesgo | en vivo |
| health | PROJECT_HEALTH_WEIGHT_SCHEDULE | float | 0.3 | Salud del proyecto: peso del calendario | en vivo |
| health | PROJECT_HEALTH_WEIGHT_BUDGET | float | 0.25 | Salud del proyecto: peso del presupuesto | en vivo |
| health | PROJECT_HEALTH_WEIGHT_QUALITY | float | 0.2 | Salud del proyecto: peso de la calidad | en vivo |
| health | PROJECT_HEALTH_WEIGHT_VELOCITY | float | 0.15 | Salud del proyecto: peso de la velocidad | en vivo |
| health | PROJECT_HEALTH_WEIGHT_CLIENT | float | 0.1 | Salud del proyecto: peso del cliente | en vivo |
| health | PROJECT_HEALTH_TRAFFIC_GREEN | float | 70.0 | Verde cuando la puntuación ≥ | en vivo |
| health | PROJECT_HEALTH_TRAFFIC_YELLOW | float | 45.0 | Amarillo cuando la puntuación ≥ | en vivo |
| health | PROJECT_HEALTH_BUDGET_RATIO_GOOD | float | 0.8 | Ratio de presupuesto «bueno» cuando ≤ | en vivo |
| health | PROJECT_HEALTH_BUDGET_RATIO_OK | float | 1.0 | Ratio de presupuesto «correcto» cuando ≤ | en vivo |
| health | PROJECT_HEALTH_BUDGET_RATIO_WARN | float | 1.2 | Ratio de presupuesto «aviso» cuando ≤ | en vivo |
| health | EVM_INDEX_GREEN_MIN | float | 0.9 | EVM — CPI/SPI en verde desde (TCPI: su inverso) | en vivo (`project_service`) |
| health | EVM_INDEX_RED_BELOW | float | 0.85 | EVM — CPI/SPI en rojo por debajo de (TCPI: su inverso) | en vivo (`project_service`) |
| proyectos | PLANNING_WORKDAYS | str | `1,2,3,4,5` | Planificador — días laborables de la empresa (ISO, CSV); los festivos vienen de Configuración › Festivos | en vivo (`planificador.calendario`) |
| proyectos | PLANNING_SCHEDULE_HORIZON_DAYS | int | 400 | Planificador — días hacia delante calculados con el horario efectivo de cada persona | en vivo (`planificador.calendario`) |
| proyectos | PLANNING_CRITICAL_FLOAT_DAYS | float | 0.0 | Planificador — una tarea es crítica con una holgura total de hasta (días laborables) | en vivo (`planificador.servicio`) |
| proyectos | PLANNING_NEAR_CRITICAL_FLOAT_DAYS | float | 3.0 | Planificador — casi crítica con una holgura total de hasta (días laborables) | en vivo (`planificador.servicio`) |
| proyectos | PLANNING_AUTO_RECALCULATE | bool | true | Planificador — recalcula la ruta crítica cuando cambian fechas, dependencias o estimaciones | en vivo (`planificador.servicio`) |
| proyectos | LEVELING_OVERALLOCATION_PCT | float | 100.0 | Nivelación — sobreasignado por encima de este % de la jornada de la persona | en vivo (`planificador.nivelacion`, `planificador.carga`) |
| proyectos | LEVELING_HORIZON_DAYS | int | 120 | Nivelación — días hacia delante que mira | en vivo (`planificador.nivelacion`) |
| proyectos | RESOURCE_UNDERUSE_PCT | float | 50.0 | Recursos — infrautilizado por debajo de este % de la capacidad | en vivo (`planificador.carga`) |
| proyectos | RESOURCE_AVAILABILITY_WEEKS | int | 8 | Recursos — semanas que se muestran en la disponibilidad y las alertas | en vivo (`planificador.carga`, `cartera_service`) |
| proyectos | EVM_SNAPSHOTS_ENABLED | bool | true | Valor ganado — guarda un punto diario de curva S por proyecto activo | en vivo (`evm_service`, worker) |
| proyectos | EVM_CURVE_MAX_POINTS | int | 365 | Valor ganado — puntos de curva S devueltos (los más recientes) | en vivo (`evm_service`) |
| proyectos | EXTERNOS_UMBRAL_CONSUMO_PCT | float | 80 | Personal externo — avisa cuando una asignación consume este % de las horas contratadas o del importe del pedido | en vivo (`externos.horas`) |
| proyectos | EXTERNOS_AVISO_CADUCIDAD_DIAS | int | 14 | Personal externo — días de antelación para avisar de que caduca su acceso | en vivo (`externos.ciclo`) |
| proyectos | PORTFOLIO_MIN_SCORE_TO_ADVANCE | float | 50.0 | Cartera — puntuación mínima de la propuesta (0-100) para pasar una puerta (gate) | en vivo (`cartera_service`) |
| proyectos | PROVEEDORES_TOLERANCIA_CONCILIACION_PCT | float | 2.0 | Proveedores — diferencia aceptada (%) entre la factura del proveedor y la previsión del periodo | en vivo (`proveedores.facturacion`) |
| proyectos | PROVEEDORES_AVISO_DOCUMENTO_DIAS | int | 30 | Proveedores — días de antelación para avisar de que caduca un documento o certificación | en vivo (`proveedores.grc`) |
| proyectos | PROVEEDORES_REVISION_RIESGO_MESES | int | 12 | Proveedores — meses hasta la siguiente revisión de riesgo (la mitad si el riesgo es alto o crítico) | en vivo (`proveedores.grc`) |
| semaforos | UMBRAL_PRESUPUESTO_AVISO_PCT | float | 70.0 | Presupuesto consumido — aviso por encima de este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_PRESUPUESTO_CRITICO_PCT | float | 90.0 | Presupuesto consumido — crítico por encima de este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_CARGA_AVISO_PCT | float | 85.0 | Carga de recursos — alta por encima de este % de la capacidad | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_CARGA_CRITICO_PCT | float | 100.0 | Carga de recursos — sobrecargado por encima de este % de la capacidad | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_SOBRECARGA_HORAS_SEMANA | float | 42.0 | Burnout — una semana con más horas que esta cuenta como sobrecargada | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_SLA_AVISO_PCT | float | 90.0 | Cumplimiento de SLA — aviso por debajo de este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_SLA_CRITICO_PCT | float | 75.0 | Cumplimiento de SLA — crítico por debajo de este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_OKR_AVISO_PCT | float | 60.0 | Progreso de OKR — aviso por debajo de este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_OKR_CRITICO_PCT | float | 30.0 | Progreso de OKR — crítico por debajo de este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_NPS_AVISO | float | 50.0 | NPS — aviso por debajo de este valor (-100..100) | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_NPS_CRITICO | float | 0.0 | NPS — crítico por debajo de este valor (-100..100) | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_MARGEN_AVISO_PCT | float | 50.0 | Margen — aviso por debajo de este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_MARGEN_CRITICO_PCT | float | 30.0 | Margen — crítico por debajo de este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_SPRINT_COMPLETITUD_AVISO_PCT | float | 80.0 | Finalización del sprint — aviso por debajo de este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_SPRINT_COMPLETITUD_CRITICO_PCT | float | 50.0 | Finalización del sprint — crítico por debajo de este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_SPRINT_VELOCIDAD_AVISO_PCT | float | 85.0 | Ratio de velocidad del sprint — aviso por debajo de este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_SPRINT_VELOCIDAD_CRITICO_PCT | float | 50.0 | Ratio de velocidad del sprint — crítico por debajo de este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_APROBACION_RIESGO_SLA_AVISO_PCT | float | 50.0 | Aprobaciones — aviso de riesgo de SLA del paso desde este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_APROBACION_RIESGO_SLA_CRITICO_PCT | float | 80.0 | Aprobaciones — riesgo de SLA del paso crítico desde este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_APROBACION_RECHAZO_AVISO_PCT | float | 10.0 | Aprobaciones — aviso de tasa de rechazo desde este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_APROBACION_RECHAZO_CRITICO_PCT | float | 25.0 | Aprobaciones — tasa de rechazo crítica desde este % | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_APROBACION_PENDIENTES_CRITICO | float | 3.0 | Aprobaciones — un paso con tantas solicitudes pendientes es crítico | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_APROBACION_DECISION_HORAS | float | 24.0 | Aprobaciones — un paso que tarda en decidir estas horas o más es lento | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_VENCIMIENTO_HORIZONTE_DIAS | int | 90 | Vencimientos (contratos, licencias) — muestra lo que vence dentro de estos días | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_VENCIMIENTO_AVISO_DIAS | int | 30 | Vencimientos — aviso cuando quedan estos días o menos | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_VENCIMIENTO_CRITICO_DIAS | int | 14 | Vencimientos — crítico cuando quedan estos días o menos | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_HITOS_HORIZONTE_DIAS | int | 60 | Portal de clientes — próximos hitos dentro de estos días | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semaforos | UMBRAL_HITOS_INMINENTE_DIAS | int | 7 | Portal de clientes — un hito a menos de estos días es inminente | en vivo (`app/core/umbrales.py`, `useUmbrales()`) |
| semantic | SEM_THRESHOLD_EXPERT_CACHE | float | 0.92 | Clasificador semántico: umbral de acierto de la caché de expertos | en vivo |
| semantic | SEM_THRESHOLD_CRITICAL | float | 0.9 | Banda de similitud, crítica | en vivo (clave construida como `SEM_THRESHOLD_{x}`) |
| semantic | SEM_THRESHOLD_HIGH | float | 0.72 | Banda de similitud, alta | en vivo |
| semantic | SEM_THRESHOLD_MEDIUM | float | 0.58 | Banda de similitud, media | en vivo |
| semantic | SEM_THRESHOLD_LOW | float | 0.45 | Banda de similitud, baja | en vivo |
| semantic | SEM_WEIGHT_PROFILE | float | 0.4 | Asignación: peso de la coincidencia de perfil | en vivo (solo global) |
| semantic | SEM_WEIGHT_HISTORY | float | 0.6 | Asignación: peso de la coincidencia de historial | en vivo (solo global) |
| semantic | SEM_TOP_K_HISTORY | int | 3 | Asignación: los K elementos principales del historial | en vivo (solo global) |
| semantic | SEM_MULTI_ROLE_FACTOR | float | 0.7 | Asignación: factor multirrol | en vivo (solo global) |
| password_policy | MIN_PASSWORD_LENGTH | int | 8 | Longitud mínima de contraseña | en vivo (`core/security.py`) |
| password_policy | PASSWORD_REQUIRE_UPPERCASE | bool | true | Exigir mayúsculas | en vivo |
| password_policy | PASSWORD_REQUIRE_LOWERCASE | bool | true | Exigir minúsculas | en vivo |
| password_policy | PASSWORD_REQUIRE_DIGIT | bool | true | Exigir un dígito | en vivo |
| password_policy | PASSWORD_REQUIRE_SPECIAL | bool | true | Exigir un carácter especial | en vivo |
| password_policy | LOGIN_MAX_ATTEMPTS | int | 5 | Inicios de sesión fallidos antes del bloqueo | en vivo, por empresa desde el 23-11-2026 (`auth_service/estado_efimero._politica_de_bloqueo(org_id)`, caché propia de 60 s; el cubo usuario|IP antes de conocer al usuario usa la fila global) |
| password_policy | LOGIN_ATTEMPT_WINDOW_SECONDS | int | 900 | Ventana de recuento (s) | en vivo, por empresa (igual) |
| password_policy | LOGIN_LOCKOUT_SECONDS | int | 900 | Duración del bloqueo (s) | en vivo, por empresa (igual) |
| password_policy | PASSWORD_MAX_LENGTH | int | 128 | Longitud máxima | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| password_policy | PASSWORD_BLOCK_COMMON | bool | true | Rechazar contraseñas comunes (lista local) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| password_policy | PASSWORD_BLOCK_PERSONAL | bool | true | Rechazar contraseñas que contengan el nombre de usuario, el correo o el nombre | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| password_policy | PASSWORD_HISTORY_COUNT | int | 5 | Las últimas N contraseñas no se pueden reutilizar (0 = desactivado) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| password_policy | PASSWORD_MIN_AGE_HOURS | int | 0 | Horas mínimas entre cambios (0 = desactivado) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| password_policy | PASSWORD_EXPIRY_DAYS | int | 0 | Caducidad de la contraseña (días, 0 = nunca) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| password_policy | PASSWORD_EXPIRY_WARNING_DAYS | int | 14 | Aviso antes de la caducidad (días) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| password_policy | TEMP_PASSWORD_EXPIRY_HOURS | int | 72 | Validez de la contraseña temporal (horas) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| password_policy | LOGIN_LOCKOUT_NOTIFY_USER | bool | true | Avisar al usuario cuando se le bloquea | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | MFA_REQUIRED_ROLES | str | `admin` | MFA obligatorio para estos roles base (CSV) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | MFA_REQUIRED_FOR_SENSITIVE | bool | true | MFA obligatorio para capacidades sensibles | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | MFA_ALLOWED_METHODS | str | `totp,webauthn` | Segundos factores permitidos (CSV: totp, webauthn) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | MFA_GRACE_DAYS | int | 7 | Periodo de gracia de MFA (días) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | MFA_REMEMBER_DEVICE_DAYS | int | 0 | Recordar el dispositivo para MFA (días, 0 = desactivado) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | SESSION_MAX_HOURS | int | 0 | Máximo absoluto de la sesión (horas, 0 = sin tope) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | SESSION_MAX_CONCURRENT | int | 0 | Sesiones simultáneas por usuario (0 = ilimitadas) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | ACCESS_IP_ALLOWLIST | str | (empty) | IP/CIDR permitidas (CSV, vacío = cualquiera) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | ACCESS_HOURS | str | (empty) | Franja horaria permitida HH:MM-HH:MM (vacío = cualquiera) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | ACCESS_DAYS | str | `1,2,3,4,5,6,7` | Días de la semana ISO permitidos (CSV) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | ACCESS_HOURS_EXEMPT_ROLES | str | `admin` | Roles exentos de la franja horaria (CSV) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | ACCESS_BLOCKED_COUNTRIES | str | (empty) | Países bloqueados ISO-3166 alfa-2 (CSV) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | ACCOUNT_INACTIVE_DISABLE_DAYS | int | 0 | Desactivar las cuentas sin inicio de sesión durante N días (0 = desactivado) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | SECURITY_SOD_TWO_ADMINS | bool | false | Los cambios de seguridad necesitan un segundo administrador | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | SECURITY_ALERT_FAILED_LOGINS | int | 20 | Alertar tras N inicios de sesión fallidos en 15 min (0 = desactivado) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | SECURITY_ALERT_NEW_IP | bool | true | Alertar ante un inicio de sesión desde una IP nueva | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| account_security | ACCESS_REVIEW_INTERVAL_DAYS | int | 90 | Revisión de accesos obligatoria cada N días (0 = desactivado) | en vivo, por empresa (`seguridad_de_cuentas/politica.leer`); solo la escribe `PUT /security/policy` |
| locale | DEFAULT_TIMEZONE | str | `Europe/Madrid` | Zona horaria por defecto | en vivo (`/org-defaults`, SLA, SD); también muchas lecturas estáticas |
| locale | DEFAULT_LANGUAGE | str | `en` | Idioma por defecto (de la empresa: eslabón 3 de la cadena del idioma) | en vivo (`/org-defaults`, correo de SD); estático en el resto |
| locale | DEFAULT_CURRENCY | str | `EUR` | Moneda por defecto | en vivo en `/org-defaults` más 1 punto; `settings.DEFAULT_CURRENCY` estático en ~44 ficheros |
| locale | DEFAULT_COUNTRY | str | `ES` | País por defecto de clientes y proveedores nuevos (ISO 3166-1 alfa-2) | en vivo; se aplica al insertar mediante `por_empresa.rellenar_altas_por_empresa` (19-11-2026) |
| locale | SUPPORTED_CURRENCIES | str | `EUR,USD,GBP,PLN,CHF,SEK,DKK,NOK,JPY,CAD,AUD,MXN,BRL` | Monedas ofrecidas en las pantallas (CSV de códigos ISO 4217) | en vivo (`/org-defaults` → todos los selectores de moneda; lista de tipos de cambio) |
| locale | CURRENCY_SYMBOLS | str | `EUR:€,USD:$,GBP:£` | Símbolos de moneda en los documentos (CÓDIGO:símbolo, CSV); una moneda sin símbolo muestra su código | en vivo (PDF de factura) |
| locale | DEFAULT_TAX_RATE | float | 21.0 | Tipo impositivo por defecto (%) | en vivo **solo** en `/org-defaults`; los valores por defecto de columna de facturas/reservas usan el valor cargado al arrancar el proceso |
| locale | TAX_NAME | str | '' | Nombre del impuesto en las facturas; vacío = el habitual del idioma de la factura | en vivo en `invoice_pdf.nombre_del_impuesto` |
| locale | INVOICE_PAYMENT_TERMS_DAYS | int | 30 | Plazo de pago (días) de las facturas de cuota que se crean solas | en vivo en `trabajos_de_fondo.generar_facturas_de_retainer` |
| locale | INVOICE_ISSUER_NAME | str | '' | Emisor de la factura — razón social impresa en las facturas | en vivo en `invoice_pdf.datos_del_emisor` |
| locale | INVOICE_ISSUER_TAX_ID | str | '' | Emisor de la factura — identificación fiscal (NIF/VAT) impresa en las facturas | en vivo en `invoice_pdf.datos_del_emisor` |
| locale | INVOICE_ISSUER_ADDRESS | str | '' | Emisor de la factura — domicilio social impreso en las facturas | en vivo en `invoice_pdf.datos_del_emisor` |
| locale | INVOICE_ISSUER_IBAN | str | '' | Emisor de la factura — IBAN de pago impreso en las facturas | en vivo en `invoice_pdf.datos_del_emisor` |
| locale | COMPANY_SECTOR | str | '' | Sector de la empresa para las narrativas de IA | en vivo en `bi_storytelling` |
| locale | DEFAULT_WORKING_HOURS_PER_DAY | float | 8.0 | Horas de trabajo al día | en vivo (`/org-defaults`, operaciones de tickets de SD); estático en el resto |
| locale | DEFAULT_WEEKLY_CAPACITY_HOURS | float | 40.0 | Capacidad semanal (h) | en vivo solo en `/org-defaults`; estático en ~25 ficheros (p. ej. `alert_service`) |
| locale | DEFAULT_PRODUCTIVE_HOURS_YEAR | float | 1700.0 | Coste de personal: horas productivas al año cuando el perfil de coste y el preset del país no dicen nada | en vivo (empresa; `cost_service.costes_por_defecto`) |
| locale | DEFAULT_EMPLOYER_COST_PCT | float | 0.32 | Coste de personal: coste de empresa sobre el salario bruto (0,32 = 32 %) cuando el perfil y el preset del país no dicen nada | en vivo (empresa; `cost_service.costes_por_defecto`) |
| locale | DEFAULT_WORKDAY_START | str | `09:00` | Inicio de la jornada de la empresa (HH:MM) para personas sin turno ni horario laboral | en vivo (`horario.efectivo`) |
| locale | ABSENCE_BALANCE_CARRY_PERIODS | int | 2 | Ausencias — periodos de saldo anteriores que se miran para arrastrar los sobrantes | en vivo (`ausencias.saldos`) |
| locale | HOUR_BANK_RECALC_DAYS | int | 35 | Ausencias — días hacia atrás que el pase diario recalcula la bolsa de horas | en vivo (`ausencias.bolsa`) |
| locale | DEFAULT_VACATION_DAYS_PER_YEAR | int | 23 | Días de vacaciones al año | en vivo solo en `/org-defaults`; los valores por defecto de columna de políticas/saldos son estáticos |
| locale | VACATION_MAX_DAYS_ENTITLED | int | 60 | Vacaciones — máximo de días asignados a una persona en un año (1-366, ≥ `DEFAULT_VACATION_DAYS_PER_YEAR`) | en vivo (empresa de la persona: `PATCH /advanced-config/vacation-balances` rechaza por encima de él; Configuración › Vacaciones, 19-11-2026) |
| locale | DEFAULT_IMPUTATION_LOCKOUT_DAYS | int | 14 | Días antes de que se bloqueen las imputaciones de horas | en vivo (`imputation_service/_comun._dias_de_bloqueo`, por empresa) |
| locale | DEFAULT_PROJECT_TYPE | str | `consulting` | Tipo de proyecto por defecto | en vivo |
| locale | DEFAULT_BILLING_TYPE | str | `time_material` | Tipo de facturación por defecto | en vivo |
| tokens | ACCESS_TOKEN_EXPIRE_MINUTES | int | 15 | TTL del access token (min) | en vivo. TTL efectivo = `min(EXPIRE, MAX)` |
| tokens | ACCESS_TOKEN_MAX_MINUTES | int | 30 | Tope superior del TTL del access token | en vivo |
| tokens | REFRESH_TOKEN_EXPIRE_DAYS | int | 30 | TTL del refresh token (días) | en vivo |
| key_rotation | KEY_ROTATION_ENABLED | bool | true | Rotación automática de claves JWT y de integración | en vivo (solo global) |
| key_rotation | JWT_KEY_ROTATION_DAYS | int | 30 | Periodo de rotación de la clave de firma JWT | en vivo (solo global) |
| key_rotation | JWT_KEY_RETENTION_COUNT | int | 3 | Claves JWT antiguas conservadas para verificar | en vivo (solo global) |
| key_rotation | INTEGRATION_SECRET_ROTATION_DAYS | int | 60 | Periodo de rotación de los secretos de integración | en vivo (solo global) |
| ai | CONTECFLOW_AI_MODEL | str | `''` | Modelo LLM por defecto (vacío: el predeterminado del catálogo para el proveedor) | en vivo (`ai_client`, `ai_modules`) |
| ai | SEMANTIC_EMBEDDINGS_BACKEND | str | `tfidf` | Backend de embeddings | en vivo (solo global) |
| ai | OPENAI_STT_MODEL | str | `gpt-4o-mini-transcribe` | Modelo de voz a texto de OpenAI | en vivo |
| ai | AI_COST_ALERT_USD_PER_DAY | float | 10.0 | Alerta de coste diario de IA (USD) | en vivo (solo global) |
| ai | STT_PROVIDER | str | `''` | Proveedor de STT principal (ia, whisper_local, openai, azure, google; vacío = el primero disponible) | en vivo (mediante `stt/__init__._setting`) |
| ai | STT_PROVEEDOR_ID | str | `''` | Proveedor del centro de IA para voz a texto | en vivo (`stt/hub_stt.py`) |
| ai | STT_MODELO | str | `''` | Modelo de voz a texto de ese proveedor | en vivo (`stt/hub_stt.py`) |
| ai | STT_FALLBACK_PROVIDERS | str | `''` | CSV de proveedores de STT alternativos | en vivo (mismo auxiliar) |
| ai | AZURE_SPEECH_REGION | str | `westeurope` | Región de Azure Speech | en vivo |
| ai | AZURE_STT_LANGUAGE | str | `` (vacío) | Idioma de STT de Azure — vacío = idioma del usuario/empresa; rellenar solo para fijar variante (es-MX) | en vivo |
| ai | GOOGLE_STT_LANGUAGE | str | `` (vacío) | Idioma de STT de Google — vacío = idioma del usuario/empresa | en vivo |
| feature_flags | M365_CALENDAR_SYNC_ENABLED | bool | false | «Sincronización del calendario M365» | **solo informativo**: lo lee únicamente `GET /m365/status`; ningún endpoint depende de él |
| feature_flags | M365_TEAMS_NOTIFICATIONS_ENABLED | bool | false | «Notificaciones de Teams de M365» | **solo informativo** (igual) |
| feature_flags | EXCHANGE_RATES_AUTO_UPDATE | bool | false | «Actualizar automáticamente los tipos de cambio» | en vivo, ajuste de plataforma (fila global): el trabajo beat `actualizar-tipos-de-cambio` (16:30) descarga los tipos del BCE solo cuando está activado (activado en la demo; recomendado) |
| feature_flags | EXCHANGE_RATES_STALE_DAYS | int | 5 | Tipos de cambio — avisar cuando los últimos tipos tengan más de N días | en vivo (`exchange_rate_service.estado`; Configuración → Divisas y presupuestos) |
| feature_flags | EXCHANGE_RATES_HISTORY_FROM | str | (empty) | Tipos de cambio — primer día que se carga del histórico del BCE (AAAA-MM-DD; vacío: desde 1999) | en vivo («Cargar histórico») |
| storage | S3_URL_EXPIRATION_HOURS | int | 24 | TTL de las URL prefirmadas (h) | en vivo (`s3_service`, ficheros de colaboración) |
| storage | DOCUMENT_CHECKOUT_HOURS | int | 24 | Check-out de documentos — la reserva caduca por sí sola tras (h) | en vivo |
| storage | DOCUMENTOS_PAPELERA_DIAS | int | 30 | Gestor documental — días en la papelera antes de la purga (respeta el bloqueo legal) | en vivo |
| storage | DOCUMENTOS_CLASIFICACION_POR_DEFECTO | str | interno | Gestor documental — clasificación por defecto (D6) | en vivo |
| storage | CONOCIMIENTO_MAX_CLASIF_EXTERNA | str | interno | Gestor documental — tope de clasificación para la IA externa (D6) | en vivo |
| storage | DOCUMENTOS_MARCA_DESDE | str | confidencial | Gestor documental — marca de agua desde esta clasificación (F4) | en vivo, por empresa (`app/services/documentos/marca_de_agua.py`) |
| storage | DOCUMENTOS_MARCA_SIN_CONVERSOR | str | entregar | Gestor documental F5 — sin marca posible: entregar o bloquear | en vivo, por empresa (`marca_de_agua.py`) |
| storage | DOCUMENTOS_CONVERSOR_OFIMATICA | str | soffice | Gestor documental F5 — binario de LibreOffice | en vivo, por empresa (`marca_de_agua.py`) |
| conocimiento | CONOCIMIENTO_VECTORES_PROVEEDOR | str | local | Índice de documentos — vectores: `local` (modelo de frases) o `ia` (endpoint de vectores del proveedor) (D5) | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_VECTORES_PROVEEDOR_ID | str | (vacío) | Índice de documentos — proveedor de IA para vectores (vacío: el de la empresa) | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_VECTORES_MODELO | str | (vacío) | Índice de documentos — modelo de vectores del proveedor (p. ej. `text-embedding-3-small`) | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_PROVEEDORES_LOCALES | str | ollama | Índice de documentos — tipos de proveedor que cuentan como locales (CSV); lo confidencial solo va a estos (D6) | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_INDEXAR_AL_SUBIR | bool | true | Índice de documentos — indexar cada versión al subirla (si no, solo la tarea periódica) | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_FRAGMENTO_CARACTERES | int | 1200 | Índice de documentos — caracteres por fragmento | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_FRAGMENTO_SOLAPE | int | 150 | Índice de documentos — solape entre fragmentos | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_FRAGMENTOS_MAX | int | 3000 | Índice de documentos — fragmentos máximos por documento | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_PAGINAS_MAX | int | 500 | Índice de documentos — páginas de PDF leídas como máximo | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_OCR_PAGINAS_MAX | int | 50 | Índice de documentos — páginas escaneadas por OCR como máximo (0: sin OCR) | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_FICHERO_MB_MAX | int | 50 | Índice de documentos — no se indexan ficheros más grandes (MB) | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_REINTENTOS_MAX | int | 5 | Índice de documentos — intentos antes de «fallido» | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_LOTE_REINDEXADO | int | 200 | Índice de documentos — documentos por pasada de `conocimiento-reintentar` | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_TOP_K | int | 8 | Preguntas a documentos — fragmentos usados para responder | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_CANDIDATOS_MAX | int | 2000 | Búsqueda — candidatos puntuados en Python sin texto completo ni pgvector | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_RRF_K | int | 60 | Búsqueda — constante de la fusión por rango (texto y vectores) | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_UMBRAL_SIMILITUD | float | 0.35 | Preguntas — similitud mínima de un acierto solo por vector; por debajo, abstención | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_EXTRACTO_CARACTERES | int | 400 | Búsqueda — caracteres del extracto de cada cita | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_PREGUNTAS_POR_MINUTO | int | 10 | Preguntas — por persona y minuto (0: sin límite) | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_GASTO_DIARIO_USD | float | 0 | Preguntas — tope de gasto diario de IA de la empresa (USD; 0: sin tope propio) | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_TOKENS_MAX | int | 1200 | Preguntas — tokens máximos de la respuesta | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_TEMPERATURA | float | 0 | Preguntas — temperatura del modelo (0: lo más literal) | en vivo, por empresa (`app/services/conocimiento/ajustes.py`) |
| conocimiento | CONOCIMIENTO_PORTAL_ACTIVO | bool | true | Portal — preguntas a lo publicado | en vivo, por empresa (`conocimiento/portal.py`) |
| conocimiento | CONOCIMIENTO_PORTAL_PREGUNTAS_POR_MINUTO | int | 5 | Portal — ritmo por usuario del portal | en vivo, por empresa (`conocimiento/portal.py`) |
| conocimiento | CONOCIMIENTO_TRANSCRIBIR | bool | true | Medios — transcribir vídeo y audio | en vivo, por empresa (`conocimiento/medios.py`) |
| conocimiento | CONOCIMIENTO_MEDIO_MB_MAX | int | 500 | Medios — tamaño máximo transcrito (MB) | en vivo, por empresa (`conocimiento/medios.py`) |
| conocimiento | CONOCIMIENTO_LOTE_TRANSCRIPCION | int | 3 | Medios — transcripciones por pasada | en vivo, por empresa (`conocimiento/medios.py`) |
| conocimiento | CONOCIMIENTO_STT_URL_LOCAL | str | (vacío) | Medios — servidor de transcripción local | en vivo, por empresa (`conocimiento/medios.py`) |
| conocimiento | CONOCIMIENTO_DOCLING | bool | false | Índice — docling con los PDF | en vivo, por empresa (`fuentes/documento.py`) |
| conocimiento | CONOCIMIENTO_TEXTO_POR_IDIOMA | str | es:spanish,… | Índice — texto completo por idioma | en vivo, por empresa (`conocimiento/idioma.py`) |
| conocimiento | CONOCIMIENTO_NEXUSASSIST_CITAS | bool | true | NexusAssist — citas del índice común | en vivo, por empresa (`ai_chat/core_service.py`) |
| conocimiento | CONOCIMIENTO_VISION | bool | true | Índice — describir imágenes y fotogramas con un proveedor con visión (lo confidencial, solo local; docs/DOCUMENTOS.md §29) | en vivo, por empresa (`conocimiento/vision.py`) |
| conocimiento | CONOCIMIENTO_VISION_PROVEEDOR_ID | str | (vacío) | Índice — proveedor de visión (vacío: el de la empresa si tiene visión, si no uno local) | en vivo, por empresa (`conocimiento/vision.py`) |
| conocimiento | CONOCIMIENTO_VISION_MODELO | str | (vacío) | Índice — modelo de visión de ese proveedor (vacío: el suyo; local: `_locales_por_defecto.vision` del catálogo) | en vivo, por empresa (`conocimiento/vision.py`) |
| conocimiento | CONOCIMIENTO_VISION_TOKENS_MAX | int | 300 | Índice — tokens máximos de cada descripción | en vivo, por empresa (`conocimiento/vision.py`) |
| conocimiento | CONOCIMIENTO_VISION_LADO_MAX | int | 1024 | Índice — lado mayor (px) al que se reduce la imagen antes de la visión | en vivo, por empresa (`conocimiento/vision.py`) |
| conocimiento | CONOCIMIENTO_IMAGENES_MAX | int | 20 | Índice — imágenes o fotogramas analizados por documento | en vivo, por empresa (`conocimiento/vision.py`) |
| conocimiento | CONOCIMIENTO_FOTOGRAMAS_CADA_SEGUNDOS | int | 30 | Índice — un fotograma de vídeo cada N segundos | en vivo, por empresa (`conocimiento/vision.py`) |
| conocimiento | CONOCIMIENTO_IMAGEN_VECTORES | bool | true | Índice — vectores de imagen (modelo local) para buscar imágenes por texto | en vivo, por empresa (`conocimiento/vectores.py`) |
| conocimiento | CONOCIMIENTO_IMAGEN_MODELO | str | (vacío) | Índice — modelo local de imágenes (vacío: `_locales_por_defecto.imagen` del catálogo) | en vivo, por empresa (`conocimiento/vectores.py`) |
| conocimiento | CONOCIMIENTO_IMAGEN_MODELO_TEXTO | str | (vacío) | Índice — modelo local de texto alineado para las consultas (vacío: `_locales_por_defecto.imagen_texto`) | en vivo, por empresa (`conocimiento/vectores.py`) |
| conocimiento | CONOCIMIENTO_UMBRAL_IMAGEN | float | 0.2 | Índice — similitud mínima texto → imagen | en vivo, por empresa (`conocimiento/buscar.py`) |
| conocimiento | CONOCIMIENTO_TABLAS_PDF | bool | true | Índice — filas de las tablas de PDF con sus columnas (pdfplumber opcional) | en vivo, por empresa (`fuentes/documento.py`) |
| conocimiento | CONOCIMIENTO_DATOS_PERSONALES | str | detectar | Índice — datos personales antes de indexar: `no`, `detectar` o `enmascarar` | en vivo, por empresa (`conocimiento/datos_personales.py`) |
| conocimiento | CONOCIMIENTO_DATOS_PERSONALES_CLASIFICACION | str | confidencial | Índice — clasificación de las llamadas de IA del indexado con datos personales detectados | en vivo, por empresa (`conocimiento/datos_personales.py`) |
| conocimiento | CONOCIMIENTO_DATOS_PERSONALES_TIPOS | str | email,phone_es,… | Índice — tipos del detector que cuentan (sin nombres ni IP: heurísticos) | en vivo, por empresa (`conocimiento/datos_personales.py`) |
| portal_valor | PORTAL_INFORME_DIA_PREPARACION | int | 3 | Informe ejecutivo — día del mes en que se preparan los borradores del mes anterior (0: solo a mano) | en vivo, por empresa (`portal_valor/informes.py`) |
| portal_valor | PORTAL_INFORME_HORA_ENVIO | int | 8 | Informe ejecutivo — hora desde la que se envía por correo un informe publicado | en vivo, por empresa (`portal_valor/informes.py`) |
| portal_valor | PORTAL_INFORME_ENLACE_DIAS | int | 30 | Informe ejecutivo — días que vale el enlace firmado al PDF | en vivo, por empresa (`portal_valor/informes.py`) |
| portal_valor | PORTAL_INFORME_MAX_TOKENS | int | 900 | Informe ejecutivo — tokens máximos del borrador con IA (ruta `portal_valor` del AI Hub) | en vivo, por empresa (`portal_valor/informes.py`) |
| portal_valor | PORTAL_PASARELA_DE_PAGO | str | (vacío) | Pago online — pasarela: vacío (Stripe si está configurado; si no, apagado), `stripe` o `doble` (de pruebas; rechazada en producción) | en vivo, por empresa (`portal_valor/pasarelas.py`) |
| portal_valor | PORTAL_VOTOS_PESO | float | 0.02 | Votos — peso extra de una necesidad de producto por cada voto del portal a sus peticiones | en vivo, por empresa (`fde/campo.py`) |
| portal_valor | PORTAL_VOTOS_RETENCION_DIAS | int | 1095 | Votos — días que se guarda un voto tras cerrarse su petición (manda el bloqueo legal) | en vivo, por empresa (`portal_valor/votos.py`) |
| portal_valor | PORTAL_DESTINATARIOS_RETENCION_DIAS | int | 365 | Informe ejecutivo — días que se guarda un destinatario dado de baja antes de borrarlo (manda el bloqueo legal) | en vivo, por empresa (`portal_valor/informes.py`) |
| portal_valor | PORTAL_ASISTENTE_CUENTA_MAX_TOKENS | int | 700 | Asistente de la cuenta — tokens máximos por respuesta (ruta `portal_valor`) | en vivo, por empresa (`portal_valor/asistente.py`) |
| portal_servicio | PORTAL_ALERTAS_ACUSES_RETENCION_DIAS | int | 730 | Portal alerts — days acknowledgements are kept after the alert ends (legal hold prevails; 0: keep) | en vivo, por empresa (`portal_servicio/alertas.py`) |
| portal_servicio | PORTAL_ALERTAS_REENVIO_DIAS | int | 3 | Portal alerts — days after which a critical alert is re-sent once to whoever has not read it (0: by hand) | en vivo, por empresa (`portal_servicio/alertas.py`) |
| portal_servicio | PORTAL_ALERTAS_FUENTES | str | (vacío) | Portal alerts — automatic sources that create drafts: nvd, cert (empty: off) | en vivo, por empresa (`portal_servicio/alertas.py`) |
| portal_servicio | PORTAL_ALERTAS_FUENTE_NVD_URL | str | https://services.nvd.nist.gov/rest/json/cves/2.0 | Portal alerts — NVD CVE API 2.0 endpoint | en vivo, por empresa (`portal_servicio/alertas.py`) |
| portal_servicio | PORTAL_ALERTAS_FUENTE_CERT_URL | str | (vacío) | Portal alerts — RSS feed of the CERT (empty: off) | en vivo, por empresa (`portal_servicio/alertas.py`) |
| portal_servicio | PORTAL_ALERTAS_CVSS_MINIMO | float | 7.0 | Portal alerts — minimum CVSS score for an NVD vulnerability to become a draft | en vivo, por empresa (`portal_servicio/alertas.py`) |
| portal_servicio | PORTAL_ALERTAS_FUENTES_HORAS | int | 6 | Portal alerts — hours between two reads of the automatic sources | en vivo, por empresa (`portal_servicio/alertas.py`) |
| portal_servicio | PORTAL_FORMACION_APROBADO_PCT | int | 70 | Portal training — minimum % of right answers to pass a quiz | en vivo, por empresa (`portal_servicio/formacion_*.py`) |
| portal_servicio | PORTAL_FORMACION_CERTIFICADO_MESES | int | 24 | Portal training — months a certificate is valid if the course does not say (0: no expiry) | en vivo, por empresa (`portal_servicio/formacion_*.py`) |
| portal_servicio | PORTAL_FORMACION_RECORDATORIO_DIAS | int | 7 | Portal training — days before the deadline of a mandatory course when the reminder goes out | en vivo, por empresa (`portal_servicio/formacion_*.py`) |
| portal_servicio | PORTAL_FORMACION_RETENCION_DIAS | int | 1825 | Portal training — days progress, marks and certificates of an archived portal user are kept (legal hold prevails; 0: keep) | en vivo, por empresa (`portal_servicio/formacion_*.py`) |
| portal_servicio | PORTAL_PAPELES | str | administrador,usuario_clave,responsable_formacion | Portal roles of the customer's users, comma separated | en vivo, por empresa (`portal_servicio/comun.py`) |
| portal_servicio | PORTAL_AUTOSERVICIO_IMPORTE_SIN_APROBACION | float | 0.0 | Self-service — orders up to this amount need no approval by the customer's administrator (0: always) | en vivo, por empresa (`portal_servicio/peticiones.py`) |
| portal_servicio | PORTAL_RESERVAS_MINUTOS | int | 30 | Agenda — length of a slot booked from the portal (minutes) | en vivo, por empresa (`portal_servicio/agenda.py`) |
| portal_servicio | PORTAL_RESERVAS_HORA_INICIO | int | 9 | Agenda — first hour offered | en vivo, por empresa (`portal_servicio/agenda.py`) |
| portal_servicio | PORTAL_RESERVAS_HORA_FIN | int | 17 | Agenda — hour at which the last slot ends | en vivo, por empresa (`portal_servicio/agenda.py`) |
| portal_servicio | PORTAL_RESERVAS_DIAS | int | 14 | Agenda — working days ahead offered for booking | en vivo, por empresa (`portal_servicio/agenda.py`) |
| portal_servicio | PORTAL_COMENTARIOS_RETENCION_DIAS | int | 1095 | Shared documentation — days a comment is kept (legal hold prevails; 0: keep) | en vivo, por empresa (`portal_servicio/documentacion.py`) |
| portal_servicio | PORTAL_ADOPCION_DIAS | int | 30 | Adoption — a portal user is active if they entered in the last so many days | en vivo, por empresa (`portal_servicio/apariencia.py`) |
| portal_servicio | PORTAL_COMPARATIVA_MINIMO | int | 5 | Anonymous benchmark — minimum comparable customers for it to be shown | en vivo, por empresa (`portal_servicio/apariencia.py`) |
| portal_servicio | PORTAL_MODO_DEMO | bool | False | Sales demo mode — the team can open the portal as a demo customer (refused in production) | en vivo, por empresa (`portal_servicio/apariencia.py`) |
| portal_idiomas | PORTAL_LANGUAGES | str | '' | Customer portal — languages offered to the customers (CSV; empty: all 8) | en vivo, por empresa (`idiomas_del_portal.py`; se edita en Configuración › Idiomas › Portal) |
| portal_idiomas | PORTAL_DEFAULT_LANGUAGE | str | '' | Customer portal — default language, one of the active ones (empty: the company language if active) | en vivo, por empresa (`idiomas_del_portal.py`; se edita en Configuración › Idiomas › Portal) |
| portal_valor | PORTAL_DISPONIBILIDAD_DIAS | int | 30 | Página de estado — días sobre los que se mide la disponibilidad del servicio del cliente | en vivo, por empresa (`portal_valor/estado.py`) |
| storage | MAX_FILE_SIZE_MB | int | 100 | Tamaño máximo de subida de documentos (MB) | en vivo en `documents.py`; `core/uploads.py` lee `settings` (estático) |
| portal_chat | PORTAL_CHAT_CALLS_ENABLED | bool | true | El equipo puede llamar a clientes desde el chat del portal (el cliente nunca inicia) | en vivo (`portal_conversation_service/ajustes.py`) |
| portal_chat | PORTAL_CHAT_VIDEO_ENABLED | bool | true | El equipo puede hacer videollamadas | en vivo |
| portal_chat | PORTAL_CHAT_ATTACHMENTS_ENABLED | bool | true | Imágenes y adjuntos en el chat del portal | en vivo |
| portal_chat | PORTAL_CHAT_ALLOWED_EXTENSIONS | str | `.pdf,.png,.jpg,…` | Extensiones permitidas (CSV; solo acotan el catálogo aprobado) | en vivo |
| portal_chat | PORTAL_CHAT_MAX_FILE_MB | int | 20 | Tamaño máximo de un adjunto (MB; tope: `MAX_FILE_SIZE_MB`) | en vivo |
| portal_chat | PORTAL_CHAT_EDIT_WINDOW_MINUTES | int | 60 | Minutos para editar o borrar el propio mensaje (0: sin límite) | en vivo |
| portal_chat | PORTAL_CHAT_CALL_RING_SECONDS | int | 60 | Segundos de tono antes de dar la llamada por perdida | en vivo |
| portal_chat | PORTAL_CHAT_RECORDING_ENABLED | bool | false | Grabar llamadas con clientes con su consentimiento (docs/portal/CHAT_DEL_PORTAL.md §12) | en vivo (`portal_conversation_service/grabacion.py`) |
| portal_chat | PORTAL_CHAT_TRANSCRIPTION_ENABLED | bool | false | Transcribir las llamadas grabadas (mismo consentimiento) | en vivo |
| portal_chat | PORTAL_CHAT_RECORDING_RETENTION_DAYS | int | 90 | Días que se guardan las grabaciones | en vivo (pasada diaria de retención) |
| portal_chat | PORTAL_CHAT_TRANSCRIPT_RETENTION_DAYS | int | 365 | Días que se guardan las transcripciones | en vivo (pasada diaria de retención) |
| portal_chat | PORTAL_CHAT_RECORDING_NOTICE | str | vacío | Texto del aviso de grabación | en vivo |
| portal_chat | PORTAL_CHAT_RECORDING_SERVER_ENABLED | bool | false | Grabar en el servidor (egress de LiveKit; credenciales `livekit_egress`; PENDIENTE 51) | en vivo (`portal_conversation_service/grabacion_en_servidor.py`) |
| portal_chat | PORTAL_CHAT_RECORDING_AUDIO_ONLY | bool | true | Solo audio (apagado: audio y vídeo) | en vivo |
| portal_chat | PORTAL_CHAT_RECORDING_CLASSIFICATION | str | `confidencial` | Clasificación de grabaciones y transcripciones en el gestor (D6) | en vivo |
| portal_chat | PORTAL_CHAT_RECORDING_MAX_MB | int | 500 | Tamaño máximo de una grabación en el servidor (MB) | en vivo |
| portal_chat | PORTAL_CHAT_TRANSCRIPT_MAX_ATTEMPTS | int | 3 | Intentos de transcripción antes de darla por fallida | en vivo (y pasada `documentos-transcribir`) |
| security_network | TRUST_PROXY_HEADERS | bool | false | Confiar en `X-Forwarded-*` para la IP del cliente | en vivo (solo global) |
| security_network | TRUSTED_PROXY_CIDRS | str | `127.0.0.1/32,::1/128` | Proxies cuyas `X-Forwarded-*` son de confianza | en vivo (solo global) |
| ui_branding | WEBAUTHN_RP_NAME | str | `Contecflow PSA` | Nombre visible de la parte confiante (relying party) de WebAuthn | en vivo (`auth_mfa`) |
| ui_branding | FRONTEND_EMBED_BASE_URL | str | `''` | URL base de los embeds de M365/BI | en vivo (`m365_bi_embed_service`) |
| ui_branding | BI_EMBED_FRAME_ANCESTORS | str | `'self' https://teams.microsoft.com https://*.teams.microsoft.com https://*.cloud.microsoft https://*.sharepoint.com` | Página de embed de BI — quién puede mostrarla en un iframe (CSP frame-ancestors, separados por espacios) | en vivo (`/bi/embed/view`) |
| ui_branding | PROJECT_NAME | str | `Contecflow` | Nombre visible del producto (emisor de TOTP, PDF) | en vivo |
| ui_branding | MARCA_LOGOTIPO_MAX_MB | int | `1` | Logotipo de la empresa — tamaño máximo de la imagen (MB; PNG, JPEG o WebP) | en vivo (Ajustes › Marca) |
| observability | METRICS_AUTH_TOKEN | str | None | Token bearer de `/metrics`; vacío = cerrado fuera de development (2026-11) | en vivo (solo global). **Se guarda y se audita en texto plano** |
| timeouts | OUTBOUND_HTTP_TIMEOUT_SECONDS | float | 10.0 | Timeout por defecto del HTTP saliente | en vivo mediante `outbound_http_timeout()` (24 puntos de llamada) |
| timeouts | OUTBOUND_AI_TIMEOUT_SECONDS | float | 60.0 | Timeout por defecto de las llamadas de IA salientes | en vivo mediante `outbound_ai_timeout()` |
| ai | AI_PROVIDER_ERROR_COOLDOWN_SECONDS | int | 300 | Un proveedor que falla se aparta durante (s) y luego se reintenta | en vivo |
| ai | AI_DAILY_BUDGET_USD | float | 0.0 | IA — tope de gasto diario por empresa en USD; las llamadas se detienen hasta las 00:00 UTC (0: sin tope) | en vivo |
| ai | AI_DAILY_BUDGET_WARN_PCT | float | 80.0 | IA — % del tope diario desde el que avisa el AI Hub | en vivo |
| ai | SEMANTIC_RETRAIN_INTERVAL_HOURS | int | 24 | Asignación por IA — horas entre reconstrucciones automáticas de los perfiles (0: nunca) | en vivo (se aplica en la siguiente pasada horaria) |
| ai | TEAMS_KB_ANSWERS_ENABLED | bool | true | Bot de Teams — un mensaje que no es un comando se responde desde la base de conocimiento | en vivo |
| ai | SLACK_TEAM_ID | str | — | Bot de Slack — espacio de trabajo (team_id) de esta empresa; el usuario se busca solo aquí. Único entre empresas (409 `identificador_ya_reclamado`) y verificable (docs/seguridad/multitenant.md §6.1) | en vivo |
| ai | TEAMS_TENANT_ID | str | — | Bot de Teams — id del tenant de Microsoft de esta empresa; solo se reconoce a quien se ha vinculado desde este tenant. Único entre empresas (409 `identificador_ya_reclamado`) y verificable con `verificar <código>` (docs/seguridad/multitenant.md §6) | en vivo |
| ai | MCP_WRITE_MODE | str | `off` | MCP — herramientas que escriben: off (ocultas), approval (una persona aprueba cada llamada) o direct | en vivo |
| ai | MCP_RATE_LIMIT_PER_MINUTE | int | 60 | MCP — llamadas por minuto de cada credencial (o sesión); por encima, 429 con Retry-After (0: sin límite propio) | en vivo (`mcp_service.consumir_limite`) |
| ai | MCP_NOTEBOOK_ENABLED | bool | false | MCP — herramientas de «Mi cuaderno» para agentes de programación (cada persona sigue eligiendo qué cuadernos comparte) | en vivo |
| audit | AUDIT_EXPORT_MAX_ROWS | int | 100000 | Registro de auditoría — máximo de filas de la exportación firmada (las más recientes) | en vivo |
| audit | COMPLIANCE_GDPR_MAX_DAYS | int | 30 | Plazo de las solicitudes RGPD (DSR) y comprobación del informe de cumplimiento | en vivo (`bi_gdpr_service`, `informe_de_cumplimiento`) |
| audit | COMPLIANCE_GDPR_EXPORT_TTL_DAYS | int | 30 | Copia de acceso/portabilidad RGPD — días que se conserva (cifrada) tras completarse; después la ejecución diaria de retención la borra | en vivo (`cab_service/gdpr`) |
| audit | RGPD_CONSENT_REQUIRED_ANALYTICS | bool | false | RGPD — analítica de personas solo con consentimiento expreso |
| audit | RGPD_CONSENT_REQUIRED_AI | bool | false | RGPD — IA sobre datos de una persona solo con consentimiento expreso |
| audit | EXTERNAL_ACCESS_IP_RETENTION_DAYS | int | 365 | Auditores externos por enlace — días que se guarda la IP de cada consulta (30-3650); después la pasada diaria de retención la borra salvo bloqueo legal (tipo `ip_de_accesos_externos`) | en vivo (`ip_de_accesos_externos`, por empresa) |
| audit | COMPLIANCE_MFA_MIN_COVERAGE_PCT | float | 100.0 | Informe de cumplimiento — % mínimo de usuarios activos con segundo factor | en vivo |
| audit | COMPLIANCE_MIN_PASSWORD_LENGTH | int | 12 | Informe de cumplimiento — longitud mínima de contraseña que debe exigir la política | en vivo |
| audit | COMPLIANCE_STALE_ACCOUNT_DAYS | int | 90 | Informe de cumplimiento — se señala una cuenta activa sin inicio de sesión durante más de estos días | en vivo |
| conectores | BI_ETL_PAGE_SIZE | int | 100 | Conectores ETL de BI — registros pedidos por petición | en vivo (`bi_etl_service`) |
| conectores | BI_ETL_HTTP_TIMEOUT_S | float | 20.0 | Conectores ETL de BI — timeout de una petición a la fuente (s) | en vivo (`bi_etl_service`) |
| conectores | BI_ETL_LOG_MAX_ENTRIES | int | 100 | Conectores ETL de BI — entradas del registro de sincronización conservadas por conector | en vivo (`bi_etl_service`, `bi_o365_service`) |
| conectores | BI_EXPLORER_MAX_ROWS | int | 100000 | Data Explorer — filas leídas para agrupar y totalizar (por encima, el resultado indica que es parcial) | en vivo (`bi_query_builder_service`) |
| conectores | REPORT_EXPORT_MAX_ROWS | int | 100000 | Generador de informes — filas de una exportación CSV (X-Total-Count indica cuántas existen) | en vivo (`analitica/informes.py`, exportar un informe) |
| informes | PERIODO_MAX_DIAS | int | 1830 | Informes — periodo más largo que se puede solicitar (días) | en vivo (`app/core/periodo.py`, todo informe con periodo) |
| informes | PERIODO_MAX_PUNTOS_HORA | int | 744 | Informes — máximo de puntos de una serie horaria | en vivo (`app/core/periodo.py`, todo informe con periodo) |
| informes | PERIODO_MAX_PUNTOS_DIA | int | 1100 | Informes — máximo de puntos de una serie diaria | en vivo (`app/core/periodo.py`, todo informe con periodo) |
| informes | PERIODO_MAX_PUNTOS_SEMANA | int | 530 | Informes — máximo de puntos de una serie semanal | en vivo (`app/core/periodo.py`, todo informe con periodo) |
| informes | PERIODO_MAX_PUNTOS_MES | int | 240 | Informes — máximo de puntos de una serie mensual | en vivo (`app/core/periodo.py`, todo informe con periodo) |
| informes | PERIODO_AUTO_MAX_PUNTOS | int | 120 | Informes — granularidad automática: la más fina que se mantenga dentro de estos puntos | en vivo (`app/core/periodo.py`, todo informe con periodo) |
| informes | BI_DELIVERY_ALLOWED_DOMAINS | str | '' | Informes BI programados — dominios externos admitidos como destinatarios (CSV; vacío = solo la empresa) | en vivo |
| informes | BI_DELIVERY_MAX_ROWS | int | 5000 | Informes BI programados — filas por informe entregado | en vivo |
| lecciones | LESSONS_CATEGORIES | str | `alcance,planificacion,estimacion,tecnica,calidad,comunicacion,cliente,proveedor,equipo,seguridad,operacion,coste` | Lecciones — categorías (CSV) | en vivo |
| lecciones | LESSONS_VALIDATOR_ROLES | str | `admin,pm,team_lead` | Lecciones — roles que validan o archivan una lección (CSV) | en vivo |
| lecciones | LESSONS_ONLY_VALIDATED | bool | true | Lecciones — solo se recomiendan las lecciones validadas | en vivo |
| lecciones | LESSONS_AI_DRAFT_ENABLED | bool | true | Lecciones — la IA redacta la lección a partir de los hechos medidos de su origen | en vivo |
| lecciones | LESSONS_AI_MAX_TOKENS | int | 4000 | Lecciones — límite de tokens del borrador de la IA (los modelos de razonamiento gastan parte pensando) | en vivo |
| lecciones | LESSONS_RECOMMENDATIONS_MAX | int | 5 | Lecciones — máximo de recomendaciones mostradas | en vivo |
| lecciones | LESSONS_RECOMMENDATIONS_MIN_SCORE | float | 0.2 | Lecciones — similitud mínima (0-1) para recomendar una lección | en vivo |
| lecciones | LESSONS_WEIGHT_CLIENT | float | 0.3 | Lecciones — peso de «mismo cliente» | en vivo |
| lecciones | LESSONS_WEIGHT_PROJECT_TYPE | float | 0.15 | Lecciones — peso de «mismo tipo de proyecto» | en vivo |
| lecciones | LESSONS_WEIGHT_TAGS | float | 0.2 | Lecciones — peso de las etiquetas compartidas (por solapamiento) | en vivo |
| lecciones | LESSONS_WEIGHT_CATEGORY | float | 0.15 | Lecciones — peso de «mismo servicio del catálogo o CI» (tickets) | en vivo |
| lecciones | LESSONS_WEIGHT_TEXT | float | 0.2 | Lecciones — peso de la similitud de texto | en vivo |
| lecciones | LESSONS_PENDING_LOOKBACK_DAYS | int | 180 | Lecciones — los proyectos cerrados, problemas, incidentes y sprints de los últimos N días cuentan como pendientes | en vivo |
| gastos | EXPENSE_MILEAGE_RATE | float | 0.26 | Gastos — tarifa de kilometraje por km (el importe de un gasto de kilometraje = km × tarifa) | en vivo |
| gastos | EXPENSE_ATTACHMENT_MAX_MB | int | 10 | Gastos — tamaño máximo de un justificante o documento (MB) | en vivo |
| gastos | EXPENSE_MANAGER_ROLES | str | `admin,pm` | Gastos — roles que ven y gestionan los gastos de todos y sus justificantes (CSV) | en vivo |
| politicas | POLICY_SIMULATION_DEFAULT_LAST_N | int | `100` | Políticas — el simulador reproduce las últimas N entidades del dominio salvo que se indique un rango de fechas | en vivo |
| politicas | POLICY_SIMULATION_MAX_ENTITIES | int | `1000` | Políticas — máximo de entidades que reproduce una simulación | en vivo |
| politicas | POLICY_DOCUMENT_TYPES | str | `receipt,invoice,ticket,attendees,other` | Políticas — tipos de documento que puede pedir un resultado «exigir adjunto» (CSV) | en vivo |
| traduccion | TRANSLATION_ENABLED | bool | True | Traducción — activada para la empresa: los mensajes de clientes se muestran en el idioma de cada operador y las respuestas salen en el del cliente (desactivada: no se envía nada a un traductor) | en vivo (`traduccion.ajustes`) |
| traduccion | TRANSLATION_PROVIDER | str | 'ai' | Traducción — proveedor: ai (el proveedor de IA de la empresa), deepl o azure (credenciales de la empresa) | en vivo (`traduccion.ajustes`) |
| traduccion | TRANSLATION_CHANNELS | str | 'ticket,email,livechat,whatsapp,slack,teams,portal_assistant,internal_chat,kb,editor' | Traducción — canales en los que se aplica (CSV): ticket, email, livechat, whatsapp, slack, teams, portal_assistant, internal_chat, kb, editor | en vivo (`traduccion.ajustes`) |
| traduccion | TRANSLATION_OUTBOUND_AUTO | bool | True | Traducción — una respuesta pública enviada sin vista previa (Slack, API) sale traducida al idioma del cliente | en vivo (`traduccion.ajustes`) |
| traduccion | TRANSLATION_INCLUDE_ORIGINAL | bool | False | Traducción — el cliente recibe también el texto original del operador debajo de la traducción | en vivo (`traduccion.ajustes`) |
| traduccion | TRANSLATION_DETECT_MIN_CONFIDENCE | float | 0.6 | Traducción — la detección local de idioma decide a partir de esta confianza (0-1); por debajo, detecta el proveedor | en vivo (`traduccion.ajustes`) |
| traduccion | TRANSLATION_MAX_BATCH_CHARS | int | 12000 | Traducción — caracteres enviados al proveedor por llamada (los lotes más largos se dividen) | en vivo (`traduccion.ajustes`) |
| traduccion | TRANSLATION_AI_MAX_TOKENS | int | 8192 | Traducción — proveedor de IA: máximo de tokens de la respuesta por llamada | en vivo (`traduccion.ajustes`) |
| traduccion | TRANSLATION_COST_PER_MILLION_CHARS_USD | float | 0.0 | Traducción — precio de DeepL/Azure por millón de caracteres (USD); cuenta para el tope diario de IA (0: no cuenta) | en vivo (`traduccion.ajustes`) |
| traduccion | TRANSLATION_CACHE_RETENTION_DAYS | int | 180 | Traducción — las traducciones en caché sin usar durante más de N días se eliminan (0: nunca) | en vivo (`traduccion.ajustes`) |
| traduccion | TRANSLATION_KB_LANGUAGES | str | '' | Traducción — idiomas del portal en los que se generan los artículos de conocimiento (CSV; vacío: todos los del portal) | en vivo (`traduccion.ajustes`) |
| licencias_uso | ALM_USAGE_IDLE_DAYS | int | 60 | Uso de licencias — sin uso durante más de N días: «sin uso» | en vivo (`alm_uso`) |
| licencias_uso | ALM_USAGE_UNDERUSED_DAYS | int | 30 | Uso de licencias — sin uso durante más de N días (y hasta el límite de «sin uso»): «infrautilizada» | en vivo (`alm_uso`) |
| licencias_uso | ALM_USAGE_MIN_ACTIVE_DAYS | int | 4 | Uso de licencias — cuando la fuente da frecuencia, menos días activos que estos en su periodo: «infrautilizada» | en vivo (`alm_uso`) |
| licencias_uso | ALM_USAGE_STALE_DATA_DAYS | int | 7 | Uso de licencias — la evidencia leída hace más de N días está desactualizada (se muestra, nunca se usa para recuperar) | en vivo (`alm_uso`) |
| licencias_uso | ALM_USAGE_SYNC_INTERVAL_HOURS | int | 24 | Uso de licencias — la sincronización programada lee cada fuente activa cada N horas | en vivo (`alm_uso`) |
| licencias_uso | ALM_USAGE_MAX_PAGES | int | 200 | Uso de licencias — máximo de páginas que lee un conector por llamada (protege contra paginación descontrolada) | en vivo (`alm_uso`) |
| licencias_uso | ALM_USAGE_REPORT_PERIOD_DAYS | int | 30 | Uso de licencias — periodo de los informes de uso y registros leídos (Microsoft 365 acepta 7, 30, 90 o 180) | en vivo (`alm_uso`) |
| licencias_uso | ALM_USAGE_INTUNE_MAX_APPS | int | 500 | Uso de licencias — Intune: aplicaciones detectadas cuyos dispositivos se leen por sincronización | en vivo (`alm_uso`) |
| licencias_uso | ALM_USAGE_SYNC_LOG_RETENTION_DAYS | int | 180 | Uso de licencias — los registros de sincronización de más de N días se eliminan | en vivo (`alm_uso`) |
| licencias_uso | ALM_USAGE_CREATE_ASSETS | bool | True | Uso de licencias — un dispositivo inventariado que aún no es un activo se crea como activo | en vivo (`alm_uso`) |
| licencias_uso | ALM_RECLAIM_GRACE_DAYS | int | 30 | Recuperación — una asignación de menos de N días nunca se recupera | en vivo (`alm_uso`) |
| licencias_uso | ALM_RECLAIM_KEEP_DAYS | int | 90 | Recuperación — cuando el titular dice que aún la necesita, se le deja en paz durante N días | en vivo (`alm_uso`) |
| licencias_uso | ALM_RIGHTSIZING_WINDOW_DAYS | int | 90 | Dimensionamiento — un servicio cuenta como usado si se usó en los últimos N días | en vivo (`alm_uso`) |
| licencias_uso | ALM_UNMANAGED_LOOKBACK_DAYS | int | 365 | Software no gestionado — se analizan los gastos de software de los últimos N días | en vivo (`alm_uso`) |
| licencias_uso | ALM_UNMANAGED_MIN_OCCURRENCES | int | 2 | Software no gestionado — apariciones necesarias para proponerlo (gastos, usuarios o dispositivos) | en vivo (`alm_uso`) |
| presupuestos | BUDGET_LINE_TYPES | str | `personal,licencias,subcontratacion,material,viajes,otros` | Presupuestos — tipos de línea (CSV); «personal» se valora a partir de las imputaciones de horas | en vivo |
| presupuestos | BUDGET_EXPENSE_TYPE_MAP | str | `travel:viajes,accommodation:viajes,meals:viajes,software:licencias,hardware:material,training:otros,subcontract:subcontratacion,other:otros` | Presupuestos — en qué tipo de línea cuenta cada categoría de gasto (categoría:tipo, CSV) | en vivo |
| presupuestos | BUDGET_APPROVER_ROLES | str | `admin` | Presupuestos — roles que aprueban o rechazan cuando no se aplica ningún flujo de aprobación (CSV) | en vivo |
| presupuestos | BUDGET_MANAGER_ROLES | str | `admin,pm,hr` | Presupuestos — roles que crean y editan presupuestos (CSV) | en vivo |
| presupuestos | BUDGET_REVENUE_TYPES | str | `horas,hitos,cuotas,otros_ingresos` | Presupuestos — tipos de línea de ingresos (CSV) | en vivo (`budgets_service`) |
| presupuestos | BUDGET_CEILING_POLICY | str | `avisar` | Presupuestos — cuando los presupuestos hijos superan el techo del padre: avisar o bloquear | en vivo (`presupuestos_preparar`) |
| presupuestos | BUDGET_JUSTIFICATION_MIN_AMOUNT | float | 5000.0 | Presupuestos — las líneas de este importe o más necesitan una justificación para enviarse (0: ninguna) | en vivo (`presupuestos_preparar`) |
| presupuestos | BUDGET_CAMPAIGN_REMINDER_DAYS | int | 7 | Presupuestos — días antes del cierre de una campaña en que se recuerda a los responsables de presupuestos sin enviar | en vivo (`presupuestos_preparar`) |
| presupuestos | BUDGET_CONTROL_POLICY | str | avisar | Presupuestos — aprobar un gasto o introducir un pedido por encima del importe disponible: no, avisar o bloquear | en vivo (`presupuestos_seguir`) |
| presupuestos | BUDGET_VARIANCE_EXPLAIN_PCT | float | 15.0 | Presupuestos — una desviación mensual por tipo de este % o más necesita una explicación antes de cerrar el mes | en vivo (`presupuestos_seguir`) |
| presupuestos | BUDGET_VARIANCE_EXPLAIN_MIN_AMOUNT | float | 1000.0 | Presupuestos — …y de este importe o más (deben cumplirse ambas) | en vivo (`presupuestos_seguir`) |
| presupuestos | BUDGET_ALM_LINE_TYPE | str | herramientas | Presupuestos — tipo de línea donde los contratos y licencias de ALM cuentan como comprometidos y, en los meses pasados, como real (PENDIENTE 77; antes `licencias`; una licencia puede indicar su propia partida) | en vivo (`presupuestos_seguir`, `budgets_service`) |
| presupuestos | BUDGET_AI_LINE_TYPE | str | ia | Presupuestos — tipo de partida donde cuenta como real el uso de IA del proyecto (`ai_usage_logs.cost_usd`, al tipo de su día) | en vivo (`budgets_service`) |
| presupuestos | BUDGET_AI_UNATTRIBUTED_RULE | str | horas | Presupuestos — uso de IA sin proyecto: `ninguno` (no se reparte) u `horas` (a los proyectos de la persona según sus horas imputadas del mes) | en vivo (`budgets_service`) |
| presupuestos | BUDGET_AI_FORECAST_METHOD | str | ritmo | Presupuestos — método de previsión al cierre por defecto de la partida de IA (`plan` o `ritmo`); el de cada presupuesto manda | en vivo (`presupuestos_seguir`) |
| presupuestos | BUDGET_TEMPLATE_DEFAULT_TYPES | str | ia,herramientas | Presupuestos — tipos de partida que trae siempre una plantilla nueva (CSV; vacío: ninguno) | en vivo (`budgets_service`) |
| presupuestos | INTERNAL_IT_ERP_ACCOUNT | str | (empty) | Clientes internos — cuenta del ERP de TI o centro de coste que se abona en los asientos de cargo interno; vacío o 1-40 letras, dígitos, espacio . _ / -; sin ella se rechaza el CSV de asientos (409 `interno_sin_cuenta_ti`) | en vivo (`clientes_internos.cargos`) |
| alm | ALM_HANDOVER_ACT_ENABLED | bool | True | Licencias y hardware — emite un acta de entrega y devolución (firmada) cuando un activo cambia de manos | en vivo (`alm_*`) |
| alm | ALM_HANDOVER_CHECKLIST | str | charger,case,peripherals,no_visible_damage,data_wiped,accounts_removed | Licencias y hardware — elementos de la lista de comprobación de entrega/devolución (CSV de códigos) | en vivo (`alm_*`) |
| alm | ALM_ACT_ESIGN_PROVIDER | str | manual | Licencias y hardware — quién firma las actas: manual (en la aplicación), docusign o adobe_sign | en vivo (`alm_*`) |
| alm | ALM_LOAN_DEFAULT_DAYS | int | 14 | Licencias y hardware — duración por defecto de un préstamo (días) | en vivo (`alm_*`) |
| alm | ALM_LOAN_REMINDER_DAYS | int | 2 | Licencias y hardware — días antes del vencimiento de un préstamo en que se recuerda al titular | en vivo (`alm_*`) |
| alm | ALM_RENEWAL_LEAD_DAYS | int | 30 | Licencias y hardware — días antes del plazo de preaviso en que se anuncia una renovación | en vivo (`alm_*`) |
| alm | ALM_LICENSE_NOTICE_DAYS | int | 30 | Licencias y hardware — días de preaviso de una licencia sin contrato | en vivo (`alm_*`) |
| alm | ALM_RENEWAL_NOTIFY_ROLES | str | admin | Licencias y hardware — roles notificados de las renovaciones sin responsable (CSV) | en vivo (`alm_*`) |
| alm | ALM_PERPETUAL_AMORTIZATION_MONTHS | int | 36 | Licencias y hardware — meses en que se amortiza una licencia perpetua | en vivo (`alm_*`) |
| alm | ALM_REBILL_MARKUP_PCT | float | 0.0 | Licencias y hardware — margen (%) sobre el coste refacturado a clientes | en vivo (`alm_*`) |
| alm | ALM_RECONCILIATION_TOLERANCE_PCT | float | 2.0 | Licencias y hardware — tolerancia (%) entre contrato, factura y gasto | en vivo (`alm_*`) |
| alm | ALM_RECONCILIATION_EXPENSE_WINDOW_DAYS | int | 45 | Licencias y hardware — días en torno a una factura en que se buscan gastos coincidentes | en vivo (`alm_*`) |
| alm | ALM_EXPENSE_CATEGORIES | str | software,hardware | Licencias y hardware — categorías de gasto que pueden pagar una factura de proveedor (CSV) | en vivo (`alm_*`) |
| alm | ALM_CONCURRENT_PEAK_WINDOW_DAYS | int | 90 | Licencias y hardware — ventana (días) del pico concurrente medido | en vivo (`alm_*`) |
| licencias_integracion | ALM_OFFBOARDING_LICENSE_RELEASE_DAYS | int | 0 | Baja de personal — días tras la fecha de salida para liberar las licencias de la persona (0: de inmediato) | en vivo (`alm_integracion`) |
| licencias_integracion | ALM_OFFBOARDING_PENDING_ASSETS | str | avisar | Baja de personal — equipos aún no devueltos: avisar, confirmar o bloquear (solo desactivación manual) | en vivo (`alm_integracion`) |
| licencias_integracion | ALM_RETURN_DUE_DAYS | int | 7 | Devoluciones — días de que dispone la persona para devolver cada equipo (0: sin plazo) | en vivo (`alm_integracion`) |
| licencias_integracion | ALM_RETURN_GROUP_ID | str | (empty) | Devoluciones — cola (id de grupo) para los tickets de devolución; vacío: reglas de enrutamiento | en vivo (`alm_integracion`) |
| licencias_integracion | ALM_PURCHASE_GROUP_ID | str | (empty) | Compras — cola (id de grupo) para las solicitudes de compra cuando no hay puesto o unidad libre; vacío: reglas de enrutamiento | en vivo (`alm_integracion`) |
| licencias_integracion | ALM_BREAKDOWN_GROUP_ID | str | (empty) | Averías — cola (id de grupo) para las averías comunicadas desde «Mi equipo»; vacío: reglas de enrutamiento | en vivo (`alm_integracion`) |
| licencias_integracion | ALM_KIT_ON_HIRE | bool | True | Alta de personal — propone el kit correspondiente al crear a una persona (manualmente o por SCIM) | en vivo (`alm_integracion`) |
| licencias_integracion | ALM_KIT_FALLBACK_ROLES | str | admin,hr | Alta de personal — roles que confirman un kit cuando la persona nueva no tiene responsable (CSV) | en vivo (`alm_integracion`) |
| licencias_integracion | ALM_CONTRACT_END_OFFBOARDING | bool | True | Baja de personal — abre la baja cuando termina el contrato de un subcontratista | en vivo (`alm_integracion`) |
| audit | RETENTION_MIN_DAYS | int | 30 | Retención — ninguna política puede conservar un tipo de registro menos días que estos | en vivo |
| audit | CHAT_RETENTION_PROPOSED_MONTHS | int | 24 | Chat — retención (meses) propuesta para una política nueva (1-120, ≥ `RETENTION_MIN_DAYS` en meses de 30 días, ≤ el máximo de chat de la empresa) | en vivo (`collaboration.compliance.create_policy` cuando no se envían meses; Configuración › Chat, 19-11-2026) |
| automations | APPROVAL_EMAIL_LINK_HOURS | int | 72 | Aprobaciones — horas de validez del enlace de aprobar/rechazar del correo | en vivo |
| automations | AUTOMATIONS_DEADLINE_DAYS | int | 2 | «Tarea próxima a vencer»: días antes del vencimiento | en vivo |
| automations | AUTOMATIONS_ENABLED | bool | true | Las reglas se ejecutan con los eventos y en el barrido periódico (desactivado: solo la simulación) | en vivo |
| automations | AUTOMATIONS_EVENT_BATCH_SIZE | int | 200 | Eventos procesados por ejecución | en vivo |
| automations | AUTOMATIONS_EVENT_MAX_ATTEMPTS | int | 3 | Intentos por evento antes de dejarlo como fallido | en vivo |
| automations | AUTOMATIONS_MAX_CHAIN_DEPTH | int | 3 | Una regla puede disparar otra hasta esta profundidad | en vivo |
| automations | AUTOMATIONS_TIMESHEET_WEEKDAY | int | 5 | «Hoja de horas sin enviar»: a partir de este día de la semana (ISO, 1=lun … 7=dom) | en vivo |
| automations | AUTOMATIONS_WEBHOOK_TIMEOUT_SECONDS | int | 10 | Acción de webhook — timeout (s) | en vivo |
| automations | BPMN_MAX_AUTOMATIC_STEPS | int | 500 | BPM — pasos automáticos seguidos antes de que una instancia falle (protección contra bucles) | en vivo |
| automations | BPMN_MAX_XML_BYTES | int | 2000000 | BPM — tamaño máximo de un diagrama de proceso (XML BPMN, bytes) | ninguno encontrado el 2026-11-16 (añadido al catálogo ese día) |
| automations | BPMN_MAX_VARIABLES_BYTES | int | 65536 | BPM — tamaño máximo de las variables de una instancia (JSON, bytes) | en vivo (`bpmn_engine`) |
| automations | NOTIFICATIONS_DIGEST_HOUR | int | 8 | Resumen diario de avisos — hora local (0-23) a partir de la cual se envía por correo | en vivo |
| automations | NOTIFICATIONS_DIGEST_MAX_ITEMS | int | 20 | Resumen diario de avisos — máximo de avisos listados | en vivo |
| automations | NOTIFICATIONS_ALERTS_TIME | str | `08:00` | Motor de alertas — hora local (HH:MM, zona horaria de la empresa) a la que se ejecuta cada día | en vivo (`worker`, 19-11-2026) |
| automations | NOTIFICATIONS_BUDGET_CAMPAIGN_TIME | str | `08:30` | Recordatorio de la campaña de presupuesto — hora local (HH:MM) a la que se envía cada día | en vivo (`worker`, 19-11-2026) |
| automations | NOTIFICATIONS_MISSING_IMPUTATIONS_TIME | str | `18:00` | Recordatorio de imputaciones de horas pendientes — hora local (HH:MM); solo a las personas cuyo horario tiene trabajo ese día | en vivo (`worker`, 19-11-2026) |
| automations | NOTIFICATIONS_PERF_REMINDERS_TIME | str | `09:00` | Recordatorios de evaluaciones de desempeño — hora local (HH:MM) a la que se envían cada día | en vivo (`worker`, 19-11-2026) |
| automations | PERF_REMINDER_WINDOW_DAYS | int | 7 | Recordatorios de evaluaciones de desempeño — recuerda cuando el ciclo cierra en N días (1-90) | en vivo (empresa del ciclo, `perf_reminder_service`, 19-11-2026) |
| automations | PERF_REMINDER_UNDATED_CYCLE_DAYS | int | 30 | Recordatorios de evaluaciones de desempeño — un ciclo sin fecha de fin se recuerda tras N días activo (1-365) | en vivo (empresa del ciclo) |
| automations | PERF_STALLED_CYCLE_DAYS | int | 45 | Evaluaciones de desempeño — un ciclo activo más de N días con baja finalización está estancado (1-365) | en vivo (empresa del ciclo, `org_perf_kpis`) |
| automations | PERF_STALLED_COMPLETION_PCT | float | 50.0 | Evaluaciones de desempeño — estancado por debajo de este % de finalización cuando está vencido o es antiguo (0-100) | en vivo (empresa del ciclo, `org_perf_kpis`) |
| automations | BPMN_SERVICE_RETRIES | int | 3 | BPM — reintentos de una acción automática antes de que sea un incidente (0-20) | en vivo (`bpmn_engine`) |
| automations | BPMN_STUCK_HOURS | int | 72 | BPM — horas de un paso pendiente para contar la instancia como atascada | en vivo (`bpmn_gobierno`) |
| automations | BPMN_SEGREGACION_DE_FUNCIONES | bool | false | BPM — quien diseña o publica una versión no aprueba en sus instancias | en vivo (`bpmn_engine`, `approval_engine`) |
| automations | FLUJOS_PLAZOS_EN_HORARIO_LABORAL | bool | false | Flujos — plazos de pasos de aprobación y fases de demanda en horario laboral (calendario SLA) | en vivo (`flujos_comunes.reloj`) |
| automations | FLUJOS_EN_MOTOR_BPMN | bool | true | Flujos — ejecuciones nuevas de automatización y del diseñador del SD en el motor BPMN común | en vivo (`flujos_comunes.en_bpmn`) |
| locale | SCENARIO_CAPACITY_ROLES | str | `pm,team_lead,employee,subcontractor` | Escenarios — roles cuya capacidad cuenta (separados por comas) | en vivo |
| locale | OVERTIME_LEGAL_ANNUAL_CAP_HOURS | float | 80.0 | Horas extra — tope legal anual por persona (horas; 80 = art. 35.2 ET; 0 = sin tope) | en vivo |
| risk | RISK_BUDGET_OVER_FACTOR | float | 2.0 | Presupuesto — puntos por cada % por encima del 100 % | en vivo |
| risk | RISK_BUDGET_WARN_FACTOR | float | 3.0 | Presupuesto — puntos por cada % por encima del aviso | en vivo |
| risk | RISK_BUDGET_WARN_PCT | float | 85.0 | Presupuesto — % gastado en el que empieza el riesgo | en vivo |
| risk | RISK_CACHE_MINUTES | int | 60 | Las puntuaciones se reutilizan durante (minutos) | en vivo |
| risk | RISK_DELAY_FACTOR | float | 0.8 | Probabilidad de retraso — % por punto de puntuación | en vivo |
| risk | RISK_DELAY_MAX_PCT | float | 95.0 | Probabilidad de retraso — máximo (%) | en vivo |
| risk | RISK_DELAY_PCT_PER_WEEK | float | 20.0 | Retraso previsto — % de probabilidad por semana | en vivo |
| risk | RISK_HISTORY_POINTS | int | 12 | Detalle — puntos de historial mostrados | en vivo |
| risk | RISK_PROBABILITY_CRITICAL | float | 0.75 | Probabilidad prevista (0-1) — crítico desde (ML, oráculo, severidad del ticket) | en vivo (`app/core/escalas.py`) |
| risk | RISK_PROBABILITY_HIGH | float | 0.5 | Probabilidad prevista (0-1) — alto desde | en vivo (`app/core/escalas.py`) |
| risk | RISK_PROBABILITY_MEDIUM | float | 0.25 | Probabilidad prevista (0-1) — medio desde | en vivo (`app/core/escalas.py`) |
| risk | RISK_LEVEL_CRITICAL | float | 75.0 | Puntuación de riesgo — crítico desde (0-100) | en vivo |
| risk | RISK_LEVEL_HIGH | float | 50.0 | Puntuación de riesgo — alto desde (0-100) | en vivo |
| risk | RISK_LEVEL_MEDIUM | float | 25.0 | Puntuación de riesgo — medio desde (0-100) | en vivo |
| risk | RISK_POINTS_PER_HIGH_RISK | float | 25.0 | Recursos — puntos por cada riesgo abierto de alta probabilidad | en vivo |
| risk | RISK_POINTS_PER_OPEN_CR | float | 20.0 | Alcance — puntos por cada solicitud de cambio abierta | en vivo |
| risk | RISK_SCHEDULE_FACTOR | float | 1.5 | Calendario — puntos por cada % de retraso sobre el plan | en vivo |
| risk | RISK_WEIGHT_BUDGET | float | 0.3 | Puntuación de riesgo — peso del presupuesto (0-1) | en vivo |
| risk | RISK_WEIGHT_RESOURCE | float | 0.15 | Puntuación de riesgo — peso de los recursos (0-1) | en vivo |
| risk | RISK_WEIGHT_SCHEDULE | float | 0.4 | Puntuación de riesgo — peso del calendario (0-1) | en vivo |
| risk | RISK_WEIGHT_SCOPE | float | 0.15 | Puntuación de riesgo — peso del alcance (0-1) | en vivo |
| service_desk | SD_AUTONOMOUS_AGENT_ENABLED | bool | false | Agente autónomo — revisa los tickets nuevos cada 5 min (comenta y puede resolver) | en vivo |
| service_desk | SD_AUTONOMY_RESOLVE_THRESHOLD | float | 0.8 | Agente autónomo — confianza para resolver por sí solo (0-1) | en vivo |
| service_desk | SD_AUTONOMY_SUGGEST_THRESHOLD | float | 0.5 | Agente autónomo — confianza para comentar un playbook (0-1) | en vivo |
| service_desk | SD_AUTONOMOUS_AGENT_MODE | str | `suggest` | Agente autónomo — modo: suggest (un agente aplica la propuesta) o execute | en vivo |
| service_desk | SD_AUTONOMOUS_DISABLED_PLAYBOOKS | str | — | Agente autónomo — playbooks integrados desactivados para la empresa (CSV de ids) | en vivo |
| service_desk | SD_QUEUE_SLA_RISK_WEIGHT | float | `0.65` | Cola de riesgo — peso del riesgo de SLA frente al valor de negocio (0-1) | en vivo |
| service_desk | SD_DUPLICATE_WINDOW_DAYS | int | `14` | Duplicados — días hacia atrás desde el ticket para buscar similares (0: sin límite) | en vivo |
| service_desk | SD_DUPLICATE_MIN_SIMILARITY | float | `0.35` | Duplicados — similitud mínima (0-1) para proponer un ticket | en vivo |
| service_desk | SD_DUPLICATE_MAX_CANDIDATES | int | `5` | Duplicados — máximo de candidatos mostrados (0: todos) | en vivo |
| service_desk | SD_PRESENCE_TTL_SECONDS | int | `45` | Aviso de colisión — segundos sin latido tras los cuales un visor se da de baja | en vivo |
| service_desk | SD_PORTAL_ASSISTANT_ACTION_TTL_MINUTES | int | `15` | Asistente del portal — minutos durante los que se puede confirmar una acción propuesta | en vivo |
| service_desk | SD_PORTAL_ASSISTANT_MIN_MATCH | float | `0.2` | Asistente del portal — similitud mínima (0-1) para proponer un servicio del catálogo | en vivo |
| service_desk | SD_PASSWORD_RESET_SERVICE_ID | str | — | Asistente del portal — servicio del catálogo que restablece contraseñas (vacío: no se ofrece) | en vivo |
| service_desk | SD_PORTAL_ASSISTANT_AI | bool | `true` | Asistente del portal — usar la IA (función 'portal_valor' del AI Hub); desactivado: coincidencia por palabras clave | en vivo |
| service_desk | SD_SLACK_TICKET_CHANNEL | str | — | Slack — id del canal donde se publica la tarjeta de cada ticket nuevo (su hilo queda vinculado al ticket; vacío: desactivado) | en vivo |
| service_desk | SD_SLACK_INTAKE_CHANNELS | str | — | Slack — ids de los canales de entrada (CSV): cada mensaje de primer nivel abre un ticket vinculado a su hilo | en vivo |
| service_desk | SD_CHANNEL_MAX_ATTACHMENT_MB | int | `16` | Canales — tamaño máximo de adjunto recibido o enviado por WhatsApp/Slack (MB) | en vivo |
| service_desk | ALERT_CORRELATION_PROBLEM_SCORE | float | 0.65 | Correlación de alertas — puntuación (0-1) para sugerir o crear un problema (con 3 o más tickets) | en vivo (`app/core/escalas.py`) |
| service_desk | ALERT_CORRELATION_REVIEW_SCORE | float | 0.35 | Correlación de alertas — puntuación (0-1) para sugerir una revisión | en vivo (`app/core/escalas.py`) |
| tenants | IMPERSONATION_ENABLED | bool | true | El soporte de la plataforma puede iniciar sesión como un usuario de una empresa (con motivo, auditado) | en vivo |
| tenants | IMPERSONATION_MAX_MINUTES | int | 30 | Iniciar sesión como — duración máxima de la sesión (minutos) | en vivo |
| tenants | ORG_DEFAULT_MAX_USERS | int | 25 | Empresa nueva: límite de usuarios por defecto (cuando la petición de creación no indica ninguno) | en vivo (plataforma) |
| tenants | ORG_DEFAULT_MAX_PROJECTS | int | 100 | Empresa nueva: límite de proyectos por defecto (cuando la petición de creación no indica ninguno) | en vivo (plataforma) |
| tenants | TENANT_DELETION_QUARANTINE_DAYS | int | 30 | Eliminación de empresa — cuarentena antes de borrar sus datos (días) | en vivo |
| tenants | SUPERADMIN_ACCESS_DEFAULT_MINUTES | int | 60 | Superadmin — duración por defecto del acceso a una empresa elegida (minutos, 5-1440; docs/seguridad/multitenant.md §7) | en vivo (plataforma) |
| tenants | SUPERADMIN_ACCESS_MAX_MINUTES | int | 480 | Superadmin — duración máxima del acceso a una empresa elegida (minutos, 5-1440) | en vivo (plataforma) |
| tenants | SUPERADMIN_ACCESS_RETENTION_DAYS | int | 365 | Superadmin — días que se conservan los accesos cerrados (30-3650; el rastro queda en la auditoría) | en vivo (plataforma) |
| tenants | SUPERADMIN_READS_WINDOW_MINUTES | int | 60 | Lecturas del superadmin — franja de cada entrada agregada `SUPERADMIN_READ` (5, 10, 15, 20, 30, 60, 120, 180, 240, 360, 480, 720 o 1440) | en vivo (plataforma) |
| tenants | SUPERADMIN_READS_GROUP_DEPTH | int | 1 | Lecturas del superadmin — segmentos de ruta (sin ids) que forman el grupo (1-3) | en vivo (plataforma) |
| tenants | SUPERADMIN_READS_EXCLUDED_PREFIXES | str | `/ws,/notifications,/client-errors,/settings/app-translations,/settings/general,/settings/org-defaults,/imputations/timer` | Lecturas del superadmin — rutas de sondeo que no cuentan (CSV, bajo /api/v1) | en vivo (plataforma) |
| timeouts | AI_AGENT_TURN_TIMEOUT_SECONDS | int | 90 | NexusAgent — timeout por turno del modelo (s) | en vivo |
| timeouts | AI_LOCAL_HTTP_TIMEOUT_SECONDS | int | 120 | Llamada a Ollama (modelo local) — timeout (s) | en vivo |
| timeouts | AI_MODELS_LIST_TIMEOUT_SECONDS | int | 30 | IA «Sincronizar modelos» — timeout (s) | en vivo |
| timeouts | SSO_CLOCK_SKEW_SECONDS | int | 60 | SSO — desfase de reloj tolerado al validar el id_token (segundos) | en vivo |
| timeouts | SSO_HTTP_TIMEOUT_SECONDS | float | 10.0 | SSO — timeout de la llamada al proveedor de identidad (segundos) | en vivo |
| tokens | DEVELOPER_TOKEN_TTL_MINUTES | int | 60 | TTL del token de aplicación del portal de desarrolladores (minutos) | en vivo |
| tokens | PASSKEY_PASSWORDLESS_ENABLED | bool | true | Permite iniciar sesión solo con una passkey (sin contraseña) | en vivo |
| tokens | BI_TOKEN_DAILY_REQUEST_LIMIT | int | 10000 | Tokens BI — peticiones al día por token (0 = sin límite) | en vivo |
| tokens | BI_BOOKMARK_SHARE_DAYS | int | 30 | Marcadores BI — días que vale un enlace compartido (0 = sin caducidad) | en vivo |
| tokens | RECURRING_TASKS_MAX_CATCHUP | int | 10 | Tareas recurrentes — máximo de ocurrencias atrasadas creadas al ponerse al día | en vivo |
| tokens | COLLAB_TUS_TTL_HOURS | int | 24 | Subidas del chat — horas antes de purgar una subida reanudable sin terminar | en vivo |
| tokens | DOC_COLLAB_HISTORY_MAX | int | 200 | Documentos coeditados — instantáneas que se guardan en el historial (0 = sin límite) | en vivo |
| tokens | AI_CONTRACT_MAX_PAGES | int | 200 | Análisis de contratos con IA — máximo de páginas del PDF que se leen (0 = sin límite) | en vivo |
| tokens | QB_MINOR_VERSION | int | 65 | QuickBooks — versión menor de la API cuando la integración no fija una | en vivo |
| certificacion | PAM_ELEVACION_ACTIVA | bool | true | Elevación temporal de privilegios (JIT) disponible en la empresa. | en vivo (`app/services/pam.py`) |
| certificacion | PAM_MINUTOS_POR_DEFECTO | int | 60 | Minutos que dura una elevación si la petición no indica otros. | en vivo (`app/services/pam.py`) |
| certificacion | PAM_MINUTOS_MAX | int | 240 | Máximo de minutos de una elevación. | en vivo (`app/services/pam.py`) |
| certificacion | PAM_SOLICITUD_CADUCA_HORAS | int | 24 | Horas que espera una petición sin decidir antes de caducar. | en vivo (`app/services/pam.py`) |
| certificacion | PAM_CAPACIDADES_ELEVABLES | str | vacío | Capacidades que se pueden pedir (CSV del catálogo); vacío: todas las de empresa que la persona no tiene. | en vivo (`app/services/pam.py`) |
| certificacion | PAM_MOTIVO_MIN_CARACTERES | int | 10 | Longitud mínima del motivo de una elevación. | en vivo (`app/services/pam.py`) |
| certificacion | CLASIFICACION_MAX_EXPORTACION | str | confidencial | Nivel D6 más alto que sale en una exportación; por encima, las filas no se exportan. | en vivo (`app/services/clasificacion.py`) |
| certificacion | CIERRE_FACTURAS_CAMPOS_LIBRES | str | status,paid_date,updated_at | Campos de una factura de periodo cerrado que sí se pueden cambiar (cobro). | en vivo (`app/services/cierre_de_periodos.py`) |
| certificacion | CIERRE_REAPERTURA_CADUCA_HORAS | int | 72 | Horas que espera una petición de reapertura sin decidir antes de caducar. | en vivo (`app/services/cierre_de_periodos.py`) |
| certificacion | CMDB_ZONA_SL_OBJETIVO_POR_DEFECTO | int | 2 | Nivel de seguridad objetivo (SL-T, 1-4) de cada requisito fundamental de una zona nueva. | en vivo (`app/services/cmdb_zonas.py`) |

## 4. Variables leídas fuera de `Settings`


Solo quedan estas; `tests/test_auditoria_2026_11_config_2.py` falla ante cualquier otra lectura de `os.environ`/`os.getenv` en `app/`.

| Nombre | Dónde | Por qué está fuera de `Settings` |
|---|---|---|
| `TESTING` | `app/core/entorno.py` (`en_pruebas()`) | Señal del arnés de pruebas fijada por `tests/conftest.py`; los tests la cambian con `monkeypatch.setenv` después de construir `Settings`, por lo que se lee en cada llamada. `1` desactiva CSRF, usa una clave de límite de tasa por petición y omite la comprobación previa del esquema y el planificador de colaboración. |
| `PYTEST_CURRENT_TEST` | `app/core/entorno.py` (`ejecutando_pytest()`) | La fija el propio pytest, en cada test. |
| `PROMETHEUS_MULTIPROC_DIR` | `app/core/metrics.py` | Lo consume `prometheus_client` desde el entorno del proceso; se fija a partir de `METRICS_MULTIPROC_DIR` (`setdefault`) o por el gestor de procesos. |
| `DATABASE_URL` | `app/db/migrate_to_pg.py` (valor por defecto de `--pg-url`) | CLI independiente que debe ejecutarse sin el resto de `Settings` (sin `SECRET_KEY`, etc.). |

Variables solo de compose (las consume `docker-compose.yml`, no Python): `API_LIMITE_CONCURRENCIA` (0; PENDIENTE 101: si es mayor que 0, `--limit-concurrency` de uvicorn por worker, red de seguridad bajo `ADMISION_*`; cuenta también conexiones keep-alive y WebSocket y responde 503 sin `Retry-After`), `POSTGRES_MAX_CONNECTIONS` (200; PENDIENTE 55), el pool por servicio `API_DB_POOL_SIZE`/`API_DB_MAX_OVERFLOW`/`API_ANALITICA_POOL_SIZE`/`API_ANALITICA_MAX_OVERFLOW` (5/15/2/3 por worker de uvicorn), `WORKER_DB_*`/`WORKER_ANALITICA_*` (2/3/1/1 por proceso hijo de Celery) y `BEAT_DB_*`/`BEAT_ANALITICA_*` (1/2/1/0): se pasan como `DB_POOL_SIZE`… al servicio; el vigilante `tests/test_presupuesto_de_conexiones.py` exige que la suma quepa en `max_connections`. PENDIENTE 78 (docs/RENDIMIENTO.md §1), parámetros del contenedor `postgres` con su valor de fábrica para un equipo de 16 GB: `POSTGRES_SHARED_BUFFERS` (1GB), `POSTGRES_EFFECTIVE_CACHE_SIZE` (3GB), `POSTGRES_WORK_MEM` (16MB), `POSTGRES_MAINTENANCE_WORK_MEM` (256MB), `POSTGRES_RANDOM_PAGE_COST` (1.1, disco SSD), `POSTGRES_EFFECTIVE_IO_CONCURRENCY` (200), `POSTGRES_MAX_WAL_SIZE` (2GB), `POSTGRES_JIT` (off), `POSTGRES_LOG_LENTAS_MS` (1000: consultas de más de 1 s al log de PostgreSQL; -1 lo apaga) y `POSTGRES_SHM_SIZE` (512mb, `/dev/shm` del contenedor). `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT`, `REDIS_PORT`, `REDIS_MAXMEMORY`, `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`, `MINIO_BUCKET`, `MINIO_PORT`, `API_WORKERS`, `WORKER_CONCURRENCY`, `WEB_PORT`, `PROMETHEUS_PORT`, `CONTECFLOW_APP_IMAGE`, `CONTECFLOW_WEB_IMAGE`, `APP_DB_USER`/`APP_DB_PASSWORD` (rol de base de datos de los contenedores de la aplicación; por defecto el propietario `POSTGRES_*`), `CONTECFLOW_PROXY_CIDRS` (pasa a ser `TRUSTED_PROXY_CIDRS` del contenedor `api`). Frontend (Vite): `VITE_API_URL`, `VITE_WS_URL`, `VITE_PORT`, `API_URL` (alternativa del destino del proxy); `VITE_MARCO_DIFERIDO_TOPE_MS` (2 500; PENDIENTE 72: tope de espera de lo accesorio del marco —contadores, avisos, cronómetro, sockets— a que la pantalla termine su primera carga, `frontend/src/lib/marcoDiferido.ts`).

`.env.example` define `ACCESS_TOKEN_EXPIRE_MINUTES=30`, igual que el tope `ACCESS_TOKEN_MAX_MINUTES` (30). Si se sube `ACCESS_TOKEN_EXPIRE_MINUTES` por encima del tope, el token, el `max_age` de la cookie `access_token` y el fin de sesión que ve la pantalla usan el menor de los dos (`app/api/cookies_de_sesion.py::set_auth_cookies`; corregido el 09-12-2026, PENDIENTE 55 [A2]).
