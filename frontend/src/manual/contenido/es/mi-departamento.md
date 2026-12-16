---
titulo: Mi departamento
resumen: Sigue lo que se hace para tu departamento, firma lo que te toca y pide lo que necesites.
---
## Antes de empezar

Es para quien recibe servicio dentro de la empresa: Ventas, Finanzas, Operaciones. Aquí ves tu departamento como lo vería un cliente.

Entra toda la plantilla, pero no hay que apuntarse a nada: tu unidad sale de tu ficha de personal. Los externos no tienen esta pantalla.

## Ver cómo va todo

1. Abre [{{nav.mi_departamento}}](app:/mi-departamento). Si perteneces a varias unidades, elige una en {{internos.col_unidad}}.
2. En {{internos.tab_resumen}} mira cuatro números: {{internos.hitos_pendientes}}, {{internos.uat_pendientes}}, {{internos.tickets_abiertos}} y {{internos.sla_en_plazo}}.
3. Para el detalle, abre {{internos.tab_proyectos}} o {{internos.tab_tickets}}. Pulsa cualquier fila para ver su ficha.

![Resumen del departamento](captura:mi-departamento-resumen)

## Firmar una entrega

Cuando un proyecto llega a un punto importante, tu departamento dice si está conforme. El botón {{internos.firmar}} solo le sale a quien puede hacerlo, normalmente el responsable.

1. Abre {{internos.tab_hitos}} y pulsa {{internos.firmar}} en la entrega.
2. Escribe una nota si quieres dejar algo dicho.
3. Pulsa {{internos.aprobar}} o {{internos.rechazar}}.

La entrega deja de estar pendiente y el equipo lo ve.

## Firmar una prueba

La firman el responsable de la unidad o su usuario clave, que es la persona que os representa.

1. Abre {{internos.tab_uat}} y pulsa la prueba.
2. Lee los {{internos.ficha_casos}}: qué {{internos.ficha_pasos}} hay que dar y cuál es el {{internos.ficha_esperado}}.
3. Haz la prueba de verdad y pulsa {{internos.firmar}}.
4. Escribe la nota y elige {{internos.uat_superada}} o {{internos.uat_fallida}}.

> [!importante] Si algo falla, cuenta en la nota qué has hecho y qué ha pasado. Con un «no funciona» el equipo tendrá que volver a preguntarte.

## Pedir un proyecto o un servicio

Ejemplo: Ventas necesita un informe nuevo.

1. Abre {{internos.tab_peticiones}} y pulsa {{internos.pedir}}.
2. En {{internos.col_tipo}}, elige {{internos.pedir_proyecto}} si hay que construir algo. Si es una cosa habitual, elige {{internos.pedir_servicio}} o pulsa {{internos.abrir_catalogo}}.
3. Escribe el {{internos.titulo}} y la {{internos.descripcion}}: qué problema quieres resolver y a quién ayuda.
4. Si lo sabes, pon el {{internos.presupuesto_estimado}} y las fechas.
5. Pulsa {{internos.enviar}}.

La petición queda en la lista y ahí mismo ves por dónde va.

## Consultar el coste

La pestaña {{internos.tab_coste}} solo la ven el responsable de la unidad y quien lleva sus finanzas. Elige el {{internos.anio}} y compara el {{internos.coste_total}} con el presupuesto. En {{internos.tab_cargos}} está lo que se ha repartido cada mes a tu unidad.

Si un cargo no te cuadra, habla con quien lleva los [clientes internos](manual:clientes-internos).

## Decir qué te parece el servicio

1. En {{internos.tab_resumen}}, baja hasta {{internos.tu_opinion}} y pulsa {{internos.valorar}}.
2. Elige el {{internos.tipo_encuesta}}, pon la {{internos.puntuacion}} y escribe un {{internos.comentario}}.
3. Pulsa {{internos.enviar}}.

Puedes responder una vez al mes. Se ven los resultados y los comentarios, pero no tu nombre.

## Ver si lo entregado sirve

{{internos.tab_adopcion}} reúne la formación prevista para tu gente y los {{internos.beneficios}}: lo que se prometió al empezar y lo que se ha conseguido de verdad.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{internos.portal_sin_unidad}} | Pide a RR. HH. que revise el departamento de tu ficha |
| No tienes el botón {{internos.firmar}} | Las entregas las firma el responsable de tu unidad; las pruebas, también el usuario clave |
| {{internos.sin_proyectos}} | Ahora mismo no hay nada en marcha para vosotros |
| No ves {{internos.tab_coste}} | Es solo para el responsable y para quien lleva las finanzas |
