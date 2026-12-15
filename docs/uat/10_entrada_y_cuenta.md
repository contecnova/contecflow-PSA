# UAT · Entrada y cuenta (ENT)

Este fichero cubre la entrada a contecflow y todo lo que cada persona hace con su propia cuenta y con la cabecera de la aplicación: inicio de sesión (usuario y contraseña, selector y código de empresa, SSO, passkeys), contraseña olvidada y restablecida, segundo factor (TOTP, passkeys/WebAuthn, códigos de respaldo), cierre de sesión, panel de perfil (perfil, apariencia, idioma, seguridad, avisos), selector de empresa activa, búsqueda global, menú «Crear nuevo», campana de notificaciones y panel de alertas, editor del menú lateral, atajos de teclado, comando de voz, chat interno y panel del asistente Nexus. Los usuarios de la demo son `admin` (superadmin), `ana.torres` y `carlos.ruiz` (pm), `luis.vega`, `marta.gil`, `sara.lope`, `diego.mora` y `elena.pardo` (employee) y `rrhh` (hr); la contraseña de cada uno está en 00_preparacion.md. Las pruebas de acceso denegado, sesiones y MFA de fondo están además en 01_roles_y_accesos.md y 02_seguridad.md.

| Pantalla | Ruta | Casos |
|---|---|---|
| Inicio de sesión | `/login` | UAT-ENT-001 a UAT-ENT-014 (14) |
| Contraseña olvidada | `/login` | UAT-ENT-015 a UAT-ENT-018 (4) |
| Restablecer la contraseña | `/reset-password` | UAT-ENT-019 a UAT-ENT-026 (8) |
| Segundo factor tras la contraseña (TOTP y códigos de respaldo) | `/settings/mfa` | UAT-ENT-027 a UAT-ENT-032 (6) |
| Passkeys y WebAuthn en el inicio de sesión | `/login` | UAT-ENT-033 a UAT-ENT-036 (4) |
| Inicio de sesión con SSO | `/login` | UAT-ENT-037 a UAT-ENT-040 (4) |
| Cierre de sesión y suplantación de soporte | `/login` | UAT-ENT-041 a UAT-ENT-044 (4) |
| Panel de perfil: pestaña Perfil | `Cabecera → nombre de la persona (panel lateral)` | UAT-ENT-045 a UAT-ENT-049 (5) |
| Panel de perfil: Apariencia (tema, acento, densidad) | `Cabecera → perfil → Apariencia` | UAT-ENT-050 a UAT-ENT-054 (5) |
| Panel de perfil: Idioma | `Cabecera → perfil → Idioma` | UAT-ENT-055 a UAT-ENT-057 (3) |
| Panel de perfil: Seguridad (contraseña, MFA, passkeys) | `Cabecera → perfil → Seguridad` | UAT-ENT-058 a UAT-ENT-065 (8) |
| Panel de perfil: Avisos | `Cabecera → perfil → Avisos` | UAT-ENT-066 a UAT-ENT-068 (3) |
| Selector de empresa activa | `Cabecera (selector de empresa)` | UAT-ENT-069 a UAT-ENT-072 (4) |
| Búsqueda global | `Cabecera → icono de búsqueda (Ctrl/Cmd + K)` | UAT-ENT-073 a UAT-ENT-079 (7) |
| Menú «Crear nuevo» | `Cabecera → botón «Crear nuevo»` | UAT-ENT-080 a UAT-ENT-084 (5) |
| Campana de notificaciones y panel de alertas | `Cabecera → campana / alertas` | UAT-ENT-085 a UAT-ENT-089 (5) |
| Editor del menú lateral | `Menú lateral → «Personalizar menú»` | UAT-ENT-090 a UAT-ENT-094 (5) |
| Atajos de teclado | `Toda la aplicación (tecla «?»)` | UAT-ENT-095 a UAT-ENT-099 (5) |
| Comandos de voz | `Cabecera → icono de micrófono` | UAT-ENT-100 a UAT-ENT-104 (5) |
| Chat interno global | `Cabecera → icono de chat` | UAT-ENT-105 a UAT-ENT-110 (6) |
| Panel del asistente Nexus | `Cabecera → icono «Asistente IA» (Ctrl/Cmd + I)` | UAT-ENT-111 a UAT-ENT-116 (6) |
| Comprobaciones transversales de la cabecera | `Toda la aplicación` | UAT-ENT-117 a UAT-ENT-118 (2) |

Total: 118 casos.

## Inicio de sesión (`/login`)

### UAT-ENT-001 · Entrar con usuario y contraseña correctos
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sin sesión iniciada; navegador sin sesión previa. La contraseña de cada usuario es la de la demo (ver 00_preparacion.md).
- **Pasos:**
  1. Abrir `/login`.
  2. Escribir el usuario en «Usuario o correo electrónico» y la contraseña en «Contraseña».
  3. Pulsar «Acceder a Contecflow».
- **Esperado:**
  - Mientras se valida, el botón muestra «Iniciando sesión...».
  - Se abre la página de inicio de esa persona: «Mi panel de trabajo» para un empleado.
  - La cabecera muestra su nombre y el menú lateral solo trae las pantallas que su rol permite.
  - En la pantalla de entrada se ve el pie «Contecflow PSA · Plataforma Enterprise».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-002 · Entrar con el correo en lugar del usuario
- **Ruta:** `/login` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sin sesión. La contraseña de cada usuario es la de la demo (ver 00_preparacion.md).
- **Pasos:**
  1. En «Usuario o correo electrónico» escribir `ana.torres@example.com` y su contraseña.
  2. Pulsar «Acceder a Contecflow».
- **Esperado:**
  - Entra igual que con el usuario.
  - La página de inicio de un PM es «Panel de proyectos» (salud del portfolio).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-003 · La página de inicio depende del rol
- **Ruta:** `/login` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Sin sesión.
- **Pasos:**
  1. Entrar como `rrhh`.
  2. Cerrar sesión y entrar como `admin`.
  3. Cerrar sesión y entrar como `luis.vega`.
- **Esperado:**
  - RRHH aterriza en «Panel de equipo».
  - La dirección aterriza en «Panel de proyectos».
  - El empleado aterriza en «Mi panel de trabajo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-004 · Contraseña incorrecta
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Sin sesión.
- **Pasos:**
  1. Escribir el usuario `luis.vega` y una contraseña equivocada.
  2. Pulsar «Acceder a Contecflow».
- **Esperado:**
  - Aparece el mensaje «Usuario o contraseña incorrectos» (o el que devuelva el servidor).
  - No se entra y se puede reintentar.
  - El mensaje no revela si el usuario existe.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-005 · Campos vacíos
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Sin sesión.
- **Pasos:**
  1. Dejar usuario y contraseña vacíos y pulsar «Acceder a Contecflow».
  2. Escribir solo el usuario y pulsar de nuevo.
- **Esperado:**
  - Aparece «Por favor introduce usuario y contraseña» y no se hace ninguna petición de acceso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-006 · Mostrar y ocultar la contraseña
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sin sesión.
- **Pasos:**
  1. Escribir una contraseña.
  2. Pulsar el icono del ojo («Mostrar contraseña»).
  3. Pulsar de nuevo («Ocultar contraseña»).
- **Esperado:**
  - El texto pasa a verse en claro y vuelve a ocultarse; el icono cambia su nombre accesible entre «Mostrar contraseña» y «Ocultar contraseña».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-007 · Bloqueo tras demasiados intentos fallidos
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Usuario `sara.lope` sin bloqueo previo. El número máximo de intentos es el configurado (5 por defecto).
- **Pasos:**
  1. Fallar la contraseña de `sara.lope` tantas veces como permite la configuración.
  2. Intentar entrar con la contraseña correcta.
  3. Entrar como `admin` y abrir Ajustes → Seguridad de cuentas; localizar a Sara y pulsar el botón de desbloqueo.
  4. Volver a entrar como `sara.lope`.
