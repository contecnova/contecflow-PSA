"""Política del SQL del motor analítico: valida y REESCRIBE el árbol con sqlglot (docs/MOTOR_ANALITICO.md §5).

Todo SQL pasa por aquí antes de ejecutarse, venga del compilador de métricas o del modelo
de lenguaje (SQL libre, D3), y en los dos motores (PostgreSQL y DuckDB). Ninguna capa
depende de que el modelo se porte bien:

1. Una única sentencia de lectura: `SELECT`, `WITH … SELECT` o una unión de `SELECT`.
   Sin DDL ni DML, sin `INTO`, sin bloqueos (`FOR UPDATE`), sin comentarios, sin `SET`,
   `PRAGMA`, `COPY`, `ATTACH`… (fallo en cerrado: lo que no se reconoce, se rechaza).
2. Funciones: lista de denegación por prefijo (`pg_*`, `lo_*`, `dblink`, `read_*`,
   `current_setting`, `set_config`…) y las funciones que sqlglot no reconoce
   (`Anonymous`) solo si están en una lista blanca corta.
3. Fuentes: SOLO las vistas `ana_v_*` activas para la empresa y dentro del alcance de
   quien pregunta (o CTE de la propia consulta). Ni esquemas, ni otras tablas, ni
   funciones de tabla.
4. Columnas: las `personal` y `salarial` (y las que piden una capacidad) solo con la
   capacidad; las ocultas, nunca. Se rechaza con el motivo.
5. REESCRITURA: cada referencia a una vista se sustituye por
   `(SELECT <columnas visibles> FROM vista WHERE organization_id = '<empresa>' [AND alcance]) AS alias`.
   Así el filtro de empresa está en TODA referencia (también en subconsultas y uniones),
   aunque la RLS no esté armada, y las columnas no permitidas ni siquiera existen para la
   consulta exterior (`SELECT *` solo ve las visibles).
6. `LIMIT` forzado a `ANALITICA_FILAS_MAX` de la empresa.

Puro (sin base de datos): los tests lo prueban directamente.
"""
from __future__ import annotations
import logging

import re
from dataclasses import dataclass, field
from typing import Optional

from app.services.analitica.catalogo.esquema import Esquema
from app.services.textos_de_salida import texto
from app.core.codigos_de_error import error
from app.services.analitica.ajustes import empresa_valida

#: Capacidad que abre cada sensibilidad (además de `capacidad_requerida` de la columna).
CAPACIDAD_POR_SENSIBILIDAD = {"personal": "analitica.datos_personales", "salarial": "costes.ver"}

_PREFIJOS_DENEGADOS = ("pg_", "lo_", "dblink", "read_", "sqlite_", "duckdb_", "txid_", "inet_", "current_setting",
                       "set_config", "query", "glob", "getenv", "system", "copy", "load", "install", "attach",
                       "export", "import", "http", "file", "parquet", "csv", "json_execute", "version",
                       "current_user", "session_user", "current_role", "user", "nextval", "setval", "currval",
                       "make_", "sleep", "benchmark")
#: Funciones que sqlglot no tipa y se admiten (todas de cálculo puro).
_ANONIMAS_PERMITIDAS = frozenset({
    "date_part", "to_char", "date_trunc", "round", "nullif", "greatest", "least", "abs", "ceil", "ceiling",
    "floor", "ln", "log", "power", "sqrt", "lower", "upper", "trim", "length", "substr", "substring", "concat",
    "strftime", "printf", "median", "mode", "stddev", "stddev_samp", "stddev_pop", "variance", "var_samp",
    "string_agg", "date_diff", "datediff", "age", "coalesce", "ifnull", "iif", "percentile_cont",
    "percentile_disc", "count_if", "bool_or", "bool_and", "extract", "justify_days", "to_date", "date",
})
_MAX_LONGITUD = 20000
_COMENTARIO = re.compile(r"--|/\*|\*/|#")


def _rechazo(motivo: str, codigo: str = "analitica_sql_rechazado", **datos):
    if codigo == "analitica_sql_rechazado":
        return error(422, codigo, motivo=motivo)
    return error(422 if codigo != "analitica_columna_no_permitida" else 403, codigo, **datos)


