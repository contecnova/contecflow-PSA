"""
session.py — Configuración de base de datos con soporte dual SQLite / PostgreSQL.

- SQLite:     DATABASE_URL no definida, o empieza por sqlite:///  → desarrollo local
- PostgreSQL: DATABASE_URL=postgresql://user:pass@host:5432/dbname → producción

Para migrar datos de SQLite a PostgreSQL:
  python -m app.db.migrate_to_pg
"""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Mapper, sessionmaker, Session
from typing import Generator, Optional
from app.core.config import settings
from app.db import contexto_de_tenant as _ctx
import logging
import threading
from app.core.codigos_de_error import error
from app.db.base import Base
from app.db.empresa_obligatoria import empresa_deducida, exigir_empresa
from fastapi import Depends as _Depends
from sqlalchemy import Table, and_, false, false as sql_false, inspect as _inspeccionar, or_, select
from sqlalchemy.sql import Select, visitors

logger = logging.getLogger(__name__)


def _extract_model_class(entity):
    """Return the ORM mapped class from an entity (class, InstrumentedAttribute, etc.)."""
    if isinstance(entity, type):
        return entity
    # InstrumentedAttribute e.g. Project.id, Project.name
    if hasattr(entity, "class_"):
        return entity.class_
    # Label / AnnotatedColumn
    if hasattr(entity, "property") and hasattr(entity.property, "parent"):
        try:
            return entity.property.parent.class_
        except Exception:  # motivo: deteccion opcional de empresa/modelo: se continua sin ella
            logger.debug("_extract_model_class: fallo best-effort ignorado", exc_info=True)
    return None


# `TenantIsolationError` vive en `contexto_de_tenant` (que la lanza y que esta
# sesión importa): así no hay import diferido de vuelta. Se reexporta aquí.
from app.db.contexto_de_tenant import TenantIsolationError


def _is_tenant_exempt(model) -> bool:
    """¿Está el modelo exento del filtro automático, de forma declarada?

    La exención se declara en el propio modelo con ``_tenant_exempt = True`` (ver
    app/models/mfa.py::Organization), no aquí, para que se vea al leerlo. Un
    modelo al que simplemente le falte la columna de tenant NO está exento: eso
    era el fail-open que este cambio elimina.
    """
    return getattr(model, "_tenant_exempt", False) is True


def _miembros_de(model, org_id):
    """Usuarios de la empresa: los de su ficha y los que tienen pertenencia en ella.

    Revision multitenant 2026-11: con varias empresas por usuario, filtrar solo
    por `users.organization_id` escondia en la empresa activa a sus miembros
    de otra ficha (y al propio usuario, al recargarlo tras un commit).
    """
    # import tardío: ciclo con app.models.user
    from app.models.user import UserOrganizationMembership
    return or_(
        model.organization_id == org_id,
        model.id.in_(select(UserOrganizationMembership.user_id)
                     .where(UserOrganizationMembership.organization_id == org_id)),
    )


def _tenant_filter_for_model(query, model, org_id):
    """Inject tenant isolation filter into *query* for the given *model*.

    Precedence:
    1. Model has ``organization_id`` column directly → filter by it.
    2. Model has ``org_id`` column → filter by it.
    3. Model declares ``_tenant_exempt = True`` → pasa sin filtrar, con motivo.
    4. Nada de lo anterior → ``TenantIsolationError`` (fail-closed).

    Auditoría 22-11-2026 (01 §4): se retiran las vías por ``project_id``,
    ``user_id`` y ``actor_id``. Ningún modelo llegaba a ellas (de 537: 525 con
    ``organization_id``, 11 con ``org_id`` y 1 exento) y filtraban por la empresa
    de FICHA del usuario, que ya no es la semántica vigente: un modelo nuevo sin
    columna de empresa debe fallar en cerrado, no colarse por ahí.

    El último paso antes era "devolver la consulta sin filtrar, más seguro que
    petar". No lo era: convertía cada modelo nuevo sin columna de tenant en una
    fuga entre clientes que ninguna prueba detectaba.
    """
    if org_id is None:
        return query

    if hasattr(model, "organization_id"):
        if getattr(model, "_tenant_filter_members", False):
            return query.filter(_miembros_de(model, org_id))
        # Some models (e.g. AppSetting) mark themselves to also include
        # global (org_id IS NULL) rows alongside tenant-specific ones.
        if getattr(model, "_tenant_filter_include_global", False):
            return query.filter(
                or_(model.organization_id == org_id, model.organization_id.is_(None))
            )
        return query.filter(model.organization_id == org_id)

    if hasattr(model, "org_id"):
        return query.filter(model.org_id == org_id)

    if _is_tenant_exempt(model):
        return query

    raise TenantIsolationError(
        f"{getattr(model, '__name__', model)} no tiene columna de tenant "
        "(organization_id / org_id) ni declara "
        "_tenant_exempt = True. No se puede aislar por organización: revisa el "
        "modelo antes de consultarlo desde una petición de usuario."
    )


# PENDIENTE 72 (11-12-2026): lo que se deduce del registro de modelos se calculaba en CADA sentencia
# (`Base.registry.mappers` crea un conjunto con los ~1 000 cada vez): medido 3,7 ms por SELECT en `execute`, ~80 ms de
# `GET /alerts`. Se calcula una vez y se olvida cuando SQLAlchemy construye un modelo nuevo (evento de abajo).
_REGISTRO: dict = {}


def _olvidar_registro(*_args) -> None:
    _REGISTRO.clear()


event.listen(Mapper, "after_mapper_constructed", _olvidar_registro)


def _tabla_a_clase():
    """`{tabla: clase}` de todos los modelos (memorizado), o None si no hay registro."""
    mapa = _REGISTRO.get("tabla_a_clase")
    if mapa is None:
        try:
            from app.db.base import Base
            mapa = {mapper.persist_selectable: mapper.class_ for mapper in Base.registry.mappers}
        except Exception:
            logger.debug("_tabla_a_clase: sin registro", exc_info=True)
            return None
        _REGISTRO["tabla_a_clase"] = mapa
    return mapa


def _extract_models_from_select(stmt):
    """Return ORM model classes referenced by a SA 2.0 Select statement.

    Resolves Table objects from stmt.froms back to their mapped class via
    SA 2.0's public registry API (Base.registry.mappers).
    """

    models: list = []
    seen: set = set()
    try:
        froms = list(stmt.froms)
    except Exception:
        logger.debug("_extract_models_from_select: excepcion ignorada", exc_info=True)
        return models

    if not froms:
        return models

    table_to_class = _tabla_a_clase()
    if table_to_class is None:
        return models

    for from_clause in froms:
        if isinstance(from_clause, Table):
            cls = table_to_class.get(from_clause)
            if cls is not None and cls not in seen:
                seen.add(cls)
                models.append(cls)

    return models


def _tenant_where_for_model(stmt, model, org_id):
    """Inject tenant isolation into a SA 2.0 Select statement via .where().

    Mirrors _tenant_filter_for_model but operates on Select objects instead
    of legacy Query objects — incluida la misma política fail-closed.
    """
    if org_id is None:
        return stmt

    if hasattr(model, "organization_id"):
        if getattr(model, "_tenant_filter_members", False):
            return stmt.where(_miembros_de(model, org_id))
        if getattr(model, "_tenant_filter_include_global", False):
            return stmt.where(or_(model.organization_id == org_id, model.organization_id.is_(None)))
        return stmt.where(model.organization_id == org_id)

    if hasattr(model, "org_id"):
        return stmt.where(model.org_id == org_id)

    if _is_tenant_exempt(model):
        return stmt

    raise TenantIsolationError(
        f"{getattr(model, '__name__', model)} no tiene columna de tenant ni declara "
        "_tenant_exempt = True. No se puede aislar por organización."
    )


