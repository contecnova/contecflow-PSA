---
titulo: Setting up the client portal
resumen: Forms to receive requests without an account, translations clients see and chat rules.
---
## Before you start

| Section | Who |
|---|---|
| Public forms | Management and project managers |
| Portal translations and chat | Management |

This is where the rules are set. Giving a client access, publishing notices and replying are in [Managing the portal](manual:gestionar-el-portal).

## {{ajustes.s_public_forms}}: receiving requests from people with no account

Example: a support form on your company's website. Each submission creates a ticket.

1. Open [{{ajustes.s_public_forms}}](app:/settings/public-forms) and press {{public_forms.new_form}}.
2. Type the {{public_forms.name_label}}, "Soporte técnico" (Technical support).
3. Under {{public_forms.type_label}}, choose {{public_forms.type_ticket}}.
4. Choose the {{public_forms.default_priority_label}} and type the {{public_forms.default_category_label}}.
5. Under {{public_forms.success_message_label}}, type what the sender will see: "Thank you. We'll reply today".
6. If you need to ask something more, add it under {{public_forms.extra_fields_label}}, for example "Contract number".
7. Leave {{public_forms.active_form_label}} ticked and press {{public_forms.create_form}}.

The form appears in the list as {{public_forms.status_active}}.

![The list of public forms](captura:admin-portal-formularios)

### Having it create tasks instead of tickets

Under {{public_forms.type_label}}, choose {{public_forms.type_task}}. You will have to say which project they are created in: it is mandatory. It is useful, for example, for Acme to request improvements to its website directly in Ana's project.

### Sharing it

1. Press {{public_forms.copy_link}} and send the link by email.
2. Or press {{public_forms.copy_widget}} and give it to whoever runs your website: the form will appear inside the page.

Open it yourself first and make a test submission. A new ticket should appear in [Tickets](app:/service-desk).

### Seeing what has arrived

Press the {{public_forms.submissions}} number on the form. Under {{public_forms.submissions_title}} you see the date, who sent it, the subject and the ticket that was created.

> [!importante] When you delete a form, its link stops working immediately. If you only want to pause it for a while, edit it and untick {{public_forms.active_form_label}}.

Press a submission to read all the answers and open the ticket or task that was created.

## {{ajustes.s_portal_translations}}: reviewing what the client reads

Notices and the catalogue are translated automatically into the portal's languages. While nobody reviews a version, the client sees it marked as machine-translated. It is worth reviewing the important ones.

1. Open [{{ajustes.s_portal_translations}}](app:/settings/portal-translations).
2. Leave the filter on {{traduccion_admin.portal_filtro_pendientes}}.
3. Find the content, for example the notice "Corte programado del sábado" (Scheduled outage on Saturday), and press {{traduccion_admin.portal_revisar}}.
4. Read each language and correct what is needed.
5. Publish the version, or reject it if it isn't good.

The notice stops showing under pending and the client sees the published text in their language. If you change the original, the translation goes back on the list as outdated.

To make sure a product name is never translated, add it to the glossary in [AI & languages](manual:admin-ia-e-idiomas).

## {{ajustes.s_portal_chat}}: what can be done in the chat

Example: your team shouldn't be able to video-call clients, and attachments shouldn't exceed 10 MB.

1. Open [{{ajustes.s_portal_chat}}](app:/settings/portal-chat).
2. Turn off the video call setting. Press {{common.save}} on that setting.
3. In the maximum attachment size, type 10. Press {{common.save}}.

The change applies from that moment, with no restart. If you empty a setting, it goes back to its factory value.

| What you adjust | What changes |
|---|---|
| Calls and video calls | Whether the team can call clients. The client never starts a call |
| Attachments | Whether they are allowed, which file types and how big they can be |
| Time limit to edit or delete | How many minutes there are to correct a message already sent |
| Ringtone | How many seconds it rings before it counts as missed |
| Recording and transcription | Whether recording is possible, how long it is kept and the notice the client reads |

> [!ojo] Before allowing calls to be recorded, consult whoever handles data protection and write the notice the client will see.

## If something doesn't work

| What you see | What to do |
|---|---|
| The form's link doesn't work | Check that it is {{public_forms.status_active}} |
| {{public_forms.save_error}} | If it creates tasks, choose the project: it is mandatory |
| {{traduccion_admin.portal_desactivado}} | Turn it on in [Translation](app:/settings/traduccion) |
| {{traduccion_admin.portal_revision_vacia}} | Everything is reviewed. Change the filter to {{traduccion_admin.portal_filtro_todo}} to see what is published |
| It doesn't accept a bigger attachment size | The platform has a maximum. Ask whoever runs the server to raise it |
