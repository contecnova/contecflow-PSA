# Entrada con Active Directory / Entra ID (Azure AD) en la aplicación y en el portal

PENDIENTE 63 [M4], 09-12-2026. Petición de un cliente (director de operaciones IT con Microsoft 365): «check also the
Active Directory integration for users to be able to logon to the portal». «Portal» se cubre en sus dos sentidos:

- **(a) La aplicación**: las personas de la empresa entran en contecflow con su cuenta de Entra ID (SSO, OIDC).
- **(b) El portal de clientes**: los usuarios del portal —clientes externos y **unidades internas** (p. ej. plantas que
  abren tickets al service desk)— entran en el portal con su cuenta de Entra ID.

AD local por LDAP: **no hay integración** (medido: solo las columnas `users.ldap_dn` y `ldap_synced_at`, que nadie lee
ni escribe fuera del modelo y el esquema; ninguna librería LDAP instalada, solo un comentario en `requirements-ml.txt`). Con
Microsoft 365, el AD local se sincroniza con Entra ID (Entra Connect / Cloud Sync) y la entrada va por Entra ID, que es
lo que aquí se cubre. LDAP directo queda como mejora futura opcional (no bloquea).

## 1. Qué había y qué falta (medido el 09-12-2026, antes de este cambio)

| Capacidad | Antes | Ahora |
|---|---|---|
| OIDC con PKCE S256, `state` firmado de un solo uso y `nonce` | Sí (app) | Sí (app y portal); el `state` además queda **ligado al proveedor** que lo emitió |
| Firma del id_token con JWKS del proveedor, `aud`, `exp` | Sí | Sí |
| Emisor (`iss`) | Solo si no llevaba `{tenantid}`: en Entra multiinquilino (`common`/`organizations`) **no se comprobaba** | Se compara con el del discovery con el `tid` del token |
| Inquilino (`tid`) | **No se comprobaba**: un proveedor `common` aceptaba cualquier empresa con Microsoft 365 | `tid` obligatorio y en la lista `entra_tenant_ids`; en un proveedor de un solo inquilino, el de la URL; `common` sin lista no deja entrar a nadie |
| Varias empresas (multitenant) | Proveedor por empresa (`organization_id`), dominios permitidos, correo de otra empresa → 409 | Igual, y cada proveedor con su inquilino |
| Autenticación de la app ante Entra | Solo secreto (cifrado en el almacén común) | Secreto **o certificado** (`private_key_jwt`, recomendado por Microsoft): certificado público en la configuración y clave privada **cifrada** en el almacén común (`conexion.sso` / `oidc_client_private_key`); nunca vuelve por la API ni a la auditoría |
| Endpoint de token de Entra | URL construida a mano | La del discovery (respaldo: la construida) |
| Alta automática (JIT) o solo existentes | Sí, por ajuste (`auto_create_users`) en la app | Igual en la app y **en el portal** |
| Rol / capacidades por grupo de Entra | Sí (`role_mapping` grupo → rol; las capacidades salen del rol) | Igual |
| Cliente / unidad interna por grupo o dominio | **No existía** | `asignacion_de_clientes` `{grupos: {id_de_grupo: cliente}, dominios: {dominio: cliente}}` (solo clientes de la empresa) |
| MFA delegada en Entra | **No**: si la empresa exigía MFA, quien entraba por SSO sin TOTP/passkey local recibía 403 aunque Entra ya hubiera pedido MFA | Ajuste `confiar_mfa_del_idp`: si el id_token trae `amr` con `mfa`, no se pide el segundo factor local |
| Cierre de sesión | Solo SAML (SLO); OIDC cerraba la sesión propia y la de Entra seguía abierta | `GET /auth/sso/{id}/logout` y `/portal/auth/sso/{id}/logout` devuelven la URL `end_session_endpoint`; el frontend va allí al salir |
| Botón en el login de la app | Sí («Continuar con {nombre}») | Igual |
| Botón en el login del portal | **No existía** | «Entrar con {nombre}» (8 idiomas), según el dominio del correo |
| SSO del portal (backend) | **No existía** | `GET /portal/auth/sso/providers`, `GET /portal/auth/sso/{id}/authorize`, `POST /portal/auth/sso/{id}/callback`, `GET /portal/auth/sso/{id}/logout` |
| Ámbitos separados | — | `ambito` = `app` o `portal`: un proveedor del portal no abre sesión de personal ni al revés |
| Guardar Entra ID desde la pantalla | **Fallaba en los tests** (vigilante de longitudes confundía `azure_ad` con el nombre `azure` del enum) | Corregido el vigilante; `test_9_EL_HALLAZGO_guardar_azure_ad_no_da_500` en verde |
| Guía para el administrador de Entra | No | §3 |

