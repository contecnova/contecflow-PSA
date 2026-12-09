"""09-12-2026 (PENDIENTE 48): una base nueva (setup demo/clean en Docker) se crea desde los modelos + `stamp head`
(scripts/migrar.py) y se quedaba sin las vistas semánticas `ana_v_*` del motor analítico, que crean las migraciones
215/235/237/239. Cada métrica de los cuadros de mando daba 500 («relation "ana_v_imputaciones" does not exist»).
Encontrado con los E2E contra `./setup.sh demo`."""
import sys
from pathlib import Path

import sqlalchemy as sa

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))


def test_base_nueva_crea_las_vistas_del_motor_analitico(tmp_path, monkeypatch):
    import migrar
    from app.core.config import settings
    from app.services.analitica.catalogo import vistas
    url = f"sqlite:///{tmp_path / 'nueva.db'}"
    monkeypatch.setattr(settings, "DATABASE_MIGRATIONS_URL", url, raising=False)
    assert migrar.main() == 0
    motor = sa.create_engine(url)
    try:
        hechas = set(sa.inspect(motor).get_view_names())
        tablas = set(sa.inspect(motor).get_table_names())
    finally:
        motor.dispose()
    esperadas = set(vistas.vistas_de_semilla(vistas.solo_con_tablas(vistas.semilla("entidades"), tablas)))
    assert "ana_v_imputaciones" in esperadas
    assert esperadas <= hechas, sorted(esperadas - hechas)


def test_una_base_ya_creada_sin_vistas_las_recupera_al_migrar(tmp_path, monkeypatch, capsys):
    """Las instalaciones nuevas desde el 01-12-2026 ya están en la cabeza sin vistas: `migrar` las recupera solo."""
    import migrar
    from app.core.config import settings
    url = f"sqlite:///{tmp_path / 'existente.db'}"
    monkeypatch.setattr(settings, "DATABASE_MIGRATIONS_URL", url, raising=False)
    assert migrar.main() == 0
    motor = sa.create_engine(url)
    with motor.begin() as c:
        for v in sa.inspect(motor).get_view_names():
            c.execute(sa.text(f"DROP VIEW {v}"))
    motor.dispose()
    migrar._asegurar_vistas_analiticas(url)
    assert "Vistas analíticas recuperadas" in capsys.readouterr().out
    motor = sa.create_engine(url)
    try:
        assert "ana_v_imputaciones" in sa.inspect(motor).get_view_names()
    finally:
        motor.dispose()
    migrar._asegurar_vistas_analiticas(url)          # con todas presentes no hace nada
    assert "recuperadas" not in capsys.readouterr().out
