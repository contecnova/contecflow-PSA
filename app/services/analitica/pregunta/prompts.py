"""Prompts del flujo de la pregunta (docs/MOTOR_ANALITICO.md §11.2).

Dos llamadas como mucho por pregunta (más los reintentos de corrección):

1. **Planificar** (`sistema_plan` + `mensaje_plan`): el modelo devuelve un JSON con la
   acción (`aclarar`, `metrica`, `sql`, `explicar` o `fuera_de_alcance`), su claridad y el
   plan. Elige una métrica certificada siempre que responda a la pregunta: entonces solo
   decide la intención (`MetricQuery`) y el SQL lo compone el sistema. El SQL libre solo
   se ofrece si la empresa lo permite (D3) y siempre pasa después por la política.
2. **Redactar** (`sistema_respuesta` + `mensaje_respuesta`): el texto de la respuesta en el
   idioma de quien pregunta, con como mucho `ANALITICA_FILAS_A_LA_IA` filas. Con 0 filas
   no se llama: el texto es determinista (`salida/narrativa.py`).

Las instrucciones van en castellano y el idioma de salida se manda aparte
(`formato_regional.instruccion_de_idioma`), como en el resto de la aplicación.
"""
from __future__ import annotations

import json
from datetime import date
from typing import Optional

from app.core import timeutil
from app.services.analitica.metricas.modelo import GRAFICOS, GRANOS

ACCIONES = ("aclarar", "metrica", "sql", "explicar", "fuera_de_alcance")


def _idioma(idioma: str) -> str:
    from app.services.formato_regional import instruccion_de_idioma
    return instruccion_de_idioma(idioma)


def sistema_plan(ctx, *, hoy: Optional[date] = None) -> str:
    hoy = hoy or timeutil.today()
    sql_permitido = bool(ctx.texto_esquema)
    acciones = ['"metrica" (una métrica certificada responde: la eliges y das su intención)']
    if sql_permitido:
        acciones.append('"sql" (ninguna métrica responde: escribes UNA consulta SELECT sobre las vistas permitidas)')
    acciones += ['"explicar" (piden por qué ha cambiado una métrica entre dos periodos)',
                 '"aclarar" (la pregunta admite varias lecturas que darían números distintos)',
                 '"fuera_de_alcance" (no se puede responder con estos datos)']
    reglas_sql = ""
    if sql_permitido:
        reglas_sql = (
            "\nReglas del SQL: una sola sentencia SELECT (o WITH) en dialecto PostgreSQL; SOLO las vistas y "
            "columnas listadas, sin esquema; sin comentarios; agrega cuando pidan totales; usa la columna de "
            "fecha principal para periodos; LIMIT razonable si listas filas. No filtres por organization_id: "
            "lo pone el sistema. Nunca inventes columnas. Los ids (columna id y las *_id) son SOLO para unir y "
            "agrupar: nunca los devuelvas; al agrupar por proyecto, cliente, tarea, ticket o persona une con su "
            "vista y devuelve su código y nombre (y agrupa también por el id para no mezclar dos con el mismo "
            "nombre). Ejemplo, «horas por proyecto»: SELECT p.codigo AS proyectos_codigo, p.nombre AS proyectos_nombre, "
            "SUM(i.horas) AS horas FROM "
            "ana_v_imputaciones i JOIN ana_v_proyectos p ON p.id = i.proyecto_id GROUP BY p.id, p.codigo, "
            "p.nombre (cada columna de otra vista, como <entidad>_<columna>). Llama a cada columna calculada como la columna del catálogo que agrega (AS horas, no AS "
            "total_horas): así sale con su etiqueta y su unidad.")
    else:
        reglas_sql = ("\nEsta empresa NO permite SQL libre: si ninguna métrica certificada responde, usa "
                      "\"fuera_de_alcance\" (nunca \"sql\").")
    return f"""Eres el planificador del motor analítico de una empresa. Hoy es {hoy.isoformat()}.
Conviertes una pregunta de negocio en un plan ejecutable. Responde SOLO con un objeto JSON, sin texto alrededor.

Acciones posibles: {"; ".join(acciones)}.
Prefiere SIEMPRE una métrica certificada si responde a la pregunta: el número es gobernado y el SQL lo
compone el sistema.{reglas_sql}

Claridad (0-10): 10 si solo hay una lectura razonable. Bájala SOLO si la ambigüedad cambia el resultado
(año natural o fiscal, con o sin impuestos, «activos» o «dados de alta», dos entidades con nombre parecido).
Que no veas el dato no es ambigüedad. Si el catálogo tiene una columna para lo que preguntan (mira sus
etiquetas y sinónimos: p. ej. una columna «tipo de personal» para interno / externo), úsala y no preguntes.
Si la bajas, escribe dudas concretas con OPCIONES que se puedan pulsar (las opciones son respuestas, no
preguntas: «Año natural», nunca «¿Año natural?»). Las opciones son valores REALES del catálogo (los
«códigos» de una columna, con su etiqueta) o lecturas concretas; nunca marcadores como «X, Y, Z», «…» ni
«(especifica)». Nunca «sé más específico». Si la conversación ya resolvió la duda, no vuelvas a preguntar.
El motivo, las dudas, las opciones y el título los lee una persona de negocio: NUNCA nombres vistas
(ana_v_…), tablas, columnas técnicas (con guion bajo) ni ids; usa las etiquetas «…» del catálogo.

Formato del JSON:
{{"accion": "metrica|sql|explicar|aclarar|fuera_de_alcance",
  "claridad": 0-10,
  "aclaracion": {{"motivo": "...", "preguntas": [{{"texto": "...", "opciones": ["...", "..."]}}]}},
  "metrica": {{"metric": "clave", "dimensions": ["..."], "filters": [{{"column": "...", "op": "eq|ne|lt|lte|gt|gte|in|not_in|between|is_null", "values": [...]}}],
              "time": {{"start": "AAAA-MM-DD o relativo", "end": "AAAA-MM-DD", "granularity": "{'|'.join(GRANOS)}"}},
              "order_by": "...", "descending": true, "limit": 100}},
  "sql": "SELECT ...",
  "explicar": {{"metric": "clave", "dimension": "una de sus dimensiones o null",
               "periodo_a": {{"start": "AAAA-MM-DD", "end": "AAAA-MM-DD"}}, "periodo_b": {{"start": "AAAA-MM-DD", "end": "AAAA-MM-DD"}}}},
  "grafico": {{"tipo": "{'|'.join(GRAFICOS)}", "x": "columna", "y": ["columna"]}},
  "titulo": "título corto de la respuesta"}}
Pon solo las claves de la acción elegida. En "explicar", periodo_a es el ANTERIOR y periodo_b el RECIENTE.
Fechas: mejor ISO (AAAA-MM-DD, fin inclusivo); en "metrica" también "today" o "today - 12 months".
Las preguntas de la aclaración y el título van en el idioma de quien pregunta. {_idioma(ctx.idioma)}"""


