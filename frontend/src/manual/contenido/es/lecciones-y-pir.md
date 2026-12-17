---
titulo: Lecciones y revisiones
resumen: Guarda lo que habéis aprendido y revisa si un cambio o un proyecto salió como se esperaba.
---
## Antes de empezar

- Una **lección** recoge algo que conviene repetir o evitar. La escribe cualquiera.
- Una **PIR** es la revisión que se hace cuando ya ha terminado un cambio o un proyecto: ¿funcionó? Te la asignan y te llega un aviso.

## Escribir una lección

En la tienda en línea de Acme Industries, los datos de los productos llegaron tarde y hubo que correr. Luis quiere que no vuelva a pasar.

1. Abre [Lecciones](app:/lessons) y pulsa {{lec.nueva}}.
2. Escribe el título: «Pedir los datos del cliente antes de empezar».
3. Elige el tipo: {{lec.tipo_evitar}} o {{lec.tipo_repetir}}.
4. Cuenta {{lec.que_paso}} y la {{lec.causa}}. Habla de hechos, no de culpables.
5. En {{lec.recomendacion}}, escribe qué hay que hacer la próxima vez.
6. Pulsa {{lec.enviar_revision}}. Si te falta algo, pulsa {{lec.guardar_borrador}}.

La lección recibe un código y queda {{lec.estado_en_revision}}. Cuando un responsable pulsa {{lec.validar}}, pasa a {{lec.estado_validada}} y se recomienda en otros trabajos parecidos.

![Las lecciones aprendidas](captura:lecciones-y-pir-lecciones)

> [!consejo] En {{lec.tab_pendientes}} están los proyectos, sprints e incidentes cerrados que aún no tienen lección. Pulsa {{lec.capturar}}: parte de los datos ya viene rellena.

## Aprovechar lo que ya se sabe

1. Antes de empezar un trabajo, busca en [Lecciones](app:/lessons) por tema.
2. Ábrela y lee la recomendación.
3. Di si te ha servido: {{lec.uso_util}}, {{lec.uso_aplicada}} o {{lec.uso_no_aplica}}. Puedes hacerlo en la propia lección o donde te la recomienden, y cambiar de opinión. Así se sabe cuáles ayudan de verdad.

En {{lec.tab_acciones}} está lo que hay que hacer para mejorar. Marca {{lec.solo_mias}} para ver tus tareas pendientes. Abre la lección y pulsa una acción para cambiar el responsable, la fecha o el resultado.

## Rellenar una PIR

Hace dos semanas se cambió la pasarela de pago de Acme. A Luis le toca revisar cómo fue.

1. Abre [Revisiones PIR](app:/pir). En {{pir.mis_pir}} están las que te esperan.
2. Ábrela y contesta los {{pir.criterios}} y las {{pir.preguntas}}.
3. Di si se cumplieron los objetivos y elige el {{pir.resultado}}.
4. Si es un cambio, indica si hubo que dar marcha atrás. Es obligatorio.
5. Escribe el {{pir.resumen}}: qué fue bien y qué no, en pocas líneas.
6. Si hay algo que arreglar, pulsa {{pir.anadir_accion}}, con un responsable y una fecha.
7. Pulsa {{pir.guardar}} y después {{pir.enviar}}.

La revisión pasa a {{pir.estado_enviado}} y quien la aprueba recibe un aviso.

![Tus revisiones](captura:lecciones-y-pir-revisiones)

También puedes apuntar indicadores de antes y después, enlazar los tickets que provocó o crear una lección desde la misma ficha.

## Aprobar una PIR

**Lo hacen dirección, jefes de proyecto y jefes de equipo.**

1. Abre la revisión desde {{pir.mis_pir}}.
2. Comprueba que las respuestas se apoyan en hechos.
3. Pulsa {{pir.aprobar}}. Si falta algo, pulsa {{pir.devolver}} y explica qué.
4. Cuando las acciones estén encarriladas, pulsa {{pir.cerrar}}.

> [!importante] Si hiciste o dirigiste el trabajo, tu empresa puede exigir que lo apruebe otra persona.

Los responsables tienen además la pestaña {{pir.informes}}: enseña cuántas revisiones se hacen a tiempo y cuántos cambios salen bien.

Para ver qué cambios ya cerrados siguen sin revisar, abre {{service_desk.tab_changes}} en [{{nav.service_desk}}](app:/service-desk) y pulsa la cifra {{pir.cab_con_pir_pendiente}}. La lista sale ya filtrada por fecha; desmarca la casilla de la fecha para ver también los anteriores.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No puedes enviar la PIR | Falta una respuesta obligatoria. Casi siempre es el resultado o la marcha atrás |
| Pone {{pir.estado_vencido}} | Ha pasado la fecha. Hazla cuanto antes: se puede enviar igual |
| Te la han devuelto | Lee el comentario, completa lo que pide y vuelve a enviarla |
| No puedes aprobarla | Participaste en el trabajo. Tiene que hacerlo otra persona |
| No encuentras una lección antigua | Cambia el filtro de estado a {{lec.estado_archivada}} |
