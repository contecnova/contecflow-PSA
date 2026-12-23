---
titulo: Documents, wiki and search
resumen: Store and find files with their versions, consult your company's wiki and search the whole platform.
---
## Before you start

- **[Documents](app:/documents)** stores files: contracts, manuals, minutes.
- **[Wiki](app:/wiki)** stores written pages: guides, rules, how to do something.

In both places you only see what you have access to.

## Storing a document

Ana wants to store the user manual for the Acme Industries portal.

1. Open [Documents](app:/documents) and choose the folder in {{documentos.pestana_explorador}}.
2. Press {{documentos.subir}} and then {{documentos.elegir_fichero}}.
3. Enter a clear {{documentos.titulo}}: “Acme portal manual”.
4. Choose the {{documentos.tipo}}. If it asks for more details, fill them in.
5. Choose the {{documentos.clasificacion}} if the document is sensitive.
6. Press {{documentos.subir}}.

{{documentos.subido}} appears and the document shows up in the folder, in its first version.

![Uploading a document](captura:documentos-y-wiki-subir)

## Finding a document

1. Type a word in the search box on the screen. It searches the title, the tags and the text inside.
2. If many come up, filter by {{documentos.tipo}}, {{documentos.clasificacion}} or {{documentos.estado}}.
3. Press the document to view it without downloading it.

With the star you save it in {{documentos.pestana_favoritos}}. To ask in your own words, open {{documentos.pestana_preguntar}}: the answer says which document it comes from.

## Uploading a new version

Do not upload another copy: add a version. That way everyone sees the right one and the earlier ones are kept.

1. Open the document. If you are going to take a while, press {{documentos.reservar}} so nobody else changes it.
2. Go to {{documentos.pestana_versiones}} and press {{documentos.elegir_fichero}}.
3. Write what changes in {{documentos.nota_del_cambio}} and press {{documentos.subir}}.
4. If you had checked it out, press {{documentos.liberar}}.

The new one becomes {{documentos.estado_vigente}}. If that type of document is approved, it starts as {{documentos.estado_borrador}} until someone else accepts it: nobody approves their own.

## Linking and deleting

- In {{documentos.pestana_enlaces}}, press {{documentos.nuevo_enlace}} and look for the project or the client. The document will also appear on its page.
- {{documentos.a_la_papelera}} removes it from view. You can recover it from {{documentos.papelera}}.

## Reading and writing in the wiki

1. Open the [Wiki](app:/wiki) and choose a space.
2. Press a page in the tree, or search for a word.
3. {{wiki.historial}} shows who changed it and when.

![The wiki](captura:documentos-y-wiki-wiki)

**Management and project managers write.** Ana creates the project start-up guide:

1. Choose the space and press {{wiki.nueva_pagina}}.
2. Choose a template, or {{wiki.continuar_sin_plantilla}}
3. Enter the {{wiki.page_title}} and the content. Each paragraph, list or heading is a block; {{wiki.anadir_bloque}} adds another.
4. In {{wiki.visibility}}, leave {{wiki.vis_solo_equipo}} if it is internal.
5. Press {{wiki.crear_pagina}}.

> [!ojo] {{wiki.vis_portal_cliente}} shows it to clients and {{wiki.vis_public}} to anyone. Check before saving.

If an earlier version was better, open {{wiki.historial}} and press {{wiki.restaurar}}. The current one is not lost.

Before restoring a version, read it with {{wiki.leer_version}}. On each page you can write a question and press {{wiki.comentar}}. The name of a space is changed with {{wiki.editar_espacio}}; to delete it, it has to be empty.

## Searching the whole platform

Open [Search](app:/search) and type two letters or more. Projects, tasks, clients and tickets come up, and from three letters also documents. With the buttons at the top you keep just one type.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{documentos.sin_carpetas}} | You do not have access to any. Ask management |
| It will not let you upload to a folder | You can only read it. Choose another or ask for write permission |
| “The antivirus blocked the file” | The file contains something harmful and has not been saved. Do not forward it: tell support |
| “The antivirus is not available right now” | It has not been saved. Try again in a few minutes; if it persists, tell support |
| The document is checked out | Someone else is changing it. Wait or ask them to check it in |
| The downloaded file carries your name | It is confidential: it is marked on purpose. Do not forward it |
| {{documentos.ia_no_permitida_titulo}} | It is too sensitive for the AI. Read it yourself |
| You do not see buttons to write in the wiki | Ask your project manager for the change |
