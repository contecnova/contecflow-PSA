"""Maestro único de terceros (01-12-2026, DUPLICADOS.md D-19).

Había tres maestros de terceros y tres evaluaciones colgando de dos de ellos:

| Antes | Ahora |
|---|---|
| `alm_vendors` (fabricante o vendedor de licencias, activos y SaaS de ALM) | Terceros de `subcontractors` con el rol `fabricante` y sus datos (`category`, `support_*`, `account_*`) |
| `subcontractors.alm_vendor_id` (enlace entre los dos maestros) | Una sola fila: el fabricante enlazado se **fusiona** en su subcontrata |
| `cert_entidades.nombre`/`contacto_email`/`web` (empresas colaboradoras de Certificaciones, con enlace opcional) | El tercero (rol `certificacion`); la tabla queda con los atributos del rol (tipo, acreditaciones, notas, activo) |
| `cert_proveedores.nombre` (proveedores críticos de NIS2, con enlace opcional) | Evaluación sobre el tercero (`subcontractor_id` obligatorio) |
| `vendor_scores.vendor_id` → `alm_vendors` | `vendor_scores.subcontractor_id` → `subcontractors` |
| `sw_products.alm_vendor_id` → `alm_vendors` | `sw_products.vendor_id` → `subcontractors` |
| `alm_contracts`/`alm_licenses`/`alm_assets`/`alm_facturas_proveedor.vendor_id` → `alm_vendors` | El mismo `vendor_id` → `subcontractors` |

**Mismos ids.** Un fabricante sin enlace pasa a `subcontractors` con SU id (las claves ajenas de ALM no
cambian). Un fabricante enlazado por `alm_vendor_id` se fusiona en la subcontrata más antigua que lo
enlaza: las claves ajenas que lo apuntaban pasan al id de esa subcontrata (cambio comprobado fila a fila)
y los datos que la subcontrata no tenía se rellenan desde el fabricante (los que sí tenía no se tocan).
Una empresa colaboradora o un proveedor crítico sin enlace se une al tercero de la empresa con el mismo
nombre (sin distinguir mayúsculas; si hay varios, el activo más antiguo) o, si no hay, a un tercero nuevo
(id uuid5 del origen, determinista).

**Nada se pierde.** Cada fila de origen deja en la cadena común `audit_logs` una entrada `MERGE` sobre
`subcontractors` (bloque marcado: `metadata.importado_de`, `id_original`, `bloque`; id uuid5, idempotente)
con la fila original completa en `old_values`, cómo se enlazó (`modo`: fusion | alta | existente |
por_nombre) y qué campos se rellenaron. Se encadena DETRÁS de la cabeza de cada empresa sin reescribir la
cadena (comprueba antes y después). Comprobación fila a fila de los terceros, de cada clave ajena movida,
de cada evaluación y de cada entrada; si algo no cuadra, para (`MigracionNoCuadra`) y **no borra nada**.
Solo entonces borra `alm_vendors`, `subcontractors.alm_vendor_id` y las columnas copiadas.

Deshacer real: recrea `alm_vendors` (fusionados con su id y datos originales; los demás con el id del
tercero), devuelve las claves ajenas (y el id original a las que se fusionaron), vuelve a poner el enlace
`alm_vendor_id`, repone `nombre`/`contacto_email`/`web` desde la copia (o desde el tercero en las filas
nuevas), deja sin enlace lo que no lo tenía, devuelve los campos rellenados que nadie ha cambiado, borra
los terceros creados aquí que nada usa y quita las columnas nuevas. Las entradas de `audit_logs` se quedan
(solo añadir).

RGPD y retención: el tercero es una empresa (el contacto de soporte o de cuenta puede ser dato personal:
lo cubren la supresión y la exportación de la ficha del proveedor, como antes los de ALM). La copia en
`audit_logs` es evidencia de la fusión (fuera de la retención; solo se borra en la purga de la empresa).

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación). Idempotente. Destructiva
(alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md tabla B.2).

Revision ID: 255_terceros_maestro_unico
Revises: 254_riesgo_de_proyecto_unico
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "255_terceros_maestro_unico"
down_revision = "254_riesgo_de_proyecto_unico"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.255")

BLOQUE = revision
_TZ = sa.DateTime(timezone=True)
_ESPACIO = uuid.UUID("5d19e3a0-7c42-4b8e-9f31-255a7e2c19d0")
_CONVENCION = {"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}
_ANTIGUO = datetime(1970, 1, 1, tzinfo=timezone.utc)

TERCEROS = "subcontractors"
FABRICANTES = "alm_vendors"

#: Columnas nuevas de la ficha única (las de `alm_vendors` que la subcontrata no tenía).
COLUMNAS_NUEVAS = (
    ("roles", sa.JSON()),
    ("category", sa.String(20)),
    ("support_email", sa.String(200)),
    ("support_phone", sa.String(50)),
    ("support_url", sa.String(500)),
    ("account_manager", sa.String(200)),
    ("account_number", sa.String(100)),
)
DATOS_DE_FABRICANTE = ("category", "support_email", "support_phone", "support_url", "account_manager",
                       "account_number")
#: Campo de `alm_vendors` → campo del tercero (se rellena si el tercero no lo tiene).
COMUNES = (("tax_id", "vat_number"), ("website", "website"), ("address", "address"), ("country", "country"),
           ("notes", "notes"))
#: Columnas que cambian de nombre al apuntar al tercero.
RENOMBRES = {("sw_products", "alm_vendor_id"): "vendor_id", ("vendor_scores", "vendor_id"): "subcontractor_id"}
CATEGORIAS = ("software", "hardware", "saas", "cloud", "telecom", "consulting", "other")

#: (tabla, rol que da, columnas copiadas → campo del tercero)
EVALUACIONES = (
    ("cert_entidades", "certificacion", (("nombre", "name"), ("contacto_email", "email"), ("web", "website"))),
    ("cert_proveedores", "proveedor", (("nombre", "name"),)),
)


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


# ── Ayudas ────────────────────────────────────────────────────────────────────

def _insp(bind):
    return sa.inspect(bind)


def _tablas(bind) -> set:
    return set(_insp(bind).get_table_names())


def _columnas(bind, tabla) -> set:
    return {c["name"] for c in _insp(bind).get_columns(tabla)}


def _indices(bind, tabla) -> set:
    return {i["name"] for i in _insp(bind).get_indexes(tabla)}


def _es_pg(bind) -> bool:
    return bind.dialect.name == "postgresql"


def _id(tabla: str, id_original) -> str:
    return str(uuid.uuid5(_ESPACIO, f"{tabla}:{id_original}"))


def _json(valor):
    return json.dumps(valor, default=str, sort_keys=True) if valor is not None else None


def _cargar(texto):
    if texto in (None, ""):
        return None
    if isinstance(texto, (dict, list)):
        return texto
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        return texto


def _instante(valor):
    if valor is None:
        return None
    if isinstance(valor, str):
        valor = datetime.fromisoformat(valor)
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


def _valor(v):
    return getattr(v, "value", v)


def _vacio(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def _clave(nombre) -> str:
    return " ".join(str(nombre or "").split()).casefold()


def _filas(bind, tabla):
    return [dict(r) for r in bind.execute(sa.text(f"SELECT * FROM {tabla}")).mappings().all()]  # noqa: S608 - tabla fija


def _roles(valor) -> list:
    r = _cargar(valor)
    return [x for x in r if isinstance(x, str)] if isinstance(r, list) else []


def _serializable(fila: dict) -> dict:
    return {k: (_valor(v).isoformat() if hasattr(_valor(v), "isoformat") else _valor(v)) for k, v in fila.items()}


def _terceros_tabla():
    return sa.table(
        TERCEROS,
        sa.column("id", sa.String), sa.column("organization_id", sa.String), sa.column("code", sa.String),
        sa.column("name", sa.String), sa.column("company", sa.String), sa.column("email", sa.String),
        sa.column("phone", sa.String), sa.column("country", sa.String), sa.column("vat_number", sa.String),
        sa.column("currency", sa.String), sa.column("is_active", sa.Boolean), sa.column("notes", sa.Text),
        sa.column("created_at", _TZ), sa.column("updated_at", _TZ), sa.column("kind", sa.String),
        sa.column("lifecycle_status", sa.String), sa.column("website", sa.String), sa.column("address", sa.Text),
        sa.column("training_enabled", sa.Boolean), sa.column("data_access", sa.Boolean),
        sa.column("roles", sa.JSON), sa.column("category", sa.String), sa.column("support_email", sa.String),
        sa.column("support_phone", sa.String), sa.column("support_url", sa.String),
        sa.column("account_manager", sa.String), sa.column("account_number", sa.String),
    )


def _audit_logs():
    return sa.table(
        "audit_logs",
        sa.column("id", sa.String), sa.column("organization_id", sa.String), sa.column("user_id", sa.String),
        sa.column("user_name", sa.String), sa.column("ip_address", sa.String), sa.column("user_agent", sa.String),
        sa.column("action", sa.String), sa.column("resource", sa.String), sa.column("resource_id", sa.String),
        sa.column("resource_name", sa.String), sa.column("old_values", sa.Text), sa.column("new_values", sa.Text),
        sa.column("metadata", sa.Text), sa.column("created_at", _TZ),
    )


def _cabezas(bind) -> dict:
    filas = bind.execute(sa.text(
        "SELECT a.organization_id, a.seq, a.entry_hash FROM audit_logs a JOIN ("
        " SELECT organization_id AS o, MAX(seq) AS s FROM audit_logs WHERE seq IS NOT NULL GROUP BY organization_id"
        ") m ON (a.organization_id = m.o OR (a.organization_id IS NULL AND m.o IS NULL)) AND a.seq = m.s"
    )).all()
    return {o: (int(s), h) for o, s, h in filas}


def _comprobar_cadenas(bind, antes: dict) -> None:
    for org, (seq, huella) in antes.items():
        fila = bind.execute(sa.text(
            "SELECT entry_hash FROM audit_logs WHERE (organization_id = :o OR (organization_id IS NULL AND :o IS NULL)) "
            "AND seq = :s"), {"o": org, "s": seq}).first()
        if fila is None or fila[0] != huella:
            raise MigracionNoCuadra(f"255: la cabeza {seq} de la cadena {org!r} cambio")
        siguiente = bind.execute(sa.text(
            "SELECT prev_hash FROM audit_logs WHERE (organization_id = :o OR (organization_id IS NULL AND :o IS NULL)) "
            "AND seq = :s"), {"o": org, "s": seq + 1}).first()
        if siguiente is not None and siguiente[0] != huella:
            raise MigracionNoCuadra(f"255: el bloque de la fusion no cuelga de la cabeza de {org!r}")


def _por_ids(bind, tabla: str, ids, columnas: str = "*") -> dict:
    ids = [i for i in set(ids) if i]
    salida = {}
    for i in range(0, len(ids), 500):
        q = sa.text(f"SELECT {columnas} FROM {tabla} WHERE id IN :ids").bindparams(  # noqa: S608 - tabla fija
            sa.bindparam("ids", expanding=True))
        for r in bind.execute(q, {"ids": ids[i:i + 500]}).mappings():
            salida[r["id"]] = dict(r)
    return salida


def _moneda(bind, org, cache: dict) -> str:
    """Moneda de la empresa (ajuste `DEFAULT_CURRENCY`), o la del despliegue."""
    if org in cache:
        return cache[org]
    valor = None
    if "app_settings" in _tablas(bind):
        fila = bind.execute(sa.text(
            "SELECT value FROM app_settings WHERE key = 'DEFAULT_CURRENCY' AND organization_id = :o"), {"o": org}).first() \
            or bind.execute(sa.text(
                "SELECT value FROM app_settings WHERE key = 'DEFAULT_CURRENCY' AND organization_id IS NULL")).first()
        valor = fila[0] if fila else None
    if not valor:
        from app.core.config import settings
        valor = settings.DEFAULT_CURRENCY
    cache[org] = str(_cargar(valor) if isinstance(_cargar(valor), str) else valor).strip().strip('"').upper()[:3]
    return cache[org]


class _Codigos:
    """`SUB-0001` siguiente por empresa sin repetir ninguno (la numeración común salta los ocupados)."""

    def __init__(self, terceros):
        self.usados: dict = {}
        self.maximo: dict = {}
        for t in terceros:
            org, code = t["organization_id"], t.get("code") or ""
            self.usados.setdefault(org, set()).add(code)
            if code.startswith("SUB-") and code[4:].isdigit():
                self.maximo[org] = max(self.maximo.get(org, 0), int(code[4:]))

    def siguiente(self, org) -> str:
        n = self.maximo.get(org, 0)
        while True:
            n += 1
            code = f"SUB-{n:04d}"
            if code not in self.usados.setdefault(org, set()):
                self.maximo[org] = n
                self.usados[org].add(code)
                return code


def _fks_hacia(bind, destino: str) -> list[tuple[str, dict]]:
    salida = []
    for tabla in sorted(_tablas(bind)):
        for fk in _insp(bind).get_foreign_keys(tabla):
            if fk.get("referred_table") == destino and len(fk.get("constrained_columns") or []) == 1:
                salida.append((tabla, fk))
    return salida


def _quitar_fk(bind, tabla: str, columna: str, destino: str) -> None:
    fks = [f for f in _insp(bind).get_foreign_keys(tabla)
           if f.get("constrained_columns") == [columna] and f.get("referred_table") == destino]
    if not fks:
        return
    with op.batch_alter_table(tabla, naming_convention=_CONVENCION) as lote:
        for f in fks:
            lote.drop_constraint(f.get("name") or f"fk_{tabla}_{columna}_{destino}", type_="foreignkey")


def _poner_fk(bind, tabla: str, columna: str, destino: str, *, nuevo_nombre: str | None = None,
              ondelete: str = "SET NULL", nullable: bool | None = None) -> None:
    """Renombra (si se pide), cambia la nulabilidad (si se pide) y crea la clave ajena hacia `destino`."""
    col = nuevo_nombre or columna
    if nuevo_nombre and nuevo_nombre != columna:
        if f"ix_{tabla}_{columna}" in _indices(bind, tabla):
            op.drop_index(f"ix_{tabla}_{columna}", table_name=tabla)
    if (nuevo_nombre and nuevo_nombre != columna) or nullable is not None:
        # 01-12-2026: solo se renombra si cambia el nombre (PostgreSQL no admite RENAME x TO x).
        with op.batch_alter_table(tabla) as lote:
            lote.alter_column(columna, existing_type=sa.String(36),
                              **({"new_column_name": col} if col != columna else {}),
                              **({"nullable": nullable} if nullable is not None else {}))
    with op.batch_alter_table(tabla, naming_convention=_CONVENCION) as lote:
        lote.create_foreign_key(f"fk_{tabla}_{col}_{destino}", destino, [col], ["id"], ondelete=ondelete)
    if f"ix_{tabla}_{col}" not in _indices(bind, tabla):
        op.create_index(f"ix_{tabla}_{col}", tabla, [col])


def _entrada(*, tabla, original: dict, org, destino, nombre, modo, extra=None, nuevos=None) -> dict:
    meta = {"importado_de": tabla, "id_original": original["id"], "bloque": BLOQUE, "modo": modo,
            "destino": destino, **(extra or {})}
    return {
        "id": _id(tabla, original["id"]), "organization_id": org, "user_id": None, "user_name": None,
        "ip_address": None, "user_agent": None, "action": "MERGE", "resource": TERCEROS,
        "resource_id": destino, "resource_name": (nombre or "")[:255] or None,
        "old_values": _json(_serializable(original)), "new_values": _json(nuevos) if nuevos else None,
        "metadata": _json(meta), "created_at": datetime.now(timezone.utc),
    }


# ── Subir ─────────────────────────────────────────────────────────────────────

def _anadir_columnas(bind) -> None:
    existentes = _columnas(bind, TERCEROS)
    faltan = [(n, t) for n, t in COLUMNAS_NUEVAS if n not in existentes]
    if faltan:
        with op.batch_alter_table(TERCEROS) as lote:
            for nombre, tipo in faltan:
                lote.add_column(sa.Column(nombre, tipo, nullable=True))
    op.execute(f"UPDATE {TERCEROS} SET roles = '[\"subcontrata\"]' WHERE roles IS NULL")


class _Plan:
    """Lo que la migración va a hacer, calculado antes de escribir nada."""

    def __init__(self, bind):
        self.bind = bind
        self.terceros = {t["id"]: t for t in _filas(bind, TERCEROS)}
        self.codigos = _Codigos(self.terceros.values())
        self.monedas: dict = {}
        self.altas: dict[str, dict] = {}          # id → fila nueva de subcontractors
        self.cambios: dict[str, dict] = {}        # id → {campo: valor} sobre una fila existente
        self.entradas: list[dict] = []
        self.destino_fabricante: dict[str, str] = {}
        self.destino_evaluacion: dict[str, dict[str, str]] = {}
        self._por_nombre: dict = {}
        for t in self.terceros.values():
            self._indexar(t)

    def _indexar(self, t) -> None:
        self._por_nombre.setdefault((t["organization_id"], _clave(t.get("name"))), []).append(t)

    def actual(self, tid) -> dict:
        base = self.altas.get(tid) or self.terceros.get(tid) or {}
        return {**base, **self.cambios.get(tid, {})}

    def anadir_rol(self, tid, rol) -> bool:
        roles = _roles(self.actual(tid).get("roles")) or ["subcontrata"]
        if rol in roles:
            return False
        self._cambiar(tid, "roles", roles + [rol])
        return True

    def _cambiar(self, tid, campo, valor) -> None:
        if tid in self.altas:
            self.altas[tid][campo] = valor
        else:
            self.cambios.setdefault(tid, {})[campo] = valor

    def rellenar(self, tid, pares) -> list[str]:
        hechos = []
        actual = self.actual(tid)
        for campo, valor in pares:
            if not _vacio(valor) and _vacio(actual.get(campo)):
                self._cambiar(tid, campo, valor)
                hechos.append(campo)
        return hechos

    def alta(self, *, tid, org, nombre, roles, creado, activo=True, **datos) -> dict:
        fila = {
            "id": tid, "organization_id": org, "code": self.codigos.siguiente(org), "name": (nombre or "")[:255],
            "company": None, "email": None, "phone": None, "country": None, "vat_number": None,
            "currency": _moneda(self.bind, org, self.monedas), "is_active": True if activo is None else bool(activo),
            "notes": None, "created_at": creado or datetime.now(timezone.utc), "updated_at": None,
            "kind": "company", "lifecycle_status": "active", "website": None, "address": None,
            "training_enabled": False, "data_access": False, "roles": list(roles), "category": None,
            "support_email": None, "support_phone": None, "support_url": None, "account_manager": None,
            "account_number": None,
        }
        fila.update({k: v for k, v in datos.items() if k in fila})
        fila["created_at"] = _instante(fila["created_at"]) or datetime.now(timezone.utc)
        fila["updated_at"] = _instante(fila["updated_at"])
        self.altas[tid] = fila
        self._indexar(fila)
        return fila

    def buscar_por_nombre(self, org, nombre) -> dict | None:
        candidatos = self._por_nombre.get((org, _clave(nombre))) or []
        if not candidatos:
            return None
        candidatos = sorted(candidatos, key=lambda t: (t.get("is_active") is False,
                                                       _instante(t.get("created_at")) or _ANTIGUO, t["id"]))
        return candidatos[0]


def _plan_de_fabricantes(plan: _Plan, fabricantes: list[dict]) -> None:
    enlazados: dict[str, list[dict]] = {}
    for t in plan.terceros.values():
        if t.get("alm_vendor_id"):
            enlazados.setdefault(t["alm_vendor_id"], []).append(t)
    for v in sorted(fabricantes, key=lambda v: (_instante(v.get("created_at")) or _ANTIGUO, v["id"])):
        org = v["organization_id"]
        todos = enlazados.get(v["id"], [])
        propios = sorted((t for t in todos if t["organization_id"] == org),
                         key=lambda t: (_instante(t.get("created_at")) or _ANTIGUO, t["id"]))
        otros = [t["id"] for t in todos if t not in propios[:1]]
        datos = {c: (_valor(v.get(c)) if c != "category" else _categoria(v.get(c))) for c in DATOS_DE_FABRICANTE}
        if propios:
            destino = propios[0]["id"]
            plan.anadir_rol(destino, "fabricante")
            rellenados = plan.rellenar(destino, [(d, v.get(o)) for o, d in COMUNES]
                                       + [(c, datos[c]) for c in DATOS_DE_FABRICANTE])
            modo = "fusion"
        else:
            destino = v["id"]
            if destino in plan.terceros or destino in plan.altas:
                raise MigracionNoCuadra(f"255: el fabricante {destino} ya existe como tercero y no esta enlazado")
            plan.alta(tid=destino, org=org, nombre=v.get("name"), roles=["fabricante"], creado=v.get("created_at"),
                      activo=v.get("is_active"), vat_number=v.get("tax_id"), website=v.get("website"),
                      address=v.get("address"), country=v.get("country"), notes=v.get("notes"),
                      updated_at=v.get("updated_at"), **datos)
            rellenados = []
            modo = "alta"
        plan.destino_fabricante[v["id"]] = destino
        plan.entradas.append(_entrada(tabla=FABRICANTES, original=v, org=org, destino=destino, nombre=v.get("name"),
                                      modo=modo, extra={"tambien_enlazados": otros,
                                                        "campos_rellenados": rellenados}))


def _categoria(valor):
    v = _valor(valor)
    return v if v in CATEGORIAS else ("other" if v else None)


def _plan_de_evaluaciones(plan: _Plan, tabla: str, rol: str, copiadas, filas: list[dict]) -> None:
    destinos = plan.destino_evaluacion.setdefault(tabla, {})
    for f in sorted(filas, key=lambda f: (_instante(f.get("created_at")) or _ANTIGUO, f["id"])):
        org = f["organization_id"]
        enlazado = plan.actual(f["subcontractor_id"]) if f.get("subcontractor_id") else {}
        if enlazado and enlazado.get("organization_id") == org:
            destino, modo = enlazado["id"], "existente"
        else:
            encontrado = plan.buscar_por_nombre(org, f.get("nombre"))
            if encontrado is not None:
                destino, modo = encontrado["id"], "por_nombre"
            else:
                destino, modo = _id(tabla, f["id"]), "alta"
                datos = {campo: f.get(col) for col, campo in copiadas if campo != "name"}
                activo = f.get("activo") if "activo" in f else True
                plan.alta(tid=destino, org=org, nombre=f.get("nombre"), roles=[rol], creado=f.get("created_at"),
                          activo=activo, **datos)
        # El rol de la empresa colaboradora sí es un papel del tercero; ser evaluado como proveedor
        # crítico no (solo el tercero nuevo, que necesita uno, lleva `proveedor`).
        rol_anadido = modo != "alta" and rol == "certificacion" and plan.anadir_rol(destino, rol)
        rellenados = [] if modo == "alta" else plan.rellenar(
            destino, [(campo, f.get(col)) for col, campo in copiadas if campo != "name"])
        destinos[f["id"]] = destino
        plan.entradas.append(_entrada(
            tabla=tabla, original=f, org=org, destino=destino, nombre=f.get("nombre"), modo=modo,
            extra={"rol_anadido": rol if rol_anadido else None, "campos_rellenados": rellenados,
                   "enlace_original": f.get("subcontractor_id")}))


def _escribir_terceros(bind, plan: _Plan) -> None:
    ya = _por_ids(bind, TERCEROS, list(plan.altas), "id")
    nuevas = [a for a in plan.altas.values() if a["id"] not in ya]
    for i in range(0, len(nuevas), 500):
        op.bulk_insert(_terceros_tabla(), nuevas[i:i + 500])
    t = _terceros_tabla()
    for tid, cambios in plan.cambios.items():
        bind.execute(t.update().where(t.c.id == tid).values(**cambios))
    logger.info("255: %d terceros nuevos, %d fichas completadas", len(nuevas), len(plan.cambios))


def _comprobar_terceros(bind, plan: _Plan) -> None:
    ids = list(plan.altas) + list(plan.cambios)
    reales = _por_ids(bind, TERCEROS, ids)
    fallos = []
    for tid in ids:
        r = reales.get(tid)
        if r is None:
            fallos.append((tid, "falta"))
            continue
        esperado = plan.actual(tid)
        for campo in ("organization_id", "name", "vat_number", "website", "address", "country", "notes", "email",
                      *DATOS_DE_FABRICANTE):
            if campo in esperado and (r.get(campo) or None) != (_valor(esperado.get(campo)) or None):
                fallos.append((tid, campo))
        if sorted(_roles(r.get("roles"))) != sorted(_roles(esperado.get("roles"))):
            fallos.append((tid, "roles"))
    if fallos:
        raise MigracionNoCuadra(f"255: terceros no cuadran en {len(fallos)} puntos (no se borra nada): {fallos[:20]}")


def _mover_claves_de_alm(bind, plan: _Plan) -> dict:
    """Las claves ajenas a `alm_vendors` pasan a `subcontractors` (renombrando las dos que lo piden)."""
    hechas = {}
    for tabla, fk in _fks_hacia(bind, FABRICANTES):
        columna = fk["constrained_columns"][0]
        if tabla == TERCEROS:
            continue
        antes = {r[0]: r[1] for r in bind.execute(sa.text(
            f"SELECT id, {columna} FROM {tabla} WHERE {columna} IS NOT NULL"))}  # noqa: S608 - de la inspección
        # Primero fuera la clave a alm_vendors (en PostgreSQL no dejaría apuntar a la subcontrata).
        _quitar_fk(bind, tabla, columna, FABRICANTES)
        for viejo, nuevo in plan.destino_fabricante.items():
            if viejo != nuevo:
                bind.execute(sa.text(f"UPDATE {tabla} SET {columna} = :n WHERE {columna} = :v"),  # noqa: S608
                             {"n": nuevo, "v": viejo})
        nuevo_nombre = RENOMBRES.get((tabla, columna))
        _poner_fk(bind, tabla, columna, TERCEROS, nuevo_nombre=nuevo_nombre,
                  ondelete=(fk.get("options") or {}).get("ondelete") or "SET NULL")
        hechas[tabla] = (nuevo_nombre or columna, antes)
        logger.info("255: %s.%s -> subcontractors (%d filas)", tabla, columna, len(antes))
    return hechas


def _comprobar_claves(bind, plan: _Plan, hechas: dict) -> None:
    fallos = []
    for tabla, (columna, antes) in hechas.items():
        reales = _por_ids(bind, tabla, antes.keys(), f"id, {columna}")
        for rid, viejo in antes.items():
            esperado = plan.destino_fabricante.get(viejo, viejo)
            if (reales.get(rid) or {}).get(columna) != esperado:
                fallos.append((tabla, rid))
    if fallos:
        raise MigracionNoCuadra(f"255: claves de ALM no cuadran en {len(fallos)} filas (no se borra nada): {fallos[:20]}")


def _enlazar_evaluaciones(bind, plan: _Plan) -> None:
    for tabla, destinos in plan.destino_evaluacion.items():
        for fid, destino in destinos.items():
            bind.execute(sa.text(f"UPDATE {tabla} SET subcontractor_id = :d WHERE id = :i"),  # noqa: S608 - fija
                         {"d": destino, "i": fid})
        reales = _por_ids(bind, tabla, destinos.keys(), "id, subcontractor_id")
        fallos = [fid for fid, d in destinos.items() if (reales.get(fid) or {}).get("subcontractor_id") != d]
        if fallos:
            raise MigracionNoCuadra(f"255: {tabla} no cuadra en {len(fallos)} filas (no se borra nada): {fallos[:20]}")


def _comprobar_entradas(bind, entradas: list[dict], encadenadas: bool) -> None:
    reales = _por_ids(bind, "audit_logs", [e["id"] for e in entradas])
    fallos = []
    for e in entradas:
        r = reales.get(e["id"])
        if r is None:
            fallos.append((e["id"], "falta"))
            continue
        if encadenadas and (r.get("seq") is None or not r.get("entry_hash")):
            fallos.append((e["id"], "sin encadenar"))
        for c in ("organization_id", "action", "resource", "resource_id"):
            if (str(r[c]) if r[c] is not None else None) != (str(e[c]) if e[c] is not None else None):
                fallos.append((e["id"], c))
        if _cargar(r["old_values"]) != _cargar(e["old_values"]):
            fallos.append((e["id"], "old_values"))
        meta = _cargar(r["metadata"]) or {}
        if meta.get("bloque") != BLOQUE or meta.get("id_original") != _cargar(e["metadata"])["id_original"]:
            fallos.append((e["id"], "metadata"))
    if fallos:
        raise MigracionNoCuadra(f"255: copia en audit_logs no cuadra en {len(fallos)} puntos: {fallos[:20]}")


def _retirar_origen(bind) -> None:
    tablas = _tablas(bind)
    # Evaluaciones: enlace obligatorio al tercero y fuera las columnas copiadas.
    for tabla, _rol, copiadas in EVALUACIONES:
        if tabla not in tablas:
            continue
        if tabla == "cert_entidades" and "uq_cert_entidades_org_nombre" in _indices(bind, tabla):
            op.drop_index("uq_cert_entidades_org_nombre", table_name=tabla)
        _quitar_fk(bind, tabla, "subcontractor_id", TERCEROS)
        _poner_fk(bind, tabla, "subcontractor_id", TERCEROS, ondelete="CASCADE", nullable=False)
        cols = _columnas(bind, tabla)
        quitar = [col for col, _c in copiadas if col in cols]
        if quitar:
            with op.batch_alter_table(tabla) as lote:
                for col in quitar:
                    lote.drop_column(col)
    # El enlace entre los dos maestros y el maestro de ALM.
    if "alm_vendor_id" in _columnas(bind, TERCEROS):
        fks = [f for f in _insp(bind).get_foreign_keys(TERCEROS) if f.get("constrained_columns") == ["alm_vendor_id"]]
        if "ix_subcontractors_alm_vendor_id" in _indices(bind, TERCEROS):
            op.drop_index("ix_subcontractors_alm_vendor_id", table_name=TERCEROS)
        with op.batch_alter_table(TERCEROS, naming_convention=_CONVENCION) as lote:
            for f in fks:
                lote.drop_constraint(f.get("name") or f"fk_{TERCEROS}_alm_vendor_id_{FABRICANTES}", type_="foreignkey")
            lote.drop_column("alm_vendor_id")
    if FABRICANTES in _tablas(bind):
        op.drop_table(FABRICANTES)
        if _es_pg(bind):
            op.execute("DROP TYPE IF EXISTS vendorcategory")
    logger.info("255: alm_vendors y las copias retiradas (sus filas estan en subcontractors, bloque %s)", BLOQUE)


def upgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if TERCEROS not in tablas:
        return
    _anadir_columnas(bind)
    plan = _Plan(bind)
    if FABRICANTES in tablas:
        _plan_de_fabricantes(plan, _filas(bind, FABRICANTES))
    for tabla, rol, copiadas in EVALUACIONES:
        if tabla in tablas and "nombre" in _columnas(bind, tabla):
            _plan_de_evaluaciones(plan, tabla, rol, copiadas, _filas(bind, tabla))
    hay_auditoria = "audit_logs" in tablas
    hay_cadena = hay_auditoria and "seq" in _columnas(bind, "audit_logs")
    antes = _cabezas(bind) if hay_cadena else {}

    _escribir_terceros(bind, plan)
    _comprobar_terceros(bind, plan)
    hechas = _mover_claves_de_alm(bind, plan)
    _comprobar_claves(bind, plan, hechas)
    _enlazar_evaluaciones(bind, plan)

    if hay_auditoria and plan.entradas:
        ya = _por_ids(bind, "audit_logs", [e["id"] for e in plan.entradas], "id")
        nuevas = [e for e in plan.entradas if e["id"] not in ya]
        for i in range(0, len(nuevas), 1000):
            op.bulk_insert(_audit_logs(), nuevas[i:i + 1000])
        if hay_cadena:
            from app.db.cadena_auditoria import encadenar_existentes
            encadenar_existentes(bind)
            _comprobar_cadenas(bind, antes)
        _comprobar_entradas(bind, plan.entradas, hay_cadena)
    elif plan.entradas:
        raise MigracionNoCuadra("255: sin audit_logs no hay donde guardar la copia de lo fusionado (no se borra nada)")

    _retirar_origen(bind)


# ── Bajar ─────────────────────────────────────────────────────────────────────

def _entradas_del_bloque(bind) -> dict[str, list[dict]]:
    salida: dict[str, list[dict]] = {}
    if "audit_logs" not in _tablas(bind):
        return salida
    for f in bind.execute(sa.text(
            "SELECT * FROM audit_logs WHERE resource = :r AND action = 'MERGE' ORDER BY created_at, id"),
            {"r": TERCEROS}).mappings():
        meta = _cargar(f["metadata"]) or {}
        if isinstance(meta, dict) and meta.get("bloque") == BLOQUE:
            salida.setdefault(meta.get("importado_de"), []).append(
                {"meta": meta, "original": _cargar(f["old_values"]) or {}})
    return salida


def _crear_fabricantes(bind) -> None:
    if FABRICANTES in _tablas(bind):
        return
    op.create_table(
        FABRICANTES,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("category", sa.Enum(*CATEGORIAS, name="vendorcategory"), nullable=True),
        sa.Column("website", sa.String(500)), sa.Column("support_email", sa.String(200)),
        sa.Column("support_phone", sa.String(50)), sa.Column("support_url", sa.String(500)),
        sa.Column("account_manager", sa.String(200)), sa.Column("account_number", sa.String(100)),
        sa.Column("tax_id", sa.String(50)), sa.Column("address", sa.Text()), sa.Column("country", sa.String(3)),
        sa.Column("notes", sa.Text()), sa.Column("is_active", sa.Boolean()),
        sa.Column("created_at", _TZ, server_default=sa.func.now()), sa.Column("updated_at", _TZ),
    )
    op.create_index("ix_alm_vendors_organization_id", FABRICANTES, ["organization_id"])


def _referenciados(bind, excluir: tuple = ()) -> set:
    """Ids de terceros a los que apunta alguna clave ajena (salvo las tablas de `excluir`)."""
    ids = set()
    for tabla, fk in _fks_hacia(bind, TERCEROS):
        if tabla in excluir:
            continue
        col = fk["constrained_columns"][0]
        ids |= {r[0] for r in bind.execute(sa.text(f"SELECT DISTINCT {col} FROM {tabla} WHERE {col} IS NOT NULL"))}  # noqa: S608
    return ids


def downgrade() -> None:
    bind = op.get_bind()
    if TERCEROS not in _tablas(bind) or "roles" not in _columnas(bind, TERCEROS):
        return
    entradas = _entradas_del_bloque(bind)
    terceros = {t["id"]: t for t in _filas(bind, TERCEROS)}

    # 1. Las claves de ALM que hoy apuntan a terceros.
    fks_alm = [(t, fk) for t, fk in _fks_hacia(bind, TERCEROS)
               if t in ("alm_contracts", "alm_licenses", "alm_assets", "alm_facturas_proveedor", "sw_products",
                        "vendor_scores")]
    usados_en_alm = set()
    for tabla, fk in fks_alm:
        col = fk["constrained_columns"][0]
        usados_en_alm |= {r[0] for r in bind.execute(sa.text(
            f"SELECT DISTINCT {col} FROM {tabla} WHERE {col} IS NOT NULL"))}  # noqa: S608

    # 2. Qué fabricante sale de cada tercero.
    fusionados = {e["meta"]["destino"]: e for e in entradas.get(FABRICANTES, []) if e["meta"].get("modo") == "fusion"}
    altas_alm = {e["meta"]["destino"] for e in entradas.get(FABRICANTES, []) if e["meta"].get("modo") == "alta"}
    con_rol = {tid for tid, t in terceros.items() if "fabricante" in _roles(t.get("roles"))}
    fabricantes, id_de = [], {}
    for tid in sorted((con_rol | usados_en_alm | set(fusionados) | altas_alm) & set(terceros)):
        t = terceros[tid]
        actuales = {c: t.get(c) for c in DATOS_DE_FABRICANTE}
        if tid in fusionados:
            o = fusionados[tid]["original"]
            vid = fusionados[tid]["meta"]["id_original"]
            fila = {"id": vid, "organization_id": o.get("organization_id") or t["organization_id"],
                    "name": (o.get("name") or t["name"])[:200], "tax_id": o.get("tax_id"), "website": o.get("website"),
                    "address": o.get("address"), "country": (o.get("country") or None),
                    "notes": o.get("notes"), "is_active": o.get("is_active", True),
                    "created_at": _instante(o.get("created_at")), "updated_at": _instante(o.get("updated_at")),
                    **actuales}
        else:
            vid = tid
            fila = {"id": tid, "organization_id": t["organization_id"], "name": (t.get("name") or "")[:200],
                    "tax_id": t.get("vat_number"), "website": t.get("website"), "address": t.get("address"),
                    "country": (t.get("country") or None), "notes": t.get("notes"),
                    "is_active": t.get("is_active") is not False, "created_at": _instante(t.get("created_at")),
                    "updated_at": _instante(t.get("updated_at")), **actuales}
        fila["country"] = fila["country"][:3] if fila["country"] else None
        fila["category"] = _categoria(fila.get("category")) or "other"
        id_de[tid] = vid
        fabricantes.append(fila)

    _crear_fabricantes(bind)
    ya = _por_ids(bind, FABRICANTES, [f["id"] for f in fabricantes], "id")
    nuevas = [f for f in fabricantes if f["id"] not in ya]
    if nuevas:
        tipos = {"category": sa.Enum(*CATEGORIAS, name="vendorcategory"), "created_at": _TZ, "updated_at": _TZ,
                 "is_active": sa.Boolean()}
        tabla_f = sa.table(FABRICANTES, *[sa.column(c, tipos.get(c, sa.String)) for c in nuevas[0].keys()])
        for i in range(0, len(nuevas), 500):
            op.bulk_insert(tabla_f, nuevas[i:i + 500])

    # 3. Claves de ALM: de vuelta a alm_vendors (con el id original de los fusionados) y nombres de antes.
    inverso = {(t, nuevo): viejo for (t, viejo), nuevo in RENOMBRES.items()}
    for tabla, fk in fks_alm:
        col = fk["constrained_columns"][0]
        viejo_col = inverso.get((tabla, col), col)
        _quitar_fk(bind, tabla, col, TERCEROS)
        for tid, vid in id_de.items():
            if tid != vid:
                bind.execute(sa.text(f"UPDATE {tabla} SET {col} = :v WHERE {col} = :t"), {"v": vid, "t": tid})  # noqa: S608
        _poner_fk(bind, tabla, col, FABRICANTES, nuevo_nombre=viejo_col if viejo_col != col else None,
                  ondelete=(fk.get("options") or {}).get("ondelete") or "SET NULL")

    # 4. El enlace subcontrata → fabricante.
    if "alm_vendor_id" not in _columnas(bind, TERCEROS):
        with op.batch_alter_table(TERCEROS) as lote:
            lote.add_column(sa.Column("alm_vendor_id", sa.String(36), nullable=True))
            lote.create_foreign_key("fk_subcontractors_alm_vendor", FABRICANTES, ["alm_vendor_id"], ["id"],
                                    ondelete="SET NULL")
        op.create_index("ix_subcontractors_alm_vendor_id", TERCEROS, ["alm_vendor_id"])
    borrar_si_libres = set()
    for tid, vid in id_de.items():
        roles = _roles(terceros[tid].get("roles"))
        if tid in fusionados:
            bind.execute(sa.text("UPDATE subcontractors SET alm_vendor_id = :v WHERE id = :t"), {"v": vid, "t": tid})
            for otro in fusionados[tid]["meta"].get("tambien_enlazados") or []:
                bind.execute(sa.text("UPDATE subcontractors SET alm_vendor_id = :v WHERE id = :t"),
                             {"v": vid, "t": otro})
        elif set(roles) <= {"fabricante"}:
            borrar_si_libres.add(tid)       # solo era fabricante: vuelve a ser solo de ALM
        else:
            bind.execute(sa.text("UPDATE subcontractors SET alm_vendor_id = :v WHERE id = :t"), {"v": vid, "t": tid})

    # 5. Evaluaciones: columnas copiadas de vuelta y sin enlace lo que no lo tenía.
    for tabla, rol, copiadas in EVALUACIONES:
        if tabla not in _tablas(bind):
            continue
        cols = _columnas(bind, tabla)
        with op.batch_alter_table(tabla) as lote:
            for col, _c in copiadas:
                if col not in cols:
                    lote.add_column(sa.Column(col, sa.String(255 if col == "contacto_email" else 300 if col == "web"
                                                             else 200), nullable=True))
        _quitar_fk(bind, tabla, "subcontractor_id", TERCEROS)
        _poner_fk(bind, tabla, "subcontractor_id", TERCEROS, ondelete="SET NULL", nullable=True)
        por_fila = {e["meta"]["id_original"]: e for e in entradas.get(tabla, [])}
        for f in _filas(bind, tabla):
            e = por_fila.get(f["id"])
            t = terceros.get(f.get("subcontractor_id")) or {}
            valores = {}
            for col, campo in copiadas:
                valores[col] = e["original"].get(col) if e else t.get(campo)
                if col == "nombre" and not valores[col]:
                    valores[col] = (t.get("name") or "?")[:200]
            enlace = f.get("subcontractor_id")
            if e and e["meta"].get("modo") in ("por_nombre", "alta"):
                enlace = e["meta"].get("enlace_original")
                if e["meta"].get("modo") == "alta" and set(_roles(t.get("roles"))) <= {rol}:
                    borrar_si_libres.add(f.get("subcontractor_id"))
            elif e and e["meta"].get("modo") == "existente":
                enlace = e["meta"].get("enlace_original") or enlace
            bind.execute(sa.text(f"UPDATE {tabla} SET subcontractor_id = :s, "  # noqa: S608 - tabla fija
                                 + ", ".join(f"{c} = :{c}" for c in valores) + " WHERE id = :i"),
                         {"s": enlace if enlace in terceros else None, "i": f["id"], **valores})
        if tabla == "cert_proveedores":
            with op.batch_alter_table(tabla) as lote:
                lote.alter_column("nombre", nullable=False, existing_type=sa.String(200))
        if tabla == "cert_entidades":
            vistos = {}
            for f in bind.execute(sa.text("SELECT id, organization_id, nombre FROM cert_entidades "
                                          "ORDER BY created_at, id")).mappings():
                clave = (f["organization_id"], f["nombre"])
                if clave in vistos:
                    vistos[clave] += 1
                    nuevo = f"{f['nombre']} ({vistos[clave]})"[:200]
                    bind.execute(sa.text("UPDATE cert_entidades SET nombre = :n WHERE id = :i"),
                                 {"n": nuevo, "i": f["id"]})
                    logger.warning("255 (deshacer): empresa colaboradora %s renombrada a %r (nombre repetido)",
                                   f["id"], nuevo)
                else:
                    vistos[clave] = 1
            with op.batch_alter_table(tabla) as lote:
                lote.alter_column("nombre", nullable=False, existing_type=sa.String(200))
            if "uq_cert_entidades_org_nombre" not in _indices(bind, tabla):
                op.create_index("uq_cert_entidades_org_nombre", tabla, ["organization_id", "nombre"], unique=True)

    # 6. Los campos que la fusión rellenó y nadie ha cambiado vuelven a estar vacíos.
    for lista in entradas.values():
        for e in lista:
            destino = e["meta"].get("destino")
            t = terceros.get(destino)
            if t is None or e["meta"].get("modo") == "alta":
                continue
            o = e["original"]
            origen = dict(COMUNES) if e["meta"].get("importado_de") == FABRICANTES else {
                col: campo for tabla, _r, copiadas in EVALUACIONES if tabla == e["meta"].get("importado_de")
                for col, campo in copiadas}
            rellenados = e["meta"].get("campos_rellenados") or []
            for col, campo in origen.items():
                if campo in rellenados and campo not in DATOS_DE_FABRICANTE:
                    if (t.get(campo) or None) == (o.get(col) or None):
                        bind.execute(sa.text(f"UPDATE subcontractors SET {campo} = NULL WHERE id = :t"),  # noqa: S608
                                     {"t": destino})

    # 7. Terceros creados aquí que ya nada usa.
    libres = borrar_si_libres - _referenciados(bind, excluir=(TERCEROS,))
    for tid in libres:
        bind.execute(sa.text("DELETE FROM subcontractors WHERE id = :t"), {"t": tid})
    if libres:
        logger.info("255 (deshacer): %d terceros que solo eran de ALM o de Certificaciones, retirados", len(libres))

    # 8. Fuera las columnas nuevas de la ficha.
    cols = _columnas(bind, TERCEROS)
    with op.batch_alter_table(TERCEROS) as lote:
        for nombre, _tipo in reversed(COLUMNAS_NUEVAS):
            if nombre in cols:
                lote.drop_column(nombre)

    # 9. Comprobación: cada fabricante está y cada clave de ALM apunta a uno que existe.
    presentes = _por_ids(bind, FABRICANTES, [f["id"] for f in fabricantes], "id")
    if len(presentes) < len(fabricantes):
        raise MigracionNoCuadra(f"255 (deshacer): alm_vendors tiene {len(presentes)} de {len(fabricantes)} filas")
    logger.info("255 (deshacer): %d fabricantes repuestos en alm_vendors", len(fabricantes))
