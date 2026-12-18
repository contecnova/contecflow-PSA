---
titulo: Chat interno
resumen: Habla con una persona, un grupo o un canal, comparte ficheros, enlaza el trabajo y empieza una llamada.
---
## Antes de empezar

El chat es para hablar con compañeros. Tienes dos maneras de abrirlo: el icono de chat de la barra de arriba, para algo rápido, y la pantalla de [Chat](app:/chat), con todo. Los mensajes son los mismos en las dos.

Solo leen una conversación quienes están en ella.

## Escribir a una persona

Luis quiere preguntar a Ana por la entrega de Acme Industries.

1. Abre [Chat](app:/chat) y pulsa {{chat.nueva_conversacion}}.
2. Elige {{chat.tab_direct}} y busca a Ana por su nombre.
3. Márcala y pulsa {{chat.create}}.
4. Escribe el mensaje abajo y pulsa {{chat.send}}.

La conversación queda en la columna de la izquierda. Si ya habíais hablado, ábrela directamente ahí.

![Las conversaciones de Luis](captura:chat-conversaciones)

## Hablar con varios

Elige según para qué sea:

| Tipo | Para qué |
|---|---|
| {{chat.tab_group}} | Unas pocas personas y un tema. Tú eliges quién entra |
| {{chat.tab_channel}} | Todo un equipo, de forma permanente |

1. Pulsa {{chat.nueva_conversacion}} y elige {{chat.tab_group}} o {{chat.tab_channel}}.
2. En un grupo, busca a las personas y márcalas. En un canal, ponle {{chat.name}} y elige el {{chat.team}} y el {{chat.type}}.
3. Pulsa {{chat.create}}.

![Empezar una conversación](captura:chat-nueva)

Para salir de un grupo, abre {{chat.mas_acciones}} y pulsa {{chat.leave_group}}. Con {{chat.mute}} te quedas, pero sin avisos.

El nombre, el tema y la descripción de un canal se cambian con {{chat.editar_canal}}.

## Avisar a alguien y mandar un fichero

- Escribe **@** y el nombre. A esa persona le llega un aviso aunque tenga el chat cerrado.
- Pulsa {{chat.attach_file}}, o arrastra el fichero a la conversación.
- Para contestar a un mensaje concreto sin llenar la conversación, usa {{chat.reply_in_thread}}.

## No perder lo importante

Pasa el ratón por un mensaje y abre sus acciones:

- {{chat.pin}} lo deja a la vista de todos en la información de la conversación.
- {{chat.save}} lo guarda solo para ti.
- {{chat.link_task}}, {{chat.link_ticket}}, {{chat.link_deliverable}} y {{chat.link_risk}} lo unen al trabajo del que habla.
- {{chat.edit}} y {{chat.delete}} corrigen los tuyos.

Para encontrar algo antiguo, pulsa {{chat.search_messages}} y escribe dos letras o más.

Pulsa un mensaje fijado o guardado para ir a él dentro de la conversación. Cuando ya no haga falta, usa {{chat.desfijar}} o {{chat.quitar_guardado}}.

## Empezar una llamada

1. Abre la conversación.
2. Pulsa {{chat.llamada_de_voz}} o {{chat.video_call}}. La llamada se abre en otra ventana.

A los demás les llega un aviso a la campana, y en la conversación aparece {{chat.card_call_started}}. Para entrar, pulsan el aviso o {{chat.card_call_join}}. Al colgar, el mensaje pasa a {{chat.card_call_ended}}.

> [!consejo] Quien tiene la conversación silenciada no recibe el aviso, pero puede entrar desde el mensaje.

Los botones de dentro están en [Reuniones y calendario](manual:reuniones-y-calendario).

## Elegir cuándo te avisa

Abre el chat con el icono de la barra de arriba y entra en sus preferencias. Puedes recibir todos los avisos, solo las menciones o ninguno, y pedir que no te moleste por la noche. El sonido se quita ahí mismo.

## Cambiar un equipo y no perder lo que escribes

Para cambiar un equipo:

1. En [Chat](app:/chat), busca el equipo en {{chat.nav_teams}}, en la lista de conversaciones.
2. Pulsa el lápiz que hay junto a su nombre ({{chat.editar_equipo}}).
3. Cambia el {{chat.equipo_nombre}} o la {{chat.equipo_descripcion}}. Con {{chat.equipo_privado}}, solo lo ven sus miembros.
4. Pulsa {{common.save}}.

Lo que escribes y no envías se guarda solo en cuanto haces una pausa. Cada conversación tiene su propio borrador: si cambias de conversación o cierras la ventana, al volver lo encuentras donde lo dejaste. Cuando envías el mensaje, el borrador desaparece. Si sale {{chat.borrador_no_guardado}}, copia el texto antes de salir.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No se abre la ventana de la llamada | El navegador la ha bloqueado. Permite las ventanas emergentes y pulsa otra vez |
| {{chat.file_blocked_av}} | El antivirus ha parado el fichero. No insistas: avisa a soporte |
| {{chat.file_blocked_dlp}} | Lleva datos que tu empresa no deja compartir por aquí |
| No se envía el mensaje | Comprueba la conexión. Lo que has escrito sigue ahí: pulsa {{chat.send}} otra vez |
| No encuentras a alguien | Puede estar dado de baja o ser de un cliente. Con los clientes se habla desde el portal |
