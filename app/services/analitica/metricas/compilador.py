"""Compilador de métricas: de una intención estructurada (`MetricQuery`) a SQL, sin que el modelo escriba SQL.

Núcleo del determinismo (docs/MOTOR_ANALITICO.md §4):

* quien pregunta ELIGE (métrica, dimensiones declaradas, filtros de una lista cerrada de
  operadores, ventana temporal, grano);
* el sistema COMPONE el SQL desde la definición guardada: misma intención → mismo SQL
  byte a byte → mismo número;
* cada identificador se comprueba contra la capa semántica de la empresa (dimensiones
  declaradas ∩ columnas de la entidad o de una entidad alcanzable por una unión segura) y
  cada valor entra como literal (`exp.convert`), nunca concatenado;
* el mismo plan sale en el dialecto de cada motor (PostgreSQL, DuckDB; SQLite en
  desarrollo), así que el número es el mismo en los dos motores del enrutador (D1).

El SQL compilado referencia las vistas `ana_v_*` SIN filtro de empresa: lo añade
`sql/politica.py`, por la que pasa TODO SQL antes de ejecutarse (compilado o libre).

Ids nunca al usuario (30-11-2026): una dimensión que es un id técnico (el `id` de su entidad
o el origen de una relación n:1, p. ej. `proyecto_id`) se AGRUPA por el id (dos proyectos con
el mismo nombre no se mezclan) pero se DEVUELVE por las columnas `legibles` de la entidad a
la que apunta (código y nombre: `proyectos_codigo`, `proyectos_nombre`), unida con LEFT JOIN
(una etiqueta que falta no quita filas ni horas). Solo las legibles que quien pregunta puede
ver (`visibles`, de la política); sin ninguna, se devuelve el id y la salida lo trata
(`salida/legible.py`). Desde §18.7 el id sale también, delante de sus legibles: lo usan quien
necesita la clave (Nexus, «¿por qué ha cambiado?») y la salida, que pone un seudónimo si la
etiqueta llega vacía y después lo esconde. A la persona nunca le llega.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from app.services.analitica.catalogo.esquema import Esquema
from app.services.analitica.metricas.modelo import DefinicionMetrica, MetricQuery

_LIMITE_POR_DEFECTO = 1000


def _sqlglot():
    import sqlglot
    from sqlglot import exp
    return sqlglot, exp


def _fallo(motivo: str):
    from app.core.codigos_de_error import error
    return error(422, "analitica_metrica_no_valida", motivo=motivo)


def _check(condicion: bool, motivo: str) -> None:
    if not condicion:
        raise _fallo(motivo)


@dataclass
class PlanCompilado:
    sql: str
    limite: int
    dialecto: str
    entidad_base: str
    entidades: list[str] = field(default_factory=list)
    uniones: list[str] = field(default_factory=list)
    ventana: Optional[tuple[Optional[str], Optional[str]]] = None   # (inicio, fin exclusivo) ISO


# ── Fechas: vocabulario cerrado, nunca SQL ───────────────────────────────────

_UNIDADES = {"day": 1, "days": 1, "dia": 1, "dias": 1, "week": 7, "weeks": 7, "semana": 7, "semanas": 7,
             "month": 30, "months": 30, "mes": 30, "meses": 30, "quarter": 91, "quarters": 91, "trimestre": 91,
             "trimestres": 91, "year": 365, "years": 365, "anio": 365, "anios": 365}
_RELATIVO = re.compile(r"^\s*(?:current_date|current_timestamp|now\(\)|today|hoy)"
                       r"(?:\s*-\s*(?:interval\s*)?'?\s*(\d+)\s*([a-z_]+)'?)?\s*$", re.IGNORECASE)
_HUELE_A_SQL = re.compile(r"\b(current_date|current_timestamp|now\s*\(|interval|select|date_trunc|dateadd|getdate)\b",
                          re.IGNORECASE)


def fecha_del_limite(valor: str, que: str, hoy: Optional[date] = None) -> str:
    """Un límite temporal como fecha ISO. Acepta ISO y formas relativas cerradas; rechaza SQL."""
    crudo = (valor or "").strip()
    if not crudo:
        return crudo
    try:
        datetime.fromisoformat(crudo.replace("Z", "+00:00"))
        return crudo
    except ValueError:
        pass
    m = _RELATIVO.match(crudo)
    if m:
        hoy = hoy or datetime.now(timezone.utc).date()
        cantidad, unidad = m.group(1), (m.group(2) or "").lower()
        if not cantidad:
            return hoy.isoformat()
        dias = _UNIDADES.get(unidad)
        if dias is not None:
            return (hoy - timedelta(days=int(cantidad) * dias)).isoformat()
    raise _fallo(f"{que} no es una fecha: {crudo!r}. Usa una fecha ISO (2026-01-31) o CURRENT_DATE - INTERVAL "
                 f"'12 months'; no escribas SQL")


def _valor_de_filtro(valor: Any, columna: str) -> Any:
    if not isinstance(valor, str) or not _HUELE_A_SQL.search(valor):
        return valor
    return fecha_del_limite(valor, f"el valor del filtro sobre '{columna}'")


def fin_exclusivo(fin: str) -> str:
    """Fin INCLUSIVO → corte exclusivo (el día siguiente). Con hora, se respeta tal cual."""
    try:
        if len(fin) != 10:
            return fin
        return (date.fromisoformat(fin) + timedelta(days=1)).isoformat()
    except ValueError:
        return fin


_TRUNCADO_SQLITE = {
    "day": "STRFTIME('%Y-%m-%d', __c__)",
    "week": "DATE(__c__, 'weekday 0', '-6 days')",
    "month": "STRFTIME('%Y-%m-01', __c__)",
    "quarter": "STRFTIME('%Y', __c__) || PRINTF('-%02d-01', (CAST(STRFTIME('%m', __c__) AS INTEGER) - 1) / 3 * 3 + 1)",
    "year": "STRFTIME('%Y-01-01', __c__)",
}


def _bucket(columna, grano: str, dialecto: str):
    sqlglot, exp = _sqlglot()
    if dialecto == "sqlite":
        plantilla = _TRUNCADO_SQLITE.get(grano)
        _check(plantilla is not None, f"el grano '{grano}' no tiene traducción a SQLite")
        arbol = sqlglot.parse_one(plantilla, read="sqlite")
        for marcador in list(arbol.find_all(exp.Column)):
            if marcador.name == "__c__":
                marcador.replace(columna.copy())
        return arbol
    return exp.func("DATE_TRUNC", exp.Literal.string(grano.upper()), columna)


def _alias(referencia: str) -> str:
    return referencia.replace(".", "_").lower()


# ── Compilación ───────────────────────────────────────────────────────────────

def compilar(definicion: DefinicionMetrica, consulta: MetricQuery, esquema: Esquema, *, dialecto: str = "postgres",
             filas_max: int = 5000, solo_validar: bool = False, hoy: Optional[date] = None,
             visibles: Optional[dict] = None) -> PlanCompilado:
    """Compila una intención a SQL determinista sobre las vistas semánticas. Lanza 422 con el motivo.

    `visibles` (vista → nombres de columna que quien pregunta puede ver, `ContextoPolitica.visibles()`)
    decide con qué columnas legibles se enseña una dimensión que es un id. Sin él, solo las que no son
    `personal` ni `salarial` ni piden capacidad.
    """
    sqlglot, exp = _sqlglot()
    from app.services.analitica.metricas.uniones import camino, describir, duplicaria_filas, alcanzables

    _check(definicion.tipo == "declarativa", f"la métrica '{definicion.clave}' es calculada: no se compila")
    base = esquema.entidad(definicion.entidad_base or "")
    _check(base is not None and base.activa,
           f"la entidad base '{definicion.entidad_base}' de '{definicion.clave}' no existe o está inactiva")
    assert base is not None
    a_unir: list[str] = []
    normales: set[str] = set()       # entidades usadas por dimensiones, filtros o tiempo (no solo por etiqueta)

    def _visible(ent, nombre: str) -> bool:
        col = ent.columna(nombre)
        if col is None or not col.visible:
            return False
        if visibles is None:
            return col.sensibilidad not in ("personal", "salarial") and not col.capacidad_requerida
        return nombre.lower() in {str(v).lower() for v in visibles.get(ent.vista.lower(), ())}

    def etiquetas_de(referencia: str) -> list:
        """[(referencia legible, nodo)] con que se enseña una dimensión que es un id; [] si no lo es."""
        ent_clave, _, col = (referencia or "").strip().rpartition(".")
        ent = esquema.entidad(ent_clave) if ent_clave else base
        destino = esquema.destino_de_id(ent.clave, col) if ent is not None else None
        if destino is None or not destino.activa:
            return []
        if destino.clave != ent.clave:
            # La unión que haga el compilador tiene que pasar por ESTA columna: con dos relaciones a la misma
            # entidad (p. ej. `usuario_id` y `proyectos.responsable_id` → personas) la etiqueta sería de otra
            # persona. Si no pasa por ella, se devuelve el id y la salida lo etiqueta (`salida/legible.py`).
            ruta = camino(esquema, base.clave, destino.clave)
            if not ruta or ruta[-1].desde != ent.clave or ruta[-1].columna_desde.lower() != col.lower():
                return []
        salida = []
        for nombre in destino.legibles:
            if not _visible(destino, nombre):
                continue
            if destino.clave != base.clave and destino.clave not in a_unir:
                a_unir.append(destino.clave)
            salida.append((f"{destino.clave}.{nombre}", exp.column(destino.columna(nombre).nombre, destino.vista)))
        return salida

    def usar(referencia: str, que: str):
        ref = (referencia or "").strip()
        ent_clave, _, col = ref.rpartition(".")
        ent = esquema.entidad(ent_clave) if ent_clave else base
        _check(ent is not None, f"{que} '{referencia}': la entidad '{ent_clave}' no existe")
        assert ent is not None
        columna = ent.columna(col)
        _check(columna is not None, f"{que} '{referencia}': la entidad '{ent.clave}' no tiene la columna '{col}'")
        assert columna is not None
        if ent.clave != base.clave:
            if camino(esquema, base.clave, ent.clave) is None:
                if duplicaria_filas(esquema, base.clave, ent.clave):
                    raise _fallo(f"{que} '{referencia}': unir '{base.clave}' con '{ent.clave}' DUPLICARÍA filas y el "
                                 f"total saldría inflado; mide la métrica sobre '{ent.clave}'")
                raise _fallo(f"{que} '{referencia}': no hay relación de '{base.clave}' a '{ent.clave}'. Alcanzables: "
                             f"{', '.join(sorted(alcanzables(esquema, base.clave)))}")
            if ent.clave not in a_unir:
                a_unir.append(ent.clave)
            normales.add(ent.clave)
        return exp.column(columna.nombre, ent.vista)

    declaradas = {d.lower() for d in definicion.dimensiones}
    dims = []
    for d in consulta.dimensions:
        _check(d.lower() in declaradas, f"la dimensión '{d}' no está declarada en '{definicion.clave}' "
                                        f"(declaradas: {', '.join(definicion.dimensiones) or 'ninguna'})")
        dims.append((d, usar(d, "la dimensión"), etiquetas_de(d)))

    try:
        medida = sqlglot.parse_one(definicion.expresion, read="postgres")
    except Exception as exc:  # noqa: BLE001
        raise _fallo(f"la expresión de '{definicion.clave}' no es SQL válido: {exc}") from exc
    _check(isinstance(medida, exp.Expression) and not isinstance(medida, (exp.Select, exp.Union)),
           f"la expresión de '{definicion.clave}' tiene que ser un agregado, no una consulta")
    for c in medida.find_all(exp.Column):
        _check(base.columna(c.name) is not None,
               f"la expresión de '{definicion.clave}' usa '{c.name}', que no es columna de '{base.clave}'")
        c.set("table", exp.to_identifier(base.vista))

    selects, grupos, condiciones = [], [], []
    alias_tiempo = None
    ventana = None
    col_tiempo_ref = None
    if consulta.time:
        col_tiempo_ref = consulta.time.column or base.columna_fecha
        _check(bool(col_tiempo_ref), f"'{base.clave}' no tiene columna de fecha: indica `time.column`")
    if consulta.time and consulta.time.granularity:
        alias_tiempo = "periodo"
        cubo = _bucket(usar(col_tiempo_ref, "la columna de tiempo"), consulta.time.granularity, dialecto)
        selects.append(exp.alias_(cubo, alias_tiempo))
        grupos.append(cubo.copy())
    seleccionadas: set[str] = set()
    reemplazos: dict[str, str] = {}      # dimensión-id pedida -> alias legible que la enseña
    for ref, nodo, etiquetas in dims:
        grupos.append(nodo.copy())
        if not etiquetas:
            selects.append(exp.alias_(nodo, _alias(ref)))
            seleccionadas.add(_alias(ref))
            continue
        reemplazos[_alias(ref)] = reemplazos[ref.lower()] = _alias(etiquetas[0][0])
        # 30-11-2026 (§18.7): el id va también, DELANTE de su etiqueta, para quien necesita la clave (Nexus,
        # «¿por qué ha cambiado?») y para que la salida ponga un seudónimo («Persona 1») cuando la etiqueta
        # llega vacía (fuera del alcance de quien pregunta). La salida a la persona lo esconde siempre
        # (`salida/legible.presentar`).
        if _alias(ref) not in seleccionadas:
            selects.append(exp.alias_(nodo.copy(), _alias(ref)))
            seleccionadas.add(_alias(ref))
        for ref_legible, nodo_legible in etiquetas:
            grupos.append(nodo_legible.copy())
            if _alias(ref_legible) not in seleccionadas:
                selects.append(exp.alias_(nodo_legible, _alias(ref_legible)))
                seleccionadas.add(_alias(ref_legible))
    selects.append(exp.alias_(medida, definicion.clave))

    for col, valor in sorted((definicion.filtros_defecto or {}).items()):
        condiciones.append(usar(col, "el filtro por defecto").eq(exp.convert(valor)))

    operadores = {
        "eq": lambda c, v: c.eq(v[0]), "ne": lambda c, v: c.neq(v[0]),
        "lt": lambda c, v: exp.LT(this=c, expression=v[0]), "lte": lambda c, v: exp.LTE(this=c, expression=v[0]),
        "gt": lambda c, v: exp.GT(this=c, expression=v[0]), "gte": lambda c, v: exp.GTE(this=c, expression=v[0]),
        "in": lambda c, v: c.isin(*v), "not_in": lambda c, v: exp.Not(this=c.isin(*v)),
        "between": lambda c, v: c.between(v[0], v[1]), "is_null": lambda c, v: exp.Is(this=c, expression=exp.Null()),
    }
    for f in consulta.filters:
        nodo = usar(f.column, "la columna de filtro")
        necesarios = {"between": 2, "is_null": 0}.get(f.op, 1)
        if f.op in ("in", "not_in"):
            _check(bool(f.values), f"el filtro '{f.op}' sobre '{f.column}' necesita valores")
        else:
            _check(len(f.values) >= necesarios, f"el filtro '{f.op}' sobre '{f.column}' necesita {necesarios} valor(es)")
        literales = [exp.convert(_valor_de_filtro(v, f.column)) for v in f.values]
        condiciones.append(operadores[f.op](nodo, literales))

    if consulta.time and (consulta.time.start or consulta.time.end):
        col = usar(col_tiempo_ref, "la columna de tiempo")
        inicio = fin = None
        if consulta.time.start:
            inicio = fecha_del_limite(consulta.time.start, "el inicio del rango temporal", hoy)
            condiciones.append(exp.GTE(this=col, expression=exp.convert(inicio)))
        if consulta.time.end:
            fin = fin_exclusivo(fecha_del_limite(consulta.time.end, "el fin del rango temporal", hoy))
            condiciones.append(exp.LT(this=col.copy(), expression=exp.convert(fin)))
        ventana = (inicio, fin)

    sentencia = sqlglot.select(*selects).from_(base.vista)
    saltos_hechos: list = []
    unidas: set[str] = set()
    # Una entidad unida SOLO para etiquetar va con LEFT JOIN: la etiqueta que falta no quita filas.
    en_rutas_normales = {s.hasta for d in a_unir if d in normales for s in (camino(esquema, base.clave, d) or [])}
    for destino in a_unir:
        ruta = camino(esquema, base.clave, destino) or []
        for s in ruta:
            if s.hasta in unidas:
                continue
            unidas.add(s.hasta)
            saltos_hechos.append(s)
            desde, hasta = esquema.entidad(s.desde), esquema.entidad(s.hasta)
            condicion = exp.column(s.columna_desde, desde.vista).eq(exp.column(s.columna_hasta, hasta.vista))
            izquierda = s.admite_nulos or s.hasta not in en_rutas_normales
            sentencia = sentencia.join(hasta.vista, on=condicion, join_type="left" if izquierda else "inner")

    if solo_validar:
        condiciones = [exp.EQ(this=exp.convert(1), expression=exp.convert(0))]
    for c in condiciones:
        sentencia = sentencia.where(c)
    if grupos:
        sentencia = sentencia.group_by(*grupos)

    objetivo = consulta.order_by or alias_tiempo
    if objetivo:
        ordenables = {definicion.clave.lower(), *seleccionadas, *(d.lower() for d, _n, e in dims if not e), *reemplazos}
        if alias_tiempo:
            ordenables.add(alias_tiempo)
        _check(objetivo.lower() in ordenables, f"no se puede ordenar por '{objetivo}': no está en el resultado")
        if objetivo.lower() in reemplazos:
            nombre = reemplazos[objetivo.lower()]
        elif objetivo.lower() in (definicion.clave.lower(), alias_tiempo):
            nombre = objetivo.lower()
        else:
            nombre = _alias(objetivo)
        desc = consulta.descending and nombre != alias_tiempo
        col = exp.column(nombre)
        sentencia = sentencia.order_by(col.desc() if desc else col.asc())

    pedido = int(consulta.limit)
    limite = 0 if solo_validar else min(pedido if pedido > 0 else _LIMITE_POR_DEFECTO, max(1, filas_max))
    sentencia = sentencia.limit(limite)
    return PlanCompilado(sql=sentencia.sql(dialect=dialecto), limite=limite, dialecto=dialecto,
                         entidad_base=base.clave, entidades=[base.clave, *[s.hasta for s in saltos_hechos]],
                         uniones=describir(saltos_hechos), ventana=ventana)


def catalogo_para_prompt(metricas: list, idioma: str = "es") -> str:
    """Lo que el modelo puede ELEGIR (F2): nombre, para qué sirve y dimensiones. Nunca la expresión."""
    from app.services.analitica.ajustes import cargar, texto
    lineas = ["## Métricas disponibles (elige UNA por su clave; el sistema compone el SQL)"]
    for m in sorted(metricas, key=lambda x: x.clave):
        dims = cargar(m.dimensiones, []) or []
        lineas.append(f"- `{m.clave}` ({texto(m.etiqueta_i18n, idioma)}) — {texto(m.descripcion_i18n, idioma)}"
                      f" · dimensiones: {', '.join(dims) or 'ninguna'}" + (f" · grano: {m.grano}" if m.grano else ""))
    return "\n".join(lineas)