- **Esperado:**
  - Tras superar el límite, el acceso se rechaza aunque la contraseña sea correcta y se muestra el mensaje del servidor.
  - El bloqueo aparece en Seguridad de cuentas y el desbloqueo lo quita.
  - Después del desbloqueo, Sara entra con normalidad.
  - Los intentos fallidos y el desbloqueo quedan en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-008 · Aviso de sesión caducada
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión iniciada como `luis.vega`.
- **Pasos:**
  1. Dejar la sesión sin actividad hasta que caduque (o invalidar la sesión desde Ajustes → Seguridad de cuentas con otra sesión de administración).
  2. Intentar abrir cualquier pantalla.
- **Esperado:**
  - Se vuelve a `/login` y se muestra el aviso «Tu sesión ha expirado. Por favor inicia sesión de nuevo.»
  - Tras volver a entrar se llega a la pantalla que se intentaba abrir (enlace profundo recordado).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-009 · Enlace profundo sin sesión
- **Ruta:** `/login` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sin sesión.
- **Pasos:**
  1. Escribir directamente la dirección `/projects` en el navegador.
  2. En la pantalla de entrada, iniciar sesión como `ana.torres`.
- **Esperado:**
  - Se redirige a `/login` y, tras entrar, se abre «Proyectos» y no la página de inicio por defecto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-010 · Quien ya tiene sesión no ve la pantalla de entrada
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión iniciada como `luis.vega`.
- **Pasos:**
  1. Escribir `/login` en el navegador.
- **Esperado:**
  - No se muestra el formulario: se redirige a la pantalla de inicio o al destino pendiente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-011 · Código de empresa (modo «código de empresa»)
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** La instalación está configurada para entrar con código de empresa (Ajustes de instalación). Sin sesión.
- **Pasos:**
  1. Abrir `/login`: aparece el campo «Empresa» con el texto «Código de tu empresa».
  2. Dejar el código vacío y pulsar «Acceder a Contecflow».
  3. Escribir el código correcto de la empresa de la demo, usuario y contraseña.
  4. Pulsar «Acceder a Contecflow».
- **Esperado:**
  - Con el código vacío se muestra «Escribe el código de tu empresa».
  - Con el código correcto se entra en esa empresa.
  - Con un código de otra empresa o inexistente el acceso se rechaza con el mensaje de credenciales incorrectas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-012 · Elegir empresa al pertenecer a varias
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Instalación en modo «correo y selector» y un usuario que pertenezca a dos empresas.
- **Pasos:**
  1. Entrar con ese usuario y su contraseña.
  2. En la pantalla «Perteneces a varias empresas. ¿En cuál quieres entrar?» elegir una empresa.
- **Esperado:**
  - Se muestra la lista de empresas por nombre (nunca por identificador).
  - Al elegir una se inicia sesión en ella y la cabecera muestra los datos de esa empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-013 · Pantalla de entrada en tres idiomas
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Sin sesión.
- **Pasos:**
  1. Abrir `/login` y cambiar el idioma desde el selector de idioma de la entrada (español, inglés y chino).
  2. Comparar etiquetas, botón, pie y mensajes de error en cada idioma.
- **Esperado:**
  - Todo el texto de la entrada cambia de idioma sin mezclar idiomas ni mostrar claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-014 · Mensaje de error con el servidor caído
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Detener el servicio de aplicación (solo en entorno de pruebas).
- **Pasos:**
  1. Intentar entrar con credenciales válidas.
- **Esperado:**
  - Se muestra un mensaje de error legible y la pantalla no se queda en blanco ni muestra trazas técnicas.
- **Resultado:** ☐ OK ☐ KO — notas:

## Contraseña olvidada (`/login`)

El formulario de «¿Olvidaste tu contraseña?» vive dentro de la propia pantalla de entrada.

### UAT-ENT-015 · Pedir el enlace de restablecimiento con un usuario existente
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sin sesión. Correo de la demo capturado en la bandeja de pruebas (00_preparacion.md).
- **Pasos:**
  1. En `/login` pulsar «¿Olvidaste tu contraseña?».
  2. Escribir `luis.vega@example.com` en el campo de correo o usuario.
  3. Pulsar «Enviar enlace».
- **Esperado:**
  - Mientras se envía el botón dice «Enviando...».
  - Aparece «Si la cuenta existe, recibirás un email con instrucciones.»
  - En la bandeja de pruebas llega un correo con un enlace a `/reset-password`.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-016 · El mensaje es igual con una cuenta que no existe
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sin sesión.
- **Pasos:**
  1. Pulsar «¿Olvidaste tu contraseña?».
  2. Escribir `nadie.noexiste@example.com` y pulsar «Enviar enlace».
- **Esperado:**
  - Se muestra exactamente el mismo mensaje «Si la cuenta existe, recibirás un email con instrucciones.» (no se puede saber si la cuenta existe).
  - No llega ningún correo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-017 · Campo vacío al pedir el enlace
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Sin sesión.
- **Pasos:**
  1. Pulsar «¿Olvidaste tu contraseña?».
  2. Dejar el campo vacío y pulsar «Enviar enlace».
- **Esperado:**
  - Aparece «Introduce tu email o usuario» y no se envía nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-018 · Volver al inicio de sesión desde el formulario
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sin sesión.
- **Pasos:**
  1. Pulsar «¿Olvidaste tu contraseña?».
  2. Pulsar «Volver al inicio de sesión».
- **Esperado:**
  - Se vuelve al formulario normal de usuario y contraseña.
- **Resultado:** ☐ OK ☐ KO — notas:

## Restablecer la contraseña (`/reset-password`)

### UAT-ENT-019 · Restablecer con un enlace válido
- **Ruta:** `/reset-password` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Correo de restablecimiento recibido en el caso anterior (enlace con código en la dirección).
- **Pasos:**
  1. Abrir el enlace del correo.
  2. En «Nueva contraseña» escribir una contraseña nueva que cumpla las reglas mostradas.
  3. En «Confirma la contraseña» repetirla.
  4. Pulsar «Actualizar contraseña».
- **Esperado:**
  - Mientras guarda el botón muestra «Actualizando...».
  - Aparece «Contraseña actualizada correctamente.»
  - El enlace «Volver al inicio de sesión» lleva a `/login` y con la contraseña nueva se entra.
  - El cambio queda en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-020 · Indicador de fuerza de la contraseña
- **Ruta:** `/reset-password` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Enlace de restablecimiento válido abierto.
- **Pasos:**
  1. Escribir «abc» en «Nueva contraseña».
  2. Ampliarla y añadir mayúsculas, números y símbolos hasta una contraseña larga.
- **Esperado:**
  - El indicador recorre las etiquetas «Muy débil», «Débil», «Aceptable», «Buena», «Fuerte» y «Excelente» según crece la calidad.
  - Se listan las reglas de la empresa (longitud entre mínimo y máximo, composición, que no sea común, que no contenga usuario, correo o nombre, distinta de las últimas).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-021 · Las contraseñas no coinciden
- **Ruta:** `/reset-password` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Enlace válido abierto.
- **Pasos:**
  1. Escribir una contraseña nueva y otra distinta en la confirmación.
  2. Pulsar «Actualizar contraseña».
- **Esperado:**
  - Aparece «Las contraseñas no coinciden.» y no se cambia nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-022 · Contraseña nueva vacía
- **Ruta:** `/reset-password` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Enlace válido abierto.
- **Pasos:**
  1. Dejar «Nueva contraseña» vacía y pulsar «Actualizar contraseña».
- **Esperado:**
  - Aparece «Introduce una nueva contraseña.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-023 · Contraseña que infringe la política
- **Ruta:** `/reset-password` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Enlace válido abierto.
- **Pasos:**
  1. Probar con la contraseña actual, con una contraseña común («password1») y con una que contenga el usuario.