class TenantSession(Session):
    """SQLAlchemy session that transparently injects tenant (org) isolation.

    When ``db.info["organization_id"]`` is set the session automatically adds
    WHERE clauses so that every ORM query is scoped to the current tenant.
    Superadmin requests set the value to *None*, which disables filtering and
    allows full cross-tenant visibility.
    """

    def query(self, *entities, **kwargs):
        q = super().query(*entities, **kwargs)

        # Auditoria 2026-08. `bypass_tenant_filter` estaba documentado en la
        # cabecera de `do_orm_execute` como «escape hatch por sesion», y **de las
        # tres capas de aislamiento solo lo respetaba esa**. Es decir: un script
        # de migracion o un trabajo de analitica entre tenants que lo pusiera
        # seguia filtrado por `query()` y por `execute()`, que son justo las dos
        # que usa el codigo normal. Una bandera documentada que no hace lo que
        # dice es peor que no tenerla, porque quien la usa cree que ya esta.
        #
        # Salio arreglando un 500 real: mover un usuario a otra organizacion y
        # releerlo despues. Ver `sin_filtro_de_tenant`, que es la unica forma
        # recomendada de encenderla.
        # Auditoria 22-11-2026: el estado lo decide `contexto_de_tenant.estado`,
        # el mismo para las tres capas y para RLS. `libre` (superadmin,
        # `sin_filtro_de_tenant`, contexto de sistema declarado) no filtra;
        # `sin_contexto` tampoco aqui, pero el escuchador `do_orm_execute` lo
        # cierra o lo avisa al ejecutar (TENANT_SESION_SIN_CONTEXTO).
        if _ctx.estado(self.info) != _ctx.EMPRESA:
            return q

        org_id = self.info.get("organization_id")
        if org_id is None:
            # Regular user with no organisation assigned — block cross-tenant leakage
            # by returning an empty result set instead of bypassing all filters.
            return q.filter(sql_false())

        # Resolve all entities to mapped model classes (handles both class
        # and InstrumentedAttribute patterns, e.g. db.query(Project.id)).
        # Deduplicate so a model appearing multiple times (e.g. self-join) only
        # gets one filter clause, preserving query correctness and performance.
        seen: set = set()
        models: list = []
        for e in entities:
            candidate = _extract_model_class(e)
            if candidate is not None and candidate not in seen:
                seen.add(candidate)
                models.append(candidate)

        if not models:
            return q

        # Apply tenant isolation for every resolved model so that all tables
        # in a multi-entity JOIN are scoped to the current tenant, not just
        # the first one.
        # Fail-closed (auditoría 2026-08, P1-7). Antes esto era
        # `except Exception: logger.debug(...)`, así que si el filtro fallaba para
        # un modelo la consulta seguía SIN filtro de tenant y solo quedaba rastro
        # en un log de nivel debug. Un error propagado es un incidente que se
        # investiga; una consulta sin filtrar es una fuga que nadie ve.
        for model in models:
            q = _tenant_filter_for_model(q, model, org_id)

        return q

    def execute(self, statement, *args, **kwargs):
        """SA 2.0 execute() override — applies tenant isolation to ORM Select statements.

        db.query() intercepts the legacy SA 1.x API; this method covers the
        modern SA 2.0 pattern: db.execute(select(Model).where(...)).
        UPDATE/DELETE masivos: los acota el escuchador `do_orm_execute`
        (auditoria 22-11-2026; antes pasaban sin filtro). SQL a mano: RLS.
        """
        # import tardío: sqlalchemy.sql.dml no se carga al arrancar
        from sqlalchemy.sql.dml import Insert, Update
        # import tardío: sqlalchemy.sql.selectable no se carga al arrancar
        from sqlalchemy.sql.selectable import CompoundSelect
        estado = _ctx.estado(self.info)
        if estado == _ctx.LIBRE:
            return super().execute(statement, *args, **kwargs)
        if isinstance(statement, (Select, CompoundSelect)) and not _es_recarga(kwargs):
            statement = _acotar_lectura(self, statement, estado)
        elif isinstance(statement, (Insert, Update)):
            # PENDIENTE 58: lo que la guarda de escrituras corta en el flush, también en el masivo.
            _vigilar_escritura_masiva(self, statement, args, kwargs, estado)
        return super().execute(statement, *args, **kwargs)


def _acotar_lectura(session, statement, estado):
    """SELECT de una sesión de empresa (o sin contexto) por `execute`: ver `TenantSession.execute`."""
    if estado == _ctx.SIN_CONTEXTO:
        # Las entidades ORM las cierra el escuchador; las tablas Core sin modelo ORM delante, aquí.
        modelos = _modelos_de_tablas_planas(statement)
        if modelos:
            _ctx.sin_contexto(modelos)
        return statement
    org_id = session.info.get("organization_id")
    # Primero las tablas planas, sobre la sentencia tal como llega: el filtro de abajo añade su propia
    # subconsulta (pertenencias de `users`), ya acotada, que no hace falta recorrer ni clonar.
    statement = _acotar_tablas_planas(statement, org_id)
    if isinstance(statement, Select):
        if org_id is None:
            statement = statement.where(sql_false())
        else:
            # Fail-closed, igual que en query(). Ver el comentario de allí.
            for model in _extract_models_from_select(statement):
                statement = _tenant_where_for_model(statement, model, org_id)
    return statement


# ── PENDIENTE 58 (09-12-2026): tablas Core en joins, alias, subconsultas y uniones ──────────────
#
# `execute` solo acotaba las tablas del FROM de primer nivel y el escuchador solo alcanza entidades
# ORM (`with_loader_criteria` no ve una `Table` suelta). Medido en SQLite (sin RLS debajo): un alias
# (`tabla.alias()`), un JOIN Core, una subconsulta, una subconsulta escalar o un EXISTS sobre la tabla
# de un modelo de empresa, y cualquier UNION, devolvían filas de otra empresa. Ahora se recorre la
# sentencia (clonada) y cada tabla de empresa sin ORM delante lleva su condición: en el WHERE de su
# SELECT si es la primera del FROM, o en el ON del JOIN si está a la derecha (así un LEFT JOIN sigue
# siendo LEFT JOIN). Misma semántica que el filtro ORM (estricto, globales, miembros).

def _tabla_plana(desde):
    """El modelo de empresa de una tabla Core (o alias de tabla) sin ORM delante, o None."""
    # import tardío: sqlalchemy.sql.selectable no se carga al arrancar
    from sqlalchemy.sql.selectable import Alias
    base = desde.element if isinstance(desde, Alias) else desde
    if not isinstance(base, Table) or getattr(base, "_annotations", None):
        return None
    return _modelo_con_empresa(base)


_MODELO_CON_EMPRESA: dict = {}


def _modelo_con_empresa(tabla):
    if tabla not in _MODELO_CON_EMPRESA:
        modelo = _modelo_de_tabla(tabla)
        _MODELO_CON_EMPRESA[tabla] = modelo if _tiene_empresa(modelo) else None
    return _MODELO_CON_EMPRESA[tabla]


#: clave de caché de la sentencia → modelos de tablas planas. Medido 09-12-2026: recorrer cada SELECT
#: costaba +0,4 ms por consulta (+19 %); la clave la calcula SQLAlchemy igualmente y queda memorizada en
#: la sentencia, así que la segunda vez es una búsqueda en un dict.
_PLANAS_POR_CLAVE: dict = {}
_PLANAS_MAXIMO = 4096


def _modelos_de_tablas_planas(statement) -> list:
    """Modelos de empresa cuyas tablas aparecen en la sentencia sin ORM delante (columnas incluidas)."""
    try:
        clave = statement._generate_cache_key()
        clave = None if clave is None else clave.key
        hash(clave)
    except Exception:  # sentencia sin clave de caché: se recorre siempre
        logging.getLogger(__name__).debug("session: sentencia sin clave de caché; se recorre sin memo", exc_info=True)
        clave = None
    if clave is not None and clave in _PLANAS_POR_CLAVE:
        return _PLANAS_POR_CLAVE[clave]
    modelos = _recorrer_tablas_planas(statement)
    if clave is not None:
        if len(_PLANAS_POR_CLAVE) >= _PLANAS_MAXIMO:
            _PLANAS_POR_CLAVE.clear()
        _PLANAS_POR_CLAVE[clave] = modelos
    return modelos


def _candidatas(elemento) -> tuple:
    """Lo que puede ser una tabla Core en el FROM. No cuenta la tabla suelta que el ORM guarda en
    `_setup_joins` (`select(A).join(B)`): esa la acota el escuchador y clonarla costaba +0,4 ms."""
    tipo = getattr(elemento, "__visit_name__", "")
    if getattr(elemento, "_annotations", None):
        return ()
    if tipo == "column":
        return (getattr(elemento, "table", None),)
    if tipo == "join":
        return (elemento.left, elemento.right)
    if tipo == "alias":
        return (elemento,)
    if tipo == "select":
        return tuple(getattr(elemento, "_from_obj", ()))
    return ()


def _recorrer_tablas_planas(statement) -> list:
    modelos = []
    for elemento in visitors.iterate(statement):
        for tabla in _candidatas(elemento):
            modelo = _tabla_plana(tabla) if tabla is not None else None
            if modelo is not None and modelo not in modelos:
                modelos.append(modelo)
    return modelos