@dataclass(frozen=True)
class VistaPermitida:
    entidad: str
    columnas_visibles: tuple[str, ...]
    #: columna -> motivo (`oculta`, `personal`, `salarial`, `capacidad:<x>`).
    columnas_denegadas: dict = field(default_factory=dict)
    #: (columna, valores) que acotan las filas a quien pregunta; None = toda la empresa.
    alcance: Optional[tuple[str, tuple[str, ...]]] = None
    #: RGPD (PENDIENTE 7b): (columna de persona, ids fuera de la finalidad, excluir la fila). La fila se excluye si la
    #: entidad ES la persona (su columna de persona es su `id`); si no, la referencia a la persona sale vacía y la
    #: cifra de negocio se mantiene (`app/services/rgpd_tratamiento.py`).
    rgpd: Optional[tuple[str, tuple[str, ...], bool]] = None


@dataclass(frozen=True)
class ContextoPolitica:
    org_id: str
    vistas: dict          # vista -> VistaPermitida
    filas_max: int = 5000
    #: vistas activas que quedan fuera del alcance de quien pregunta (para el motivo).
    fuera_de_alcance: dict = field(default_factory=dict)   # vista -> entidad

    def visibles(self) -> dict:
        """vista -> columnas que quien pregunta puede ver (para que el compilador elija las legibles)."""
        return {v: {c.lower() for c in p.columnas_visibles} for v, p in self.vistas.items()}


@dataclass
class SqlSeguro:
    sql: str
    vistas: list[str]
    entidades: list[str]
    limite: int


@dataclass(frozen=True)
class Alcance:
    """Qué filas ve quien pregunta dentro de su empresa (docs/MOTOR_ANALITICO.md §5)."""
    total: bool = True
    proyectos: tuple[str, ...] = ()
    usuario_id: Optional[str] = None
    #: Personas fuera de la analítica (limitación art. 18 o consentimiento retirado; `rgpd_tratamiento`).
    excluidos: tuple[str, ...] = ()

    def como_dict(self) -> dict:
        rgpd = {"personas_excluidas": len(self.excluidos)} if self.excluidos else {}
        if self.total:
            return {"tipo": "empresa", **rgpd}
        return {"tipo": "propio", "proyectos": len(self.proyectos), "usuario": self.usuario_id, **rgpd}


def _rgpd_de(entidad, alcance: "Alcance") -> Optional[tuple[str, tuple[str, ...], bool]]:
    """RGPD (PENDIENTE 7b) de una vista: (columna de persona, ids fuera, excluir la fila) o None."""
    if not alcance.excluidos or not entidad.columna_usuario:
        return None
    return (entidad.columna_usuario, tuple(alcance.excluidos), entidad.columna_usuario.lower() == "id")


def _columnas_con_rgpd(permitida: "VistaPermitida"):
    """Columnas de la subconsulta y condición para EXCLUIR la fila (None si la fila se queda).

    Si la vista es la persona, la fila sale fuera; si solo la referencia, esa columna sale vacía (NULL) y la cifra
    de negocio se mantiene.
    """
    # import tardío: sqlglot no se carga al arrancar
    from sqlglot import exp
    columnas = [exp.column(c) for c in permitida.columnas_visibles]
    if permitida.rgpd is None:
        return columnas, None
    col_rgpd, ids_rgpd, excluir_fila = permitida.rgpd
    fuera = exp.column(col_rgpd).isin(*[exp.Literal.string(str(v)) for v in ids_rgpd])
    if excluir_fila:
        return columnas, fuera
    return [exp.alias_(exp.Case(ifs=[exp.If(this=fuera.copy(), true=exp.Null())], default=exp.column(c)), c)
            if c.lower() == col_rgpd.lower() else exp.column(c)
            for c in permitida.columnas_visibles], None


def _sin_las_filas_fuera(interior, fuera):
    """La subconsulta sin las filas de las personas fuera (tal cual si `fuera` es None)."""
    if fuera is None:
        return interior
    # import tardío: sqlglot no se carga al arrancar
    from sqlglot import exp
    return interior.where(exp.Not(this=exp.Paren(this=fuera)))


