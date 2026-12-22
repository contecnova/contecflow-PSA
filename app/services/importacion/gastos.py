"""Gastos desde Excel (PENDIENTE 99).

Una fila es un gasto **de quien importa**, como el alta a mano (`POST /expenses` crea el gasto a nombre de quien lo
presenta: nadie da de alta gastos de otro): fecha, categoría (del catálogo de la empresa, por su nombre en
cualquiera de los idiomas de operador o su clave), descripción, importe, moneda, proyecto (su código), facturable,
país, ciudad y notas.

Cada gasto entra como **borrador**, igual que el alta a mano: las políticas de gasto (topes, justificantes,
bloqueos) y la aprobación se aplican al enviarlo desde «Mis gastos», como siempre. Repetido (ya existe: no se
duplica) si la persona ya tiene un gasto activo con la misma fecha, importe, categoría y descripción.

La vista previa aplica sin guardar las reglas del alta: importe mayor que 0, moneda admitida
(`SUPPORTED_CURRENCIES`), categoría del catálogo y el proyecto (cerrado o, si es facturable, no activo:
`comprobar_proyecto_del_gasto`; un externo, solo en sus proyectos: `acotar_gasto_del_externo`). Al confirmar,
cada fila pasa por `expense_service.create_expense_record` (numeración EXP, kilometraje) y deja su rastro en la
auditoría; si una falla, no entra ninguna.
"""
from __future__ import annotations

from types import SimpleNamespace

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.topes_de_texto import largo_de_columna
from app.services.importacion import referencias as ref
from app.services.importacion.motor import (IDIOMAS_DE_CABECERA, Columna, Fila, aplicar_regla, auditar_alta,
                                            normalizar, resolver)
from app.services.textos_de_salida import texto

TIPO = "gastos"
#: La misma que el alta a mano (`POST /expenses`).
CAPACIDAD = "gastos.trabajar"

#: Columna del Excel → campo del gasto (las opcionales que pasan tal cual).
_CAMPOS = {"pais": "country", "ciudad": "city", "notas": "notes"}


def _l(columna: str) -> int:
    return largo_de_columna(f"expenses.{columna}")


class Gastos:
    tipo = TIPO
    capacidad = CAPACIDAD
    columnas = (
        Columna("fecha", obligatoria=True, tipo="fecha", ejemplo="2027-01-20"),
        Columna("categoria", obligatoria=True, largo=_l("category"), ejemplo="importar.ejemplo.gastos.categoria"),
        Columna("descripcion", obligatoria=True, largo=_l("description"), ejemplo="importar.ejemplo.gastos.descripcion"),
        Columna("importe", obligatoria=True, tipo="numero", ejemplo=187.5),
        Columna("moneda", largo=_l("currency"), ejemplo=settings.DEFAULT_CURRENCY),
        Columna("proyecto", largo=largo_de_columna("projects.code"), ejemplo="PRJ-IMP-01"),
        Columna("facturable", tipo="si_no", ejemplo="importar.si"),
        Columna("pais", largo=_l("country"), ejemplo="ES"),
        Columna("ciudad", largo=_l("city"), ejemplo="importar.ejemplo.gastos.ciudad"),
        Columna("notas"),
    )

    # ── Vista previa ─────────────────────────────────────────────────────────

    def preparar(self, db: Session, usuario, filas: list[Fila]) -> None:
        categorias, rotulos = _categorias(db)
        proyectos = ref.proyectos_con_ficha(db, ref.valores(filas, "proyecto"))
        existentes = _gastos_existentes(db, usuario, filas)
        reglas: dict[tuple, list[dict]] = {}
        for fila in filas:
            _comprobar_importe_moneda_y_pais(fila)
            fila.datos["categoria"] = _categoria(fila, categorias, rotulos)
            proyecto = resolver(fila, "proyecto", proyectos)
            if proyecto is not None:
                _comprobar_proyecto(db, usuario, fila, proyecto, reglas)
            if not fila.errores:
                _marcar(fila, existentes)

    # ── Alta ─────────────────────────────────────────────────────────────────

    def crear(self, db: Session, usuario, fila: Fila, memoria: dict) -> dict[str, int]:
        from app.schemas.expenses import ExpenseCreate
        from app.services.expense_service import acotar_gasto_del_externo, create_expense_record, next_expense_code
        v = fila.valores
        datos = {"expense_date": v["fecha"], "category": fila.datos["categoria"], "description": v["descripcion"],
                 "amount": v["importe"], "project_id": fila.datos.get("proyecto_id"),
                 **{campo: v[col] for col, campo in _CAMPOS.items() if v.get(col) not in (None, "")}}
        if v.get("moneda"):
            datos["currency"] = v["moneda"].upper()
        if v.get("facturable") is not None:
            datos["is_billable"] = v["facturable"]
        payload = ExpenseCreate(**datos)
        acotar_gasto_del_externo(db, payload, usuario)
        gasto = create_expense_record(db, payload, usuario.id, next_expense_code(db))
        auditar_alta(db, usuario, "expense", gasto.id, f"{gasto.code} · {gasto.description}", fila.numero)
        return {"gastos": 1}

    def finalizar(self, db: Session, usuario, memoria: dict) -> None:
        return None


