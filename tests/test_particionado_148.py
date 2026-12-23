"""Particionado de `audit_logs`, `notifications` e `imputations` (PENDIENTE 148, migración 386).

En SQLite no hay particiones: se prueba la forma (migración, módulo, modelos, ajustes), que lo de PostgreSQL no hace
nada en SQLite y que la cabeza de la cadena se sigue leyendo como siempre sin la tabla de cabezas.

Lo de PostgreSQL de verdad (disparadores que sustituyen a la clave única, a `ux_audit_logs_cadena` y a las claves
ajenas hacia `imputations`) corre solo con `PARTICIONADO_TEST_PG_URL`: una base DESECHABLE ya migrada a la 386 (cada
prueba trabaja en una transacción que se deshace). La ida y vuelta con 2,3 millones de filas está medida en
docs/RENDIMIENTO.md y en el CHANGELOG.
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from app.db import particiones as P

RAIZ = Path(__file__).resolve().parents[1]
PG = os.getenv("PARTICIONADO_TEST_PG_URL")


def _migracion():
    ruta = RAIZ / "alembic" / "versions" / "386_particionar_tablas_grandes.py"
    spec = importlib.util.spec_from_file_location("m386", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── Forma ────────────────────────────────────────────────────────────────────

def test_la_migracion_386_va_tras_la_385_y_coincide_con_el_modulo():
    m = _migracion()
    assert m.revision == "386_particionar_tablas_grandes"
    assert m.down_revision == "385_resumenes_precalculados"
    assert tuple((t, c) for t, c, _ in m.TABLAS) == tuple((t.tabla, t.clave) for t in P.TABLAS[2:])
    assert callable(m.upgrade) and callable(m.downgrade) and callable(m.convertir)


def test_sin_retencion_la_cadena_y_las_imputaciones():
    """La cadena es la evidencia y las imputaciones registro contable: nunca se borran por particiones."""
    from app.db.bloqueo_legal import TIPOS
    por_tabla = {t.tabla: t for t in P.TABLAS}
    assert por_tabla["audit_logs"].tipo_de_retencion is None
    assert por_tabla["imputations"].tipo_de_retencion is None
    assert por_tabla["notifications"].tipo_de_retencion == "notifications"
    assert "notifications" in TIPOS


def test_columnas_de_particion_obligatorias_en_los_modelos():
    from app.models.avisos import Aviso
    from app.models.enterprise import AuditLog
    from app.models.imputation import Imputation
    assert AuditLog.__table__.c.created_at.nullable is False
    assert Aviso.__table__.c.created_at.nullable is False
    assert Imputation.__table__.c.date.nullable is False


def test_lo_unico_sin_fecha_se_sustituye_y_se_rehace_al_bajar():
    m = _migracion()
    assert set(m.UNICO_SUSTITUIDO) == {"ux_audit_logs_cadena", "uq_notifications_clave_unica"}
    for nombre, (tabla, _sustituto, rehacer) in m.UNICO_SUSTITUIDO.items():
        assert nombre in rehacer and tabla in rehacer
    assert m.SOLO_PARTICIONADA == {"ix_notifications_clave_unica"}


def test_la_purga_del_dueno_borra_tambien_la_cabeza_y_el_candado_es_el_de_la_aplicacion():
    from app.db import auditoria_inmutable as A
    assert "audit_log_chain_heads" in A._funcion_de_purga_pg()
    cuerpo = A._funcion_de_cabezas_pg()
    assert "pg_advisory_xact_lock(hashtext('audit:' || k))" in cuerpo   # = cadena_auditoria._cabeza
    assert "NEW.seq <= actual" in cuerpo and "unique_violation" in cuerpo


def test_ajustes_nuevos_documentados():
    from app.core.config import settings
    assert settings.PARTICIONES_ANIOS_AL_MIGRAR >= 1
    assert settings.PARTICIONES_CONSERVAR_TABLA_ANTERIOR in (True, False)
    for fichero in (".env.example", "docs/REFERENCIA_DE_AJUSTES.md"):
        texto = (RAIZ / fichero).read_text(encoding="utf-8")
        assert "PARTICIONES_ANIOS_AL_MIGRAR" in texto and "PARTICIONES_CONSERVAR_TABLA_ANTERIOR" in texto


def test_la_paridad_sabe_lo_que_va_por_disparador():
    import sys
    sys.path.insert(0, str(RAIZ))
    from scripts import paridad_postgres as par
    assert "ix_notifications_clave_unica" in par.INDICES_SOLO_POSTGRES
    assert "audit_log_chain_heads" in par.TABLAS_FUERA_DEL_MODELO
    assert "uq_notifications_clave_unica" in par.RESTRICCIONES_POR_DISPARADOR
    assert set(par.CLAVES_AJENAS_POR_DISPARADOR) == {("timer_sessions", "imputation_id"),
                                                     ("sd_ticket_time_logs", "imputation_id")}


# ── SQLite: nada de esto hace nada y la cadena sigue igual ───────────────────

def test_en_sqlite_no_hace_nada(tmp_path):
    from app.db import auditoria_inmutable as A
    motor = create_engine(f"sqlite:///{(tmp_path / 'p.db').as_posix()}")
    with motor.begin() as cx:
        _migracion().convertir(cx)
        assert A._particiones_de_auditoria(cx) == []
        A.proteger_particion(cx, "audit_logs_p2026")
        A.instalar_cabezas(cx)
        A.quitar_cabezas(cx)
        assert P.particionada(cx, "audit_logs") is False
        assert cx.execute(text("SELECT name FROM sqlite_master WHERE name = 'audit_log_chain_heads'")).first() is None
    motor.dispose()


def test_la_cabeza_sin_tabla_de_cabezas_se_lee_como_siempre(tmp_path):
    from app.db import cadena_auditoria as C
    from app.models.enterprise import AuditLog
    motor = create_engine(f"sqlite:///{(tmp_path / 'c.db').as_posix()}")
    AuditLog.__table__.create(motor)
    with motor.begin() as cx:
        for seq in (1, 2):
            cx.execute(text("INSERT INTO audit_logs (id, organization_id, action, resource, created_at, seq, prev_hash, "
                            "entry_hash) VALUES (:i, 'o', 'A', 'r', CURRENT_TIMESTAMP, :s, 'p', :h)"),
                       {"i": f"a{seq}", "s": seq, "h": f"h{seq}"})
        assert C._cabeza(cx, "o") == (2, "h2")
        assert C._cabeza(cx, "otra") == (0, C.CERO)
    motor.dispose()


# ── PostgreSQL de verdad (base desechable ya en la 386) ──────────────────────

pg = pytest.mark.skipif(not PG, reason="sin PARTICIONADO_TEST_PG_URL (PostgreSQL desechable migrado a la 386)")


@pytest.fixture
def cx():
    motor = create_engine(PG)
    with motor.connect() as conexion:
        tx = conexion.begin()
        conexion.execute(text("INSERT INTO organizations (id, name, slug) VALUES ('p148', 'P148', 'p148') "
                              "ON CONFLICT DO NOTHING"))
        yield conexion
        tx.rollback()
    motor.dispose()


def _aviso(cx, id_, clave, org="p148"):
    cx.execute(text("INSERT INTO notifications (id, organization_id, canal, title, created_at, clave_unica) "
                    "VALUES (:i, :o, 'general', 't', now(), :c)"), {"i": id_, "o": org, "c": clave})


@pg
def test_pg_las_tres_estan_particionadas(cx):
    for tabla in ("audit_logs", "notifications", "imputations"):
        assert P.particionada(cx, tabla), tabla
        assert any(p["defecto"] for p in P.particiones(cx, tabla))
    assert cx.execute(text("SELECT to_regclass('audit_log_chain_heads')")).scalar()


@pg
def test_pg_aviso_con_clave_repetida_da_el_mismo_error_que_la_restriccion(cx):
    _aviso(cx, "n148a", "clave-148")
    with pytest.raises(IntegrityError, match="uq_notifications_clave_unica"):
        with cx.begin_nested():
            _aviso(cx, "n148b", "clave-148")
    _aviso(cx, "n148c", None)   # sin clave no hay choque (como antes: dos nulos no chocaban)
    _aviso(cx, "n148d", None)


@pg
def test_pg_un_seq_repetido_se_niega_y_la_cabeza_sube(cx):
    def fila(id_, seq):
        cx.execute(text("INSERT INTO audit_logs (id, organization_id, action, resource, created_at, seq, prev_hash, "
                        "entry_hash) VALUES (:i, 'p148', 'A', 'r', now(), :s, 'p', :h)"), {"i": id_, "s": seq, "h": id_})
    fila("a148-1", 1)
    fila("a148-2", 2)
    assert cx.execute(text("SELECT seq FROM audit_log_chain_heads WHERE org_key = 'p148'")).scalar() == 2
    with pytest.raises(IntegrityError):
        with cx.begin_nested():
            fila("a148-3", 2)


@pg
def test_pg_clave_ajena_hacia_imputaciones_por_disparador(cx):
    cx.execute(text("INSERT INTO users (id, full_name, email, username, organization_id, status, role) "
                    "SELECT 'u148', 'U', 'u148@x.es', 'u148', 'p148', enumlabel::userstatus, 'admin' FROM pg_enum "
                    "WHERE enumtypid = 'userstatus'::regtype LIMIT 1"))
    cx.execute(text("INSERT INTO projects (id, organization_id, code, name, project_type, status, version) "
                    "SELECT 'pr148', 'p148', 'P148', 'P', 'internal', enumlabel::projectstatus, 1 FROM pg_enum "
                    "WHERE enumtypid = 'projectstatus'::regtype LIMIT 1"))
    cx.execute(text("INSERT INTO imputations (id, organization_id, user_id, project_id, date, hours, is_active, "
                    "is_invoiced) VALUES ('i148', 'p148', 'u148', 'pr148', DATE '2025-06-01', 1, true, false)"))
    with pytest.raises(IntegrityError, match="foreign key"):
        with cx.begin_nested():
            cx.execute(text("INSERT INTO timer_sessions (id, organization_id, user_id, project_id, imputation_id) "
                            "VALUES ('t148x', 'p148', 'u148', 'pr148', 'no-existe')"))
    cx.execute(text("INSERT INTO timer_sessions (id, organization_id, user_id, project_id, imputation_id) "
                    "VALUES ('t148', 'p148', 'u148', 'pr148', 'i148')"))
    # Cambiar la fecha mueve la fila de partición: NO es un borrado, la referencia se conserva.
    cx.execute(text("UPDATE imputations SET date = DATE '2026-06-01' WHERE id = 'i148'"))
    assert cx.execute(text("SELECT imputation_id FROM timer_sessions WHERE id = 't148'")).scalar() == "i148"
    # Borrarla deja la referencia a NULL (ON DELETE SET NULL de antes).
    cx.execute(text("DELETE FROM imputations WHERE id = 'i148'"))
    assert cx.execute(text("SELECT imputation_id FROM timer_sessions WHERE id = 't148'")).scalar() is None