## 2. Cómo funciona

1. El administrador de la empresa crea el proveedor en **Empresa → SSO** (`POST /enterprise/sso`, capacidad
   `empresa.administrar`): proveedor «Azure AD / Entra ID», nombre del botón (p. ej. «Microsoft»), Client ID (GUID),
   secreto **o** certificado + clave, URL de discovery `https://login.microsoftonline.com/<id del inquilino>/v2.0/.well-known/openid-configuration`,
   inquilinos admitidos, dominios permitidos, ámbito (aplicación o portal), alta automática, rol por defecto, mapeo de
   grupos a roles (app) o asignación de grupos/dominios a clientes (portal), y «No pedir MFA local si Entra ID ya la
   hizo». «Verificar config» (`POST /enterprise/sso/{id}/test`) dice qué falta.
2. En la pantalla de entrada (app `/login`, portal `/portal`) la persona escribe su correo; si su dominio tiene
   proveedor, aparece el botón. El backend genera `state` (HMAC, un solo uso, ligado al proveedor), PKCE S256 y `nonce`.
3. Entra ID autentica (contraseña, MFA, acceso condicional: todo lo decide Entra) y vuelve con `code`.
4. El backend canjea el código (con PKCE y secreto o aserción firmada con el certificado), valida firma (JWKS), `aud`,
   `exp`, `iss`, `tid`, `nonce`, correo verificado y dominio, y:
   - **app**: busca a la persona en la empresa del proveedor (correo de otra empresa → 409), la da de alta si se
     permite (rol por grupo), comprueba que no es superadmin, que su `sub` es el ligado a la cuenta (otra identidad con
     el mismo correo → 403), la MFA de la empresa (o la de Entra si se confía) y abre sesión;
   - **portal**: busca la cuenta del portal de esa empresa por correo; si no existe y se permite, la crea en el cliente o
     unidad interna que diga la asignación (sin asignación → 403); liga la identidad; abre la sesión del portal.
5. Al salir, la app/portal cierra su sesión y lleva a la persona al cierre de sesión de Entra, que vuelve a
   `/login` o `/portal` (en puestos compartidos de planta, el siguiente no entra como el anterior).

Rechazos con código (traducidos: operador es/en/zh, portal 8 idiomas): `sso_inquilino_no_permitido`,
`sso_emisor_no_valido`, `sso_id_token_no_valido` (firma/aud/exp), `sso_dominio_no_permitido`, `correo_de_otra_empresa`,
`sso_identidad_distinta`, `sso_sin_autoalta`, `sso_portal_sin_cliente`, `usuario_desactivado`, `sso_state_no_valido`,
`sso_state_caducado`, `mfa_obligatorio_org`.

## 3. Guía paso a paso para el administrador de Entra ID

Necesitas el rol **Administrador de aplicaciones** (o Administrador global para el consentimiento).

1. **Registrar la aplicación**: portal de Entra → *Identidad → Aplicaciones → Registros de aplicaciones → Nuevo
   registro*.
   - Nombre: `contecflow` (o el de tu instalación).
   - Tipos de cuenta: **Solo las cuentas de este directorio organizativo (un inquilino)**. Es lo recomendado: el
     inquilino queda fijado en la URL y contecflow rechaza cualquier otro. Si eliges *multiinquilino*, en contecflow
     tienes que rellenar «Inquilinos admitidos» con los `tenant ID` permitidos (sin lista no entra nadie).
   - URI de redirección, plataforma **Web** (no SPA), **exactas** (sin barra final):
     - `https://<tu-contecflow>/login` — personal de la empresa (aplicación);
     - `https://<tu-contecflow>/portal` — usuarios del portal de clientes (y unidades internas).
     Las dos salen en la pantalla de SSO de contecflow con tu dominio real.