- **Esperado:**
  - El servidor la rechaza con el mensaje de la regla incumplida (historial, común o datos personales) o «No se pudo restablecer la contraseña.» y la contraseña anterior sigue valiendo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-024 · Enlace inválido o incompleto
- **Ruta:** `/reset-password` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Sin sesión.
- **Pasos:**
  1. Abrir `/reset-password` sin código y después con un código inventado.
- **Esperado:**
  - Se muestra «El enlace de restablecimiento es inválido o está incompleto.» y no se puede cambiar la contraseña.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-025 · El enlace solo vale una vez
- **Ruta:** `/reset-password` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Enlace ya usado en el primer caso.
- **Pasos:**
  1. Abrir de nuevo el mismo enlace y repetir el cambio.
- **Esperado:**
  - El segundo uso se rechaza con un error y la contraseña no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-026 · Quien ya tiene sesión no ve la pantalla
- **Ruta:** `/reset-password` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión iniciada.
- **Pasos:**
  1. Escribir `/reset-password` en el navegador.
- **Esperado:**
  - Se redirige a la página de inicio sin mostrar el formulario.
- **Resultado:** ☐ OK ☐ KO — notas:

## Segundo factor tras la contraseña (TOTP y códigos de respaldo) (`/login`)

### UAT-ENT-027 · Entrar con código de la aplicación autenticadora
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** La cuenta tiene MFA TOTP activado (caso de activación en 19_configuracion.md, Seguridad MFA) y una aplicación autenticadora con su código.
- **Pasos:**
  1. Entrar con usuario y contraseña correctos.
  2. En el paso «Tu cuenta requiere un segundo paso de verificación. Introduce el código del autenticador.» escribir el código de 6 dígitos.
  3. Pulsar «Verificar código».
- **Esperado:**
  - Mientras valida, el botón muestra «Verificando...».
  - Se inicia sesión y se llega a la página de inicio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-028 · Código incorrecto o vacío
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Cuenta con MFA activado, en el paso del segundo factor.
- **Pasos:**
  1. Pulsar «Verificar código» con el campo vacío.
  2. Escribir un código equivocado y pulsar «Verificar código».
- **Esperado:**
  - Con el campo vacío aparece «Introduce un código MFA válido para continuar.»
  - Con un código equivocado el servidor lo rechaza y no se entra.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-029 · Entrar con un código de respaldo
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Cuenta con MFA y códigos de respaldo guardados.
- **Pasos:**
  1. En el paso del segundo factor escribir uno de los códigos de respaldo (8 caracteres; el texto de ayuda lo indica).
  2. Pulsar «Verificar código».
- **Esperado:**
  - Se entra. Ese código de respaldo no vuelve a valer.
  - En Ajustes → Seguridad MFA el contador de códigos de respaldo restantes baja en uno.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-030 · Recordar este dispositivo
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Cuenta con MFA y la empresa permite recordar dispositivos.
- **Pasos:**
  1. En el paso del segundo factor marcar «Recordar este dispositivo» y verificar.
  2. Cerrar sesión y volver a entrar con usuario y contraseña desde el mismo navegador.
- **Esperado:**
  - La segunda vez no se pide el código hasta la fecha que fija la empresa.
  - El dispositivo aparece en la lista de dispositivos de confianza de Ajustes → Seguridad de cuentas con su caducidad.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-031 · Cancelar el segundo factor
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Cuenta con MFA, en el paso del segundo factor.
- **Pasos:**
  1. Pulsar «Volver al inicio de sesión».
- **Esperado:**
  - Se vuelve al formulario de usuario y contraseña sin haber iniciado sesión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-032 · Activar y desactivar el MFA TOTP
- **Ruta:** `/settings/mfa` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Cuenta sin MFA y una aplicación autenticadora (Google Authenticator, Authy…). Ajustes → Seguridad MFA.
- **Pasos:**
  1. Pulsar «Activar MFA» (mientras genera dice «Generando...»).
  2. En «Paso 1 — Escanea el código QR» escanear el QR.
  3. En «Paso 2 — Introduce el código de 6 dígitos» escribir un código erróneo y pulsar el botón de verificar.
  4. Escribir el código correcto.
  5. Guardar los códigos de respaldo mostrados y pulsar «Entendido, los he guardado».
  6. Después pulsar «Desactivar MFA», escribir el código actual y pulsar «Confirmar desactivación».
- **Esperado:**
  - El código erróneo muestra «Código incorrecto. Inténtalo de nuevo.»
  - Con el correcto aparece «MFA activado correctamente», se ven 8 códigos de respaldo y la pantalla pasa a «MFA activado» con «Activado el {fecha} · {n} códigos de respaldo restantes».
  - Al desactivar, el estado vuelve a «MFA no activado».
  - La activación y la desactivación quedan en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

## Passkeys y WebAuthn en el inicio de sesión (`/login`)

### UAT-ENT-033 · Entrar con una passkey sin contraseña
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** La persona ya registró una passkey (caso del panel de perfil) y el navegador la soporta.
- **Pasos:**
  1. En `/login` pulsar «Entrar con passkey».
  2. Confirmar con la huella, Face ID o la llave de seguridad cuando el navegador lo pida.
- **Esperado:**
  - Mientras verifica el botón dice «Verificando...».
  - Se inicia sesión sin escribir contraseña.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-034 · Usar la passkey como segundo factor
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Cuenta con MFA y una passkey registrada.
- **Pasos:**
  1. Entrar con usuario y contraseña.
  2. En el paso del segundo factor pulsar «Usar mi passkey» y confirmar en el navegador.
- **Esperado:**
  - El botón solo aparece si la cuenta tiene passkeys; al confirmar se inicia sesión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-035 · Navegador sin soporte de passkeys
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Navegador sin WebAuthn (o desactivarlo en pruebas).
- **Pasos:**
  1. Pulsar «Entrar con passkey».
- **Esperado:**
  - Aparece «Este navegador no soporta passkeys» y no ocurre nada más.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-036 · Cancelar la confirmación de la passkey
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Navegador compatible.
- **Pasos:**
  1. Pulsar «Entrar con passkey» y cancelar el diálogo del navegador.
- **Esperado:**
  - Aparece «No se pudo entrar con la passkey» y se puede reintentar con contraseña.
- **Resultado:** ☐ OK ☐ KO — notas:

## Inicio de sesión con SSO (`/login`)

### UAT-ENT-037 · Entrar con un proveedor SSO configurado
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Hay un proveedor SSO activo en Ajustes → SSO (OIDC o SAML) y una cuenta de prueba en ese proveedor.
- **Pasos:**
  1. Abrir `/login`: hay un botón «Continuar con» seguido del nombre del proveedor y el separador «o con credenciales».
  2. Pulsar el botón.
  3. Autenticarse en el proveedor.
- **Esperado:**
  - Mientras redirige el botón dice «Redirigiendo...».
  - Al volver, la aplicación canjea el código y se inicia sesión.
  - En el perfil de esa persona se ve que su cuenta usa SSO.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-038 · SSO por dominio del correo
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Instalación en modo «correo y selector» y un proveedor asociado a un dominio.
- **Pasos:**
  1. En `/login` escribir en el usuario un correo del dominio asociado y esperar un instante.
  2. Cambiar el correo a otro dominio.
- **Esperado:**
  - Los botones de SSO aparecen o desaparecen según el dominio del correo escrito.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-039 · Fallo del proveedor SSO
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Proveedor SSO configurado con un secreto erróneo (entorno de pruebas).
- **Pasos:**
  1. Pulsar el botón del proveedor y completar el acceso.
- **Esperado:**
  - Se vuelve a `/login` con «No se pudo iniciar la autenticación con el proveedor seleccionado.» (o, en SAML, «El proveedor SAML no ha permitido el acceso» con el código) y sin sesión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-040 · La contraseña no se cambia en una cuenta SSO
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión iniciada con una cuenta SSO.
- **Pasos:**
  1. Abrir el panel de perfil y la pestaña «Seguridad».
