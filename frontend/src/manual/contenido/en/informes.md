---
titulo: Running reports and exporting data
resumen: Make a chart, save it, get it by email, build a report with the official figures or download the data to Excel.
---
## Before you start

There are three screens. Pick the one that fits what you need:

| You need | Screen | Who sees it |
|---|---|---|
| A quick chart, to save it or get it by email | [Reports](app:/reports) | All internal staff |
| A multi-block report with the company's official figures | [Report Builder](app:/informes) | All internal staff; to create and change them, management and project managers |
| The data in a spreadsheet | [Data export](app:/exports) | Management, project managers and HR |

To ask in your own words, go to [Ask the data](manual:preguntar-y-metricas).

## Making a chart and saving it

Ana wants to see each month's hours on a project.

1. Open [Reports](app:/reports). The {{reportes_ui.modo_explorador}} tab is already selected.
2. In {{reports.metrica}}, choose the hours-per-month one.
3. Choose the {{reportes_ui.proyecto}}. To narrow it down further, also choose {{reportes_ui.persona_icono}} or {{reportes_ui.departamento}}.
4. Choose the period. With {{periodo.custom}} you set the dates yourself and press {{periodo.aplicar}}.
5. Press the icon of the chart type you prefer. The change shows straight away.
6. Type a name in {{reports.report_name}} and press {{reportes_ui.guardar}}.

The report is kept on the {{reportes_ui.modo_guardados}} tab with the period and filters it had. To change it, press {{reportes_ui.editar}}: it opens as you left it, and saving updates it. Saved reports are yours: nobody else sees them. To take the chart with you, press "PNG"; for the data, "CSV".

![An hours report, with its metric and filters](captura:informes-explorador)

> [!consejo] If you don't know where to start, the {{reportes_ui.modo_plantillas}} tab has ready-made charts: find yours and press it.

## Getting a report by email

Management, project managers, team leads and HR can do this.

1. Open the {{reportes_ui.modo_programados}} tab and press {{reportes_ui.nuevo_informe}}.
2. Type the {{reportes_ui.nombre_req}} and choose the {{reports.metrica_2}} and the {{reportes_ui.frecuencia}}.
3. Type the email addresses in {{reports.destinatarios_emails_separados_por_coma}}.
4. Tick {{reports.adjuntar_pdf_del_informe_al_email}} if you also want it as a PDF.
5. Press {{reportes_ui.programar}}.

The report appears in the list with its next send. {{reportes_ui.enviar_ahora}} sends it right away and {{reportes_ui.pausar}} stops it without deleting it.

To change the day, the {{reportes_ui.hora_de_envio}} or the email addresses, press {{common.edit}} on that report. If it says {{reportes_ui.ultimo_envio_fallo}}, the reason is explained below.

If the scheduled report is an indicators report, clicking {{common.edit}} also shows {{reportes_ui.entrega_titulo}}:

- In {{reportes_ui.entrega_canales}}, tick where it goes: email, Slack or Teams. At least one is needed.
- Choose the {{reportes_ui.entrega_formato}}.
- For Slack or Teams, paste the webhook address that tool gives you. Once saved, it shows {{reportes_ui.entrega_webhook_puesto}}: it is not shown again. If you leave the field empty, the saved one is kept.
- Tick {{reportes_ui.entrega_solo_si_cambia}} so you do not repeat a report identical to the previous one.

## Building a report with several figures

The [Report Builder](app:/informes) works with the company's metrics. Each block is one metric.

1. Press {{constructorinformes.nuevo}}.
2. Type the {{constructorinformes.nombre}} and choose {{constructorinformes.categoria}} and {{constructorinformes.grafico}}.
3. Turn on {{constructorinformes.publico}} if more people will use it. Off, only you see it.
4. In the first block, choose the {{constructorinformes.metrica}}, the {{constructorinformes.periodo}} and, if you want the trend, {{constructorinformes.grano}}.
5. For another figure, press {{constructorinformes.anadir_bloque}}. The arrows change the order.
6. Press {{constructorinformes.guardar}} and then {{constructorinformes.ejecutar}}.

Each block shows its chart, its table and {{analitica.origen_del_dato}}. With {{constructorinformes.exportar_pdf}}, {{constructorinformes.exportar_xlsx}} or {{constructorinformes.exportar_csv}} you take it with you.

### Changing a built-in report

Reports with the {{constructorinformes.origen_sistema}} source can't be edited. Open one and press {{constructorinformes.personalizar}}: your company then uses the changed version. With {{constructorinformes.restaurar}} you go back to the original.

Each block can have its own filters, for example a single client or a single project, chosen by name.

## Downloading the data to Excel

1. Open [Data export](app:/exports).
2. Under {{pagina_exps.exportar_imputaciones}}, choose the period and the {{exports.format}}.
3. Press the download button in that section.

The file goes to your downloads folder. Management and HR get the hours of everyone and can tick {{pagina_exps.incluir_costes_confidencial}}; project managers get only their own. The sentence below tells you which one applies to you.

Under {{pagina_exps.exportar_proyectos}} you get the list of projects with their progress and budget. {{exports.sincronizar_con_jira}} brings the Jira issues into a project, if the company has [the integration](manual:admin-integraciones) set up.

> [!importante] A file with costs or people's names is confidential information. Keep it where it belongs and delete it when you no longer need it.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{reports.sin_datos_disponibles}} | Widen the period or remove filters |
| {{reportes_ui.elige_grafico}} | You pressed "PNG" while in table view: choose a chart, or use "CSV" |
| {{reports.plantilla_no_disponible}} | That figure can't be calculated right now. Choose another or tell your administrator |
| When you press {{reportes_ui.editar}} on a saved report, a different period or other filters appear | The metric and chart type are restored. Choose the rest again before saving once more |
| The scheduled email doesn't arrive | Email sending isn't set up: tell whoever administers the application |
| {{constructorinformes.bloque_error}} | Read the reason in the block. The other blocks are still valid |
| The {{reportes_ui.modo_programados}} tab is missing | Your role can't schedule sends: ask your manager |
