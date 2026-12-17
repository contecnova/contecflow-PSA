---
titulo: Organizar auditorías
resumen: Crea una auditoría, revisa lo que encuentra quien la hace, corrige los fallos y ciérrala. Y planifica las que se repiten.
---
## Antes de empezar

| Quieres | Quién puede |
|---|---|
| Ver y hacer las auditorías que te tocan | Todo el personal interno |
| Crear, planificar, revisar y cerrar | Dirección, jefes de proyecto y jefes de equipo |
| Diseñar formularios | Dirección y jefes de proyecto |
| Dar de alta sitios, niveles y reglas | Dirección |

Si te ha tocado hacer una, ve directamente a [Hacer una auditoría en el sitio](manual:auditar-en-campo).

> [!importante] Nadie revisa lo suyo. Quien hace la auditoría no la cierra, quien arregla un fallo no lo da por cerrado y quien ejecuta una acción no comprueba si funcionó.

## Crear una auditoría

Ana quiere revisar el orden del almacén y se lo encarga a Diego.

1. Abre [Auditorías](app:/auditorias) y pulsa {{aud.nueva}}.
2. Elige el {{aud.tipo}}. El {{aud.plantilla}} sale solo; cámbialo si tienes otro mejor.
3. Escribe el {{aud.titulo_col}}: «Orden del almacén, diciembre».
4. Elige el {{aud.ambito}} (el sitio), el {{aud.auditor}} (Diego) y el {{aud.auditado}} (quien responde del sitio).
5. Pon la {{aud.fecha_prevista}} y pulsa {{aud.crear}}.

La auditoría aparece con su código y Diego la ve en {{aud.bandeja}}.

![La lista de auditorías](captura:auditorias-lista)

Si cambia la fecha, el sitio o la persona, ábrela y pulsa {{common.edit}}. Se puede hasta que empieza a hacerse.

## Revisarla y cerrarla

**Lo hace Ana**, cuando Diego la ha enviado.

1. Abre la auditoría y lee las respuestas, las fotos y la nota.
2. Pulsa {{aud.revisar}}. Cada respuesta que falla propone un hallazgo.
3. Deja marcados los que procedan, ajusta su {{aud.clasificacion}} y pulsa {{aud.revisar}}.
4. Si has visto algo que el formulario no preguntaba, pulsa {{aud.hallazgo_nuevo}}.
5. Pulsa {{aud.cerrar}}, elige la {{aud.conclusion}} y escribe el {{aud.resultado}}.

Queda {{aud.estado_cerrada}}. Con {{aud.informe_pdf}} te llevas el informe. Con una no conformidad mayor abierta no se puede cerrar como {{aud.conclusion_favorable}}.

## Corregir lo que se ha encontrado

1. Abre la pestaña {{aud.hallazgos_y_acciones}}.
2. En el hallazgo, pulsa {{aud.accion_nueva}}.
3. Busca la causa: en {{aud.metodo}} elige, por ejemplo, los cinco porqués.
4. Escribe el {{aud.plan}}, elige el {{aud.responsable}} y la {{aud.fecha_limite}}, y pulsa {{aud.crear}}. A esa persona le llega como tarea.
5. Cuando lo haya hecho, pulsa {{aud.marcar_hecha}}.
6. Otra persona comprueba si sirvió y pulsa {{aud.verificar_eficaz}} o {{aud.verificar_no_eficaz}}.
7. Pulsa {{aud.marcar_corregido}} y, con otra persona, {{aud.cerrar_hallazgo}}.

Con {{aud.destino}} el hallazgo puede pasar al registro de riesgos de un proyecto o guardarse como idea de mejora.

Pulsa un hallazgo o una acción para ver todo su recorrido y corregirlo. Un hallazgo cerrado y una acción verificada ya no se editan: forman parte del registro.

## Programar las que se repiten

1. Abre {{aud.planificacion}} › {{aud.pl_planes}} y pulsa {{aud.pl_nuevo_plan}}.
2. Escribe el nombre y elige el {{aud.tipo}}, los {{aud.pl_ambitos}} y los {{aud.pl_auditores}}.
3. Elige la {{aud.pl_frecuencia}} y pulsa {{aud.pl_ver_fechas}} para comprobarla.
4. Pulsa {{aud.pl_guardar}}. {{aud.pl_generar}} crea las primeras sin esperar a mañana.

En {{aud.pl_calendario}} las ves por mes o por semana y las cambias de día con {{aud.pl_reprogramar}}. {{aud.pl_cumplimiento}} dice cuántas se hicieron a tiempo. Para juntar los planes de un año, crea antes un programa en {{aud.pl_programas}}: mientras esté en borrador no genera nada.

## Diseñar un formulario

1. En [Formularios de auditoría](app:/auditorias/formularios), pulsa {{frm.nueva}}, ponle clave y nombre, y créalo. Lo más rápido es abrir uno que se parezca y pulsar {{frm.duplicar}}.
2. Abre el borrador. Pulsa {{frm.anadir_seccion}} y {{frm.anadir_pregunta}}.
3. En cada pregunta decide si es {{frm.obligatoria}}, si es {{frm.critica}} (si falla, el resultado es rojo aunque la nota sea alta) y qué {{frm.evidencia}} pides.
4. Mira cómo queda en {{frm.vista_previa}} y pulsa {{frm.guardar}}.
5. Pulsa {{frm.publicar}}. Desde ahí esa versión ya no cambia: para corregirla, abre una {{frm.version_nueva}}.

{{frm.desde_norma}} crea una pregunta por cada control de una norma. En {{frm.bancos}} guardas preguntas para reutilizarlas.

## Preparar los sitios y las reglas

**Lo hace dirección**, una vez.

- {{aud.amb_titulo}}: pulsa {{aud.amb_nuevo}} para cada sede, planta o línea. Después, {{aud.amb_imprimir_qr}} y pega la etiqueta en el sitio: quien audite demostrará que estuvo allí.
- {{aud.lpa}}: las auditorías cortas por niveles de mando. Cada nivel dice quién audita, cada cuánto y a quién se avisa si no se hace.
- {{aud.escalado}}: con {{aud.esc_nueva_regla}} decides a quién avisar y tras cuántas horas. En {{aud.reglas_empresa}} se fijan los días que hay que esperar para comprobar una acción y si la firma es obligatoria.

## Auditar a proveedores y clientes

En {{aud.ext_pestana}}, {{aud.ext_asignar}} envía un formulario a varias empresas a la vez; lo contestan en su portal y tú lo revisas como los demás. Si algo no cuadra, {{aud.in_situ}} crea la visita. Dirección puede dar acceso a una auditora de fuera con {{aud.ext_conceder}}: el enlace caduca y se corta con {{aud.ext_revocar}}.

## Ver cómo vamos

La pestaña {{aud.panel}} reúne la nota media, las vencidas, los hallazgos abiertos y los fallos que se repiten. Empieza por {{aud.nc_repetidas}}: si algo vuelve a salir, la causa no se arregló.

Los recuentos se pulsan y abren la lista de lo que cuentan.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No aparece {{aud.cerrar}} | La hiciste tú, o falta revisarla antes |
| {{aud.falta_firma_auditado}} | Pide a esa persona que firme en la ficha |
| No puedes comprobar una acción | Mira la fecha que aparece junto a ella: hay que dejar pasar unos días |
| {{frm.guarda_antes}} | Pulsa {{frm.guardar}} y vuelve a publicar |
| El plan no genera auditorías | Comprueba que está activo y que su programa ya no es un borrador |
