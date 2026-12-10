"""Todo texto de entrada con tope de longitud (PENDIENTE 68, auditoría 55 [A3], 10-12-2026).

Medido el 10-12-2026 sobre los cuerpos de petición de todas las rutas (817 esquemas, 2.702 campos `str`, contando
los elementos de las listas de texto): **1.717 sin `max_length`**. Un texto más largo que su columna `String(n)`
llegaba a PostgreSQL y salía un 500 («value too long for type character varying») en vez de un 422 con el campo
señalado. Después: 0.

Criterio (``app/core/topes_de_texto.py``):

a) campo que va a una columna ``String(n)`` → ``max_length=largo_de_columna("tabla.columna")`` (sale de la columna);
b) va a ``Text``/``JSON`` → ``TextoLargo`` (ajuste ``MAX_TEXT_FIELD_CHARS``) o ``TextoDocumento`` (tope del cuerpo);
c) no va a columna (ids, filtros, búsquedas, secretos, listas) → su tipo anotado (``TextoId``, ``TextoCodigo``…).

Este vigilante:

1. falla si un campo `str` (o elemento de una lista de `str`) de un cuerpo de petición no tiene `max_length`;
2. falla si su `max_length` supera la columna `String(n)` del modelo con el mismo nombre que el esquema
   (``RiskIn``/``RiskUpdate`` → ``Risk``; se quitan los sufijos ``In``, ``Create``, ``Update``, ``Payload``…) y
   un campo con el nombre de la columna. Es la correspondencia segura (sin falsos positivos); la completa, que
   sigue las llamadas de cada ruta hasta los modelos que toca, es la que usó el generador (ver
   ``docs/seguridad/entrada_y_salida.md`` §14);
3. comprueba que la anotación ``largo_de_columna`` resuelve contra la base (si no, la aplicación no importa).

Excepciones: ninguna. Si alguna vez hace falta una, va aquí con su motivo, no se apaga la comprobación.
"""
from __future__ import annotations

import re
import types
import typing

import pytest
from fastapi.routing import APIRoute
from pydantic import BaseModel

#: (módulo.Clase, campo) -> motivo. Vacía.
SIN_TOPE_PERMITIDO: dict[tuple[str, str], str] = {}

#: (módulo.Clase, campo) -> motivo, para un tope mayor que la columna del modelo homónimo. Vacía.
TOPE_MAYOR_PERMITIDO: dict[tuple[str, str], str] = {}

_SUFIJOS = re.compile(r"(Create|Update|Updates|In|Input|Payload|Request|Body|Base|Patch|Upsert|Schema|Data|Req|"
                      r"Crear|Actualizar|Entrada|Cuerpo|Nuevo|Nueva|Edit)$")


def _modelos_en(tp, acc: set) -> None:
    if tp is None:
        return
    if isinstance(tp, type) and issubclass(tp, BaseModel):
        if tp in acc:
            return
        acc.add(tp)
        for f in tp.model_fields.values():
            _modelos_en(f.annotation, acc)
        return
    for a in typing.get_args(tp):
        _modelos_en(a, acc)


def _es_str(tp) -> bool:
    if tp is str:
        return True
    origen = typing.get_origin(tp)
    if origen is typing.Annotated:
        return _es_str(typing.get_args(tp)[0])
    if origen in (typing.Union, types.UnionType):
        return any(_es_str(a) for a in typing.get_args(tp) if a is not type(None))
    return False


def _lista_de_str(tp) -> bool:
    origen = typing.get_origin(tp)
    if origen in (list, set, tuple, frozenset):
        return any(_es_str(a) for a in typing.get_args(tp))
    if origen in (typing.Union, types.UnionType, typing.Annotated):
        return any(_lista_de_str(a) for a in typing.get_args(tp))
    return False


def _tope_en_tipo(tp) -> int | None:
    if typing.get_origin(tp) is typing.Annotated:
        for m in typing.get_args(tp)[1:]:
            v = getattr(m, "max_length", None)
            if v is not None:
                return v
        return _tope_en_tipo(typing.get_args(tp)[0])
    for a in typing.get_args(tp):
        if a is type(None):
            continue
        v = _tope_en_tipo(a)
        if v is not None:
            return v
    return None


def _tope(campo, lista: bool) -> int | None:
    if not lista:  # en una lista, el max_length de Field limita los elementos de la lista, no su texto
        for m in campo.metadata:
            v = getattr(m, "max_length", None)
            if v is not None:
                return v
    return _tope_en_tipo(campo.annotation)


@pytest.fixture(scope="module")
def campos_de_entrada():
    from app.main import app

    modelos: set = set()
    for ruta in app.routes:
        if isinstance(ruta, APIRoute):
            for p in ruta.dependant.body_params:
                _modelos_en(p.field_info.annotation, modelos)
    filas = []
    for m in modelos:
        for nombre, campo in m.model_fields.items():
            lista = _lista_de_str(campo.annotation)
            if _es_str(campo.annotation) or lista:
                dueno = next((c for c in m.__mro__ if nombre in getattr(c, "__annotations__", {})), m)
                filas.append((f"{dueno.__module__}.{dueno.__qualname__}", dueno.__name__, nombre,
                              _tope(campo, lista)))
    assert len(modelos) > 500, "no se encontraron los esquemas de entrada: el recorrido de rutas está roto"
    return sorted(set(filas))