- **Esperado:**
  - En lugar del formulario de contraseña se lee que la cuenta usa SSO y que la contraseña se gestiona desde el proveedor de identidad.
- **Resultado:** ☐ OK ☐ KO — notas:

## Cierre de sesión y suplantación de soporte (`/login`)

### UAT-ENT-041 · Cerrar sesión
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión iniciada como `luis.vega`.
- **Pasos:**
  1. Pulsar el botón «Cerrar sesión» de la cabecera.
  2. Pulsar el botón «Atrás» del navegador.
- **Esperado:**
  - Se vuelve a `/login`.
  - Tras «Atrás» no se muestran datos de la sesión cerrada: se vuelve a pedir el acceso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-042 · Cerrar sesión invalida la sesión en el servidor
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión iniciada; copiar la dirección de una pantalla.
- **Pasos:**
  1. Cerrar sesión.
  2. Abrir en otra pestaña la dirección copiada.
- **Esperado:**
  - Se redirige a `/login`; ninguna pantalla se muestra sin sesión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-043 · Cierre automático por inactividad
- **Ruta:** `/login` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Tiempo de inactividad configurado en Ajustes → Seguridad (reducirlo para la prueba).
- **Pasos:**
  1. Entrar y dejar la aplicación sin tocarla más del tiempo configurado.
  2. Mover el ratón o intentar navegar.
- **Esperado:**
  - Se cierra la sesión y la pantalla de entrada muestra el aviso de sesión caducada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-044 · Aviso permanente al entrar como soporte
- **Ruta:** `/login` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Superadmin con una empresa abierta mediante «Entrar como» (Plataforma → Empresas).
- **Pasos:**
  1. Entrar en una empresa con «Entrar como».
  2. Mirar la parte superior de cualquier pantalla.
  3. Pulsar «Salir».
- **Esperado:**
  - Se ve de forma permanente «Estás dentro como {nombre} (soporte: {soporte}). Todo queda auditado.»
  - Al pulsar «Salir» se recarga la página y se vuelve a la sesión del superadmin.
  - La entrada y la salida quedan en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

## Panel de perfil: pestaña Perfil (`Cabecera → nombre de la persona (panel lateral)`)

### UAT-ENT-045 · Abrir y cerrar el panel de perfil
- **Ruta:** `Cabecera → nombre de la persona (panel lateral)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión iniciada como `luis.vega`.
- **Pasos:**
  1. Pulsar el nombre o avatar de la persona en la cabecera.
  2. Comprobar las pestañas «Perfil», «Apariencia», «Idioma», «Seguridad» y «Avisos».
  3. Cerrar con la «✕» y repetir cerrando con la tecla Esc.
- **Esperado:**
  - Se abre un panel lateral con cinco pestañas.
  - En la pestaña Perfil se ven usuario, correo, departamento (o «Sin departamento») y datos editables.
  - Esc y la «✕» cierran el panel.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-046 · Editar nombre, apellidos, cargo y teléfono
- **Ruta:** `Cabecera → nombre de la persona (panel lateral)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel de perfil abierto en «Perfil».
- **Pasos:**
  1. Cambiar «Nombre», «Apellidos», «Cargo» y «Teléfono».
  2. Pulsar «Guardar perfil».
- **Esperado:**
  - Mientras guarda el botón dice «Guardando…» y después aparece el aviso «Perfil actualizado».
  - La cabecera y las listas de personas muestran el nombre nuevo.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-047 · Cambiar el correo de la cuenta
- **Ruta:** `Cabecera → nombre de la persona (panel lateral)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel de perfil abierto.
- **Pasos:**
  1. Escribir un correo nuevo en «Email» y pulsar «Guardar perfil».
- **Esperado:**
  - Aparece «Te hemos enviado un enlace a {correo}. Tu correo cambiará cuando lo abras con la sesión iniciada.»
  - El correo no cambia hasta abrir el enlace.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-048 · Validaciones del perfil
- **Ruta:** `Cabecera → nombre de la persona (panel lateral)` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Panel de perfil abierto.
- **Pasos:**
  1. Vaciar «Nombre» y pulsar «Guardar perfil».
  2. Escribir un correo mal formado.
- **Esperado:**
  - El servidor o el formulario rechazan los datos con un mensaje claro («Error al guardar») y el perfil no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-049 · Avatar por dirección
- **Ruta:** `Cabecera → nombre de la persona (panel lateral)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel de perfil abierto.
- **Pasos:**
  1. Escribir una dirección de imagen válida en «URL de avatar (opcional)» y guardar.
- **Esperado:**
  - La imagen aparece en la cabecera; con una dirección rota se muestran las iniciales.
- **Resultado:** ☐ OK ☐ KO — notas:

## Panel de perfil: Apariencia (tema, acento, densidad) (`Cabecera → perfil → Apariencia`)

### UAT-ENT-050 · Cambiar el tema de color
- **Ruta:** `Cabecera → perfil → Apariencia` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel abierto en «Apariencia».
- **Pasos:**
  1. Elegir sucesivamente «Freight Pro», «Oscuro clásico», «Midnight», «Slate», «Claro», «Alto contraste» y «Sistema».
  2. Pulsar «Guardar apariencia» con uno elegido.
  3. Recargar la página.
- **Esperado:**
  - El tema se aplica al instante en toda la aplicación.
  - Aparece «Apariencia guardada» y tras recargar se mantiene el tema.
  - Con «Sistema» sigue el tema claro u oscuro del sistema operativo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-051 · Contraste del tema Alto contraste
- **Ruta:** `Cabecera → perfil → Apariencia` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Tema «Alto contraste» activo.
- **Pasos:**
  1. Recorrer «Mi panel de trabajo», «Tareas» y el propio panel de perfil.
- **Esperado:**
  - Texto y fondo tienen contraste alto y ningún texto queda ilegible ni se pierden los bordes de los campos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-052 · Color de acento
- **Ruta:** `Cabecera → perfil → Apariencia` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel abierto en «Apariencia».
- **Pasos:**
  1. Pulsar cada muestra del acento (Índigo, Violeta, Verde azulado, Azul, Rosa, Ámbar, Verde, Coral).
  2. Elegir un color propio con el selector «Color personalizado».
  3. Pulsar la opción del acento del tema para volver al color por defecto.
  4. Guardar.
- **Esperado:**
  - Los botones, enlaces y elementos activos cambian al color elegido al instante.
  - La muestra activa queda marcada y se conserva al guardar y recargar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-053 · Densidad de la interfaz
- **Ruta:** `Cabecera → perfil → Apariencia` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel abierto en «Apariencia».
- **Pasos:**
  1. Elegir «Compacta», «Normal» y «Confortable» y guardar cada vez.
  2. Abrir «Tareas» para comparar.
- **Esperado:**
  - Los espaciados de tablas y tarjetas cambian entre las tres densidades y se recuerdan tras recargar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-054 · El tema viaja con la persona
- **Ruta:** `Cabecera → perfil → Apariencia` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Tema guardado distinto del de fábrica.
- **Pasos:**
  1. Cerrar sesión y entrar desde otro navegador.
- **Esperado:**
  - El tema, el acento y la densidad guardados se aplican también en el otro navegador.
- **Resultado:** ☐ OK ☐ KO — notas:

## Panel de perfil: Idioma (`Cabecera → perfil → Idioma`)

### UAT-ENT-055 · Cambiar el idioma de la aplicación
- **Ruta:** `Cabecera → perfil → Idioma` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Panel abierto en «Idioma».
- **Pasos:**
  1. Comprobar «Idioma activo:».
  2. Seleccionar English y pulsar «Guardar idioma».
  3. Repetir con 中文 y con Español.
