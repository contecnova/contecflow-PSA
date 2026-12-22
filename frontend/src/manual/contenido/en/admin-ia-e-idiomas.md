---
titulo: Artificial intelligence and languages
resumen: Choose which artificial intelligence the company uses, for what and how far, and set up languages, translation, assignment and meetings.
---
## Before you start

Management does this. Automatic assignment, HR too.

The application ships with no artificial intelligence of its own and doesn't force you to use one: you choose. It can be an internet service, paid by use and needing a key, or one installed on your own servers, from which no data leaves. With none, everything else works the same.

> [!importante] What is sent to an external service leaves the company. Check the data processing agreement with whoever handles data protection before turning it on.

## {{ajustes.s_ai_hub}}: registering the first one

1. Open [{{ajustes.s_ai_hub}}](app:/settings/ai-hub) and press {{ai.add_provider}}.
2. Choose the {{ai.provider}}. The screen tells you where to get the key.
3. Paste the {{aihub.api_key}}. Those installed on your servers ask for the address.
4. Press {{aihub.discover_models}} and choose one in {{ai.default_model}}.
5. Press {{aihub.test_without_saving}}. If it responds, tick {{ai.set_global_default}} and save.

It appears under {{ai.providers}} and the assistants start working. The key is never shown again.

![The artificial intelligence providers](captura:admin-ia-e-idiomas-proveedores)

### Using a different one for each thing

In {{aihub.tab_routing}}, choose provider and model for each function: a cheap one to classify tickets, a better one to write. What you leave as default uses the main one. If the chosen one fails, the next is tried.

### Keeping an eye on spending

Under {{ai.usage}} you see calls and cost. At the top you read what has been spent today and the cap. When it is reached, artificial intelligence stops until the next day and everything else carries on. The cap is set in [{{ajustes.s_runtime_flags}}](app:/settings/runtime-flags), in the AI group.

### Saying what must not leave

In {{aihub.tab_governance}}, press {{aihub.nueva_politica}}. Choose the personal data to detect, how it is hidden and which words are forbidden. A policy can be edited or deactivated, but not deleted.

## {{ajustes.s_ai_governance}}: what is switched on

Example: you don't want it to analyse contracts.

1. Open [{{ajustes.s_ai_governance}}](app:/settings/ai-governance), {{governance.tab_modules}} tab.
2. Turn off {{governance.contract_intelligence_label}}.

It stops working immediately for everyone. Under {{governance.tab_usage}} and {{governance.tab_audit}} you see what is used and who asked for it.

### Changing how the assistant answers

1. In {{governance.tab_instrucciones}}, press {{governance.instrucciones_nueva}}.
2. Write the tone and the rules it has to follow. Do not remove the parts in braces: that is where the data goes.
3. Press {{governance.guardar_como_version}}.

If you are not happy with it, press {{governance.instrucciones_usar}} on an earlier one. In {{governance.tab_paquetes}} you record the controls the company takes on; marking them does not change any setting.

## {{ajustes.s_idiomas}}

People work in Spanish, English or Chinese; the client portal has more languages. In [{{ajustes.s_idiomas}}](app:/settings/idiomas):

- {{settingsadvanced.tab_operador}}: yours, in this browser. It doesn't change anyone else's.
- {{settingsadvanced.tab_backoffice}}: changes a word throughout the application. If in your company projects are called "jobs", choose the language, find the text, type it and press {{settingsadvanced.guardar_traduccion}}.
- {{settingsadvanced.tab_portal}}: the same with what clients read.

### Which languages the portal offers

At the top of {{settingsadvanced.tab_portal}}, in {{idiomas_del_portal.titulo}}:

1. Leave ticked only your clients' languages; for example, Spanish and French.
2. In {{idiomas_del_portal.por_defecto}}, choose one of them.
3. Press {{idiomas_del_portal.guardar}}.

Clients only see those languages when they choose theirs. Whoever has not chosen, or had one you have removed, sees the default one, and so do their notices and e-mails. If you tick their language again, they get it back. At least one must remain. The languages of the company's people do not change.

## {{ajustes.s_traduccion}}: talking to a client in another language

The client writes in French, Luis reads in Spanish and replies in Spanish.

1. Open [{{ajustes.s_traduccion}}](app:/settings/traduccion). Under {{traduccion_admin.ajustes_titulo}}, choose who translates and on which channels. Save.
2. Under {{traduccion_admin.glosario_titulo}}, press {{traduccion_admin.nuevo_termino}} for what must not be translated, such as your product names.
3. Under {{traduccion_admin.probar_titulo}}, type a sentence and press {{traduccion_admin.probar}}.

If you see {{traduccion_admin.prueba_ok}}, the following messages are already translated.

## {{ajustes.s_ia_asignacion}}: who handles each ticket

1. Open [{{ajustes.s_ia_asignacion}}](app:/settings/ia-asignacion).
2. Under {{semanticengine.modo_del_motor}}, leave {{semanticengine.modo_hybrid}}. If you don't want artificial intelligence, {{semanticengine.modo_rules_only}}.
3. Save and leave it proposing for a few weeks.
4. If it gets it right, turn on {{semanticengine.auto_tickets}} with a high minimum confidence.

While it is off, it proposes someone and a person confirms. When on, it assigns without asking. The vector and model options are for whoever runs the systems: the built-in ones work fine.

## {{ajustes.s_reuniones}}

1. Open [{{ajustes.s_reuniones}}](app:/settings/reuniones).
2. Under {{reuniones.config.consentimiento}}, leave {{reuniones.config.aviso_obligatorio}} on and decide whether everyone's yes is needed.
3. Under {{reuniones.config.retencion}}, set how many days the audio and the transcript are kept. The fewer, the better.
4. Press {{common.save}}.

It applies to new meetings; the summary and the tasks are kept. Further down, Teams, Zoom and Google Meet are connected with the details given to you by whoever administers them. The {{reuniones.config.bot}} and external transcription require you to note the contract with that provider first.

If someone asks for their data, under {{reuniones.rgpd.titulo}} you download what they said or delete it. Deleting can't be undone.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{aihub.test_config_ko}} | Check the key, the account balance and the model |
| The assistants say there is no provider | Register one and set it as the default |
| It worked yesterday and not today | Check whether the spending cap has been reached or the module is switched off |
| A word is always translated badly | Add it to the {{traduccion_admin.glosario_titulo}} |
| {{reuniones.config.bot_sin_contrato}} | Type the contract reference and save |