def test_todo_texto_de_entrada_tiene_max_length(campos_de_entrada):
    sin = [f"{clase}.{campo}" for clase, _, campo, tope in campos_de_entrada
           if tope is None and (clase, campo) not in SIN_TOPE_PERMITIDO]
    assert not sin, (
        f"{len(sin)} campos de texto de entrada sin max_length (un texto más largo que la columna da un 500 de "
        "PostgreSQL en vez de un 422). Usa largo_de_columna(\"tabla.columna\") si va a una columna String(n), o el "
        "tipo de app/core/topes_de_texto.py que le toque:\n  " + "\n  ".join(sin[:80]))


def test_ningun_tope_supera_la_columna_del_modelo_homonimo(campos_de_entrada):
    from app.db.base import Base

    por_nombre: dict[str, list] = {}
    for mp in Base.registry.mappers:
        por_nombre.setdefault(mp.class_.__name__.lower(), []).append(mp.class_)
    mal, comprobados = [], 0
    for clase, corto, campo, tope in campos_de_entrada:
        if tope is None or (clase, campo) in TOPE_MAYOR_PERMITIDO:
            continue
        base = corto
        while True:
            nuevo = _SUFIJOS.sub("", base)
            if nuevo == base or not nuevo:
                break
            base = nuevo
        for modelo in por_nombre.get(base.lower(), []):
            col = modelo.__table__.c.get(campo)
            largo = getattr(getattr(col, "type", None), "length", None) if col is not None else None
            if largo and type(col.type).__name__ == "String":
                comprobados += 1
                if tope > largo:
                    mal.append(f"{clase}.{campo}: max_length={tope} > {modelo.__tablename__}.{campo} String({largo})")
    assert comprobados > 300, f"solo {comprobados} campos con columna homónima: la correspondencia está rota"
    assert not mal, "Topes mayores que su columna (500 en vez de 422):\n  " + "\n  ".join(mal)


def test_largo_de_columna_falla_si_la_columna_no_existe_o_no_tiene_largo():
    from app.core.topes_de_texto import largo_de_columna

    assert largo_de_columna("users.email") > 0
    with pytest.raises(LookupError):
        largo_de_columna("tabla_que_no_existe.x")
    with pytest.raises(LookupError):
        largo_de_columna("users.columna_que_no_existe")


def test_los_topes_centrales_salen_de_los_ajustes():
    from app.core import topes_de_texto as t
    from app.core.config import settings

    assert t.TOPE_LARGO == settings.MAX_TEXT_FIELD_CHARS
    if settings.MAX_REQUEST_BODY_MB:
        assert t.TOPE_DOCUMENTO == settings.MAX_REQUEST_BODY_MB * 1024 * 1024
    assert t.TOPE_ID < t.TOPE_CODIGO < t.TOPE_NOMBRE < t.TOPE_EMAIL < t.TOPE_URL < t.TOPE_LARGO


# ── 422, no 500: un texto más largo que su tope en tres rutas representativas (una por clase) ──────────────────────

def _error_de_longitud(r, campo: str, tope: int) -> None:
    assert r.status_code == 422, r.text
    cuerpo = r.json()
    assert cuerpo["code"] == "validacion", cuerpo
    errores = cuerpo["params"]["errores"]
    assert any(e["campo"] == campo and e["tipo"] == "longitud_maxima" and e.get("max") == tope for e in errores), errores
    assert "x" * 50 not in r.text  # nunca se devuelve el valor enviado


def test_a_columna_string_titulo_de_riesgo_mas_largo_que_la_columna_es_422(client, admin_token):
    from app.core.topes_de_texto import largo_de_columna
    from tests.conftest import auth

    largo = largo_de_columna("risks.title")
    r = client.post("/api/v1/risks/proyecto-cualquiera", headers=auth(admin_token),
                    json={"title": "x" * (largo + 1), "probability": "low", "impact": "low"})
    _error_de_longitud(r, "title", largo)


def test_b_columna_text_descripcion_mas_larga_que_el_ajuste_es_422(client, admin_token):
    from app.core.topes_de_texto import TOPE_LARGO
    from tests.conftest import auth

    r = client.post("/api/v1/risks/proyecto-cualquiera", headers=auth(admin_token),
                    json={"title": "Riesgo", "probability": "low", "impact": "low",
                          "description": "x" * (TOPE_LARGO + 1)})
    _error_de_longitud(r, "description", TOPE_LARGO)


def test_c_sin_columna_id_de_una_lista_mas_largo_que_un_id_es_422(client, admin_token):
    from app.core.topes_de_texto import TOPE_ID
    from tests.conftest import auth

    r = client.post("/api/v1/tasks/bulk-update", headers=auth(admin_token),
                    json={"task_ids": ["x" * (TOPE_ID + 1)], "status": "done"})
    _error_de_longitud(r, "task_ids.0", TOPE_ID)
