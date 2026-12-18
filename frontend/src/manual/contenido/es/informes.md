---
titulo: Sacar informes y exportar datos
resumen: Haz un gráfico, guárdalo, recíbelo por correo, monta un informe con cifras oficiales o descarga los datos en Excel.
---
## Antes de empezar

Hay tres pantallas. Elige según lo que necesites:

| Necesitas | Pantalla | Quién la ve |
|---|---|---|
| Un gráfico rápido, guardarlo o recibirlo por correo | [Informes](app:/reports) | Todo el personal interno |
| Un informe de varios bloques con las cifras oficiales de la empresa | [Constructor de informes](app:/informes) | Todo el personal interno; crearlos y cambiarlos, dirección y jefes de proyecto |
| Los datos en una hoja de cálculo | [Exportación de datos](app:/exports) | Dirección, jefes de proyecto y RR. HH. |

Para preguntar con tus palabras, ve a [Preguntar a los datos](manual:preguntar-y-metricas).

## Hacer un gráfico y guardarlo

Ana quiere ver las horas de cada mes en un proyecto.

1. Abre [Informes](app:/reports). La pestaña {{reportes_ui.modo_explorador}} ya está elegida.
2. En {{reports.metrica}} elige la de horas por mes.
3. Elige el {{reportes_ui.proyecto}}. Si quieres acotar más, elige también {{reportes_ui.persona_icono}} o {{reportes_ui.departamento}}.
4. Elige el periodo. Con {{periodo.custom}} pones tú las fechas y pulsas {{periodo.aplicar}}.
5. Pulsa el icono del tipo de gráfico que prefieras. El cambio se ve al momento.
6. Escribe un nombre en {{reports.report_name}} y pulsa {{reportes_ui.guardar}}.

El informe queda en la pestaña {{reportes_ui.modo_guardados}} con el periodo y los filtros que tenía. Para cambiarlo, pulsa {{reportes_ui.editar}}: se abre como lo dejaste, y al guardar se actualiza. Los guardados son tuyos: no los ven los demás. Para llevarte el gráfico, pulsa «PNG»; para los datos, «CSV».

![Un informe de horas, con su métrica y sus filtros](captura:informes-explorador)

> [!consejo] Si no sabes por dónde empezar, la pestaña {{reportes_ui.modo_plantillas}} trae gráficos ya preparados: busca el tuyo y púlsalo.

## Recibir un informe por correo

Lo pueden hacer dirección, jefes de proyecto, jefes de equipo y RR. HH.

1. Abre la pestaña {{reportes_ui.modo_programados}} y pulsa {{reportes_ui.nuevo_informe}}.
2. Escribe el {{reportes_ui.nombre_req}} y elige la {{reports.metrica_2}} y la {{reportes_ui.frecuencia}}.
3. Escribe los correos en {{reports.destinatarios_emails_separados_por_coma}}.
4. Marca {{reports.adjuntar_pdf_del_informe_al_email}} si lo quieres también en PDF.
5. Pulsa {{reportes_ui.programar}}.

El informe aparece en la lista con su próximo envío. {{reportes_ui.enviar_ahora}} lo manda en el momento y {{reportes_ui.pausar}} lo detiene sin borrarlo.

Para cambiar el día, la {{reportes_ui.hora_de_envio}} o los correos, pulsa {{common.edit}} en ese informe. Si pone {{reportes_ui.ultimo_envio_fallo}}, debajo se explica por qué.

Si el informe programado es de indicadores, al pulsar {{common.edit}} sale además {{reportes_ui.entrega_titulo}}:

- En {{reportes_ui.entrega_canales}}, marca por dónde llega: correo, Slack o Teams. Hace falta al menos uno.
- Elige el {{reportes_ui.entrega_formato}}.
- Para Slack o Teams, pega la dirección del webhook que te da esa herramienta. Una vez guardada, sale {{reportes_ui.entrega_webhook_puesto}}: no se vuelve a mostrar. Si dejas el hueco vacío, se conserva la guardada.
- Marca {{reportes_ui.entrega_solo_si_cambia}} para no repetir un informe igual que el anterior.

## Montar un informe con varias cifras

El [Constructor de informes](app:/informes) trabaja con las métricas de la empresa. Cada bloque es una.

1. Pulsa {{constructorinformes.nuevo}}.
2. Escribe el {{constructorinformes.nombre}} y elige {{constructorinformes.categoria}} y {{constructorinformes.grafico}}.
3. Enciende {{constructorinformes.publico}} si lo va a usar más gente. Apagado, solo lo ves tú.
4. En el primer bloque elige la {{constructorinformes.metrica}}, el {{constructorinformes.periodo}} y, si quieres la evolución, {{constructorinformes.grano}}.
5. Para otra cifra, pulsa {{constructorinformes.anadir_bloque}}. Las flechas cambian el orden.
6. Pulsa {{constructorinformes.guardar}} y después {{constructorinformes.ejecutar}}.

Cada bloque enseña su gráfico, su tabla y {{analitica.origen_del_dato}}. Con {{constructorinformes.exportar_pdf}}, {{constructorinformes.exportar_xlsx}} o {{constructorinformes.exportar_csv}} te lo llevas.

### Cambiar un informe de serie

Los que traen el origen {{constructorinformes.origen_sistema}} no se tocan. Ábrelo y pulsa {{constructorinformes.personalizar}}: tu empresa pasa a usar la versión cambiada. Con {{constructorinformes.restaurar}} se vuelve al original.

Cada bloque puede llevar sus propios filtros, por ejemplo un solo cliente o un solo proyecto, elegidos por su nombre.

## Descargar los datos en Excel

1. Abre [Exportación de datos](app:/exports).
2. En {{pagina_exps.exportar_imputaciones}} elige el periodo y el {{exports.format}}.
3. Pulsa el botón de descarga de ese apartado.

El fichero baja a tu carpeta de descargas. Dirección y RR. HH. se llevan las horas de todas las personas y pueden marcar {{pagina_exps.incluir_costes_confidencial}}; los jefes de proyecto, solo las suyas. La frase de debajo te dice cuál es tu caso.

En {{pagina_exps.exportar_proyectos}} sale la lista de proyectos con su avance y su presupuesto. {{exports.sincronizar_con_jira}} trae las incidencias de Jira a un proyecto, si la empresa tiene [la integración](manual:admin-integraciones) puesta.

> [!importante] Un fichero con costes o con nombres de personas es información confidencial. Guárdalo donde toca y bórralo cuando no lo necesites.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{reports.sin_datos_disponibles}} | Amplía el periodo o quita filtros |
| {{reportes_ui.elige_grafico}} | Has pulsado «PNG» con la vista de tabla: elige un gráfico, o usa «CSV» |
| {{reports.plantilla_no_disponible}} | Esa cifra no se puede calcular ahora. Elige otra o avisa a quien administra |
| Al pulsar {{reportes_ui.editar}} en un guardado salen otro periodo u otros filtros | Se recuperan la métrica y el tipo de gráfico. Elige otra vez el resto antes de volver a guardar |
| El correo programado no llega | El envío de correo no está configurado: avisa a quien administra la aplicación |
| {{constructorinformes.bloque_error}} | Lee el motivo en el bloque. Los demás siguen siendo válidos |
| Falta la pestaña {{reportes_ui.modo_programados}} | Tu papel no puede programar envíos: pídeselo a tu responsable |
