---
titulo: Cambios, problemas y conocimiento
resumen: Planifica los cambios con su visto bueno, busca la causa de lo que se repite y deja escrito cómo se arregla.
---
## Antes de empezar

Todo está en pestañas de [{{nav.service_desk}}](app:/service-desk). Toda la empresa puede consultarlo, pero no todos hacen lo mismo:

| Quieres | Pestaña | Quién puede |
|---|---|---|
| Cambiar algo en un sistema | {{service_desk.tab_changes}} | Lo registra y lo mueve dirección; vota el comité de cambios |
| Avisar de una avería grave | {{service_desk.tab_mi}} | Dirección, jefes de proyecto, jefes de equipo y RR. HH. |
| Buscar la causa de un fallo que se repite | {{service_desk.tab_problems}} | Dirección |
| Explicar cómo se resuelve algo | {{service_desk.tab_kb}} | Cualquiera de la empresa escribe; publica quien revisa |

## Registrar un cambio

Ejemplo: actualizar el servidor de Acme Industries un sábado.

1. En {{service_desk.tab_changes}}, pulsa {{changemanagement.nuevo_change_request_2}}.
2. Escribe el título y elige el {{changemanagement.tipo_de_cambio}} y el {{changemanagement.riesgo}}. Si es estándar, elige también su modelo del catálogo.
3. Pon el {{changemanagement.inicio_planificado}}, el {{changemanagement.fin_planificado}} y cuánto tiempo estará parado el servicio.
4. Rellena el {{changemanagement.plan_de_implementacion}}, el {{changemanagement.plan_de_pruebas}} y el {{changemanagement.plan_de_rollback}}: cómo vuelves atrás si sale mal.
5. Marca los {{sd_cfg.chg_affected_cis}} y pulsa {{changemanagement.crear_change_request}}.

![Solicitudes de cambio](captura:cambios-problemas-y-conocimiento-cambios)

Antes de poner la fecha, mira el {{sd_cfg.chg_calendar}} y las {{sd_cfg.chg_blackouts}}: mientras dura una congelación solo se programan cambios de emergencia.

## Llevarlo hasta el final

1. En la lista, pulsa {{changemanagement.act_enviar_revision}} y, después, {{changemanagement.act_enviar_cab}}.
2. Cada miembro del comité abre el cambio y, en {{sd_cfg.chg_cab}}, pulsa {{sd_cfg.chg_vote_yes}} o {{sd_cfg.chg_vote_no}}. Para votar en contra hay que escribir el motivo.
3. Una vez aprobado, pulsa {{changemanagement.act_programar}}.
4. El día del cambio, pulsa {{changemanagement.act_iniciar}} y, al acabar, {{changemanagement.act_implementado}}.
5. Comprueba que todo funciona y pulsa {{changemanagement.act_cerrar_exito}} o {{changemanagement.act_cerrar_fallo}}.

Si al final no se hace, dirección abre el cambio y pulsa {{soporte88.cancelar_cambio}}. No se borra: queda escrito que se canceló.

## Declarar un incidente mayor

Es para cuando se ha caído algo importante y hay que movilizar a gente ya.

1. En {{service_desk.tab_mi}}, pulsa {{service_desk.mi_declare_btn}}.
2. Escribe el {{service_desk.mi_title_lbl}}, la {{service_desk.mi_severity_lbl}} y la {{service_desk.mi_impact_lbl}}: a quién afecta y qué no puede hacer.
3. Guárdalo. Se avisa a quien está de guardia y queda en marcha, con la persona que lo dirige.

### Seguirlo hasta que se arregla

Pulsa el incidente para ver su impacto, quién lo lleva y sus tickets. Dirección lo corrige y, al acabar, pulsa {{soporte88.mi_resolver}} y explica qué pasó. Si el fallo vuelve, {{soporte88.mi_reabrir}}.

## Investigar un problema

Un incidente es un fallo; un problema es la causa de varios. Si tres clientes se quejan de lo mismo, abre uno.

1. En {{service_desk.tab_problems}}, pulsa {{itsmknowledge.nuevo_problema}}, describe qué se repite y pulsa {{itsmknowledge.crear_problema}}.
2. Pulsa {{sd_mercado.gestionar}} y, en {{sd_mercado.prob_incidentes}}, enlaza los tickets afectados.
3. Pulsa {{itsmknowledge.rca}} y sigue el asistente, que te va preguntando hasta dar con el origen.
4. Si conoces la causa, pero todavía no tienes el arreglo, escribe la solución temporal y pulsa {{itsmknowledge.promover_ke}}.

El problema pasa a {{service_desk.tab_kedb}}: quien atienda otro ticket igual sabrá cómo salir del paso. Sin solución temporal no se puede pasar. Si después corriges el problema, se corrige también ahí.

Toda la empresa ve los problemas, tengan o no responsable. No escribas contraseñas ni datos privados.

Si enlazaste un ticket que no tenía que ver, pulsa {{soporte88.desvincular}}. El ticket sigue donde estaba.

## Escribir un artículo

1. En {{service_desk.tab_kb}}, pulsa {{itsmknowledge.nuevo_articulo}}.
2. Escribe un título con las palabras que usaría quien lo busca, y el contenido, paso a paso.
3. Marca {{itsmknowledge.visible_en_el_portal_cliente}} si también les sirve a los clientes, y pulsa {{itsmknowledge.crear_articulo}}.
4. Pulsa {{sd_cfg.kb_submit}}. Quien revisa recibe un aviso y pulsa {{sd_cfg.kb_publish}} o {{sd_cfg.kb_return}}, explicando qué hay que cambiar.

![Base de conocimiento](captura:cambios-problemas-y-conocimiento-articulos)

Los artículos públicos se sugieren a los clientes cuando van a abrir un ticket. Cada vez que uno les resuelve la duda, el artículo suma un ticket evitado.

### Saber qué falta por escribir

En {{itsmknowledge.vista_calidad}} están las {{itsmknowledge.sin_respuesta}}: lo que alguien buscó y no encontró. Pulsa {{itsmknowledge.responder}} si sabes contestarlas, o {{itsmknowledge.descartar}}.

### Volver a una versión anterior

Abre el artículo y pulsa {{soporte88.versiones}}. Lee la que buscas y pulsa {{soporte88.recuperar}}. La de ahora no se pierde: queda en la lista.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No ves el botón para crear un cambio o un problema | Solo dirección los registra: pásale los datos |
| {{changemanagement.sin_modelos_estandar}} | Tendrá que pasar por el comité, como cualquier otro cambio |
| No puedes votar un cambio | No estás en el comité de ese cambio, o ya has votado |
| No ves el botón para publicar un artículo | Lo publica quien revisa y, si la empresa exige revisión, nunca quien lo escribió |
| Tu artículo ha vuelto a borrador | Lee la nota de la revisión, corrígelo y envíalo otra vez |
