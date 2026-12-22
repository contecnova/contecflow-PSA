---
titulo: Setting up the company
resumen: Where to start setting up, and all the company settings: details, branding, offices, departments, numbering, documents and storage.
---
## The recommended order

If you have just installed, follow this order. Each step uses what came before, so you won't have to go back.

1. **The company.** Currency, time zone, offices and departments: on this page.
2. **The people.** Users, roles, work schedules and vacation: [People and permissions](manual:admin-personas-y-permisos).
3. **The projects.** Types, templates and statuses: [Setting up projects](manual:admin-proyectos).
4. **The clients.** Add the first ones in [Clients](manual:clientes) and set the rates in [Setting up finance](manual:admin-finanzas).
5. **The approvals.** Who authorises expenses, hours and absences: [Approvals and policies](manual:admin-aprobaciones-y-politicas).
6. **The rest, when needed:** the [Service Desk](manual:admin-service-desk), [artificial intelligence](manual:admin-ia-e-idiomas), the [connections with other tools](manual:admin-integraciones) and the [portal](manual:admin-portal).

Before giving everyone access, set the password policy in [Security](manual:admin-seguridad).

## Before you start

Whoever administers the company does this. HR can change the departments, and project managers the document types.

Everything is in [Settings](app:/settings). If you can't find something, type a word in {{ajustes.buscar}}

## {{ajustes.s_setup}}: what's missing

1. Open [{{ajustes.s_setup}}](app:/settings/setup). Each item says {{puesta.hecho}} or {{puesta.pendiente}}.
2. Press {{puesta.configurar}} on the first one that is missing.
3. Come back here: what you have completed now shows as done.

It isn't ticked by hand: the application checks it. Finish the required ones before opening the application to everyone else; the recommended ones can wait.

![The getting-started list](captura:admin-empresa-puesta-en-marcha)

## {{ajustes.s_general}}: currency, time and language

Example: the company is in the Canary Islands and works seven and a half hours a day.

1. Open [{{ajustes.s_general}}](app:/settings/general).
2. Choose the {{settings.currency}}, the {{settings.timezone}} and the {{settings_sections.idioma}}.
3. Type 7.5 in {{settings.work_hours}}.
4. Press {{common.save}}. You see {{i18n.saved}}.

From then on, working days are calculated with that schedule and hours are shown in that time zone. The language is the one for new people; those who have already signed in keep theirs.

Below you can turn on {{settings.cierre_de_sesion_por_inactividad}} and choose after how many minutes. It is saved when you press, and warns one minute before signing out.

## {{ajustes.s_branding}}: your logo and your colours

1. Open [{{ajustes.s_branding}}](app:/settings/branding).
2. Press {{marca.logotipo_subir}} and choose the image: PNG, JPEG or WebP, up to the maximum size shown in the text below. Best with a transparent background and wider than tall.
3. Type the {{marca.nombre}} and choose the colours for {{marca.primary_color}}, {{marca.accent_color}} and {{marca.text_color}}. Below you see how it looks.
4. Press {{marca.guardar}}.

The logo appears straight away in the application header, on PDF invoices and reports and in your clients' portal (if their company has no logo of its own). To change it, {{marca.logotipo_cambiar}}; to stop using it, {{marca.logotipo_quitar}} and everything goes back to how it was. The name and colours change the invoices and reports generated from now on; the rest of the portal's look is changed separately, in [Managing the portal](manual:gestionar-el-portal).

> [!ojo] SVG is not accepted: export it to PNG first.

## {{ajustes.s_offices}}: where you work

They are used for holidays and each place's time. Example: you are opening in Seville.

1. Open [{{ajustes.s_offices}}](app:/settings/offices).
2. Type the {{settings.nombre_de_la_sede}}, the country, the city and the time zone.
3. Press {{settings.anadir}}.

Seville appears in the list and you can now assign people and local holidays to it in Absences.

## {{ajustes.s_depts}}

1. Open [{{ajustes.s_depts}}](app:/settings/depts).
2. Under {{settings.departments}}, type the name, for example "Quality", and press {{settings.anadir}}.
3. If you keep a joint budget for several departments, create a group under {{settings.areas}} and choose it in each department.

"Quality" can now be chosen on each person's record. Before deleting a department, move its people to another.

## {{ajustes.s_numbering}}: what things are called

Decide whether your tickets are called TK-0001 or SOP-2026-0001.

1. Open [{{ajustes.s_numbering}}](app:/settings/numbering) and find the row.
2. Change the {{settings_sections.prefijo}}, the separator, the {{settings.digitos}} or tick {{settings.incluir_ano}}.
3. Leave the field: it saves by itself and the sample shows the next number.

Existing ones don't change their names.

> [!ojo] Don't press {{settings_sections.resetear}} on invoices: the counter goes back to zero and invoice numbering has to be consecutive. Choose the format before issuing the first one and don't touch it.

## {{ajustes.s_documentos}}: types and rules

Each type decides how long a document is kept and who approves it. Example: contracts are kept for six years and someone has to approve them.

1. Open [{{ajustes.s_documentos}}](app:/settings/documentos) and press {{documentos.nuevo_tipo}}.
2. Type the name in Spanish, English and Chinese, and the {{documentos.clave}}: a short word, in lowercase.
3. Enter 2190 in {{documentos.retencion_dias}} and tick {{documentos.requiere_aprobacion}}.
4. If you want to ask for more data, such as the signing date, press {{documentos.anadir_campo}}.
5. Press {{documentos.guardar}}.

New contracts start as drafts until someone approves them. Under {{documentos.cfg_carpetas}} you make everything uploaded to "Contratos" (Contracts) be of that type without having to choose it.

Also on this screen:

- {{documentos.cfg_ajustes}}: how many days something deleted can be recovered and which documents can never leave for an external artificial intelligence.
- {{documentos.cfg_salud}}: if someone can't find a document that exists, check here whether it failed and press {{documentos.reindexar_todo}}.

## {{ajustes.s_almacenamiento}}: where files are kept

If you change nothing, the platform stores them and that is fine. Change it only if your company requires them to be in its own store; ask whoever runs the systems for the details.

1. Open [{{ajustes.s_almacenamiento}}](app:/settings/almacenamiento) and fill in {{almacen.destino}}.
2. Save and test the connection. Wait until you see the date of a successful test.
3. Under {{almacen.modo}}, choose {{almacen.modo_propio}}. New files now go there.
4. Press {{almacen.migrar_a_propio}} to move the old ones. You can keep working meanwhile.

Here you also see how much space you are using. When it fills up, nothing more can be uploaded.

## If something doesn't work

| What you see | What to do |
|---|---|
| You can't find a setting | It may belong to another role. You only see the ones that apply to you |
| Outgoing email is still pending | It is set up at installation: tell whoever maintains the server |
| Times show up shifted | Check the company's time zone, the office's and your own account's |
| {{almacen.aviso_incompleto}} | Complete the details and repeat the test |
| {{almacenLocal.lleno}} | Delete what you don't need and tell whoever maintains the server |