- **Esperado:**
  - Aparece «Idioma cambiado a {idioma}».
  - El menú, los títulos y los botones cambian al instante.
  - Tras recargar o entrar desde otro navegador se mantiene el idioma elegido.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-056 · El botón de guardar idioma se desactiva sin cambios
- **Ruta:** `Cabecera → perfil → Idioma` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel abierto en «Idioma».
- **Pasos:**
  1. Abrir la pestaña sin elegir otro idioma.
- **Esperado:**
  - «Guardar idioma» está desactivado mientras el idioma elegido sea el activo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-057 · Cobertura de textos en inglés y chino
- **Ruta:** `Cabecera → perfil → Idioma` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Idioma inglés y luego chino activos.
- **Pasos:**
  1. Recorrer «Mi panel de trabajo», «Tareas», «Tiempo», «Proyectos» y el panel de perfil.
- **Esperado:**
  - Los textos de operador están traducidos; no aparecen claves sin traducir (por ejemplo `tasks.title`) ni mezcla de idiomas en menús y botones.
- **Resultado:** ☐ OK ☐ KO — notas:

## Panel de perfil: Seguridad (contraseña, MFA, passkeys) (`Cabecera → perfil → Seguridad`)

### UAT-ENT-058 · Cambiar la contraseña
- **Ruta:** `Cabecera → perfil → Seguridad` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Cuenta sin SSO. Panel abierto en «Seguridad».
- **Pasos:**
  1. En «Cambiar contraseña» escribir «Contraseña actual», «Nueva contraseña» (mínimo 8 caracteres) y «Confirmar nueva».
  2. Pulsar «Guardar seguridad».
  3. Cerrar sesión y entrar con la nueva.
- **Esperado:**
  - Aparece «Contraseña actualizada» y la nueva contraseña funciona.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-059 · Contraseña nueva demasiado corta o distinta
- **Ruta:** `Cabecera → perfil → Seguridad` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Panel abierto en «Seguridad».
- **Pasos:**
  1. Escribir una nueva de 5 caracteres.
  2. Escribir una nueva válida y una confirmación diferente.
- **Esperado:**
  - Con la confirmación distinta aparece «Las contraseñas no coinciden».
  - El botón «Guardar seguridad» está desactivado mientras falte la actual, la nueva, la confirmación o la nueva tenga menos de 8 caracteres.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-060 · Contraseña actual incorrecta
- **Ruta:** `Cabecera → perfil → Seguridad` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Panel abierto en «Seguridad».
- **Pasos:**
  1. Escribir una contraseña actual falsa y una nueva válida con su confirmación.
  2. Pulsar «Guardar seguridad».
- **Esperado:**
  - Aparece «Error al cambiar la contraseña» (o el motivo del servidor) y la contraseña no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-061 · Información de la sesión actual
- **Ruta:** `Cabecera → perfil → Seguridad` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel abierto en «Seguridad».
- **Pasos:**
  1. Mirar el bloque «Sesión actual».
- **Esperado:**
  - Se muestra «Último acceso:» con fecha y hora, o «No disponible» si no hay dato.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-062 · Ir a gestionar el MFA desde el perfil
- **Ruta:** `Cabecera → perfil → Seguridad` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel abierto en «Seguridad».
- **Pasos:**
  1. Con MFA desactivado, comprobar el texto «MFA desactivado. Actívalo para mayor seguridad.» y pulsar «Activar MFA».
  2. Con MFA activado, comprobar «MFA activado. Tu cuenta está protegida con autenticación de doble factor.» y pulsar «Gestionar MFA».
- **Esperado:**
  - El botón lleva a Ajustes → Seguridad MFA y cierra el panel.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-063 · Registrar, renombrar y quitar una passkey
- **Ruta:** `Cabecera → perfil → Seguridad` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Navegador con WebAuthn. Panel abierto en «Seguridad».
- **Pasos:**
  1. En «Passkeys» comprobar «Todavía no tienes passkeys.»
  2. Escribir un nombre en «Nombre de la passkey» (por ejemplo «Portátil») y pulsar «Añadir passkey»; confirmar en el navegador.
  3. Pulsar «Renombrar» y cambiar el nombre.
  4. Pulsar «Quitar» y confirmar.
- **Esperado:**
  - Aparece «Passkey añadida» y la lista muestra el nombre con «sin usar todavía» o «último uso».
  - El renombrado y la retirada se reflejan en la lista.
  - En un navegador sin soporte se lee «Este navegador no admite passkeys.»
  - El alta y la baja quedan en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-064 · Vincular y desvincular el bot de Teams
- **Ruta:** `Cabecera → perfil → Seguridad` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel abierto en «Seguridad».
- **Pasos:**
  1. En «Bot de Teams» pulsar «Pedir código».
  2. Comprobar la orden mostrada («Escribe al bot de Teams: … vale 30 minutos»).
  3. Si hay vínculo, pulsar «Quitar».
- **Esperado:**
  - Se muestra un código de un solo uso con su validez de 30 minutos.
  - Al quitar un vínculo aparece «Vínculo quitado» y el estado vuelve a «Sin vincular».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-065 · Pedir mis derechos RGPD
- **Ruta:** `Cabecera → perfil → Seguridad` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Panel abierto en «Seguridad».
- **Pasos:**
  1. En «Mis datos personales (RGPD)» elegir un derecho en «Derecho que quieres ejercer» y pulsar «Pedir».
  2. Revisar «Mis solicitudes».
- **Esperado:**
  - Aparece «Solicitud enviada. La empresa la revisará dentro del plazo legal.»
  - La solicitud sale en la lista con «Pedida el» y «Plazo».
  - Una solicitud de acceso permite «Descargar copia» cuando esté lista.
  - La solicitud queda en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

## Panel de perfil: Avisos (`Cabecera → perfil → Avisos`)

### UAT-ENT-066 · Elegir por qué canal llega cada aviso
- **Ruta:** `Cabecera → perfil → Avisos` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel abierto en «Avisos».
- **Pasos:**
  1. Comprobar la tabla con las columnas «Aviso», «App» y «Correo».
  2. Desmarcar «Me asignan una tarea por correo» y «Tarea vencida por la aplicación».
  3. Guardar.
- **Esperado:**
  - Aparece «Guardado».
  - Tras recargar, las casillas conservan su estado.
  - A partir de ahora una tarea asignada a esa persona no genera correo, y una tarea vencida no genera aviso en la campana.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-067 · Resumen diario por correo
- **Ruta:** `Cabecera → perfil → Avisos` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel abierto en «Avisos».
- **Pasos:**
  1. Marcar «Recibir cada día un resumen por correo con los avisos sin leer» y guardar.
- **Esperado:**
  - Se guarda la preferencia y al día siguiente llega un único correo resumen con los avisos sin leer.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-068 · Error al guardar las preferencias
- **Ruta:** `Cabecera → perfil → Avisos` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Panel abierto en «Avisos»; cortar la conexión con el servidor.
- **Pasos:**
  1. Cambiar una casilla y guardar.
- **Esperado:**
  - Aparece «No se pudo guardar» y las casillas no quedan marcadas como guardadas.
- **Resultado:** ☐ OK ☐ KO — notas:

## Selector de empresa activa (`Cabecera (selector de empresa)`)

### UAT-ENT-069 · Cambiar de empresa siendo miembro de varias
- **Ruta:** `Cabecera (selector de empresa)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Instalación en modo «correo y selector» y un usuario con dos empresas activas.
- **Pasos:**
  1. Localizar en la cabecera el selector «Cambiar de empresa».
  2. Elegir la otra empresa.
- **Esperado:**
  - La página se recarga y todos los datos (proyectos, tareas, clientes) son los de la empresa elegida.
  - Nada de la empresa anterior queda en pantalla ni en caché.
  - El cambio queda en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-070 · El selector no aparece con una sola empresa o en otros modos
- **Ruta:** `Cabecera (selector de empresa)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Usuario con una sola empresa, o instalación en modo subdominio o código de empresa.
- **Pasos:**
  1. Mirar la cabecera.
