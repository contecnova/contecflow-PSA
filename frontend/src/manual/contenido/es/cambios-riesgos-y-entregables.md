---
titulo: Cambios, riesgos y entregables
resumen: Apunta lo que puede salir mal, tramita los cambios que pide el cliente, entrega el trabajo y reparte responsabilidades.
---
## Antes de empezar

**Lo hacen dirección y jefes de proyecto.** El resto del equipo solo consulta la [Matriz RACI](app:/raci). En todas las pantallas, lo primero es elegir el proyecto.

## Apuntar un riesgo

Un riesgo es algo que todavía no ha pasado. Ana teme que Acme Industries tarde en dar los datos de sus productos.

1. Abre [Riesgos](app:/risks), elige el proyecto y pulsa {{risks.new_risk}}.
2. Escribe el título: «Acme entrega tarde los datos».
3. Elige la probabilidad y el impacto. De los dos sale el nivel.
4. Pon un {{risks.form.owner}}: alguien que lo vigile.
5. En {{risks.form.mitigation_plan}}, escribe qué vais a hacer para evitarlo.
6. Pulsa {{risks.form.create}}.

![El registro de riesgos](captura:cambios-riesgos-y-entregables-riesgos)

El riesgo sale en {{risks.tabs.register}} con su nivel. {{risks.tabs.matrix}} los coloca por gravedad: empieza por los de arriba a la derecha. Cuando ya no pueda ocurrir, edítalo y pásalo a {{risks.options.status_closed}}.

Pulsa un riesgo para leerlo entero y editarlo. Las cifras y las casillas de la matriz filtran la lista; para volver a verlos todos, pulsa {{risks_page.quitar_filtro}}.

## Tramitar un cambio

Acme pide que la tienda admita pagos a plazos. No estaba en el contrato, así que hay que decidirlo.

1. Abre [Control de cambios](app:/changes), elige el proyecto y pulsa {{changes.nueva_cr}}.
2. Escribe qué se pide y por qué.
3. Pon lo que cuesta, los días que añade y qué cambia del alcance.
4. Pulsa {{changes.create_cr}}. Queda en {{changes.status_draft}}.
5. Repásalo y pulsa {{changes.send}}.

**Ahora decide otra persona**, porque nadie aprueba lo que ha pedido:

1. En {{changes.tab_pending}}, pulsa {{changes.review}}.
2. Lee el coste y los días.
3. Pulsa {{changes.approve}}. Para decir que no, escribe antes el motivo y pulsa {{changes.reject}}.

Cuando el cambio esté hecho, pulsa {{changes.implement}}.

Si en tu empresa los cambios se votan, hazlo en {{changes.tab_cab}}. Votar no decide por sí solo: alguien cierra la votación.

Antes de votar, pulsa el cambio: su ficha enseña el coste, el plan de pruebas y cómo se deshace si sale mal.

Los cambios aprobados se pueden poner en una ventana de mantenimiento, que es el rato reservado para hacerlos: pulsa {{changes.programar}} y elige la ventana. Las ventanas las crea dirección con {{changes.nueva_ventana}}. Si una ya tiene cambios, se edita pero no se borra.

## Entregar algo al cliente

Un entregable es algo que habéis prometido, como un manual o una versión.

1. Abre [Entregables](app:/deliverables), elige el proyecto y pulsa {{deliverables.new_deliverable}}.
2. Escribe el nombre, la {{deliverables.fecha_planificada}} y el {{deliverables.responsable}}.
3. En {{deliverables.criterios_de_aceptacion}}, deja claro cuándo se dará por bueno.
4. Pulsa {{deliverables.crear_entregable}}.
5. Cuando lo entreguéis, cambia su estado a {{deliverables.estado_delivered}}.

Después, otra persona pulsa {{deliverables.aceptar}}, o {{deliverables.rechazar}} con el motivo. Quien lo entrega no puede aceptarlo.

![Los entregables del proyecto](captura:cambios-riesgos-y-entregables-entregables)

En {{deliverables.tab_vista_global}} están los de todos los proyectos. Mira ahí lo que va con retraso.

Pulsa el nombre de un entregable para abrirlo. Si pegas su dirección en {{deliverables.documento_url}}, cualquiera del proyecto lo lee con {{deliverables.abrir_documento}}.

## Repartir responsabilidades

La matriz RACI dice quién hace qué en cada parte del proyecto:

| Letra | Quién es |
|---|---|
| R, {{raci_ui.rol_r}} | Hace el trabajo |
| A, {{raci_ui.rol_a}} | Da el visto bueno y responde de ello |
| C, {{raci_ui.rol_c}} | Da su opinión antes |
| I, {{raci_ui.rol_i}} | Se entera del resultado |

1. Abre la [Matriz RACI](app:/raci), elige el proyecto y pulsa {{raci.anadir_entrada}}.
2. Escribe el {{raci.nombre_del_elemento}}: «Manual de usuario».
3. Elige la {{raci_ui.persona}} y su {{raci_ui.rol_raci}}, y guarda.
4. Repite con las demás personas, con el mismo nombre de elemento.

> [!consejo] Pon una sola A en cada fila. La pantalla deja poner más, pero si responden dos, no responde nadie.

Si alguien pasa a tener otra letra, pulsa la letra y elige la nueva: no hace falta quitarlo.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No puedes crear nada | Elige antes un proyecto |
| No puedes aprobar un cambio | Lo pediste tú. Tiene que decidir otra persona |
| {{deliverables.sod_lo_entregaste_tu}} | Pide a otro jefe de proyecto que lo acepte |
| No puedes borrar un cambio | Ya está aprobado o hecho: se queda como constancia |
| Un riesgo cerrado ha desaparecido | En la vista de todos los proyectos no salen. Elige el suyo |
| Una persona sale en dos filas de la matriz | El nombre del elemento no es idéntico. Quita una y repítela |
