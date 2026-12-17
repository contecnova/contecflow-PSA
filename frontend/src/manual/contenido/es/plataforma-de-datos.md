---
titulo: Plataforma y gobierno de datos
resumen: Trae datos de otras herramientas, controla quién los consulta y atiende las peticiones de protección de datos.
---
## Antes de empezar

Estas dos pantallas son solo para quien administra la empresa.

- [Plataforma de datos](app:/data-platform): de dónde vienen los datos.
- [Gobierno del dato](app:/data-governance): quién los usa y cómo se protegen.

## Conectar una herramienta

Tenéis las oportunidades en otro programa y queréis verlas en los informes.

1. Abre [Plataforma de datos](app:/data-platform) y busca la herramienta en {{etl.titulo}}.
2. Pulsa {{etl.configurar}}.
3. En {{etl.entidad}} elige los datos que necesitas y rellena los campos. Las contraseñas y claves se guardan cifradas y no se vuelven a enseñar.
4. Pulsa {{common.save}} y después {{etl.probar}}. La respuesta te dice si conecta y cuántos registros traería.
5. Pulsa {{etl.activar}} y después {{etl.sincronizar}}.

En la tarjeta aparecen {{etl.ultimo_sync}} y {{etl.registros}}. Con {{etl.ver_registro}} ves cada carga y sus fallos.

![Los conectores de datos](captura:plataforma-de-datos-conectores)

### Si tu herramienta no está en la lista

Pulsa {{etl.nueva_fuente}}. Necesitas que el otro programa ofrezca sus datos por internet y que su responsable técnico te dé la dirección y la clave. La fuente nueva nace apagada: actívala cuando la prueba salga bien.

## Guardar una foto de los datos

Sirve para saber qué ha cambiado entre dos cargas.

1. En {{dataplatform.linaje}} elige el {{dataplatform.dataset}}.
2. Pulsa {{dataplatform.crear_version}}.
3. Tras otra carga, guarda una segunda versión y pulsa {{dataplatform.diff_ultimos_2}}.

Te dice cuántas filas se han añadido y cuántas se han quitado.

En la lista de versiones, pulsa una fecha para ver cómo estaban los datos ese día.

## Ver el uso de Microsoft 365

En {{bio365.titulo}} están {{bio365.tab_informes}} y {{bio365.tab_adopcion}}: cuánta gente usa cada programa y cuántas licencias hay de cada producto. Pulsa {{bio365.sincronizar}} para ponerlo al día. La conexión se configura en [Ajustes](app:/settings/m365-informes).

{{dataplatform.activar_streaming}} enseña los datos en directo mientras tengas la pantalla abierta.

## Saber quién ha consultado qué

1. Abre [Gobierno del dato](app:/data-governance).
2. En {{datagovernance.auditoria_de_accesos}} mira los últimos accesos. Elige a una persona para ver solo los suyos.

Para un registro más completo, con nombres, fechas y filtros, usa la [auditoría de la empresa](app:/settings/grc).

## Marcar un dato como sensible

1. En {{datagovernance.clasificacion_de_campos}} escribe el {{datagovernance.dataset_id}} y el campo, por ejemplo el correo de las personas.
2. Elige el {{datagovernance.nivel_de_sensibilidad}}.
3. Pulsa {{datagovernance.clasificar}}.

Aparece en la lista con su nivel. En {{datagovernance.linaje_de_datos}} puedes apuntar de qué tabla sale otra: ayuda a saber qué se estropea si cambias la primera.

El nivel se puede cambiar en la misma lista. Las vistas guardadas se abren y se renombran con {{datagovernance.renombrar}}. Un marcador lo ven los demás si enciendes {{datagovernance.compartir_con_todos}}.

## Atender una petición de protección de datos

Una persona escribe pidiendo que le deis sus datos, o que los borréis. La ley da 30 días.

1. En {{bigdpr.titulo}}, pestaña {{bigdpr.tab_solicitudes}}, elige la {{bigdpr.persona_interesada}} o escribe su correo si no tiene cuenta.
2. Elige qué pide y pulsa {{bigdpr.nueva_solicitud}}. Queda apuntada con su fecha límite.
3. Si pide una copia, pulsa {{bigdpr.exportar}} y envíasela por un medio seguro.
4. Si pide el borrado, pulsa {{bigdpr.borrar_pii}} y confirma.
5. Pulsa {{bigdpr.resolver}}.

> [!ojo] El borrado de datos personales no se puede deshacer. Antes, comprueba que quien lo pide es quien dice ser y que no hay una obligación legal de conservarlos.

En {{bigdpr.tab_consentimiento}} se apunta lo que cada persona acepta y lo que retira. {{bigdpr.tab_mascaras}} oculta un campo a quien no debe verlo entero. {{bigdpr.tab_estadisticas}} cuenta las solicitudes pendientes y las que están fuera de plazo.

Al resolverla, escribe {{bigdpr.como_se_resolvio}}: es la prueba de que respondiste.

## Vigilar que todo sigue en orden

1. En {{datagovernance.resumen_de_gobernanza}} pulsa {{datagovernance.ejecutar_checks}}.
2. Lee los {{datagovernance.kpi_hallazgos}}.

Los límites de esas comprobaciones están en {{bigovernance.titulo}}, pestaña {{bigovernance.reglas}}: cuántas horas pueden llevar los datos sin actualizarse y cuántos informes pueden fallar antes de avisar.

En {{datagovernance.compartir_y_colaborar}} se guardan vistas del panel con nombre, comentarios para el equipo y marcadores.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{etl.falta_paquete}} | Falta un componente en el servidor. Pásale el texto a quien mantiene la instalación |
| La prueba del conector falla | Lee el motivo. Casi siempre es una clave caducada o una dirección mal escrita |
| {{dataplatform.sin_conectores}} | Conecta una herramienta antes de guardar versiones |
| {{bio365.sin_datos}} | Pulsa {{bio365.sincronizar}} |
| {{datagovernance.error_guardar}} | Comprueba que los campos no están vacíos y repite |
