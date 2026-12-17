---
titulo: Clients
resumen: Add a client, keep its record up to date, give it portal access and see whether it is happy.
---
## Before you start

Clients are managed by management and project managers. A client can be external (it buys from you) or an internal unit of your own company; internal units are explained in [Internal clients](manual:clientes-internos).

## Adding a client

1. Open [{{nav.clients}}](app:/clients). First look for its name in {{clients.buscar_cliente_por_nombre_o_codigo}}, so you do not duplicate it.
2. Press {{clients.new_client}}.
3. Enter the {{clientspage.campo_nombre}}. It is the only required field, but with the {{clientspage.campo_cif}} and the {{clicontactos.direccion}} the invoices will come out complete.
4. Fill in the primary contact: name, job title, email and phone.
5. Press {{clientspage.crear_cliente}}. The client appears in the list with its code.

![Client list](captura:clientes-lista)

## Viewing and correcting the record

Press the client in the list. The header shows the company's details and its {{clicontactos.seccion_contacto_principal}}; the tabs show everything held in its name.

| Tab | What you find |
|---|---|
| {{clientspage.tab_contactos}} | The people you deal with |
| {{clientspage.tab_proyectos}}, {{clientspage.tab_contratos}} and {{clientspage.tab_licencias}} | What is linked to this client |
| {{documentos.pestana_documentos}} | Its documents |
| {{clientspage.tab_facturas}} | Its invoices, with their due date and status |
| {{clientspage.tab_tickets}} | What it has asked support for |
| {{clientspage.tab_portal}} | Who signs in to the portal and what they see |

To change the company's details, press {{clientspage.editar}}, make the changes and press {{clientspage.guardar_cambios}}. To correct the primary person, use {{clicontactos.editar_contacto}}.

### Adding another person

1. In {{clientspage.tab_contactos}}, press {{clients.anadir_contacto}}.
2. Enter their name, email and job title, and press {{clients.anadir}}.
3. If they become your main contact, press {{clicontactos.marcar_principal}}.

### Linking a project that already exists

1. In {{clientspage.tab_proyectos}}, press {{clientstabs.vincular_proyecto}}.
2. Find the project in the list and press {{clientstabs.mas_vincular}}.

Only projects with no client appear: a project belongs to one client only.

Almost everything in the details can be pressed: a project, a contract, a licence, an invoice or a ticket opens its own. The client's phone, email and website let you call, write or visit.

## Giving a person portal access

Example: at Acme Industries they want to follow their project and open tickets on their own.

1. On the record, open {{clientspage.tab_portal}} and, inside it, {{clientstabs.sub_accesos}}.
2. Press {{portalusers.crear_usuario_de_portal}}.
3. Enter the name and email. They will sign in with that email.
4. In {{portalacc.modo_leyenda}}, leave the recommended option: the person receives a single-use link by email and chooses their own password.
5. Tick the projects they can see and their permissions: approve, see the budget, see the team.
6. Press {{portaluserstab.crear_acceso}}.

If the person is already in {{clientspage.tab_contactos}}, it is quicker to press {{clicontactos.dar_acceso_portal}} next to their name.

> [!importante] Give the approve permission only to someone who can commit their company: with it, deliverables, changes and quotes are accepted.

### When someone cannot sign in or leaves

- **They have lost access:** press {{portaluserstab.reenviar_acceso}} and they will receive another link.
- **You think their account is at risk:** press {{portaluserstab.forzar_restablecimiento}}. Their sessions are closed and they will have to set a new password.
- **They no longer work there:** press {{portaluserstab.suspender}}. Their history is kept.

## Deciding what the client sees in its portal

1. In {{clientspage.tab_portal}}, open {{clientstabs.sub_config}}.
2. Choose the {{clients.modulos_del_portal}}, the language and the {{clientstabs.tier_sla}}.
3. Press {{clients.guardar_configuracion_del_portal}}.

The rest of the portal (tests, requests, notices and training) is covered in [Managing the client portal](manual:gestionar-el-portal).

## Knowing whether the client is happy

1. Open [{{nav.nps}}](app:/nps). The {{nps.ranking}} ranks the clients.
2. Choose Acme Industries. The {{nps.current_health}} combines its feedback, deliveries, budget and tickets; the {{nps.componentes}} tell you which one is pulling it down.
3. Press {{nps.calc_health}} if you want the figure as of this moment.

![Client health](captura:clientes-salud)

If the client gives you its score by phone or in a meeting, record it in {{nps.register_nps}}: choose the score, enter who gave it and press {{nps.submit_nps}}. From 0 to 6 counts as unhappy; 9 and 10 count as recommending you.

In {{nps88.respuestas}} you read each opinion in full. You can keep only those from unhappy clients: start with them.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{clients.no_hay_proyectos_disponibles_sin_cliente_asignado}} | The project already has a client: unlink it first on the other client's record |
| {{portaluserstab.nunca_accedido}} | They have not used the link: ask them to check their spam folder and resend the access |
| The access is created, but it warns that the email was not sent | Management needs to check outgoing email; then resend the access |
| {{clientspage.email_invalido}} | Check the company's email: there is an extra space or the domain is missing |
