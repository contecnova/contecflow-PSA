---
titulo: Documentos, wiki y búsqueda
resumen: Guarda y encuentra ficheros con sus versiones, consulta la wiki de tu empresa y busca en toda la plataforma.
---
## Antes de empezar

- **[Documentos](app:/documents)** guarda ficheros: contratos, manuales, actas.
- **[Wiki](app:/wiki)** guarda páginas escritas: guías, normas, cómo se hace algo.

En los dos sitios ves solo aquello a lo que tienes acceso.

## Guardar un documento

Ana quiere guardar el manual de uso del portal de Acme Industries.

1. Abre [Documentos](app:/documents) y elige la carpeta en {{documentos.pestana_explorador}}.
2. Pulsa {{documentos.subir}} y después {{documentos.elegir_fichero}}.
3. Escribe un {{documentos.titulo}} claro: «Manual del portal de Acme».
4. Elige el {{documentos.tipo}}. Si pide más datos, rellénalos.
5. Elige la {{documentos.clasificacion}} si el documento es delicado.
6. Pulsa {{documentos.subir}}.

Sale {{documentos.subido}} y el documento aparece en la carpeta, en su primera versión.

![Subir un documento](captura:documentos-y-wiki-subir)

## Encontrar un documento

1. Escribe una palabra en el buscador de la pantalla. Busca en el título, en las etiquetas y dentro del texto.
2. Si salen muchos, filtra por {{documentos.tipo}}, {{documentos.clasificacion}} o {{documentos.estado}}.
3. Pulsa el documento para verlo sin descargarlo.

Con la estrella lo guardas en {{documentos.pestana_favoritos}}. Para preguntar con tus palabras, abre {{documentos.pestana_preguntar}}: la respuesta dice de qué documento sale.

## Subir una versión nueva

No subas otra copia: añade una versión. Así todos ven la buena y las anteriores se conservan.

1. Abre el documento. Si vas a tardar, pulsa {{documentos.reservar}} para que nadie más lo cambie.
2. Ve a {{documentos.pestana_versiones}} y pulsa {{documentos.elegir_fichero}}.
3. Escribe qué cambia en {{documentos.nota_del_cambio}} y pulsa {{documentos.subir}}.
4. Si lo habías reservado, pulsa {{documentos.liberar}}.

La nueva queda como {{documentos.estado_vigente}}. Si ese tipo de documento se aprueba, nace en {{documentos.estado_borrador}} hasta que la acepte otra persona: nadie aprueba la suya.

## Relacionar y borrar

- En {{documentos.pestana_enlaces}}, pulsa {{documentos.nuevo_enlace}} y busca el proyecto o el cliente. El documento saldrá también en su ficha.
- {{documentos.a_la_papelera}} lo quita de la vista. Puedes recuperarlo desde {{documentos.papelera}}.

## Leer y escribir en la wiki

1. Abre la [Wiki](app:/wiki) y elige un espacio.
2. Pulsa una página del árbol, o busca una palabra.
3. {{wiki.historial}} enseña quién la cambió y cuándo.

![La wiki](captura:documentos-y-wiki-wiki)

**Escriben dirección y jefes de proyecto.** Ana crea la guía de arranque de proyectos:

1. Elige el espacio y pulsa {{wiki.nueva_pagina}}.
2. Elige una plantilla, o {{wiki.continuar_sin_plantilla}}
3. Escribe el {{wiki.page_title}} y el contenido. Cada párrafo, lista o título es un bloque; {{wiki.anadir_bloque}} pone otro.
4. En {{wiki.visibility}}, deja {{wiki.vis_solo_equipo}} si es interna.
5. Pulsa {{wiki.crear_pagina}}.

> [!ojo] {{wiki.vis_portal_cliente}} la enseña a los clientes y {{wiki.vis_public}} a cualquiera. Compruébalo antes de guardar.

Si una versión anterior era mejor, abre {{wiki.historial}} y pulsa {{wiki.restaurar}}. No se pierde la actual.

Antes de recuperar una versión, léela con {{wiki.leer_version}}. Al final de cada página puedes escribir una duda y pulsar {{wiki.comentar}}. El nombre de un espacio se cambia con {{wiki.editar_espacio}}; para eliminarlo tiene que estar vacío.

## Buscar en toda la plataforma

Abre la [Búsqueda](app:/search) y escribe dos letras o más. Salen proyectos, tareas, clientes y tickets, y desde tres letras también documentos. Con los botones de arriba te quedas con un solo tipo.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{documentos.sin_carpetas}} | No tienes acceso a ninguna. Pídeselo a dirección |
| No te deja subir a una carpeta | Solo puedes leerla. Elige otra o pide permiso para escribir |
| «El antivirus ha bloqueado el archivo» | El fichero lleva algo dañino y no se ha guardado. No lo reenvíes: avisa a soporte |
| «El antivirus no está disponible ahora» | No se ha guardado. Prueba en unos minutos; si sigue, avisa a soporte |
| El documento está reservado | Lo está cambiando otra persona. Espera o pídele que lo libere |
| Lo descargado lleva tu nombre | Es confidencial: se marca a propósito. No lo reenvíes |
| {{documentos.ia_no_permitida_titulo}} | Es demasiado delicado para la IA. Léelo tú |
| No ves botones para escribir en la wiki | Pide el cambio a tu jefe de proyecto |