2. **Copiar** de *Información general*: el **Id. de aplicación (cliente)** → «Client ID» en contecflow; el **Id. de
   directorio (inquilino)** → va en la URL de discovery y en «Inquilinos admitidos».
3. **Credencial** (*Certificados y secretos*), una de las dos:
   - **Certificado (recomendado)**: sube el certificado público (`.cer`/`.pem`); en contecflow pega el mismo certificado
     PEM y su **clave privada** PEM (se guarda cifrada, no se vuelve a mostrar; contecflow enseña la huella SHA-1 para
     compararla con la que muestra Entra).
   - **Secreto de cliente**: crea uno, copia el **Valor** (no el Id.) y pégalo en «Client secret». Anota la caducidad:
     cuando caduque, nadie podrá entrar hasta que lo rotes.
4. **Permisos de API** → *Microsoft Graph* → **Permisos delegados**: `openid`, `profile`, `email`, `User.Read`. Pulsa
   **Conceder consentimiento de administrador** para el inquilino (sin él, cada persona vería una pantalla de
   consentimiento o un error si los usuarios no pueden consentir).
5. **Claim de grupos** (solo si vas a asignar rol o cliente por grupo): *Configuración del token → Agregar
   notificación de grupos* → **Grupos de seguridad** (o «Grupos asignados a la aplicación», recomendado si hay
   muchos), en el **token de id**, formato **Id. de grupo** (`groups`). En contecflow, el mapeo usa ese **Id. de objeto
   del grupo** (GUID), que no cambia aunque se renombre el grupo. Si una persona pertenece a más de 200 grupos, Entra no
   los manda en el token (*overage*): usa «Grupos asignados a la aplicación».
6. **Correo**: Entra manda `preferred_username` (el UPN) y, si lo añades en *Notificaciones opcionales*, `email`. Con
   el inquilino fijado, ambos los controla tu directorio. Pon en «Dominios permitidos» tus dominios (p. ej.
   `contoso.com,contoso.es`).
7. **MFA**: configúrala en Entra (acceso condicional). Si la empresa exige MFA en contecflow y quieres que valga la de
   Entra, marca «No pedir MFA local si Entra ID ya la hizo»: contecflow lo acepta solo si el token trae `amr` con
   `mfa`. Si no la marcas, cada persona necesita además su TOTP o passkey en contecflow.
8. **Quién puede entrar**: en *Aplicaciones empresariales → contecflow → Propiedades*, «¿Asignación necesaria?» =
   **Sí** y asigna los usuarios o grupos. Así, quitar a alguien del grupo en Entra le impide entrar (ver §5 baja).
9. **Cierre de sesión**: en *Autenticación*, «URL de cierre de sesión del canal frontal» puede quedar vacía; contecflow
   manda `post_logout_redirect_uri` a `/login` o `/portal` (registradas en el paso 1).
10. **En contecflow** (Empresa → SSO → Añadir proveedor): proveedor «Azure AD / Entra ID», ámbito (aplicación o
    portal), datos de los pasos 2-3, dominios, alta automática o solo existentes, rol por defecto y mapeo de grupos
    (app) o asignación de grupos/dominios a clientes o unidades internas (portal). **Verificar config** y activar.
    Para el portal crea un **segundo** proveedor con ámbito «portal» (puede usar el mismo registro de Entra).

### 3.1 Elegir los grupos por su nombre (PENDIENTE 84, 17-12-2026)

Entra manda en la claim `groups` el identificador de cada grupo, no su nombre. Para no tener que copiarlo a mano, la
pantalla del proveedor ya guardado pide la lista a Microsoft Graph (`GET /api/v1/enterprise/sso/{id}/groups`) con las
mismas credenciales del SSO (secreto o certificado) y deja elegir cada grupo por su nombre, tanto en «Rol según el
grupo» como en la asignación del portal. En un proveedor `common` u `organizations` se pregunta al primer inquilino de
la lista.

- **Permiso en Entra:** de aplicación, `GroupMember.Read.All`, con el consentimiento del administrador. Sin él, la pantalla
  dice qué falta (`sso_grupos_sin_permiso`) y deja pegar el «Id. de objeto».
- **Qué se lee:** solo `id` y `displayName`, hasta 5 páginas de 999 (unos 5.000 grupos); si hay más, se avisa y se puede
  pegar el identificador de los que no caben. No se guarda nada.
