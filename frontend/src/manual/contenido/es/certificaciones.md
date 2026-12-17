---
titulo: Certificaciones y cumplimiento
resumen: Prepara una certificación como ISO 27001, reúne las pruebas y llega a la auditoría con todo en orden.
---
## Antes de empezar

- Ver: dirección, jefes de proyecto, jefes de equipo y RR. HH.
- Gestionar programas, pruebas y certificados: dirección y jefes de proyecto.
- Auditar y probar controles: dirección, jefes de proyecto y jefes de equipo.

Cuatro palabras que salen todo el rato:

| Palabra | Qué es |
|---|---|
| Programa | El trabajo completo para conseguir o mantener una certificación |
| Control | Una medida que la norma pide, por ejemplo revisar quién tiene acceso a qué |
| Evidencia | Lo que demuestra que la medida se cumple: un documento, un registro, una captura |
| Declaración de aplicabilidad | La lista de controles, con los que aplican y por qué se descartan los demás |

## Empezar una certificación

Ana prepara la ISO 27001 de la empresa.

1. Abre [Certificaciones](app:/certificaciones), pestaña {{cert.tab_programas}}.
2. Pulsa {{cert.desde_plantilla}}.
3. Elige la {{cert.plantilla}} y escribe la {{cert.empresa_en_documentos}}.
4. Pon la fecha de {{cert.fecha_inicio}}, el {{cert.responsable}} y el {{cert.patrocinador}}.
5. Pulsa {{cert.generar}}.

Se crean de una vez el programa, un proyecto con sus tareas repartidas, la lista de controles y los documentos de partida.

![Los programas de certificación](captura:certificaciones-programas)

> [!consejo] Elige el programa en el selector de arriba: las demás pestañas enseñarán solo lo suyo.

Pulsa el nombre de un programa para cambiar sus normas, su alcance o su responsable. Borrarlo quita también sus controles y evidencias; el proyecto se conserva.

## Decidir qué controles aplican

1. Abre la pestaña {{cert.tab_aplicabilidad}} y pulsa un control.
2. En {{cert.aplica}}, decide sí o no. Si no, escribe la {{cert.justificacion}}: la auditora la pedirá.
3. Elige el {{cert.responsable}} y el estado de {{cert.implantacion}}. Pulsa {{cert.guardar}}.
4. Cuando esté implantado, otra persona lo prueba en {{cert.pruebas}} y pulsa {{cert.registrar_prueba}}.

Quien implantó un control no puede probarlo. Si en una sede se hace de otra forma, usa {{cert.crear_fila_de_sede}}.

Con {{cert.vincular_tarea}} unes el control al trabajo que lo pondrá en marcha.

## Aportar una evidencia

1. Abre la pestaña {{cert.tab_evidencias}} y pulsa {{cert.evidencia_nueva}}.
2. Elige el {{cert.control}}, escribe el {{cert.titulo}} y di dónde está la prueba: busca el {{cert.documento_id}} por su título o pega el {{cert.enlace}}.
3. Pon cuándo {{cert.caduca}}. La aplicación avisa antes.
4. Pulsa {{cert.guardar}}.

En {{cert.tab_programas}}, {{cert.medir}} comprueba por sí sola los controles que la aplicación puede medir y aporta sus evidencias.

Pulsa una evidencia para leerla. Solo se corrigen las que has puesto a mano; las que mide la aplicación no se tocan.

## Pasar la auditoría

1. En {{cert.tab_externos}}, da de alta la empresa con {{cert.entidad_nueva}} y a la persona con {{cert.auditor_nuevo}}. Marca {{cert.nda}} y {{cert.independencia_declarada}}: sin las dos cosas no podrás darle acceso.
2. En {{cert.tab_auditorias}}, pulsa {{cert.auditoria_nueva}} y pon fechas, empresa y auditor.
3. Abre {{cert.plan_agenda_muestras}} y escribe el horario y lo que han pedido ver.
4. Dale acceso con {{cert.conceder_acceso}}: solo lectura, unos días y con registro de lo que consulta. Copia el enlace en ese momento; no se vuelve a enseñar.
5. En {{cert.tab_programas}}, {{cert.paquete}} descarga todo reunido y firmado.

### Responder a lo que encuentren

1. Apunta cada punto con {{cert.hallazgo_nuevo}}.
2. Pulsa {{cert.accion_nueva}}, explica la causa y el plan, y pon responsable y fecha.
3. Cuando esté, {{cert.marcar_hecha}}. Otra persona comprueba y pulsa {{cert.eficaz}} o {{cert.no_eficaz}}.
4. Pulsa {{cert.marcar_corregido}} y, con otra persona, {{cert.cerrar_hallazgo}}.

### Guardar el certificado

En {{cert.tab_certificados}}, pulsa {{cert.certificado_nuevo}}. Deja vacía la {{cert.proxima_auditoria}} y se calculará sola.

## Avisar de un incidente grave (NIS2)

Si la empresa está sujeta a NIS2, los plazos cuentan desde que se conoce el incidente: 24 horas, 72 horas y un mes.

1. En la pestaña {{cert.tab_nis2}}, pulsa {{cert.incidente_nuevo}}.
2. Escribe el número del {{cert.ticket}} del Service Desk, o el título y la fecha a mano.
3. Marca {{cert.significativo}} si lo es y pulsa {{cert.crear}}. Empiezan a correr los tres relojes.
4. Cuando avises a la autoridad, abre el incidente y apúntalo con {{cert.registrar_envio}}.

> [!ojo] La aplicación no envía nada a la autoridad: lleva la cuenta del plazo y guarda lo que comunicaste. El aviso lo haces tú por el canal oficial.

Mientras siga abierto, puedes editar el incidente. Cuidado con la hora en que lo conociste: de ella salen los tres plazos.

## Las demás pestañas

- {{cert.tab_panel}}: qué falta, qué vence y qué va tarde. Es la primera que hay que mirar cada semana.
- {{cert.tab_matriz}}: un mismo control sirve para varias normas. Aquí ves cuánto tienes hecho de cada una.
- {{cert.tab_proveedores}}: con {{cert.proveedor_nuevo}} valoras a quienes podrían pararte el negocio si fallan.
- {{cert.tab_catalogo}}: las normas y sus controles. La cambia dirección. {{cert.importar_texto}} exige tener la licencia de la norma.

Los avisos y plazos se ajustan en [Ajustes › Certificaciones](app:/settings/certificaciones).

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{cert.elige_programa}} | Elígelo en el selector de arriba |
| {{cert.justificacion_obligatoria}} | Escribe por qué ese control no os afecta |
| La evidencia no cuenta | Si es un documento, tiene que estar aprobado. Mira también si ha caducado |
| No puedes dar acceso a una auditora | Falta el acuerdo de confidencialidad, la declaración de independencia, o está fuera de sus fechas |
| No puedes dar por buena una acción | La hiciste tú: pídeselo a otra persona |
