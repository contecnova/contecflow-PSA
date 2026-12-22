---
titulo: Inteligencia artificial e idiomas
resumen: Elige qué inteligencia artificial usa la empresa, para qué y hasta dónde, y configura idiomas, traducción, asignación y reuniones.
---
## Antes de empezar

Lo hace dirección. La asignación automática, también RR. HH.

La aplicación no trae ninguna inteligencia artificial propia ni te obliga a usar una: la eliges tú. Puede ser un servicio de internet, que se paga por uso y necesita una clave, o una instalada en vuestros servidores, de la que no sale ningún dato. Sin ninguna, todo lo demás funciona igual.

> [!importante] Lo que se envía a un servicio externo sale de la empresa. Revisa el contrato de tratamiento de datos con quien lleve la protección de datos antes de encenderlo.

## {{ajustes.s_ai_hub}}: dar de alta el primero

1. Abre [{{ajustes.s_ai_hub}}](app:/settings/ai-hub) y pulsa {{ai.add_provider}}.
2. Elige el {{ai.provider}}. La pantalla te dice dónde conseguir la clave.
3. Pega la {{aihub.api_key}}. Las instaladas en vuestros servidores piden la dirección.
4. Pulsa {{aihub.discover_models}} y elige uno en {{ai.default_model}}.
5. Pulsa {{aihub.test_without_saving}}. Si responde, marca {{ai.set_global_default}} y guarda.

Sale en {{ai.providers}} y los asistentes empiezan a funcionar. La clave no se vuelve a mostrar.

![Los proveedores de inteligencia artificial](captura:admin-ia-e-idiomas-proveedores)

### Usar uno distinto para cada cosa

En {{aihub.tab_routing}}, elige proveedor y modelo para cada función: uno barato para clasificar tickets, uno mejor para redactar. Lo que dejes por defecto usa el principal. Si el elegido falla, se prueba con el siguiente.

### Vigilar el gasto

En {{ai.usage}} ves llamadas y coste. Arriba se lee lo gastado hoy y el tope. Cuando se alcanza, la inteligencia artificial se para hasta el día siguiente y el resto sigue. El tope se pone en [{{ajustes.s_runtime_flags}}](app:/settings/runtime-flags), en el grupo de IA.

### Decir qué no puede salir

En {{aihub.tab_governance}}, pulsa {{aihub.nueva_politica}}. Elige los datos personales que hay que detectar, cómo se ocultan y qué palabras están prohibidas. Una política se edita o se desactiva, pero no se borra.

## {{ajustes.s_ai_governance}}: qué está encendido

Ejemplo: no quieres que analice contratos.

1. Abre [{{ajustes.s_ai_governance}}](app:/settings/ai-governance), pestaña {{governance.tab_modules}}.
2. Apaga {{governance.contract_intelligence_label}}.

Deja de funcionar al momento para todos. En {{governance.tab_usage}} y {{governance.tab_audit}} ves qué se usa y quién lo pidió.

### Cambiar cómo responde el asistente

1. En {{governance.tab_instrucciones}}, pulsa {{governance.instrucciones_nueva}}.
2. Escribe qué tono y qué normas debe seguir. No quites las partes entre llaves: ahí van los datos.
3. Pulsa {{governance.guardar_como_version}}.

Si no te convence, pulsa {{governance.instrucciones_usar}} en una anterior. En {{governance.tab_paquetes}} dejas constancia de los controles que asume la empresa; marcarlos no cambia ningún ajuste.

## {{ajustes.s_idiomas}}

Las personas trabajan en español, inglés o chino; el portal de clientes tiene más idiomas. En [{{ajustes.s_idiomas}}](app:/settings/idiomas):

- {{settingsadvanced.tab_operador}}: el tuyo, en este navegador. No cambia el de los demás.
- {{settingsadvanced.tab_backoffice}}: cambia una palabra en toda la aplicación. Si en tu empresa los proyectos se llaman «obras», elige el idioma, busca el texto, escríbelo y pulsa {{settingsadvanced.guardar_traduccion}}.
- {{settingsadvanced.tab_portal}}: lo mismo con lo que leen los clientes.

### Qué idiomas ofrece el portal

Arriba de {{settingsadvanced.tab_portal}}, en {{idiomas_del_portal.titulo}}:

1. Deja marcados solo los idiomas de tus clientes; por ejemplo, español y francés.
2. En {{idiomas_del_portal.por_defecto}}, elige uno de ellos.
3. Pulsa {{idiomas_del_portal.guardar}}.

El cliente solo ve esos idiomas al elegir el suyo. Quien no ha elegido o tenía uno que has quitado lo ve en el de por defecto, y sus avisos y correos también. Si vuelves a marcar su idioma, recupera el suyo. Tiene que quedar al menos uno. Los idiomas de las personas de la empresa no cambian.

## {{ajustes.s_traduccion}}: hablar con un cliente en otro idioma

El cliente escribe en francés, Luis lee en español y contesta en español.

1. Abre [{{ajustes.s_traduccion}}](app:/settings/traduccion). En {{traduccion_admin.ajustes_titulo}}, elige quién traduce y en qué canales. Guarda.
2. En {{traduccion_admin.glosario_titulo}}, pulsa {{traduccion_admin.nuevo_termino}} para lo que no debe traducirse, como el nombre de tus productos.
3. En {{traduccion_admin.probar_titulo}}, escribe una frase y pulsa {{traduccion_admin.probar}}.

Si sale {{traduccion_admin.prueba_ok}}, los mensajes siguientes ya se traducen.

## {{ajustes.s_ia_asignacion}}: quién hace cada ticket

1. Abre [{{ajustes.s_ia_asignacion}}](app:/settings/ia-asignacion).
2. En {{semanticengine.modo_del_motor}}, deja {{semanticengine.modo_hybrid}}. Si no quieres inteligencia artificial, {{semanticengine.modo_rules_only}}.
3. Guarda y déjalo unas semanas proponiendo.
4. Si acierta, enciende {{semanticengine.auto_tickets}} con un mínimo alto de confianza.

Mientras esté apagado, propone a alguien y una persona confirma. Encendido, asigna sin preguntar. Las opciones de vectores y modelo son para quien lleva los sistemas: las de serie sirven.

## {{ajustes.s_reuniones}}

1. Abre [{{ajustes.s_reuniones}}](app:/settings/reuniones).
2. En {{reuniones.config.consentimiento}}, deja puesto {{reuniones.config.aviso_obligatorio}} y decide si hace falta el sí de todos.
3. En {{reuniones.config.retencion}}, pon cuántos días se guardan el audio y la transcripción. Cuanto menos, mejor.
4. Pulsa {{common.save}}.

Se aplica a las reuniones nuevas; el resumen y las tareas se conservan. Más abajo se conectan Teams, Zoom y Google Meet con los datos que te dé quien los administra. El {{reuniones.config.bot}} y la transcripción externa exigen apuntar antes el contrato con ese proveedor.

Si alguien pide sus datos, en {{reuniones.rgpd.titulo}} descargas lo que dijo o lo suprimes. Suprimir no se puede deshacer.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{aihub.test_config_ko}} | Comprueba la clave, el saldo de la cuenta y el modelo |
| Los asistentes dicen que no hay proveedor | Da de alta uno y márcalo como predeterminado |
| Ayer funcionaba y hoy no | Mira si se ha alcanzado el tope de gasto o si el módulo está apagado |
| Una palabra se traduce mal siempre | Añádela al {{traduccion_admin.glosario_titulo}} |
| {{reuniones.config.bot_sin_contrato}} | Escribe la referencia del contrato y guarda |