- **Esperado:**
  - No hay selector de empresa: la empresa la fija el acceso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-071 · El superadmin elige empresa con motivo y caducidad
- **Ruta:** `Cabecera (selector de empresa)` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Entrada como `admin` (superadmin, sin empresa propia).
- **Pasos:**
  1. Abrir el selector de empresa de plataforma de la cabecera.
  2. Elegir una empresa e indicar el motivo y el plazo.
  3. Confirmar.
- **Esperado:**
  - Se ven los datos de esa empresa solo hasta que caduque el permiso.
  - El motivo, la empresa y la caducidad quedan en la cadena de auditoría.
  - Sin motivo no se puede continuar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-072 · Aislamiento entre empresas
- **Ruta:** `Cabecera (selector de empresa)` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Dos empresas con datos distintos.
- **Pasos:**
  1. Anotar un proyecto de la empresa A.
  2. Cambiar a la empresa B y buscar ese proyecto con la búsqueda global.
- **Esperado:**
  - El proyecto de la empresa A no aparece en la empresa B ni en la búsqueda.
- **Resultado:** ☐ OK ☐ KO — notas:

## Búsqueda global (`Cabecera → icono de búsqueda (Ctrl/Cmd + K)`)

### UAT-ENT-073 · Abrir y cerrar con el teclado
- **Ruta:** `Cabecera → icono de búsqueda (Ctrl/Cmd + K)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión iniciada; foco fuera de un campo de texto.
- **Pasos:**
  1. Pulsar Ctrl+K (Cmd+K en Mac).
  2. Pulsar Esc.
  3. Abrir de nuevo con el icono de búsqueda de la cabecera.
- **Esperado:**
  - Se abre la ventana «Búsqueda global» con el campo «Buscar proyectos, tareas, tickets, usuarios...» enfocado.
  - Esc la cierra; Ctrl+K alterna abrir y cerrar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-074 · Acciones rápidas sin escribir
- **Ruta:** `Cabecera → icono de búsqueda (Ctrl/Cmd + K)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Búsqueda abierta y vacía.
- **Pasos:**
  1. Mirar la sección «Acciones rápidas».
  2. Moverse con las flechas arriba y abajo y abrir una con Intro.
- **Esperado:**
  - Se ofrecen solo las acciones que ese rol puede abrir (Nueva tarea, Imputar horas, Nuevo ticket, Proyectos, Cronómetro, Calendario, Gastos, Configuración).
  - Intro abre la pantalla elegida y cierra la ventana.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-075 · Buscar con resultados
- **Ruta:** `Cabecera → icono de búsqueda (Ctrl/Cmd + K)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Datos de la demo.
- **Pasos:**
  1. Escribir dos o más letras de un proyecto de la demo.
  2. Esperar el resultado («Buscando…»).
  3. Abrir un resultado con el ratón y otro con Intro.
- **Esperado:**
  - Los resultados salen agrupados por tipo (proyectos, tareas, tickets, personas…) con código y nombre, nunca con identificadores.
  - Cada resultado abre su ficha o pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-076 · Una sola letra no busca
- **Ruta:** `Cabecera → icono de búsqueda (Ctrl/Cmd + K)` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Búsqueda abierta.
- **Pasos:**
  1. Escribir una sola letra.
- **Esperado:**
  - No se lanza la búsqueda y se siguen viendo las acciones rápidas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-077 · Sin resultados
- **Ruta:** `Cabecera → icono de búsqueda (Ctrl/Cmd + K)` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Búsqueda abierta.
- **Pasos:**
  1. Escribir «zzzzqx».
- **Esperado:**
  - Aparece «Sin resultados para» seguido del texto escrito.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-078 · Ver todos los resultados
- **Ruta:** `Cabecera → icono de búsqueda (Ctrl/Cmd + K)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Búsqueda con texto escrito.
- **Pasos:**
  1. Pulsar «Ver todos los resultados de «{texto}»» o Intro sin elegir fila.
- **Esperado:**
  - Se abre la pantalla de búsqueda completa con el texto y los filtros por tipo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-079 · Los resultados respetan los permisos
- **Ruta:** `Cabecera → icono de búsqueda (Ctrl/Cmd + K)` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Un cliente o un presupuesto que solo ven dirección y PM.
- **Pasos:**
  1. Buscar su nombre como `luis.vega` y después como `admin`.
- **Esperado:**
  - El empleado no obtiene esos resultados; la dirección sí.
- **Resultado:** ☐ OK ☐ KO — notas:

## Menú «Crear nuevo» (`Cabecera → botón «Crear nuevo»`)

### UAT-ENT-080 · Crear una tarea rápida
- **Ruta:** `Cabecera → botón «Crear nuevo»` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión iniciada como `ana.torres`.
- **Pasos:**
  1. Pulsar «Crear nuevo» y elegir «Nueva tarea».
  2. Escribir el «Título de la tarea...» y elegir un proyecto (o «Sin proyecto»).
  3. Pulsar «Crear tarea».
- **Esperado:**
  - Mientras crea el botón dice «Creando…» y aparece «Tarea creada».
  - La tarea sale en «Tareas».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-081 · Tarea rápida sin título
- **Ruta:** `Cabecera → botón «Crear nuevo»` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Formulario de tarea rápida abierto.
- **Pasos:**
  1. Pulsar «Crear tarea» sin título.
  2. Escribir algo y pulsar «Cancelar».
- **Esperado:**
  - No se crea ninguna tarea. Con texto escrito, Esc o el clic fuera preguntan si se descartan los cambios.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-082 · Otras acciones del menú
- **Ruta:** `Cabecera → botón «Crear nuevo»` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Menú abierto.
- **Pasos:**
  1. Elegir «Imputar horas», «Nuevo ticket», «Nueva factura», «Nuevo cliente», «Nuevo contrato», «Nuevo riesgo», «Reportar gasto» y «Nuevo proyecto» una a una.
- **Esperado:**
  - Cada una abre su pantalla con el formulario de alta listo para rellenar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-083 · Auto-planificar desde el menú
- **Ruta:** `Cabecera → botón «Crear nuevo»` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Hay tareas sin fecha.
- **Pasos:**
  1. Elegir «Auto-planificar tareas con IA».
- **Esperado:**
  - Se abre la ventana de planificación con IA para las tareas sin fecha visibles.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-084 · El menú solo ofrece lo permitido al rol
- **Ruta:** `Cabecera → botón «Crear nuevo»` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Crear nuevo».
- **Esperado:**
  - No aparecen las acciones de pantallas que el empleado no puede abrir (por ejemplo «Nueva factura», «Nuevo cliente» o «Nuevo contrato»).
- **Resultado:** ☐ OK ☐ KO — notas:

## Campana de notificaciones y panel de alertas (`Cabecera → campana / alertas`)

### UAT-ENT-085 · Ver y marcar notificaciones desde la campana
- **Ruta:** `Cabecera → campana / alertas` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Al menos una notificación sin leer (por ejemplo una tarea asignada por `ana.torres`).
- **Pasos:**
  1. Mirar el contador de la campana.
  2. Abrirla: «Notificaciones».
  3. Pulsar una notificación.
  4. Pulsar «Marcar todas como leídas».
- **Esperado:**
  - El contador coincide con las notificaciones «Sin leer».
  - Pulsar una abre su elemento y la marca como leída.
  - «Marcar todas como leídas» pone el contador a cero.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-086 · Campana sin notificaciones
- **Ruta:** `Cabecera → campana / alertas` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Persona sin notificaciones.
- **Pasos:**
  1. Abrir la campana.
- **Esperado:**
  - Se lee «No tienes notificaciones».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-087 · Ver todas las notificaciones
- **Ruta:** `Cabecera → campana / alertas` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Campana abierta.
- **Pasos:**
  1. Pulsar «Ver todas».
