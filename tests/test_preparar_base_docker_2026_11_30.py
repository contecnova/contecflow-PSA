"""30-11-2026: `setup docker` prepara la base antes de migrar (scripts/docker_stack.py::preparar_base).

Probado además a mano contra Docker real: volumen creado con postgres:16-alpine (datcollversion NULL) y
abierto con pgvector/pgvector:pg16 → primera pasada reindexa y anota, segunda no repite, datos intactos.
"""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import docker_stack as d  # noqa: E402


class _Env:
    def leer(self, k):
        return {"POSTGRES_USER": "postgres", "POSTGRES_DB": "prueba"}.get(k, "")


def _preparar(monkeypatch, estado):
    ejecutadas = []

    def psql(env, sql):
        ejecutadas.append(sql)
        if sql.startswith("SELECT coalesce(datcollversion"):
            return types.SimpleNamespace(returncode=0, stdout=f"{estado['guardada']}|{estado['real']}|{estado['comentario']}", stderr="")
        if sql.startswith("COMMENT ON DATABASE"):
            estado["comentario"] = sql.split("IS '", 1)[1].rstrip("'")
        if "pg_available_extensions" in sql:
            return types.SimpleNamespace(returncode=0, stdout="1", stderr="")
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(d, "_psql", psql)
    monkeypatch.setattr(d, "compose", lambda *a, **k: types.SimpleNamespace(returncode=0))
    monkeypatch.setattr(d, "esperar_sano", lambda *a, **k: True)
    d.preparar_base(_Env())
    return ejecutadas


def test_desde_alpine_reindexa_una_sola_vez_y_conserva_otros_comentarios(monkeypatch):
    estado = {"guardada": "", "real": "2.36", "comentario": "base de produccion"}
    primera = _preparar(monkeypatch, estado)
    assert any(s.startswith("REINDEX DATABASE") for s in primera)
    assert not any("REFRESH COLLATION" in s for s in primera)      # desde NULL PostgreSQL no lo permite
    assert "contecflow:intercalacion=2.36" in estado["comentario"]
    assert "base de produccion" in estado["comentario"]
    segunda = _preparar(monkeypatch, estado)
    assert not any(s.startswith("REINDEX DATABASE") for s in segunda)


def test_base_nueva_con_version_igual_no_reindexa_y_activa_pgvector(monkeypatch):
    estado = {"guardada": "2.36", "real": "2.36", "comentario": ""}
    ejecutadas = _preparar(monkeypatch, estado)
    assert not any(s.startswith("REINDEX DATABASE") for s in ejecutadas)
    assert "CREATE EXTENSION IF NOT EXISTS vector" in ejecutadas
    # 14-12-2026 (PENDIENTE 13): una base sin la extensión dejaba vacíos los paneles de consultas lentas.
    assert "CREATE EXTENSION IF NOT EXISTS pg_stat_statements" in ejecutadas


def test_cambio_de_glibc_con_version_guardada_reindexa_y_refresca(monkeypatch):
    estado = {"guardada": "2.31", "real": "2.36", "comentario": ""}
    ejecutadas = _preparar(monkeypatch, estado)
    assert any(s.startswith("REINDEX DATABASE") for s in ejecutadas)
    assert any("REFRESH COLLATION VERSION" in s for s in ejecutadas)


def test_el_arranque_prepara_la_base_antes_de_levantar_todo():
    import inspect
    fuente = inspect.getsource(d.arrancar)
    # 01-12-2026: primero se construyen las imágenes y luego `up -d`. 02-12-2026: de una en una
    # (`for servicio in ("migrate", "web")` + `"build"`); el test seguía buscando `"build", "migrate", "web"`.
    assert (fuente.index("preparar_base(env)") < fuente.index('for servicio in ("migrate", "web")')
            < fuente.index('"build"') < fuente.index('"up", "-d")'))


def test_si_compose_up_falla_ensena_el_error_real_y_la_salida_del_429(monkeypatch, capsys):
    """09-12-2026 (PENDIENTE 48): con Docker Hub dando 429 el contenedor ni existía y el setup solo decía
    «La base de datos no arranca» con un log vacío. Ahora enseña el error de compose y cómo salir."""
    import pytest
    error = ("Image pgvector/pgvector:pg16 Pulling\nError response from daemon: unknown: failed to resolve reference "
             "\"docker.io/pgvector/pgvector:pg16\": unexpected status: 429 Too Many Requests")
    monkeypatch.setattr(d, "compose", lambda *a, **k: types.SimpleNamespace(returncode=1, stdout="", stderr=error))
    monkeypatch.setattr(d, "esperar_sano", lambda *a, **k: pytest.fail("no debe esperar a un contenedor que no existe"))
    with pytest.raises(SystemExit):
        d.preparar_base(_Env())
    salida = capsys.readouterr()
    texto = salida.out + salida.err
    assert "429 Too Many Requests" in texto
    assert "registry-mirrors" in texto and "docker login" in texto


def test_compose_pasa_los_paquetes_opcionales_del_env_a_la_construccion():
    """09-12-2026 (PENDIENTE 48): CON_MEDIOS/CON_OFIMATICA/CON_OCR/CON_EXTRAS_DOCUMENTOS se fijan en el .env."""
    compose = (Path(__file__).resolve().parents[1] / "docker-compose.yml").read_text(encoding="utf-8")
    for arg in ("CON_MEDIOS", "CON_OFIMATICA", "CON_OCR", "CON_EXTRAS_DOCUMENTOS"):
        assert f"{arg}: ${{{arg}:-1}}" in compose
