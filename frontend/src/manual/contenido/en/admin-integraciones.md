---
titulo: Connecting other tools
resumen: Email, signing, licences, Microsoft 365, Git, Jira, single sign-on, webhooks, coding agents and data import.
---
## Before you start

| Section | Who |
|---|---|
| Git, Jira, developer portal and data import | Management and project managers |
| Coding agents | Each person creates their own key; management turns it on |
| Everything else | Management |

Have at hand the user or key given to you by the other service. Keys are stored encrypted and never shown again: to change one, type the new one over it.

## {{ajustes.s_integrations}}: email and external services

Example: having notices go out through your company's email.

1. Open [{{ajustes.s_integrations}}](app:/settings/integrations) and find the email group.
2. Type the server, the user and the password. Press {{common.save}}.
3. Press {{settingsadvanced.probar_conexion}}.

You see {{settingsadvanced.conexion_ok}}. If a company has no value of its own, the platform's is used.

## {{ajustes.s_esign}}

1. Open [{{ajustes.s_esign}}](app:/settings/esign).
2. Fill in the DocuSign or Adobe Sign details and save.
3. In your provider's console, paste the addresses shown under {{settings.webhooks_de_sincronizacion_de_estado}}. That way the application knows when they have signed.

The provider changes to {{settings_sections.configurado}}. Without a provider, signatures are noted by hand: [E-signature](manual:firma-electronica) explains it.

## {{ajustes.s_alm_fuentes}}: knowing which licences are used

1. Open [{{ajustes.s_alm_fuentes}}](app:/settings/alm-fuentes) and press {{alm_uso.configurar}} on a source.
2. Type the {{alm_uso.credenciales}} and save.
3. Press {{alm_uso.probar}} and then {{alm_uso.activar}}.
4. Press {{alm_uso.sincronizar}}.
5. Under {{alm_uso.productos_titulo}}, say which licence each product is. What doesn't interest you, {{alm_uso.no_controlar}}.

Actual usage appears in [Assets and licences](manual:activos-y-licencias).

## Microsoft 365

### {{ajustes.s_m365}}

It takes milestones to a calendar and sends notices to Teams. The connection details are entered by whoever installed the application; the steps are under {{pagina_m365.configuracion}}.

1. Open [{{ajustes.s_m365}}](app:/settings/m365).
2. Under {{pagina_m365.calendario}}, type the email of the destination calendar and press {{pagina_m365.push_milestones}}.
3. Under {{pagina_m365.teams}}, type a title and message, and press {{pagina_m365.enviar_a_teams}} to test.

### {{ajustes.s_m365_informes}}

It brings Microsoft 365 usage data into the reports. Open [{{ajustes.s_m365_informes}}](app:/settings/m365-informes), fill in the three details Microsoft gives you, tick {{bio365.sincronizacion_habilitada}} and press {{common.save}}.

## {{ajustes.s_git}}: seeing the code in the task

1. Open [{{ajustes.s_git}}](app:/settings/git).
2. Choose {{git_integration.config_github_title}} or {{git_integration.config_gitlab_title}} and copy the address and the secret.
3. Paste them into your repository, following the steps on screen.
4. Ask your team to put the task's code in the branch name or in the title.

When Diego pushes a change with that code, it shows inside the task.

## {{ajustes.s_jira}}

1. Open [{{ajustes.s_jira}}](app:/settings/jira).
2. Fill in {{jira_integration.url_label}}, {{jira_integration.email_label}}, {{jira_integration.token_label}} and {{jira_integration.project_key_label}}. Press {{jira_integration.save_button}}.
3. Press {{jira_integration.test_button}}.
4. Choose the project where the tasks will go and press {{jira_integration.import_button_title}}.

They appear under {{jira_integration.linked_section_title}}. {{jira_integration.export_button_title}} goes the other way. For Jira to notify instantly, management presses {{pagina_jira.generar_secreto_del_webhook}} and pastes it into Jira.

## {{ajustes.s_enterprise}}

It is in [{{ajustes.s_enterprise}}](app:/settings/enterprise), with one tab for each thing.

### Signing in with the company account (SSO)

1. Press {{pagina_ent.anadir_proveedor}} and choose the {{pagina_ent.proveedor}}, for example Microsoft's.
2. Copy the details your provider has given you.
3. Under {{enterprise.sso_dominios}}, type your email domain: without it anyone can get in.
4. Choose the {{enterprise.sso_rol_defecto}} and tick {{enterprise.sso_activo}}.
5. Press {{pagina_ent.guardar_sso}} and then {{pagina_ent.verificar_config}}.