- **Esperado:**
  - Se abre la Bandeja de entrada con la pestaña «Notificaciones» seleccionada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-088 · Panel de alertas activas
- **Ruta:** `Cabecera → campana / alertas` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Hay alertas activas (por ejemplo presupuesto o plazo).
- **Pasos:**
  1. Pulsar el icono de alertas de la cabecera: «Alertas activas».
  2. Comprobar los contadores «Críticas», «Avisos» e «Info».
  3. Pulsar «Resolver» en una alerta.
  4. Pulsar «Ver todas las alertas».
- **Esperado:**
  - Las alertas se agrupan por gravedad.
  - «Resolver» la marca como leída y baja el contador.
  - El enlace lleva a la pantalla de alertas.
  - Sin alertas se lee «Sin alertas activas» y «Todo está en orden».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-089 · Tiempo real de las notificaciones
- **Ruta:** `Cabecera → campana / alertas` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Dos navegadores: `luis.vega` y `ana.torres`.
- **Pasos:**
  1. Como Ana asignar una tarea a Luis.
  2. Mirar la campana de Luis sin recargar.
- **Esperado:**
  - El contador de Luis sube sin recargar y la notificación aparece al abrir la campana.
- **Resultado:** ☐ OK ☐ KO — notas:

## Editor del menú lateral (`Menú lateral → «Personalizar menú»`)

### UAT-ENT-090 · Reordenar categorías y ocultar pestañas
- **Ruta:** `Menú lateral → «Personalizar menú»` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir el perfil → Apariencia → «Personalizar menú» (o el botón del pie del menú).
  2. Mover una categoría con las flechas «Subir» y «Bajar» o arrastrando.
  3. Desmarcar una pestaña dentro de una categoría.
  4. Pulsar «Hecho».
- **Esperado:**
  - Se anuncia la nueva posición («{nombre}: posición {pos} de {total}») y la pestaña oculta («{nombre}: oculta»).
  - El menú queda con el orden elegido, el contador «{n} de {total} visibles» es correcto y se mantiene tras recargar y en otro navegador.
  - Ocultar no quita permisos: la pantalla oculta sigue abriéndose desde la búsqueda global.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-091 · Restablecer el menú del rol
- **Ruta:** `Menú lateral → «Personalizar menú»` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Menú personalizado en uso (se lee «Usas tu propio menú»).
- **Pasos:**
  1. Entrar en «Personalizar menú» y pulsar «Restablecer».
- **Esperado:**
  - Vuelve el menú de su rol y se lee «Usas el menú de tu rol.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-092 · No se pueden mostrar pantallas sin permiso
- **Ruta:** `Menú lateral → «Personalizar menú»` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Editor abierto.
- **Pasos:**
  1. Revisar las pestañas listadas de cada categoría.
- **Esperado:**
  - Solo aparecen las pantallas que el rol puede abrir; no hay forma de añadir una prohibida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-093 · Operar el editor con teclado
- **Ruta:** `Menú lateral → «Personalizar menú»` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Editor abierto.
- **Pasos:**
  1. Recorrer las categorías con Tab y moverlas con los botones «Subir» y «Bajar».