def contexto_de(esquema: Esquema, org_id: str, capacidades: set, alcance: Alcance, filas_max: int) -> ContextoPolitica:
    """Qué vistas, columnas y filas puede tocar quien pregunta."""
    vistas, fuera = {}, {}
    for e in esquema.activas():
        visibles, denegadas = [], {}
        for c in e.columnas:
            motivo = None
            if not c.visible:
                motivo = "oculta"
            elif c.sensibilidad in CAPACIDAD_POR_SENSIBILIDAD and \
                    CAPACIDAD_POR_SENSIBILIDAD[c.sensibilidad] not in capacidades:
                motivo = c.sensibilidad
            elif c.capacidad_requerida and c.capacidad_requerida not in capacidades:
                motivo = f"capacidad:{c.capacidad_requerida}"
            if motivo:
                denegadas[c.nombre.lower()] = motivo
            else:
                visibles.append(c.nombre)
        acota = None
        if not alcance.total:
            if e.columna_proyecto:
                acota = (e.columna_proyecto, tuple(alcance.proyectos))
            elif e.columna_usuario and alcance.usuario_id:
                acota = (e.columna_usuario, (alcance.usuario_id,))
            else:
                fuera[e.vista.lower()] = e.clave
                continue
        vistas[e.vista.lower()] = VistaPermitida(e.clave, tuple(visibles), denegadas, acota, _rgpd_de(e, alcance))
    return ContextoPolitica(org_id, vistas, max(1, int(filas_max)), fuera)


# ── Validación y reescritura ─────────────────────────────────────────────────

def _tipos_denegados(exp) -> tuple:
    nombres = ("Insert", "Update", "Delete", "Create", "Drop", "Alter", "AlterTable", "AlterColumn", "Command",
               "Merge", "Copy", "Set", "SetItem", "Pragma", "Transaction", "Commit", "Rollback", "Into", "Lock",
               "Use", "Describe", "LoadData", "Grant", "Revoke", "Attach", "Detach", "Install", "Analyze",
               "Lateral", "Unnest", "Kill", "Show", "TruncateTable", "Refresh", "Cache", "Uncache")
    return tuple(t for t in (getattr(exp, n, None) for n in nombres) if isinstance(t, type))


def _nombre_de_funcion(exp, f) -> str:
    if isinstance(f, exp.Anonymous):
        return str(f.name or "").lower()
    try:
        return str(f.sql_name()).lower()
    except Exception:
        logging.getLogger(__name__).debug("_nombre_de_funcion: excepcion ignorada", exc_info=True)
        return type(f).__name__.lower()


def _limite_literal(exp, nodo) -> Optional[int]:
    if nodo is None:
        return None
    if isinstance(nodo, exp.Limit):
        valor = nodo.args.get("expression") or nodo.args.get("this")
    else:
        valor = nodo   # FETCH FIRST u otra forma: se sustituye por LIMIT
    if isinstance(valor, exp.Literal) and not valor.is_string:
        try:
            return int(valor.this)
        except (TypeError, ValueError):
            return None
    return None


def _select_que_contiene(exp, nodo):
    actual = nodo.parent
    while actual is not None and not isinstance(actual, exp.Select):
        actual = actual.parent
    return actual


def _tablas_de_select(exp, select) -> list:
    """Fuentes directas (FROM y JOIN) de un SELECT, sin bajar a subconsultas."""
    salida = []
    desde = select.args.get("from_") or select.args.get("from")   # sqlglot ≥ 26 la llama `from_`
    fuentes = [desde.this] if desde is not None and desde.this is not None else []
    fuentes += [j.this for j in select.args.get("joins") or []]
    for f in fuentes:
        if isinstance(f, exp.Table):
            salida.append(f)
    return salida


def _texto_admitido(sql: str) -> str:
    """El SQL sin espacios ni `;` finales; rechaza el vacío, el demasiado largo y el que trae comentarios."""
    crudo = (sql or "").strip().rstrip(";").strip()
    if not crudo:
        raise _rechazo(texto("sql.rechazo.vacia"), "analitica_sql_no_valido", motivo=texto("sql.rechazo.vacia"))
    if len(crudo) > _MAX_LONGITUD:
        raise _rechazo(texto("sql.rechazo.larga", n=_MAX_LONGITUD))
    if _COMENTARIO.search(crudo):
        raise _rechazo(texto("sql.rechazo.comentarios"))
    return crudo


def _sentencia_de_lectura(sqlglot, exp, crudo: str, lectura: str):
    """El árbol de la ÚNICA sentencia, que tiene que ser un SELECT o una unión/intersección/diferencia de SELECT."""
    try:
        arboles = [a for a in sqlglot.parse(crudo, read=lectura) if a is not None]
    except Exception as exc:  # sin árbol no se ejecuta nada
        from app.core.codigos_de_error import error
        raise error(422, "analitica_sql_no_valido", motivo=str(exc)[:300]) from exc
    if len(arboles) != 1:
        raise _rechazo(texto("sql.rechazo.una_sentencia"))
    raiz = arboles[0]
    operaciones = tuple(t for t in (getattr(exp, n, None) for n in ("Union", "Intersect", "Except")) if t)
    if not isinstance(raiz, (exp.Select, *operaciones)):
        raise _rechazo(texto("sql.rechazo.solo_lectura", tipo=type(raiz).__name__))
    return raiz


