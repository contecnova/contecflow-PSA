---
titulo: Internal chat
resumen: Talk to a person, a group or a channel, share files, link the work and start a call.
---
## Before you start

Chat is for talking to colleagues. There are two ways to open it: the chat icon in the top bar, for something quick, and the [Chat](app:/chat) screen, with everything. The messages are the same in both.

Only the people in a conversation can read it.

## Writing to one person

Luis wants to ask Ana about the Acme Industries delivery.

1. Open [Chat](app:/chat) and press {{chat.nueva_conversacion}}.
2. Choose {{chat.tab_direct}} and look for Ana by name.
3. Tick her and press {{chat.create}}.
4. Type the message at the bottom and press {{chat.send}}.

The conversation stays in the left-hand column. If you have already talked, open it directly there.

![Luis's conversations](captura:chat-conversaciones)

## Talking to several people

Choose according to what it is for:

| Type | What it is for |
|---|---|
| {{chat.tab_group}} | A few people and one topic. You choose who joins |
| {{chat.tab_channel}} | A whole team, permanently |

1. Press {{chat.nueva_conversacion}} and choose {{chat.tab_group}} or {{chat.tab_channel}}.
2. In a group, look for the people and tick them. In a channel, give it a {{chat.name}} and choose the {{chat.team}} and the {{chat.type}}.
3. Press {{chat.create}}.

![Starting a conversation](captura:chat-nueva)

To leave a group, open {{chat.mas_acciones}} and press {{chat.leave_group}}. With {{chat.mute}} you stay, but with no notices.

The name, topic and description of a channel are changed with {{chat.editar_canal}}.

## Notifying someone and sending a file

- Type **@** and the name. That person gets a notice even if their chat is closed.
- Press {{chat.attach_file}}, or drag the file into the conversation.
- To reply to one particular message without filling up the conversation, use {{chat.reply_in_thread}}.

## Keeping what matters

Move the mouse over a message and open its actions:

- {{chat.pin}} keeps it visible to everyone in the conversation information.
- {{chat.save}} keeps it for you only.
- {{chat.link_task}}, {{chat.link_ticket}}, {{chat.link_deliverable}} and {{chat.link_risk}} tie it to the work it talks about.
- {{chat.edit}} and {{chat.delete}} correct your own.

To find something old, press {{chat.search_messages}} and type two letters or more.

Press a pinned or saved message to go to it inside the conversation. When it is no longer needed, use {{chat.desfijar}} or {{chat.quitar_guardado}}.

## Starting a call

1. Open the conversation.
2. Press {{chat.llamada_de_voz}} or {{chat.video_call}}. The call opens in another window.

The others get a notice on the bell, and {{chat.card_call_started}} appears in the conversation. To join, they press the notice or {{chat.card_call_join}}. When you hang up, the message changes to {{chat.card_call_ended}}.

> [!consejo] Anyone who has muted the conversation does not get the notice, but can join from the message.

The buttons inside the call are covered in [Meetings and calendar](manual:reuniones-y-calendario).

## Choosing when it notifies you

Open chat with the icon in the top bar and go into its preferences. You can receive all notices, only mentions or none, and ask not to be disturbed at night. The sound is switched off right there.

## Changing a team and not losing what you type

To change a team:

1. In [Chat](app:/chat), find the team under {{chat.nav_teams}}, in the conversation list.
2. Click the pencil next to its name ({{chat.editar_equipo}}).
3. Change the {{chat.equipo_nombre}} or the {{chat.equipo_descripcion}}. With {{chat.equipo_privado}}, only its members see it.
4. Click {{common.save}}.

What you type and do not send is saved automatically as soon as you pause. Each conversation has its own draft: if you switch conversation or close the window, you find it where you left it when you come back. When you send the message, the draft disappears. If you see {{chat.borrador_no_guardado}}, copy the text before leaving.

## If something goes wrong

| What you see | What to do |
|---|---|
| The call window does not open | The browser has blocked it. Allow pop-ups and press again |
| {{chat.file_blocked_av}} | The antivirus has stopped the file. Do not insist: tell support |
| {{chat.file_blocked_dlp}} | It contains data your company does not allow to be shared here |
| The message is not sent | Check your connection. What you typed is still there: press {{chat.send}} again |
| You cannot find someone | They may have left or belong to a client. Clients are talked to from the portal |
