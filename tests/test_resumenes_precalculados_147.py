"""Resúmenes precalculados de cumplimiento, presupuestos y rentabilidad (PENDIENTE 147, 22-12-2026).

`app/services/resumenes_precalculados.py`: la ruta lee el resumen guardado si vale (misma versión, mismo día, no más
viejo que `RESUMENES_PRECALCULADOS_MAX_EDAD_S` y sin escrituras vigiladas desde el cálculo); si no, calcula en vivo y
lo guarda. La tarea (`recalcular_empresa`) rehace solo lo que ya no vale, siembra lo de por defecto y borra lo que no
se lee. Aquí con SQLite y Redis sustituido (las marcas de cambios se simulan con `sin_cambios_desde`).
"""
from __future__ import annotations

import ast
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.core.config import settings
from app.services import resumenes_precalculados as rp

RAIZ = Path(__file__).resolve().parent.parent
TIPO = "prueba.tipo"


# ── Piezas sin base ───────────────────────────────────────────────────────────

def test_la_clave_no_depende_del_orden_ni_de_los_vacios():
    assert rp.clave_de({"year": 2026, "ambito": None, "estado": ""}) == rp.clave_de({"year": 2026})
    assert rp.clave_de({"a": 1, "b": 2}) == rp.clave_de({"b": 2, "a": 1})
    assert rp.clave_de({"year": 2026}) != rp.clave_de({"year": 2025})
    assert len(rp.clave_de({})) == 64


def test_las_fechas_de_los_parametros_se_guardan_como_texto():
    from datetime import date
    assert rp.limpios({"desde": date(2026, 1, 1), "hasta": None}) == {"desde": "2026-01-01"}


def test_los_tipos_por_defecto_estan_todos_calculados():
    for tipo in rp.tipos_activos():
        assert tipo in rp.CALCULOS
    assert set(settings.RESUMENES_PRECALCULADOS_TIPOS.split(",")) == set(rp.CALCULOS)


def _fila(**cambios):
    from app.core import timeutil
    from app.models.resumenes_precalculados import ResumenPrecalculado
    datos = dict(organization_id="org", tipo="presupuestos.resumen", clave="k", parametros={}, datos={"x": 1},
                 tablas=["budgets"], dia=timeutil.today(), version=rp.CALCULOS["presupuestos.resumen"].version,
                 calculado_en=datetime.now(timezone.utc) - timedelta(seconds=10))
    datos.update(cambios)
    return ResumenPrecalculado(**datos)


@pytest.mark.parametrize("cambios, sin_cambios, esperado", [
    ({}, True, True),
    ({}, False, False),                                                    # se escribió algo vigilado
    ({"version": 999}, True, False),                                       # cambió el cálculo
    ({"dia": datetime(2000, 1, 1).date()}, True, False),                   # de otro día
    ({"calculado_en": datetime.now(timezone.utc) - timedelta(hours=5)}, True, False),   # demasiado viejo
    ({"tipo": "no.existe"}, True, False),
])
def test_cuando_vale_un_resumen(monkeypatch, cambios, sin_cambios, esperado):
    from app.core import cache_hasta_que_cambie
    monkeypatch.setattr(cache_hasta_que_cambie, "sin_cambios_desde", lambda *_a: sin_cambios)
    assert rp.vale(_fila(**cambios), "org", 1800) is esperado


def test_sin_redis_no_se_usa_y_va_por_la_cache_de_siempre(monkeypatch):
    from app.core import cache_compartida

    class _Sesion:
        info = {"organization_id": "org", "is_superadmin": False}

    monkeypatch.setattr(cache_compartida, "cliente", lambda: None)
    assert rp.servir(_Sesion(), "presupuestos.resumen", {}, lambda: "respaldo") == ("respaldo", None)


def test_apagado_no_se_usa(monkeypatch):
    monkeypatch.setattr(settings, "RESUMENES_PRECALCULADOS_ACTIVO", False)
    assert rp.tipos_activos() == []
    assert rp.activo("presupuestos.lista") is False


def test_la_cabecera_lleva_la_hora_del_calculo():
    momento = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)
    assert rp.cabecera(momento) == {"X-Calculado-En": "2026-12-22T10:00:00+00:00"}
    assert rp.cabecera(None) == {}


# ── Con base (SQLite) ─────────────────────────────────────────────────────────

