---
titulo: Running several companies on the platform
resumen: Add companies, enter them to give support, suspend them, cancel them and update the version.
---
## Before you start

This page is only for whoever administers the whole platform, the superadministrator. If you administer a single company, you won't see these sections.

Each company has its own people, projects and data, kept separate from the others. Everything you do here is recorded.

## {{ajustes.s_organizations}}: adding a company

1. Open [{{ajustes.s_organizations}}](app:/settings/organizations) and press {{organizations.nueva_organizacion}}.
2. Type the {{pagina_orgs.nombre}}, "Acme Industries SA".
3. Under {{organizations.slug_identificador_unico}}, type a short name in lowercase with no spaces: "acme".
4. Enter the {{organizations.max_usuarios}} and the {{organizations.max_proyectos}} they have contracted.
5. Type the {{organizations.email_del_admin}} and the {{pagina_orgs.nombre_del_admin}}.
6. Press {{pagina_orgs.crear}}.

You see {{pagina_orgs.empresa_creada}} with that person's initial password. Copy it now: it is not shown again. Give it to them through a secure channel and ask them to change it when they sign in. Their next step is [Setting up the company](manual:admin-empresa).

![The list of companies](captura:plataforma-empresas-lista)

## Entering a company to help

By default you don't see any company's data. You have to choose one and say why.

1. At the top, press {{empresa_elegida.elegir}}.
2. Choose the {{empresa_elegida.empresa}}.
3. Type the {{empresa_elegida.motivo}}: "Support ticket: an invoice doesn't add up". Its administration will see it.
4. Type the {{empresa_elegida.minutos}} and press {{empresa_elegida.entrar}}.

A banner appears with the company, the time it expires and the reason. When you finish, open the same button and press {{empresa_elegida.salir}}.

### Seeing what a person sees

1. On the company's page, find the person and press {{pagina_orgs.entrar_como}}.
2. Type the reason and press {{pagina_orgs.entrar}}.

You get in with their session for a limited time and you can't touch their passwords.

> [!importante] Tell the person beforehand. What you do will appear in their company's log.

## Managing a company

Press the company in the list to open its page.

| To do this | Press |
|---|---|
| Change the name, the limits or require two-step verification | {{pagina_orgs.editar}} |
| Add someone who already has an account on the platform | {{pagina_orgs.asignar_usuario}} |
| Take a copy of its data | {{pagina_orgs.exportar_datos}} |

If you tick {{organizations.exigir_mfa}}, anyone without it will have to turn it on when signing in.

### Suspending, for example for non-payment

1. Press {{pagina_orgs.suspender}} and type the {{pagina_orgs.motivo_2}}.
2. Confirm.

Nobody from that company can sign in, and anyone already inside is signed out. The data isn't touched. To give access back, press {{pagina_orgs.activar}}.

### Cancelling

1. Press {{pagina_orgs.exportar_datos}} and hand the file to the client.
2. Press {{pagina_orgs.dar_de_baja}}, type the reason and confirm.

The company is suspended and a waiting period starts, of 30 days if nobody has changed it. The page shows the exact date. Until then you can press {{pagina_orgs.deshacer_baja}}; afterwards you will have to activate it.

> [!ojo] When the waiting period ends, all its data is deleted and there is no way back.

## {{ajustes.s_actualizaciones}}: putting on a new version

Two people are needed: one proposes and another approves.

### Proposing

1. Open [{{ajustes.s_actualizaciones}}](app:/settings/actualizaciones) and press {{actualizaciones.consultar}}.
2. Under {{actualizaciones.publicadas}}, find the one that says {{actualizaciones.recomendada}}.
3. Press {{actualizaciones.notas_ver}} and read what changes.
4. Press {{actualizaciones.proponer}} and type the {{actualizaciones.motivo}}: why and at what time it suits. If it asks for the {{actualizaciones.referencia_cab}}, enter the code of the approved change.

A major version can't be skipped: if there are several ahead, you go through each one.

### Approving

1. The second person opens the same screen and finds the proposal under {{actualizaciones.solicitudes}}.
2. Press {{actualizaciones.aprobar}}, or {{actualizaciones.rechazar}} with the reason.

The application makes a copy, installs and checks that everything works. If something fails, it goes back to the previous version on its own. During that time nobody can work: do it outside office hours. In some installations, whoever runs the server has to launch it, as [Installing and maintaining](manual:instalar-y-mantener) explains.

The result appears under {{actualizaciones.historial}}.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{empresa_elegida.requerida}} | Press {{empresa_elegida.elegir}} |
| {{pagina_orgs.no_se_puede_quitar_ultimo_usuario}} | Add another person first |
| {{actualizaciones.hay_activa}} | Decide the earlier one before proposing another |
| {{actualizaciones.error_origen}} | Check that the server has a connection and check again |
| {{actualizaciones.aviso_sin_publicadas}} | No version has been published yet: there is nothing to install |
| {{actualizaciones.falta_sin_firmantes}} | Whoever runs the server adds the key of whoever publishes versions |
| {{actualizaciones.falta_sin_segundo_aprobador}} | Whoever runs the server appoints another person with `setup superadmin nombrar` |
| {{actualizaciones.falta_sin_ejecutor}} | Whoever runs the server starts it with `setup actualizar servicio instalar` |
| You can't approve the update | You proposed it: another person has to approve it |
| The update failed and couldn't roll back | Tell whoever runs the server: the copy has to be restored by hand |