def _categorias(db: Session) -> tuple[dict[str, str], str]:
    """({clave, nombre o nombre traducido normalizado: clave}, nombres para el error) del catálogo de la empresa
    (`expense_categories`: los de fábrica y los propios)."""
    from app.services.gastos_avanzados import etiqueta_de_categoria
    from app.services.settings_service import catalogos_de_clave
    indice: dict[str, str] = {}
    nombres: list[str] = []
    for item in catalogos_de_clave.listar(db, "expense_categories"):
        nombre = etiqueta_de_categoria(item.value)
        nombres.append(item.label or item.value if nombre == item.value else nombre)
        for alias in (item.value, item.label, *(etiqueta_de_categoria(item.value, i) for i in IDIOMAS_DE_CABECERA)):
            indice.setdefault(normalizar(alias), item.value)
    indice.pop("", None)
    return indice, ", ".join(nombres)


def _categoria(fila: Fila, categorias: dict[str, str], rotulos: str):
    valor = fila.valores.get("categoria")
    if not valor:
        return None
    clave = categorias.get(normalizar(valor))
    if clave is None:
        fila.error("categoria", "importar_valor_no_permitido", valor=valor, validos=rotulos)
    return clave


def _monedas() -> set[str]:
    return {m.strip().upper() for m in settings.SUPPORTED_CURRENCIES.split(",") if m.strip()}


def _comprobar_importe_moneda_y_pais(fila: Fila) -> None:
    v = fila.valores
    if v.get("importe") is not None and v["importe"] <= 0:
        fila.error("importe", "importar_numero_no_valido", valor=fila.vistos.get("importe", ""))
    monedas = _monedas()
    if v.get("moneda") and v["moneda"].upper() not in monedas:
        fila.error("moneda", "importar_valor_no_permitido", valor=v["moneda"], validos=", ".join(sorted(monedas)))
    pais = v.get("pais")
    if pais and not (len(pais) == 2 and pais.isalpha()):
        fila.error("pais", "importar_valor_no_permitido", valor=pais, validos=texto("importar.formato.pais"))


def _comprobar_proyecto(db: Session, usuario, fila: Fila, proyecto, reglas: dict) -> None:
    """Las reglas del alta sobre el proyecto, una vez por proyecto y facturable (no una consulta por fila)."""
    facturable = fila.valores.get("facturable") is not False
    fila.datos["proyecto_id"] = proyecto.id
    clave = (proyecto.id, facturable)
    if clave not in reglas:
        prueba = Fila(numero=fila.numero)
        aplicar_regla(prueba, "proyecto", _reglas_del_proyecto, db, usuario, proyecto, facturable)
        reglas[clave] = prueba.errores
    fila.errores.extend(dict(e) for e in reglas[clave])


def _reglas_del_proyecto(db: Session, usuario, proyecto, facturable: bool) -> None:
    from app.services.expense_service import acotar_gasto_del_externo, comprobar_proyecto_del_gasto
    acotar_gasto_del_externo(db, SimpleNamespace(contract_id=None, project_id=proyecto.id), usuario)
    comprobar_proyecto_del_gasto(proyecto, facturable)


def _clave(fecha, importe, categoria, descripcion) -> tuple:
    return fecha, round(float(importe), 2), categoria, normalizar(descripcion)


def _gastos_existentes(db: Session, usuario, filas: list[Fila]) -> set[tuple]:
    """Las claves de los gastos activos de quien importa en las fechas del fichero (una consulta)."""
    fechas = {f.valores["fecha"] for f in filas if f.valores.get("fecha")}
    if not fechas:
        return set()
    from app.models.expenses import Expense
    filas_bd = db.query(Expense.expense_date, Expense.amount, Expense.category, Expense.description).filter(
        Expense.user_id == usuario.id, Expense.is_active.is_(True), Expense.expense_date.in_(sorted(fechas))).all()
    return {_clave(*f) for f in filas_bd if f[1] is not None}


def _marcar(fila: Fila, existentes: set[tuple]) -> None:
    """Nueva o repetida (la misma fecha, importe, categoría y descripción ya está, o ya salió en el fichero)."""
    v = fila.valores
    clave = _clave(v["fecha"], v["importe"], fila.datos["categoria"], v["descripcion"])
    if clave not in existentes:
        existentes.add(clave)
        fila.acciones.append("gasto")


DEFINICION = Gastos()