@pytest.fixture()
def con_tipo_de_prueba(monkeypatch):
    """Un tipo de prueba que cuenta sus cálculos, Redis «presente» y las marcas controladas por el test."""
    from app.core import cache_compartida, cache_hasta_que_cambie
    llamadas = []
    marcas = {"sin_cambios": True}

    def calcular(_db, org, p):
        llamadas.append((org, p))
        return {"org": org, "p": p, "n": len(llamadas)}

    monkeypatch.setitem(rp.CALCULOS, TIPO, rp.Calculo(1, calcular, lambda: [{"year": 2026}]))
    monkeypatch.setattr(settings, "RESUMENES_PRECALCULADOS_TIPOS", TIPO)
    monkeypatch.setattr(settings, "RESUMENES_PRECALCULADOS_ACTIVO", True)
    monkeypatch.setattr(cache_compartida, "cliente", lambda: object())
    monkeypatch.setattr(cache_hasta_que_cambie, "sin_cambios_desde", lambda *_a: marcas["sin_cambios"])
    return llamadas, marcas


def test_la_ruta_calcula_una_vez_y_despues_lee_lo_guardado(db, seed_multitenant, con_tipo_de_prueba):
    from app.db.session import con_empresa
    from app.models.resumenes_precalculados import ResumenPrecalculado
    llamadas, marcas = con_tipo_de_prueba
    org = "org-a-test"                                         # ORG_A_ID de `seed_multitenant` (conftest)
    with con_empresa(db, org):
        datos, cuando = rp.servir(db, TIPO, {"year": 2026}, lambda: pytest.fail("no debe ir al respaldo"))
        assert datos["n"] == 1 and cuando is not None
        datos2, cuando2 = rp.servir(db, TIPO, {"year": 2026}, lambda: pytest.fail("no debe ir al respaldo"))
        assert datos2 == datos and len(llamadas) == 1          # leído, no recalculado
        assert cuando2 == cuando
        fila = db.get(ResumenPrecalculado, (org, TIPO, rp.clave_de({"year": 2026})))
        assert fila.leido_en is not None and fila.duracion_ms is not None
        marcas["sin_cambios"] = False                          # alguien escribió en una tabla vigilada
        datos3, _ = rp.servir(db, TIPO, {"year": 2026}, lambda: pytest.fail("no debe ir al respaldo"))
        assert datos3["n"] == 2 and len(llamadas) == 2


def test_las_tablas_continuas_no_se_guardan_como_vigiladas(db, seed_multitenant, con_tipo_de_prueba, monkeypatch):
    from app.core import cache_hasta_que_cambie
    from app.db.session import con_empresa
    from app.models.resumenes_precalculados import ResumenPrecalculado
    monkeypatch.setattr(cache_hasta_que_cambie, "calcular_anotando",
                        lambda calcular: (calcular(), ["budgets", "imputations", "tasks"], 0.0))
    org = "org-a-test"
    with con_empresa(db, org):
        rp.calcular_y_guardar(db, org, TIPO, {}, leido=False)
        db.commit()
        fila = db.get(ResumenPrecalculado, (org, TIPO, rp.clave_de({})))
        assert fila.tablas == ["budgets"]
        assert fila.leido_en is None


def test_la_tarea_siembra_rehace_lo_que_no_vale_y_olvida_lo_que_nadie_lee(db, seed_multitenant, con_tipo_de_prueba):
    from app.db.session import con_empresa
    from app.models.resumenes_precalculados import ResumenPrecalculado
    llamadas, marcas = con_tipo_de_prueba
    org = "org-a-test"
    with con_empresa(db, org):
        r = rp.recalcular_empresa(db, org)                     # siembra el de por defecto
        assert r["recalculados"] == 1 and len(llamadas) == 1
        r = rp.recalcular_empresa(db, org)                     # nada cambió: no rehace
        assert r == {**r, "recalculados": 0, "vigentes": 1}
        marcas["sin_cambios"] = False
        r = rp.recalcular_empresa(db, org)                     # cambió algo vigilado: lo rehace
        assert r["recalculados"] == 1 and len(llamadas) == 2
        # Uno pedido por una pantalla hace mucho y no leído desde entonces: se borra.
        marcas["sin_cambios"] = True
        rp.calcular_y_guardar(db, org, TIPO, {"year": 1999}, leido=True)
        fila = db.get(ResumenPrecalculado, (org, TIPO, rp.clave_de({"year": 1999})))
        fila.leido_en = datetime.now(timezone.utc) - timedelta(days=settings.RESUMENES_PRECALCULADOS_SIN_USO_DIAS + 1)
        db.commit()
        r = rp.recalcular_empresa(db, org)
        assert r["olvidados"] == 1
        assert db.get(ResumenPrecalculado, (org, TIPO, rp.clave_de({"year": 1999}))) is None


