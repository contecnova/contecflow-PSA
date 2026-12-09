# Modelado de amenazas de contecflow (STRIDE)

PENDIENTE 54 (09-12-2026). Carencia «modelado de amenazas y revisión de diseño de seguridad» del programa «contecflow
como proveedor» (controles `modelado-amenazas`, `revision-diseno-seguridad`, `contexto-seguridad-producto`;
IEC 62443-4-1 SR-1/SR-2/SD-1, ISO 27001 A.8.25-A.8.27). Se revisa en cada revisión de versión (`scripts/release.py`) y
en todo cambio grande: quien cambia un flujo de esta tabla actualiza su fila en el mismo cambio.

## 1. Contexto de seguridad del producto

- **Uso previsto:** PSA/ITSM multiempresa (proyectos, imputaciones, finanzas, service desk, CMDB, documentos, GRC, IA)
  para personal de las empresas cliente, sus clientes finales (portal) y proveedores (portal de proveedores).
- **Entornos:** SaaS de contecnova y **instalado en casa del cliente** (Docker Compose o local con `setup.sh`/`setup.bat`).
  El operador del instalado es responsable del perímetro, del TLS del proxy y del cifrado del volumen (CUEC, SOC 1 CO-8).
- **Activos:** datos de clientes por empresa (personales, financieros, prototipos), secretos de integraciones, claves
  (SECRET_KEY, llavero de la cadena `AUDIT_CHAIN_KEYS`, `KMS_LOCAL_MASTER_KEY`, claves de datos por empresa), cadena de
  auditoría HMAC, código y artefactos de versión firmados.
- **Actores:** personal por rol y capacidades; superadmin de plataforma; clientes del portal; proveedores; auditores
  externos (acceso temporal de lectura); integraciones (tokens, webhooks, SCIM, MCP); el atacante de Internet; un
  usuario legítimo de otra empresa (el atacante más probable en un SaaS multiempresa).

## 2. Flujos de datos y fronteras de confianza

```
Navegador (operador / portal / proveedor)            Integraciones (SCIM, webhooks, MCP, BI tokens)
        │ HTTPS (proxy «web», TLS)                              │ HTTPS + token/HMAC
        ▼                                                       ▼
 ┌──────────── API FastAPI (api) ─────────────────────────────────────────────┐   F1 frontera Internet → API
 │ Esquema del proxy · límite de cuerpo · idioma · CORS · CSRF · rate limit   │
 │ get_current_user (JWT cookie/Bearer, sesión, MFA, políticas)               │   F2 frontera de identidad
 │ requiere_capacidad / elevación temporal (ELEVATED_ACCESS)                  │   F3 frontera de privilegio
 │ TenantSession (filtro ORM) + RLS de PostgreSQL por empresa                 │   F4 frontera de empresa
 └───────┬───────────────┬───────────────────┬───────────────┬──────────────┘
         ▼               ▼                   ▼               ▼
   PostgreSQL       Almacén (disco/S3)    Redis/Celery     Salidas (IA, correo, LiveKit,
   (cadena HMAC)    (sobre CFENV1 o SSE)  (worker, beat)   ERP, Git…) por outbound_url      F5 frontera de salida
```

| Flujo | Origen → destino | Protección actual | Dónde |
|---|---|---|---|
| D1 Sesión de operador | Navegador → API | JWT en cookie HttpOnly + CSRF, MFA por política, passkeys, SSO SAML/OIDC, bloqueo por intentos, caducidad | `app/core/deps.py`, `app/core/csrf.py`, docs/seguridad/politicas_de_cuenta.md |
| D2 Portal de clientes y de proveedores | Navegador → API | Token propio (`CLIENT_PORTAL_SECRET`), acotado a su cliente/proveedor | `get_current_portal_client`, docs/seguridad/rutas_anonimas.md |
| D3 Rutas anónimas (formularios públicos, enlaces firmados) | Internet → API | Firma o token por empresa, `publicar_empresa`, CORS público acotado | `app/core/cors_publico.py`, docs/seguridad/rutas_anonimas.md |
| D4 Integraciones entrantes (webhooks, SCIM, correo entrante) | Sistemas externos → API | HMAC por conexión o secreto, tokens SCIM por empresa | `app/services/cab_service/webhooks_entrantes.py`, `app/api/v1/endpoints/scim.py` |
| D5 Datos de empresa | API → PostgreSQL | TenantSession + RLS + vigilante `scripts/audit_tenant_isolation.py --strict` | `app/db/session.py`, docs/seguridad/multitenant.md |
| D6 Ficheros | API → almacén | Clave por empresa en la ruta, antivirus opcional, sobre por empresa en disco, SSE en S3, marca de agua ≥ confidencial | `app/services/s3_service.py`, docs/seguridad/cifrado_en_reposo.md |
| D7 Salidas | API/worker → Internet | Guardia `outbound_url` (IP privadas y metadatos de nube vetados), D6 para la IA externa | `app/core/outbound_url.py`, `app/services/conocimiento/proveedores.py` |
| D8 Trabajos de fondo | beat → worker | Contexto por empresa (`en_cada_organizacion`), sin sujeto superadmin | `app/services/trabajos_de_fondo.py` |
| D9 Auditoría | Todos → `audit_logs` | Cadena HMAC por empresa, exportación Ed25519, SIEM | `app/db/cadena_auditoria.py`, `app/services/auditoria_siem.py` |
| D10 Versión | Repositorio → instalación | Revisión independiente, SBOM, manifiesto firmado SSH, actualización N-1 con SoD | `scripts/release.py`, docs/DESPLIEGUE.md |

## 3. Amenazas por categoría (STRIDE) y mitigaciones

Estado: **M** mitigada (control en código y prueba), **P** parcial, **A** aceptada con motivo.