def _condicion_de_lectura(desde, modelo, org_id):
    if org_id is None:
        return false()
    col = desde.c.organization_id if "organization_id" in desde.c else desde.c.org_id
    if getattr(modelo, "_tenant_filter_members", False):
        # import tardío: ciclo con app.models.user
        from app.models.user import UserOrganizationMembership as _P
        return or_(col == org_id, desde.c.id.in_(select(_P.user_id).where(_P.organization_id == org_id)))
    if getattr(modelo, "_tenant_filter_include_global", False):
        return or_(col == org_id, col.is_(None))
    return col == org_id


def _primera_del_from(desde):
    # import tardío: sqlalchemy.sql.selectable no se carga al arrancar
    from sqlalchemy.sql.selectable import Join
    while isinstance(desde, Join):
        desde = desde.left
    return desde


def _acotar_tablas_planas(statement, org_id):
    """Cada tabla de empresa sin ORM delante, en cualquier nivel de la sentencia, con su condición."""
    if not _modelos_de_tablas_planas(statement):
        return statement   # lo normal (consultas ORM): ni se clona

    def _condicion(desde):
        modelo = _tabla_plana(desde)
        return None if modelo is None else _condicion_de_lectura(desde, modelo, org_id)

    def _en_el_join(join):
        condicion = _condicion(_primera_del_from(join.right))
        if condicion is not None:
            join.onclause = condicion if join.onclause is None else and_(join.onclause, condicion)

    def _en_el_select(select_):
        extra = tuple(c for c in (_condicion(_primera_del_from(f)) for f in select_.get_final_froms())
                      if c is not None)
        if extra:
            select_._where_criteria += extra

    # Las opciones de carga (`with_loader_criteria`, `selectinload`...) no se clonan (no son cláusulas):
    # se apartan durante el recorrido y vuelven intactas a la sentencia acotada.
    opciones = getattr(statement, "_with_options", ())
    if opciones:
        statement = statement._generate()
        statement._with_options = ()
    acotada = visitors.cloned_traverse(statement, {}, {"join": _en_el_join, "select": _en_el_select})
    if opciones:
        acotada._with_options = opciones
    return acotada


# ── PENDIENTE 58: escrituras masivas (INSERT/UPDATE por `execute`) que salen de la empresa ──────
#
# La guarda `_vigilar_escrituras_entre_empresas` corre en el flush; un `insert(...)` o un
# `update(...).values(organization_id=otra)` por `execute` no pasa por el flush. Medido en SQLite: un
# INSERT Core u ORM (una fila, varias o `from_select`) con la empresa de otra se guardaba, y un UPDATE
# masivo movía las filas propias a otra empresa. En una sesión de empresa, un INSERT masivo lleva la
# empresa de la sesión en cada fila y un UPDATE no cambia la columna de empresa a otra (ni a NULL).

_NO_DEMOSTRABLE = object()


def _valor_literal(valor):
    # import tardío: sqlalchemy.sql.elements no se carga al arrancar
    from sqlalchemy.sql.elements import BindParameter, ClauseElement, Null
    if isinstance(valor, BindParameter):
        return valor.effective_value
    if isinstance(valor, Null):
        return None
    if isinstance(valor, ClauseElement):
        return _NO_DEMOSTRABLE   # una expresión o subconsulta: no se puede comprobar antes de ejecutar
    return valor


def _filas_de_la_escritura(statement, args, kwargs) -> list:
    """Cada fila que escribe la sentencia, como {nombre de columna: valor}."""
    def _normal(fila):
        return {(k if isinstance(k, str) else getattr(k, "key", None) or getattr(k, "name", None)): v
                for k, v in dict(fila).items()}

    base = [_normal(f) for grupo in (getattr(statement, "_multi_values", None) or ()) for f in grupo]
    valores = getattr(statement, "_values", None) or dict(getattr(statement, "_ordered_values", None) or ())
    if not base:
        base = [_normal(valores)]
    parametros = args[0] if args else kwargs.get("params")
    if isinstance(parametros, dict):
        parametros = [parametros]
    if parametros:
        base = [{**fila, **_normal(p)} for fila in base for p in parametros]
    return base


def _vigilar_escritura_masiva(session, statement, args, kwargs, estado) -> None:
    # import tardío: sqlalchemy.sql.dml no se carga al arrancar
    from sqlalchemy.sql.dml import Insert
    tabla = getattr(statement, "table", None)
    if tabla is None:
        return
    tabla = tabla._deannotate() if hasattr(tabla, "_deannotate") else tabla
    modelo = _modelo_con_empresa(tabla)
    if modelo is None or tabla.name in ESCRITURA_ENTRE_EMPRESAS_PERMITIDA:
        return
    es_alta = isinstance(statement, Insert)
    if estado == _ctx.SIN_CONTEXTO:
        if es_alta:   # el UPDATE sin contexto ya lo cierra el escuchador
            _ctx.sin_contexto([modelo])
        return
    org = str(session.info.get("organization_id") or "")
    col = "organization_id" if "organization_id" in tabla.c else "org_id"
    if es_alta and getattr(statement, "select", None) is not None:
        raise TenantIsolationError(f"INSERT ... SELECT en {tabla.name} desde una sesión de empresa: la empresa de "
                                   "cada fila no se puede comprobar. Escribe las filas o usa `con_empresa`.")
    for fila in _filas_de_la_escritura(statement, args, kwargs):
        if col not in fila and not es_alta:
            continue
        valor = _valor_literal(fila.get(col))
        if valor is _NO_DEMOSTRABLE or valor is None or str(valor) != org:
            raise TenantIsolationError(
                f"Escritura masiva fuera de la empresa: {'INSERT' if es_alta else 'UPDATE'} en {tabla.name} con "
                f"{col}={'(expresión)' if valor is _NO_DEMOSTRABLE else valor} desde una sesión de la empresa "
                f"{org or '(ninguna)'}. Cada fila lleva la empresa de la sesión; si es a propósito, `con_empresa`.")


#: Marca en `InstanceState.info` de los objetos que la propia sesión insertó (PENDIENTE 58).
_ESCRITO_POR_LA_SESION = "contecflow_escrito_por_la_sesion"


def _recarga_de_lo_cargado(estado_del_objeto) -> bool:
    """¿El objeto que se recarga lo trajo la base por una consulta (`runid`) o lo insertó la sesión?

    PENDIENTE 58: un objeto fabricado a mano con el id de otra empresa (`make_transient_to_detached` +
    `add`) y luego `refresh` o un atributo caducado se recargaba sin filtro: lectura entre empresas.
    """
    if estado_del_objeto is None:
        return False
    return estado_del_objeto.runid is not None or bool(estado_del_objeto.info.get(_ESCRITO_POR_LA_SESION))


def _es_recarga(kwargs) -> bool:
    """¿Es la recarga de un objeto que YA está en la sesión (atributos caducados tras un commit, o
    `refresh`)? Se cargó antes con el filtro puesto; volver a filtrarla no aísla nada más.

    02-12-2026: es la misma excepción que el escuchador `do_orm_execute` (`is_column_load`), que
    aquí faltaba. Sin ella, un superadmin con empresa elegida (su ficha es de otra empresa) o un
    usuario con pertenencia recargado por `execute` tras el `commit` daba `ObjectDeletedError`
    (500) con la operación ya hecha: p. ej. dar un acceso al portal en la empresa elegida.
    09-12-2026 (PENDIENTE 58): solo si el objeto lo cargó la base o lo insertó la sesión.
    """
    opciones = kwargs.get("execution_options") or {}
    carga = opciones.get("_sa_orm_load_options") if hasattr(opciones, "get") else None
    return _recarga_de_lo_cargado(getattr(carga, "_refresh_state", None))


def _recarga_legitima(execute_state) -> bool:
    """`is_column_load` del escuchador, con la misma condición que `_es_recarga`."""
    if not execute_state.is_column_load:
        return False
    return _recarga_de_lo_cargado(getattr(execute_state.load_options, "_refresh_state", None))


_url = settings.DATABASE_URL
_is_sqlite = _url.startswith("sqlite")

from app.db import tiempos_limite as _tiempos_limite


def _nombre_de_conexion(nombre: str) -> dict:
    """`connect_args` con el `application_name` de PostgreSQL (máx. 63 bytes); vacío si no hay nombre."""
    nombre = (nombre or "").strip()[:63]
    return {"application_name": nombre} if nombre else {}