def test_un_calculo_que_falla_no_para_los_demas_y_la_tarea_lo_dice(db, seed_multitenant, con_tipo_de_prueba,
                                                                    monkeypatch):
    from app.db.session import con_empresa
    from app.services.trabajos_de_fondo import FalloParcial

    def rompe(*_a):
        raise RuntimeError("roto")

    monkeypatch.setitem(rp.CALCULOS, "prueba.rota", rp.Calculo(1, rompe, lambda: [{}]))
    monkeypatch.setattr(settings, "RESUMENES_PRECALCULADOS_TIPOS", f"{TIPO},prueba.rota")
    llamadas, _ = con_tipo_de_prueba
    with con_empresa(db, "org-a-test"), pytest.raises(FalloParcial):
        rp.recalcular_empresa(db, "org-a-test")
    assert len(llamadas) == 1                                  # el bueno sí se calculó


def test_la_empresa_de_otro_no_usa_el_resumen(db, seed_multitenant, con_tipo_de_prueba):
    from app.db.session import con_empresa
    with con_empresa(db, "org-a-test"):
        assert rp.servir(db, TIPO, {}, lambda: "en vivo", empresa="org-b-test") == ("en vivo", None)


# ── Estructura, ajustes y documentación ──────────────────────────────────────

def test_la_migracion_va_tras_la_ultima_y_tiene_vuelta_atras():
    versiones = RAIZ / "alembic" / "versions"
    fuente = (versiones / "385_resumenes_precalculados.py").read_text(encoding="utf-8")
    assert 'revision = "385_resumenes_precalculados"' in fuente
    anterior = re.search(r'down_revision = "([^"]+)"', fuente).group(1)
    assert (versiones / f"{anterior}.py").exists()
    arbol = ast.parse(fuente)
    assert {f.name for f in arbol.body if isinstance(f, ast.FunctionDef)} >= {"upgrade", "downgrade"}


def test_el_modelo_tiene_empresa_obligatoria_y_clave_por_empresa():
    from app.models.resumenes_precalculados import ResumenPrecalculado
    tabla = ResumenPrecalculado.__table__
    assert tabla.c.organization_id.nullable is False
    assert [c.name for c in tabla.primary_key.columns] == ["organization_id", "tipo", "clave"]


def test_la_demo_no_inventa_resumenes():
    from app.db.seed_parts.historia.zz_relleno import EXENTAS
    assert "resumenes_precalculados" in EXENTAS


def test_el_servicio_no_importa_la_api():
    fuente = (RAIZ / "app/services/resumenes_precalculados.py").read_text(encoding="utf-8")
    assert "app.api" not in fuente and "fastapi" not in fuente


def test_las_rutas_pesadas_pasan_por_el_resumen():
    for fichero, texto in (("budgets.py", "resumenes.servir("), ("profitability.py", '"rentabilidad.cartera"'),
                           ("governance.py", '"cumplimiento.informe"'), ("grc.py", '"cumplimiento.informe"')):
        assert texto in (RAIZ / "app/api/v1/endpoints" / fichero).read_text(encoding="utf-8"), fichero


def test_ajustes_documentados():
    ejemplo = (RAIZ / ".env.example").read_text(encoding="utf-8")
    referencia = (RAIZ / "docs" / "REFERENCIA_DE_AJUSTES.md").read_text(encoding="utf-8")
    nombres = [n for n in type(settings).model_fields if n.startswith("RESUMENES_PRECALCULADOS_")]
    assert len(nombres) == 8
    for nombre in nombres:
        assert re.search(rf"^#?\s*{nombre}=", ejemplo, re.M), nombre
        assert f"| `{nombre}` |" in referencia, nombre
    assert settings.RESUMENES_PRECALCULADOS_MAX_EDAD_S > (settings.RESUMENES_PRECALCULADOS_REFRESCO_S
                                                         + settings.RESUMENES_PRECALCULADOS_CADA_MIN * 60)
