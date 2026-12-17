---
titulo: Firma electrónica
resumen: Pide la firma de un documento, sigue quién ha firmado y anula lo que ya no haga falta.
---
## Antes de empezar

Pedir y anular firmas es cosa de dirección. Los jefes de proyecto pueden entrar, pero solo ven las solicitudes que son suyas.

Hay dos maneras de firmar, según lo que tenga contratado tu empresa:

| Manera | Cómo funciona |
|---|---|
| Con un servicio de firma | El documento se envía por correo y cada persona firma en línea |
| {{pagina_esign.manual}} | Se firma fuera, por ejemplo en papel, y aquí se apunta quién ha firmado |

Arriba, en la pantalla, pone qué servicios están conectados. Se configuran en Ajustes.

El documento tiene que estar antes en [Documentos](app:/documents). Si no lo está, súbelo: se explica en [Documentos, wiki y búsqueda](manual:documentos-y-wiki).

## Pedir una firma

Hay que firmar el contrato de mantenimiento con Acme Industries. Firma primero Ana Torres y después la directora de Acme.

1. Abre [Firma electrónica](app:/esign) y pulsa {{esign.nueva_solicitud}}.
2. En {{esign.document}}, elige el contrato.
3. Escribe el {{esign.subject}}: «Contrato de mantenimiento de Acme».
4. Elige el {{esign.provider}}. Si no tenéis ninguno conectado, deja la opción manual.
5. En {{esign.valid_days}}, pon cuántos días hay para firmar, entre 1 y 30.
6. Escribe el nombre y el correo de Ana, con el orden 1.
7. Pulsa {{esign.add_signer}} y escribe los de la directora de Acme, con el orden 2.
8. Pulsa {{esign.request_signature}}.

La solicitud sale la primera de la lista, con cuántas personas han firmado y cuándo vence.

![Pedir la firma de un documento](captura:firma-electronica-nueva)

> [!importante] Repasa los correos antes de enviar. Si te equivocas en uno, el documento le llega a otra persona.

## Saber quién falta por firmar

1. Busca la solicitud en la lista. La columna de firmantes dice cuántos van.
2. Pulsa el asunto para ver persona por persona.

| Estado | Qué significa |
|---|---|
| {{esign.status_draft}} | No se ha enviado a nadie. Es lo normal en la firma manual |
| {{esign.status_sent}} | Los firmantes ya tienen el correo |
| {{esign.status_delivered}} | Lo han recibido, pero falta alguna firma |
| {{esign.status_completed}} | Han firmado todos |
| {{esign.status_declined}} | Alguien no ha querido firmar |
| {{esign.status_voided}} | La anulasteis vosotros |

![Las solicitudes de firma](captura:firma-electronica-lista)

Pulsa una de las cifras de arriba para quedarte solo con las solicitudes en ese estado, y {{esign.ver_todas}} para volver. Desde la solicitud abres también el documento que se firma.

## Apuntar una firma hecha en papel

**Solo en la firma manual.**

1. Guarda el documento firmado en [Documentos](app:/documents).
2. En [Firma electrónica](app:/esign), pulsa el asunto de la solicitud.
3. Busca a la persona y pulsa {{pagina_esign.marcar_firmado}}.
4. Repite con cada una cuando firme.

Con la última firma, la solicitud pasa a {{esign.status_completed}}.

> [!ojo] Marca una firma solo si has visto el documento firmado. Queda anotado que la has registrado tú, con la fecha y la hora.

## Anular una solicitud

Acme pide cambiar una cláusula, así que ese contrato ya no vale.

1. En la fila de la solicitud, pulsa {{pagina_esign.anular}} y confirma.
2. Sube la versión corregida del contrato.
3. Crea una solicitud nueva con ese documento.

Una solicitud anulada no se puede recuperar ni admite más firmas. Las completadas no se pueden anular.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{esign.sin_proveedor_configurado}} | Puedes usar la firma manual, o conectar un servicio en Ajustes |
| No te sale el botón para pedir una firma | Solo lo tiene dirección. Pásale el documento y los correos |
| El documento no está en la lista | Súbelo antes a [Documentos](app:/documents) |
| No deja enviar la solicitud | Falta el documento, el asunto o el correo de algún firmante |
| A un firmante no le llega nada | En la firma manual no se envían correos. Si usas un servicio, que mire en el correo no deseado |
| La fecha sale resaltada | El plazo ha vencido. Anúlala y crea otra |