# ── Opciones según motor ───────────────────────────────────────────────────────
if _is_sqlite:
    engine = create_engine(
        _url,
        connect_args={"check_same_thread": False},
        # Sin DB_POOL_*: SQLite solo queda para los tests (02-12-2026) y la de memoria usa un pool
        # (SingletonThreadPool) que no admite pool_size/max_overflow/pool_timeout.
        echo=False,
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.execute("PRAGMA cache_size=-64000")
        cur.execute("PRAGMA temp_store=MEMORY")
        cur.execute("PRAGMA mmap_size=268435456")
        cur.execute("PRAGMA busy_timeout=10000")
        cur.close()

else:
    # PostgreSQL — pool optimizado para producción
    engine = create_engine(
        _url,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        pool_pre_ping=True,       # reconecta automáticamente si la conexión muere
        pool_recycle=settings.DB_POOL_RECYCLE,
        # PENDIENTE 55: quién es cada conexión en pg_stat_activity (api, worker, beat).
        connect_args=_nombre_de_conexion(settings.DB_APPLICATION_NAME),
        echo=False,
    )
    # PENDIENTE 100: statement_timeout e idle_in_transaction_session_timeout en cada conexión (perfil api/tareas).
    _tiempos_limite.instalar(engine)


_engine_analitica = None
_engine_analitica_replica = None
_engine_analitica_lock = threading.Lock()


def _url_de_replica_analitica() -> str:
    """`ANALITICA_DATABASE_URL` (la suya) o, si no, `DATABASE_READ_URL` (PENDIENTE 79, pieza 8); vacío: ninguna."""
    return (settings.ANALITICA_DATABASE_URL or settings.DATABASE_READ_URL or "").strip()


def motor_de_analitica(*, principal: bool = False):
    """Motor del motor analítico (solo PostgreSQL): pool propio y limitado, y réplica si hay.

    Separado del pool principal para que las consultas pesadas de analítica no agoten las
    conexiones del login y la operativa (incidente 02-12-2026). En SQLite devuelve `engine`.
    PENDIENTE 79 (pieza 8): con réplica (`ANALITICA_DATABASE_URL` o `DATABASE_READ_URL`) la usa
    mientras responda y vaya al día (`DATABASE_READ_MAX_LAG_S`, `app/db/lectura.py`); si no, el
    pool propio en la principal, como sin réplica. `principal=True` salta la réplica.
    """
    global _engine_analitica, _engine_analitica_replica
    if _is_sqlite:
        return engine
    replica = "" if principal else _url_de_replica_analitica()
    if replica:
        # import tardío: ciclo con app.db.lectura
        from app.db import lectura as _lectura
        if _engine_analitica_replica is None:
            with _engine_analitica_lock:
                if _engine_analitica_replica is None:
                    _engine_analitica_replica = _lectura.crear_motor(
                        replica, nombre=f"{settings.DB_APPLICATION_NAME}-analitica",
                        pool_size=settings.ANALITICA_POOL_SIZE, max_overflow=settings.ANALITICA_MAX_OVERFLOW,
                        pool_timeout=settings.ANALITICA_POOL_TIMEOUT)
        if _lectura.disponible(_engine_analitica_replica, "analitica"):
            return _engine_analitica_replica
    if _engine_analitica is None:
        with _engine_analitica_lock:
            if _engine_analitica is None:
                _engine_analitica = create_engine(
                    _url,
                    pool_size=settings.ANALITICA_POOL_SIZE,
                    max_overflow=settings.ANALITICA_MAX_OVERFLOW,
                    pool_timeout=settings.ANALITICA_POOL_TIMEOUT,
                    pool_pre_ping=True,
                    pool_recycle=settings.DB_POOL_RECYCLE,
                    connect_args=_nombre_de_conexion(f"{settings.DB_APPLICATION_NAME}-analitica"),
                    echo=False,
                )
                _tiempos_limite.instalar(_engine_analitica)   # PENDIENTE 100 (su SET LOCAL sigue mandando)
                _contar_consultas(_engine_analitica)
    return _engine_analitica


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=TenantSession)

# 02-12-2026: consultas por petición (registro, aviso y métrica; app/core/consultas_por_peticion.py).
from app.core.consultas_por_peticion import registrar_motor as _contar_consultas
_contar_consultas(engine)


# ── Audit #C5: global tenant isolation via do_orm_execute ─────────────────────
#
# `TenantSession.query()` and `.execute(Select)` already inject org filters for
# the common code paths. The remaining gap is lazy-loaded relationships and any
# raw `session.execute(select(Model))` that bypasses our overrides at runtime
# (e.g. SA internals during refresh).
#
# `do_orm_execute` is SA 2.0's canonical hook for this: it fires for every ORM
# statement and lets us attach `with_loader_criteria` clauses that the SA
# planner applies wherever the model appears (including eager/lazy joins).
#
# Bypass options:
#   • `session.info["is_superadmin"] = True` — already used for superadmin paths.
#   • `session.info["bypass_tenant_filter"] = True` — explicit per-session escape
#     hatch for migration scripts / cross-tenant analytics jobs. Auditoria
#     2026-08: lo respetan **las tres** capas desde entonces; antes solo esta, y
#     `query()`/`execute()` —las que usa el codigo normal— lo ignoraban. Usalo
#     via `sin_filtro_de_tenant(session)`, que lo devuelve al salir.
#   • Set env `TENANT_AUTO_FILTER_GLOBAL=0` to disable the event entirely.
#   • Auditoria 22-11-2026: contexto de sistema DECLARADO, con motivo
#     (`contexto_de_sistema(db, motivo)` o `trabajo_de_sistema(motivo)`; las
#     tareas de Celery lo declaran solas con su nombre). Una sesion sin ninguno
#     de estos ni empresa ya no pasa en silencio: `TENANT_SESION_SIN_CONTEXTO`
#     (`cerrar` | `avisar`). Ver app/db/contexto_de_tenant.py.

from contextlib import contextmanager as _contextmanager
from sqlalchemy import event as _sa_event
from sqlalchemy import false as _sql_false_expr
from sqlalchemy.orm import with_loader_criteria as _with_loader_criteria
from sqlalchemy import inspect as _sa_inspeccionar

_TENANT_AUTO_FILTER_GLOBAL = bool(settings.TENANT_AUTO_FILTER_GLOBAL)


def _iter_tenant_scoped_models():
    """Yield mapped ORM classes that carry an `organization_id` column."""
    try:
        from app.db.base import Base
    except Exception:
        logger.debug("_iter_tenant_scoped_models: excepcion ignorada", exc_info=True)
        return
    for mapper in Base.registry.mappers:
        cls = mapper.class_
        if hasattr(cls, "organization_id"):
            yield cls


def _iter_org_id_models():
    """Modelos cuya columna de tenant se llama `org_id` (sin `organization_id`)."""
    try:
        from app.db.base import Base
    except Exception:
        logger.debug("_iter_org_id_models: excepcion ignorada", exc_info=True)
        return
    for mapper in Base.registry.mappers:
        cls = mapper.class_
        if hasattr(cls, "org_id") and not hasattr(cls, "organization_id") and not _is_tenant_exempt(cls):
            yield cls


# Revisión 2026-11: la misma decisión del filtro, también en la base (RLS).
# Ver app/db/rls.py. En SQLite no hace nada.
from app.db import rls as _rls


@_sa_event.listens_for(TenantSession, "after_begin")
def _rls_transaccion_nueva(session, transaction, connection) -> None:
    session.info.pop("_rls_marca", None)   # `set_config(..., true)` muere con la transacción
    # PENDIENTE 100: una `worker_db_session` dentro de la API lleva los tiempos límite de tareas.
    _tiempos_limite.en_transaccion(session, connection)


@_sa_event.listens_for(TenantSession, "do_orm_execute")
def _rls_antes_de_ejecutar(execute_state) -> None:
    _rls.sincronizar(execute_state.session, libre=_recarga_legitima(execute_state))


@_sa_event.listens_for(TenantSession, "pending_to_persistent")
def _marcar_lo_escrito(session, instance) -> None:
    # PENDIENTE 58: lo insertado por la sesión (pasó la guarda de escrituras) se recarga sin filtro.
    _sa_inspeccionar(instance).info[_ESCRITO_POR_LA_SESION] = True


@_sa_event.listens_for(TenantSession, "before_flush")
def _rls_antes_de_escribir(session, flush_context, instances) -> None:
    _rls.sincronizar(session)


def _modelo_de_tabla(tabla):
    for mapper in Base.registry.mappers:
        if mapper.persist_selectable is tabla:
            return mapper.class_
    return None


def _tiene_empresa(modelo) -> bool:
    return modelo is not None and not _is_tenant_exempt(modelo) and (
        hasattr(modelo, "organization_id") or hasattr(modelo, "org_id"))


