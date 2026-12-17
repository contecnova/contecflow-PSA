---
titulo: Systems inventory
resumen: Keep a record of which servers, applications and programs you have, what they depend on and what security flaws they have.
---
## Before you start

Used by management and project managers. On screen, each item in the inventory (a server, an application, a database) is called a CI, a “configuration item”. If it is up to date, you will know in seconds who an outage affects.

Laptops, phones and the licences handed out to people are in [Assets and licences](manual:activos-y-licencias).

## Recording an item

Example: the server that Acme Industries' portal runs on.

1. Open [{{nav.cmdb}}](app:/cmdb) and first search for it by name, code, host or IP.
2. If it is not there, press {{cmdb.new_ci}}.
3. Enter the {{cmdb.ci_name}} and choose {{cmdb.ci_type}}, {{cmdb.status}}, {{cmdb.environment}} and {{cmdb.criticality}}. Depending on the type, other details are requested.
4. Press {{cmdb.create}}. It gets its code and can now be linked to tickets and changes.

![Inventory of items](captura:inventario-cmdb-lista)

Press an item to open its details: its data, what it depends on and the tickets it has had. To change something, press {{common.edit}}.

## Saying what it depends on

1. In the list, press {{cmdb.relationships}} on the item.
2. Choose the {{cmdb.relation_type}} and the other item, and press {{cmdb.add_relation}}.

With {{cmdb.ver_historial_de_cambios}} you see who changed each piece of data and when.

## Knowing who an outage affects

1. Open the {{sd_mercado.tab_impacto}} tab and search for the item.
2. See what it brings down with it if it fails and what breaks if you retire it.

To see it drawn, open {{cmdb.tab_topology}}, choose the {{cmdb.central_ci}} and widen or narrow the {{cmdb.radio_de_expansion}}. Press any point in the drawing to see its details.

> [!consejo] Do this before approving a change too: that way you know which clients to warn.

### If something is recorded twice

The duplicates report compares the ones that look alike. Open them to be sure. Management presses {{soporte88.fusionar}}: the tickets and relationships move to the one that stays and the other is retired. This cannot be undone.

## Controlling installed programs

1. In {{sw.tab_software}}, press {{sw.nuevo_software}}. Enter the name, the manufacturer and who is responsible for it.
2. Open its record and, in {{sw.versiones}}, add the one you use with {{sw.version_nueva}}.
3. In {{sw.instancias}}, say which machine it is installed on.

If the programs are already in Licences & Assets, press {{sw.conciliar_activos}} and they are created automatically.

### Finding where a program is

1. Open {{sw.tab_donde}} and type, for example, “nginx” or “php < 8.2”.
2. Press {{sw.buscar}}. The machines it runs on appear, along with the programs that have it built in.

For the opposite, everything that is on one machine, open {{sw.tab_maquina}}.

## Fixing a vulnerability

1. Open {{sw.tab_vulns}}. The most urgent is at the top.
2. Press a finding. In {{sw.impacto}} you see the affected machines and clients; in {{sw.corregido_en}}, the version that fixes it.
3. In {{sw.remediar}}, choose whether to open a ticket or a change, and create it. It stays linked.
4. If it is a false alarm, mark it in {{sw.triaje}} and explain why in {{sw.notas}}.

![Vulnerabilities in priority order](captura:inventario-cmdb-vulnerabilidades)

### If it cannot be fixed in time

In {{sw.excepcion}}, enter the {{sw.motivo}}, what measures you are taking meanwhile and the date it {{sw.caduca}}, and press {{sw.pedir_excepcion}}. Management approves it. When it expires, the finding is open again.

The machines, services and clients in the finding open when you press them. So does its ticket, if it already has one.

## Seeing a support agent's work

Open [{{nav.agent_dashboard}}](app:/agent-dashboard), choose the person and the {{agent_dashboard.period}}. You will see their open and resolved tickets, the average time, the deadlines they meet and how clients rate them.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{cmdb.no_match}} | Press {{cmdb.clear}} and search with fewer filters |
| {{sw.sin_hallazgos}} | There are no known flaws or management has not turned on the alert sources |
| A finding says {{sw.posible}} | The exact installed version is not known: check it and confirm or dismiss it |
| {{sw.sin_duplicados}} | Nothing to merge: each program appears only once |
| You do not see {{cmdb.tab_agents}} or {{sd_mercado.tab_descubrimiento}} | They fill in the inventory automatically and only management handles them |
