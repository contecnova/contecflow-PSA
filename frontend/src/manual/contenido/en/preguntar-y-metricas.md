---
titulo: Asking the data and metrics
resumen: Ask in your own words, check where each figure comes from and decide which ones are official.
---
## Before you start

- All internal staff can ask. Everyone gets answers only from the data they can see.
- Creating metrics and teaching the engine vocabulary: management and project managers. Certifying them: management.

## Asking a question

Carlos wants to know how many hours each project took last month.

1. Open [Ask the data](app:/preguntar).
2. Type in {{analitica.campo_pregunta}}: "How many hours were logged last month per project?". You can also press one of the {{analitica.ejemplos}}.
3. Press {{analitica.enviar}}.
4. If the question can be understood in several ways, choose one, or write it in {{analitica.aclarar_escribe}} and press {{analitica.aclarar_preguntar}}. With {{analitica.aclarar_contesta_igual}} it answers with the most likely one.

You get a sentence, a chart and the {{analitica.tabla_resultado}} table. The conversation stays on the left so you can pick it up again.

![The ask screen, with examples](captura:preguntar-y-metricas-pregunta)

## Knowing whether you can trust the figure

Before taking it to a meeting, check three things:

- {{analitica.metrica_certificada}}: it is the company's official figure. If it doesn't appear, it is a valid calculation, but nobody has made it official.
- {{analitica.origen_del_dato}} and {{analitica.como_se_calculo}}: what was counted and up to which date the data is current.
- {{analitica.ver_recibo}}: it keeps how the number was obtained, in case someone disputes it.

Then rate it with {{analitica.valorar_bien}} or {{analitica.valorar_mal}}. If something is wrong, say what you expected: it helps correct the engine.

## Finding out why it changed

1. In the answer, press {{analitica.explicar_boton}}.
2. Enter the dates for {{analitica.explicar_periodo_a}} and {{analitica.explicar_periodo_b}}.
3. In {{analitica.explicar_dimension}}, choose what to split the change by, for example the project.
4. Press {{analitica.explicar_calcular}}.

You see the total difference and the {{analitica.explicar_aporte}} column: how much each project added.

## Creating a metric

A metric is a figure with a single definition. It makes "billable hours" mean the same everywhere.

1. Open [Metrics](app:/metricas) and press {{analitica.metrica_nueva}}.
2. Fill in the {{analitica.clave}} (it can't be changed later), the {{analitica.categoria}} and the {{analitica.tipo}}.
3. Choose the {{analitica.entidad_base}}: which data it comes from.
4. In {{analitica.expresion}}, write the calculation, for example `SUM(horas)`.
5. Press {{analitica.guardar}}. It stays as {{analitica.estado_borrador}}.
6. Open it, press {{analitica.ensayar}} and check that the result is what you expected.

### Certifying it

Management certifies it, and never the person who created it. On its page, press {{analitica.certificar}} and confirm: it becomes the official figure in questions and reports. If someone changes it, it goes back to draft and has to be tested and certified again. {{analitica.retirar}} takes it out of circulation. The metrics that come with contecflow arrive already certified by the product (on its page, {{analitica.certificada}} says «The product»); if the company changes one, it goes back to draft and follows these same steps.

## Teaching the application how you talk

The [Semantic layer](app:/metricas/catalogo) holds what the engine knows about your data. The most useful part is the glossary.

1. Open the {{analitica.tab_glosario}} tab and press {{analitica.termino_nuevo}}.
2. Type the {{analitica.termino}}, its {{analitica.definicion}} and, in {{analitica.alias}}, the other ways of saying it.
3. Choose the {{analitica.metrica}} it points to and press {{analitica.guardar}}.

Ask a question using that alias: the answer uses the metric you chose.

The other tabs:

| Tab | What it is for |
|---|---|
| {{analitica.tab_entidades}} | Giving the data clear names and flagging the sensitive ones |
| {{analitica.tab_relaciones}} | Saying how two kinds of data are joined |
| {{analitica.tab_almacen}} | Seeing when they were last loaded and requesting a load |
| {{analitica.tab_ejemplos}} | Reviewing the questions saved as models and retiring those that are no longer valid |

> [!ojo] Marking data as less sensitive shows it to more people. That is why only whoever certifies can do it.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{analitica.respuesta_vacia}} | There is no data you can see under those conditions. Change the period or ask your manager |
| {{analitica.respuesta_rechazada}} | You are asking for something you aren't meant to see, such as margins. Read the reason |
| {{analitica.numero_fragil}} | It rests on little data: don't decide on it alone |
| {{analitica.d9_autor}} | Ask another member of management to certify it |
| {{analitica.d9_ensayo}} | Press {{analitica.ensayar}} and try again |
| It takes too long | Press {{analitica.detener}} and ask for a shorter period |
