"""PENDIENTE 107 (22-12-2026): la aplicación no puede borrar el registro de auditoría ni abrirse un permiso de purga.

Medido leyendo el código: `rls.crear_rol` daba al rol de la aplicación `INSERT, UPDATE, DELETE` sobre todas las
tablas, también `audit_log_purge_permits` y `audit_logs`, y el disparador de `auditoria_inmutable` solo mira si hay un
permiso activo de la empresa: `INSERT` de un permiso + `DELETE` de `audit_logs` borraba el registro de cualquier
empresa sin baja ni cuarentena. Ahora (`docs/seguridad/multitenant.md` §10):

- `rls.crear_rol` revoca DELETE/TRUNCATE de `audit_logs` y la escritura de `audit_log_purge_permits`
  (`REVOCADO_AL_ROL_DE_APLICACION`) y deja ejecutar `purgar_auditoria_de_empresa`;
- la purga legítima (`baja_de_empresa_service.purgar`) va por esa función del dueño (`SECURITY DEFINER`), que exige
  la cuarentena vencida (`deletion_purge_after`, el mismo criterio que `purgar_caducadas`) y ningún bloqueo legal activo;
- la migración 383 la instala (copia congelada idéntica) y aplica lo mismo al rol de `APP_DB_USER`.

Las estáticas corren siempre; las de PostgreSQL solo con `RLS_TEST_OWNER_URL` y `RLS_TEST_APP_URL`
(`python scripts/test_postgres.py tests/test_auditoria_sin_borrado_107.py`).
"""
from __future__ import annotations

import importlib.util
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

RAIZ = Path(__file__).resolve().parents[1]
MIGRACION = RAIZ / "alembic" / "versions" / "383_proyectos_del_cliente_con_empresa_y_purga_del_dueno.py"
OWNER, APP = os.getenv("RLS_TEST_OWNER_URL"), os.getenv("RLS_TEST_APP_URL")
_con_postgres = pytest.mark.skipif(not (OWNER and APP), reason="sin RLS_TEST_OWNER_URL / RLS_TEST_APP_URL (Postgres)")


def _migracion():
    spec = importlib.util.spec_from_file_location("mig383_test_107", MIGRACION)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sin_espacios(sql: str) -> str:
    return re.sub(r"\s+", " ", sql).strip()


# ── Estáticas ────────────────────────────────────────────────────────────────

def test_crear_rol_revoca_el_borrado_del_registro_y_la_escritura_de_permisos():
    import inspect
    from app.db import rls
    assert rls.REVOCADO_AL_ROL_DE_APLICACION["audit_logs"] == "DELETE, TRUNCATE"
    assert set(rls.REVOCADO_AL_ROL_DE_APLICACION["audit_log_purge_permits"].split(", ")) == {
        "INSERT", "UPDATE", "DELETE", "TRUNCATE"}
    fuente = inspect.getsource(rls.crear_rol)
    # El REVOKE va DESPUÉS del GRANT general (si no, el GRANT lo deshace).
    assert fuente.index("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES") < fuente.index(
        "quitar_borrado_de_auditoria(conexion, nombre)")
    assert "GRANT EXECUTE ON FUNCTION" in inspect.getsource(rls.quitar_borrado_de_auditoria)


def test_la_purga_de_la_baja_no_abre_permisos_ni_borra_audit_logs_a_mano():
    import inspect
    from app.services import baja_de_empresa_service as baja
    fuente = inspect.getsource(baja.purgar)
    assert "purgar_registro_de_empresa(db, org_id)" in fuente
    assert "abrir_permiso_de_purga" not in fuente and "cerrar_permiso_de_purga" not in fuente
    assert '"audit_logs"' in inspect.getsource(baja._borrar_tablas_de_la_empresa), \
        "la tabla de la empresa ya no se borra fila a fila con DELETE de la aplicación"


def test_la_funcion_exige_baja_vencida_y_sin_bloqueo_y_el_permiso_no_sale_de_ella():
    from app.db.auditoria_inmutable import FUNCION_DE_PURGA, _funcion_de_purga_pg
    sql = _sin_espacios(_funcion_de_purga_pg())
    assert f"FUNCTION {FUNCION_DE_PURGA}(p_org text)" in sql and "SECURITY DEFINER" in sql
    assert "SET search_path = public, pg_temp" in sql, "una función SECURITY DEFINER fija su search_path"
    for condicion in ("o.deletion_purge_after IS NOT NULL", "o.deletion_purge_after <= now()",
                      "FROM legal_holds h WHERE h.organization_id = p_org AND h.is_active"):
        assert condicion in sql, condicion
    # El permiso se abre y se cierra dentro: la última sentencia antes de RETURN lo borra.
    assert sql.index("INSERT INTO audit_log_purge_permits") < sql.index("DELETE FROM audit_logs") < sql.rindex(
        "DELETE FROM audit_log_purge_permits") < sql.index("RETURN n")