def _tablas_de_la_sentencia(statement) -> Optional[set]:
    """Nombres de las tablas que toca la sentencia (FROM, JOIN, subconsultas, alias, columnas sueltas).

    02-12-2026 (rendimiento): el filtro de empresa creaba un `with_loader_criteria` por CADA modelo con empresa
    (~580) en CADA consulta, toque las tablas que toque: 124 ms por consulta frente a 7,6 ms sin filtro (×16),
    y pantallas con cientos de consultas tardaban 40-140 s. Solo hace falta el criterio de las tablas que aparecen:
    el de una tabla ausente nunca se aplicaba. `None` si no se puede saber: entonces se ponen todos (como antes).
    """
    try:
        from sqlalchemy.sql.util import find_tables
        nombres = set()
        for t in find_tables(statement, check_columns=True, include_aliases=True, include_joins=True,
                             include_crud=True):
            base = t
            while getattr(base, "element", None) is not None and not hasattr(base, "schema"):
                base = base.element
            nombre = getattr(base, "name", None)
            if nombre:
                nombres.add(nombre)
        return nombres or None
    except Exception:  # ante la duda, el comportamiento seguro de siempre
        logger.debug("_tablas_de_la_sentencia: no se pudo recorrer", exc_info=True)
        return None


def _toca(model, tablas: Optional[set]) -> bool:
    if tablas is None:
        return True
    return any(getattr(t, "name", None) in tablas for t in model.__mapper__.tables)


# PENDIENTE 72 (11-12-2026): `_criterios_de_empresa` recorría los ~1 000 modelos (y `hasattr` de cada uno) en CADA
# sentencia para quedarse con los de sus tablas: ~1 ms por sentencia, unas 4 por petición, con el GIL tomado. Índice
# tabla → modelos, en el orden del registro, que se olvida al construirse un modelo nuevo (`_REGISTRO`).
def _indice_de_modelos() -> dict:
    """`{"empresa": {tabla: [(pos, modelo)]}, "org_id": {...}}`, memorizado como `_tabla_a_clase`."""
    indice = _REGISTRO.get("indice")
    if indice is None:
        empresa: dict = {}
        org_id: dict = {}
        for destino, modelos in ((empresa, _iter_tenant_scoped_models()), (org_id, _iter_org_id_models())):
            for pos, cls in enumerate(modelos):
                for t in cls.__mapper__.tables:
                    nombre = getattr(t, "name", None)
                    if nombre:
                        destino.setdefault(nombre, []).append((pos, cls))
        indice = {"empresa": empresa, "org_id": org_id}
        if empresa or org_id:
            _REGISTRO["indice"] = indice
    return indice


def _modelos_que_toca(tablas: Optional[set], clase: str, todos) -> list:
    """Los modelos (`clase`: «empresa» u «org_id») de las tablas de la sentencia, en el orden del registro.

    Mismo resultado que `[m for m in todos() if _toca(m, tablas)]`."""
    indice = _indice_de_modelos() if tablas is not None else {}
    if not (indice.get("empresa") or indice.get("org_id")):
        return [m for m in todos() if _toca(m, tablas)]
    vistos = {}
    for nombre in tablas:
        for pos, cls in indice[clase].get(nombre, ()):
            vistos[pos] = cls
    return [vistos[p] for p in sorted(vistos)]


def _modelos_de_empresa_de(execute_state) -> list:
    """Modelos con columna de empresa que toca la sentencia (ORM o Core)."""
    modelos = []
    try:
        modelos = [m.class_ for m in execute_state.all_mappers]
    except Exception:  # motivo: deteccion opcional de empresa/modelo: se continua sin ella
        logger.debug("_modelos_de_empresa_de: sin mappers", exc_info=True)
    tabla = getattr(execute_state.statement, "table", None)
    if tabla is not None:
        modelos.append(_modelo_de_tabla(tabla))
    return [m for m in dict.fromkeys(modelos) if _tiene_empresa(m)]


def _acotar_core(statement, org_id):
    """UPDATE/DELETE Core sobre la tabla de un modelo de empresa: WHERE de su empresa.

    Misma semantica que el filtro ORM (estricto, globales, miembros); sin
    empresa, ninguna fila. Una tabla sin modelo o exenta pasa igual.
    """
    tabla = getattr(statement, "table", None)
    modelo = _modelo_de_tabla(tabla) if tabla is not None else None
    if not _tiene_empresa(modelo):
        return statement
    if org_id is None:
        return statement.where(false())
    col = tabla.c.organization_id if "organization_id" in tabla.c else tabla.c.org_id
    if getattr(modelo, "_tenant_filter_members", False):
        # import tardío: ciclo con app.models.user
        from app.models.user import UserOrganizationMembership as _P
        return statement.where(or_(col == org_id, tabla.c.id.in_(
            select(_P.user_id).where(_P.organization_id == org_id))))
    # 29-11-2026 (revisión multitenant): un UPDATE/DELETE masivo desde una empresa
    # NO alcanza las filas globales (NULL) de los modelos `_tenant_filter_include_global`:
    # se leen en todas las empresas, pero solo el superadmin las cambia (misma regla
    # que `settings_service.catalogos._exigir_propio`). Antes el WHERE era
    # `org = X OR org IS NULL` y una empresa podía borrar o cambiar el catálogo común.
    return statement.where(col == org_id)


