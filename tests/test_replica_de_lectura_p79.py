"""Réplica de lectura opcional para el BI, los informes y las exportaciones (PENDIENTE 79, pieza 8, 14-12-2026).

`app/db/lectura.py`: sin `DATABASE_READ_URL` todo va a la principal (la misma sesión de la petición); con ella, una
`TenantSession` de solo lectura con el contexto de empresa de la petición, que vuelve a la principal (con aviso) si
la réplica no responde o va más atrasada que `DATABASE_READ_MAX_LAG_S`. Aquí con SQLite (una base en fichero hace de
réplica); la prueba con PostgreSQL en streaming está en docs/RENDIMIENTO.md («Réplica de lectura»).
"""
from __future__ import annotations

import ast
import logging
import re
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from app.core.config import settings
from app.db import lectura
from app.db.session import TenantSession, engine
from app.models.documents import DocumentoFavorito

RAIZ = Path(__file__).resolve().parent.parent

#: Fichero (relativo a app/api/v1/endpoints) -> rutas (funciones) que leen por `sesion_de_lectura`.
RUTAS_EN_LA_REPLICA = {
    "dashboard.py": {"get_kpis", "projects_health_endpoint", "get_resource_load_endpoint",
                     "get_profitability_endpoint"},
    "analytics.py": {"get_olap_kpis", "get_olap_portfolio_health", "get_olap_margin_evolution",
                     "get_olap_margin_breakdown"},
    "analytics_extended.py": {"export_imputations_csv", "export_projects_csv", "export_resources_csv"},
    "profitability.py": {"_rentabilidad_de_todos"},
}


@pytest.fixture()
def replica(tmp_path, monkeypatch):
    """Una base SQLite en fichero con filas de dos empresas, como «réplica» (una tabla sin relaciones)."""
    url = f"sqlite:///{(tmp_path / 'replica.db').as_posix()}"
    escritor = create_engine(url)
    DocumentoFavorito.__table__.create(escritor)
    org_a, org_b = str(uuid.uuid4()), str(uuid.uuid4())
    with escritor.begin() as cx:
        cx.execute(DocumentoFavorito.__table__.insert(), [
            {"id": str(uuid.uuid4()), "organization_id": org, "documento_id": doc, "user_id": "u"}
            for org, doc in ((org_a, "A-1"), (org_a, "A-2"), (org_b, "B-1"))])
    escritor.dispose()
    monkeypatch.setattr(settings, "DATABASE_READ_URL", url)
    monkeypatch.setattr(lectura, "_motor", None)
    lectura.olvidar_estado()
    yield org_a, org_b
    if lectura._motor is not None:
        lectura._motor.dispose()
    lectura.olvidar_estado()


def _peticion(org):
    db = TenantSession(bind=engine)
    db.info.update(organization_id=org, is_superadmin=False, current_user=object())
    return db


def test_sin_replica_es_la_misma_sesion_de_la_peticion(monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_READ_URL", "")
    db = _peticion("x")
    with lectura.sesion_de_lectura(db, "prueba") as s:
        assert s is db
    db.close()


def test_con_replica_lee_de_ella_con_la_empresa_de_la_peticion(replica):
    org_a, _ = replica
    db = _peticion(org_a)
    with lectura.sesion_de_lectura(db, "prueba") as s:
        assert s is not db and isinstance(s, TenantSession)
        assert s.get_bind() is lectura.motor_de_lectura()
        assert s.info["organization_id"] == org_a and s.info["is_superadmin"] is False
        assert s.info["current_user"] is db.info["current_user"]
        assert sorted(f.documento_id for f in s.query(DocumentoFavorito).all()) == ["A-1", "A-2"]   # la otra no
    db.close()


def test_por_la_sesion_de_lectura_nunca_se_escribe(replica):
    org_a, _ = replica
    db = _peticion(org_a)
    with lectura.sesion_de_lectura(db, "prueba") as s:
        s.add(DocumentoFavorito(organization_id=org_a, documento_id="A-3", user_id="u"))
        with pytest.raises(RuntimeError, match="solo lectura"):
            s.flush()
        s.rollback()
        with pytest.raises(Exception, match="readonly|read-only|query_only|attempt to write"):
            s.connection().exec_driver_sql("DELETE FROM documentos_favoritos")
    db.close()


def test_atrasada_vuelve_a_la_principal_con_aviso(replica, monkeypatch, caplog):
    org_a, _ = replica
    monkeypatch.setattr(settings, "DATABASE_READ_MAX_LAG_S", 30)
    monkeypatch.setattr(lectura, "retraso_s", lambda conexion: 95.0)
    db = _peticion(org_a)
    with caplog.at_level(logging.WARNING, logger="contecflow.lectura"):
        with lectura.sesion_de_lectura(db, "prueba") as s:
            assert s is db
    assert "retraso 95.0 s > 30 s" in caplog.text and "principal" in caplog.text
    db.close()


def test_retraso_desconocido_cuenta_como_atrasada(replica, monkeypatch):
    monkeypatch.setattr(lectura, "retraso_s", lambda conexion: None)
    db = _peticion(replica[0])
    with lectura.sesion_de_lectura(db, "prueba") as s:
        assert s is db
    db.close()


def test_la_comprobacion_se_guarda_y_no_se_repite_en_cada_peticion(replica, monkeypatch):
    llamadas = []
    monkeypatch.setattr(settings, "DATABASE_READ_CHECK_S", 60)
    monkeypatch.setattr(lectura, "retraso_s", lambda conexion: llamadas.append(1) or 0.0)
    db = _peticion(replica[0])
    for _ in range(3):
        with lectura.sesion_de_lectura(db, "prueba") as s:
            assert s is not db
    assert len(llamadas) == 1
    db.close()


def test_si_no_responde_vuelve_a_la_principal_con_aviso(monkeypatch, caplog):
    monkeypatch.setattr(settings, "DATABASE_READ_URL", "postgresql+psycopg2://nadie:nada@127.0.0.1:1/nada")
    monkeypatch.setattr(settings, "DATABASE_READ_CONNECT_TIMEOUT_S", 1)
    monkeypatch.setattr(lectura, "_motor", None)
    lectura.olvidar_estado()
    db = _peticion("x")
    try:
        with caplog.at_level(logging.WARNING, logger="contecflow.lectura"):
            with lectura.sesion_de_lectura(db, "prueba") as s:
                assert s is db
        assert "no responde" in caplog.text
    finally:
        lectura._motor.dispose()
        monkeypatch.setattr(lectura, "_motor", None)
        lectura.olvidar_estado()
        db.close()


def test_el_motor_analitico_usa_su_replica_o_la_comun():
    from app.db import session
    original = (settings.ANALITICA_DATABASE_URL, settings.DATABASE_READ_URL)
    try:
        settings.ANALITICA_DATABASE_URL, settings.DATABASE_READ_URL = "", ""
        assert session._url_de_replica_analitica() == ""
        settings.DATABASE_READ_URL = "postgresql://r/x"
        assert session._url_de_replica_analitica() == "postgresql://r/x"
        settings.ANALITICA_DATABASE_URL = "postgresql://a/x"
        assert session._url_de_replica_analitica() == "postgresql://a/x"
    finally:
        settings.ANALITICA_DATABASE_URL, settings.DATABASE_READ_URL = original


def test_el_retraso_se_mide_sin_contar_una_principal_parada_como_atraso():
    sql = lectura.SQL_RETRASO
    assert "pg_is_in_recovery()" in sql and "pg_last_xact_replay_timestamp()" in sql
    assert "pg_last_wal_receive_lsn() IS NOT DISTINCT FROM pg_last_wal_replay_lsn()" in sql
    assert "pg_stat_wal_receiver" in sql


def _funciones_con_lectura(fichero: Path) -> set:
    arbol = ast.parse(fichero.read_text(encoding="utf-8"))
    return {f.name for f in ast.walk(arbol) if isinstance(f, ast.FunctionDef)
            and any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == "sesion_de_lectura" for n in ast.walk(f))}


