---
titulo: Your account
resumen: Change your details, language, appearance, alerts and password, and protect your access.
---
## Before you start

Everything of yours is in a panel that opens when you press your name, at the top right. It has five tabs. What you change follows you on any computer you sign in on.

## Changing your details

1. Press your name in the top bar. The {{perfilpanel.tab_perfil}} tab opens.
2. Correct {{userprofilepanel.nombre}}, {{userprofilepanel.apellidos}}, {{userprofilepanel.cargo}} or {{userprofile.telefono}}.
3. Press {{userprofilepanel.guardar_perfil}}.

{{userprofilepanel.perfil_actualizado}} appears and your name changes throughout the application.

> [!importante] If you change your email, you will receive a link at the new address. The change is not made until you open it while signed in.

## Choosing the language

1. Open the {{perfilpanel.tab_idioma}} tab.
2. Choose Spanish, English or Chinese.
3. Press {{userprofilepanel.guardar_idioma}}. The button is greyed out until you choose another language.

## Changing the appearance

1. Open the {{perfilpanel.tab_apariencia}} tab.
2. Choose a {{userprofile.tema_de_color}}. You see it applied straight away.
3. If you like, change the {{userprofile.color_de_acento}} and the {{userprofile.densidad_de_la_interfaz}}: with a more compact density, more rows fit in the tables.
4. Press {{userprofilepanel.guardar_apariencia}}.

On the same tab, {{menu_personal.personalizar}} lets you reorder the side menu and hide what you do not use. Hiding a screen does not remove your access: you can still find it with the search. Press {{menu_personal.hecho}} when you finish.

## Deciding which alerts you receive

1. Open the {{perfilpanel.tab_avisos}} tab.
2. On each row, tick whether you want the alert in the application ({{userprofilepanel.col_app}}), by email ({{userprofilepanel.col_correo}}) or in both places.
3. If you prefer a single message a day, tick “{{userprofile.resumen_diario}}”.
4. Press {{common.save}}.

## Changing the password

1. Open the {{perfilpanel.tab_seguridad}} tab.
2. Enter the {{userprofilepanel.pwd_actual}}, the {{userprofilepanel.pwd_nueva}} and repeat it in {{userprofilepanel.pwd_confirmar}}.
3. Press {{userprofilepanel.guardar_seguridad}}.

{{userprofilepanel.contrasena_actualizada}} appears. Next time, sign in with the new one. If you sign in with your company account (Microsoft, Google…), there is no password to change here: it is changed there.

## Turning on the second factor

With the second factor, nobody gets into your account with your password alone. You need a codes app on your phone, such as Google Authenticator or Authy.

1. Open [MFA Security](app:/settings/mfa) and press {{mfa.activate}}.
2. Scan the QR code with the app on your phone.
3. Enter the 6-digit code it gives you and press {{mfa.activate}} again.
4. Save the backup codes that appear and press {{mfa.understood}}.

The screen now says {{mfa.enabled}}. From now on you will be asked for a code when you sign in.

![The second factor screen](captura:mi-cuenta-segundo-factor)

> [!ojo] The backup codes are not shown again. Each one works once and is your way in if you lose your phone.

## Signing in without a password using a passkey

A passkey uses the fingerprint, the face or a security key on your computer.

1. On the {{perfilpanel.tab_seguridad}} tab, find {{passkeys.title}}.
2. Enter a name that helps you recognise it, such as “Laptop”.
3. Press {{passkeys.add}} and confirm with your computer.

The passkey appears in the list. Next time, on the sign-in screen, press {{login.passkey_button}}.

## Requesting a copy of your data

1. On {{perfilpanel.tab_seguridad}}, scroll down to the section on your personal data.
2. Choose what you want in {{mis_datos_rgpd.derecho}} and press {{mis_datos_rgpd.pedir}}.

The request stays in {{mis_datos_rgpd.mis_solicitudes}}, with its deadline. When you ask for a copy and it is ready, you download it from there.

## If something goes wrong

| What you see | What to do |
|---|---|
| The save password button does not turn on | Data is missing, the new one is shorter than 8 characters or the two do not match |
| The new password is rejected | Your company asks for more: make it longer, do not repeat an earlier one and do not use your name |
| {{mfa.code_error}} | The code changes every 30 seconds: wait for the next one. Also check the time on your phone |
| {{passkeys.unsupported}} | Use an up-to-date browser or another computer |
| You have lost your phone and the backup codes | Ask an administrator to help you recover access |
