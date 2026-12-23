---
titulo: Preguntar a los datos y métricas
resumen: Pregunta con tus palabras, comprueba de dónde sale cada cifra y decide cuáles son las oficiales.
---
## Antes de empezar

- Preguntar puede todo el personal interno. Cada uno recibe respuesta solo de los datos que puede ver.
- Crear métricas y enseñar vocabulario al motor: dirección y jefes de proyecto. Certificarlas: dirección.

## Hacer una pregunta

Carlos quiere saber cuántas horas se llevó cada proyecto el mes pasado.

1. Abre [Preguntar a los datos](app:/preguntar).
2. Escribe en {{analitica.campo_pregunta}}: «¿Cuántas horas se imputaron el mes pasado por proyecto?». También puedes pulsar uno de los {{analitica.ejemplos}}.
3. Pulsa {{analitica.enviar}}.
4. Si la pregunta se puede entender de varias formas, elige una, o escríbelo en {{analitica.aclarar_escribe}} y pulsa {{analitica.aclarar_preguntar}}. Con {{analitica.aclarar_contesta_igual}} responde con lo más probable.

Sale una frase, un gráfico y la tabla {{analitica.tabla_resultado}}. La conversación queda a la izquierda para retomarla.

![La pantalla para preguntar, con ejemplos](captura:preguntar-y-metricas-pregunta)

## Saber si te puedes fiar de la cifra

Antes de llevarla a una reunión, mira tres cosas:

- {{analitica.metrica_certificada}}: es la cifra oficial de la empresa. Si no aparece, es un cálculo válido, pero nadie lo ha dado por oficial.
- {{analitica.origen_del_dato}} y {{analitica.como_se_calculo}}: qué se ha contado y hasta qué fecha están al día los datos.
- {{analitica.ver_recibo}}: guarda cómo se obtuvo el número, por si alguien te lo discute.

Después valora con {{analitica.valorar_bien}} o {{analitica.valorar_mal}}. Si algo falla, di qué esperabas: sirve para corregir el motor.

## Averiguar por qué ha cambiado

1. En la respuesta, pulsa {{analitica.explicar_boton}}.
2. Pon las fechas de {{analitica.explicar_periodo_a}} y de {{analitica.explicar_periodo_b}}.
3. En {{analitica.explicar_dimension}} elige por qué repartir el cambio, por ejemplo el proyecto.
4. Pulsa {{analitica.explicar_calcular}}.

Ves la diferencia total y la columna {{analitica.explicar_aporte}}: cuánto puso cada proyecto.

## Crear una métrica

Una métrica es una cifra con una definición única. Sirve para que «horas facturables» signifique lo mismo en todas partes.

1. Abre [Métricas](app:/metricas) y pulsa {{analitica.metrica_nueva}}.
2. Rellena la {{analitica.clave}} (no se puede cambiar después), la {{analitica.categoria}} y el {{analitica.tipo}}.
3. Elige la {{analitica.entidad_base}}: de qué datos sale.
4. En {{analitica.expresion}} escribe el cálculo, por ejemplo `SUM(horas)`.
5. Pulsa {{analitica.guardar}}. Queda en {{analitica.estado_borrador}}.
6. Ábrela, pulsa {{analitica.ensayar}} y comprueba que el resultado es el que esperabas.

### Certificarla

La certifica dirección, y nunca quien la creó. En su ficha, pulsa {{analitica.certificar}} y confirma: pasa a ser la cifra oficial en preguntas e informes. Si alguien la cambia, vuelve a borrador y hay que ensayarla y certificarla otra vez. {{analitica.retirar}} la saca de circulación. Las métricas que vienen con contecflow ya llegan certificadas por el producto (en la ficha, {{analitica.certificada}} dice «El producto»); si la empresa cambia una, vuelve a borrador y sigue estos mismos pasos.

## Enseñar a la aplicación cómo habláis

En la [Capa semántica](app:/metricas/catalogo) está lo que el motor sabe de vuestros datos. Lo más útil es el glosario.

1. Abre la pestaña {{analitica.tab_glosario}} y pulsa {{analitica.termino_nuevo}}.
2. Escribe el {{analitica.termino}}, su {{analitica.definicion}} y, en {{analitica.alias}}, las otras formas de decirlo.
3. Elige la {{analitica.metrica}} a la que apunta y pulsa {{analitica.guardar}}.

Haz una pregunta con ese alias: la respuesta usa la métrica que has elegido.

Las demás pestañas:

| Pestaña | Para qué |
|---|---|
| {{analitica.tab_entidades}} | Poner nombres claros a los datos y marcar los sensibles |
| {{analitica.tab_relaciones}} | Decir cómo se unen dos tipos de datos |
| {{analitica.tab_almacen}} | Ver cuándo se cargaron por última vez y pedir una carga |
| {{analitica.tab_ejemplos}} | Revisar las preguntas guardadas como modelo y retirar las que ya no valgan |

> [!ojo] Marcar un dato como menos sensible lo enseña a más gente. Por eso solo puede hacerlo quien certifica.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{analitica.respuesta_vacia}} | No hay datos que puedas ver con esas condiciones. Cambia el periodo o pregunta a tu responsable |
| {{analitica.respuesta_rechazada}} | Pides algo que no te corresponde ver, como márgenes. Lee el motivo |
| {{analitica.numero_fragil}} | Se apoya en pocos datos: no decidas solo con él |
| {{analitica.d9_autor}} | Pide a otra persona de dirección que la certifique |
| {{analitica.d9_ensayo}} | Pulsa {{analitica.ensayar}} y vuelve a intentarlo |
| Tarda demasiado | Pulsa {{analitica.detener}} y pregunta por un periodo más corto |