def test_las_rutas_pesadas_leen_por_la_sesion_de_lectura():
    """Si una de estas rutas deja de leer por la réplica (o una nueva empieza), se decide aquí y en RENDIMIENTO.md."""
    carpeta = RAIZ / "app" / "api" / "v1" / "endpoints"
    for fichero, rutas in RUTAS_EN_LA_REPLICA.items():
        assert _funciones_con_lectura(carpeta / fichero) == rutas, fichero
    otras = sorted(p.name for p in carpeta.glob("*.py") if p.name not in RUTAS_EN_LA_REPLICA
                   and "sesion_de_lectura" in p.read_text(encoding="utf-8"))
    assert not otras, f"rutas nuevas en la réplica sin decidir aquí: {otras}"


def test_dentro_del_bloque_no_se_escribe_por_la_sesion_de_lectura():
    """Las escrituras de rebote (auditoría de la descarga, recibos) van por `db`, nunca por `lectura`."""
    carpeta = RAIZ / "app" / "api" / "v1" / "endpoints"
    for fichero in RUTAS_EN_LA_REPLICA:
        fuente = (carpeta / fichero).read_text(encoding="utf-8")
        assert not re.search(r"\b(audit\w*|auditar\w*)\(\s*lectura\b", fuente), fichero
        assert not re.search(r"\blectura\.(add|commit|flush|merge|delete)\(", fuente), fichero


def test_ajustes_documentados():
    ejemplo = (RAIZ / ".env.example").read_text(encoding="utf-8")
    referencia = (RAIZ / "docs" / "REFERENCIA_DE_AJUSTES.md").read_text(encoding="utf-8")
    for nombre in ("DATABASE_READ_URL", "DATABASE_READ_MAX_LAG_S", "DATABASE_READ_CHECK_S",
                   "DATABASE_READ_CONNECT_TIMEOUT_S", "DATABASE_READ_POOL_SIZE", "DATABASE_READ_MAX_OVERFLOW",
                   "DATABASE_READ_POOL_TIMEOUT"):
        assert nombre in type(settings).model_fields
        assert re.search(rf"^#?\s*{nombre}=", ejemplo, re.M), nombre
        assert f"| `{nombre}` |" in referencia, nombre
    assert settings.DATABASE_READ_URL == ""   # por defecto, sin réplica: todo a la principal


def test_el_perfil_replica_de_docker_compose():
    import yaml
    compose = yaml.safe_load((RAIZ / "docker-compose.yml").read_text(encoding="utf-8"))
    svc = compose["services"]["postgres-replica"]
    assert svc["profiles"] == ["replica"]                       # nunca con el `up` por defecto
    assert svc["network_mode"] == "service:postgres"            # replica por 127.0.0.1 sin tocar la principal
    assert svc["image"] == compose["services"]["postgres"]["image"]
    assert not svc.get("ports")
    orden = " ".join(svc["command"])
    assert "pg_basebackup" in orden and " -R" in orden and "hot_standby=on" in orden
    # PostgreSQL exige en la réplica un max_connections >= el de la principal: la misma variable.
    assert "max_connections=${POSTGRES_MAX_CONNECTIONS:-200}" in orden
    assert "max_connections=${POSTGRES_MAX_CONNECTIONS:-200}" in " ".join(compose["services"]["postgres"]["command"])
    volumen = compose["volumes"]["postgres_replica_data"]
    assert not volumen.get("external")                          # regenerable: se vuelve a copiar
