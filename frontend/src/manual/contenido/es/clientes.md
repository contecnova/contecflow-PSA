---
titulo: Clientes
resumen: Da de alta un cliente, ten su ficha al día, dale acceso al portal y sigue si está contento.
---
## Antes de empezar

Los clientes los llevan dirección y los jefes de proyecto. Un cliente puede ser externo (te compra) o una unidad interna de tu empresa; las internas se explican en [Clientes internos](manual:clientes-internos).

## Dar de alta un cliente

1. Abre [{{nav.clients}}](app:/clients). Busca antes su nombre en {{clients.buscar_cliente_por_nombre_o_codigo}}, para no repetirlo.
2. Pulsa {{clients.new_client}}.
3. Escribe el {{clientspage.campo_nombre}}. Es lo único obligatorio, pero con el {{clientspage.campo_cif}} y la {{clicontactos.direccion}} las facturas saldrán completas.
4. Rellena el contacto principal: nombre, cargo, correo y teléfono.
5. Pulsa {{clientspage.crear_cliente}}. El cliente aparece en la lista con su código.

![Lista de clientes](captura:clientes-lista)

## Consultar y corregir la ficha

Pulsa el cliente en la lista. La cabecera enseña los datos de la empresa y su {{clicontactos.seccion_contacto_principal}}; las pestañas, todo lo que hay a su nombre.

| Pestaña | Qué encuentras |
|---|---|
| {{clientspage.tab_contactos}} | Las personas con las que hablas |
| {{clientspage.tab_proyectos}}, {{clientspage.tab_contratos}} y {{clientspage.tab_licencias}} | Lo vinculado a este cliente |
| {{documentos.pestana_documentos}} | Sus documentos |
| {{clientspage.tab_facturas}} | Sus facturas, con su vencimiento y su estado |
| {{clientspage.tab_tickets}} | Lo que ha pedido a soporte |
| {{clientspage.tab_portal}} | Quién entra en el portal y qué ve |

Para cambiar los datos de la empresa, pulsa {{clientspage.editar}}, corrige y pulsa {{clientspage.guardar_cambios}}. Para corregir a la persona principal, usa {{clicontactos.editar_contacto}}.

### Añadir a otra persona

1. En {{clientspage.tab_contactos}}, pulsa {{clients.anadir_contacto}}.
2. Escribe su nombre, su correo y su cargo, y pulsa {{clients.anadir}}.
3. Si pasa a ser tu interlocutor, pulsa {{clicontactos.marcar_principal}}.

### Vincular un proyecto que ya existe

1. En {{clientspage.tab_proyectos}}, pulsa {{clientstabs.vincular_proyecto}}.
2. Busca el proyecto en la lista y pulsa {{clientstabs.mas_vincular}}.

Solo aparecen los proyectos sin cliente: un proyecto pertenece a uno solo.

Casi todo en la ficha se pulsa: un proyecto, un contrato, una licencia, una factura o un ticket abren la suya. El teléfono, el correo y la web del cliente sirven para llamarle, escribirle o visitarla.

## Dar acceso al portal a una persona

Ejemplo: en Acme Industries quieren seguir su proyecto y abrir tickets por su cuenta.

1. En la ficha, abre {{clientspage.tab_portal}} y, dentro, {{clientstabs.sub_accesos}}.
2. Pulsa {{portalusers.crear_usuario_de_portal}}.
3. Escribe el nombre y el correo. Con ese correo entrará.
4. En {{portalacc.modo_leyenda}}, deja la opción recomendada: la persona recibe por correo un enlace de un solo uso y elige ella su contraseña.
5. Marca los proyectos que puede ver y sus permisos: aprobar, ver el presupuesto, ver el equipo.
6. Pulsa {{portaluserstab.crear_acceso}}.

Si la persona ya está en {{clientspage.tab_contactos}}, es más rápido pulsar {{clicontactos.dar_acceso_portal}} al lado de su nombre.

> [!importante] Da el permiso de aprobar solo a quien pueda comprometer a su empresa: con él se aceptan entregables, cambios y presupuestos.

### Cuando alguien no puede entrar o se va

- **Ha perdido el acceso:** pulsa {{portaluserstab.reenviar_acceso}} y recibirá otro enlace.
- **Crees que su cuenta corre peligro:** pulsa {{portaluserstab.forzar_restablecimiento}}. Se cierran sus sesiones y tendrá que poner otra contraseña.
- **Ya no trabaja allí:** pulsa {{portaluserstab.suspender}}. Su historial se conserva.

## Decidir qué ve el cliente en su portal

1. En {{clientspage.tab_portal}}, abre {{clientstabs.sub_config}}.
2. Elige los {{clients.modulos_del_portal}}, el idioma y el {{clientstabs.tier_sla}}.
3. Pulsa {{clients.guardar_configuracion_del_portal}}.

Lo demás del portal (pruebas, solicitudes, avisos y formación) está en [Gestionar el portal](manual:gestionar-el-portal).

## Saber si el cliente está contento

1. Abre [{{nav.nps}}](app:/nps). El {{nps.ranking}} ordena a los clientes.
2. Elige a Acme Industries. La {{nps.current_health}} mezcla su opinión, las entregas, el presupuesto y los tickets; los {{nps.componentes}} dicen cuál la baja.
3. Pulsa {{nps.calc_health}} si quieres el dato de este momento.

![Salud de los clientes](captura:clientes-salud)

Si el cliente te da su nota por teléfono o en una reunión, apúntala en {{nps.register_nps}}: elige la puntuación, escribe quién la ha dado y pulsa {{nps.submit_nps}}. De 0 a 6 cuenta como descontento; 9 y 10, como recomendación.

En {{nps88.respuestas}} lees cada opinión entera. Puedes quedarte solo con las de los descontentos: empieza por esas.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{clients.no_hay_proyectos_disponibles_sin_cliente_asignado}} | El proyecto ya tiene cliente: desvincúlalo antes en la ficha del otro cliente |
| {{portaluserstab.nunca_accedido}} | No ha usado el enlace: pídele que mire el correo no deseado y reenvíale el acceso |
| El acceso se crea, pero avisa de que el correo no ha salido | Dirección tiene que revisar el correo saliente; después, reenvía el acceso |
| {{clientspage.email_invalido}} | Revisa el correo de la empresa: sobra un espacio o falta el dominio |
