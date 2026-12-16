---
titulo: Hacer una auditoría en el sitio
resumen: Con el móvil y aunque no haya cobertura, lee el QR, contesta, haz fotos, firma y envía.
---
## Antes de empezar

- La auditoría tiene que estar a tu nombre. Las tuyas están en [Auditorías](app:/auditorias), pestaña {{aud.bandeja}}.
- Si donde vas no hay cobertura, descárgala antes de salir.
- Instala la aplicación en el móvil: en la pestaña {{aud.sc_titulo}}, pulsa {{aud.sc_instalar}}. En iPhone o iPad: Compartir › Añadir a pantalla de inicio.

## Llevártela descargada

Diego tiene que revisar un almacén sin cobertura.

1. Con conexión, abre [Auditorías](app:/auditorias) en el móvil, pestaña {{aud.sc_titulo}}.
2. En {{aud.sc_para_llevar}}, pulsa {{aud.sc_descargar}} en la que vas a hacer.

Pasa a {{aud.sc_en_este_dispositivo}}, con la fecha en que {{aud.sc_caduca}}. Hazla antes: la copia se borra ese día.

![Las auditorías para llevar en el móvil](captura:auditar-en-campo-sin-conexion)

## Hacerla

1. Abre la auditoría con {{aud.sc_abrir}}.
2. Pulsa {{aud.empezar}}. Desde ahora está a tu cargo.
3. Si el sitio tiene etiqueta, pulsa {{aud.qr_leer}} y apunta la cámara. Tiene que salir {{aud.qr_coincide}}.
4. Contesta. Con {{aud.sc_una_por_pantalla}} vas de una en una con {{aud.sc_siguiente}}; con {{aud.sc_todas}} las ves seguidas.
5. Si una pregunta pide prueba, pulsa {{aud.hacer_foto}}.
6. Mira arriba cuántas has contestado y cuántas quedan {{frm.errores}}.
7. Pulsa {{aud.firma_auditor}}, firma con el dedo y pulsa {{aud.firmar}}.
8. Pulsa {{aud.enviar}}.

Con conexión, sale {{aud.sc_enviada}}. Sin ella, se guarda en el móvil y se envía al volver la red.

> [!importante] No fotografíes caras ni pantallas con datos de personas. Si no puedes evitarlo, elige {{aud.anotar_difuminar}} y pasa el dedo por encima antes de pulsar {{aud.anotar_usar}}.

### Empezar desde la etiqueta

También puedes leer el QR del sitio con la cámara del móvil. Se abre {{aud.qr_por_hacer}}: elige la tuya y pulsa {{aud.qr_abrir}}.

### Contestar bien

- Si una respuesta falla, cuenta qué has visto en {{frm.comentario}}: quien la revise no estaba allí.
- Usa {{frm.resp_na}} solo si la pregunta no tiene sentido en ese sitio. No es lo mismo que «no lo he mirado».
- Pueden aparecer preguntas nuevas según lo que contestas. Es normal.

## Comprobar que ha llegado

1. Cuando vuelvas a tener red, abre la pestaña {{aud.sc_titulo}}.
2. Pulsa {{aud.sc_sincronizar}}.
3. Mira la columna {{aud.sc_pendientes}}. Si está a cero, ha llegado todo.

> [!ojo] No pulses {{aud.sc_quitar}} mientras quede algo por subir: se perdería. Cerrar la sesión sin haber sincronizado también puede borrarlo, según lo que haya decidido tu empresa.

## Cambiar algo después de enviarla

1. Abre la auditoría con conexión y cambia la respuesta.
2. Pulsa {{aud.guardar_con_motivo}} y escribe el {{aud.motivo}}.

El cambio queda marcado, con tu nombre y el motivo, a la vista de quien la revisa.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{aud.sc_no_descargada}} | Descárgala con conexión. Sin red no se puede |
| {{aud.sc_no_disponible}} | Sal del modo privado del navegador o usa otro |
| {{aud.qr_no_coincide}} | Estás en otro sitio, o han cambiado la etiqueta. Compruébalo antes de seguir |
| {{aud.qr_desconocido}} | La etiqueta ya no vale: avisa a quien lleva las auditorías |
| {{aud.qr_sin_camara}} | Da permiso a la cámara en los ajustes del navegador |
| {{aud.sc_falta_firma}} | Pulsa {{aud.firma_auditor}} y vuelve a enviar |
| Faltan respuestas o pruebas al enviar | Vuelve a las preguntas marcadas y complétalas |
| {{aud.sc_conflicto}} | Alguien la cambió mientras no tenías red. En {{aud.sc_por_resolver_aqui}}, pulsa {{aud.sc_guardar_como_copia}} y avisa a tu responsable: él decide si se aplica |
