"""PENDIENTE 40 (09-12-2026): el coste de los vectores en `AIUsageLog` y el tope diario de gasto en IA.

- Cada llamada de vectores a un proveedor deja su fila en `AIUsageLog` (módulo `vectores`, tokens y coste).
- El precio sale del catálogo: sección `_vectores` de `ai_models.json` (los modelos de vectores no van en la lista de
  chat); sin precio, 0 y los tokens registrados.
- Los vectores cuentan para el tope diario de la empresa (`AI_DAILY_BUDGET_USD`) como `call_ai`: gastado, no se llama
  al proveedor (se cae al modelo local o al texto completo).
"""
from __future__ import annotations

import pytest


@pytest.fixture()
def proveedor(db, monkeypatch):
    from app.models.ai_providers import AIProvider
    from app.services.conocimiento import ajustes, vectores
    p = AIProvider(organization_id="1", name="Vectores de prueba", provider="openai")
    db.add(p)
    db.commit()
    monkeypatch.setattr(vectores, "_proveedor_de_ia", lambda db_, org: p)
    original = ajustes.texto
    monkeypatch.setattr(ajustes, "texto", lambda db_, clave, org: "emb-prueba"
                        if clave == "CONOCIMIENTO_VECTORES_MODELO" else original(db_, clave, org))
    llamadas = []

    def falso(prov, modelo, textos):
        llamadas.append(modelo)
        return [[0.1, 0.2] for _ in textos], 1000

    monkeypatch.setattr(vectores, "_llamar_endpoint", falso)
    return p, llamadas


def _usos(db):
    from app.models.ai_providers import AIUsageLog
    return db.query(AIUsageLog).filter(AIUsageLog.organization_id == "1", AIUsageLog.module == "vectores").all()


def test_cada_llamada_deja_tokens_y_coste_del_catalogo(db, proveedor, monkeypatch):
    from app.services.ai_provider_service import catalogo
    from app.services.conocimiento import vectores
    monkeypatch.setattr(catalogo, "PRECIOS_DE_VECTORES", {"openai": [{"id": "emb-prueba", "cost_in": 2.0}]})
    v, firma = vectores._codificar_con_ia(db, "1", ["uno", "dos"], None)
    assert len(v) == 2 and firma == "ia:openai:emb-prueba"
    usos = _usos(db)
    assert len(usos) == 1
    u = usos[0]
    assert u.tokens_in == 1000 and u.tokens_out == 0 and u.success is True and u.provider_id == proveedor[0].id
    assert u.cost_usd == pytest.approx(0.002)


def test_sin_precio_en_el_catalogo_el_coste_es_cero_y_los_tokens_quedan(db, proveedor, monkeypatch):
    from app.services.ai_provider_service import catalogo
    from app.services.conocimiento import vectores
    monkeypatch.setattr(catalogo, "PRECIOS_DE_VECTORES", {})
    vectores._codificar_con_ia(db, "1", ["uno"], None)
    (u,) = _usos(db)
    assert u.tokens_in == 1000 and u.cost_usd == 0


def test_con_el_tope_diario_gastado_no_se_llama_al_proveedor(db, proveedor, monkeypatch):
    from app.services.ai_provider_service import catalogo, gasto
    from app.services.conocimiento import vectores
    monkeypatch.setattr(catalogo, "PRECIOS_DE_VECTORES", {"openai": [{"id": "emb-prueba", "cost_in": 2.0}]})
    monkeypatch.setattr(gasto, "presupuesto_diario", lambda db_, org: 0.001)
    _, llamadas = proveedor
    assert vectores._codificar_con_ia(db, "1", ["uno"], None) != (None, None)   # 0 gastado: pasa y gasta 0,002
    assert vectores._codificar_con_ia(db, "1", ["dos"], None) == (None, None)   # tope (0,001) superado
    assert llamadas == ["emb-prueba"] and len(_usos(db)) == 1


def test_el_catalogo_tiene_la_seccion_de_precios_de_vectores():
    import json
    from pathlib import Path
    datos = json.loads((Path(__file__).resolve().parents[1] / "app/core/ai_models.json").read_text(encoding="utf-8"))
    assert isinstance(datos.get("_vectores"), dict)
    for proveedor, modelos in datos["_vectores"].items():
        assert proveedor in datos["_proveedores"], proveedor
        for m in modelos:
            assert m.get("id") and float(m.get("cost_in", -1)) >= 0, m