def _comprobar_funcion(exp, nodo) -> None:
    """Funciones: fuera las de la lista de denegación por prefijo y las no tipadas que no estén en la lista blanca."""
    nombre = _nombre_de_funcion(exp, nodo)
    if nombre.startswith(_PREFIJOS_DENEGADOS):
        raise _rechazo(texto("sql.rechazo.funcion", funcion=nombre))
    if isinstance(nodo, exp.Anonymous) and nombre not in _ANONIMAS_PERMITIDAS:
        raise _rechazo(texto("sql.rechazo.funcion", funcion=nombre))


def _comprobar_nodos(exp, raiz) -> None:
    """Recorre todo el árbol: operaciones denegadas, comentarios y funciones, por ese orden en cada nodo."""
    denegados = _tipos_denegados(exp)
    for nodo in raiz.walk():
        nodo = nodo[0] if isinstance(nodo, tuple) else nodo
        if denegados and isinstance(nodo, denegados):
            raise _rechazo(texto("sql.rechazo.operacion", tipo=type(nodo).__name__))
        if getattr(nodo, "comments", None):
            raise _rechazo(texto("sql.rechazo.comentarios"))
        if isinstance(nodo, exp.Func):
            _comprobar_funcion(exp, nodo)


def _ctes_admitidas(exp, raiz, contexto: ContextoPolitica) -> set:
    """Nombres de las CTE de la consulta; ninguna puede llamarse como una vista (taparía su filtro)."""
    ctes = {str(c.alias_or_name).lower() for c in raiz.find_all(exp.CTE)}
    for c in ctes:
        if c in contexto.vistas or c in contexto.fuera_de_alcance or c.startswith("ana_v_"):
            raise _rechazo(texto("sql.rechazo.cte", nombre=c))
    return ctes


def _vista_de_tabla(exp, t, contexto: ContextoPolitica, ctes: set) -> Optional[str]:
    """La vista permitida a la que apunta la tabla `t`; None si es una CTE de la consulta. Rechaza lo demás."""
    if not isinstance(t.this, exp.Identifier):
        raise _rechazo(texto("sql.rechazo.solo_vistas"))
    if t.args.get("db") is not None or t.args.get("catalog") is not None:
        raise _rechazo(texto("sql.rechazo.esquemas"))
    nombre = str(t.name).lower()
    if nombre in ctes:
        return None
    if nombre in contexto.fuera_de_alcance:
        raise _rechazo("", "analitica_fuera_de_alcance", entidad=contexto.fuera_de_alcance[nombre])
    if nombre not in contexto.vistas:
        raise _rechazo("", "analitica_vista_no_permitida", vista=nombre)
    return nombre


def _referencias_a_vistas(exp, raiz, contexto: ContextoPolitica, ctes: set) -> list:
    """[(tabla, vista)] de cada referencia a una vista permitida; al menos una."""
    referencias = []
    for t in list(raiz.find_all(exp.Table)):
        nombre = _vista_de_tabla(exp, t, contexto, ctes)
        if nombre is not None:
            referencias.append((t, nombre))
    if not referencias:
        raise _rechazo(texto("sql.rechazo.sin_vistas"))
    return referencias


def _comprobar_columna_calificada(permitida: VistaPermitida, nombre: str) -> None:
    if nombre in permitida.columnas_denegadas:
        raise _rechazo("", "analitica_columna_no_permitida", columna=nombre, entidad=permitida.entidad)
    if nombre not in {c.lower() for c in permitida.columnas_visibles} and nombre != "organization_id":
        raise _rechazo(texto("sql.rechazo.columna", entidad=permitida.entidad, columna=nombre))


