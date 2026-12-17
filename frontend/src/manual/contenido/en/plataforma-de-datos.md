---
titulo: Data platform and governance
resumen: Bring in data from other tools, control who queries it and handle data protection requests.
---
## Before you start

These two screens are only for whoever administers the company.

- [Data platform](app:/data-platform): where the data comes from.
- [Data governance](app:/data-governance): who uses it and how it is protected.

## Connecting a tool

Your opportunities are in another program and you want to see them in the reports.

1. Open [Data platform](app:/data-platform) and find the tool under {{etl.titulo}}.
2. Press {{etl.configurar}}.
3. In {{etl.entidad}}, choose the data you need and fill in the fields. Passwords and keys are stored encrypted and are never shown again.
4. Press {{common.save}} and then {{etl.probar}}. The response tells you whether it connects and how many records it would bring.
5. Press {{etl.activar}} and then {{etl.sincronizar}}.

The card shows {{etl.ultimo_sync}} and {{etl.registros}}. With {{etl.ver_registro}} you see each load and its failures.

![The data connectors](captura:plataforma-de-datos-conectores)

### If your tool isn't in the list

Press {{etl.nueva_fuente}}. You need the other program to offer its data over the internet, and its technical owner to give you the address and the key. The new source starts switched off: activate it when the test comes out well.

## Saving a snapshot of the data

It lets you know what changed between two loads.

1. Under {{dataplatform.linaje}}, choose the {{dataplatform.dataset}}.
2. Press {{dataplatform.crear_version}}.
3. After another load, save a second version and press {{dataplatform.diff_ultimos_2}}.

It tells you how many rows were added and how many were removed.

In the list of versions, press a date to see how the data was that day.

## Viewing Microsoft 365 usage

Under {{bio365.titulo}} you will find {{bio365.tab_informes}} and {{bio365.tab_adopcion}}: how many people use each program and how many licences there are for each product. Press {{bio365.sincronizar}} to bring it up to date. The connection is set up in [Settings](app:/settings/m365-informes).

{{dataplatform.activar_streaming}} shows live data while you keep the screen open.

## Finding out who has queried what

1. Open [Data governance](app:/data-governance).
2. Under {{datagovernance.auditoria_de_accesos}}, see the latest accesses. Choose a person to see only theirs.

For a fuller record, with names, dates and filters, use the [company audit](app:/settings/grc).

## Marking data as sensitive

1. Under {{datagovernance.clasificacion_de_campos}}, type the {{datagovernance.dataset_id}} and the field, for example people's email address.
2. Choose the {{datagovernance.nivel_de_sensibilidad}}.
3. Press {{datagovernance.clasificar}}.

It appears in the list with its level. Under {{datagovernance.linaje_de_datos}} you can note which table another one comes from: it helps you know what breaks if you change the first.

The level can be changed in the same list. Saved views can be opened and renamed with {{datagovernance.renombrar}}. A bookmark is seen by everyone else if you switch on {{datagovernance.compartir_con_todos}}.

## Handling a data protection request

A person writes asking you to give them their data, or to delete it. The law gives you 30 days.

1. Under {{bigdpr.titulo}}, {{bigdpr.tab_solicitudes}} tab, choose the {{bigdpr.persona_interesada}} or type their email if they have no account.
2. Choose what they are asking for and press {{bigdpr.nueva_solicitud}}. It is logged with its deadline.
3. If they ask for a copy, press {{bigdpr.exportar}} and send it to them by a secure channel.
4. If they ask for deletion, press {{bigdpr.borrar_pii}} and confirm.
5. Press {{bigdpr.resolver}}.

> [!ojo] Deleting personal data can't be undone. Before you do, check that the requester is who they say they are and that there is no legal obligation to keep the data.

In {{bigdpr.tab_consentimiento}} you record what each person accepts and what they withdraw. {{bigdpr.tab_mascaras}} hides a field from anyone who shouldn't see it in full. {{bigdpr.tab_estadisticas}} counts the pending requests and those past their deadline.

When you resolve it, write {{bigdpr.como_se_resolvio}}: it is the proof that you answered.

## Making sure everything is still in order

1. Under {{datagovernance.resumen_de_gobernanza}}, press {{datagovernance.ejecutar_checks}}.
2. Read the {{datagovernance.kpi_hallazgos}}.

The limits for those checks are in {{bigovernance.titulo}}, {{bigovernance.reglas}} tab: how many hours the data can go without updating and how many reports can fail before a warning.

Under {{datagovernance.compartir_y_colaborar}} you keep named views of the dashboard, comments for the team and bookmarks.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{etl.falta_paquete}} | A component is missing on the server. Pass the text to whoever maintains the installation |
| The connector test fails | Read the reason. It is almost always an expired key or a mistyped address |
| {{dataplatform.sin_conectores}} | Connect a tool before saving versions |
| {{bio365.sin_datos}} | Press {{bio365.sincronizar}} |
| {{datagovernance.error_guardar}} | Check that the fields aren't empty and try again |
