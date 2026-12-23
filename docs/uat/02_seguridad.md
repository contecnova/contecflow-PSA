# UAT · Seguridad (SEG)

Este fichero cubre toda la seguridad de contecflow descrita en `docs/seguridad/`: contraseñas y bloqueo de cuenta, políticas de cuenta, cambio obligatorio, MFA obligatorio, sesiones (cookies, refresco con rotación, cierre, caducidad, tokens de uso concreto), aislamiento entre empresas (pantallas, búsqueda, exportaciones, API, RLS, superadmin con empresa elegida), rutas anónimas, CSRF, CORS, cabeceras de seguridad, saneado de errores, límites, autorización (capacidades, ABAC, matriz GRC, segregación de funciones), elevación temporal, cadena de auditoría HMAC, RGPD (Mis datos, consentimientos, supresión, portabilidad, máscaras), retención y bloqueo legal, marca de agua, clasificación de la información, cifrado en reposo, IP de accesos externos, avisos de seguridad y pruebas de intrusión. Lo ya cubierto de cara a la persona (pantalla de entrada, restablecer contraseña, TOTP, passkeys, SSO, cierre de sesión, perfil, selector de empresa, búsqueda global) está en [10_entrada_y_cuenta.md](10_entrada_y_cuenta.md) y se referencia aquí en vez de repetirse; la matriz rol × pantalla y los accesos denegados por rol están en [01_roles_y_accesos.md](01_roles_y_accesos.md).

Convenciones de los comandos de este fichero (se ejecutan desde una terminal con `curl`, contra la aplicación de pruebas, nunca la de producción):

- `BASE=http://localhost:8080` y `ORIGEN="Origin: http://localhost:8080"` (el origen permitido de la web).
- Entrar y guardar la sesión en un fichero de cookies: `curl -s -c jar_luis -H "$ORIGEN" -H "Content-Type: application/json" -d '{"username":"luis.vega","password":"<clave de la demo>"}' $BASE/api/v1/auth/login`. Las siguientes llamadas usan `-b jar_luis -c jar_luis`. Las cookies de sesión son `access_token` y `refresh_token`.
- Las respuestas de error llevan `detail` y `code` (los códigos de este fichero, p. ej. `capacidad_requerida`, `empresa_requerida`, `login_bloqueado`).
- Los identificadores (`id`) solo se usan en los comandos de prueba: **en pantalla nunca debe verse un UUID, un id interno ni un nombre técnico**; si se ve, el caso es KO.
- «Empresa A» es la empresa de la demo; «empresa B» es la que crea UAT-SEG-001.

| Bloque | Ruta | Casos |
|---|---|---|
| Preparación: segunda empresa | `/settings/organizations` | UAT-SEG-001 (1) |
| Contraseñas, bloqueo y restablecimiento | `/login`, `/settings/seguridad-cuentas` | UAT-SEG-002 a UAT-SEG-022 (21) |
| MFA obligatorio | `/settings/seguridad-cuentas`, `/settings/mfa` | UAT-SEG-023 a UAT-SEG-031 (9) |
| Sesiones y acceso | API de autenticación, `/settings/seguridad-cuentas` | UAT-SEG-032 a UAT-SEG-050 (19) |
| Aislamiento entre empresas | todas las pantallas y la API | UAT-SEG-051 a UAT-SEG-071 (21) |
| CSRF, CORS, cabeceras, errores y límites | API y web | UAT-SEG-072 a UAT-SEG-091 (20) |
| Autorización: capacidades, ABAC, GRC y SoD | `/settings/grc` y API | UAT-SEG-092 a UAT-SEG-102 (11) |
| Elevación temporal | `/settings/elevaciones` | UAT-SEG-103 a UAT-SEG-110 (8) |
| Cadena de auditoría HMAC | `/settings/enterprise`, `/settings/grc` | UAT-SEG-111 a UAT-SEG-119 (9) |
| RGPD | perfil, `/settings/enterprise`, `/data-governance` | UAT-SEG-120 a UAT-SEG-132 (13) |
| Retención y bloqueo legal | `/settings/grc` (Retención) | UAT-SEG-133 a UAT-SEG-140 (8) |
| Marca de agua, clasificación, cifrado, IP de accesos externos, avisos e intrusión | `/documents`, `/settings/clasificacion`, `/settings/cifrado` | UAT-SEG-141 a UAT-SEG-158 (18) |

Total: 158 casos.

## Preparación: segunda empresa

### UAT-SEG-001 · Crear la empresa B con datos marcados
- **Ruta:** `/settings/organizations` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Aplicación de pruebas con la demo. La empresa A es la de la demo. Los casos de aislamiento (UAT-SEG-051 a UAT-SEG-071) dependen de este.
- **Pasos:**
  1. Entrar como `admin` y abrir Configuración → Empresa → Empresas de la plataforma.
  2. Pulsar «Nueva empresa». Rellenar «Nombre» (`Empresa B UAT`), «Slug (identificador único)» (`uat-b`), «Email del admin» (`admin.b@example.com`) y «Nombre del admin» (`Admin B`). Pulsar «Crear».
  3. Anotar la contraseña inicial del administrador de B (el texto «Con el correo se crea el primer administrador de la empresa; su contraseña inicial se enseña una sola vez.» avisa de que se muestra una vez).
  4. Cerrar sesión y entrar como `admin.b@example.com` (si el modo de entrada pide empresa, usar el código `uat-b`; si la instalación está en «correo y selector», elegir «Empresa B UAT»). Cambiar la contraseña si la aplicación lo exige.
  5. En la empresa B crear, con nombres reconocibles: un proyecto «UAT-B Proyecto secreto», un cliente «UAT-B Cliente secreto», una tarea «UAT-B Tarea secreta» y un ticket de Service Desk «UAT-B Ticket secreto». Subir a Documentos un fichero llamado «UAT-B-confidencial.pdf».
  6. Como `admin.b`, en Ajustes → Usuarios crear un empleado `empleado.b@example.com` con su contraseña.
  7. Entrar como `luis.vega` (empresa A) y comprobar que existen proyectos y clientes de la demo. Anotar el nombre de un proyecto y de un cliente de A.
- **Esperado:**
  - La empresa B aparece en la lista de empresas con su plan, usuarios y zona horaria; nunca con su identificador.
  - La empresa B arranca vacía (sin proyectos de la demo) y sus datos marcados existen solo allí.
  - La creación queda en la cadena de auditoría de la plataforma.
- **Resultado:** ☐ OK ☐ KO — notas:

## Contraseñas, bloqueo y restablecimiento

### UAT-SEG-002 · El inicio de sesión está limitado a 5 intentos por minuto
- **Ruta:** `POST /api/v1/auth/login` · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** Esperar un minuto sin intentar entrar desde esa máquina. Usar un usuario inexistente para no bloquear a nadie.
- **Pasos:**
  1. Ejecutar seis veces seguidas, en menos de un minuto: `curl -s -o /dev/null -w "%{http_code}\n" -H "$ORIGEN" -H "Content-Type: application/json" -d '{"username":"nadie.noexiste","password":"mala"}' $BASE/api/v1/auth/login`.
  2. Esperar un minuto y repetir una vez.
- **Esperado:**
  - Los primeros cinco intentos devuelven 401 (credenciales incorrectas).
  - El sexto devuelve 429 (límite de peticiones) sin entrar en la comprobación de la contraseña.
  - Pasado el minuto vuelve a responder 401.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-003 · No se puede saber si un usuario existe
- **Ruta:** `POST /api/v1/auth/login` · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** Sin intentos previos en el último minuto.
- **Pasos:**
  1. Intentar entrar con `luis.vega` y una contraseña falsa; guardar la respuesta completa (`curl -s -i …`).
  2. Esperar un minuto e intentar con `usuario.que.no.existe` y otra contraseña falsa; guardar la respuesta.
  3. Comparar código HTTP, `code` y `detail` de las dos respuestas.
- **Esperado:**
  - Las dos respuestas son 401 con el mismo `code` (`login_credenciales_incorrectas`) y el mismo texto de `detail`.
  - Nada en el cuerpo ni en las cabeceras distingue «usuario existe» de «usuario no existe».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-004 · Bloqueo de cuenta tras demasiados fallos (API)
- **Ruta:** `POST /api/v1/auth/login` · **Rol:** employee (sara.lope) · **Tipo:** seguridad
- **Precondición:** `sara.lope` sin bloqueo (si lo hay, desbloquearla antes desde Ajustes → Seguridad de cuentas → Usuarios). Los umbrales son los de Ajustes → Seguridad de cuentas → Política → Bloqueo (5 intentos en 900 s y bloqueo de 900 s por defecto).
- **Pasos:**
  1. Fallar la contraseña de `sara.lope` cuatro veces, separando los intentos para no tocar el límite de 5 por minuto (la quinta falla bloquea la cuenta).
  2. Fallar la quinta vez y anotar la respuesta.
  3. Intentar entrar con la contraseña **correcta** de Sara.
  4. Entrar como `admin`, abrir Ajustes → Seguridad de cuentas → Usuarios y mirar la columna de bloqueo de Sara.
- **Esperado:**
  - Al alcanzar el umbral el servidor responde 429 con `code` `login_bloqueado` y un texto «Demasiados intentos fallidos. Inténtalo de nuevo en {segundos} s».
  - Con la contraseña correcta el acceso sigue rechazado con el mismo 429 mientras dura el bloqueo.
  - La tabla de usuarios muestra el bloqueo de Sara con el tiempo restante (no un instante técnico).
  - El bloqueo no se levanta reiniciando la API (queda guardado en la cuenta, no solo en la memoria).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-005 · Aviso del bloqueo, desbloqueo por el administrador y auditoría
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** `sara.lope` bloqueada como en UAT-SEG-004. Ver también UAT-ENT-007 (el mismo flujo desde la pantalla de entrada).
- **Pasos:**
  1. Como administrador de la empresa de la demo (superadmin con empresa elegida, ver UAT-SEG-065), abrir la campana de notificaciones.
  2. Abrir Ajustes → Seguridad de cuentas → Usuarios y pulsar «Desbloquear» en la fila de Sara.
  3. Entrar como `sara.lope` con su contraseña correcta.
  4. Abrir Ajustes → Auditoría (cadena de la empresa) y buscar las entradas de Sara.
- **Esperado:**
  - El administrador recibe una alerta de seguridad «cuenta bloqueada» en la campana, redactada en su idioma (es/en/zh).
  - Tras «Desbloquear», Sara entra con normalidad y su fila ya no muestra bloqueo.
  - En la auditoría constan los intentos fallidos de acceso, el bloqueo y la acción de desbloqueo (`ACCOUNT_UNLOCKED`) con el administrador, la IP y la fecha.
  - No aparece la contraseña tecleada en ninguna entrada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-006 · Los umbrales de bloqueo son de cada empresa
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Superadmin con la empresa de la demo elegida (UAT-SEG-065). Una persona de prueba sin bloqueo (`diego.mora`).
- **Pasos:**
  1. Abrir la pestaña «Política», bloque de bloqueo. Cambiar «Intentos máximos» a 3, escribir un «Motivo» y guardar.
  2. Fallar tres veces la contraseña de `diego.mora`.
  3. Desbloquearlo y devolver el valor a 5, con motivo.
  4. En la empresa B (como `admin.b`) abrir la misma pantalla.
- **Esperado:**
  - Con el umbral a 3 la cuenta se bloquea al tercer fallo.
  - El valor de A no cambia el de B: la empresa B sigue con sus propios valores.
  - Cada cambio de política queda en la auditoría con el motivo y llega como alerta «cambio de política» al administrador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-007 · Política: contraseña demasiado corta
- **Ruta:** `POST /api/v1/auth/change-password` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Sesión de `luis.vega` en `jar_luis`. La política por defecto exige mínimo 8 caracteres.
- **Pasos:**
  1. `curl -s -b jar_luis -c jar_luis -H "$ORIGEN" -H "Content-Type: application/json" -d '{"current_password":"<clave actual>","new_password":"Ab1!xyz"}' $BASE/api/v1/auth/change-password` (7 caracteres).
  2. Repetir desde la pantalla: perfil → Seguridad, con una nueva de 5 caracteres (UAT-ENT-059 comprueba el botón desactivado).
- **Esperado:**
  - La API rechaza con 4xx y un `code` de la familia `contrasena_*` (por ejemplo `contrasena_corta`) con el texto en el idioma de la persona; la contraseña actual sigue valiendo.
  - No se devuelve la contraseña enviada en la respuesta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-008 · Política: composición de la contraseña
- **Ruta:** `POST /api/v1/auth/change-password` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Política por defecto: mayúscula, minúscula, dígito y símbolo obligatorios.
- **Pasos:**
  1. Probar contraseñas válidas en longitud pero con una sola carencia cada vez: `abcdefgh1!` (sin mayúscula), `ABCDEFGH1!` (sin minúscula), `Abcdefgh!!` (sin dígito), `Abcdefgh12` (sin símbolo).
  2. Probar `Zq7!mUat-2026x` (cumple todo) y volver a la anterior en el paso final del caso.
- **Esperado:**
  - Cada carencia se rechaza con su mensaje de regla incumplida; la que cumple todo se acepta.
  - Tras el último caso la contraseña de la demo se restablece a la original para no romper los demás casos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-009 · Política: contraseñas comunes y con datos personales
- **Ruta:** `POST /api/v1/auth/change-password` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** `PASSWORD_BLOCK_COMMON` y `PASSWORD_BLOCK_PERSONAL` activados (valor por defecto).
- **Pasos:**
  1. Probar `Password1!` y `Qwerty123!` (comunes o triviales).
  2. Probar `Luis.vega2026!` y `Luis.Vega!2026` (contienen el usuario) y una con el nombre de la persona.
  3. Comprobar en el registro de red del navegador (pestaña Red) que, al escribir una contraseña, no hay peticiones a servicios de terceros.
- **Esperado:**
  - Las comunes se rechazan con el `code` de contraseña común; las que contienen usuario, parte local del correo o nombre, con el de datos personales.
  - La lista de comunes se comprueba en el servidor (lista local): no hay ninguna petición a un tercero.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-010 · Política: historial de contraseñas
- **Ruta:** `POST /api/v1/auth/change-password` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** `PASSWORD_HISTORY_COUNT` en 5 (por defecto) y `PASSWORD_MIN_AGE_HOURS` en 0.
- **Pasos:**
  1. Cambiar la contraseña de Luis a una nueva válida (A) y, después, a otra distinta (B).
  2. Intentar volver a la primera (A).
  3. Cambiar seis veces seguidas a contraseñas nuevas distintas y volver a intentar A.
- **Esperado:**
  - Mientras A esté entre las últimas 5 se rechaza con el `code` de contraseña repetida; pasadas más de 5 cambios se acepta.
  - La contraseña actual tampoco se acepta como nueva.
  - Al terminar, restablecer la contraseña de la demo (desde Ajustes → Seguridad de cuentas → «Contraseña temporal» o con la que se anotó en UAT-PRE-001).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-011 · Política: longitud máxima y edad mínima
- **Ruta:** `POST /api/v1/auth/change-password` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** `PASSWORD_MAX_LENGTH` en 128 (por defecto). Para la edad mínima, el administrador pone `PASSWORD_MIN_AGE_HOURS` a 24 en Seguridad de cuentas → Política → Contraseñas.
- **Pasos:**
  1. Enviar una contraseña de 129 caracteres (`python -c "print('Aa1!'*32+'x')"` da 129).
  2. Con la edad mínima a 24 h, cambiar la contraseña y, justo después, intentar otro cambio.
  3. Devolver `PASSWORD_MIN_AGE_HOURS` a 0.
- **Esperado:**
  - La de 129 caracteres se rechaza con 4xx por exceder el máximo (o 422 `longitud_maxima` si el tope del esquema salta antes).
  - El segundo cambio seguido se rechaza por edad mínima (impide vaciar el historial encadenando cambios).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-012 · Política: la pantalla enseña las reglas vigentes
- **Ruta:** `/reset-password` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Enlace de restablecimiento válido (UAT-ENT-015 y UAT-ENT-019). La empresa tiene una política distinta de la de fábrica (mínimo 12 y sin símbolo obligatorio).
- **Pasos:**
  1. Cambiar la política en Ajustes → Seguridad de cuentas → Política (longitud mínima 12, quitar «símbolo»).
  2. Abrir el enlace de restablecimiento de Luis y mirar la lista de reglas junto al campo «Nueva contraseña».
  3. Probar una contraseña de 10 caracteres y otra de 12 sin símbolo.
- **Esperado:**
  - Las reglas que se muestran son las de **la empresa de esa persona** (12 de mínimo y sin símbolo), no las de fábrica.
  - Una de 10 caracteres se rechaza; una de 12 sin símbolo se acepta.
  - La petición de reglas no consume el enlace: se puede seguir usando para restablecer.
  - Al final se restaura la política de fábrica.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-013 · Editar la política: validaciones, motivo y rastro
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Superadmin con la empresa de la demo elegida (UAT-SEG-065).
- **Pasos:**
  1. Abrir Ajustes → Seguridad de cuentas → Política → Contraseñas.
  2. Poner un valor fuera de rango (longitud mínima 0; longitud máxima 5000) y guardar.
  3. Poner un valor válido, dejar el «Motivo» vacío y guardar; después con motivo.
  4. Abrir Ajustes → Sistema → «Config. dinámica» e intentar cambiar el grupo de contraseñas desde el editor genérico.
  5. Mirar la auditoría y la campana del administrador.
- **Esperado:**
  - Los valores fuera de rango se rechazan en la pantalla y en el servidor (422) sin guardar nada.
  - El editor genérico de ajustes rechaza los grupos de seguridad con `ajuste_grupo_de_seguridad`: solo se cambian desde Seguridad de cuentas.
  - El cambio válido deja la entrada de auditoría de cambio de política (valores anterior y nuevo, motivo, usuario, IP) y una alerta «cambio de política» en la campana.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-014 · Cambiar la contraseña propia pide la actual y respeta el límite
- **Ruta:** `POST /api/v1/auth/change-password` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de `luis.vega`. Para el segundo paso, una cuenta con MFA (por ejemplo la de UAT-ENT-032).
- **Pasos:**
  1. Cambiar con una «current_password» falsa.
  2. Con una cuenta con MFA TOTP, cambiar sin código y después con `"mfa_code":"<código actual>"`.
  3. Repetir el cambio seis veces seguidas en un minuto.
- **Esperado:**
  - Con la actual falsa: 4xx y la contraseña no cambia (la pantalla muestra «Error al cambiar la contraseña»).
  - Con MFA activado sin código: rechazo; con el código correcto: éxito.
  - El sexto intento del minuto devuelve 429.
  - El cambio exitoso queda en la auditoría (`PASSWORD_CHANGED`) con actor, IP y empresa, y cierra el resto de sesiones de esa persona (UAT-SEG-041).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-015 · Cambio obligatorio de contraseña para una persona
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Superadmin con la empresa de la demo elegida. `elena.pardo` con sesión cerrada.
- **Pasos:**
  1. Abrir Ajustes → Seguridad de cuentas → Usuarios y pulsar «Forzar cambio» en la fila de `elena.pardo`.
  2. Entrar como `elena.pardo` con su contraseña actual.
  3. Intentar abrir `/tasks` escribiendo la dirección y, desde la consola, `fetch('/api/v1/tasks')`.
  4. Cambiar la contraseña por una válida y volver a entrar.
- **Esperado:**
  - Elena entra pero solo puede cambiar la contraseña: ninguna otra pantalla de trabajo se abre hasta hacerlo.
  - Tras cambiarla desaparece la marca y navega con normalidad.
  - La acción queda en la auditoría (`PASSWORD_CHANGE_FORCED`).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-016 · Forzar el cambio a toda la empresa
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Superadmin con la empresa de la demo elegida. Hacerlo solo en la aplicación de pruebas.
- **Pasos:**
  1. Pulsar «Forzar el cambio a todos» y confirmar.
  2. Entrar como `marta.gil`.
  3. Como `admin.b` (empresa B), comprobar que sus usuarios no están afectados.