| # | STRIDE | Flujo | Amenaza | Mitigación | Estado |
|---|---|---|---|---|---|
| T1 | S Suplantación | D1 | Robo de credenciales, fuerza bruta | MFA por política, bloqueo por usuario e IP, passkeys, contraseñas NIST, alertas de inicio de sesión | M |
| T2 | S | D1 | Robo de la cookie de sesión / CSRF | Cookie HttpOnly, SameSite, `CSRFMiddleware`, revocación de sesiones al dar de baja | M |
| T3 | S | D4 | Webhook falsificado | HMAC por conexión con comparación constante; sin firma, 401 | M |
| T4 | S | D2/D3 | Enlace firmado reutilizado o de otra empresa | Firma con caducidad y empresa; `publicar_empresa` corta si la empresa está desactivada | M |
| T5 | T Manipulación | D9 | Borrar o alterar el rastro | Cadena HMAC por empresa (`verificar`), exportación Ed25519, SIEM incremental | M |
| T6 | T | D5 | Cambiar datos de un periodo cerrado o de una versión publicada | Guardas `before_flush` (periodos cerrados, formularios congelados) y reapertura con SoD | P (un `UPDATE` masivo o SQL directo no pasa por el ORM; lo cubre RLS y el acceso a la base) |
| T7 | T | D10 | Paquete de versión manipulado | Manifiesto SHA-256 firmado y verificado con firmantes permitidos locales; N-1 | M |
| T8 | T | D6 | Fichero cambiado en el almacén | Sobre AES-GCM con empresa y versión (etiqueta de autenticidad); en S3, permisos del bucket | P |
| T9 | R Repudio | todos | «Yo no lo hice» | `audit_log` en cada cambio, `SUPERADMIN_ACTION`, `ELEVATED_ACCESS`, `elevation` en metadatos, IP y navegador | M |
| T10 | I Revelación | D5 | **Lectura entre empresas** (IDOR) | TenantSession + RLS; vigilantes `test_multitenant_*`, `audit_tenant_isolation --strict` | M |
| T11 | I | D7 | Datos confidenciales a un proveedor de IA externo | D6: por encima del tope solo IA local (documentos, conocimiento, tickets, PIR, auditorías); RGPD de tratamiento | M |
| T12 | I | D6 | Copia del disco o del bucket | Sobre por empresa (local), SSE (S3), cifrado de volumen declarado; informe firmado | P (base de datos: depende de la infraestructura, `CIFRADO_BD_EVIDENCIA`) |
| T13 | I | D7 | SSRF hacia la red interna o metadatos de nube | `outbound_url` (resolución y comprobación de IP conectada) | M |
| T14 | I | D2 | Exportaciones con más de lo debido | Máscaras RGPD, clasificación en exportación (máximo por empresa), capacidades `exportar.*` | M |
| T15 | I | D1 | Errores con trazas o ids internos | `ExceptionHandlerMiddleware` con código de error, sin ids en pantalla | M |
| T16 | D Denegación | D1-D4 | Inundación de peticiones o cuerpos enormes | `SlowAPIMiddleware` (rate limit), `LimiteDeCuerpoMiddleware`, tamaños por perfil de subida | P (sin WAF propio; en SaaS, el del proveedor de nube) |
| T17 | D | D7 | Gasto de IA desbocado | Tope diario de gasto por empresa, tokens máximos por función | M |
| T18 | D | D8 | Tarea de fondo que tumba a otras empresas | `en_cada_organizacion` aísla fallos por empresa; colas separadas (documentos) | M |
| T19 | E Elevación | D1 | Rol que hace más de lo suyo | Guardas por capacidad (`requiere_capacidad`), vigilantes `test_guardas_deniegan`/`test_guardas_de_rol` | M |
| T20 | E | D1 | Privilegio de administración permanente | Elevación temporal con motivo, aprobación de otra persona, caducidad y rastro de cada uso | M |
| T21 | E | D1 | Quien prepara se aprueba a sí mismo | SoD en aprobaciones (elevaciones, reaperturas, actualizaciones, Certificaciones, gastos…) | M |
| T22 | E | D5 | Superadmin como puerta trasera | Empresa elegida con motivo y caducidad, `SUPERADMIN_ACTION` de cada escritura en la cadena global | M |
| T23 | E | D4 | Agente MCP o token de BI con más alcance del concedido | Credenciales delegadas con alcances y caducidad; acotado por usuario | M |
| T24 | E | D6 | Fichero malicioso subido (SVG con script, ejecutable) | Lista de tipos permitidos, SVG forzado a descarga, antivirus opcional (si está activo y caído, bloquea) | P (antivirus desactivable por decisión) |

## 4. Riesgos aceptados y acciones

- **T6/T8/T12/T16/T24 (parciales):** aceptados con su motivo en esta tabla; se revisan en la revisión de versión.
- **Pruebas de intrusión:** el plan y la lista de comprobación están en
  [plan_de_pruebas_de_intrusion.md](plan_de_pruebas_de_intrusion.md); la ejecución por un tercero es del usuario.
- **Recuperación ante desastres:** [plan_de_dr.md](plan_de_dr.md) (`setup prueba-recuperacion`).

## 5. Revisión de diseño en los cambios grandes

Todo cambio que añada un flujo (ruta anónima, integración entrante o saliente, almacén, tipo de credencial) o cambie
una frontera (F1-F5) debe, en el mismo commit: (1) añadir o actualizar su fila en §2 y sus amenazas en §3; (2) dejar
las pruebas que demuestran la mitigación (vigilantes de rutas, guardas, multitenant y salidas); (3) declararlo en la
revisión de versión (`versiones/revisiones/`), que la revisa una persona distinta del autor.