def test_la_migracion_383_lleva_la_misma_funcion_y_lo_mismo_revocado():
    from app.db import rls
    from app.db.auditoria_inmutable import FUNCION_DE_PURGA, _funcion_de_purga_pg
    mig = _migracion()
    assert mig.FUNCION == FUNCION_DE_PURGA
    # 22-12-2026: la 386 (PENDIENTE 148) rehace la función con su propia copia congelada (también borra la cabeza de
    # la cadena); la del código es la de la ÚLTIMA migración que la instala. La de la 383 es la misma sin ese paso.
    spec = importlib.util.spec_from_file_location("mig386_test_107", next(MIGRACION.parent.glob("386_*.py")))
    mig386 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig386)
    assert mig386.FUNCION_DE_PURGA == FUNCION_DE_PURGA
    assert _sin_espacios(mig386._FUNCION_DE_PURGA_SQL) == _sin_espacios(_funcion_de_purga_pg()), \
        "la copia congelada de la migración 386 y la del código han divergido"
    sin_cabeza = re.sub(r"-- PENDIENTE 148.*?END IF;", "", _sin_espacios(mig386._FUNCION_DE_PURGA_SQL))
    assert _sin_espacios(sin_cabeza) == _sin_espacios(mig._FUNCION_SQL), "la 383 y la 386 solo difieren en la cabeza"
    assert mig._REVOCADO == rls.REVOCADO_AL_ROL_DE_APLICACION


# ── PostgreSQL de verdad (rol de aplicación sin superusuario) ────────────────

ORG = "purga-107"


def _preparar(dueno, *, vencida: bool) -> None:
    from app.db import auditoria_inmutable
    ahora = datetime.now(timezone.utc)
    with dueno.begin() as c:
        auditoria_inmutable.instalar_purga(c)
        c.execute(text("DELETE FROM organizations WHERE id = :o"), {"o": ORG})
        c.execute(text("INSERT INTO organizations (id, name, slug, is_active, deletion_requested_at, "
                       "deletion_purge_after) VALUES (:o, :o, :o, false, :p, :d)"),
                  {"o": ORG, "p": ahora - timedelta(days=31),
                   "d": ahora - timedelta(minutes=1) if vencida else ahora + timedelta(days=3)})
        c.execute(text("INSERT INTO audit_logs (id, organization_id, action, resource, created_at) "
                       "VALUES (:i, :o, 'PRUEBA_107', 'prueba', now())"), {"i": f"{ORG}-1", "o": ORG})


@pytest.fixture
def motores():
    dueno, app = create_engine(OWNER), create_engine(APP)
    yield dueno, app
    with dueno.begin() as c:
        from app.db.auditoria_inmutable import abrir_permiso_de_purga, cerrar_permiso_de_purga
        abrir_permiso_de_purga(c, ORG)
        c.execute(text("DELETE FROM audit_logs WHERE organization_id = :o"), {"o": ORG})
        cerrar_permiso_de_purga(c, ORG)
        c.execute(text("DELETE FROM organizations WHERE id = :o"), {"o": ORG})
    dueno.dispose()
    app.dispose()


@_con_postgres
def test_EL_HALLAZGO_la_aplicacion_ya_no_puede_abrirse_un_permiso_ni_borrar_el_registro(motores):
    from sqlalchemy.exc import ProgrammingError
    dueno, app = motores
    _preparar(dueno, vencida=False)
    with app.connect() as c, pytest.raises(ProgrammingError, match="permission denied"):
        c.execute(text("INSERT INTO audit_log_purge_permits (organization_id, reason, created_at, uses, active) "
                       "VALUES (:o, 'x', now(), 0, true)"), {"o": ORG})
    with app.connect() as c, pytest.raises(ProgrammingError, match="permission denied"):
        c.execute(text("DELETE FROM audit_logs WHERE organization_id = :o"), {"o": ORG})
    with app.connect() as c, pytest.raises(ProgrammingError, match="permission denied"):
        c.execute(text("TRUNCATE audit_logs"))


@_con_postgres
def test_la_funcion_no_purga_sin_la_cuarentena_vencida(motores):
    from sqlalchemy.exc import DBAPIError
    dueno, app = motores
    _preparar(dueno, vencida=False)
    with app.connect() as c, pytest.raises(DBAPIError, match="purga de audit_logs denegada"):
        c.execute(text("SELECT purgar_auditoria_de_empresa(:o)"), {"o": ORG})
    with dueno.connect() as c:
        assert c.execute(text("SELECT count(*) FROM audit_logs WHERE organization_id = :o"), {"o": ORG}).scalar() == 1


@_con_postgres
def test_la_purga_legitima_borra_su_registro_y_no_deja_permiso(motores):
    dueno, app = motores
    _preparar(dueno, vencida=True)
    with app.begin() as c:
        assert c.execute(text("SELECT purgar_auditoria_de_empresa(:o)"), {"o": ORG}).scalar() == 1
    with dueno.connect() as c:
        assert c.execute(text("SELECT count(*) FROM audit_logs WHERE organization_id = :o"), {"o": ORG}).scalar() == 0
        assert c.execute(text("SELECT count(*) FROM audit_log_purge_permits WHERE organization_id = :o"),
                         {"o": ORG}).scalar() == 0