- **Esperado:**
  - Todas las personas de la empresa A deben cambiar la contraseña al entrar (UAT-SEG-015); las de la empresa B no.
  - Queda `PASSWORD_CHANGE_FORCED_ALL` en la auditoría de la empresa A.
  - Después, cambiar las contraseñas de los usuarios de la demo que se vayan a usar en los demás casos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-017 · Contraseña temporal puesta por el administrador
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Superadmin con la empresa de la demo elegida.
- **Pasos:**
  1. En Usuarios pulsar «Contraseña temporal» en la fila de `diego.mora` y confirmar el aviso.
  2. Anotar la contraseña mostrada y comprobar que no se vuelve a mostrar al recargar.
  3. Entrar como `diego.mora` con ella.
  4. (Opcional) Con `TEMP_PASSWORD_EXPIRY_HOURS` a 1, esperar más de una hora e intentar entrar con otra contraseña temporal sin cambiarla.
- **Esperado:**
  - Entrar con la temporal obliga a cambiarla antes de hacer nada.
  - La contraseña temporal no se muestra en la auditoría ni en ninguna lista.
  - Pasado su plazo (por defecto 72 h) la temporal caduca y deja de valer.
  - La acción queda como `PASSWORD_TEMPORARY_SET`.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-018 · Forzar un restablecimiento con motivo
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Superadmin con la empresa de la demo elegida y la bandeja de correo de pruebas capturando mensajes. `luis.vega` con una sesión abierta en otro navegador.
- **Pasos:**
  1. En Usuarios pulsar «Forzar restablecimiento» en la fila de Luis; dejar el motivo vacío y confirmar.
  2. Repetir con un motivo.
  3. Comprobar en el navegador de Luis que su sesión se cerró.
  4. Un administrador que no sea superadmin (el de otra empresa, si existe, o `admin.b` en B) intenta forzar el suyo propio.
  5. Si hay una cuenta SSO, intentar forzarla.
- **Esperado:**
  - Sin motivo, la acción no se completa (el motivo es obligatorio).
  - Con motivo: Luis recibe un correo con un enlace de un solo uso en su idioma, queda con cambio obligatorio y sus sesiones se cierran.
  - Nadie puede forzarse el restablecimiento a sí mismo: 4xx `separacion_de_funciones_misma_persona`.
  - Una cuenta SSO responde `cuenta_sso_sin_contrasena`.
  - Queda `PASSWORD_RESET_FORCED` con motivo, si se envió enlace y las sesiones revocadas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-019 · Restablecer contraseña: sin enumeración, tiempos iguales y límite
- **Ruta:** `POST /api/v1/auth/password/forgot` · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** Sin sesión. Los pasos de pantalla están en UAT-ENT-015 a UAT-ENT-018.
- **Pasos:**
  1. Medir el tiempo de la respuesta con un correo existente: `curl -s -o /dev/null -w "%{http_code} %{time_total}\n" -H "$ORIGEN" -H "Content-Type: application/json" -d '{"identifier":"luis.vega@example.com"}' $BASE/api/v1/auth/password/forgot`.
  2. Medir con `nadie@example.com`.
  3. Repetir seis veces seguidas en un minuto.
