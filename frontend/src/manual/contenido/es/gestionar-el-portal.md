---
titulo: Gestionar el portal de clientes
resumen: Prepara las pruebas, contesta a lo que piden los clientes, avísales y ofréceles formación.
---
## Antes de empezar

El portal es la web en la que el cliente sigue su proyecto, pide cosas y abre tickets. Aquí está la parte que hace tu equipo:

| Pantalla | Para qué | Quién la abre |
|---|---|---|
| [{{nav.client_portal}}](app:/client-portal) | Lo de cada proyecto: contactos, pruebas, solicitudes y documentos | Dirección y jefes de proyecto |
| [{{nav.portal_autoservicio}}](app:/portal-autoservicio) | Peticiones, citas y comentarios | Dirección, jefes de proyecto, jefes de equipo y RR. HH. |
| [{{nav.portal_alertas}}](app:/portal-alertas) | Avisos a muchos clientes a la vez | Dirección, jefes de proyecto y jefes de equipo |
| [{{nav.formacion_portal}}](app:/formacion-portal) | Cursos para los clientes | Dirección y RR. HH. |

Los accesos de cada persona se dan desde la ficha del cliente: [Clientes](manual:clientes).

## Preparar unas pruebas para el cliente

Ejemplo: Acme Industries tiene que dar por buena la primera entrega.

1. Abre [{{nav.client_portal}}](app:/client-portal) y elige el proyecto.
2. En {{client_portal.tab_uat}}, pulsa {{client_portal.uat_new_session}}.
3. Escribe el título, la dirección del entorno de pruebas y la {{client_portal.uat_label_deadline}}.
4. Pulsa {{client_portal.uat_add_test_case}} por cada comprobación: qué hay que hacer y qué debería pasar. Escríbelo para alguien que no conoce el proyecto.
5. Pulsa {{client_portal.uat_create_session}}. El cliente ya la ve en su portal.

Los resultados aparecen en la misma sesión. Si el cliente ha encontrado algo, cambia el estado de la incidencia cuando esté resuelta.

Si te has equivocado, pulsa {{common.edit}}. Puedes hacerlo hasta que el cliente la firme; después es una prueba de lo acordado, y para repetirla se crea otra.

## Contestar a una solicitud

1. En {{client_portal.tab_requests}}, busca la solicitud y pulsa {{client_portal.fr_respond}}.
2. Explica tu respuesta y pon las horas, el coste y las semanas.
3. En {{client_portal.fr_label_status}}, elige {{client_portal.fr_status_estimated}} si se la presupuestas o {{client_portal.fr_status_rejected}} si no se puede hacer.
4. Pulsa {{client_portal.fr_send_response}}. El cliente la aprueba o la rechaza desde su portal.
5. Si la aprueba, pulsa {{client_portal.fr_start_dev}} y, al acabar, {{client_portal.fr_completed}}.

### Compartir un documento

En {{client_portal.tab_documents}}, pulsa {{client_portal.docs_add}}, rellena el título y el enlace al archivo, y pulsa {{client_portal.docs_share}}. Marca {{client_portal.docs_requires_signature}} si tiene que firmarlo.

Pulsa una solicitud para leerla entera. Mientras el cliente no haya decidido, puedes usar {{portaleq.corregir_respuesta}}. Un documento compartido se cambia con {{common.edit}} y deja de verse con {{portaleq.doc_retirar}}; si ya está firmado, no se toca.

## Atender peticiones y citas

1. Abre [{{nav.portal_autoservicio}}](app:/portal-autoservicio). En {{portalServicio.pestana_peticiones}} está lo que los clientes han pedido por su cuenta: altas y bajas de usuarios, más horas, gestiones.
2. Abre una, elige el resultado en {{portalServicio.resolver_como}}, escribe una nota y pulsa {{portalServicio.resolver}}. Al darla por hecha, se aplica sola.
3. En {{portalServicio.pestana_agenda}}, pulsa {{portalServicio.confirmar}} en las citas que puedas atender. Se crea la reunión en tu agenda y se avisa al cliente.
4. En {{portalServicio.pestana_comentarios}}, contesta las dudas sobre los documentos.

![Peticiones de los clientes](captura:gestionar-el-portal-peticiones)

## Avisar a los clientes

Sirve para algo que afecta a varios: un parche urgente, un corte previsto.

1. En [{{nav.portal_alertas}}](app:/portal-alertas), pulsa {{portalServicio.nueva_alerta}}.
2. Elige el tipo y la gravedad, escribe el texto y los {{portalServicio.pasos}}, uno por línea.
3. Elige los {{portalServicio.destino}} y pulsa {{portalServicio.guardar}}.
4. Abre la alerta, pulsa {{portalServicio.traducir}}, repasa los idiomas y pulsa {{portalServicio.enviar_revision}}.
5. Una persona de dirección que no la haya escrito pulsa {{portalServicio.aprobar}}.
6. Pulsa {{portalServicio.publicar}}. Los clientes la reciben.

En {{portalServicio.seguimiento}} ves quién la ha leído. Con {{portalServicio.reenviar_sin_leer}} insistes solo a quien falta.

![Alertas enviadas a los clientes](captura:gestionar-el-portal-alertas)

## Ofrecer formación

1. En [{{nav.formacion_portal}}](app:/formacion-portal), pulsa {{portalServicio.nuevo_contenido}}, rellena el título, el tipo y el enlace, y guárdalo. Si es un fichero, ábrelo después y pulsa {{portalServicio.subir_fichero}}.
2. Otra persona abre el contenido y pulsa {{portalServicio.aprobar}}; después, {{portalServicio.publicar}}.
3. En {{portalServicio.pestana_asignaciones}}, pulsa {{portalServicio.nueva_asignacion}}, elige el curso y a quién va. Si es {{portalServicio.obligatoria}}, pon un plazo.

Para dar más o menos tiempo en una obligatoria, pulsa {{portalServicio.cambiar_plazo}}. Cambia también para quien la tiene a medias, no para quien ya la terminó. Los días cuentan desde que se le asignó.

## Enseñar el proyecto a quien no tiene cuenta

Sirve para alguien que solo quiere ver cómo va, como la dirección del cliente.

1. En [{{nav.client_portal}}](app:/client-portal), elige el proyecto y abre {{portaleq.enlaces}}.
2. Pulsa {{portaleq.enlace_crear}}.
3. Pulsa {{portaleq.enlace_copiar}} y envíalo. Hazlo en ese momento: después no se vuelve a mostrar.

Caduca solo. Si lo tiene quien no debe, pulsa {{portaleq.enlace_revocar}} y deja de funcionar.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{client_portal.empty_select_title}} | Elige un proyecto en la lista de arriba |
| {{portalServicio.sod_curso}} | Pide a alguien de dirección o de RR. HH. que lo apruebe |
| No puedes aprobar una alerta | La redactaste tú o no eres de dirección |
| {{portalServicio.sin_publicados}} | Publica antes el curso |
| El cliente no ve una sección | Puede estar apagada en la configuración de su portal, en su ficha |