You see {{pagina_ent.configuracion_valida}} and the button appears on the sign-in screen. Test in another window before closing yours.

To give a role by Microsoft group, open the saved provider again. Under {{enterprise.sso_mapeo}}, press {{enterprise.sso_mapeo_anadir}} and choose the group and the role by name.

> [!consejo] The list of groups comes from Microsoft. If you see a notice instead, ask whoever manages Microsoft to give the application the “GroupMember.Read.All” permission. Meanwhile you can paste the group “Object ID”.

### {{pagina_ent.rgpd}}: someone asks for their data

1. Press {{enterprise.nueva_solicitud}}, choose the {{pagina_ent.tipo}} and the person.
2. Another person in management reviews it and presses {{pagina_ent.procesar}}. Whoever opens it can't approve it.
3. If they asked for a copy, press {{pagina_ent.rgpd_descargar}} and send it to them.

You have 30 days to respond.

> [!ojo] Deleting a person's data can't be undone.

### The other tabs

| Tab | What it is for |
|---|---|
| {{pagina_ent.webhooks}} | Having another system start a flow: {{enterprise.nuevo_webhook}} and copy its address |
| {{pagina_ent.email}} | Email templates and what has been sent |
| {{pagina_ent.integraciones}} | Work tools: {{pagina_ent.configurar}}, {{pagina_ent.probar}} and {{pagina_ent.sync}} |
| {{pagina_ent.mk_pestana}} | Accounting, HR and others: you choose {{pagina_ent.mk_sentido}} and {{pagina_ent.mk_frecuencia}} |
| {{pagina_ent.auditoria}} | Checking that nobody has tampered with the record: {{enterprise.cadena_verificar}} |
| {{pagina_ent.api_keys}} | Giving a key to another program: {{enterprise.nueva_api_key}}. Copy it, it is only seen once. {{pagina_ent.revocar}} cancels it |

### Correcting what is already set up

- **An email template of yours** can be edited and deleted; the built-in ones cannot.
- **A webhook's address** is changed with {{pagina_ent.rotar_direccion}} if you think the wrong person has it. The old one stops working immediately.
- **A key for another program** can have a {{pagina_ent.limite_por_dia}} and a date in {{pagina_ent.caduca_el}}.
- **An integration** can be edited without typing its key again: if you leave the field empty, it is kept.
- **The workflow of a webhook** is edited from its card in {{pagina_ent.webhooks}}, with the Edit the workflow pencil. You can change the name, the description and the {{pagina_ent.flujo_estado}}. Below, in {{pagina_ent.flujo_reintentos_por_paso}}, each step has its {{pagina_ent.flujo_reintentos}}, its {{pagina_ent.flujo_espera}} and {{pagina_ent.flujo_modo_espera}}: always the same, linear or exponential. Click {{common.save}}.
- **All automation workflows** are listed in {{pagina_ent.flujos_titulo}}, below the webhooks, including those no webhook triggers ({{pagina_ent.flujos_sin_webhook}}). Each row shows its status, steps, the webhook that triggers it and the {{pagina_ent.flujos_col_ultima}}. With its buttons you edit it, start it with {{pagina_ent.flujos_ejecutar_boton}}, see its run history or delete it; running and deleting ask for confirmation and are recorded in the audit log.

## {{ajustes.s_webhook_log}}: seeing whether notices arrive

Open [{{ajustes.s_webhook_log}}](app:/settings/webhook-log) and choose {{webhook_log_page.solo_fallidas}}. Open a line to see what was sent and what the other system replied. If one stopped after failing many times, fix it and press {{webhook_log_page.reactivar}}.

### Creating an alert to another system

1. Press {{webhook_log_page.nuevo_webhook}}, give it a name and paste the address the other system gave you.
2. Choose the {{webhook_log_page.eventos}} it needs and save.
3. Press {{webhook_log_page.probar}}. If it arrives, it is working.

You can edit it, pause it or delete it whenever you want.

## {{ajustes.s_developer}}: registering your application

1. Open [{{ajustes.s_developer}}](app:/settings/developer) and press {{developer.new_app_btn}}.
2. Type the name and the redirect address, and tick only the permissions it needs.
3. Press {{developer.create_btn}} and copy the secret.