- **Grupos que ya no existen:** se ven como «Grupo que ya no está en Entra», nunca con su identificador.

## 4. Seguridad, multitenant y privilegios

- Cada proveedor es de **una empresa** (`organization_id`); un admin no crea ni edita el de otra (403); uno sin empresa
  solo lo crea la plataforma. La sesión del login es de sistema y lo que se busca se acota a la empresa del proveedor.
- Superadmin de la plataforma: nunca entra por el SSO de una empresa (403).
- Patrón *nOAuth*: la cuenta queda ligada al `sub` de su primera entrada; otra identidad con el mismo correo (otro
  inquilino o una cuenta recreada) no entra (`sso_identidad_distinta`). Además, `tid` obligatorio.
- Rutas nuevas: 4 del portal (`/portal/auth/sso/…`) y 1 de la app (`/auth/sso/{id}/logout`), públicas por diseño (son
  el login), con límite de peticiones `SSO_RATE_LIMIT`. La configuración sigue con `empresa.administrar` + ABAC.
- La clave privada y el secreto: en el almacén común cifrado (D-16), auditados como «***»; el certificado, como
  «(certificado)».

## 5. Alta y baja por SSO (proceso BPM `sso_federated_access`)

- **Alta**: primer acceso con alta automática (app: rol por grupo o el de por defecto; portal: cliente o unidad por
  grupo o dominio) o, con el ajuste apagado, solo cuentas existentes. Queda en la cadena HMAC (`CREATE` de la cuenta
  del portal con `via=sso_jit`; `LOGIN` con `metodo=sso`, proveedor y configuración).
- **Baja**: desactivar o archivar la cuenta en contecflow (no entra: `usuario_desactivado`) **y** quitar la asignación
  o el grupo en Entra (no podrá obtener token). Las sesiones abiertas caducan; la baja de personal sigue el proceso
  `user_offboarding` (revoca sesiones). SCIM (`/scim/v2`) sigue disponible para altas y bajas automáticas desde Entra.

## 6. RGPD y retención de los datos de identidad

- Se guarda de la identidad del proveedor: el `sub` (identificador por aplicación, seudónimo) y el proveedor
  (`users.sso_subject/sso_provider`, `client_users.sso_subject/sso_config_id`). No se guardan tokens (ni id_token ni
  access_token), ni grupos, ni `oid`/`tid`: se usan en memoria para decidir y se descartan.
- La auditoría del alta del portal lleva una **huella** no reversible de `tid:oid`, no el identificador.
- Supresión RGPD: al suprimir a una persona (`supresion_service._seudonimizar_ficha`) o un contacto del portal
  (`datos_personales_de_contactos`) se borran también `sso_subject` y el vínculo con el proveedor (antes quedaban).
- Retención: la de la cuenta (mientras exista) y la de la cadena de auditoría; el bloqueo legal
  (`app/db/bloqueo_legal.py`) no cambia.
- Base jurídica: ejecución del contrato/interés legítimo de la empresa en controlar el acceso; Entra ID es encargado
  del tratamiento de la empresa cliente, no de contecflow.

## 7. Pruebas

- `tests/test_sso_entra_id_2026_12_09.py` (16): inquilino propio y ajeno, `common` sin lista, emisor con `{tenantid}`,
  `aud` ajena, estado de otro proveedor, `tenant_ids` no GUID, MFA delegada (con y sin ajuste/`amr`), certificado
  (aserción firmada con `x5t`, la clave nunca vuelve ni va a la auditoría, clave que no casa → 422), portal con alta
  JIT por grupo y por dominio, sin asignación, sin alta automática, identidad distinta, cuenta de otra empresa, ámbitos
  separados, cierre de sesión, supresión RGPD, migración 308 ida y vuelta.
- Vitest `frontend/src/__tests__/entradaConEntraId.test.tsx` (8) y `LoginSsoPasskey.test.tsx` (recuerda el proveedor).
- **Extremo a extremo** (`tests_e2e/test_e2e_sso_entra_id.py`, Playwright): Keycloak en Docker con claims tipo Entra
  (`scripts/e2e_sso_entra/levantar.sh`; `tid`, `oid`, `groups`, `preferred_username`) y la app con `./setup.sh dev`.
  Resultado medido: ver la fila 63 de [PENDIENTE](../auditoria/PENDIENTE.md).