if _TENANT_AUTO_FILTER_GLOBAL:

    def _hay_que_acotar(execute_state, es_masivo: bool) -> bool:
        """SELECT y UPDATE/DELETE masivos, salvo recargas de lo ya cargado con filtro."""
        if not (execute_state.is_select or es_masivo):
            return False
        if execute_state.is_select and _recarga_legitima(execute_state):
            # Recarga de atributos caducados de un objeto que YA esta en la
            # sesion (tras un commit, o `refresh`): se cargo antes con el filtro
            # puesto. `db.get` y las consultas nuevas no pasan por aqui.
            return False
        if execute_state.is_select and execute_state.is_relationship_load:
            # Relationship loads already inherit their parent's tenant scope
            # (parent row was filtered when loaded). Skipping avoids double
            # filtering joined-eager loads where the cross-table FK is the
            # legitimate access path.
            return False
        return True

    def _criterio_de_modelo(model, org_id, es_masivo: bool):
        """El criterio de un modelo con `organization_id` (con `org_id` como variable de CIERRE: ver abajo)."""
        if org_id is None:
            return _with_loader_criteria(model, lambda cls: _sql_false_expr(), include_aliases=True)
        # 29-11-2026: en un UPDATE/DELETE masivo, estricto (sin las filas
        # globales): ver `_acotar_core`.
        include_global = getattr(model, "_tenant_filter_include_global", False) and not es_masivo
        if getattr(model, "_tenant_filter_members", False):
            from sqlalchemy import or_ as _or_m, select as _select_m
            # import tardío: ciclo con app.models.user
            from app.models.user import UserOrganizationMembership as _Pertenencia
            return _with_loader_criteria(
                model,
                lambda cls: _or_m(
                    cls.organization_id == org_id,
                    cls.id.in_(_select_m(_Pertenencia.user_id)
                               .where(_Pertenencia.organization_id == org_id)),
                ),
                include_aliases=True,
            )
        if include_global:
            from sqlalchemy import or_ as _or
            return _with_loader_criteria(
                model,
                lambda cls: _or(
                    cls.organization_id == org_id,
                    cls.organization_id.is_(None),
                ),
                include_aliases=True,
            )
        return _with_loader_criteria(model, lambda cls: cls.organization_id == org_id, include_aliases=True)

    def _criterios_de_empresa(statement, org_id, es_masivo: bool) -> list:
        """Un criterio por modelo de empresa que toca la sentencia.

        Auditoria 2026-08 — FUGA ENTRE TENANTS. El criterio se escribia como
        `lambda cls, _org=org_id: cls.organization_id == _org`, metiendo la
        organizacion en un ARGUMENTO POR DEFECTO. El sistema de lambdas de
        SQLAlchemy analiza las **variables de cierre** para convertirlas en
        parametros ligados, pero no los argumentos por defecto: esos se
        evaluan al crear la lambda y quedan cocidos en la sentencia compilada
        que se guarda en la cache del engine, que es de proceso. Con `org_id`
        como variable de cierre, SA lo extrae como parametro y cada sesion
        filtra por la suya. No es un detalle de estilo: es la diferencia entre
        que este control aisle o no.
        """
        criteria_options = []
        tablas = _tablas_de_la_sentencia(statement)
        for model in _modelos_que_toca(tablas, "empresa", _iter_tenant_scoped_models):
            criteria_options.append(_criterio_de_modelo(model, org_id, es_masivo))
        # Revision multitenant 2026-11b: los modelos con `org_id` (seguridad,
        # ABAC, guardarrailes de IA: 11) solo los filtraban `query()` y
        # `execute()`; esta capa —la que cubre lo que se cuela por las otras
        # dos— los ignoraba. Misma regla, estricta.
        for model in _modelos_que_toca(tablas, "org_id", _iter_org_id_models):
            criteria_options.append(
                _with_loader_criteria(
                    model,
                    (lambda cls: _sql_false_expr()) if org_id is None else (lambda cls: cls.org_id == org_id),
                    include_aliases=True,
                )
            )
        return criteria_options

    # PENDIENTE 58 (09-12-2026): en la CLASE, no en `SessionLocal` (como RLS y la guarda de escrituras).
    # Medido: una `TenantSession` de otra fábrica (script, test) no acotaba los UPDATE/DELETE masivos.
    @_sa_event.listens_for(TenantSession, "do_orm_execute")
    def _enforce_tenant_isolation(execute_state) -> None:
        # Auditoria 22-11-2026: SELECT y tambien UPDATE/DELETE masivos
        # (`Query.update/delete`, `update(Modelo)`/`delete(Modelo)`). Antes solo
        # SELECT («INSERT/UPDATE/DELETE carry their own WHERE clauses»): un
        # `query(Imputation).filter(id.in_(ids)).update(...)` con ids de otra
        # empresa los tocaba (informe 02, A12; 234 apariciones del patron en 152
        # ficheros de app/, todas acotadas aqui de una vez).
        es_masivo = execute_state.is_update or execute_state.is_delete
        if not _hay_que_acotar(execute_state, es_masivo):
            return

        session = execute_state.session
        info = getattr(session, "info", {}) or {}

        estado = _ctx.estado(info)
        if estado == _ctx.LIBRE:
            # Superadmin, `sin_filtro_de_tenant` o contexto de sistema declarado.
            return
        if estado == _ctx.SIN_CONTEXTO:
            # Auditoria 22-11-2026 (M8): antes, salida silenciosa. Ahora cierra
            # (`TENANT_SESION_SIN_CONTEXTO=cerrar`) o avisa una vez por sitio.
            modelos = _modelos_de_empresa_de(execute_state)
            if modelos:
                _ctx.sin_contexto(modelos)
            return
        org_id = info.get("organization_id")
        if es_masivo and not execute_state.is_orm_statement:
            # `update(Modelo.__table__)`: sentencia Core, `with_loader_criteria`
            # no la alcanza. Se acota con el WHERE de la propia tabla.
            execute_state.statement = _acotar_core(execute_state.statement, org_id)
            return
        # Regular user with no org → block any data return.
        #
        # Auditoria 2026-08: esta rama NO bloqueaba, reventaba. Pasaba `object`
        # como objetivo de `with_loader_criteria`, y SA recorre
        # `object.__subclasses__()` hasta llamar a `type.__subclasses__()` sin
        # instancia: `TypeError: unbound method type.__subclasses__() needs an
        # argument`. Es decir, un usuario normal sin organizacion —o un simple
        # refresco de atributos antes de que la sesion tenga su
        # `organization_id`— daba un 500 en CUALQUIER consulta ORM en vez de no
        # devolver filas.
        #
        # El bloqueo se hace ahora con el MISMO mecanismo que el filtro normal,
        # un criterio por modelo, y no tocando `execute_state.statement` con un
        # `.where(false())`: las opciones de criterio entran en la clave de la
        # cache de sentencias compiladas de SA y una modificacion directa de la
        # sentencia no, asi que la SQL con `WHERE false` se reutilizaba despues
        # para la misma consulta con organizacion valida y devolvia cero filas.

        # Attach a loader_criteria for every tenant-scoped model. SA filters out
        # criteria whose target class is not in the statement, so the cost is
        # mostly evaluation at plan time, not execution. La organizacion va como
        # variable de CIERRE de cada lambda, nunca como argumento por defecto
        # (fuga entre tenants de 2026-08: ver `_criterios_de_empresa`).
        criteria_options = _criterios_de_empresa(execute_state.statement, org_id, es_masivo)
        if criteria_options:
            execute_state.statement = execute_state.statement.options(*criteria_options)


