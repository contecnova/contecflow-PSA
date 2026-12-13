"""Vigilante de la demo «con 10 años de uso» (app/db/seed_parts/historia/LEEME.md).

- Siempre: cada tabla exenta del relleno tiene motivo y sigue existiendo en los modelos, y el
  descubrimiento de módulos deja el relleno el último.
- Con `SIEMBRA_DEMO_URL` (una base PostgreSQL con `python -m app.db.seed` ya ejecutado; la crea
  `python scripts/test_postgres.py --con-siembra-demo tests/test_siembra_historia_postgres.py`, punto 62):
  ninguna tabla no exenta con menos de `MINIMO` filas, ninguna persona activa de la demo con algo vacío
  al entrar, ningún proyecto o cliente con algo vacío y ningún tipo de flujo, aprobación o disparador registrado en el código sin instancias.
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_exentas_con_motivo_y_tabla_existente():
    import app.models  # noqa: F401
    from app.db.base import Base
    from app.db.seed_parts.historia.zz_relleno import EXENTAS

    sin_motivo = [t for t, m in EXENTAS.items() if not (m or "").strip() or len(m.strip()) < 15]
    assert not sin_motivo, f"exentas sin motivo explicado: {sin_motivo}"
    desaparecidas = sorted(set(EXENTAS) - set(Base.metadata.tables))
    assert not desaparecidas, f"exentas que ya no existen (quitarlas de EXENTAS): {desaparecidas}"


def test_relleno_es_el_ultimo_modulo():
    from app.db.seed_parts.historia import _modulos

    modulos = _modulos()
    nombres = [m.__name__.rsplit(".", 1)[-1] for m in modulos]
    assert "zz_relleno" in nombres
    # 13-12-2026: después del relleno solo van módulos de coherencia (`SIEMPRE`, corrigen estados sin crear filas),
    # p. ej. `p999_coherencia`, que pone el estado de las épicas (también las del relleno) según su avance.
    despues = modulos[nombres.index("zz_relleno") + 1:]
    assert all(getattr(m, "SIEMPRE", False) and "coherencia" in m.__name__ for m in despues), [m.__name__ for m in despues]
    assert all(isinstance(m.ORDEN, int) for m in modulos)


def test_detecta_flujos_de_los_editores_sin_instancias(monkeypatch):
    """PENDIENTE 74 (13-12-2026): una definición activa de un editor (p. ej. el diseño «Cambio con aprobación del CAB»
    de `p61`) cuyo proceso `flujo_<tipo>_<id>` no tiene instancias cuenta como vacío; una inactiva o con instancias, no."""
    from types import SimpleNamespace

    from app.db.seed_parts.historia import _completitud
    from app.services.bpm.flujos import adaptadores, registro

    defs = {"a": SimpleNamespace(activo=True, nombre="Cambio con aprobación del CAB"),
            "b": SimpleNamespace(activo=False, nombre="Apagado"),
            "c": SimpleNamespace(activo=True, nombre="Con instancias")}
    falso = SimpleNamespace(ids=lambda db, org: list(defs), leer=lambda db, org, i: defs[i])
    monkeypatch.setattr(adaptadores, "ADAPTADORES", {"disenador_sd": falso})
    con_instancias = [(registro.clave_de_proceso("disenador_sd", "c"),)]
    conexion = SimpleNamespace(execute=lambda *a, **k: con_instancias)
    monkeypatch.setattr("sqlalchemy.orm.Session", lambda bind: _Nada())
    assert _completitud.definiciones_sin_instancias(conexion, "org") == ["disenador_sd: Cambio con aprobación del CAB"]


class _Nada:
    def __enter__(self):
        return None

    def __exit__(self, *a):
        return False


@pytest.mark.skipif(not os.environ.get("SIEMBRA_DEMO_URL"), reason="sin SIEMBRA_DEMO_URL (base demo sembrada)")
def test_ninguna_tabla_de_la_demo_por_debajo_del_minimo():
    from medir_siembra_demo import medir

    r = medir(os.environ["SIEMBRA_DEMO_URL"])
    assert r["tablas"] > 500, r["tablas"]
    assert not r["cortas"], f"{len(r['cortas'])} tablas con menos de {r['minimo']} filas: {r['cortas']}"


@pytest.mark.skipif(not os.environ.get("SIEMBRA_DEMO_URL"), reason="sin SIEMBRA_DEMO_URL (base demo sembrada)")
def test_nada_vacio_en_la_demo_personas_proyectos_clientes_flujos():
    from medir_siembra_demo import medir

    r = medir(os.environ["SIEMBRA_DEMO_URL"])
    assert r["personas_activas"] >= 10, r["personas_activas"]
    assert not r["personas_con_vacios"], f"personas con algo vacío: {r['personas_con_vacios']}"
    assert not r["proyectos_con_vacios"], f"proyectos con algo vacío: {r['proyectos_con_vacios']}"
    assert not r["clientes_con_vacios"], f"clientes con algo vacío: {r['clientes_con_vacios']}"
    vacios = {k: v for k, v in r["flujos_sin_instancias"].items() if v}
    assert not vacios, f"tipos de flujo sin instancias: {vacios}"