def _comprobar_columna_sin_calificar(exp, col, nombre: str, contexto: ContextoPolitica, alias_a_vista: dict) -> None:
    """Sin calificador: se rechaza si alguna vista del SELECT la deniega y ninguna la deja ver."""
    select = _select_que_contiene(exp, col)
    en_ambito = [alias_a_vista.get(str(t.alias_or_name).lower()) for t in
                 (_tablas_de_select(exp, select) if select is not None else [])]
    en_ambito = [contexto.vistas[v] for v in en_ambito if v]
    if not en_ambito:
        return
    visible = any(nombre in {c.lower() for c in p.columnas_visibles} for p in en_ambito)
    denegada = next((p for p in en_ambito if nombre in p.columnas_denegadas), None)
    if denegada is not None and not visible:
        raise _rechazo("", "analitica_columna_no_permitida", columna=nombre, entidad=denegada.entidad)


def _comprobar_columnas(exp, raiz, contexto: ContextoPolitica, referencias: list) -> None:
    alias_a_vista = {str(t.alias_or_name).lower(): v for t, v in referencias}
    for col in raiz.find_all(exp.Column):
        nombre = str(col.name or "").lower()
        if not nombre or isinstance(col.this, exp.Star):
            continue
        calificador = str(col.table or "").lower()
        if not calificador:
            _comprobar_columna_sin_calificar(exp, col, nombre, contexto, alias_a_vista)
            continue
        vista = alias_a_vista.get(calificador)
        if vista is None:
            continue   # columna de una CTE o subconsulta: se valida dentro de ella
        _comprobar_columna_calificada(contexto.vistas[vista], nombre)


def _subconsulta_segura(exp, permitida: VistaPermitida, vista: str, org: str):
    """`SELECT <visibles> FROM vista WHERE organization_id = '<empresa>' [AND alcance] [sin personas fuera]`."""
    columnas, fuera_rgpd = _columnas_con_rgpd(permitida)
    if "organization_id" not in {c.lower() for c in permitida.columnas_visibles}:
        columnas.append(exp.column("organization_id"))
    interior = exp.select(*columnas).from_(exp.to_table(vista)).where(
        exp.column("organization_id").eq(exp.Literal.string(org)))
    if permitida.alcance is not None:
        col_alcance, valores = permitida.alcance
        if valores:
            interior = interior.where(exp.column(col_alcance).isin(*[exp.Literal.string(str(v)) for v in valores]))
        else:
            interior = interior.where(exp.EQ(this=exp.Literal.number(1), expression=exp.Literal.number(0)))
    return _sin_las_filas_fuera(interior, fuera_rgpd)


def _forzar_limite(exp, raiz, filas_max: int):
    """(raíz, límite): el LIMIT literal de la consulta si cabe en `filas_max`; si no, `filas_max`."""
    limite = filas_max
    if not isinstance(raiz, exp.Select):
        envuelta = exp.select("*").from_(exp.Subquery(this=raiz, alias=exp.TableAlias(this=exp.to_identifier("_r"))))
        return envuelta.limit(limite), limite
    actual = _limite_literal(exp, raiz.args.get("limit"))
    if actual is not None and 0 <= actual <= limite:
        return raiz, actual
    return raiz.limit(limite), limite


def aplicar(sql: str, contexto: ContextoPolitica, *, lectura: str = "postgres",
            escritura: Optional[str] = None) -> SqlSeguro:
    """Valida y reescribe `sql`. Lanza 422/403 con el motivo si algo no se admite."""
    # import tardío: sqlglot no se carga al arrancar
    import sqlglot
    # import tardío: sqlglot no se carga al arrancar
    from sqlglot import exp

    escritura = escritura or lectura
    org = empresa_valida(contexto.org_id)
    crudo = _texto_admitido(sql)
    raiz = _sentencia_de_lectura(sqlglot, exp, crudo, lectura)
    _comprobar_nodos(exp, raiz)
    ctes = _ctes_admitidas(exp, raiz, contexto)
    referencias = _referencias_a_vistas(exp, raiz, contexto, ctes)
    _comprobar_columnas(exp, raiz, contexto, referencias)

    # Reescritura: cada referencia a una vista, envuelta con el filtro de empresa y alcance.
    for t, vista in referencias:
        interior = _subconsulta_segura(exp, contexto.vistas[vista], vista, org)
        alias = str(t.alias_or_name)
        t.replace(exp.Subquery(this=interior, alias=exp.TableAlias(this=exp.to_identifier(alias))))

    raiz, limite = _forzar_limite(exp, raiz, contexto.filas_max)
    vistas = sorted({v for _, v in referencias})
    return SqlSeguro(sql=raiz.sql(dialect=escritura), vistas=vistas,
                     entidades=sorted({contexto.vistas[v].entidad for v in vistas}), limite=limite)
