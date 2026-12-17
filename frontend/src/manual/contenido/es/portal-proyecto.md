---
titulo: Tu proyecto
resumen: Mira cómo va, prueba lo que entregamos, firma lo que necesita tu visto bueno y pide cambios.
---
## Antes de empezar

Todo el mundo puede mirar. Para firmar, pedir cambios o ver el presupuesto hace falta un permiso, que te da tu persona de contacto. Los tuyos están en [{{portal:profile_title}}](portal:profile), en {{portal:portal_perfil.mi_acceso}}.

## Saber cómo va

1. Abre [{{portal:pv.nav_proyecto}}](portal:proyecto). Verás qué está {{portal:pv.roadmap_entregado}}, qué está {{portal:pv.roadmap_en_curso}} y qué viene como {{portal:pv.roadmap_proximo}}.
2. Si una entrega tiene {{portal:pv.ver_demo}}, púlsalo para verla funcionando.
3. Más abajo están los {{portal:pv.riesgos}}, contados sin tecnicismos.
4. Si puedes ver el presupuesto, compara las {{portal:pv.horas_consumidas}} con las previstas y mira la {{portal:pv.prevision_al_cierre}}.

![Cómo va el proyecto](captura:portal-proyecto-en-vivo)

Las fechas de cada hito y de cada entrega están en [{{portal:nav_roadmap}}](portal:roadmap).

Pulsa un hito o una entrega para leer en qué consiste y cuáles son sus fechas.

## Probar una entrega

Antes de dar algo por terminado, te pedimos que lo pruebes. Ejemplo: Pedro García, de Acme Industries, comprueba el portal de ventas.

1. Abre [{{portal:nav_uat}}](portal:uat) y pulsa la prueba pendiente.
2. Pulsa {{portal:portaladvanced.abrir_entorno}}. Es una copia para probar: no afecta a tu trabajo real.
3. Sigue cada uno de los {{portal:portaladvanced.casos_de_prueba}} y marca {{portal:pas_tc_passed}} o {{portal:pas_tc_failed}}.
4. Si algo falla, pulsa {{portal:portaladvanced.reportar_incidencia}} y cuenta qué has hecho y qué esperabas ver.
5. Escribe lo que quieras añadir en {{portal:portaladvanced.notas_para_el_equipo}}.
6. Pulsa {{portal:pas_approve}}. Si has marcado algún fallo, el botón pasa a ser {{portal:pas_approve_with_notes}}. Si no se puede aceptar así, pulsa {{portal:aus.rechazar}}.

> [!importante] Las marcas se guardan al enviar el resultado. Si sales a medias, tendrás que volver a ponerlas.

Los fallos que hayas contado se quedan en la prueba, con su estado: así sabes cuáles están ya arreglados.

## Firmar una aprobación

Los presupuestos, los cambios, los hitos, las actas y la puesta en marcha se firman en un solo sitio.

1. Abre [{{portal:pv.nav_aprobaciones}}](portal:aprobaciones). En {{portal:pv.pendientes}} está lo que espera respuesta, con su fecha límite.
2. Pulsa {{portal:pv.aprobar}}.
3. Escribe tu nombre y tu cargo, y marca la casilla con la que aceptas firmar por tu empresa.
4. Pulsa {{portal:pv.aprobar_y_firmar}}.

Para decir que no, pulsa {{portal:pv.rechazar}} y explica el motivo: el equipo lo lee para corregirlo. Todo lo decidido queda en {{portal:pv.historial}}, con quién lo firmó y cuándo.

![Aprobaciones pendientes](captura:portal-proyecto-aprobaciones)

Antes de firmar, pulsa la petición para leerla entera. En las que ya están decididas verás quién firmó.

## Pedir algo nuevo

1. Abre [{{portal:nav_requests}}](portal:requests) y pulsa {{portal:dem_nueva}}.
2. Elige el {{portal:dem_tipo}} y el {{portal:dem_proyecto}}.
3. Escribe el {{portal:dem_titulo}} y completa los campos obligatorios.
4. Pulsa {{portal:dem_enviar}}. Si te falta algún dato, {{portal:dem_guardar_borrador}} y sigue otro día.

Al abrir la solicitud ves por qué fase va. Puedes comentar y adjuntar documentos en cualquier momento.

| Qué ves | Qué hacer |
|---|---|
| {{portal:dem_estado_pending_info}} | Pulsa {{portal:dem_aportar_informacion}}, completa lo que falta y pulsa {{portal:dem_reenviar}} |
| Un paso {{portal:dem_paso_pendiente_tuyo}} | Decide tú: aprueba, pide cambios o rechaza con su motivo |
| Ya no la necesitas | Pulsa {{portal:dem_retirar}} |

Si ves la pestaña {{portal:dem_tab_clasicas}}, ahí están las peticiones de siempre. Cuando les pongamos precio y plazo, pulsa {{portal:portaladvanced.aprobar_presupuesto}} o {{portal:aus.rechazar}}.

## Votar lo que más necesitáis

En [{{portal:pv.nav_votaciones}}](portal:votaciones) están las peticiones de tu empresa. Pulsa el botón de voto en las que más te importen: nos ayuda a ordenar el trabajo. Cada persona tiene un voto por petición; si vuelves a pulsar, se quita.

## Reunirte con el equipo

1. Abre [{{portal:ps.ag.nav}}](portal:reuniones) y la pestaña {{portal:ps.ag.pestana_reservar}}.
2. Elige {{portal:ps.ag.con_quien}}, {{portal:ps.ag.cuando}} y escribe el {{portal:ps.ag.motivo}}.
3. Pulsa {{portal:ps.ag.reservar}}. Queda {{portal:ps.ag.reserva_solicitada}} hasta que el equipo la acepte.

En {{portal:ps.ag.pestana_pasadas}} tienes lo que se decidió en cada reunión y sus tareas.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No puedes firmar una aprobación | Te falta el permiso: pídelo a tu persona de contacto |
| {{portal:pas_fr_empty_cannot}} | Que la haga alguien de tu empresa que sí lo tenga |
| {{portal:ps.ag.sin_huecos}} | Elige a otra persona o escribe por [{{portal:nav_messages}}](portal:messages) |
| No sale el presupuesto | Es normal si no tienes permiso para verlo |