def get_db() -> Generator[Session, None, None]:
    """
    Yield a synchronous SQLAlchemy session for request-scoped DB access.

    Contecflow uses synchronous SQLAlchemy ORM as its default persistence layer.
    Any endpoint that needs database access must be declared as a regular
    synchronous function (`def`) so that database work runs safely in FastAPI's
    threadpool. Async endpoints are allowed only for non-blocking I/O / event
    streaming; they must not call `get_db()` directly.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


from contextlib import contextmanager


@contextmanager
def worker_db_session() -> Generator[Session, None, None]:
    """Context manager para Celery workers / scripts CLI.

    Garantiza el `db.close()` incluso si la task lanza una excepción no
    capturada (a diferencia de `db = SessionLocal()` + try/finally manual).
    Resuelve audit #29 ("SessionLocal sin context manager en worker.py").

    Uso::

        with worker_db_session() as db:
            do_work(db)

    PENDIENTE 100: la sesión lleva el perfil «tareas» de tiempos límite (`DB_TAREAS_*`) aunque corra en la API.
    """
    db = SessionLocal()
    db.info[_tiempos_limite.MARCA_DE_SESION] = _tiempos_limite.TAREAS
    try:
        yield db
    finally:
        db.close()


def is_postgres() -> bool:
    return not _is_sqlite


# ── Auditoria 2026-08: sellar la organizacion al insertar ─────────────────────
#
# El filtro de tenant es `organization_id == org`, asi que una fila guardada con
# NULL **no la ve su propia organizacion**: solo un superadmin. Y al barrer el
# codigo por AST resulto que **195 de los 376 modelos con esa columna no se
# construyen NUNCA con ella**, en 611 sitios. No es un descuido aislado: es que
# nadie la sella.
#
# Comprobado de punta a punta con dos casos:
#
#   - `performance_service.create_cycle()` -> ciclo con organization_id NULL,
#     y `GET /performance/cycles` devolvia CERO a su propio creador.
#   - `activity_service.notify()` -> notificacion con NULL, y
#     `GET /enterprise/notifications` devolvia CERO al usuario.
#
# En los dos casos sin un solo error en los logs: solo listas vacias, que es
# exactamente lo que no se investiga.
#
# Arreglar 611 construcciones una a una seria perseguir el sintoma. La causa es
# que la organizacion del sujeto de la peticion no llega a la fila, y el sitio
# donde eso se arregla de una vez es el flush.
#
# Lo que este escuchador hace y lo que NO hace:
#
#   · Sella solo objetos NUEVOS cuya `organization_id` sea None. Un valor ya
#     puesto no se toca nunca — un superadmin que crea a proposito en otra
#     organizacion sigue pudiendo.
#   · Solo si la sesion tiene organizacion en `info`, que es lo que pone
#     `get_current_user`. Un job de fondo o un script no la tiene, asi que su
#     comportamiento no cambia: siguen creando NULL como hoy.
#   · NO toca los modelos exentos (`_tenant_exempt`) ni los que declaran
#     `_tenant_filter_include_global`. En estos ultimos —`AppSetting` y los
#     ajustes de proveedor de IA— un NULL significa «valor global del
#     despliegue», y sellarlo lo convertiria en un ajuste de un solo cliente.
#
# Se puede desactivar con `TENANT_AUTO_STAMP_ON_INSERT=0`, igual que el filtro,
# para poder aislar un problema sin tocar codigo.

_TENANT_AUTO_STAMP = bool(settings.TENANT_AUTO_STAMP_ON_INSERT)


@_contextmanager
def sin_filtro_de_tenant(session):
    """Dentro de este bloque, la sesion lee sin el filtro de organizacion.

    Auditoria 2026-08. La cabecera de `do_orm_execute` ya declaraba
    `bypass_tenant_filter` como «escape hatch para scripts de migracion y
    trabajos de analitica entre tenants». Falta un caso que no es ninguno de
    esos dos y que **da un 500 en produccion**:

        PATCH /users/{id}  con `organization_id` de otra organizacion
        -> `db.commit()` mueve al usuario
        -> `db.refresh(user)` no lo encuentra: la sesion sigue en la
           organizacion de quien llamo, y la fila ya no esta ahi
        -> InvalidRequestError: Could not refresh instance '<User>'

    El cambio **queda hecho** —el `commit` ya paso— y quien lo pidio recibe un
    error del servidor. Es el peor final posible: la operacion tuvo efecto y la
    respuesta dice que no.

    No se arregla aflojando el filtro ni quitando el `refresh`: se arregla
    diciendo que **esta lectura concreta es legitimamente de otra
    organizacion**, que es justo lo que este bloque declara. Alcance minimo, y
    se devuelve el valor anterior al salir por si alguien ya lo habia puesto.

    No usarlo para «que no me moleste el filtro». Si una consulta necesita esto
    y no es releer una fila que uno mismo acaba de mover, casi seguro que lo que
    falta es acotar mejor, no saltarse el acotado.
    """
    previo = session.info.get("bypass_tenant_filter")
    session.info["bypass_tenant_filter"] = True
    try:
        yield session
    finally:
        if previo is None:
            session.info.pop("bypass_tenant_filter", None)
        else:
            session.info["bypass_tenant_filter"] = previo


# Auditoria 22-11-2026: los contextos explicitos viven en `contexto_de_tenant`;
# se reexportan aqui, junto a `sin_filtro_de_tenant`.
from app.db.contexto_de_tenant import (  # noqa: F401
    con_empresa, contexto_de_sistema, declarar_sistema, fijar_contexto, trabajo_de_sistema,
)


def publicar_contexto_de_tenant(session, sujeto, *, es_cliente=False) -> None:
    """Pone en `session.info` la organizacion del sujeto de esta peticion.

    Las tres capas de aislamiento de `TenantSession` —`query()`, `execute()` y
    el escuchador `do_orm_execute`— salen por la puerta de atras cuando `info`
    no trae `is_superadmin`. Esa rama existe para los trabajos de fondo y los
    tests («sesion no inicializada»), **no** para una peticion autenticada.

    Auditoria 2026-08 (hallazgo 22). El mismo defecto aparecio tres veces, y
    siempre en el mismo sitio: una sesion creada a mano con `SessionLocal()`
    que nadie inicializaba.

      · el WebSocket del chat de colaboracion;
      · `get_current_client`, de la que cuelgan **41 dependencias** del portal;
      · y las de este arreglo: los dos WebSocket de BI, los dos generadores de
        SSE del chat de IA y los tres WebSocket de notificaciones.

    Tres veces el mismo arreglo escrito a mano es una senal: existe este
    ayudante para que sea **una linea** y para que un test pueda buscarla.

    **Se llama DESPUES de resolver al sujeto**, y eso no es un detalle: la
    consulta que lo busca por id todavia no sabe de que organizacion es, asi
    que tiene que correr sin filtrar. Publicar el contexto antes la dejaria sin
    resultados.
    """
    session.info["organization_id"] = getattr(sujeto, "organization_id", None)
    # Un usuario del portal nunca es superadmin de la plataforma, y su modelo no
    # tiene ese atributo: por eso el parametro, en vez de un `getattr` que
    # devolveria `False` por casualidad y no por decision.
    # 30-11-2026 (multitenant.md §5.1): un superadmin con empresa elegida en la petición
    # (`acceso_de_superadmin.aplicar_a_la_peticion`) sigue en ella en las sesiones que abra
    # la petición (SSE, segundo plano en el mismo proceso), no en `libre`.
    elegida = None if es_cliente else getattr(sujeto, "_empresa_elegida", None)
    # 30-11-2026 (multitenant.md §7.5): un superadmin en una conexión abierta (WebSocket) sin
    # elección vigente (`acceso_de_superadmin.aplicar_a_la_conexion`) queda en «ninguna
    # empresa»: estado `empresa` sin empresa, que no devuelve filas. Nunca `libre`.
    sin_empresa = (not es_cliente) and bool(getattr(sujeto, "_sin_empresa_elegida", False))
    session.info["is_superadmin"] = (
        False if (es_cliente or elegida or sin_empresa)
        else bool(getattr(sujeto, "is_superadmin", False))
    )
    session.info["current_client" if es_cliente else "current_user"] = sujeto
    if not session.info["is_superadmin"]:
        exigir_organizacion_activa(session, session.info["organization_id"])


def publicar_empresa(session, organization_id) -> bool:
    """La ruta anónima ya sabe su empresa (por firma, token o slug): a partir de aquí, filtra.

    Auditoría 22-11-2026 (M8). Es `publicar_contexto_de_tenant` sin sujeto: un
    webhook o un enlace firmado no tienen usuario, tienen empresa. Corta si la
    empresa está desactivada. Sin empresa (filas antiguas) no hace nada y la
    sesión sigue en su contexto de sistema declarado; devuelve si publicó.
    """
    if not organization_id:
        return False
    session.info["organization_id"] = organization_id
    session.info["is_superadmin"] = False
    exigir_organizacion_activa(session, organization_id)
    return True


def sesion_de_sistema(motivo: str):
    """Dependencia FastAPI: la sesión de una ruta ANÓNIMA con su contexto declarado.

    Auditoría 22-11-2026 (M8). Una ruta sin `get_current_user` (webhook,
    formulario público, login, SCIM, WebSocket...) no tiene empresa hasta que
    verifica su credencial propia (firma, token, slug). Esa búsqueda corre entre
    empresas, y se declara con su motivo en vez de pasar «sin contexto» (que con
    `TENANT_SESION_SIN_CONTEXTO=cerrar` lanza `TenantIsolationError`). En cuanto
    la ruta resuelve la empresa, `publicar_contexto_de_tenant`/`con_empresa`
    mandan sobre esto (la sesión pasa a filtrar).

    Uso: ``db: Session = Depends(sesion_de_sistema("webhook:stripe"))``. Se apoya
    en `get_db`, así que la sesión es la misma que la del resto del grafo y los
    `dependency_overrides` de los tests se siguen aplicando.
    """

    if not motivo:
        raise ValueError("sesion_de_sistema necesita un motivo")

    def _sesion_de_sistema(db: Session = _Depends(get_db)):
        with contexto_de_sistema(db, motivo):
            yield db

    _sesion_de_sistema.motivo_de_sistema = motivo  # lo lee tests/test_rutas_anonimas_contexto_2026_11.py
    return _sesion_de_sistema


def exigir_organizacion_activa(session, organization_id) -> None:
    """Corta la peticion si la organizacion esta desactivada.

    Revision 2026-11: desactivar una organizacion solo frenaba el SSO y la
    passkey. El login con contrasena y las sesiones ya abiertas (usuarios,
    claves de API, portal, WebSockets) seguian funcionando.
    """
    if not organization_id:
        return
    if not hasattr(session, "get"):
        return  # dobles de sesion de las pruebas
    # import tardío: ciclo con app.models.mfa
    from app.models.mfa import Organization
    org = session.get(Organization, organization_id)
    if org is not None and not org.is_active:
        # Auditoria 2026-11 (item 36): tambien corre fuera de HTTP (Celery,
        # scripts); `main.py` lo traduce al mismo 403.
        raise error(403, "empresa_desactivada", detail="La organización está desactivada")


def _org_del_registro(session, obj):
    """La organizacion del proyecto o del usuario al que pertenece el registro.

    Auditoria 2026-11: lo que creaba un superadmin (su sesion no lleva
    organizacion) o un job quedaba con `organization_id` NULL, y el filtro de
    tenant lo escondia a todos los demas: una sesion UAT, un documento o una
    encuesta que el cliente nunca veia en el portal.
    """
    # 24-11-2026 (migración 208, `organization_id` obligatorio): cualquier padre
    # con empresa (proyecto, ticket y usuario primero), y el que esté en memoria
    # aunque sea nuevo en este mismo flush. Ver `app/db/empresa_obligatoria.py`.
    return empresa_deducida(session, obj)


def _org_del_superadmin(info) -> Optional[str]:
    sujeto = info.get("current_user")
    if sujeto is not None and getattr(sujeto, "is_superadmin", False):
        return getattr(sujeto, "organization_id", None)
    return None


def _sellar_por_el_registro(session, info: dict) -> None:
    """Sin empresa en la sesión: cada fila nueva sin empresa toma la de su propio registro (padre)."""
    # Dos pasadas: el hijo nuevo hereda del padre nuevo sellado en la primera.
    for obj in list(session.new) * 2:
        cls = type(obj)
        if getattr(cls, "_tenant_exempt", False) or getattr(cls, "_tenant_filter_include_global", False):
            continue
        if not hasattr(cls, "organization_id") or getattr(obj, "organization_id", None) is not None:
            continue
        try:
            # Revisión 2026-11: si no sale del registro, la empresa propia del
            # superadmin que lo crea. Medido: un flujo de aprobación creado por
            # el admin (superadmin) de la empresa quedaba sin empresa y sus
            # usuarios no lo veían. Los jobs (sin sujeto) no cambian.
            derivada = _org_del_registro(session, obj) or _org_del_superadmin(info)
            if derivada:
                obj.organization_id = derivada
        except Exception:  # motivo: deteccion opcional de empresa/modelo: se continua sin ella
            logging.getLogger(__name__).debug("sin organizacion derivable en %s", cls.__name__, exc_info=True)


def _sellar_con_la_de_la_sesion(obj, org_id, sellar_globales: bool) -> None:
    """Pone la empresa de la sesión en una fila nueva sin ella (las globales, solo si `sellar_globales`)."""
    cls = type(obj)
    if getattr(cls, "_tenant_exempt", False):
        return
    if getattr(cls, "_tenant_filter_include_global", False) and not sellar_globales:
        return
    if not hasattr(cls, "organization_id"):
        return
    try:
        if getattr(obj, "organization_id", None) is None:
            obj.organization_id = org_id
    except Exception:
        # Un modelo con `organization_id` como propiedad de solo lectura no
        # debe romper el flush entero.
        logging.getLogger(__name__).debug(
            "no se pudo sellar la organizacion en %s", cls.__name__,
            exc_info=True)


def _sellar_organizacion(session) -> None:
    """Pone la organizacion de la sesion en las filas nuevas que no la traigan.

    Sin organizacion en la sesion (superadmin, jobs), la del proyecto, ticket,
    usuario u otro padre del propio registro.

    24-11-2026 (migración 208): `organization_id` es NOT NULL salvo en
    `TABLAS_SIN_EMPRESA_PERMITIDA`. Lo que siga sin empresa al final corta el
    flush con `fila_sin_empresa` y la tabla (`exigir_empresa`).
    """
    info = getattr(session, "info", {}) or {}
    org_id = info.get("organization_id")
    if org_id is None:
        if info.get("fila_global"):
            # Quien crea declara que quiere filas globales (organizacion NULL):
            # solo valen en las tablas exceptuadas.
            exigir_empresa(session)
            return
        _sellar_por_el_registro(session, info)
        exigir_empresa(session)
        return
    # 29-11-2026 (revisión multitenant): en una sesión de empresa, los modelos con
    # `_tenant_filter_include_global` también se sellan. Antes se saltaban «porque
    # NULL es el valor global»: una empresa que creaba un ajuste o un tipo sin poner
    # la empresa escribía una fila GLOBAL, que leían todas las demás (medido:
    # plantillas del Report Builder, estado del despliegue de cambios, planes de
    # impacto, estadísticas de autorresolución). Una fila global la crea el
    # superadmin (sin empresa en la sesión) o quien lo declara (`fila_global`).
    sellar_globales = _ctx.estado(info) == _ctx.EMPRESA and not info.get("fila_global")
    for obj in session.new:
        _sellar_con_la_de_la_sesion(obj, org_id, sellar_globales)
    exigir_empresa(session)


if _TENANT_AUTO_STAMP:

    @_sa_event.listens_for(SessionLocal, "before_flush")
    def _sellar_organizacion_al_insertar(session, flush_context, instances) -> None:
        _sellar_organizacion(session)


# ── 29-11-2026 (revisión multitenant): ninguna escritura sale de la empresa ───
#
# El filtro acota lo que se LEE. Lo que se ESCRIBE solo lo acotaba RLS en
# Postgres (WITH CHECK), y en SQLite nada: una fila nueva con la empresa de otro
# (un `organization_id` que llega en el cuerpo de la petición) o una fila movida a
# otra empresa se guardaban sin más. Y RLS deja pasar el cambio de una fila
# GLOBAL (NULL) de los catálogos, que su política enseña a todas.
#
# En una sesión de EMPRESA (las de sistema, superadmin y `sin_filtro_de_tenant`
# no pasan por aquí), antes de cada flush:
#
#   · fila nueva con la empresa de OTRO, o fila movida de empresa -> `TenantIsolationError`
#     (lo mismo que RLS rechaza en Postgres, ahora también en SQLite y con mensaje);
#   · fila global (NULL) de un catálogo cambiada o borrada -> 403
#     `valor_sistema_no_editable` (la regla de `settings_service.catalogos`,
#     ahora para todos los modelos).
#
# Para escribir de verdad en otra empresa se dice: `con_empresa(db, otra)`.

#: Tablas en las que una sesión de empresa puede escribir filas de otra empresa, con su motivo.
ESCRITURA_ENTRE_EMPRESAS_PERMITIDA: dict[str, str] = {
    "users": "un admin con pertenencia en varias empresas da de alta o mueve usuarios entre ellas "
             "(`user_service._empresas_permitidas`); la ficha de un miembro puede ser de otra empresa",
    "user_organization_memberships": "las pertenencias que ese admin reparte entre sus empresas "
                                     "(`user_service._sync_user_memberships`)",
}


def _columna_de_empresa(cls) -> Optional[str]:
    if _is_tenant_exempt(cls):
        return None
    if hasattr(cls, "organization_id"):
        return "organization_id"
    if hasattr(cls, "org_id"):
        return "org_id"
    return None


def _exigir_misma_empresa(grupo: str, obj, tabla: str, col: str, valor, historia, org: str) -> None:
    """Fila nueva o movida de empresa: solo a la de la sesión (y no sacada de otra)."""
    if valor is not None and str(valor) != org:
        raise TenantIsolationError(
            f"Escritura fuera de la empresa: {'fila nueva' if grupo == 'new' else 'fila movida'} "
            f"en {tabla} (id {getattr(obj, 'id', '?')}) con {col}={valor} desde una sesión de "
            f"la empresa {org}. Si es a propósito, `con_empresa(db, otra)`.")
    if grupo == "new":
        return
    previo = historia.deleted[0] if historia.deleted else None
    if previo is not None and str(previo) != org:
        raise TenantIsolationError(
            f"Escritura fuera de la empresa: fila de {previo} movida en {tabla} "
            f"(id {getattr(obj, 'id', '?')}) desde una sesión de la empresa {org}.")


def _vigilar_escritura(session, grupo: str, obj, org: str) -> None:
    """Una fila nueva, cambiada o borrada en una sesión de empresa: corta lo que sale de ella."""
    cls = type(obj)
    col = _columna_de_empresa(cls)
    tabla = getattr(getattr(cls, "__table__", None), "name", cls.__name__)
    if col is None or tabla in ESCRITURA_ENTRE_EMPRESAS_PERMITIDA:
        return
    if grupo == "dirty" and not session.is_modified(obj, include_collections=False):
        return
    historia = _inspeccionar(obj).attrs[col].history
    valor = getattr(obj, col, None)
    if grupo == "new" or historia.added:
        _exigir_misma_empresa(grupo, obj, tabla, col, valor, historia, org)
        if grupo == "new":
            return
    # Fila global (NULL) de un catálogo: la leen todas, la cambia solo el superadmin.
    # Una fila de OTRA empresa cambiada o borrada solo llega aquí si se leyó a
    # propósito dentro de `sin_filtro_de_tenant` (sesiones y dispositivos de una
    # persona con pertenencia en varias): es una decisión declarada y no se corta.
    if valor is None and getattr(cls, "_tenant_filter_include_global", False):
        logger.warning("tenant: la empresa %s intenta cambiar la fila global %s de %s",
                       org, getattr(obj, "id", "?"), tabla)
        raise error(403, "valor_sistema_no_editable")


def _vigilar_escrituras_entre_empresas(session) -> None:
    """Corta el flush si una sesión de empresa escribe fuera de ella (ver arriba)."""
    info = getattr(session, "info", None) or {}
    if _ctx.estado(info) != _ctx.EMPRESA:
        return
    org = info.get("organization_id")
    if not org:
        return  # sin empresa no lee nada; las filas nuevas las corta `exigir_empresa`
    org = str(org)
    with session.no_autoflush:
        for grupo, objetos in (("new", session.new), ("dirty", session.dirty), ("deleted", session.deleted)):
            for obj in list(objetos):
                _vigilar_escritura(session, grupo, obj, org)


# En la CLASE (como RLS), no en `SessionLocal`: vale para toda `TenantSession`,
# también las de los tests y los scripts, sin registrarlo en cada fábrica.
@_sa_event.listens_for(TenantSession, "before_flush")
def _vigilar_escrituras_al_guardar(session, flush_context, instances) -> None:
    _vigilar_escrituras_entre_empresas(session)


# PENDIENTE 14 (06-12-2026): la caché corta de rol/GRC/ABAC registra al cargar sus avisos de escritura; se carga con
# la sesión para que un proceso que solo escribe (worker, script) también avise a los demás.
from app.core import cache_de_politicas as _cache_de_politicas  # noqa: F401