```bash
KEYCLOAK_IMAGE=quay.io/keycloak/keycloak:26.0 scripts/e2e_sso_entra/levantar.sh
# .env: MICROSOFT_OAUTH_BASE=https://localhost:8443/realms  OUTBOUND_PRIVATE_HOSTS_ALLOWED=localhost  FRONTEND_URL=http://localhost:3000
SSL_CERT_FILE=$PWD/scripts/e2e_sso_entra/.trabajo/ca.pem NO_PROXY=localhost,127.0.0.1 ./setup.sh dev start
SUPERADMIN_PASSWORD=… BASE_URL=http://localhost:3000 NO_PROXY=localhost,127.0.0.1 \
  SSL_CERT_FILE=$PWD/scripts/e2e_sso_entra/.trabajo/ca.pem \
  pytest -c tests_e2e/pytest.ini tests_e2e/test_e2e_sso_entra_id.py
scripts/e2e_sso_entra/levantar.sh parar
```

Medido el 09-12-2026 (Keycloak 26.0 en Docker, PostgreSQL 16 y Redis de `setup.sh dev` en Docker, backend y frontend
de `setup.sh dev`, Chromium de Playwright): **5 de 5 en verde, dos pasadas seguidas (33,7 s y 34,0 s)**. El cierre
de sesión se comprueba así: la app guarda el proveedor (`cf_sso_sesion`), `POST /auth/logout` cierra la sesión propia,
la URL de `/auth/sso/{id}/logout` cierra la del proveedor y la entrada siguiente vuelve a pedir la contraseña. El
rechazo de `aud` ajena se prueba con un id_token real del emulador (otra aplicación del mismo inquilino) contra la
validación del backend con las claves reales (JWKS); el navegador no puede forzar esa sustitución.

Medido el 11-12-2026 (PENDIENTE 62, parte 3; Linux, Docker local, Keycloak 26.0 de Docker Hub —`quay.io` no era
accesible: `KEYCLOAK_IMAGE=keycloak/keycloak:26.0`—, Chromium de Playwright 1.63):

- Con `./setup.sh dev` (web en :3000): **5 de 5** (31,4 s).
- Con la pila Docker del setup (web construida en :8080), que es la que necesita la tanda E2E completa (el service
  worker solo se registra en una compilación de producción): **5 de 5**, dos veces seguidas recreando el emulador
  entre ellas (25,1 s y 25,3 s), y **toda la tanda E2E 63 de 63, ninguno saltado** (674 s).

Contra la pila Docker, el backend está en un contenedor y `localhost:8443` es el propio contenedor. Cómo llega al
emulador sin tocar el código ni el `.env` (las URL del proveedor siguen siendo `https://localhost:8443`, las mismas
que ve el navegador):

```bash
FRONTEND=http://localhost:8080 KEYCLOAK_IMAGE=keycloak/keycloak:26.0 scripts/e2e_sso_entra/levantar.sh
# .env: FRONTEND_URL=http://localhost:8080 (y las dos variables de arriba)
# Confianza: la imagen añade las CAs del equipo (deploy/ca/equipo.pem, se exportan de SSL_CERT_FILE) a su paquete;
# exportarlas con SSL_CERT_FILE=…/.trabajo/ca.pem y construir sin caché (los secretos de build no cuentan en ella).
SSL_CERT_FILE=$PWD/scripts/e2e_sso_entra/.trabajo/ca.pem ./setup.sh demo
# Reenvío (scripts/e2e_sso_entra/relevo.py) dentro del espacio de red de la API: su localhost:8443 → el puerto que
# el emulador publica en el anfitrión (pasarela de la red del compose). Comprueba el discovery desde la API.
scripts/e2e_sso_entra/levantar.sh docker
# … pytest con BASE_URL=http://localhost:8080 …
scripts/e2e_sso_entra/levantar.sh parar; ./setup.sh stop
```

Si se recrea la API, se repite `levantar.sh docker`. Los usuarios del emulador llevan `id` fijo: es el `sub` que la
app guarda al vincular la cuenta (en Entra es estable); antes, cada recreación del emulador daba otro `sub` y la
siguiente entrada era 403 `sso_identidad_distinta` (rechazo correcto de la app, fallo del emulador).
