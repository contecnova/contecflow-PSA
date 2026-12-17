---
titulo: Ausencias y horas extra
resumen: Pide vacaciones y permisos, mira tu saldo, declara horas extra y decide sobre las de tu equipo.
---
## Antes de empezar

Los tipos de ausencia, los días que te tocan y quién los aprueba los decide tu empresa. La pantalla te enseña todo eso antes de que envíes nada.

## Pedir vacaciones

Luis quiere una semana libre.

1. Abre [Ausencias](app:/absences). Arriba están tus saldos.
2. Pulsa {{aus.pedir_ausencia}} y elige el {{aus.tipo}}.
3. Pon el primer día en {{aus.desde}} y el último en {{aus.hasta}}. Si un día es solo media jornada, marca la casilla correspondiente.
4. Lee {{aus.vista_previa}}: cuántos días cuenta, cuántos te quedarán, si hay plaza y quién tiene que aprobarlo.
5. Pulsa {{aus.pedir}}.

La ausencia sale en {{aus.tab_mias}} como {{aus.estado_pending}}. Te llegará un aviso cuando la decidan.

![La petición de Luis, con lo que pasará](captura:ausencias-y-horas-extra-pedir)

## Pedir unas horas

Para ir al médico no hace falta gastar el día entero.

1. Pulsa {{aus.pedir_ausencia}} y elige el tipo.
2. En {{aus.pedir_por}}, elige {{aus.modo_horas}}. Solo sale si ese tipo lo permite.
3. Pon la {{aus.hora_inicio}} y la {{aus.hora_fin}}, y pulsa {{aus.pedir}}. Las horas que caen fuera de tu horario no cuentan.

## Entregar un justificante

Algunas ausencias piden un documento.

1. Pulsa las fechas de la ausencia para abrirla.
2. En {{aus.documentos}}, elige el {{aus.tipo_de_documento}}.
3. Pulsa {{aus.adjuntar}} y elige el fichero.

Los documentos de salud solo los abre quien tiene permiso, y queda registrado quién los ha visto.

## Cambiar o anular una ausencia

Mientras está pendiente, pulsa {{aus.editar}} para cambiarla. Para anularla, pulsa {{aus.cancelar}} y confirma. También sirve si ya estaba aprobada, siempre que no haya empezado. Tus días vuelven al saldo.

## Pedir horas extra

Puedes pedirlas antes de hacerlas o declararlas después.

1. Abre [Horas extra](app:/overtime).
2. Elige la {{hext.fecha}} y el {{hext.tipo}}.
3. Escribe desde y hasta qué hora, o solo cuántas {{hext.horas}}.
4. En {{hext.compensacion}}, elige cómo quieres cobrarlas entre lo que ofrece tu empresa.
5. Explica el {{hext.motivo}}.
6. Revisa la {{hext.vista_previa}} y pulsa {{hext.enviar_peticion}}.

La petición aparece debajo, en {{hext.mis_peticiones}}. Mientras esté pendiente puedes editarla o cancelarla.

![El formulario de horas extra](captura:ausencias-y-horas-extra-horas)

Pulsa una petición para ver por dónde va y quién la ha decidido.

## Decidir sobre tu equipo

**Lo hace Ana, como responsable.**

1. En Ausencias, abre {{aus.tab_aprobar}}. En Horas extra, {{hext.tab_aprobar}}.
2. Comprueba los datos. En una ausencia se ve quién más falta esos días y si se quedaría corto el equipo.
3. En las horas extra, ajusta las {{hext.horas_autorizadas}} si no autorizas todas.
4. Pulsa {{aus.aprobar}}, o escribe una nota y pulsa {{aus.rechazar}}. La persona recibe la decisión.

Para ver el mes completo, abre {{aus.tab_equipo}}. Solo lo ven los responsables y RRHH. Las ausencias privadas salen sin su motivo.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{aus.saldo_en_negativo}} | Pides más días de los que te quedan. Acorta las fechas o habla con RRHH |
| El botón dice {{aus.pedir_en_espera}} | Ese día ya no hay plaza. Si lo pulsas, entras en la cola y te toca cuando alguien anule |
| El botón de pedir no se enciende | Falta un dato obligatorio o una norma lo impide: lee la columna de la derecha |
| {{hext.desactivadas}} | Tu empresa no las usa. Las activa administración o RRHH |
| {{hext.no_puedes_revisar}} | Tiene que decidir otra persona |