- **Esperado:**
  - Las dos respuestas son idénticas (mismo código y mismo cuerpo) y tardan parecido (hay un suelo de unos 0,45 s).
  - Al pasar el límite (5 por minuto por IP y 5 por 15 min por cubo identificador-IP) responde 429 `recuperacion_demasiadas_solicitudes`.
  - Si la cuenta no existe no queda nada en la auditoría ni en el log con lo tecleado.
  - Si el nombre del campo del cuerpo no es `identifier`, usar el que indique la pantalla (el campo de «correo o usuario»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-020 · El enlace de restablecimiento vale una vez, caduca y cierra sesiones
- **Ruta:** `/reset-password` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Correo de restablecimiento de Luis recibido; `luis.vega` con una sesión abierta en otro navegador.
- **Pasos:**
  1. Pedir dos enlaces seguidos para la misma persona; intentar usar el primero.
  2. Usar el segundo para fijar una contraseña válida.
  3. Intentar usar el segundo otra vez, y mirar el navegador con la sesión abierta.
  4. Dejar un enlace sin usar más de 30 minutos e intentar abrirlo.
  5. Fallar el acceso de Luis hasta el bloqueo y restablecer la contraseña con un enlace nuevo.
- **Esperado:**
  - Un enlace nuevo invalida el anterior (error «El enlace de restablecimiento es inválido…» con `reset_token_no_valido`).
  - El enlace usado no funciona una segunda vez, ni dos peticiones simultáneas con el mismo enlace pasan a la vez.
  - Pasados 30 minutos el enlace caduca.
  - Al restablecer, **todas** las sesiones de Luis se cierran y su bloqueo desaparece.
  - Quedan `PASSWORD_RESET_REQUEST` y `PASSWORD_RESET_COMPLETE` en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-021 · El enlace del correo no se puede envenenar con la cabecera Host
- **Ruta:** `POST /api/v1/auth/password/forgot` · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** Correo de pruebas capturando mensajes.
- **Pasos:**
  1. Pedir el restablecimiento de `luis.vega@example.com` con una cabecera falsa: `curl -s -H "Host: atacante.example" -H "X-Forwarded-Host: atacante.example" -H "$ORIGEN" -H "Content-Type: application/json" -d '{"identifier":"luis.vega@example.com"}' $BASE/api/v1/auth/password/forgot`.
  2. Abrir el correo recibido y leer el dominio del enlace.
- **Esperado:**
  - El enlace apunta a la dirección configurada de la aplicación (`FRONTEND_URL`) y no contiene `atacante.example`.
  - Lo mismo para el portal de clientes: apunta al dominio propio activo de la empresa o a `FRONTEND_URL`, nunca a la cabecera de la petición.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-022 · Caducidad de la contraseña y aviso previo
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Superadmin con la empresa de la demo elegida. Por defecto `PASSWORD_EXPIRY_DAYS` es 0 (no caduca; recomendado por NIST).
- **Pasos:**
  1. Poner «Caducidad (días)» a 1 y «Aviso previo (días)» a 14; guardar con motivo.
  2. Entrar como `sara.lope` y mirar la pantalla de inicio y la campana.
  3. Para forzar la caducidad real, cambiar en la base de pruebas la fecha del último cambio de la contraseña de Sara a hace dos días (o esperar dos días) y volver a entrar.
  4. Devolver `PASSWORD_EXPIRY_DAYS` a 0.
- **Esperado:**
  - Con la contraseña próxima a caducar se ve un aviso en pantalla y en la campana.
  - Caducada, la persona entra pero solo puede cambiarla.
  - El informe de cumplimiento (UAT-SEG-102) refleja «contraseñas caducadas».
- **Resultado:** ☐ OK ☐ KO — notas:

## MFA obligatorio

### UAT-SEG-023 · MFA obligatorio para toda la empresa (sin periodo de gracia)
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Empresa B (UAT-SEG-001) con `admin.b` y `empleado.b` sin MFA. Hacerlo en B para no afectar a la demo.
- **Pasos:**
  1. Como `admin.b`, activar su propio MFA (UAT-ENT-032) y, en Seguridad de cuentas → Política → MFA, activar el MFA obligatorio de toda la empresa («require_mfa»); guardar con motivo.
  2. Cerrar sesión y entrar como `empleado.b` (sin MFA).
  3. Activar el MFA de `empleado.b` desde la pantalla que se ofrece y volver a entrar.
- **Esperado:**
  - Quien no tiene un segundo factor no entra: el acceso responde que debe configurar el MFA, sin periodo de gracia.
  - Con MFA configurado entra con el código.
  - El cambio de política queda auditado y avisa al administrador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-024 · MFA obligatorio por rol con periodo de gracia
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** Empresa B con el MFA de toda la empresa desactivado; `MFA_REQUIRED_ROLES` = `admin` y `MFA_GRACE_DAYS` = 7 (valores por defecto). Un segundo administrador en B (`admin2.b@example.com`, creado en Ajustes → Usuarios) sin MFA.
- **Pasos:**
  1. Entrar como `admin2.b` por primera vez tras el cambio de política.
  2. Mirar el aviso en pantalla y la fecha límite.
  3. Configurar el MFA desde el aviso.
- **Esperado:**
  - La primera vez que el acceso ve a alguien obligado sin segundo factor se apunta el inicio de la gracia.
  - Durante la gracia entra con un aviso que indica la fecha límite.
  - Tras configurar el MFA el aviso desaparece.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-025 · Pasada la gracia solo se puede configurar el MFA
- **Ruta:** `/settings/mfa` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** `admin2.b` sin MFA con la gracia vencida (poner `MFA_GRACE_DAYS` a 0 con motivo, o esperar).
- **Pasos:**
  1. Entrar como `admin2.b`.
  2. Intentar abrir `/projects` y, desde la consola, `fetch('/api/v1/projects')`.
  3. Abrir `/settings/mfa` y completar el alta de MFA.
- **Esperado:**
  - La API responde con `code` `mfa_configuracion_obligatoria` para todo lo que no sea configurar el MFA.
  - La pantalla lleva a configurar el MFA y, al terminar, el resto vuelve a funcionar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-026 · Métodos de MFA permitidos
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** negativo
- **Precondición:** Empresa B. `MFA_ALLOWED_METHODS` por defecto `totp,webauthn`.
- **Pasos:**
  1. Cambiar «Métodos permitidos» a solo `webauthn` y guardar con motivo.
  2. Como una persona con TOTP, entrar y ver si el código TOTP cuenta como segundo factor.
  3. Intentar registrar un TOTP nuevo desde `/settings/mfa`.
  4. Devolver el valor.
- **Esperado:**
  - Un método no permitido no cuenta como segundo factor y no se puede registrar (la pantalla lo rechaza con un mensaje claro).
  - Los métodos permitidos siguen funcionando.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-027 · Un código TOTP no se reutiliza y el reto tiene contador
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Cuenta con TOTP (UAT-ENT-032).
- **Pasos:**
  1. Entrar con usuario y contraseña, y verificar con un código válido; cerrar sesión.
  2. Volver a entrar y teclear **el mismo** código antes de que cambie.
  3. En otro intento, fallar el código varias veces seguidas.
- **Esperado:**
  - El mismo código (mismo paso de tiempo) se rechaza la segunda vez.
  - Tras demasiados fallos del reto, hay que volver a empezar desde la contraseña; el reto no admite intentos ilimitados.
  - Los fallos de MFA aparecen en la auditoría y en el panel de seguridad.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-028 · No se puede quitar el propio MFA si la política lo exige
- **Ruta:** `/settings/mfa` · **Rol:** employee (empleado.b, empresa B) · **Tipo:** seguridad
- **Precondición:** Empresa B con el MFA obligatorio para toda la empresa; `empleado.b` con un solo factor (TOTP).
- **Pasos:**
  1. Abrir `/settings/mfa` y pulsar «Desactivar MFA», escribir el código y confirmar.
- **Esperado:**
  - Se rechaza con `mfa_obligatorio_no_desactivable`: hay que pedirlo a un administrador.
  - Si la empresa no exige MFA, la desactivación funciona (UAT-ENT-032).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-029 · El administrador restablece el MFA de otra persona
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** auditoría
- **Precondición:** `empleado.b` con MFA y una sesión abierta en otro navegador; un dispositivo recordado (UAT-SEG-030).
- **Pasos:**
  1. En Usuarios pulsar «Restablecer MFA» en la fila de `empleado.b`; dejar el motivo vacío y luego con motivo.
  2. Mirar el navegador de `empleado.b`.
  3. Intentar restablecer el MFA del propio administrador (`admin.b`).
- **Esperado:**
  - El motivo es obligatorio.
  - Se borran el TOTP, las passkeys, los códigos de respaldo y los dispositivos de confianza; sus sesiones se revocan.
  - Nadie restablece su propio MFA (`separacion_de_funciones_misma_persona`).
  - Queda `MFA_RESET_BY_ADMIN` en la auditoría y una alerta «MFA restablecido» al administrador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-030 · Recordar dispositivo: caduca y se puede revocar
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Cuenta con MFA y `MFA_REMEMBER_DEVICE_DAYS` mayor que 0 (por ejemplo 1). Ver UAT-ENT-030.
- **Pasos:**
  1. Entrar marcando «Recordar este dispositivo».
  2. En la consola del navegador comprobar `document.cookie`.
  3. En `/settings/mfa` revocar el dispositivo y volver a entrar.
  4. Con `MFA_REMEMBER_DEVICE_DAYS` a 0, entrar de nuevo.
- **Esperado:**
  - La cookie `trusted_device` no es visible desde JavaScript (httpOnly); en la base solo queda la huella del token.
  - Tras revocar, se vuelve a pedir el código.
  - Con 0 días no se ofrece recordar el dispositivo.
  - La tarea diaria de seguridad caduca los dispositivos vencidos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-031 · Segundo administrador para cambios de política y MFA
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** Empresa B con dos administradores activos (`admin.b` y `admin2.b`). `SECURITY_SOD_TWO_ADMINS` activado en la pestaña «Gobierno».
- **Pasos:**
  1. Como `admin.b`, cambiar un valor de la política y pedir restablecer el MFA de `empleado.b`.
  2. Abrir la pestaña «Aprobaciones» y intentar aprobar la propia solicitud.
  3. Entrar como `admin2.b` y aprobar.
  4. Desactivar a `admin2.b` y repetir una solicitud.
- **Esperado:**
  - Los cambios no se aplican al pedirlos: quedan como solicitudes pendientes de otro administrador.
  - Nadie aprueba la suya; `admin2.b` sí puede y entonces se aplica.
  - Sin un segundo administrador activo la solicitud no se puede aprobar (lo arregla el superadmin).
  - Todo queda en la auditoría con quién pidió y quién decidió.
- **Resultado:** ☐ OK ☐ KO — notas:

## Sesiones y acceso

### UAT-SEG-032 · Las cookies de sesión son httpOnly y con los atributos correctos
- **Ruta:** API de autenticación y navegador · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sin sesión.
- **Pasos:**
  1. `curl -s -i -c jar_luis -H "$ORIGEN" -H "Content-Type: application/json" -d '{"username":"luis.vega","password":"<clave>"}' $BASE/api/v1/auth/login` y leer las cabeceras `Set-Cookie`.
  2. Entrar en la web con Luis y en la consola del navegador ejecutar `document.cookie`, `Object.keys(localStorage)` y `Object.keys(sessionStorage)`.
  3. En las herramientas del navegador, Aplicación → Cookies, mirar las dos cookies.
- **Esperado:**
  - `access_token` y `refresh_token` salen con `HttpOnly` y `SameSite=Lax` (el refresco, además, con `Path=/api/v1/auth`). En la aplicación de pruebas por HTTP no llevan `Secure`; en staging y producción sí.
  - `document.cookie` no muestra ni el token de acceso ni el de refresco.
  - Ni el almacenamiento local ni el de sesión contienen un token de acceso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-033 · Una petición con la cookie caducada o ausente no entra
- **Ruta:** `GET /api/v1/auth/me` · **Rol:** sin sesión · **Tipo:** negativo
- **Precondición:** Ninguna.
- **Pasos:**
  1. `curl -s -i $BASE/api/v1/auth/me` (sin cookie ni cabecera).
  2. `curl -s -i -H "Authorization: Bearer abc.def.ghi" $BASE/api/v1/auth/me`.
  3. Repetir con un token con la firma alterada (cambiar el último carácter de un token válido) y con un token cuyo encabezado diga `"alg":"none"`.
- **Esperado:**
  - En todos los casos 401 con cabecera `WWW-Authenticate: Bearer` y sin traza ni detalle interno.
  - Un token con firma falsa o `alg: none` nunca se acepta.
  - En el registro del servidor no aparece una traza por cada token mal formado (como mucho una línea de depuración).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-034 · Refresco de la sesión con rotación
- **Ruta:** `POST /api/v1/auth/refresh` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis en `jar_luis`.
- **Pasos:**
  1. Copiar el fichero: `cp jar_luis jar_luis_viejo`.
  2. Refrescar: `curl -s -i -b jar_luis -c jar_luis -H "$ORIGEN" -X POST $BASE/api/v1/auth/refresh`.
  3. Comparar el valor de `refresh_token` de `jar_luis` y de `jar_luis_viejo`.
  4. Con el fichero nuevo, `curl -s -b jar_luis $BASE/api/v1/auth/me`.
- **Esperado:**
  - El refresco devuelve 200 y entrega una cookie de refresco **distinta** (rota en cada uso) y un acceso nuevo.
  - La sesión sigue siendo la misma (no aparece una sesión nueva en la lista de sesiones activas).
  - La petición con la cookie nueva devuelve los datos de Luis.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-035 · Reutilizar un refresco ya usado se detecta
- **Ruta:** `POST /api/v1/auth/refresh` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** El fichero `jar_luis_viejo` de UAT-SEG-034 (refresco ya gastado).
- **Pasos:**
  1. Lanzar el refresco con el fichero viejo: `curl -s -i -b jar_luis_viejo -H "$ORIGEN" -X POST $BASE/api/v1/auth/refresh`.
  2. Intentar `curl -s -b jar_luis $BASE/api/v1/auth/me` con la sesión «buena».
  3. Mirar la auditoría y el panel de seguridad.
- **Esperado:**
  - El servidor responde 401 con `code` `refresh_token_reutilizado` y el texto «…Por seguridad, debes iniciar sesión de nuevo.» y no emite tokens.
  - Se anota el intento en la auditoría y en los eventos de seguridad; no hay traza ni dato técnico en la respuesta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-036 · Cerrar sesión invalida la sesión en el servidor
- **Ruta:** `POST /api/v1/auth/logout` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis en `jar_luis`; copiar a un fichero aparte el valor de la cookie `access_token` y el de `refresh_token`.
- **Pasos:**
  1. `curl -s -i -b jar_luis -c jar_luis -H "$ORIGEN" -X POST $BASE/api/v1/auth/logout`.
  2. Usar el token de acceso copiado: `curl -s -i -H "Authorization: Bearer <token copiado>" $BASE/api/v1/auth/me`.
  3. Intentar refrescar con la cookie de refresco copiada.
- **Esperado:**
  - El cierre borra las cookies (`Set-Cookie` con caducidad pasada).
  - El token de acceso copiado **deja de valer en el acto** (401), sin esperar a su caducidad.
  - El refresco copiado no emite nada.
  - Ver también UAT-ENT-041 y UAT-ENT-042 (el mismo flujo en pantalla).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-037 · Caducidad por inactividad y por tope de duración
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** Empresa B. `idle_timeout_enabled` desactivado y `SESSION_MAX_HOURS` a 0 (sin tope).
- **Pasos:**
  1. En la pestaña «Sesiones» activar la inactividad con 1 minuto de tiempo (si el mínimo permitido es mayor, usar el mínimo) y guardar con motivo.
  2. Entrar como `empleado.b`, no hacer nada ese tiempo y lanzar `fetch('/api/v1/auth/me')` desde la consola.
  3. Poner el tope «SESSION_MAX_HOURS» al valor mínimo permitido, entrar, esperar a superarlo y volver a hacer una petición aunque haya actividad.
  4. Devolver los valores de fábrica.
- **Esperado:**
  - Pasado el tiempo de inactividad la **API** (no solo el navegador) rechaza la sesión con 401, y la pantalla vuelve a `/login` con el aviso de sesión caducada (UAT-ENT-008 y UAT-ENT-043).
  - Con el tope de duración la sesión acaba aunque no haya estado inactiva.
  - La marca de actividad no se escribe más de una vez por minuto (no hay una escritura por petición).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-038 · Máximo de sesiones concurrentes
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** employee (empleado.b) · **Tipo:** seguridad
- **Precondición:** Empresa B con `SESSION_MAX_CONCURRENT` a 2 (pestaña «Sesiones»).
- **Pasos:**
  1. Entrar como `empleado.b` en tres navegadores o perfiles distintos, uno detrás de otro (A, B, C).
  2. Hacer una petición en el primero (A).
  3. Mirar la lista de sesiones del administrador.
- **Esperado:**
  - Al abrir la tercera se cierra la más antigua (A), que pierde la sesión (`concurrent_limit`).
  - La lista de sesiones muestra solo dos activas, con IP, dispositivo y método, sin identificadores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-039 · El administrador cierra sesiones de otra persona
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** auditoría
- **Precondición:** `empleado.b` con dos sesiones abiertas.
- **Pasos:**
  1. Abrir la pestaña «Sesiones» y pulsar «Cerrar» en una de las sesiones.
  2. Probar la petición de esa sesión inmediatamente.
  3. Pulsar «Cerrar sesiones» en la fila de `empleado.b` (en Usuarios).
  4. Como `admin` (superadmin) con la empresa de la demo elegida, comprobar que no ve sesiones de B.
- **Esperado:**
  - La sesión cerrada deja de valer en el acto, sin esperar a que caduque su token de acceso.
  - «Cerrar sesiones» corta todas las de esa persona.
  - Quedan entradas `SESSION_REVOKED_BY_ADMIN`.
  - Cada empresa ve solo las sesiones de sus personas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-040 · Mis sesiones activas
- **Ruta:** `GET /api/v1/auth/sessions/active` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** `luis.vega` con dos sesiones (dos navegadores).
- **Pasos:**
  1. `curl -s -b jar_luis $BASE/api/v1/auth/sessions/active`.
  2. `curl -s -b jar_luis -H "$ORIGEN" -X POST $BASE/api/v1/auth/sessions/revoke-all`.
  3. Mirar la otra sesión de Luis.
- **Esperado:**
  - La lista trae solo las sesiones de Luis, con dispositivo, IP y fechas; ninguna de otras personas.
  - «Revocar todas» corta las demás sesiones (decisión: la actual puede mantenerse o cortarse según la pantalla; anotar qué ocurre) y la otra ya no puede refrescar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-041 · Cambiar la contraseña o desactivar a la persona cierra sus sesiones
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** `empleado.b` con una sesión abierta en otro navegador.
- **Pasos:**
  1. Desde el navegador de `empleado.b` cambiar la contraseña (perfil → Seguridad).
  2. Mirar la otra sesión de `empleado.b`.
  3. Volver a entrar con la nueva y, como `admin.b`, desactivar a `empleado.b` desde Ajustes → Usuarios.
  4. Intentar una petición con la sesión de `empleado.b`.
- **Esperado:**
  - Al cambiar la contraseña se cierran las demás sesiones (no la actual).
  - Al desactivar a la persona (por cualquier vía) sus sesiones se revocan y la API responde 401/403; no puede volver a entrar.
  - Quedan `PASSWORD_CHANGED` y la desactivación en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-042 · Los tokens de uso concreto no valen como sesión
- **Ruta:** `GET /api/v1/auth/me` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis en `jar_luis`.
- **Pasos:**
  1. Pedir un token de WebSocket: `curl -s -b jar_luis $BASE/api/v1/ws/token` y copiar el valor.
  2. Usarlo como si fuera una sesión: `curl -s -i -H "Authorization: Bearer <token de ws>" $BASE/api/v1/auth/me`.
  3. Como `admin.b` o un usuario con permiso, obtener un token de BI embebido (Analítica → Compartir/Embeber, o el emisor de tokens de BI) y repetir el paso 2.
  4. Pedir un ticket de WebSocket (`/api/v1/ws/ticket`) y usarlo dos veces para abrir la conexión.
- **Esperado:**
  - Los tokens de WebSocket y de BI se rechazan como sesión: 401 con `code` `token_uso_restringido`.
  - El ticket de WebSocket vale una sola vez: el segundo uso se rechaza.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-043 · Una empresa suspendida corta el acceso de sus personas
- **Ruta:** `/settings/organizations` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Empresa B (UAT-SEG-001) con `empleado.b` con sesión abierta.
- **Pasos:**
  1. En «Empresas de la plataforma» seleccionar «Empresa B UAT» y pulsar «Suspender».
  2. Con `empleado.b`, hacer una petición y volver a entrar.
  3. Pulsar «Activar» y repetir.
- **Esperado:**
  - Con la empresa suspendida, la API devuelve 403 `empresa_desactivada` y la pantalla lo explica sin datos técnicos; los WebSockets abiertos se cierran en menos de 30 s.
  - Al activarla vuelve a funcionar.
  - Suspender y activar quedan auditados.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-044 · Lista de IP permitidas
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** Empresa B. Se conoce la IP desde la que se prueba y una segunda máquina o red con otra IP.
- **Pasos:**
  1. En Política → Acceso escribir una lista de IP que **no** incluya la IP de quien guarda y pulsar guardar.
  2. Escribir una lista que sí la incluya (IP o CIDR) y guardar con motivo.
  3. Desde la otra IP intentar entrar como `empleado.b` y hacer una petición con una sesión abierta antes del cambio.
  4. Entrar como `admin` (superadmin) en la empresa B con la IP excluida.
  5. Vaciar la lista.
- **Esperado:**
  - El paso 1 se rechaza con `ip_fuera_de_la_lista`: el administrador no se puede dejar fuera.
  - Desde otra IP el acceso se rechaza al abrir sesión **y** en cada petición posterior.
  - El superadmin no se ve afectado (vía de recuperación).
  - Quedan el cambio de política y los accesos rechazados en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-045 · Horario y días de acceso
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** Empresa B con zona horaria conocida. `ACCESS_HOURS_EXEMPT_ROLES` = `admin` (por defecto).
- **Pasos:**
  1. En Política → Acceso fijar un horario que excluya la hora actual (por ejemplo 02:00-03:00) y todos los días.
  2. Intentar entrar como `empleado.b` y como `admin.b`.
  3. Fijar un horario que cruce la medianoche e incluya la hora actual (por ejemplo 22:00-06:00 si es de noche) y repetir.
  4. Dejar el horario vacío.
- **Esperado:**
  - Un empleado fuera de horario no entra y ve un mensaje legible; el administrador (rol exento) sí.
  - El horario se evalúa en la zona horaria de la empresa y admite cruzar la medianoche.
  - Con el horario vacío, no hay restricción.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-046 · Países bloqueados y Geo-IP apagada
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** Empresa B. `GEOIP_LOOKUP_ENABLED` apagado (valor por defecto).
- **Pasos:**
  1. Abrir la pestaña de red del navegador y entrar varias veces.
  2. En Política → Acceso poner un código de país (por ejemplo `FR`) en «países bloqueados» y guardar.
  3. Entrar con la cabecera de país del proxy (si el entorno la envía, `CF-IPCountry: FR`) y sin ella.
- **Esperado:**
  - No hay ninguna petición del servidor a un servicio de geolocalización (la IP no sale de la instalación).
  - El bloqueo por país solo actúa si el país es conocido (cabecera de un proxy de confianza o Geo-IP activada); sin país conocido no bloquea.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-047 · El superadmin no se ve afectado por las políticas de acceso de la empresa
- **Ruta:** `/settings/organizations` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Empresa B con lista de IP, horario y MFA obligatorio configurados (UAT-SEG-023, UAT-SEG-044 y UAT-SEG-045).
- **Pasos:**
  1. Entrar como `admin` con una IP y a una hora que a `empleado.b` le están vetadas.
  2. Elegir la empresa B con motivo (UAT-SEG-065) y abrir sus proyectos.
  3. Usar «Entrar como» sobre `empleado.b` («Empresas de la plataforma»).
  4. Comprobar que `ENABLE_SUPERADMIN_BYPASS` está apagado: no existe forma de entrar como superadmin sin contraseña.
- **Esperado:**
  - El superadmin entra y trabaja (es la vía de recuperación si una empresa se deja fuera), pero solo dentro de la empresa elegida, con plazo, y queda registrado.
  - «Entrar como» muestra la franja permanente (UAT-ENT-044) y se audita en la empresa visitada.
  - No hay inicio de sesión por bypass; si se encendiera, el arranque avisa y cada uso quedaría como `SUPERADMIN_BYPASS_LOGIN`.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-048 · Alertas de seguridad al administrador
- **Ruta:** `Cabecera → campana` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** funcional
- **Precondición:** Empresa B con `SECURITY_ALERT_FAILED_LOGINS` bajado a un valor pequeño (por ejemplo 5) en la pestaña «Gobierno». `admin.b` con la campana abierta.
- **Pasos:**
  1. Provocar fallos de acceso de varias personas de B hasta superar el umbral en 15 minutos.
  2. Entrar con un usuario de B desde una IP nueva para esa persona.
  3. Desactivar el MFA de una persona (o restablecerlo, UAT-SEG-029) y cambiar la política.
  4. Bloquear una cuenta (UAT-SEG-004).
- **Esperado:**
  - El administrador recibe en la campana alertas de tipo seguridad: fallos masivos, IP nueva, MFA desactivado o restablecido, cambio de política y cuenta bloqueada.
  - Los textos están en el idioma del administrador (es/en/zh) y no llevan identificadores.
  - El panel «Seguridad» de Grafana (UAT-TRV-070) refleja los logins fallidos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-049 · Recertificación de accesos
- **Ruta:** `/settings/recertificacion` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un administrador (`admin` con la empresa de la demo elegida) abre una campaña de recertificación.
- **Pasos:**
  1. Como administrador, abrir la campaña desde Ajustes → Seguridad → Recertificación de accesos.
  2. Entrar como `ana.torres` (responsable) y abrir la misma sección.
  3. Decidir «mantener», «revocar» o «modificar» sobre elementos, primero sin comentario y luego con comentario.
  4. Entrar como `luis.vega` e intentar abrir `/settings/recertificacion`.
  5. El administrador cierra la campaña pidiendo que se desactiven los «revocar» y exporta CSV o JSON.
- **Esperado:**
  - Ana ve solo los elementos que le asignan (personas a su cargo); cada uno muestra rol, capacidades, MFA y último acceso, sin identificadores.
  - El comentario es obligatorio: sin él no se decide.
  - Luis no tiene la sección (la capacidad `seguridad.recertificar` es de admin, pm, team_lead y hr): 403 o pantalla de acceso denegado.
  - Al cerrar con la opción de desactivar, las cuentas «revocar» quedan desactivadas y sin sesiones.
  - La exportación y los cierres quedan auditados (`ACCESS_REVIEW_EXPORTED`).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-050 · Desactivación automática de cuentas inactivas
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** funcional
- **Precondición:** Empresa B. `ACCOUNT_INACTIVE_DISABLE_DAYS` a 0 (por defecto). Una cuenta creada hace más de ese plazo sin accesos (en la base de pruebas, retrasar su fecha de último acceso).
- **Pasos:**
  1. En la pestaña «Gobierno» poner `ACCOUNT_INACTIVE_DISABLE_DAYS` a 30 con motivo.
  2. Lanzar la tarea diaria `seguridad-de-cuentas-diario` (o esperar a su hora; ver 23_trabajos_de_fondo.md).
  3. Mirar la lista de usuarios y la auditoría.
- **Esperado:**
  - Las cuentas sin acceso en ese plazo se desactivan (`ACCOUNT_AUTO_DISABLED`); no se desactiva a superadmins ni a cuentas creadas dentro del plazo.
  - La tarea avisa también de contraseñas próximas a caducar y caduca dispositivos de confianza.
- **Resultado:** ☐ OK ☐ KO — notas:

## Aislamiento entre empresas

### UAT-SEG-051 · Por pantalla: la empresa A no ve nada de la B
- **Ruta:** `/projects`, `/tasks`, `/clients`, `/service-desk`, `/documents` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** UAT-SEG-001 hecho (datos «UAT-B …» en la empresa B). Luis es de la empresa A.
- **Pasos:**
  1. Como `luis.vega` abrir Proyectos y buscar «UAT-B» con el filtro de la tabla.
  2. Repetir en Tareas, Service Desk y Documentos. Como `ana.torres` (pm), repetir en Clientes.
  3. Abrir la búsqueda de columnas «Cliente» de un formulario de nuevo proyecto y buscar «UAT-B».
  4. Mirar los selectores de personas (asignar tarea, responsable) y comprobar que no salen `admin.b`, `empleado.b` ni `admin2.b`.
- **Esperado:**
  - Nada «UAT-B» aparece en ninguna lista, selector, filtro ni contador.
  - Los totales de las cabeceras («n proyectos») coinciden con las filas visibles de la empresa A.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-052 · Recíproco: la empresa B no ve nada de la A
- **Ruta:** `/projects`, `/clients` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** UAT-SEG-001 hecho. Nombre de un proyecto y de un cliente de A anotados.
- **Pasos:**
  1. Como `admin.b` abrir Proyectos y Clientes.
  2. Buscar los nombres de los proyectos y clientes de la demo (por ejemplo los anotados en UAT-SEG-001).
  3. Abrir Ajustes → Usuarios y mirar la lista de personas.
- **Esperado:**
  - La empresa B solo ve sus tres o cuatro personas y su único proyecto y cliente; nada de la demo.
  - La lista de usuarios no incluye a `luis.vega` ni a ninguno de A.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-053 · Búsqueda global y pantalla de búsqueda no cruzan empresas
- **Ruta:** `Cabecera → búsqueda (Ctrl/Cmd + K)` y `/search` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** UAT-SEG-001 hecho.
- **Pasos:**
  1. Como `ana.torres` abrir la búsqueda global y escribir «UAT-B».
  2. Pulsar «Ver todos los resultados» y revisar cada filtro por tipo.
  3. Como `admin.b`, buscar el nombre de un proyecto de la demo.
  4. Repetir la búsqueda en inglés y en chino.
- **Esperado:**
  - Aparece «Sin resultados para» en los dos sentidos, en todos los tipos (proyectos, tareas, tickets, personas, documentos).
  - El resultado no cambia con el idioma.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-054 · API: ids de la otra empresa no se leen
- **Ruta:** API de proyectos, tareas, clientes, tickets, facturas · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis en `jar_luis` y sesión de `admin.b` en `jar_b`.
- **Pasos:**
  1. Como `admin.b`, obtener el `id` del proyecto «UAT-B Proyecto secreto», de la tarea, del cliente y del ticket: `curl -s -b jar_b $BASE/api/v1/projects` (y `/tasks`, `/clients`, `/sd/tickets`), copiar cada `id`.
  2. Como Luis, pedir cada uno: `curl -s -i -b jar_luis $BASE/api/v1/projects/<ID_B>` (y las demás rutas de detalle).
  3. Probar también con un `id` inexistente (`00000000-0000-0000-0000-000000000000`) y comparar la respuesta.
  4. Hacer la prueba inversa con un `id` de la empresa A desde `jar_b`.
- **Esperado:**
  - Los `id` de B devuelven 404, **idéntico** al de un `id` inexistente, y no 403 ni 200: no se revela que existan.
  - El cuerpo no contiene ningún dato de la fila (nombre, importes, descripción).
  - La prueba inversa da el mismo resultado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-055 · API: no se pueden modificar ni borrar filas de la otra empresa
- **Ruta:** API de proyectos, tareas, clientes, documentos · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Los `id` de UAT-SEG-054. Sesión de Ana en `jar_ana`.
- **Pasos:**
  1. `curl -s -i -b jar_ana -c jar_ana -H "$ORIGEN" -H "Content-Type: application/json" -X PATCH -d '{"name":"hackeado"}' $BASE/api/v1/projects/<ID_B>` (y `PUT`/`DELETE`).
  2. Repetir con tareas y clientes de B.
  3. Como `admin.b`, mirar que los datos de B están intactos.
- **Esperado:**
  - Cada petición devuelve 404 y no se cambia ni se borra nada en B.
  - No queda ninguna entrada de auditoría en B con acciones de Ana; el intento puede quedar como acceso denegado en la auditoría de A.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-056 · API: el cuerpo con la empresa de otra no cambia de empresa la fila
- **Ruta:** `POST /api/v1/projects` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** El `id` de la empresa B (copiar `id` de `/api/v1/organizations` como superadmin o desde la respuesta de `admin.b` en `/api/v1/auth/me`).
- **Pasos:**
  1. Como Ana crear un proyecto enviando también `"organization_id":"<ID de la empresa B>"` en el cuerpo.
  2. Intentar mover un proyecto propio a B con `PATCH … {"organization_id":"<ID de B>"}`.
  3. Mirar el proyecto en B (como `admin.b`) y en A (como Ana).
- **Esperado:**
  - El servidor rechaza la operación o ignora el campo, pero **nunca** crea o mueve la fila a B: no aparece en B en ningún caso.
  - Si se rechaza, el error no filtra el nombre de la tabla ni del identificador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-057 · API: filtros y relaciones con ids de la otra empresa
- **Ruta:** API de tareas, imputaciones, tickets · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** `id` del proyecto de B (UAT-SEG-054).
- **Pasos:**
  1. `curl -s -b jar_luis "$BASE/api/v1/tasks?project_id=<ID_B>"`.
  2. Crear una tarea de A con `"project_id":"<ID_B>"` y una imputación a ese proyecto.
  3. Asignar un ticket de A a un `user_id` de `empleado.b`.
- **Esperado:**
  - El filtro devuelve lista vacía; las escrituras con referencias a B se rechazan (404 o 409 `datos_relacionados_no_validos`, sin el texto de la base) y no se crea ninguna fila enlazada.
  - Ninguna respuesta contiene datos de B.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-058 · Exportaciones solo con datos de la propia empresa
- **Ruta:** `/exports`, `/projects`, `/tasks` (Exportar Excel) · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Datos «UAT-B» en la empresa B y marcas «UAT-A» creadas por Ana en A (un proyecto «UAT-A Proyecto» y una tarea).
- **Pasos:**
  1. Como Ana, en Exportaciones descargar el CSV de proyectos y el de imputaciones; en Proyectos y Tareas pulsar «Exportar Excel».
  2. Abrir los ficheros y buscar «UAT-B».
  3. Como `admin.b` descargar los mismos y buscar «UAT-A».
  4. Como Ana pedir la exportación de toda la empresa (`GET /api/v1/organizations/<ID>/export`).
- **Esperado:**
  - Ningún fichero de A contiene «UAT-B» y al revés.
  - La exportación completa de empresa es solo de superadmin: Ana recibe 403.
  - Cada exportación queda en la auditoría (`EXPORT`) con filas y usuario.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-059 · Ficheros y documentos de otra empresa
- **Ruta:** `/documents` y `GET /api/v1/documents/file/{id}` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** «UAT-B-confidencial.pdf» subido en la empresa B; su `id` (de `admin.b`).
- **Pasos:**
  1. Como Luis, pedir `GET /api/v1/documents/file/<ID_B>`, `GET /api/v1/documents/<ID_B>/preview` y `…/descarga-marcada`.
  2. Subir un fichero con nombre `a./../../../../x.pdf` a Documentos en A y mirar dónde queda.
  3. Intentar abrir `$BASE/uploads/` y `$BASE/backups/`.
- **Esperado:**
  - Las peticiones del paso 1 dan 404; no sale el contenido ni el nombre del fichero.
  - El nombre con `..` se sanea y el fichero queda en la ruta de su empresa; no escribe fuera de ella ni pisa otro.
  - `/uploads/` y `/backups/` responden 404 (no hay servidor de ficheros público).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-060 · Tiempo real: avisos y WebSockets no cruzan empresas
- **Ruta:** `Cabecera → campana`, `/ws/notifications` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** `luis.vega` (A) y `empleado.b` (B) con la campana abierta en dos navegadores.
- **Pasos:**
  1. En A, que `ana.torres` asigne una tarea a Luis; en B, que `admin.b` asigne otra a `empleado.b`.
  2. Mirar las dos campanas.
  3. Como Luis, `curl -s -i -b jar_luis $BASE/api/v1/ws/notifications/stats`.
  4. Como `admin` (superadmin), el mismo comando.
- **Esperado:**
  - Cada persona recibe solo sus avisos; nada de la otra empresa.
  - Luis recibe 403 `solo_superadmin` en las estadísticas de conexiones; el superadmin sí las ve.
  - Un ticket de WebSocket de A no abre canales de B.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-061 · Cambiar de empresa o salir vacía lo de la empresa anterior
- **Ruta:** `Cabecera (selector de empresa)` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Una persona con pertenencia en A y en B (como `admin` en «Empresas de la plataforma» → «Asignar usuario» añadir a `luis.vega` a la empresa B) e instalación en modo «correo y selector». Ver UAT-ENT-069.
- **Pasos:**
  1. Como Luis, abrir Proyectos en A y anotar los proyectos.
  2. Cambiar a B con el selector y mirar Proyectos.
  3. Pulsar el botón «Atrás» del navegador y comprobar el contenido de la pantalla.
  4. Cerrar sesión y pulsar «Atrás».
  5. En las herramientas del navegador, Aplicación, buscar copias de la empresa A en el almacenamiento local, IndexedDB y la caché del service worker.
- **Esperado:**
  - Tras el cambio solo hay datos de B y no hay parpadeo de datos de A.
  - «Atrás» no deja ver datos de la sesión o empresa anterior.
  - El service worker no guarda respuestas de `/api/` y el almacenamiento local de la persona (cola offline, cuaderno) se limpia al salir y al cambiar de empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-062 · Únicos por empresa: los mismos códigos conviven
- **Ruta:** `/clients`, `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** UAT-SEG-001 hecho.
- **Pasos:**
  1. Como `admin.b` crear un cliente con el mismo nombre que uno de la demo y un proyecto con el mismo código que uno de A (si el código lo genera el sistema, comprobar que ambos empiezan su numeración).
  2. Como Ana, comprobar su lista.
  3. Crear en B una persona con el mismo correo que otra de A (`luis.vega@example.com`).
- **Esperado:**
  - Los nombres y códigos repetidos entre empresas se aceptan; dentro de una misma empresa se rechazan con un mensaje claro (duplicado).
  - La numeración de documentos y tickets de B empieza en su propia secuencia.
  - El correo repetido entre empresas se acepta en B; en la misma empresa se rechaza con 409 (no un 500).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-063 · Identificadores externos: una empresa no puede reclamar el de otra
- **Ruta:** `/settings/integraciones` (Credenciales) · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** La empresa A (administrador de la demo) tiene declarada una dirección de soporte (`SD_INBOUND_ADDRESS`) o un dominio propio del portal.
- **Pasos:**
  1. En Configuración → Integraciones → Credenciales mirar el bloque «Identificadores que enrutan datos hacia la empresa».
  2. Como `admin.b`, intentar guardar la misma dirección de soporte que A.
  3. Mirar el estado de verificación de los identificadores de A.
- **Esperado:**
  - B recibe 409 `identificador_ya_reclamado` sin decir qué empresa lo tiene.
  - Cada identificador muestra su estado (verificado o no) y, si otra empresa declara el mismo, un aviso rojo con a quién se entrega hoy; nunca ids.
  - Un identificador declarado por dos empresas solo va a la que lo ha verificado; si no, a ninguna.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-064 · El superadmin necesita elegir empresa para ver datos
- **Ruta:** `GET /api/v1/projects` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Sesión de `admin` en `jar_admin` **sin** haber elegido empresa.
- **Pasos:**
  1. `curl -s -i -b jar_admin $BASE/api/v1/projects` y `…/tasks`, `…/clients`.
  2. En la web, abrir `/projects` sin empresa elegida.
  3. Abrir una ruta de plataforma: `curl -s -b jar_admin $BASE/api/v1/organizations`.
- **Esperado:**
  - Las rutas de datos responden 409 `empresa_requerida` («Elige una empresa para ver o cambiar sus datos»); en la web se abre la ventana para elegir empresa.
  - Las rutas de plataforma (lista de empresas, perfil, MFA, sesiones) funcionan sin elegir.
  - No se elige empresa por él.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-065 · El superadmin elige empresa con motivo y plazo, y queda rastro en las dos cadenas
- **Ruta:** `Cabecera (selector de empresa)` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Sesión de `admin`. Ver UAT-ENT-071. Empresa B con la demo mínima.
- **Pasos:**
  1. Abrir el selector de empresa de plataforma, elegir «Empresa B UAT», dejar el motivo vacío y confirmar.
  2. Repetir con un motivo de menos de 3 caracteres y luego con un motivo válido y 5 minutos de duración.
  3. Mirar la franja fija de la parte superior; navegar por Proyectos y Clientes.
  4. Como `admin.b` abrir la auditoría de la empresa B y buscar las entradas del superadmin.
  5. Como `admin` (sin empresa) mirar la auditoría de la plataforma.
  6. Pulsar «Salir» en la franja.
- **Esperado:**
  - Sin motivo o con un motivo de menos de 3 caracteres: 422 `motivo_obligatorio`.
  - Con motivo válido: franja «Estás viendo la empresa X hasta las HH:MM» con «Cambiar» y «Salir»; ve solo los datos de B, con su identidad propia (lo que crea queda a su nombre).
  - La elección queda como `SUPERADMIN_EMPRESA_ELEGIDA` **en las dos cadenas** (la de B, visible a su administración, y la de la plataforma), con motivo, minutos y caducidad; la salida como `SUPERADMIN_EMPRESA_SALIDA`.
  - Al volver a elegir otra empresa se cierra la anterior (`cambio`).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-066 · La elección del superadmin caduca y sus lecturas quedan agregadas
- **Ruta:** `Cabecera (selector de empresa)` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Elección de empresa B con 5 minutos de plazo (UAT-SEG-065).
- **Pasos:**
  1. Navegar por varias pantallas de B (Proyectos, Tareas, Clientes) y recargarlas varias veces.
  2. Esperar a que pase el plazo y lanzar cualquier petición de datos.
  3. Como `admin.b`, abrir la auditoría de B pasada la hora (la entrada agregada se vuelca al cerrar la franja, cada 15 minutos).
- **Esperado:**
  - Tras el plazo la primera petición recibe 409 y la pantalla vuelve a pedir la elección; queda `SUPERADMIN_EMPRESA_CADUCADA`.
  - En la auditoría de B hay **una** entrada `SUPERADMIN_READ` por franja y grupo de ruta con el recuento (no una por petición); el sondeo de la interfaz (notificaciones, contadores) no la llena.
  - Las escrituras del superadmin van además a `SUPERADMIN_ACTION` con la empresa en los metadatos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-067 · Aislamiento de una clave de API y de un enlace «Entrar como»
- **Ruta:** `/settings/organizations` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Superadmin con una clave de API creada en la empresa A (Ajustes → Claves de API de la empresa; ver 22_integraciones_y_api.md).
- **Pasos:**
  1. Con la clave: `curl -s -H "X-API-Key: <clave>" $BASE/api/v1/projects` (debe ver A) y con otra ruta de B.
  2. Pedir elegir empresa con la clave: `curl -s -i -H "X-API-Key: <clave>" -H "$ORIGEN" -H "Content-Type: application/json" -d '{"organization_id":"<ID_B>","motivo":"prueba"}' $BASE/api/v1/plataforma/acceso-empresa`.
  3. «Entrar como» `empleado.b` desde «Empresas de la plataforma» con un motivo y comprobar que solo se ve la empresa B.
- **Esperado:**
  - La clave solo trabaja en la empresa en la que se creó; en las demás 409 o sin datos.
  - La elección de empresa con una clave de API responde 409 `acceso_superadmin_sin_sesion`.
  - «Entrar como» requiere motivo, queda auditado en la empresa visitada y muestra el aviso permanente (UAT-ENT-044).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-068 · RLS en PostgreSQL: el rol de aplicación no se salta el aislamiento
- **Ruta:** Base de datos de la aplicación de pruebas · **Rol:** responsable del UAT (acceso a la base) · **Tipo:** seguridad
- **Precondición:** Aplicación levantada con `setup` (PostgreSQL en Docker; contenedor `contecflow-postgres`). Se conoce el usuario de la aplicación (rol de aplicación, no el dueño del esquema).
- **Pasos:**
  1. Entrar con el rol de aplicación: `docker exec -it contecflow-postgres psql -U <rol de aplicación> -d <base>`.
  2. Ejecutar `select rolsuper, rolbypassrls from pg_roles where rolname = current_user;`.
  3. Ejecutar `select count(*) from projects;` sin fijar ninguna empresa.
  4. Ejecutar `select set_config('app.tenant','<ID de la empresa A>',false); select count(*), count(distinct organization_id) from projects;`.
  5. Ejecutar `select tablename from pg_tables t where schemaname='public' and exists(select 1 from information_schema.columns c where c.table_name=t.tablename and c.column_name='organization_id') and not rowsecurity;` (tablas con empresa sin RLS).
- **Esperado:**
  - El rol de aplicación no es superusuario y `rolbypassrls` es `f`.
  - Sin `app.tenant`, el recuento es 0.
  - Con la empresa A, solo salen filas de una empresa (`count(distinct organization_id)` = 1).
  - El último comando devuelve cero filas (toda tabla con empresa tiene RLS).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-069 · RLS: no se escribe en la empresa de otra aunque se escape del ORM
- **Ruta:** Base de datos de la aplicación de pruebas · **Rol:** responsable del UAT (acceso a la base) · **Tipo:** seguridad
- **Precondición:** Los pasos de UAT-SEG-068. Los `id` de las empresas A y B.
- **Pasos:**
  1. Con el rol de aplicación y `app.tenant` de A, ejecutar `update projects set name='x' where organization_id = '<ID de B>';`.
  2. Ejecutar `delete from projects where organization_id = '<ID de B>';`.
  3. Ejecutar un `insert` en `projects` con `organization_id` de B y los campos obligatorios.
- **Esperado:**
  - El UPDATE y el DELETE afectan a 0 filas.
  - El INSERT falla con un error de política de seguridad de filas.
  - Los datos de B siguen intactos (comprobar con `admin.b`).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-070 · Rutas anónimas: cada una exige su credencial
- **Ruta:** API sin sesión (webhooks, formularios públicos, SCIM, estado) · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** Ninguna.
- **Pasos:**
  1. Webhook sin firma: `curl -s -i -H "Content-Type: application/json" -d '{}' $BASE/api/v1/sd/multichannel/inbound/sms` y `…/invoices/stripe/webhook`.
  2. Formulario público con token inventado: `curl -s -i $BASE/api/v1/forms/public/token-que-no-existe`.
  3. SCIM sin token y con el token de una empresa en la ruta de otra: `curl -s -i -H "Authorization: Bearer <token SCIM de A>" $BASE/api/v1/scim/v2/<ID_B>/Users`.
  4. Enlace de decisión por correo manipulado: `curl -s -i "$BASE/api/v1/approvals/email-decision?token=falso"`.
  5. Página de estado pública: `curl -s "$BASE/api/v1/sd/status-page?org=uat-b"`.
- **Esperado:**
  - Cada ruta rechaza lo que no trae su credencial (401, 403 o 404 según el caso) con el **mismo** mensaje para token no válido, sin revelar si el token existió.
  - El token SCIM de una empresa en la ruta de otra da 403.
  - La página de estado solo muestra lo que la empresa marcó como público.
  - Una ruta anónima nunca devuelve datos de una empresa distinta de la de su credencial.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-071 · El inicio de sesión del portal no revela empresas
- **Ruta:** `/portal` · **Rol:** Contacto de cliente (pedro.garcia@acme.example.com) · **Tipo:** seguridad
- **Precondición:** El mismo correo de contacto dado de alta en dos empresas con contraseñas distintas (crear un contacto con acceso al portal en B con el mismo correo).
- **Pasos:**
  1. Entrar en el portal con ese correo y la contraseña de A, sin indicar empresa.
  2. Entrar con una contraseña que no vale en ninguna.
  3. Entrar con una empresa elegida donde la contraseña no vale.
- **Esperado:**
  - Si la contraseña vale en varias empresas activas, el portal ofrece **solo esas** (por nombre, nunca por id) y no revela las empresas donde no vale.
  - Contraseña inválida o empresa donde no vale: el mismo mensaje de credenciales incorrectas que una contraseña mala.
  - Queda `PORTAL_LOGIN_EMPRESA_ELEGIDA` en la auditoría de la empresa cuando se elige; el token del portal es de una sola cuenta de una sola empresa.
  - El flujo completo del portal está en 20_portales_externos.md.
- **Resultado:** ☐ OK ☐ KO — notas:

## CSRF, CORS, cabeceras, errores y límites

### UAT-SEG-072 · CSRF: una escritura con cookie y sin origen se rechaza
- **Ruta:** `POST /api/v1/tasks` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis en `jar_luis` (cookies `access_token` y `refresh_token`).
- **Pasos:**
  1. `curl -s -i -b jar_luis -H "Content-Type: application/json" -d '{"title":"csrf prueba"}' $BASE/api/v1/tasks` (sin cabecera `Origin` ni `Referer`).
  2. Repetir con `-H "Referer: http://localhost:8080/tasks"` en lugar de Origin.
  3. Mirar el log de la API.
- **Esperado:**
  - El paso 1 devuelve 403 con `{"detail": "CSRF protection: missing Origin/Referer header"}`.
  - El paso 2, con un `Referer` del origen permitido, se acepta (no es CSRF) y responde por su propia lógica.
  - El log anota «CSRF block» con el método y la ruta, sin datos personales.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-073 · CSRF: un origen ajeno se rechaza
- **Ruta:** `POST /api/v1/tasks` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis en `jar_luis`.
- **Pasos:**
  1. `curl -s -i -b jar_luis -H "Origin: https://atacante.example" -H "Content-Type: application/json" -d '{"title":"csrf prueba"}' $BASE/api/v1/tasks`.
  2. Repetir con `PUT`, `PATCH` y `DELETE` sobre una tarea de Luis.
  3. Comprobar que la tarea «csrf prueba» no se ha creado (Tareas).
  4. Repetir con el origen válido `-H "$ORIGEN"`.
- **Esperado:**
  - Cada método con origen ajeno devuelve 403 `{"detail": "CSRF protection: origin not allowed"}` y no cambia nada.
  - Con el origen de la web, funciona.
  - La comprobación de origen vale también para la cookie del portal de clientes.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-074 · CSRF: lo que no es vulnerable ni lo exento se comporta como debe
- **Ruta:** API general · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis. El `access_token` copiado de la cookie.
- **Pasos:**
  1. Petición con `Authorization: Bearer <token>`, sin cookie y sin `Origin`: `curl -s -i -H "Authorization: Bearer <token>" -H "Content-Type: application/json" -d '{"title":"bearer"}' $BASE/api/v1/tasks`.
  2. Un GET con cookie y sin `Origin`.
  3. Un webhook exento con firma inválida: `curl -s -i -X POST $BASE/api/v1/webhooks/fire/x`.
- **Esperado:**
  - La petición solo con cabecera `Authorization` no pasa por la comprobación de origen (no es vulnerable a CSRF) y se atiende.
  - Los GET (métodos seguros) no se comprueban.
  - Los webhooks exentos se autentican por su firma: responden 401/403/404 por la firma o el token, **no** por CSRF.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-075 · CSRF: doble envío (si está activado)
- **Ruta:** API general · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Instalación con `CSRF_DOUBLE_SUBMIT=1` (si no está, anotar «No aplica»).
- **Pasos:**
  1. Una escritura con cookies y origen válido, sin cabecera `X-CSRF-Token`.
  2. Con cabecera distinta de la cookie `csrf_token`.
  3. Con la cabecera igual a la cookie.
- **Esperado:**
  - Sin cabecera: 403 «CSRF protection: missing csrf token».
  - Con cabecera distinta: 403 «CSRF protection: csrf token mismatch».
  - Con cabecera igual: se atiende.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-076 · CORS: el origen permitido recibe sus cabeceras
- **Ruta:** API general · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** `ALLOWED_ORIGINS` incluye `http://localhost:8080`.
- **Pasos:**
  1. `curl -s -i -X OPTIONS -H "Origin: http://localhost:8080" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: Content-Type,X-Idioma" $BASE/api/v1/auth/login`.
  2. `curl -s -i -H "Origin: http://localhost:8080" $BASE/api/v1/auth/entry-config`.
- **Esperado:**
  - La respuesta lleva `Access-Control-Allow-Origin: http://localhost:8080` y `Access-Control-Allow-Credentials: true`.
  - Los métodos permitidos son GET, POST, PUT, PATCH, DELETE y OPTIONS, y las cabeceras permitidas incluyen `Content-Type`, `Authorization`, `X-Request-ID`, `X-Requested-With` y `X-Idioma`.
  - Se exponen `Content-Disposition` y `X-Marca-De-Agua`.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-077 · CORS: un origen ajeno no recibe permiso
- **Ruta:** API general · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** Ninguna.
- **Pasos:**
  1. `curl -s -i -X OPTIONS -H "Origin: https://atacante.example" -H "Access-Control-Request-Method: GET" $BASE/api/v1/auth/me`.
  2. `curl -s -i -H "Origin: https://atacante.example" $BASE/api/v1/auth/entry-config`.
  3. Desde la consola de una página de otro origen (o `file://`) hacer `fetch('http://localhost:8080/api/v1/auth/me', {credentials:'include'})`.
- **Esperado:**
  - Ninguna respuesta lleva `Access-Control-Allow-Origin` con el origen ajeno ni `*` con credenciales.
  - El `fetch` desde el otro origen falla por CORS en el navegador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-078 · CORS abierto solo donde debe: formularios públicos y página de estado
- **Ruta:** `/api/v1/forms/public/{token}`, `/api/v1/sd/status-page` · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** Un formulario público activo (Configuración → Portal → Formularios públicos) y la página de estado habilitada.
- **Pasos:**
  1. `curl -s -i -H "Origin: https://web-del-cliente.example" $BASE/api/v1/forms/public/<token>`.
  2. La petición previa (`OPTIONS`) de un widget en otro origen sobre la misma ruta.
  3. Lo mismo sobre `/api/v1/projects`.
- **Esperado:**
  - Las rutas públicas de widgets responden con CORS abierto (`Access-Control-Allow-Origin` permisivo) y no llevan credenciales.
  - La ruta de datos de proyectos **no** lo hace.
  - Las respuestas públicas no incluyen datos privados de la empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-079 · Cabeceras de seguridad de la API
- **Ruta:** `GET /api/v1/auth/entry-config` · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** Ninguna.
- **Pasos:**
  1. `curl -s -I $BASE/api/v1/auth/entry-config` y anotar todas las cabeceras.
  2. Repetir con `curl -s -I $BASE/api/v1/documents/file/00000000-0000-0000-0000-000000000000` (aunque dé 401/404).
- **Esperado:**
  - `X-Content-Type-Options: nosniff` y `X-Frame-Options: DENY` (en las rutas de fichero de documentos, `SAMEORIGIN`).
  - `Content-Security-Policy` con `default-src 'self'`, `script-src 'self'` (sin `unsafe-inline` ni `unsafe-eval`), `frame-src 'self' blob:`, `frame-ancestors 'none'` (`'self'` en las rutas de fichero de documentos), `object-src 'none'`, `base-uri 'self'` y `form-action 'self'`.
  - `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(self), geolocation=()`, `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Resource-Policy: same-origin` y `X-Permitted-Cross-Domain-Policies: none`.
  - No hay cabecera que revele el número de versión exacto de la aplicación (solo `x-api-version: 1`).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-080 · La CSP permite la vista previa de documentos y nada más
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Un documento PDF y una imagen en Documentos. Consola del navegador abierta.
- **Pasos:**
  1. Abrir la vista previa del PDF y de la imagen.
  2. Mirar la consola en busca de «Refused to frame» o «Content Security Policy».
  3. En la consola ejecutar `document.body.insertAdjacentHTML('beforeend','<iframe src="https://example.com"></iframe>')` y `fetch('https://example.com')`.
- **Esperado:**
  - La vista previa se ve (el `<iframe>` con URL `blob:` está permitido por `frame-src 'self' blob:`) y no hay errores de CSP.
  - El iframe a un sitio externo y el `fetch` a otro origen los bloquea la política (errores de CSP en consola).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-081 · Cabeceras de la web y HSTS solo en producción
- **Ruta:** `GET /` (nginx) · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** Ninguna. El caso HSTS se prueba en la instalación de staging o producción.
- **Pasos:**
  1. `curl -s -I $BASE/` y `curl -s -I $BASE/assets/<un fichero con hash>`.
  2. En producción, `curl -s -I https://<dominio>/api/v1/auth/entry-config`.
- **Esperado:**
  - La web lleva una CSP que permite solo lo que la aplicación usa (`connect-src 'self'`, `font-src 'self' data:`, `form-action 'self'`); las tipografías salen del propio host.
  - `index.html` sin caché; los ficheros de `/assets/` con `Cache-Control: public, max-age=31536000, immutable`.
  - `Strict-Transport-Security: max-age=31536000; includeSubDomains; preload` solo en producción; en la aplicación de pruebas por HTTP no aparece.
  - Las cookies de sesión llevan `Secure` en staging y producción.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-082 · Documentación de la API, métricas y ficheros sensibles no son públicos
- **Ruta:** `/docs`, `/openapi.json`, `/metrics`, `/.env`, `/.git/config` · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** Instalación en modo producción (en desarrollo, `/api/v1/docs` sí existe).
- **Pasos:**
  1. `curl -s -o /dev/null -w "%{http_code}\n"` sobre `$BASE/docs`, `/redoc`, `/openapi.json`, `/api/v1/openapi.json`, `/metrics`, `/.env`, `/.git/config`, `/uploads/`, `/backups/`.
  2. `curl -s -i $BASE/metrics` y, si se tiene el token de métricas, con `-H "Authorization: Bearer <METRICS_AUTH_TOKEN>"` en la red interna.
- **Esperado:**
  - Todas devuelven 404 desde el exterior (nginx no publica `/metrics`; en la API sin token responde 401).
  - Ninguna respuesta muestra rutas internas, variables ni contenido del repositorio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-083 · Errores sin trazas ni datos internos
- **Ruta:** API general · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis.
- **Pasos:**
  1. Cuerpo JSON mal formado: `curl -s -i -b jar_luis -H "$ORIGEN" -H "Content-Type: application/json" -d '{"title":' $BASE/api/v1/tasks`.
  2. Referencia a una fila que no existe: crear una tarea con `"project_id":"00000000-0000-0000-0000-000000000000"`.
  3. Ruta que no existe (`/api/v1/no-existe`) y método no permitido (`DELETE /api/v1/auth/login`).
  4. Provocar un error del servidor (con el servicio de base de datos de pruebas parado en un entorno aislado) y mirar el cuerpo.
- **Esperado:**
  - JSON mal formado: 422 con `code` `validacion`, sin trazas.
  - Clave ajena inexistente: 409 `datos_relacionados_no_validos` sin el texto de la base de datos (tablas, restricciones).
  - 404 y 405 con mensaje breve; un 500 solo dice «Internal Server Error» (sin traza, ruta de fichero ni consulta SQL).
  - En la web, los errores salen como aviso legible (nunca un volcado técnico).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-084 · Los errores de validación no devuelven el valor enviado
- **Ruta:** `POST /api/v1/auth/login` · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** Ninguna.
- **Pasos:**
  1. Enviar el login con un cuerpo inválido que incluya una contraseña: `curl -s -i -H "$ORIGEN" -H "Content-Type: application/json" -d '{"username":123,"password":"MiClaveSecreta!"}' $BASE/api/v1/auth/login`.
  2. Buscar en la respuesta el texto «MiClaveSecreta».
- **Esperado:**
  - 422 con `code` `validacion` y `params.errores` con `campo` y `tipo` normalizados.
  - La respuesta **no** contiene el valor enviado (no hay campo `input`), así que una contraseña no se devuelve nunca.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-085 · Límite por defecto de peticiones
- **Ruta:** API general · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** `RATE_LIMIT_DEFAULT` en 200/minuto (valor por defecto). Hacer la prueba en un entorno aislado.
- **Pasos:**
  1. Lanzar 250 peticiones seguidas en menos de un minuto: `for i in $(seq 1 250); do curl -s -o /dev/null -w "%{http_code}\n" -b jar_luis $BASE/api/v1/auth/me; done | sort | uniq -c`.
  2. Esperar un minuto y repetir una.
  3. Repetir las 250 desde una sesión de otra persona (`jar_ana`) a la vez.
- **Esperado:**
  - Pasadas 200 peticiones por minuto, el resto devuelve 429.
  - El límite es por persona (con su sesión) o por IP si no hay sesión: la sesión de Ana no se ve afectada por la de Luis.
  - A los 60 s vuelve a responder 200.
  - La web, ante un 429, muestra un aviso legible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-086 · Límites propios de las rutas sensibles
- **Ruta:** `POST /api/v1/mis-datos/solicitudes`, `/api/v1/auth/password/forgot`, `/api/v1/auth/change-password` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis.
- **Pasos:**
  1. Lanzar seis solicitudes seguidas de derechos RGPD: `POST …/mis-datos/solicitudes` con `{"request_type":"access"}` (la ruta exacta es la del perfil; ver el registro de red al pulsar «Pedir»).
  2. Seis intentos de cambio de contraseña en un minuto.
  3. Doce descargas de copia en un minuto (`GET …/solicitudes/<id>/copia`, límite 10/minuto).
- **Esperado:**
  - Cada ruta responde 429 al pasar su propio límite (5/min las solicitudes y los cambios, 10/min las copias), aunque no se haya llegado al límite general.
  - Las solicitudes aceptadas antes del límite quedan registradas (y se deben cerrar después, UAT-SEG-121).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-087 · Tamaño máximo del cuerpo
- **Ruta:** API general · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** `MAX_REQUEST_BODY_MB` en 110 (valor por defecto). Hacerlo en la aplicación de pruebas.
- **Pasos:**
  1. Crear un fichero de 120 MB: `head -c 125829120 /dev/zero > grande.bin`.
  2. Subirlo: `curl -s -i -b jar_luis -H "$ORIGEN" -F "file=@grande.bin" $BASE/api/v1/documents/upload` (usar la ruta de subida real que muestre la pantalla de Documentos).
  3. Subirlo con `Transfer-Encoding: chunked` y sin `Content-Length`.
- **Esperado:**
  - 413 con `code` `cuerpo_demasiado_grande` sin leer el cuerpo entero; también si la cabecera de tamaño miente (se corta al pasar el tope).
  - La pantalla de Documentos muestra un mensaje de fichero demasiado grande, sin trazas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-088 · Tope de longitud en los textos de entrada
- **Ruta:** `POST /api/v1/risks`, formularios de la web · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Sesión de Ana en `jar_ana`.
- **Pasos:**
  1. Crear un riesgo con un título de 5000 caracteres: `python -c "print('a'*5000)"` dentro del JSON.
  2. Crear un riesgo con una descripción de 200000 caracteres.
  3. En la pantalla de Riesgos, pegar un título larguísimo en el campo y guardar.
- **Esperado:**
  - 422 `validacion` con `params.errores[]` de `tipo: longitud_maxima` y `max`, **no** un 500 «value too long for type…» de la base.
  - El valor enviado no vuelve en la respuesta.
  - El formulario marca el campo con un mensaje traducido.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-089 · Subidas: tipo falso, nombre peligroso y límite de tamaño por perfil
- **Ruta:** `/documents`, `/expenses`, `/absences` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis. Ficheros de prueba: `falso.pdf` que en realidad es un ejecutable (`cp /bin/ls falso.pdf`), `evil.html` con un `<script>` y `evil.svg` con script.
- **Pasos:**
  1. Subir `falso.pdf`, `evil.html` y `evil.svg` en Documentos y como justificante de un gasto.
  2. Subir un PDF válido con el nombre `a./../x.pdf`.
  3. Abrir los ficheros aceptados desde la web y comprobar que no se ejecuta ningún script.
- **Esperado:**
  - Los ficheros cuyo contenido no coincide con su tipo (bytes mágicos) o cuyo tipo está prohibido se rechazan antes de procesarse, con un mensaje legible.
  - El nombre peligroso se limpia; no se escribe fuera de la carpeta de la empresa.
  - Ningún fichero subido ejecuta código al abrirlo (la web los sirve con tipo de contenido seguro y `nosniff`).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-090 · Las exportaciones no ejecutan fórmulas
- **Ruta:** `/projects` → «Exportar Excel» · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Sesión de Ana.
- **Pasos:**
  1. Crear un proyecto llamado `=HYPERLINK("http://atacante.example","clic")` y otro `+1+1`, `-2+3` y `@SUM(A1)`.
  2. Exportar la lista a Excel y el CSV de proyectos (Exportaciones).
  3. Abrir los ficheros en una hoja de cálculo.
- **Esperado:**
  - Los nombres que empiezan por `=`, `+`, `-` o `@` salen como texto (con una comilla simple delante) y no se evalúan como fórmula.
  - Los números, también los negativos, siguen siendo números.
  - Borrar los proyectos de prueba al terminar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-091 · Llamadas salientes: no se puede apuntar a la red interna (SSRF)
- **Ruta:** `/settings/integraciones` (webhooks, proveedores de IA) · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** Empresa B.
- **Pasos:**
  1. En Configuración → Integraciones (Webhooks) crear un webhook saliente con las direcciones `http://127.0.0.1:8000/`, `http://localhost/`, `http://169.254.169.254/latest/meta-data/` y `https://usuario:clave@example.com/`.
  2. En Configuración → Hub de IA añadir un proveedor con `api_base_url` en `http://10.0.0.5/` y pulsar la prueba de conexión.
  3. Guardar una credencial de integración con un campo de URL apuntando a la red interna.
- **Esperado:**
  - Cada dirección se rechaza **al guardar** (y al probar) con un mensaje claro; no se llega a emitir la petición.
  - Una dirección pública con HTTPS (por ejemplo `https://example.com/hook`) sí se acepta.
  - Las salidas bloqueadas quedan en el registro con el motivo y nunca con el secreto.
- **Resultado:** ☐ OK ☐ KO — notas:

## Autorización: capacidades, ABAC, GRC y segregación de funciones

### UAT-SEG-092 · Las guardas por capacidad devuelven 403 a quien no la tiene
- **Ruta:** API de finanzas, ajustes, gobierno · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis. La matriz está en 01_roles_y_accesos.md.
- **Pasos:**
  1. `curl -s -i -b jar_luis $BASE/api/v1/clients` (finanzas), `…/invoices`, `…/abac/policies`, `…/security/policy`, `…/cifrado/claves`, `…/security-observability/soc/events`, `…/rate-cards`.
  2. Probar una escritura con rol de dirección: `curl -s -i -b jar_luis -H "$ORIGEN" -H "Content-Type: application/json" -X PUT -d '{}' $BASE/api/v1/clasificacion/niveles/interno`.
  3. Repetir con `ana.torres` (pm) en las que son solo de dirección (`/cifrado/claves`, `/abac/policies`).
- **Esperado:**
  - Cada petición devuelve 403 con `code` `capacidad_requerida` y el texto de la capacidad en el idioma de la persona; no hay 200 con lista vacía ni 500.
  - Ana (pm) recibe 403 en las que son solo de administración y 200 en las de su rol.
  - Lo mismo se aplica con `GET`, `POST`, `PUT`, `PATCH` y `DELETE`; ninguna ruta de escritura queda sin guarda.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-093 · Cada rol llega solo hasta donde le corresponde
- **Ruta:** pantallas de la matriz · **Rol:** hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** Sesión de RRHH. Matriz en 01_roles_y_accesos.md.
- **Pasos:**
  1. Como `rrhh` escribir en el navegador `/finance-dashboard`, `/projects-dashboard` y `/risks`.
  2. Abrir `/team-dashboard` y `/capacity`.
  3. Con la consola, `fetch('/api/v1/profitability')`.
- **Esperado:**
  - Las pantallas de finanzas y de gobierno de proyectos redirigen a «Acceso denegado» (`/403`) con la ruta pedida; las de equipo se abren.
  - La API devuelve 403 `capacidad_requerida` también cuando la pantalla no se abre (la guarda del servidor no depende del menú).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-094 · Un rol personalizado solo quita, nunca da
- **Ruta:** `/settings/roles` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Superadmin con la empresa de la demo elegida. `luis.vega` entra con su rol base de empleado.
- **Pasos:**
  1. En Ajustes → Roles crear un rol personalizado que cierre un módulo (por ejemplo «Gastos») y asignarlo a Luis.
  2. Entrar como Luis y abrir `/expenses`; probar `fetch('/api/v1/expenses')`.
  3. Intentar crear un rol que **añada** una capacidad que el empleado no tiene (por ejemplo finanzas) y asignarlo.
- **Esperado:**
  - Con el módulo cerrado, la pantalla y la API de ese módulo se deniegan a Luis (403); el resto de su acceso es el de su rol base.
  - El rol personalizado no puede conceder capacidades: no existe forma de dar más; las rutas de Luis son las de su rol base menos los módulos cerrados.
  - El cambio de rol queda auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-095 · Permisos por proyecto
- **Ruta:** `/projects` · **Rol:** employee (marta.gil) · **Tipo:** seguridad
- **Precondición:** Un proyecto del que `marta.gil` no es miembro.
- **Pasos:**
  1. Como Marta abrir Proyectos y buscar ese proyecto.
  2. Intentar abrir su ficha por dirección y su API (`GET /api/v1/projects/<id>`, `GET /api/v1/tasks?project_id=<id>`).
  3. Un PM le da acceso al proyecto y repetir.
- **Esperado:**
  - Sin acceso al proyecto, Marta no lo ve ni sus tareas, imputaciones o documentos (404 o lista vacía, no 200 con datos).
  - Con el acceso concedido, lo ve con los permisos que se le dieron.
  - El alta del permiso queda auditada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-096 · ABAC: las políticas solo las lee la administración
- **Ruta:** `GET /api/v1/abac/policies` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis y de `admin` con empresa elegida.
- **Pasos:**
  1. Como Luis: `curl -s -i -b jar_luis $BASE/api/v1/abac/policies` y `…/abac/attribute-definitions`.
  2. Como `ana.torres` (pm), lo mismo.
  3. Como administrador de la empresa de la demo, lo mismo.
- **Esperado:**
  - Luis y Ana reciben 403 `capacidad_requerida` (se exige `gobierno.administrar`).
  - El administrador recibe la lista de políticas.
  - En cada denegación de ABAC en una ruta de datos, la respuesta es 403 y queda anotada (métrica de denegaciones ABAC y registro).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-097 · Matriz GRC: solo quita permiso, nunca lo da
- **Ruta:** `/settings/grc` (Matriz de permisos) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Superadmin con la empresa de la demo elegida. `ana.torres` con su rol de PM.
- **Pasos:**
  1. Abrir Ajustes → Seguridad → GRC y segregación de funciones, pestaña «Matriz de permisos».
  2. Quitar a PM el permiso de un módulo y acción concretos (por ejemplo, «Proyectos / crear») y guardar.
  3. Como Ana intentar esa acción desde la pantalla y por la API.
  4. Marcar un permiso que un rol no tiene por su capacidad (por ejemplo, dar «Finanzas» al empleado) y guardar.
  5. Como Luis intentar esa acción.
  6. Restaurar la matriz.
- **Esperado:**
  - El permiso retirado hace que Ana reciba 403 en esa acción, aunque su capacidad se lo dé.
  - Marcar un permiso extra no da acceso (la matriz es aditiva solo para **denegar**): Luis sigue recibiendo 403.
  - La matriz de una empresa no cambia la de otra (la caché lleva la empresa en la clave).
  - Cada cambio queda en la auditoría GRC.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-098 · Segregación de funciones: quien pide no aprueba (gastos)
- **Ruta:** `/expenses`, `/approvals` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** `luis.vega` con un gasto enviado. Ver el flujo funcional en 11_mi_trabajo.md.
- **Pasos:**
  1. Como Luis enviar un gasto («Reportar gasto» → «Enviar»).
  2. Como `admin.b` o el administrador, intentar que Luis apruebe su propio gasto (si Luis es también aprobador por rol o por delegación: añadirlo como aprobador temporal).
  3. Como el responsable (`ana.torres`) aprobarlo.
- **Esperado:**
  - Luis no puede aprobar lo suyo: 403 `sod_no_puedes_aprobar_lo_tuyo` (texto en su idioma) y el botón de aprobar está desactivado con la explicación.
  - La infracción queda en la cadena de auditoría (evento `sod_violation_detected`) y en la pestaña «Violaciones» de GRC.
  - Ana sí puede aprobar y queda la entrada con su identidad.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-099 · Segregación de funciones en entregables, líneas base y análisis de causa
- **Ruta:** `/deliverables`, `/cmdb`, `/service-desk` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Un entregable entregado por Ana, una línea base de software creada por Ana y un análisis de causa de un problema cuyo responsable sea Ana.
- **Pasos:**
  1. Como Ana intentar aceptar o rechazar el entregable que ella entregó.
  2. Intentar aprobar la línea base que creó y aprobar el análisis de causa del que es responsable.
  3. Como `carlos.ruiz` hacer las mismas acciones.
  4. Como un administrador de la empresa intentar rechazar su propia solicitud RGPD (UAT-SEG-122).
- **Esperado:**
  - Ana recibe 403 `sod_no_puedes_aprobar_lo_tuyo` en cada una; los botones están deshabilitados con una explicación para quien lo preparó.
  - Carlos (otra persona) sí puede, y cada cambio de estado queda en la cadena.
  - Las infracciones quedan como evento en la auditoría (con regla SoD de la empresa, también como infracción en GRC).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-100 · Segregación de funciones en la reapertura de periodos y en la plataforma
- **Ruta:** `/timesheets`, `/settings/actualizaciones` · **Rol:** hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** Un periodo cerrado en la empresa de la demo y la sección Actualizaciones disponible para el superadmin (ver 21_plataforma_superadmin.md).
- **Pasos:**
  1. Como `rrhh` pedir la reapertura de un periodo cerrado y, con la misma persona, intentar aprobarla.
  2. Aprobarla con otra persona con permiso (`admin`).
  3. Como superadmin proponer una actualización de la plataforma y, con el mismo usuario, intentar aprobarla.
- **Esperado:**
  - La misma persona no aprueba la reapertura: 409 `cierre_sod_misma_persona`.
  - Otra persona sí la aprueba y queda en la cadena.
  - Una propuesta de actualización no la aprueba quien la propone (`act_sod`).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-101 · Reglas de segregación de funciones y violaciones en GRC
- **Ruta:** `/settings/grc` (SoD, Violaciones, Flujos de mitigación) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Superadmin con la empresa de la demo elegida. Una violación provocada en UAT-SEG-098.
- **Pasos:**
  1. Abrir las pestañas «Segregación SoD», «Violaciones» y «Flujos de mitigación» de GRC.
  2. Mirar las reglas por defecto y la violación de UAT-SEG-098.
  3. Entrar como `luis.vega` e intentar abrir `/settings/grc`.
- **Esperado:**
  - Las reglas SoD por empresa están sembradas; cada una sale con su código y nombre («SOD-001 · Creación y aprobación de facturas»), ordenadas por código; la violación aparece con el código y nombre de la regla, los nombres de las personas y la acción (nunca ids).
  - Luis no tiene acceso a la pantalla (403/`/403`).
  - Cualquier cambio de reglas queda en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-102 · Informe de cumplimiento medido y firmado
- **Ruta:** `/settings/grc` (Informe de cumplimiento) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Superadmin con la empresa de la demo elegida.
- **Pasos:**
  1. Abrir la pestaña «Informe de cumplimiento» y revisar los controles de seguridad de cuentas (MFA, contraseñas, bloqueos, privilegiados, sesiones, acceso, inmutabilidad de la auditoría, revisión de accesos, bypass del superadmin).
  2. Exportarlo y verificar la firma.
  3. Comparar con la realidad tras UAT-SEG-004, UAT-SEG-022 y UAT-SEG-023.
- **Esperado:**
  - Cada control muestra su estado medido (cobertura de MFA, cuentas bloqueadas, contraseñas caducadas, administradores sin MFA…) y es coherente con lo hecho antes.
  - El control `platform_privileged_access` cuenta los accesos de superadmin de los últimos 30 días.
  - El informe va firmado y se descarga sin datos personales más allá de lo necesario.
- **Resultado:** ☐ OK ☐ KO — notas:

## Elevación temporal

### UAT-SEG-103 · Pedir una elevación temporal
- **Ruta:** `/settings/elevaciones` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** `PAM_ELEVACION_ACTIVA` activo. Luis sin la capacidad que va a pedir (por ejemplo la de finanzas).
- **Pasos:**
  1. Abrir Configuración → Seguridad → Elevación temporal; leer la explicación.
  2. En «Pedir una elevación» marcar una capacidad de la lista (solo salen las que Luis no tiene), dejar el «Motivo» vacío y pulsar «Pedir».
  3. Escribir un motivo y unos «Minutos» superiores al máximo permitido; pulsar «Pedir».
  4. Poner un motivo válido y un tiempo permitido; pulsar «Pedir».
- **Esperado:**
  - La lista de permisos se muestra por su nombre (qué deja hacer), sin códigos técnicos; en la tabla, igual.
  - Sin motivo o con minutos fuera del máximo, se rechaza con un mensaje claro.
  - La petición válida aparece como pendiente con su código `ELV-nnnn` y el aviso «Elevación … pedida: espera la aprobación».
  - Se avisa en la aplicación a quien puede aprobar.
  - Queda `REQUEST` en la auditoría con capacidades, minutos y motivo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-104 · Aprobar, usar y comprobar la ventana
- **Ruta:** `/settings/elevaciones` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Petición pendiente de Luis (UAT-SEG-103). Superadmin con la empresa de la demo elegida.
- **Pasos:**
  1. Como el administrador abrir Elevación temporal, localizar la petición y pulsar «Aprobar» añadiendo un comentario.
  2. Como Luis, recargar y abrir la pantalla o llamar a la API que exige esa capacidad.
  3. Mirar el estado y los usos de la elevación en su pantalla.
  4. Mirar la auditoría con el código de la elevación.
- **Esperado:**
  - Tras aprobar, la elevación queda «activa» con su hora de caducidad (no con la hora técnica).
  - Luis ve abrirse los menús y botones de esa capacidad y la API deja de dar 403 mientras dure la ventana.
  - Los «usos» suben con cada petición.
  - Queda `APPROVE` y, por cada petición atendida con la capacidad elevada, `ELEVATED_ACCESS` con el código, la capacidad, el método, la ruta sin consulta, la IP y el navegador; lo que Luis cambia con ella lleva el código de la elevación en sus metadatos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-105 · Quien pide no aprueba, y solo aprueba quien tiene la capacidad
- **Ruta:** `/settings/elevaciones` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Una petición pendiente de `ana.torres` (ella pide una capacidad que no tiene).
- **Pasos:**
  1. Como Ana pedir una elevación y, con ella misma, intentar aprobarla (`POST /api/v1/pam/elevaciones/<código>/aprobar`).
  2. Como Luis (sin `pam.aprobar`) intentar aprobar la de Ana.
  3. Como el administrador aprobar la de Ana.
  4. Con la elevación de Ana activa, Ana intenta aprobar otra petición (la elevación no da `pam.aprobar`).
- **Esperado:**
  - Quien pide recibe 409 `pam_sod_misma_persona`; Luis recibe 403 `capacidad_requerida`.
  - Solo el administrador aprueba.
  - Una elevación nunca da `pam.aprobar`: la prueba 4 también da 403.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-106 · Lo que no se puede elevar y una sola petición pendiente
- **Ruta:** `/settings/elevaciones` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Luis sin elevaciones pendientes.
- **Pasos:**
  1. Revisar la lista de capacidades que ofrece la pantalla: comprobar que no están las de la propia elevación (`pam.*`) ni las de plataforma.
  2. Por la API, pedir una `pam.aprobar` o una capacidad de plataforma: `curl -s -i -b jar_luis -H "$ORIGEN" -H "Content-Type: application/json" -d '{"capacidades":["pam.aprobar"],"motivo":"prueba","minutos":10}' $BASE/api/v1/pam/elevaciones`.
  3. Pedir una elevación válida y, sin esperar, otra segunda.
- **Esperado:**
  - La pantalla solo ofrece capacidades de empresa que Luis no tiene; la API rechaza `pam.*` y las de plataforma.
  - La segunda petición con otra pendiente da 409 `pam_ya_pendiente` y el botón «Pedir» queda desactivado con una explicación.
  - Si la empresa fijó una lista cerrada (`PAM_CAPACIDADES_ELEVABLES`), solo salen las de la lista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-107 · La elevación caduca sola
- **Ruta:** `/settings/elevaciones` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Elevación aprobada con la duración mínima (1 minuto). Una petición sin decidir con `PAM_SOLICITUD_CADUCA_HORAS` bajado a un valor pequeño en un entorno de pruebas.
- **Pasos:**
  1. Con la elevación activa, hacer una petición que exige esa capacidad (200).
  2. Esperar a que pase el minuto y repetirla, sin recargar ni volver a entrar.
  3. Mirar el estado en la pantalla.
  4. Dejar una petición sin decidir hasta superar su plazo.
- **Esperado:**
  - Pasada la ventana la API vuelve a responder 403 `capacidad_requerida` en la siguiente petición (la sesión **no** se cierra) aunque la tarea de caducidad no haya corrido todavía.
  - La pantalla pasa a «caducada» (`EXPIRE`) con el número de usos.
  - Una petición sin decidir caduca en su plazo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-108 · Rechazar, cancelar, terminar y revocar
- **Ruta:** `/settings/elevaciones` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Cuatro peticiones de Luis (una por caso).
- **Pasos:**
  1. Rechazar una con comentario (el aviso dice que «la persona no tendrá las capacidades»).
  2. Que Luis cancele otra pendiente («Cancelar»).
  3. Aprobar una y que Luis la dé por terminada («Terminar»).
  4. Aprobar otra y revocarla el administrador («Revocar»).
  5. Tras cada paso, que Luis llame a la API con la capacidad.
- **Esperado:**
  - Rechazada, cancelada, terminada y revocada dejan de dar la capacidad en el acto.
  - Cada una queda en la auditoría (`REJECT`, `CANCEL`, `REVOKE`) con el estado anterior y nuevo.
  - Luis solo ve «Mis elevaciones»; el administrador ve «Elevaciones de la empresa».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-109 · Rastro de cada uso, también el de las lecturas
- **Ruta:** `/settings/enterprise` (Auditoría) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Elevación activa de Luis con una capacidad de lectura (por ejemplo ver finanzas) y otra de escritura.
- **Pasos:**
  1. Como Luis abrir una pantalla de solo lectura de esa capacidad y, después, hacer un cambio con una capacidad de escritura.
  2. Provocar un fallo en la petición (por ejemplo una validación 422) con la capacidad elevada.
  3. Buscar en la auditoría de la empresa las entradas con el código de la elevación.
- **Esperado:**
  - Cada petición atendida con la elevación (lecturas incluidas) deja una entrada `ELEVATED_ACCESS`, **aunque la petición falle o se deshaga**; con una sola entrada por capacidad y petición.
  - El cambio hecho con la elevación lleva su código en los metadatos.
  - La exportación al SIEM incluye estas entradas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-110 · Apagar las elevaciones
- **Ruta:** `/settings/elevaciones` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** negativo
- **Precondición:** Superadmin con la empresa de la demo elegida. Ajuste `PAM_ELEVACION_ACTIVA` en Configuración → Sistema → Config. dinámica (grupo de certificación).
- **Pasos:**
  1. Poner `PAM_ELEVACION_ACTIVA` en falso y guardar.
  2. Como Luis intentar pedir una elevación.
  3. Volver a activarlo.
- **Esperado:**
  - La pantalla enseña el aviso «desactivada» y la API responde 409 `pam_desactivada`; las elevaciones ya activas se siguen respetando hasta su caducidad.
  - El cambio del ajuste queda en el rastro de ajustes.
- **Resultado:** ☐ OK ☐ KO — notas:

## Cadena de auditoría HMAC

### UAT-SEG-111 · Verificar la integridad de la cadena
- **Ruta:** `/settings/enterprise` (pestaña Auditoría) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Superadmin con la empresa de la demo elegida. La demo ya tiene entradas.
- **Pasos:**
  1. Abrir Configuración → Integraciones → Empresa, pestaña «Auditoría», bloque «Cadena de integridad».
  2. Pulsar «Verificar».
  3. Por la API: `curl -s -b jar_admin $BASE/api/v1/enterprise/audit-log/chain/verify`.
  4. Como `luis.vega`, la misma petición.
- **Esperado:**
  - La pantalla dice «Cadena íntegra» con «{n} entradas comprobadas» y la última entrada (`seq`, `entry_hash`); nunca «Cadena rota».
  - La API devuelve el recuento y ninguna rotura.
  - Luis recibe 403 `capacidad_requerida` (solo `empresa.administrar`).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-112 · Exportación firmada y verificación fuera del sistema
- **Ruta:** `/settings/enterprise` (pestaña Auditoría) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Superadmin con la empresa de la demo elegida.
- **Pasos:**
  1. Pulsar «Exportar firmado» y guardar el fichero JSON `audit-chain-AAAAMMDD-HHMMSS.json`.
  2. Obtener la clave pública: `curl -s -b jar_admin $BASE/api/v1/enterprise/audit-log/chain/public-key`.
  3. Verificar la firma sin acceso al sistema: `python -c "import json,sys; from app.db.cadena_auditoria import comprobar_firma; print(comprobar_firma(json.load(open(sys.argv[1]))))" audit-chain-….json` (desde el repositorio), o con cualquier verificador Ed25519 sobre el JSON canónico sin el campo `signature`.
  4. Cambiar un carácter de una entrada del fichero y repetir la verificación.
- **Esperado:**
  - La exportación descarga un JSON con las entradas encadenadas, la cabeza (`head`), la firma Ed25519 y la clave pública.
  - La verificación con el fichero intacto da correcto; con un solo carácter cambiado, da incorrecto.
  - La descarga queda en la auditoría de la empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-113 · Comparar la cadena con una exportación anterior
- **Ruta:** `/settings/enterprise` (pestaña Auditoría) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Una exportación hecha en UAT-SEG-112 y después varias acciones nuevas en la empresa.
- **Pasos:**
  1. Pulsar «Comparar con una exportación…» y elegir el fichero antiguo.
  2. Elegir un fichero que no sea una exportación de la cadena (por ejemplo un CSV).
  3. Modificar el campo `head.entry_hash` del fichero antiguo y volver a compararlo.
- **Esperado:**
  - Con la exportación auténtica: «La última entrada de esa exportación (#{seq}) sigue en la cadena».
  - Con un fichero sin `head`: «El fichero no es una exportación de la cadena (no trae «head»)».
  - Con el hash alterado: «La cadena no casa con esa exportación».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-114 · El registro de auditoría es de solo añadir
- **Ruta:** Base de datos de la aplicación de pruebas · **Rol:** responsable del UAT (acceso a la base) · **Tipo:** seguridad
- **Precondición:** PostgreSQL en Docker; rol de aplicación (UAT-SEG-068).
- **Pasos:**
  1. Con el rol de aplicación ejecutar `update audit_logs set action = 'X' where id = (select id from audit_logs limit 1);`.
  2. Ejecutar `delete from audit_logs where id = (select id from audit_logs limit 1);` y `truncate audit_logs;`.
  3. Ejecutar una modificación permitida: ninguna de las acciones normales del producto debería necesitar tocar una fila.
- **Esperado:**
  - El UPDATE y el DELETE fallan con un error del disparador de inmutabilidad (se cancela la sentencia); el TRUNCATE también.
  - Solo se permite poner `user_id` a nulo (borrado de la persona) y encadenar filas antiguas sin `seq`.
  - Ninguna pantalla ofrece borrar ni editar una entrada de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-115 · Una manipulación se detecta (en una copia)
- **Ruta:** Base de datos de pruebas aislada · **Rol:** responsable del UAT (acceso a la base) · **Tipo:** seguridad
- **Precondición:** **Solo en una copia desechable** de la base (nunca la de la pasada del UAT): con el dueño del esquema, desactivar temporalmente el disparador de inmutabilidad de la copia. Registro de lo que se hace.
- **Pasos:**
  1. En la copia, cambiar el contenido de una entrada de auditoría antigua (`update audit_logs set action='X' where seq = <n>`).
  2. Arrancar la API contra la copia y pulsar «Verificar».
  3. Borrar una entrada intermedia y repetir.
  4. Descartar la copia.
- **Esperado:**
  - La pantalla muestra «Cadena rota ({n})» con la entrada afectada por su número de secuencia y su tipo de rotura (huella que no casa o salto de secuencia).
  - La comprobación con una exportación firmada anterior también falla («La cadena no casa con esa exportación»).
  - La base real de la pasada no se ha tocado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-116 · Cada empresa tiene su propia cadena
- **Ruta:** `/settings/enterprise` (Auditoría) · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** Entradas de auditoría en A y en B.
- **Pasos:**
  1. Como `admin.b` verificar la cadena y abrir el registro de auditoría.
  2. Buscar entradas de la empresa A («luis.vega», proyectos de la demo).
  3. Exportar la cadena de B y comprobar que solo trae entradas de B.
  4. Como Luis abrir `GET /api/v1/enterprise/audit-log`.
- **Esperado:**
  - La cadena de B solo contiene entradas de B y se verifica por separado; ninguna de A aparece.
  - Luis recibe 403 en el registro de auditoría (solo administración).
  - Las entradas de plataforma (sin empresa) solo las ve el superadmin.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-117 · Qué deja rastro: recorrido por acciones representativas
- **Ruta:** `/settings/enterprise`, `/settings/grc` (Registro de auditoría) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Superadmin con la empresa de la demo elegida; haber hecho antes los casos de este fichero y los de creación en 11_mi_trabajo.md.
- **Pasos:**
  1. En el registro de auditoría filtrar por recurso, por usuario, por acción y por fechas.
  2. Localizar una entrada de cada tipo: inicio de sesión correcto y fallido, bloqueo y desbloqueo, cambio de contraseña, restablecimiento, cambio de política, cambio de rol, creación de un gasto, aprobación, exportación, descarga con marca de agua, elección de empresa del superadmin, elevación temporal.
  3. Abrir el detalle de una entrada.
- **Esperado:**
  - Cada acción de datos deja una entrada con usuario (nombre, no id), acción, recurso, IP, fecha y valores anterior y nuevo cuando procede.
  - Ninguna entrada guarda una contraseña, un token, un secreto ni el valor de un dato cifrado.
  - Una escritura que ningún servicio audita deja una entrada común `API_WRITE` de la petición.
  - Los filtros devuelven resultados coherentes y paginan.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-118 · Exportación al SIEM
- **Ruta:** `GET /api/v1/enterprise/audit-log/siem` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Superadmin con la empresa de la demo elegida.
- **Pasos:**
  1. `curl -s -b jar_admin "$BASE/api/v1/enterprise/audit-log/siem?formato=ecs"` (y con el formato CEF; usar los nombres de parámetro que describa la API).
  2. Repetir pasando el último `seq` recibido para pedir solo lo nuevo.
  3. Como Luis, la misma petición.
- **Esperado:**
  - Salen entradas en formato ECS NDJSON o CEF, de forma incremental por `seq`, sin repetir lo ya entregado.
  - Luis recibe 403.
  - La exportación se audita.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-119 · Clave pública de la firma
- **Ruta:** `GET /api/v1/enterprise/audit-log/chain/public-key` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Superadmin con la empresa de la demo elegida.
- **Pasos:**
  1. Obtener la clave pública (PEM).
  2. Comparar con la que lleva una exportación (UAT-SEG-112).
  3. Rotar las claves de auditoría (si el entorno lo permite) y repetir la verificación de una exportación antigua.
- **Esperado:**
  - La clave pública es PEM y coincide con la que viaja dentro de las exportaciones.
  - Una exportación antigua sigue verificándose tras la rotación (el llavero conserva las claves anteriores).
  - La clave privada no sale nunca por la API.
- **Resultado:** ☐ OK ☐ KO — notas:

## RGPD

### UAT-SEG-120 · Mis datos: pedir el acceso y descargar la copia
- **Ruta:** `Cabecera → perfil → Seguridad → «Mis datos personales (RGPD)»` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel de perfil abierto (UAT-ENT-065 cubre la petición básica). Un administrador que tramite la solicitud (UAT-SEG-121).
- **Pasos:**
  1. En «Derecho que quieres ejercer» elegir «Acceso a mis datos (art. 15)», escribir un comentario opcional y pulsar «Pedir».
  2. Repetir con «Portabilidad…», «Rectificación…» (rellenando «Qué dato hay que corregir y cómo debe quedar»), «Supresión…» y «Limitación del tratamiento…».
  3. Mirar «Mis solicitudes» con «Pedida el», «Plazo» y el estado.
  4. Cuando el administrador complete la de acceso, pulsar «Descargar copia».
- **Esperado:**
  - Aparece «Solicitud enviada. La empresa la revisará dentro del plazo legal.» y la solicitud sale como «Pendiente» con su plazo (30 días).
  - Aparece el aviso de que una solicitud no se ejecuta sola, la tramita un responsable.
  - «Descargar copia» solo está disponible cuando la solicitud de acceso/portabilidad está «Completada»; descarga `mis-datos.json`.
  - Luis solo ve **sus** solicitudes.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-121 · Tramitar las solicitudes RGPD como administrador
- **Ruta:** `/settings/enterprise` (pestaña RGPD) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Solicitudes de Luis de UAT-SEG-120. Superadmin con la empresa de la demo elegida.
- **Pasos:**
  1. Abrir Configuración → Integraciones → Empresa, pestaña «RGPD». Leer «Plazo máximo de respuesta: 30 días (Art. 12 RGPD)».
  2. Pasar la solicitud de acceso a «En curso» y completarla; rechazar otra con motivo.
  3. Como Luis comprobar el estado y la copia.
  4. Como Luis intentar abrir esa pantalla de administración.
- **Esperado:**
  - La lista muestra tipo, solicitante (nombre), estado, fecha de petición y vencimiento; sin ids.
  - Completar la de acceso genera la copia y la deja descargable por su titular; rechazar exige motivo.
  - Cada paso queda en la auditoría (con la persona que tramita).
  - Luis recibe 403 en la pantalla y en la API de administración.
  - La copia se borra pasado un tiempo desde que se completa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-122 · El administrador no rechaza su propia solicitud
- **Ruta:** `/settings/enterprise` (pestaña RGPD) · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** `admin.b` ha pedido un derecho sobre sus propios datos desde su perfil.
- **Pasos:**
  1. Como `admin.b` abrir la pestaña RGPD e intentar rechazar su propia solicitud.
  2. Intentar completarla.
  3. Que `admin2.b` la rechace.
- **Esperado:**
  - `admin.b` no puede rechazar la suya (403 `sod_no_puedes_aprobar_lo_tuyo`, botón deshabilitado con explicación); la tramita otra persona.
  - La infracción queda como evento en la cadena (sin regla SoD, solo el evento).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-123 · La copia del interesado: qué lleva y qué nunca lleva
- **Ruta:** `mis-datos.json` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** La copia de UAT-SEG-120/121. Luis con MFA activo y algún dispositivo de confianza.
- **Pasos:**
  1. Abrir `mis-datos.json` en un editor.
  2. Buscar «password», «hash», «secret», «mfa_secret», `$2b$` (inicio de un hash bcrypt) y «token».
  3. Buscar las secciones de estado de seguridad (fechas de cambio de contraseña, MFA, dispositivos, sesiones).
  4. Como `diego.mora`, intentar descargar la copia de Luis (`GET /api/v1/mis-datos/solicitudes/<id>/copia`).
- **Esperado:**
  - La copia incluye los datos de Luis (imputaciones, tareas, ausencias, perfil…) y su estado de seguridad (fechas, MFA, dispositivos, sesiones), pero **ninguna** contraseña, hash, secreto TOTP, token ni clave.
  - Diego recibe 404 o 403: nadie descarga la copia de otra persona.
  - La descarga queda auditada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-124 · Limitación del tratamiento: la persona queda fuera de analítica e IA
- **Ruta:** `/data-governance`, `/capacity`, `/executive`, NexusAssist · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Superadmin con la empresa de la demo elegida. Una solicitud de limitación de `elena.pardo` aceptada (o registrada por el administrador en la pestaña RGPD).
- **Pasos:**
  1. Registrar la limitación de Elena (art. 18) y completar la solicitud.
  2. Abrir Capacidad, Recursos y el panel de utilización y buscar a Elena; abrir la analítica de personas (Preguntar a los datos: «horas por persona»).
  3. Preguntar a NexusAssist por Elena y pedir la clasificación de un ticket cuyo solicitante sea Elena.
  4. Como la propia Elena, abrir su «Mi día» y preguntar por sus datos al asistente.
  5. Mirar la auditoría.
- **Esperado:**
  - Elena desaparece de las listas y totales atribuibles de analítica y de IA; en las métricas los totales cuentan filas pero no se atribuyen a ella.
  - Un ticket con Elena de solicitante no pasa por la IA (aviso `rgpd.ia_excluida`); en la sugerencia de respuesta, 422 `rgpd_ia_excluida`.
  - Elena sigue viendo lo suyo (tratar sus propios datos a petición propia no se limita).
  - Cada exclusión deja `RGPD_TRATAMIENTO_EXCLUIDO` con **cuántas** personas o filas (nunca quiénes) y el sitio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-125 · Consentimientos: retirar el de analítica o IA
- **Ruta:** `/data-governance` (panel RGPD) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Superadmin con la empresa de la demo elegida. Pantalla de Gobierno del dato.
- **Pasos:**
  1. En Gobierno del dato abrir el panel RGPD (consentimientos) y mirar las finalidades que lista.
  2. Registrar el retiro del consentimiento de «analítica» de `sara.lope`.
  3. Repetir para «IA».
  4. Probar un propósito inventado por la API: `POST /api/v1/bi/gdpr/consent` con `{"purpose":"no_existe",…}`.
  5. Mirar el historial de consentimiento de Sara.
- **Esperado:**
  - Las finalidades salen del servidor y se ven por nombre, no por clave.
  - Con el consentimiento de analítica retirado, Sara sale de la analítica; con el de IA retirado, sale de la IA; cada retiro tiene historial con fecha y quién lo registró.
  - Un propósito desconocido da 422 `rgpd_proposito_no_valido`.
  - Se vuelve a aplicar el consentimiento al registrar de nuevo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-126 · La empresa exige consentimiento expreso
- **Ruta:** Configuración → Sistema → Config. dinámica (grupo Auditoría) · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** Empresa B con personas y datos. Ajustes `RGPD_CONSENT_REQUIRED_ANALYTICS` y `RGPD_CONSENT_REQUIRED_AI` apagados (por defecto).
- **Pasos:**
  1. Activar `RGPD_CONSENT_REQUIRED_ANALYTICS` en la empresa B.
  2. Mirar la analítica de personas de B (nadie ha dado el consentimiento) y después registrar el consentimiento de `empleado.b`.
  3. Comprobar que la empresa A no se ve afectada.
- **Esperado:**
  - Con la exigencia activa, las personas sin consentimiento expreso quedan fuera de la analítica; al registrar el suyo, `empleado.b` vuelve a aparecer.
  - Por defecto (apagado) solo cuenta quien **retira** el consentimiento.
  - El ajuste es por empresa: A no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-127 · Derecho al olvido: supresión de los datos de una persona
- **Ruta:** `/data-governance`, `/settings/enterprise` (RGPD) · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** auditoría
- **Precondición:** `empleado.b` con actividad (tareas, imputaciones, un mensaje del chat, un gasto) y una solicitud de supresión. **Solo en la empresa B.**
- **Pasos:**
  1. Como `empleado.b` pedir «Supresión de mis datos (art. 17)» desde su perfil.
  2. Como `admin.b` abrir la solicitud y ejecutar el borrado/anonimización («Ejecutar»; en la API `POST /api/v1/bi/gdpr/dsr/<id>/erasure-execute`).
  3. Mirar la lista de personas, las tareas e imputaciones que tenía, el chat y las entradas de auditoría de esa persona.
  4. Intentar entrar como `empleado.b`.
- **Esperado:**
  - La ficha de la persona queda anonimizada (sin nombre ni correo reales); los datos de negocio que deben conservarse siguen, sin identificar a la persona; sus credenciales, historial de contraseñas y dispositivos de confianza se borran.
  - En la auditoría, el nombre del actor aparece seudonimizado; la cadena sigue verificándose (UAT-SEG-111) porque lo sellado no se reescribe.
  - La persona ya no puede entrar.
  - La supresión queda auditada con quién la ejecutó y cuándo; no lo ejecuta la propia persona.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-128 · Portabilidad: exportar los datos en formato reutilizable
- **Ruta:** `/data-governance` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Una solicitud de portabilidad de Luis (UAT-SEG-120). Superadmin con la empresa de la demo elegida.
- **Pasos:**
  1. Abrir la solicitud en Gobierno del dato (panel RGPD) y generar el export de portabilidad (`POST /api/v1/bi/gdpr/dsr/<id>/portability-export`).
  2. Descargar y abrir el fichero.
  3. Resolverla (`PATCH …/resolve`) y mirar el estado.
- **Esperado:**
  - El export se genera en un formato estructurado (JSON) con los datos de la persona y sin credenciales ni secretos.
  - La solicitud pasa a «Completada» y Luis puede descargar su copia.
  - Queda en la auditoría con quién la generó.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-129 · Máscaras de campos personales en analítica
- **Ruta:** `/data-governance` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Superadmin con la empresa de la demo elegida. Una métrica o informe que muestre un campo personal (por ejemplo correo o teléfono).
- **Pasos:**
  1. En el panel RGPD crear una máscara para ese campo (`POST /api/v1/bi/gdpr/field-masks`) y revisar la lista de máscaras.
  2. Abrir el informe o la métrica y comparar con la vista de una persona con capacidad `analitica.datos_personales` (admin y RRHH) y la de una persona sin ella (`ana.torres`).
  3. Exportar el informe.
- **Esperado:**
  - El campo sale enmascarado para quien no tiene permiso sobre datos personales y claro para admin y RRHH.
  - La exportación respeta la misma máscara.
  - La máscara y su uso quedan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-130 · Rectificación y copia en el portal de clientes
- **Ruta:** `/portal` (perfil del contacto) · **Rol:** Contacto de cliente (pedro.garcia@acme.example.com) · **Tipo:** funcional
- **Precondición:** Acceso al portal como el contacto de la demo.
- **Pasos:**
  1. En el portal, abrir «Mis datos personales» y pedir una rectificación y un acceso.
  2. Como administración, tramitarlas (UAT-SEG-121).
  3. Descargar la copia desde el portal.
- **Esperado:**
  - El contacto solo ve y pide lo suyo; su copia no incluye datos de otros contactos ni hashes.
  - El flujo es el del apartado de portales (20_portales_externos.md); aquí solo se comprueba el aislamiento y la ausencia de secretos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-131 · Minimización: nada sale a terceros sin avisar
- **Ruta:** Toda la aplicación · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Pestaña de red del navegador abierta con «Conservar registro».
- **Pasos:**
  1. Cargar la pantalla de entrada y tres pantallas de trabajo.
  2. Filtrar las peticiones por dominio y mirar cuáles no son del propio host.
  3. Abrir `/metrics` desde dentro de la red de Docker con el token y buscar nombres de personas, correos o IP en las etiquetas.
- **Esperado:**
  - Las tipografías, scripts y estilos salen del propio host: no hay peticiones a `fonts.googleapis.com`, `fonts.gstatic.com` ni servicios de geolocalización.
  - Las métricas solo llevan etiquetas de empresa, catálogos y rutas-plantilla; nunca ids de personas, nombres, correos, IP ni URLs reales.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-132 · Todo tratamiento de datos personales tiene su rastro y plazo
- **Ruta:** `/settings/enterprise`, `/settings/grc` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Superadmin con la empresa de la demo elegida; haber hecho antes los casos RGPD.
- **Pasos:**
  1. Recorrer la auditoría buscando las acciones RGPD (solicitudes pedidas, completadas, rechazadas, copias descargadas, supresiones, consentimientos, exclusiones).
  2. Comprobar en la pestaña «Retención» de GRC que los tipos con datos personales (sesiones, eventos de seguridad, historial de contraseñas, dispositivos de confianza, chats, documentos de gastos…) tienen política de retención y se pueden bloquear legalmente.
- **Esperado:**
  - Cada acción RGPD tiene su entrada con actor, fecha y empresa.
  - El registro de auditoría no tiene política de retención a propósito (se conserva mientras exista la empresa y se exporta firmado).
- **Resultado:** ☐ OK ☐ KO — notas:

## Retención y bloqueo legal

### UAT-SEG-133 · Política de retención y vista previa
- **Ruta:** `/settings/grc` (Retención) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Superadmin con la empresa de la demo elegida. Tickets cerrados y documentos en la demo.
- **Pasos:**
  1. Abrir GRC → Retención.
  2. Elegir un tipo de dato (por ejemplo «Chat del portal: imágenes y ficheros adjuntos» o «Notificaciones») y fijar una política con un plazo.
  3. Pulsar la vista previa («cuánto borraría hoy»).
  4. Probar un plazo menor que el mínimo permitido y otro mayor que el máximo de la empresa.
- **Esperado:**
  - Cada tipo sale con un nombre comprensible (nunca el nombre técnico de la tabla).
  - La vista previa indica cuántos elementos se borrarían hoy sin borrar nada.
  - Un plazo menor del mínimo da `retencion_minimo_dias` y uno mayor del máximo `retencion_supera_maximo`; no se guarda.
  - El guardado queda en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-134 · Aplicar la retención respeta el bloqueo legal
- **Ruta:** `/settings/grc` (Retención) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Política activa con elementos vencidos (por ejemplo notificaciones antiguas de la demo). Un bloqueo legal sobre uno de ellos (UAT-SEG-135).
- **Pasos:**
  1. Anotar cuántos elementos vencidos hay y cuáles están bloqueados.
  2. Pulsar «Aplicar ahora».
  3. Comprobar los elementos bloqueados y los no bloqueados.
- **Esperado:**
  - Se borran los vencidos que no tienen bloqueo; los bloqueados se conservan.
  - La ejecución deja una entrada con el recuento.
  - La tarea diaria de retención (`aplicar_retencion`) hace lo mismo cada noche (ver 23_trabajos_de_fondo.md).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-135 · Crear un bloqueo legal
- **Ruta:** `/settings/grc` (Retención → Bloqueos legales) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Superadmin con la empresa de la demo elegida. Un ticket cerrado de la demo anotado por su número.
- **Pasos:**
  1. En la sección de bloqueos legales pulsar crear.
  2. Elegir el tipo («Tickets»), el campo por el que se bloquea (por ejemplo el solicitante o el proyecto), elegir a quién o qué por su nombre en la lista y una referencia de caso («caso» obligatorio).
  3. Guardar y revisar la lista.
- **Esperado:**
  - El bloqueo aparece activo con su referencia de caso, el tipo y el campo con nombre legible («Conversación», «Proyecto»…) y lo bloqueado por su nombre, nunca por columna técnica ni identificador.
  - Queda en la auditoría con quién lo creó.
  - La API rechaza crear un bloqueo sin referencia de caso o sobre un campo no permitido para ese tipo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-136 · Lo bloqueado no se puede borrar
- **Ruta:** `/service-desk`, `/documents`, perfil · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Bloqueo legal activo sobre un ticket cerrado y sobre un documento (UAT-SEG-135).
- **Pasos:**
  1. Intentar borrar el documento bloqueado desde Documentos (papelera y «vaciar papelera»/purgar).
  2. Intentar purgar o borrar el ticket bloqueado y aplicar la retención sobre él (UAT-SEG-134).
  3. Intentar borrarlo desde un script de la API (`DELETE` sobre su recurso) y por una supresión RGPD de su autor.
  4. Comprobar que un documento **sin** bloqueo sí se borra.
- **Esperado:**
  - Un documento bloqueado se queda en la papelera: «Está bajo un bloqueo legal: se queda en la papelera hasta que se levante».
  - El ticket bloqueado no se borra por ninguna vía (UI, API, retención o supresión): el borrado lo impide la propia capa de persistencia, venga de donde venga.
  - Una persona bajo bloqueo legal no se puede suprimir: «Está bajo bloqueo legal y no se puede suprimir: {casos}».
  - Los no bloqueados se borran con normalidad.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-137 · Bloqueo legal y mensajes del chat del portal y grabaciones
- **Ruta:** `/chat`, portal de clientes, reuniones · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Un bloqueo legal sobre una conversación del portal y otro sobre una grabación de reunión.
- **Pasos:**
  1. Intentar borrar un mensaje de la conversación bloqueada desde el chat del portal.
  2. Intentar borrar o purgar el audio y la transcripción de la grabación bloqueada.
  3. Esperar a que la retención venza esos elementos.
- **Esperado:**
  - El mensaje se rechaza con «El mensaje está bajo bloqueo legal ({caso}) y no se puede borrar».
  - La grabación muestra «Bajo bloqueo legal: no se puede borrar ni purgar su audio o transcripción» y la retención la respeta.
  - Los bloqueos de grabaciones y de IP de accesos externos se tratan igual (UAT-SEG-155).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-138 · Levantar un bloqueo legal
- **Ruta:** `/settings/grc` (Retención → Bloqueos legales) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Bloqueo legal activo de UAT-SEG-135.
- **Pasos:**
  1. Pulsar «Levantar» en el bloqueo y confirmar.
  2. Intentar borrar ahora el documento y volver a aplicar la retención.
  3. Mirar la auditoría.
- **Esperado:**
  - El bloqueo pasa a levantado (con fecha y quién) y lo que protegía vuelve a poder borrarse y a seguir la retención.
  - Queda en la auditoría quién levantó el bloqueo y cuándo.
  - Un empleado (`luis.vega`) no ve ni usa los bloqueos legales (403).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-139 · El registro de auditoría no se purga por retención
- **Ruta:** `/settings/grc` (Retención) y baja de empresa · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Empresa B con auditoría.
- **Pasos:**
  1. En la lista de tipos de la pestaña Retención, comprobar que el registro de auditoría no aparece como tipo con retención.
  2. Aplicar la retención con todas las políticas activas.
  3. En «Empresas de la plataforma» pulsar «Dar de baja» sobre la empresa B (con motivo), mirar el estado de cuarentena y volver a pulsar «Deshacer baja».
- **Esperado:**
  - La auditoría no se borra por retención y sigue verificándose tras aplicarla.
  - La baja de empresa suspende la empresa y avisa de la fecha de borrado definitivo («Baja: se borra el {fecha}»); solo la purga tras la cuarentena borra la auditoría de esa empresa y deshacer la baja la conserva.
  - No dar de baja definitivamente la empresa B hasta terminar todos los casos de este fichero.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-140 · Retención automática de los datos de seguridad
- **Ruta:** `/settings/grc` (Retención) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Superadmin con la empresa de la demo elegida. Tipos de seguridad presentes: sesiones, eventos de seguridad, anomalías de acceso, historial de contraseñas, dispositivos de confianza, solicitudes de cambio de seguridad, campañas de recertificación, tokens de BI embebido, enlaces de estado de proyecto y códigos de verificación.
- **Pasos:**
  1. Comprobar que cada tipo aparece con nombre legible y se puede fijar su política.
  2. Fijar una política de 30 días en sesiones revocadas y aplicar la vista previa.
  3. Revisar que la tarea diaria `purgar_caducados_de_seguridad` limpia tokens de BI, enlaces y códigos caducados (ver 23_trabajos_de_fondo.md).
- **Esperado:**
  - Cada tipo muestra su vista previa y se aplica respetando el bloqueo legal.
  - Los tokens, enlaces y códigos caducados o usados hace más de 30 días desaparecen; lo que dice la auditoría (alta, revocación, verificación) no se purga.
- **Resultado:** ☐ OK ☐ KO — notas:

## Marca de agua, clasificación, cifrado, IP de accesos externos, avisos e intrusión

### UAT-SEG-141 · Marca de agua en documentos confidenciales
- **Ruta:** `/documents` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Un documento PDF clasificado como «Confidencial» (o superior; la marca se aplica desde `DOCUMENTOS_MARCA_DESDE`) y otro «Público». Sesión de Ana.
- **Pasos:**
  1. Abrir el documento confidencial en Documentos y pulsar descargar.
  2. Abrir el PDF descargado y mirar cada página.
  3. Por la API: `curl -s -i -b jar_ana $BASE/api/v1/documents/<id>/descarga-marcada` y leer la cabecera `X-Marca-De-Agua`.
  4. Repetir con el documento público y con un documento confidencial que no sea PDF.
- **Esperado:**
  - El PDF confidencial se descarga con una marca de agua en **cada página** (con la persona que lo descarga y la fecha) y la cabecera indica el estado de la marca.
  - El público se descarga sin marca.
  - Un fichero que no puede marcarse (no PDF) queda indicado en la cabecera (el estado de la marca dice qué pasó) y no se entrega como si estuviera marcado.
  - La descarga queda en la auditoría (`DOWNLOAD`) con la versión y el estado de la marca.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-142 · La vista previa no esquiva la marca de agua
- **Ruta:** `/documents` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Un documento confidencial y otro público.
- **Pasos:**
  1. Abrir la vista de tabla/vista previa del documento confidencial.
  2. Intentar abrir directamente `GET /api/v1/documents/file/<id>` y `…/preview` del confidencial.
  3. Repetir con el público.
- **Esperado:**
  - Lo que lleva marca por su clasificación no se enseña en tabla (se indica que no está disponible y se descarga marcado).
  - El acceso directo al fichero no entrega el original sin marca a quien debe descargarlo marcado (anotar el comportamiento de cada ruta).
  - El documento público se ve con normalidad.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-143 · Un documento restringido no tiene accesos implícitos
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Un documento «Restringido» subido por `ana.torres` en un proyecto en el que Luis participa.
- **Pasos:**
  1. Como Luis intentar abrirlo desde la carpeta del proyecto y por la API.
  2. Como Ana compartirlo explícitamente con Luis y repetir.
  3. Descargar el documento restringido con acceso explícito.
- **Esperado:**
  - Sin permiso explícito Luis no lo ve ni lo descarga (404/403); el acceso implícito por pertenecer al proyecto no vale para «Restringido».
  - Con permiso explícito puede abrirlo y la descarga lleva marca de agua y auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-144 · Catálogo de niveles de clasificación
- **Ruta:** `/settings/clasificacion` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Superadmin con la empresa de la demo elegida.
- **Pasos:**
  1. Abrir Configuración → Seguridad → Clasificación de la información y mirar los cuatro niveles de fábrica (público, interno, confidencial, restringido).
  2. Renombrar «Confidencial», darle color y marcarlo como no exportable; guardar.
  3. Pulsar «Restablecer» sobre ese nivel.
  4. Crear un nivel propio `prototipo` con base «restringido», marcado como de prototipo.
  5. Intentar quitar o apagar uno de los cuatro de fábrica y crear un nivel con la clave `A` o con mayúsculas.
- **Esperado:**
  - Los cuatro niveles están siempre; se puede renombrar, colorear y marcarlos, pero no cambiar su base ni apagarlos.
  - «Restablecer» borra la personalización.
  - El nivel propio se crea (clave en minúsculas de 2 a 20 caracteres) con su nivel básico; claves inválidas se rechazan.
  - En pantalla se ve el nombre del nivel, nunca la clave sola.
  - Quedan `CREATE`, `UPDATE` y `DELETE` en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-145 · Clasificar proyectos y tickets
- **Ruta:** ficha de proyecto y ficha de ticket · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un proyecto y un ticket de la demo visibles para Ana. Nivel «prototipo» creado en UAT-SEG-144.
- **Pasos:**
  1. Abrir la ficha de un proyecto y elegir en el selector de clasificación «Confidencial».
  2. En un ticket de ese proyecto mirar la marca (solo operadores) y asignarle «Restringido».
  3. En el portal de clientes, mirar el mismo ticket.
  4. Como `luis.vega` (empleado) intentar cambiar la clasificación por la API (`PUT /api/v1/clasificacion/proyectos/<código>`).
- **Esperado:**
  - El proyecto muestra su marca en la cabecera; el ticket toma la más alta entre la suya y la de su proyecto.
  - El portal del cliente no ve la clasificación del ticket.
  - Luis recibe 403 `capacidad_requerida` (la capacidad `clasificacion.asignar` es de administración, PM y jefes de equipo).
  - Asignar solo es posible sobre lo que la persona ve; sobre lo ajeno, 404.
  - Queda `CLASSIFY` con el nivel anterior, el nuevo y la base efectiva.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-146 · La clasificación recorta las exportaciones
- **Ruta:** `/exports` (CSV de proyectos) · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Un proyecto «Confidencial» no exportable (UAT-SEG-144/145) y otro «Público». `CLASIFICACION_MAX_EXPORTACION` en «confidencial» (por defecto).
- **Pasos:**
  1. Descargar el CSV de proyectos.
  2. Abrir el fichero y buscar los dos proyectos y la columna «Clasificación».
  3. Mirar la auditoría de la exportación.
- **Esperado:**
  - El proyecto de un nivel no exportable (o de base por encima del tope) **no** sale en el CSV; el público sí.
  - Cada fila lleva la columna «Clasificación» con el nombre del nivel en el idioma de quien descarga.
  - La auditoría guarda `EXPORT` con las filas y `excluidas_por_clasificacion`.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-147 · Lectura de prototipo con rastro
- **Ruta:** ficha de proyecto o ticket de nivel «prototipo» · **Rol:** pm (carlos.ruiz) · **Tipo:** auditoría
- **Precondición:** Un proyecto con el nivel propio «prototipo».
- **Pasos:**
  1. Como `carlos.ruiz` abrir el detalle del proyecto de prototipo y de un ticket suyo.
  2. Abrir otro proyecto de nivel normal.
  3. Mirar la auditoría de la empresa.
- **Esperado:**
  - Cada lectura del detalle de un proyecto o ticket de prototipo deja una entrada `READ_PROTOTYPE` con el nivel; la de un proyecto normal no.
  - Los documentos de prototipo tienen la protección de «restringido» (UAT-SEG-143) y sus descargas se auditan.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-148 · Lo clasificado por encima del tope no va a una IA externa
- **Ruta:** ficha de ticket · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Un ticket «Restringido» (UAT-SEG-145). La empresa tiene un proveedor de IA externo y ningún proveedor local. `CONOCIMIENTO_MAX_CLASIF_EXTERNA` en su valor por defecto.
- **Pasos:**
  1. En el ticket restringido pedir «respuesta sugerida por IA» (`/sd/tickets/<id>/ai-suggest`).
  2. Repetir con un ticket «Público».
  3. Añadir un proveedor de IA local (Hub de IA) y repetir con el restringido.
- **Esperado:**
  - Con solo proveedores externos, el ticket restringido responde 409 `clasificacion_impide_ia` con un mensaje legible; el público funciona.
  - Con un proveedor local, la sugerencia se genera con él y nunca con el externo.
  - El aviso no revela el contenido del ticket.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-149 · Acceso denegado y borrado de niveles en uso
- **Ruta:** `/settings/clasificacion` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** El nivel `prototipo` en uso por un proyecto.
- **Pasos:**
  1. Como Ana abrir `/settings/clasificacion` y llamar a `PUT /api/v1/clasificacion/niveles/prototipo`.
  2. Como administrador intentar borrar el nivel `prototipo` que está en uso.
  3. Quitar la clasificación al proyecto y borrar el nivel.
- **Esperado:**
  - Ana no ve la sección ni puede cambiar niveles (403 `capacidad_requerida`; `clasificacion.administrar` es de administración).
  - Borrar un nivel en uso da 409 `clasificacion_nivel_en_uso`; sin uso, se borra.
  - Todo queda en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-150 · Cifrado en reposo: alta de la clave de la empresa
- **Ruta:** `/settings/cifrado` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** funcional
- **Precondición:** Empresa B. `KMS_LOCAL_MASTER_KEY` en el `.env` (el `setup` la genera). Sin claves de cifrado previas.
- **Pasos:**
  1. Abrir Configuración → Seguridad → Cifrado en reposo.
  2. Dar de alta una clave con el proveedor «local».
  3. Mirar la versión creada con su estado y huella.
  4. Guardar una credencial de integración (por ejemplo la de un webhook) y subir un documento a la empresa B.
  5. Como `luis.vega` abrir `/settings/cifrado` y probar `GET /api/v1/cifrado/claves`.
- **Esperado:**
  - Se crea la versión 1 «activa» con proveedor, referencia enmascarada y huella corta; no se ve la clave de datos ni la clave maestra.
  - Los nuevos secretos de la empresa se guardan en el formato de sobre y los ficheros nuevos con cabecera de sobre.
  - Luis (y cualquier rol sin `cifrado.administrar`) recibe 403.
  - Queda `CREATE` en la auditoría con proveedor y referencia enmascarada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-151 · Cifrado: rotar, comprobar y recifrar
- **Ruta:** `/settings/cifrado` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** auditoría
- **Precondición:** Clave activa (UAT-SEG-150) y secretos y ficheros cifrados con ella.
- **Pasos:**
  1. Pulsar la acción de rotación para crear la versión 2.
  2. Comprobar que lo cifrado con la versión 1 sigue abriéndose (abrir el documento y usar la integración).
  3. Pulsar «Comprobar con el KMS».
  4. Pulsar «Recifrar» y ver el resultado.
  5. Intentar abrir con un `curl` el criptograma de la empresa A desde la B (si se tiene).
- **Esperado:**
  - La versión 1 pasa a «retirada» y sigue descifrando lo suyo; la 2 queda activa.
  - «Comprobar» desenvuelve cada versión con su KMS y confirma la huella (no revela la clave).
  - «Recifrar» pasa los secretos a la versión activa y da el recuento de recifrados e ilegibles.
  - Un criptograma copiado a otra empresa o versión no se abre (422 `kms_sobre_no_valido`).
  - Quedan `ROTATE`, `VERIFY` y `REENCRYPT` en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-152 · Informe de cifrado firmado y verificable
- **Ruta:** `/settings/cifrado` · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** auditoría
- **Precondición:** Clave activa en B.
- **Pasos:**
  1. Pulsar «Generar informe» y descargar el JSON `contecflow-cifrado-en-reposo/v1`.
  2. Leer los avisos (claves sin activar, secretos sin sobre, ficheros sin cifrar, S3 sin cifrado, base de datos sin evidencia).
  3. Verificar la firma Ed25519 como en UAT-SEG-112, y alterar un campo y repetir.
- **Esperado:**
  - El informe lleva claves (versión, proveedor, referencia enmascarada, estado, huella corta), comprobación de cada versión, secretos por formato, muestra de ficheros con cabecera, y los avisos que correspondan (`bd_sin_evidencia`, etc.).
  - La firma es correcta con el fichero intacto y falla si se altera.
  - Queda `GENERATE` con la huella SHA-256 del documento.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-153 · Los secretos no salen nunca por la API, la pantalla ni el log
- **Ruta:** Integraciones, credenciales, ajustes · **Rol:** admin (usuario `admin.b`, empresa B) · **Tipo:** seguridad
- **Precondición:** Una credencial guardada (por ejemplo un token de integración o la clave de un proveedor de IA) y un secreto TOTP activo.
- **Pasos:**
  1. Abrir la pantalla de credenciales y recargar: comprobar qué se ve del secreto guardado.
  2. Pedir por la API la lista de credenciales y la de proveedores de IA y buscar el secreto.
  3. Intentar guardar un secreto de integración desde el editor genérico de ajustes (Config. dinámica).
  4. Buscar el secreto en el log de la API y en la auditoría.
  5. Probar el cambio de un secreto y comprobar qué guarda la auditoría.
- **Esperado:**
  - Los campos de secreto salen siempre vacíos o enmascarados; nunca el valor en claro ni el sobre.
  - El editor genérico rechaza guardar un secreto con `ajuste_secreto_en_credenciales`; se guarda solo en Credenciales (cifrado).
  - Ni el log ni la auditoría contienen el secreto; la auditoría del cambio guarda la huella del valor cifrado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-154 · IP de los auditores externos: fuera de la cadena, con huella
- **Ruta:** Auditorías y Certificaciones (acceso de auditor externo) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Un enlace de auditor externo activo en Auditorías (o acceso temporal de auditor en Certificaciones). Superadmin con la empresa de la demo elegida.
- **Pasos:**
  1. Abrir el enlace del auditor en una ventana sin sesión y consultar una auditoría.
  2. Como administrador abrir el registro de accesos de ese enlace y leer la IP de cada consulta.
  3. Abrir la auditoría común de la empresa y localizar las entradas `EXTERNAL_READ` o `AUDITOR_READ`.
  4. Como `luis.vega` intentar ver el registro de accesos del auditor.
- **Esperado:**
  - El registro del acceso (visible a `auditorias.administrar` o `certificaciones.auditar`) muestra la IP de cada consulta.
  - Las entradas de la cadena llevan una referencia y una huella de la IP, **no** la IP en claro (la columna de IP de la entrada está vacía).
  - Nadie ve la IP desde la cadena; Luis no ve el registro (403).
  - El token del enlace no se guarda (solo su huella SHA-256) y el enlace del auditor falla con el mismo 401 para cualquier token no válido.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-155 · IP de accesos externos: retención, supresión y bloqueo legal
- **Ruta:** `/settings/grc` (Retención), Certificaciones · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Consultas de un auditor externo (UAT-SEG-154). `EXTERNAL_ACCESS_IP_RETENTION_DAYS` en su valor por defecto (365; mínimo 30).
- **Pasos:**
  1. En Config. dinámica (grupo Auditoría) poner `EXTERNAL_ACCESS_IP_RETENTION_DAYS` a 30 y aplicar la vista previa de retención sobre el tipo «IP de accesos externos».
  2. Poner un bloqueo legal sobre el acceso del auditor y aplicar la retención.
  3. Suprimir los datos del auditor (supresión RGPD de la ficha del auditor) con el bloqueo puesto y después sin él.
  4. Verificar la cadena de auditoría (UAT-SEG-111) tras la supresión.
- **Esperado:**
  - La retención borra las IP más antiguas que el plazo (vistas en la vista previa) salvo las bloqueadas.
  - Con bloqueo legal la supresión se rechaza («Está bajo bloqueo legal y no se puede suprimir»; para el auditor, «El auditor está bajo bloqueo legal: no se pueden suprimir sus datos»); sin él, la supresión borra las IP.
  - La cadena sigue «íntegra» después: lo sellado no se reescribe.
  - La copia RGPD del auditor lleva sus consultas con IP.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-156 · Avisos de seguridad del producto
- **Ruta:** `POST /api/v1/certificaciones/contecflow/avisos-seguridad` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Sesión de superadmin (`jar_admin`). El registro público de avisos está en `docs/seguridad/avisos_de_seguridad.md` (sin avisos publicados a la fecha de redacción).
- **Pasos:**
  1. Como superadmin enviar un aviso: `curl -s -i -b jar_admin -c jar_admin -H "$ORIGEN" -H "Content-Type: application/json" -d '{"titulo":"Aviso de prueba UAT","gravedad":"media","descripcion":"Solo prueba","version_corregida":"0.0.1","referencia":"UAT-AVISO-1"}' $BASE/api/v1/certificaciones/contecflow/avisos-seguridad`.
  2. Probar con `gravedad` inválida (`"gravedad":"gravisima"`) y con `titulo` vacío.
  3. Como `admin.b` y como `admin` de la demo, mirar la campana.
  4. Como `luis.vega`, mismo envío.
  5. Mirar la auditoría.
- **Esperado:**
  - El aviso llega a los **administradores de todas las empresas** (campana) en su idioma, sin ids.
  - `gravedad` inválida o título vacío: 422.
  - Luis recibe 403 `capacidad_requerida` (solo `certificaciones.administrar`).
  - Queda `NOTIFY` con recurso `aviso_seguridad` en la auditoría.
  - Anotar el aviso de prueba en `avisos_de_seguridad.md` solo si no es de prueba (este se descarta).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-157 · Nunca identificadores en las pantallas de seguridad
- **Ruta:** Seguridad de cuentas, GRC, Elevación, Cifrado, Clasificación, Retención, Auditoría, RGPD · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Superadmin con la empresa de la demo elegida; haber generado datos en los casos anteriores.
- **Pasos:**
  1. Recorrer cada pantalla de seguridad de este fichero en español, inglés y chino.
  2. Mirar tablas, avisos, toasts, tooltips, el registro de auditoría, el informe de cumplimiento y los PDF/CSV exportados.
  3. Buscar con la herramienta de búsqueda de la página patrones de UUID (`[0-9a-f]{8}-[0-9a-f]{4}-`), claves técnicas (`pam.aprobar`, `organization_id`) y nombres de tablas.
- **Esperado:**
  - No se ve ningún UUID, id interno ni nombre técnico: las personas aparecen por nombre, las elevaciones por código `ELV-nnnn`, los niveles por su nombre, las capacidades por su descripción y los bloqueos por la referencia del caso.
  - Si aparece alguno, el caso es KO y se anota la pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-158 · Pruebas de intrusión automáticas (ZAP y nuclei)
- **Ruta:** `./setup.sh pruebas-intrusion` · **Rol:** responsable del UAT (acceso al servidor de pruebas) · **Tipo:** seguridad
- **Precondición:** Docker arrancado. **Solo contra la aplicación de pruebas propia o de preproducción, en una ventana acordada; nunca contra un sistema ajeno ni sin permiso** (el escaneo activo de ZAP envía miles de peticiones).
- **Pasos:**
  1. Ejecutar `./setup.sh pruebas-intrusion http://localhost:8080` (en Windows `setup.bat pruebas-intrusion http://localhost:8080`; para una prueba corta, `--sin-zap`).
  2. Abrir `informes/intrusion/intrusion-<fecha>/resumen.md` y `resumen.json`.
  3. Opcionalmente repetir con `INTRUSION_TOKEN=<token de un administrador de pruebas>` para el escaneo autenticado.
  4. Comprobar la salida del comando y su código de salida.
- **Esperado:**
  - nuclei (plantillas del producto) sin hallazgos: cabeceras de seguridad, `/docs` y `/metrics` cerrados en producción, `.env` y `.git` no servidos, CORS que no refleja orígenes ajenos, JWT con `alg: none` rechazados, errores sin trazas, cookies con `HttpOnly`/`SameSite`.
  - ZAP sin hallazgos críticos ni altos (umbral `INTRUSION_FALLA_DESDE`=`high`); los de nivel medio o inferior se revisan y se aceptan con motivo o se abren como CAPA en Certificaciones.
  - El comando sale con 1 si hay un hallazgo de ese nivel o mayor; el informe lleva huella SHA-256 y no contiene datos personales.
  - La lista de comprobación del tercero está en `docs/seguridad/plan_de_pruebas_de_intrusion.md` (la prueba manual por un tercero es opcional y no forma parte de este UAT).
- **Resultado:** ☐ OK ☐ KO — notas:

## Revisión PENDIENTE 94 D (21-12-2026)

### UAT-SEG-159 · Salud compuesta del cliente: solo con «clientes.dirigir» y de la propia empresa
- **Ruta:** API `GET /api/v1/clients/{id}/health-composite` y `/customers/{id}/health-composite` · **Rol:** employee y admin · **Tipo:** seguridad
- **Precondición:** un cliente de la empresa de la demo y otro de una segunda empresa.
- **Pasos:**
  1. Con un empleado (sin «clientes.dirigir») pedir la salud compuesta del cliente de su empresa.
  2. Con admin pedirla del cliente de su empresa y del de la otra empresa.
- **Esperado:**
  - El empleado recibe 403 (antes bastaba la sesión y veía presupuesto, NPS y tickets de cualquier cliente).
  - Admin ve la de su cliente; el de la otra empresa da 404.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-160 · Regla SoD repetida
- **Ruta:** Ajustes → Seguridad → GRC y segregación de funciones · **Rol:** admin · **Tipo:** negativo
- **Precondición:** existe la regla «facturas: crear / aprobar».
- **Pasos:**
  1. Crear otra regla con las mismas dos operaciones, y otra con el orden invertido («aprobar / crear»).
  2. Editar otra regla para que quede con ese mismo par.
- **Esperado:**
  - Las tres veces sale «Ya hay una regla de segregación de funciones con esas dos operaciones» (409) en el idioma de la persona y no se guarda nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-161 · Reservas de recurso y políticas en la cadena de auditoría
- **Ruta:** `/resources` (mapa de calor → nueva reserva) y `/settings/policies` · **Rol:** pm y admin · **Tipo:** auditoría
- **Precondición:** sesión de pm y de admin.
- **Pasos:**
  1. Con pm crear una reserva de recurso.
  2. Con admin crear una tabla de referencia, guardar sus filas, editarla y borrarla; crear, guardar, publicar, activar/desactivar y retirar una política.
  3. Abrir Auditoría y verificar la cadena.
- **Esperado:**
  - Cada paso tiene su entrada (`resource_bookings`, `politica_tablas`, `politicas`: CREATE, UPDATE, PUBLISH, RETIRE, DELETE) con antes y después, y la cadena HMAC se verifica bien.
- **Resultado:** ☐ OK ☐ KO — notas:

## Revisión PENDIENTE 95a (21-12-2026)

### UAT-SEG-162 · Código y nombre de una regla SoD
- **Ruta:** `/settings/grc` (Segregación SoD) · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Superadmin con la empresa de la demo elegida.
- **Pasos:**
  1. Pulsar «Nueva regla SoD», elegir dos acciones que no sean ya una regla y dejar «Nombre de la regla» vacío (o solo espacios).
  2. Escribir un nombre y pulsar «Crear regla».
  3. Editar la regla: el título dice su código; cambiar el nombre y guardar.
  4. Cambiar el idioma de la persona a inglés y luego a chino y volver a la pestaña.
- **Esperado:**
  - Sin nombre no se puede guardar (botón desactivado; la API responde 422).
  - La regla nueva recibe el siguiente código de la serie («SOD-017» si había 16) y sale como «SOD-017 · Nombre»; el código no se puede cambiar.
  - El nombre cambiado se guarda y queda en la auditoría GRC con el código.
  - Las reglas de serie salen con su nombre en inglés y en chino; la nueva conserva el nombre escrito.
  - En Configuración › Numeración aparece la serie «Regla SoD».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-163 · Antivirus en todas las subidas (PENDIENTE 121)
- **Ruta:** `/documents`, `/expenses`, portal de clientes (conversaciones), `/conocimiento` · **Rol:** empleado y cliente del portal · **Tipo:** negativo
- **Precondición:** `CLAMAV_ENABLED=true` y el servicio `clamav` levantado (`docker compose --profile antivirus up -d clamav`); un fichero `eicar.txt` con la firma de prueba EICAR.
- **Pasos:**
  1. Subir `eicar.txt` a un documento, como recibo de un gasto, como adjunto del cliente en el portal y a la base de conocimiento.
  2. Subir un PDF normal en los mismos sitios.
  3. Como admin, abrir la Auditoría y filtrar por acción `UPLOAD_BLOCKED`.
- **Esperado:**
  - Cada subida de `eicar.txt` se rechaza con «El antivirus ha bloqueado el archivo» (422 `antivirus_bloqueado`), en el idioma de quien sube; no se guarda nada.
  - El PDF normal se guarda como siempre.
  - Hay una entrada `UPLOAD_BLOCKED` por cada bloqueo, con la ruta y la firma, sin el contenido del fichero.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SEG-164 · Antivirus caído (PENDIENTE 121)
- **Ruta:** `/documents` · **Rol:** empleado · **Tipo:** negativo
- **Precondición:** `CLAMAV_ENABLED=true` y el contenedor `clamav` parado.
- **Pasos:**
  1. Con `CLAMAV_SI_NO_RESPONDE=rechazar` (por defecto), subir un PDF.
  2. Con `CLAMAV_SI_NO_RESPONDE=aceptar` y la API reiniciada, subir el mismo PDF.
- **Esperado:**
  - Paso 1: «El antivirus no está disponible ahora y no se ha guardado el archivo…» (503 `antivirus_no_disponible`).
  - Paso 2: se guarda y el registro de la API muestra el aviso «se acepta el fichero sin analizar».
- **Resultado:** ☐ OK ☐ KO — notas:
