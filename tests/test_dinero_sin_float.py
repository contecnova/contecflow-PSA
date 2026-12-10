"""Vigilante: el dinero nunca en coma flotante (PENDIENTE 69, auditoría 55 [A3] §4, 10-12-2026).

Falla si aparece una columna `Float` o un campo `float` de esquema (`app/schemas`) cuyo nombre es de dinero (importe,
coste, precio, tarifa, presupuesto, total, ingreso…). El dinero va en `Money`/`Rate` (`app/models/money.py`,
NUMERIC(18, 2) y NUMERIC(18, 6)) y en los esquemas en `Dinero`/`Tarifa` (`app/schemas/_dinero.py`).

Las excepciones son nombres de dinero que NO son dinero; cada una con su motivo. No se añade una sin motivo.
"""
from __future__ import annotations

import importlib
import inspect
import pkgutil
import re
import typing

#: Nombres que suenan a dinero (inglés y castellano).
DINERO = re.compile(
    r"(amount|price|cost|budget|revenue|margin|fee|salary|salario|_rate$|^rate$|subtotal|total|balance|paid|"
    r"invoiced|retainer|importe|coste|precio|presupuesto|tarifa|techo|ahorro|_cap$|minimum|credits|bonus|"
    r"adjustments|difference|^bac$|^pv$|^ev$|^ac$)"
)
#: Lo que con esos nombres es otra magnitud: porcentajes, horas, puntuaciones, probabilidades, cuentas.
NO_DINERO = re.compile(
    r"(_pct$|percent|ratio|score|hours|horas|probability|_prob$|confidence|weight|factor|escalation|_count$|"
    r"points|_seconds$|_minutes$|_days$|_component$)"
)

#: Columnas `tabla.columna` con nombre de dinero que no lo son.
EXCEPCIONES_MODELOS = {
    "absences.amount": "cantidad de la ausencia en su unidad (`unit`: días u horas), no importe",
    "project_risk_scores.budget_risk": "puntuación de riesgo de desvío de presupuesto (0-100), no importe",
    "security_metric_snapshots.auth_failure_rate": "proporción de inicios de sesión fallidos, no tarifa",
}
#: Campos `modulo.Clase.campo` (bajo `app.schemas`) con nombre de dinero que no lo son.
EXCEPCIONES_ESQUEMAS = {
    "billing_reports.AgentPerformanceOut.total_mttr": "tiempo medio de resolución (horas), no importe",
    "billing_reports.SmartMatchScoresOut.cost": "puntuación 0-1 del criterio coste en el emparejamiento",
    "dashboard.ProductivityStats.completion_rate": "porcentaje de tareas completadas",
}


def _es_dinero(nombre: str) -> bool:
    return bool(DINERO.search(nombre)) and not NO_DINERO.search(nombre)


def _lleva_float(anotacion) -> bool:
    if anotacion is float:
        return True
    return any(_lleva_float(a) for a in typing.get_args(anotacion))


def test_ninguna_columna_de_dinero_en_float():
    from sqlalchemy import Float

    import app.models  # noqa: F401  (registra todas las tablas)
    from app.db.base import Base

    malas = sorted(
        f"{t.name}.{c.name}"
        for t in Base.metadata.tables.values() for c in t.columns
        if isinstance(c.type, Float) and _es_dinero(c.name) and f"{t.name}.{c.name}" not in EXCEPCIONES_MODELOS
    )
    assert not malas, f"dinero en Float: usar Money/Rate (app/models/money.py): {malas}"


def test_ningun_campo_de_dinero_en_float_en_los_esquemas():
    from pydantic import BaseModel

    import app.schemas as paquete

    malos, vistos = [], set()
    for info in pkgutil.walk_packages(paquete.__path__, "app.schemas."):
        modulo = importlib.import_module(info.name)
        for nombre, clase in vars(modulo).items():
            if not (inspect.isclass(clase) and issubclass(clase, BaseModel) and clase.__module__ == modulo.__name__):
                continue
            if clase in vistos:
                continue
            vistos.add(clase)
            for campo, info_campo in clase.model_fields.items():
                clave = f"{modulo.__name__.removeprefix('app.schemas.')}.{nombre}.{campo}"
                if _lleva_float(info_campo.annotation) and _es_dinero(campo) and clave not in EXCEPCIONES_ESQUEMAS:
                    malos.append(clave)
    assert not malos, f"dinero en float: usar Dinero/Tarifa (app/schemas/_dinero.py): {sorted(malos)}"


def test_las_excepciones_siguen_existiendo():
    """Una excepción que ya no corresponde a nada se borra (la lista solo encoge)."""
    import app.models  # noqa: F401
    from app.db.base import Base

    sobran = [k for k in (*EXCEPCIONES_MODELOS, *EXCEPCIONES_ESQUEMAS) if not _es_dinero(k.rsplit(".", 1)[1])]
    assert not sobran, f"excepciones que los patrones ya no marcan (bórralas): {sobran}"
    columnas = {f"{t.name}.{c.name}" for t in Base.metadata.tables.values() for c in t.columns}
    assert set(EXCEPCIONES_MODELOS) <= columnas, set(EXCEPCIONES_MODELOS) - columnas
    for clave in EXCEPCIONES_ESQUEMAS:
        modulo, clase, campo = clave.split(".")
        assert campo in getattr(importlib.import_module(f"app.schemas.{modulo}"), clase).model_fields, clave


def test_dinero_redondea_a_la_escala_de_su_columna_y_rechaza_lo_que_no_cabe():
    from typing import Optional

    import pytest
    from pydantic import BaseModel, ValidationError

    from app.models.money import Money, Rate
    from app.schemas._dinero import Dinero, Tarifa

    class Prueba(BaseModel):
        importe: Optional[Dinero] = None
        tarifa: Optional[Tarifa] = None

    p = Prueba(importe=0.1 + 0.2, tarifa="12.1234567")
    assert p.importe == 0.3 and isinstance(p.importe, float)
    assert p.tarifa == round(12.1234567, Rate.scale)
    assert Prueba(importe="12.345").importe == 12.35          # mitad hacia arriba, como el redondeo comercial
    assert p.model_dump_json() == '{"importe":0.3,"tarifa":12.123457}'   # número JSON, no texto
    for malo in ("nan", float("inf"), "abc", 10 ** (Money.precision - Money.scale)):
        with pytest.raises(ValidationError):
            Prueba(importe=malo)