- **Esperado:**
  - Se puede hacer todo sin ratón y cada botón tiene nombre accesible («Subir {nombre}», «Bajar {nombre}»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-094 · Menú por defecto por rol
- **Ruta:** `Menú lateral → «Personalizar menú»` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Sesión de administración.
- **Pasos:**
  1. Ir a Ajustes → Menú por defecto, elegir un rol y fijar el orden y las pestañas ocultas; pulsar «Guardar».
  2. Entrar como una persona nueva de ese rol sin menú propio.
  3. Pulsar «Volver al de fábrica».
- **Esperado:**
  - Aparece «Menú por defecto guardado» y la persona nueva ve ese menú.
  - Quien ya tenía menú propio conserva el suyo.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

## Atajos de teclado (`Toda la aplicación (tecla «?»)`)

### UAT-ENT-095 · Ventana de atajos
- **Ruta:** `Toda la aplicación (tecla «?»)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Foco fuera de un campo de texto.
- **Pasos:**
  1. Pulsar «?».
  2. Cerrar con Esc.
  3. Pulsar el icono de atajos del pie del menú.
- **Esperado:**
  - Se abre «Atajos de teclado» con: Búsqueda global, Asistente de IA, Ver atajos de teclado, Cerrar la ventana, Mostrar u ocultar el menú lateral e Ir a Tareas, Proyectos, Imputar horas y Service Desk.
  - Solo se listan los «Ir a…» que el rol puede abrir.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-096 · Atajos de navegación G + letra
- **Ruta:** `Toda la aplicación (tecla «?»)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Foco fuera de un campo de texto.
- **Pasos:**
  1. Pulsar G y, en menos de 1,5 segundos, T.
  2. Repetir con G P, G I y G S.
  3. Pulsar G y esperar más de 1,5 segundos antes de la segunda tecla.
- **Esperado:**
  - G T abre Tareas, G P Proyectos, G I Imputar horas y G S Service Desk (solo si el rol puede abrirlos).
  - Si pasa el tiempo, la segunda tecla no hace nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-097 · Los atajos no se activan al escribir
- **Ruta:** `Toda la aplicación (tecla «?»)` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Cursor dentro de un campo de texto (por ejemplo el título de una tarea).
- **Pasos:**
  1. Escribir «g», «t» y «?».
- **Esperado:**
  - Se escriben como texto y no se navega ni se abre la ventana de atajos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-098 · Atajos con modificador
- **Ruta:** `Toda la aplicación (tecla «?»)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Cualquier pantalla.
- **Pasos:**
  1. Pulsar Ctrl+I.
  2. Pulsar Ctrl+B.
- **Esperado:**
  - Ctrl+I abre y cierra el panel del asistente de IA; Ctrl+B muestra u oculta el menú lateral.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-099 · Esc cierra todo lo abierto
- **Ruta:** `Toda la aplicación (tecla «?»)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Búsqueda, atajos o perfil abiertos.
- **Pasos:**
  1. Pulsar Esc con cada uno abierto.
- **Esperado:**
  - Se cierra el panel abierto, incluido el modo «Personalizar menú».
- **Resultado:** ☐ OK ☐ KO — notas:

## Comandos de voz (`Cabecera → icono de micrófono`)

### UAT-ENT-100 · Dictar y ejecutar un comando
- **Ruta:** `Cabecera → icono de micrófono` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Navegador con micrófono y permiso concedido; proveedor de transcripción disponible. Un proyecto en el que la persona pueda imputar.
- **Pasos:**
  1. Pulsar «Abrir comando de voz»; se abre «Comando de voz».
  2. Pulsar el micrófono, decir «imputa 3 horas a mi proyecto» y pulsar «Detener».
  3. Revisar «Audio grabado» y pulsar «Transcribir e interpretar».
  4. Revisar «Tu comando» e «Interpretación».
  5. En «Confirmación requerida» pulsar «Confirmar y ejecutar».
- **Esperado:**
  - Mientras graba se lee «Grabando… Habla con claridad.» y se ofrecen ejemplos.
  - La interpretación muestra la intención y lo que se va a hacer («Imputar 3h en {proyecto}»).
  - Aparece «Acción ejecutada» y la imputación existe en Tiempo.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-101 · Cancelar antes de ejecutar
- **Ruta:** `Cabecera → icono de micrófono` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Comando interpretado con confirmación pendiente.
- **Pasos:**
  1. Pulsar «Cancelar».
- **Esperado:**
  - No se ejecuta nada y no se crea ninguna imputación, tarea ni ticket.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-102 · Volver a grabar
- **Ruta:** `Cabecera → icono de micrófono` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Audio ya grabado.
- **Pasos:**
  1. Pulsar «Re-grabar» y grabar otro comando.
- **Esperado:**
  - Se sustituye el audio anterior.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-103 · Permiso de micrófono denegado o sin soporte
- **Ruta:** `Cabecera → icono de micrófono` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Bloquear el micrófono en el navegador (o usar un navegador sin grabación).
- **Pasos:**
  1. Pulsar el micrófono.
- **Esperado:**
  - Se lee «Permiso de micrófono denegado. Habilítalo en la configuración del navegador.» o «Tu navegador no soporta grabación de audio.» sin romper la pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-104 · Comando no entendido
- **Ruta:** `Cabecera → icono de micrófono` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Comando interpretado como desconocido.
- **Pasos:**
  1. Grabar un ruido o una frase sin sentido y transcribir.
- **Esperado:**
  - La intención sale como «desconocida» y no se ofrece ejecutar nada.
- **Resultado:** ☐ OK ☐ KO — notas:

## Chat interno global (`Cabecera → icono de chat`)

### UAT-ENT-105 · Abrir el chat y escribir en un chat directo
- **Ruta:** `Cabecera → icono de chat` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Dos navegadores: `luis.vega` y `marta.gil`.
- **Pasos:**
  1. Pulsar «Abrir chat interno».
  2. Pulsar «Nuevo chat directo», buscar a Marta con «Buscar persona» y abrirlo.
  3. Escribir en «Escribe un mensaje…» y pulsar «Enviar».
  4. Mirar el chat de Marta.
- **Esperado:**
  - Al principio se lee «Sin mensajes todavía» y «Escribe el primer mensaje de esta conversación.»
  - El mensaje aparece en ambos lados y en el de Marta sube el contador de sin leer.
  - Mientras escribe, el otro ve «{nombre} está escribiendo…».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-106 · Lista de conversaciones y búsqueda
- **Ruta:** `Cabecera → icono de chat` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Varias conversaciones.
- **Pasos:**
  1. Escribir parte de un nombre en «Buscar conversación».
  2. Cambiar entre las pestañas «Chat directo» y «Canal».
- **Esperado:**
  - La lista se filtra y sin resultados se lee «Sin resultados».
  - Sin conversaciones se lee «No hay conversaciones» y «Pulsa + para abrir un chat directo con alguien.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-107 · Preferencias de notificación del chat
- **Ruta:** `Cabecera → icono de chat` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel de chat abierto.
- **Pasos:**
  1. Abrir las preferencias y elegir «Todas», «Solo menciones», «Silencio» y «No molestar (22:00-08:00)».
  2. Pulsar «Desactivar sonido» y «Activar sonido».
- **Esperado:**
  - La preferencia se guarda; si falla se lee «No se pudieron guardar preferencias de notificación».
  - El sonido cambia según el interruptor.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-108 · Abrir el chat completo y minimizar
- **Ruta:** `Cabecera → icono de chat` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel de chat abierto.
- **Pasos:**
  1. Pulsar «Abrir chat completo».
  2. Volver y pulsar «Minimizar» y «Cerrar».
- **Esperado:**
  - El chat completo muestra los mismos mensajes; minimizar y cerrar no pierden la conversación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-109 · Error al enviar
- **Ruta:** `Cabecera → icono de chat` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Cortar la conexión con el servidor.
- **Pasos:**
  1. Escribir un mensaje y pulsar «Enviar».
- **Esperado:**
  - Aparece «No se pudo enviar el mensaje» y el texto escrito no se pierde.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-110 · Mensajes solo para sus participantes
- **Ruta:** `Cabecera → icono de chat` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Chat directo entre `luis.vega` y `marta.gil`.
- **Pasos:**
  1. Entrar como `diego.mora` y buscar el contenido del mensaje en la búsqueda global.
- **Esperado:**
  - Diego no ve ni encuentra el mensaje.
- **Resultado:** ☐ OK ☐ KO — notas:

## Panel del asistente Nexus (`Cabecera → icono «Asistente IA» (Ctrl/Cmd + I)`)

### UAT-ENT-111 · Preguntar al asistente
- **Ruta:** `Cabecera → icono «Asistente IA» (Ctrl/Cmd + I)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proveedor de IA configurado en la empresa.
- **Pasos:**
  1. Pulsar el icono del asistente o Ctrl+I.
  2. Leer «¿En qué puedo ayudarte hoy?».
  3. Escribir una pregunta sobre un proyecto de la demo y pulsar «Enviar».
- **Esperado:**
  - Mientras responde se lee «Pensando…».
  - La respuesta llega con sus citas pulsables («Citas») cuando se apoya en artículos o documentos.
  - Lo preguntado queda en «Recientes».
  - La consulta queda en la cadena de auditoría de IA.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-112 · Nueva conversación y borrar historial
- **Ruta:** `Cabecera → icono «Asistente IA» (Ctrl/Cmd + I)` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Conversaciones previas.
- **Pasos:**
  1. Pulsar «+ Nueva».
  2. Pulsar «Borrar historial» y confirmar el aviso de que se archivarán todas las conversaciones.
- **Esperado:**
  - La conversación nueva queda vacía.
  - Tras borrar, «Recientes» queda vacío.
  - El archivado queda auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-113 · Preguntar a los datos
- **Ruta:** `Cabecera → icono «Asistente IA» (Ctrl/Cmd + I)` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Motor analítico con métricas certificadas.
- **Pasos:**
  1. Activar «Preguntar a los datos» en el panel.
  2. Hacer una pregunta de negocio («horas del mes por proyecto»).
- **Esperado:**
  - La respuesta sale del motor analítico con las métricas del catálogo y solo con los datos que esa persona puede ver; cada respuesta queda auditada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-114 · Valorar y corregir una respuesta
- **Ruta:** `Cabecera → icono «Asistente IA» (Ctrl/Cmd + I)` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Respuesta recibida.
- **Pasos:**
  1. Valorar la respuesta y pulsar «Corregir».
  2. Escribir la respuesta correcta y pulsar «Guardar corrección».
- **Esperado:**
  - Aparece «Gracias: se revisará» y «Corrección guardada».
  - La opción «Usarla también con los clientes del portal» solo está disponible para quien puede publicar en la base de conocimiento; sin permiso se lee «Solo quien puede publicar en la base de conocimiento deja correcciones.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-115 · Fallo de conexión con el asistente
- **Ruta:** `Cabecera → icono «Asistente IA» (Ctrl/Cmd + I)` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Proveedor de IA caído.
- **Pasos:**
  1. Enviar una pregunta.
- **Esperado:**
  - Se lee «No se pudo conectar con NexusAssist.» sin trazas técnicas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-116 · El asistente no filtra datos sin permiso
- **Ruta:** `Cabecera → icono «Asistente IA» (Ctrl/Cmd + I)` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Un cliente de facturación que `luis.vega` no puede ver.
- **Pasos:**
  1. Preguntar por la facturación de ese cliente.
- **Esperado:**
  - El asistente no revela datos a los que el empleado no tiene acceso; responde que no hay información disponible.
- **Resultado:** ☐ OK ☐ KO — notas:

## Comprobaciones transversales de la cabecera (`Toda la aplicación`)

### UAT-ENT-117 · Nada de identificadores a la vista
- **Ruta:** `Toda la aplicación` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión iniciada.
- **Pasos:**
  1. Abrir la campana, la búsqueda, el chat, el perfil y el selector de empresa.
- **Esperado:**
  - En ningún sitio se ve un UUID, un identificador interno ni un nombre técnico.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-ENT-118 · Cabecera en pantalla pequeña
- **Ruta:** `Toda la aplicación` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Ventana de 390 px de ancho (móvil).
- **Pasos:**
  1. Abrir la aplicación y el menú con el botón de menú.
  2. Usar la búsqueda y el perfil.
- **Esperado:**
  - Los iconos de la cabecera caben o se agrupan, el menú se abre en un panel y nada se corta ni se solapa.
- **Resultado:** ☐ OK ☐ KO — notas:
