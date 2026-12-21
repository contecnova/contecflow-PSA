---
titulo: Setting up security
resumen: Passwords, access review, segregation of duties, retention, temporary permissions, classification, encryption and chat.
---
## Before you start

This page is for management. Two sections are used by more people: anyone on the team requests temporary permissions, and each manager reviews their people's access.

Every change is recorded. Many need **another person** in management to approve them: have at least two administration accounts.

## {{ajustes.s_seguridad_cuentas}}

### Changing the password and access rules

Example: making everyone use two-step verification.

1. Open [{{ajustes.s_seguridad_cuentas}}](app:/settings/seguridad-cuentas), under {{seguridad_cuentas.p_politica}}.
2. Change the two-step verification setting. Below each one is the recommended value.
3. Type the {{seguridad_cuentas.motivo}} and press the save button, which says how many changes you have made.

You see {{seguridad_cuentas.guardado}}, or {{seguridad_cuentas.pendiente_de_aprobacion}}. In that case, another person goes to {{seguridad_cuentas.p_aprobaciones}} and presses {{seguridad_cuentas.a_aprobar}}. If nobody decides, it expires after 7 days.

> [!ojo] If you limit the network addresses people can sign in from, include your own.

![The access rules, with the recommended value](captura:admin-seguridad-cuentas)

### Helping someone who can't sign in

Ana has got her password wrong several times.

1. Go to {{seguridad_cuentas.p_usuarios}} and find Ana Torres.
2. Choose depending on the case:

| What is happening to her | What to press |
|---|---|
| Account locked after attempts | {{seguridad_cuentas.a_desbloquear}} |
| She doesn't remember the password | {{seguridad_cuentas.a_temporal}}: copy it, it is only shown once |
| She has lost her phone | {{seguridad_cuentas.a_mfa}} |
| You think her account has been stolen | {{seguridad_cuentas.a_restablecer}}: it closes her sessions and forces her to change it |

Under {{seguridad_cuentas.p_sesiones}} you see who is signed in, from which device, and you can sign them out.

Before approving someone else's change, look at the previous value and the one requested: both are shown together.

## {{ajustes.s_recertificacion}}

Twice a year it is worth reviewing who has access to what.

1. In [{{ajustes.s_seguridad_cuentas}}](app:/settings/seguridad-cuentas), open {{seguridad_cuentas.p_recertificacion}}.
2. Under {{seguridad_cuentas.nueva_campana}}, enter a name and the deadline. Press {{seguridad_cuentas.a_abrir_campana}}.
3. Each manager goes to [{{ajustes.s_recertificacion}}](app:/settings/recertificacion) and decides for each person: {{seguridad_cuentas.decision_keep}}, {{seguridad_cuentas.decision_revoke}} or {{seguridad_cuentas.decision_modify}}. Write why.
4. When finished, management presses {{seguridad_cuentas.a_cerrar_campana}} and confirms with {{seguridad_cuentas.cerrar_y_revocar}}.

Accounts marked for revocation are deactivated.

## {{ajustes.s_grc}}

It is in [{{ajustes.s_grc}}](app:/settings/grc).

### So nobody approves their own work

1. Open {{pagina_grc.segregacion_sod}} and press {{grc.new_sod_rule}}.
2. Type the {{grc.sod_nombre}}. It is required.
3. Choose the two actions the same person must not do, for example creating an expense and approving it.
4. Choose the {{grc.risk_level}} and press {{grc.create_rule}}.

Each rule gets a code, for example SOD-017, which never changes. The list is sorted by code, with the name next to it.

If someone attempts both, it shows under {{pagina_grc.violaciones}} with the rule's code and name. Review it, press {{pagina_grc.resolver_2}} and leave a note.

### Deciding how long each thing is kept

1. Open {{grc.retencion_pestana}} and type the days for the type you want.
2. Press {{grc.retencion_ver_previa}}: it tells you how many records would be deleted.
3. If you agree, press {{grc.retencion_activar}}.

For a lawsuit, create a {{grc.bloqueo_titulo}}: type the case reference, choose which records and whose (the person, the client or the project, by name) and press {{grc.bloqueo_crear}}. None of that is deleted until you press {{grc.bloqueo_levantar}}.

> [!ojo] {{grc.retencion_aplicar_ya}} deletes on the spot and can't be undone.

### The other tabs

| Tab | What it is for |
|---|---|
| {{pagina_grc.matriz_de_permisos}} | What each role can do. It saves when you tick: see [People and permissions](manual:admin-personas-y-permisos) |
| {{pagina_grc.flujos_de_mitigacion}} | Who else reviews when there is a conflict you can't avoid |
| {{pagina_grc.audit_log}} | Who did what and when |
| {{grc.acceso_pestana}} | Why a person can or can't do something: choose the person and the permission by its name (and a project, if you also want to know what they can do in it) and press {{grc.acceso_explicar}} |
| {{grc.informe_pestana}} | {{grc.informe_regenerar}} and {{grc.informe_descargar}} for the auditor |
| {{grc.evidencias_pestana}} | Evidence for each control: {{grc.evidencias_registrar}} |

