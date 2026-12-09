# Mapa de acceso: autenticación, empresa activa y autorización

Cómo se monta la seguridad de la API, de la petición a los datos. Medido en la auditoría del 22-11-2026 (informe 01,
§1) y mantenido aquí como referencia: cada capa tiene su detalle en el documento de su tema (multitenant, guardas por
capacidad, rutas anónimas, políticas de cuenta, entrada y salida).

API FastAPI síncrona (SQLAlchemy ORM, `def` en el threadpool) con multiempresa en la misma base. La seguridad se monta en capas:

1. **Autenticación** (`app/core/deps.py::get_current_user`). Acepta un JWT de acceso por `Authorization: Bearer` o por la cookie `access_token` (httpOnly, SameSite=Lax, Secure en staging y producción), y también credenciales delegadas (`app/core/credenciales_delegadas.py`): claves de API `nxpm_…` / `X-API-Key` y tokens OAuth del portal de desarrolladores. Estas últimas se buscan por SHA-256 y se recortan por alcance (`read`/`write`/`admin` o por área). Los JWT van firmados con un llavero rotado que vive en la base (`services/key_management`, `kid` en la cabecera). El refresh rota el JTI por sesión, va en una cookie SameSite=Strict con `path=/api/v1/auth` y detecta la reutilización. Los tokens de uso concreto (BI embed, WS…) se rechazan como sesión (`TOKENS_DE_USO_CONCRETO`). Hay MFA (TOTP/WebAuthn), passkeys, SSO OIDC/SAML y SCIM por empresa con su token.
2. **Empresa activa**. `entrada_service.organizacion_de_la_peticion` valida el claim `org` del token frente a las pertenencias (`UserOrganizationMembership`), lo fija en memoria en `user.organization_id` y lo publica en `db.info["organization_id"]`. El superadmin publica `organization_id=None` e `is_superadmin=True`.
3. **Aislamiento entre empresas, con tres capas en el ORM** (`app/db/session.py`): `TenantSession.query()`, `TenantSession.execute(Select)` y el escuchador `do_orm_execute`, que usa `with_loader_criteria`. Las tres fallan en cerrado (`TenantIsolationError`) si un modelo no tiene columna de empresa. Al hacer flush se sella `organization_id` en las filas nuevas. Hay una cuarta capa en Postgres con **RLS** (`app/db/rls.py`): política por tabla y GUC `app.tenant` por transacción.
4. **Autorización**:
   - por rol: `RequireRole` y los atajos `require_admin`, `require_any_manager`…;
   - por **capacidad**: `requiere_capacidad("x")`, contra la matriz de `app/core/capacidades.py`;
   - por **módulo del rol personalizado** (`app/core/modulos.py`, que solo restringe);
   - por **permisos por proyecto** (`app/core/permisos_de_proyecto.py`);
   - **ABAC** en modo fail-open: dependencia global del router (`abac_dependency.py`) más 260 llamadas `enforce_abac(...)` en los endpoints;
   - **matriz GRC** de denegación aditiva (`grc_enforce.py`), que también es dependencia global.
   - **revisión medida** de guardas, lecturas sensibles y SoD de todas las rutas (PENDIENTE 59): `scripts/revision_de_privilegios.py` y su vigilante `tests/test_revision_de_privilegios_2026_12_09.py`; resultado y decisiones pendientes en [guardas_por_capacidad.md](guardas_por_capacidad.md) §«Revisión del 09-12-2026».
5. **Transversales** (`app/main.py`):
   - CSRF por Origin/Referer, con doble envío opcional;
   - CORS con lista y CORS abierto solo para `/forms/public/`;
   - cabeceras de seguridad (CSP, HSTS en producción, COOP/CORP);
   - SlowAPI con límite por defecto `200/minute` por usuario o IP y 136 `@limiter.limit` propios;
   - saneado de errores y códigos estables (`codigos_de_error.py`, `validacion.py`);
   - métricas Prometheus con Bearer (`metrics.py`, `metricas_empresa.py`);
   - Sentry/OTel opcionales;
   - comprobaciones de arranque: deriva de esquema, planificador dual, bypass de superadmin, CSRF y RLS.
6. **GRC de datos**:
   - bloqueo legal en `before_flush` (`app/db/bloqueo_legal.py`);
   - cadena de auditoría HMAC encadenada por empresa con exportación firmada Ed25519 (`app/db/cadena_auditoria.py`);
   - cifrado de credenciales Fernet/HKDF derivado de `SECRET_KEY` (`app/core/encryption.py`).
7. **Trabajos de fondo**. Celery en `app/worker.py` (58 tareas, `beat_schedule` con ~50 entradas, Redis como broker y backend). Las mismas entradas se replican en APScheduler si `ENABLE_APSCHEDULER=1`, y el arranque se niega al modo dual.
8. **Despliegue**. Un solo `docker-compose.yml` con perfiles `app`, `s3`, `observability` y `host-metrics`: puertos en 127.0.0.1, volúmenes de datos `external`, migración one-shot (`alembic upgrade head && python -m app.db.rls`) y nginx delante. `setup.sh`/`setup.bat` son la entrada local; el modo `docker` de los dos delega en `scripts/docker_stack.py`.
