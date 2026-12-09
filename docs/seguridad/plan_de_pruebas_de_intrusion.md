# Plan y lista de comprobación de las pruebas de intrusión

PENDIENTE 54 (09-12-2026). Carencia «pruebas de intrusión anuales por un tercero» del programa «contecflow como
proveedor» (controles `pruebas-intrusion`, `pruebas-seguridad`; ISO 27001 A.8.29, IEC 62443-4-1 SVV-3/SVV-4, TISAX 5.2.6).

**La ejecución la contrata y la hace el usuario con un tercero independiente** (no un agente ni el equipo que escribe
el código). Aquí queda el plan, el alcance, las reglas y la lista de comprobación que se entrega al proveedor; los
hallazgos se gestionan como CAPA en Certificaciones. Las amenazas de referencia son las de
[modelado_de_amenazas.md](modelado_de_amenazas.md).

## 1. Cuándo y quién

- Una vez al año y antes de una versión mayor con un flujo nuevo de §2 del modelo de amenazas.
- Proveedor con certificación (CREST, OSCP/OSCE en el equipo) y sin relación con el desarrollo; contrato con NDA,
  tratamiento de datos (RGPD art. 28) y reglas de enfrentamiento firmadas.

## 2. Alcance

| Objetivo | Incluido | Fuera |
|---|---|---|
| SaaS (entorno de preproducción idéntico a producción, datos sintéticos) | API `/api/v1`, frontend, portal de clientes y de proveedores, rutas anónimas, WebSockets, MCP, SCIM, webhooks | Producción con datos reales; proveedores de nube (su propio programa) |
| Paquete instalado (Docker Compose de `setup.sh` en una máquina limpia) | Configuración por defecto, `.env` generado, contenedores, puertos expuestos, copias | La red del cliente |
| Proceso de versión | Verificación de firma del manifiesto y de la actualización N-1 | Infraestructura de GitHub |

Cuentas de prueba: dos empresas (A y B) con un usuario por rol (admin, pm, team_lead, hr, employee, subcontractor),
un cliente y un proveedor del portal en cada una, un superadmin de plataforma y un auditor externo temporal.

## 3. Reglas de enfrentamiento

- Ventana acordada, IPs de origen declaradas, contacto de guardia de ambas partes.
- Sin denegación de servicio volumétrica ni ingeniería social salvo acuerdo escrito.
- Un hallazgo crítico se comunica en el acto por el canal de `SECURITY.md`.
- Los datos que el probador obtenga se borran al cerrar el informe (acta de borrado).

## 4. Lista de comprobación (mínimo que debe cubrir el informe)

Autenticación y sesión
- [ ] Fuerza bruta y bloqueo por usuario e IP; enumeración de usuarios en login, restablecimiento y SSO.
- [ ] MFA: omisión, reutilización de códigos, recordar dispositivo, cambio de factor sin reautenticar.
- [ ] Cookies (HttpOnly, Secure, SameSite), CSRF en todas las escrituras, cierre y revocación de sesiones.
- [ ] SSO SAML/OIDC: firma, audiencia, `state`/`nonce`, vinculación de cuentas.

Autorización y multiempresa
- [ ] IDOR entre empresas A y B en cada recurso con id o código (lectura, escritura, descarga de ficheros, exportación).
- [ ] Cada rol contra rutas de otro rol (capacidades) y escalado horizontal dentro de la empresa.
- [ ] Elevación temporal: usar una capacidad tras caducar, aprobarse a uno mismo, elevar `pam.*` o de plataforma.
- [ ] SoD: aprobar lo propio (elevaciones, reaperturas de periodo, actualizaciones, gastos, Certificaciones).
- [ ] Superadmin: acceso sin empresa elegida, acciones sin rastro `SUPERADMIN_ACTION`.
- [ ] Portal de clientes y proveedores: salir de su cliente/proveedor; auditor externo fuera de su programa.

Entradas y salidas
- [ ] Inyección (SQL en filtros y SQL libre del motor analítico, plantillas, cabeceras), XSS almacenado y reflejado
      (Markdown, SVG, nombres de fichero), deserialización.
- [ ] Subidas: tipos prohibidos, polyglots, tamaño, ruta (`../`), antivirus activo y caído.
- [ ] SSRF en todas las URL configurables (integraciones, IA, webhooks salientes, conectores, LiveKit).
- [ ] Webhooks entrantes sin firma o con firma reutilizada; SCIM con token de otra empresa.
- [ ] Inyección de instrucciones a la IA (prompt injection) desde tickets, documentos y correos; fuga de datos
      clasificados a IA externa.

Datos y criptografía
- [ ] Datos clasificados y de prototipo: exportación y lectura sin rastro.
- [ ] Secretos en respuestas, logs o errores; claves de datos o sobres en la API de cifrado.
- [ ] Cadena de auditoría: alteración detectable con `verificar` y la exportación firmada.
- [ ] TLS del proxy (versiones, cifrados, HSTS) y cabeceras de seguridad.

Paquete instalado
- [ ] Puertos expuestos, credenciales por defecto, permisos de volúmenes, `.env` legible, contenedores con root.
- [ ] Actualización: paquete sin firma o con firma de un firmante no permitido; salto de versión mayor.

## 5. Después

1. Informe con CVSS 3.1 por hallazgo, pruebas reproducibles y evidencias.
2. Cada hallazgo, CAPA en Certificaciones (programa «contecflow como proveedor») con responsable y plazo:
   crítico 7 días, alto 30, medio 90, bajo a la siguiente versión mayor.
3. Reprueba de los críticos y altos por el mismo proveedor; aviso a clientes si procede (`avisos_de_seguridad.md`).
4. Evidencia: informe, actas de reprueba y de borrado en `cert_evidencias` del control `pruebas-intrusion`.

## 6. Pruebas automáticas previas (complemento, no sustituto)

Antes de contratar, el equipo pasa sus vigilantes (`test_guardas_deniegan`, `test_guardas_de_rol`,
`test_multitenant_*`, `test_seguridad_entrada_salida_*`, `audit_tenant_isolation.py --strict`) y el SAST de la
versión. Un escaneo DAST automático en Docker (ZAP, nuclei) está anotado en PENDIENTE 54 como trabajo aparte.