In {{pagina_grc.audit_log}}, {{grc.ver_detalle}} shows what it said before and what it says now. In a conflict, {{grc.ver_regla}} takes you to the rule that was broken.

## {{ajustes.s_certificaciones}}

It sets the deadlines for [Certifications](manual:certificaciones). Example: having it warn you before ISO 27001 expires.

1. Open [{{ajustes.s_certificaciones}}](app:/settings/certificaciones).
2. Type the days in {{cert.cfg_aviso_certificado}}.
3. Review {{cert.cfg_caducidad_evidencia}} and {{cert.cfg_acceso_max}}, which limits how long an outside auditor's access lasts.
4. If the European cybersecurity directive affects you, fill in the {{cert.cfg_nis2}} block, with the {{cert.cfg_autoridad}} to be notified of an incident.
5. Press {{cert.guardar}}.

## {{ajustes.s_elevaciones}}: a permission for a while

Marta needs to do something her role doesn't allow, just today.

1. Marta opens [{{ajustes.s_elevaciones}}](app:/settings/elevaciones).
2. Under {{pam.pedir_titulo}}, tick what she needs and type the {{pam.motivo}} and the {{pam.minutos}}.
3. Press {{pam.pedir}}.
4. Another person in management sees it under {{pam.todas}} and presses {{pam.aprobar}}.

Marta has the permission for that time and then loses it on its own. If she finishes early, she presses {{pam.terminar}}.

## {{ajustes.s_clasificacion}}

The levels say how restricted a project or a ticket is, and whether it can appear in exports or reach an external AI.

1. Open [{{ajustes.s_clasificacion}}](app:/settings/clasificacion) and press {{clasificacion.nuevo}}.
2. Name it, "Solo dirección" (Management only), and choose which level it is based on.
3. Turn off {{clasificacion.exportable}} if it must never leave the application.
4. Press {{clasificacion.guardar}}.

It can now be chosen in projects and tickets. The built-in levels can be renamed, but not deleted.

## {{ajustes.s_cifrado}}

It stores secrets and files with a key of your own company. Do it with whoever runs the systems.

1. Open [{{ajustes.s_cifrado}}](app:/settings/cifrado) and fill in {{cifrado.alta_seccion}}.
2. Press {{cifrado.alta}} and then {{cifrado.comprobar}}.
3. Press {{cifrado.recifrar}} to move the old items to the new key.

Once a year, press {{cifrado.rotar}}. Under {{cifrado.informe}}, {{cifrado.generar}} prepares a signed document for audits.

> [!ojo] If the master key is lost, what is encrypted can't be read.

## {{ajustes.s_chat_admin}}

It is in [{{ajustes.s_chat_admin}}](app:/settings/chat-admin). To delete old messages:

1. In {{chat_admin.tab_retention}}, go to {{chat_admin.new_policy}}.
2. Type the name and the {{chat_admin.retention_months_label}}, for example 24.
3. Press {{chat_admin.create_policy}}.

| Tab | What it is for |
|---|---|
| {{chat_admin.tab_legal_hold}} | So a case's messages aren't deleted: add the people and channels by name. It lasts until you press {{chat_admin.release}} |
| {{chat_admin.tab_integrations}} and {{chat_admin.tab_webhooks}} | Linking the chat with other tools. For technical staff |
| {{chat_admin.tab_audit}} | What has been done in the chat administration. {{chat_admin.verify_chain}} checks that nobody has tampered with it |
| {{chat_admin.tab_ediscovery}} | Pulling messages from certain people, by words and dates, for a legal matter: {{chat_admin.export_json}} |

A deletion rule can be limited to a team or a channel: choose it by name. It can also be edited, switched off and deleted. A legal hold cannot be changed: open another one and release the first.

In {{chat_admin.tab_retention}} you also find the {{chat_admin.ajustes_retencion}}: the {{chat_admin.meses_por_defecto}} that messages without their own rule are kept, and the {{chat_admin.meses_maximos}} that a rule may ask for. Click {{common.save}}. The application does not allow going below what the company's law requires, nor setting the default months above the limit.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{seguridad_cuentas.pendiente_de_aprobacion}} | Ask another person in management to approve it. You can't |
| {{pam.ya_pendiente}} | Wait for the decision or press {{pam.cancelar}} and request another |
| {{pam.sin_elevables}} | Management must decide which permissions can be requested |
| {{seguridad_cuentas.sin_revisiones}} | There is no open campaign or you have nobody in your charge |
| {{cifrado.sin_claves}} | That is normal before setup: the installation's key is used |