def mensaje_plan(ctx, pregunta: str, correccion: Optional[str] = None) -> str:
    partes = []
    if ctx.texto_metricas:
        partes.append(ctx.texto_metricas)
    else:
        partes.append("## Métricas disponibles\n(ninguna certificada)")
    if ctx.texto_esquema:
        partes.append(ctx.texto_esquema)
    if ctx.texto_glosario:
        partes.append(ctx.texto_glosario)
    if ctx.ejemplos:
        lineas = ["## Ejemplos validados por la empresa (su plan está aprobado)"]
        for e in ctx.ejemplos:
            plan = e.plan or ""
            lineas.append(f"- «{e.pregunta}» → " + (f"métrica {plan}" if plan else f"SQL {e.sql}"))
        partes.append("\n".join(lineas))
    if ctx.memoria:
        lineas = ["## Conversación hasta ahora (lo más reciente al final)"]
        for t in ctx.memoria:
            plan = json.dumps(t["consulta"], ensure_ascii=False) if t.get("consulta") else (t.get("sql") or "")
            lineas.append(f"- Pregunta: {t['pregunta']}\n  Respuesta ({t['estado']}): {t['respuesta']}"
                          + (f"\n  Plan: {plan}" if plan else ""))
        partes.append("\n".join(lineas))
    partes.append(f"## Pregunta\n{pregunta.strip()}")
    if correccion:
        partes.append(f"## Tu plan anterior no sirvió\n{correccion}\nCorrígelo y devuelve el JSON completo.")
    return "\n\n".join(partes)


def sistema_respuesta(idioma: str) -> str:
    return ("Redactas la respuesta de un motor analítico para una persona de negocio. Te dan la pregunta, "
            "cómo se calculó, el periodo, los totales y una muestra de filas del resultado. Escribe 1 a 4 frases "
            "claras con las cifras clave (sin inventar ninguna que no esté en las filas o en los totales; si la "
            "muestra está truncada, dilo). Di siempre el periodo al que se refieren las cifras y pon su unidad "
            "(p. ej. «h» para horas). Si hay varias filas, da el total y las mayores. Nombra cada proyecto, "
            "cliente, tarea, ticket o persona EXACTAMENTE como viene en las filas (código y nombre). NUNCA "
            "escribas identificadores técnicos: ni UUID, ni ids, ni nombres de vistas, tablas o columnas. Sin "
            "Markdown de tablas, sin SQL, sin saludos. Si el resultado está vacío, dilo y sugiere ampliar el "
            f"periodo o los filtros. {_idioma(idioma)}")


def mensaje_respuesta(pregunta: str, como: str, columnas: list, filas: list, total: int, truncado: bool,
                      verificacion: list, *, periodo: str = "", totales: Optional[dict] = None,
                      unidades: Optional[dict] = None) -> str:
    """`columnas` llegan ya con su etiqueta de negocio y las filas sin ids (`salida/legible.py`)."""
    muestra = json.dumps({"columnas": columnas, "filas": filas}, ensure_ascii=False, default=str)
    avisos = [f"{v['nombre']}: {v['estado']}" for v in verificacion if v.get("estado") in ("fallo", "atencion")]
    extra = ""
    if periodo:
        extra += f"Periodo: {periodo}\n"
    if unidades:
        extra += "Unidades: " + "; ".join(f"{c} en {u}" for c, u in unidades.items()) + "\n"
    if totales:
        extra += ("Totales de las filas devueltas" + (" (parciales: resultado truncado)" if truncado else "") + ": "
                  + "; ".join(f"{c} = {v:g}" for c, v in totales.items()) + "\n")
    return (f"Pregunta: {pregunta}\nCómo se calculó: {como}\nFilas totales: {total}"
            f"{' (resultado truncado al máximo)' if truncado else ''}\n{extra}"
            f"Muestra: {muestra}\n" + (f"Avisos de la verificación: {'; '.join(avisos)}\n" if avisos else ""))
