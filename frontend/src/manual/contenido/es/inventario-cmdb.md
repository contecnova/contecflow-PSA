---
titulo: Inventario de sistemas
resumen: Ten apuntado qué servidores, aplicaciones y programas hay, de qué dependen y qué fallos de seguridad tienen.
---
## Antes de empezar

Lo usan dirección y los jefes de proyecto. En pantalla, cada cosa del inventario (un servidor, una aplicación, una base de datos) se llama CI, «elemento de configuración». Si está al día, sabrás en segundos a quién afecta una avería.

Los portátiles, los teléfonos y las licencias que se entregan a la gente están en [Activos y licencias](manual:activos-y-licencias).

## Apuntar un elemento

Ejemplo: el servidor en el que corre el portal de Acme Industries.

1. Abre [{{nav.cmdb}}](app:/cmdb) y búscalo antes por nombre, código, host o IP.
2. Si no está, pulsa {{cmdb.new_ci}}.
3. Escribe el {{cmdb.ci_name}} y elige {{cmdb.ci_type}}, {{cmdb.status}}, {{cmdb.environment}} y {{cmdb.criticality}}. Según el tipo, se piden otros datos.
4. Pulsa {{cmdb.create}}. Recibe su código y ya se puede enlazar con tickets y cambios.

![Inventario de elementos](captura:inventario-cmdb-lista)

Pulsa un elemento para abrir su ficha: sus datos, de qué depende y los tickets que ha tenido. Para cambiar algo, pulsa {{common.edit}}.

## Decir de qué depende

1. En la lista, pulsa {{cmdb.relationships}} en el elemento.
2. Elige el {{cmdb.relation_type}} y el otro elemento, y pulsa {{cmdb.add_relation}}.

Con {{cmdb.ver_historial_de_cambios}} ves quién cambió cada dato y cuándo.

## Saber a quién afecta una avería

1. Abre la pestaña {{sd_mercado.tab_impacto}} y busca el elemento.
2. Mira qué arrastra si falla y qué se rompe si lo retiras.

Para verlo dibujado, abre {{cmdb.tab_topology}}, elige el {{cmdb.central_ci}} y amplía o reduce el {{cmdb.radio_de_expansion}}. Pulsa cualquier punto del dibujo para ver sus datos.

> [!consejo] Hazlo también antes de aprobar un cambio: así sabes a qué clientes hay que avisar.

### Si algo está apuntado dos veces

El informe de duplicados compara los que se parecen. Ábrelos para estar seguro. Dirección pulsa {{soporte88.fusionar}}: los tickets y las relaciones pasan al que se queda y el otro se retira. No se puede deshacer.

## Controlar los programas instalados

1. En {{sw.tab_software}}, pulsa {{sw.nuevo_software}}. Escribe el nombre, el fabricante y quién responde de él.
2. Abre su ficha y, en {{sw.versiones}}, añade la que usas con {{sw.version_nueva}}.
3. En {{sw.instancias}}, di en qué máquina está instalado.

Si los programas ya están en Activos y licencias, pulsa {{sw.conciliar_activos}} y se crean solos.

### Buscar dónde está un programa

1. Abre {{sw.tab_donde}} y escribe, por ejemplo, «nginx» o «php < 8.2».
2. Pulsa {{sw.buscar}}. Salen las máquinas en las que corre y los programas que lo llevan dentro.

Para lo contrario, todo lo que hay en una máquina, abre {{sw.tab_maquina}}.

## Arreglar una vulnerabilidad

1. Abre {{sw.tab_vulns}}. Lo más urgente está arriba.
2. Pulsa un hallazgo. En {{sw.impacto}} ves las máquinas y los clientes afectados; en {{sw.corregido_en}}, la versión que lo arregla.
3. En {{sw.remediar}}, elige si abres un ticket o un cambio, y créalo. Queda enlazado.
4. Si es una falsa alarma, márcalo en {{sw.triaje}} y explica por qué en {{sw.notas}}.

![Vulnerabilidades por orden de prioridad](captura:inventario-cmdb-vulnerabilidades)

### Si no se puede arreglar a tiempo

En {{sw.excepcion}}, escribe el {{sw.motivo}}, qué medidas tomas mientras tanto y la fecha en que {{sw.caduca}}, y pulsa {{sw.pedir_excepcion}}. La aprueba dirección. Al caducar, el hallazgo vuelve a estar abierto.

Las máquinas, los servicios y los clientes del hallazgo se abren al pulsarlos. Si ya tiene un ticket, también.

## Ver el trabajo de un agente de soporte

Abre [{{nav.agent_dashboard}}](app:/agent-dashboard), elige a la persona y el {{agent_dashboard.period}}. Verás sus tickets abiertos y resueltos, el tiempo medio, los plazos que cumple y cómo la valoran los clientes.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{cmdb.no_match}} | Pulsa {{cmdb.clear}} y busca con menos filtros |
| {{sw.sin_hallazgos}} | No hay fallos conocidos o dirección no ha activado las fuentes de avisos |
| Un hallazgo dice {{sw.posible}} | No se sabe la versión exacta instalada: compruébala y confírmalo o descártalo |
| {{sw.sin_duplicados}} | Nada que fusionar: cada programa está una sola vez |
| No ves {{cmdb.tab_agents}} ni {{sd_mercado.tab_descubrimiento}} | Rellenan el inventario automáticamente y solo las maneja dirección |
