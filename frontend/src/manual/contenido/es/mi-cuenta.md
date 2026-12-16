---
titulo: Tu cuenta
resumen: Cambia tus datos, el idioma, el aspecto, los avisos y la contraseña, y protege tu acceso.
---
## Antes de empezar

Todo lo tuyo está en un panel que se abre pulsando tu nombre, arriba a la derecha. Tiene cinco pestañas. Lo que cambies te sigue en cualquier equipo en el que entres.

## Cambiar tus datos

1. Pulsa tu nombre en la barra de arriba. Se abre la pestaña {{perfilpanel.tab_perfil}}.
2. Corrige {{userprofilepanel.nombre}}, {{userprofilepanel.apellidos}}, {{userprofilepanel.cargo}} o {{userprofile.telefono}}.
3. Pulsa {{userprofilepanel.guardar_perfil}}.

Sale {{userprofilepanel.perfil_actualizado}} y tu nombre cambia en toda la aplicación.

> [!importante] Si cambias el correo, recibirás un enlace en la dirección nueva. El cambio no se hace hasta que lo abras con la sesión iniciada.

## Elegir el idioma

1. Abre la pestaña {{perfilpanel.tab_idioma}}.
2. Elige español, inglés o chino.
3. Pulsa {{userprofilepanel.guardar_idioma}}. El botón está apagado mientras no elijas otro idioma.

## Cambiar el aspecto

1. Abre la pestaña {{perfilpanel.tab_apariencia}}.
2. Elige un {{userprofile.tema_de_color}}. Lo ves aplicado al momento.
3. Si quieres, cambia el {{userprofile.color_de_acento}} y la {{userprofile.densidad_de_la_interfaz}}: con una densidad más compacta caben más filas en las tablas.
4. Pulsa {{userprofilepanel.guardar_apariencia}}.

En la misma pestaña, {{menu_personal.personalizar}} te deja ordenar el menú lateral y ocultar lo que no usas. Ocultar una pantalla no te quita el acceso: la sigues encontrando con la búsqueda. Pulsa {{menu_personal.hecho}} al terminar.

## Decidir qué avisos recibes

1. Abre la pestaña {{perfilpanel.tab_avisos}}.
2. En cada fila, marca si quieres el aviso en la aplicación ({{userprofilepanel.col_app}}), por correo ({{userprofilepanel.col_correo}}) o por los dos sitios.
3. Si prefieres un solo mensaje al día, marca {{userprofile.resumen_diario}}.
4. Pulsa {{common.save}}.

## Cambiar la contraseña

1. Abre la pestaña {{perfilpanel.tab_seguridad}}.
2. Escribe la {{userprofilepanel.pwd_actual}}, la {{userprofilepanel.pwd_nueva}} y repítela en {{userprofilepanel.pwd_confirmar}}.
3. Pulsa {{userprofilepanel.guardar_seguridad}}.

Sale {{userprofilepanel.contrasena_actualizada}}. La próxima vez, entra con la nueva. Si entras con la cuenta de tu empresa (Microsoft, Google…), aquí no hay contraseña que cambiar: se cambia allí.

## Activar el segundo factor

Con el segundo factor, nadie entra en tu cuenta solo con tu contraseña. Necesitas una aplicación de códigos en el móvil, como Google Authenticator o Authy.

1. Abre [Seguridad MFA](app:/settings/mfa) y pulsa {{mfa.activate}}.
2. Escanea el código QR con la aplicación del móvil.
3. Escribe el código de 6 dígitos que te da y vuelve a pulsar {{mfa.activate}}.
4. Guarda los códigos de respaldo que aparecen y pulsa {{mfa.understood}}.

La pantalla pasa a decir {{mfa.enabled}}. Desde ahora se te pedirá un código al entrar.

![La pantalla del segundo factor](captura:mi-cuenta-segundo-factor)

> [!ojo] Los códigos de respaldo no se vuelven a enseñar. Cada uno sirve una vez y es tu forma de entrar si pierdes el móvil.

## Entrar sin contraseña con una passkey

Una passkey usa la huella, la cara o una llave de seguridad de tu equipo.

1. En la pestaña {{perfilpanel.tab_seguridad}}, busca {{passkeys.title}}.
2. Escribe un nombre que te ayude a reconocerla, como «Portátil».
3. Pulsa {{passkeys.add}} y confirma con tu equipo.

La passkey sale en la lista. La próxima vez, en la pantalla de entrada, pulsa {{login.passkey_button}}.

## Pedir una copia de tus datos

1. En {{perfilpanel.tab_seguridad}}, baja hasta el apartado de tus datos personales.
2. Elige qué quieres en {{mis_datos_rgpd.derecho}} y pulsa {{mis_datos_rgpd.pedir}}.

La petición queda en {{mis_datos_rgpd.mis_solicitudes}}, con su plazo. Cuando pidas una copia y esté lista, la descargas desde ahí.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| El botón de guardar la contraseña no se enciende | Faltan datos, la nueva no llega a 8 caracteres o las dos no son iguales |
| La contraseña nueva se rechaza | Tu empresa pide más: alárgala, no repitas una anterior y no uses tu nombre |
| {{mfa.code_error}} | El código cambia cada 30 segundos: espera al siguiente. Comprueba también la hora del móvil |
| {{passkeys.unsupported}} | Usa un navegador actualizado u otro equipo |
| Has perdido el móvil y los códigos de respaldo | Pide a un administrador que te ayude a recuperar el acceso |