If you lose it, {{developer.credentials_btn}} and {{developer.rotate_secret_btn}}: the old one stops working immediately.

## {{ajustes.s_mcp}}: working from your editor

It lets OpenCode or Claude Code read and update your tasks with your own permissions.

1. Management opens [{{ajustes.s_mcp}}](app:/settings/mcp), ticks {{mcp.servidor_encendido}} and presses {{mcp.guardar}}. With {{mcp.modo_escritura}} off, they can only read.
2. Diego types a name under {{mcp.credenciales_titulo}}, chooses {{mcp.alcance_read}} and how many days it lasts.
3. Press {{mcp.generar}} and copy the key.
4. Follow the steps under {{mcp.conectar_titulo}}.

## {{ajustes.s_ticket_a_pr}}: having AI propose the fix

An agent reads the client's code, proposes a plan and, if someone approves it, prepares the change. It never publishes it on its own.

1. Open [{{ajustes.s_ticket_a_pr}}](app:/settings/ticket-a-pr) and tick {{ticket_pr.modulo_encendido}}.
2. Under {{ticket_pr.motor_titulo}}, choose the engine and the {{ticket_pr.proveedor_ia}}.
3. Under {{ticket_pr.credenciales_titulo}}, enter the GitHub or GitLab access.
4. Under {{ticket_pr.repos_titulo}}, choose project and repository. Press {{ticket_pr.anadir_repo}}.
5. Under {{ticket_pr.seguridad_titulo}}, leave {{ticket_pr.plan_otra_persona}} ticked. Save.
6. Under {{ticket_pr.prueba_titulo}}, press {{ticket_pr.probar}}. Everything must come out fine.

What each project spends is under {{ticket_pr.costes_titulo}}.

A repository already added can be edited in the list; there is no need to remove it to change a detail.

## {{ajustes.s_import}}: bringing in your data

From here you import from Excel, all in one place, what you can create by hand: clients and contacts, people, projects and tasks, inventory items, hours and expenses.

1. Open [{{ajustes.s_import}}](app:/settings/import). In {{importar.lanzador_titulo}} press {{importar.boton}} on the row of what you want to bring in.
2. Press {{importar.descargar_plantilla}}, fill it in without changing the column titles and upload it with {{importar.elegir_fichero}}.
3. Press {{importar.revisar}}. Nothing is saved yet: each row shows as {{importar.estado_nueva}}, {{importar.estado_repetida}} or {{importar.estado_error}}.
4. With no errors, press the import button.

Start with people and projects: tasks, hours and expenses need them. The detailed steps are in [Import from Excel](manual:importar-desde-excel).

![Importing data from a file](captura:admin-integraciones-importar)

In the {{importar.historial}}, open an import to see what was created and why the rows with errors failed. The old CSV import no longer exists.

## {{ajustes.s_bi_incrustacion}}

To show the indicators inside another tool, such as a Teams tab, SharePoint or the intranet. Open {{ajustes.s_bi_incrustacion}} in Settings. It is done by whoever administers the indicators.

1. Tick {{dataplatform.incr_propia}} if you want it to work inside the application too.
2. In {{dataplatform.incr_sitios}}, type the addresses of the sites that may embed them. They add to the ones the installation already allows.
3. In {{dataplatform.incr_origenes}}, type the pages that load the indicators with the JavaScript SDK.
4. For people to sign in with the account of another identity provider, turn on {{dataplatform.incr_sso}}. Click {{dataplatform.incr_anadir_emisor}} and fill in the {{dataplatform.incr_emisor}}, the {{dataplatform.incr_firma}} and the {{dataplatform.incr_secreto}} you agreed with that provider.
5. Click {{common.save}}.

The secret is not shown again: when you come back, it shows {{dataplatform.incr_secreto_puesto}}. If you leave the field empty, the saved one is kept. A new issuer needs its secret.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{settingsadvanced.conexion_fallo}} | Copy the key again, without spaces. Check whether it has expired on the other service |
| {{pagina_ent.configuracion_incompleta}} | A detail from the provider is missing: the window says which |
| {{importar.corrige_y_vuelve}} | Correct the rows indicated in your Excel file and upload it again |
| Code changes don't show in the task | The task's code isn't in the branch or in the title |
| {{pagina_m365.no_configurado}} in Microsoft 365 | Ask whoever runs the server to follow the {{m365.guia_de_configuracion}} |
