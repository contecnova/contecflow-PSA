"""`make consultas-lentas` no enseña valores ni pierde filas (PENDIENTE 13, verificación de la pila, 14-12-2026).

Al levantar la pila se vio, en `pg_stat_statements`, una entrada de 3 792 llamadas con el texto TAL CUAL
(`... predicted_resolution_minutes = 425, predicted_severity = 'medium' ...`): PostgreSQL normaliza casi siempre,
pero no lo garantiza. El script decía «no muestra datos de nadie»; ahora lo asegura él. Y leía con el rol de la
aplicación, que ve `<insufficient privilege>` en las consultas de los demás roles.
"""
import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import consultas_lentas as cl  # noqa: E402


def test_tapa_cadenas_y_numeros_y_respeta_los_parametros():
    sql = ("UPDATE sd_tickets SET predicted_resolution_minutes = 425, predicted_severity = 'medium', "
           "escalation_risk_score = 0.492, nota = 'O''Brien', n = -3, e = 1e-5 WHERE id = $1 AND x = E'a\\b'")
    tapado = cl.tapar_literales(sql)
    for valor in ("425", "medium", "0.492", "Brien", "-3", "1e-5", "a\\b"):
        assert valor not in tapado, valor
    assert "$1" in tapado
    assert tapado.count("?") == 7


def test_no_toca_identificadores_con_cifras():
    sql = "SELECT count(t.id) AS count_1, t2.col3 FROM tabla_2024 t2 WHERE t2.v = $12"
    assert cl.tapar_literales(sql) == sql


def test_lee_con_el_rol_propietario_si_existe():
    fuente = inspect.getsource(cl.main)
    assert 'getattr(settings, "DATABASE_MIGRATIONS_URL", None) or settings.DATABASE_URL' in fuente
    assert "tapar_literales(" in fuente
