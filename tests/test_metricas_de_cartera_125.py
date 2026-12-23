"""PENDIENTE 125: las teselas de cartera (ingresos, costes, margen) comparten el cálculo por la caché del panel."""
from datetime import date

from app.services.metrics import paneles


def test_las_tres_teselas_pasan_por_la_cache_del_panel(monkeypatch):
    llamadas = []

    def _cache(nombre, db, org, calcular, **filtros):
        llamadas.append((nombre, filtros))
        return calcular()

    monkeypatch.setattr(paneles, "con_cache_del_panel", _cache)
    monkeypatch.setattr(paneles, "_rentabilidad_en_vivo", lambda db, d, h: (100.0, 40.0))

    class _Db:
        info = {"organization_id": "org-1"}

    d, h = date(2026, 1, 1), date(2026, 3, 31)
    assert paneles.metric_panel_ingresos(_Db(), d, h, 10)[0][0]["value"] == 100.0
    assert paneles.metric_panel_costes(_Db(), d, h, 10)[0][0]["value"] == 40.0
    assert paneles.metric_panel_margen_bruto(_Db(), d, h, 10)[0][0]["value"] == 60.0
    # La misma entrada para las tres: mismo nombre y mismo periodo.
    assert {(n, tuple(sorted(f.items()))) for n, f in llamadas} == {
        ("panel.rentabilidad_cartera", (("desde", "2026-01-01"), ("hasta", "2026-03-31")))}
