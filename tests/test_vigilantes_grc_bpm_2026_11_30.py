"""Vigilantes de «todo en GRC y BPM» (30-11-2026, docs/auditoria/2026-11-22/INVENTARIO_GRC_BPM.md).

El encargo: ningún módulo o flujo de la herramienta, nuevo o antiguo, sin su
proceso BPM, su GRC y su documentación, y que no pueda volver a pasar. Estos
tests fallan cuando aparece:

1. Un módulo de la API (primer segmento de ruta bajo /api/v1, el mismo de la
   matriz GRC) o un grupo de capacidades sin proceso en el BPM ni motivo en la
   lista blanca de `app/core/procesos_de_modulo.py`; o un proceso sembrado que
   no ejecuta ningún módulo.
2. Una tabla con datos de personas que la copia RGPD genérica no alcanza y no
   está en la lista justificada (`app/services/rgpd_cobertura.py`).
3. Una función que purga por antigüedad sin su entrada en
   `app/db/bloqueo_legal.RETENCIONES` (tipo de `TIPOS` cuyo bloqueo respeta, o
   motivo).
4. Que la auditoría común de las escrituras deje de estar en el router.
"""
from __future__ import annotations

import pathlib
import re

from tests.conftest import auth

RAIZ = pathlib.Path(__file__).resolve().parents[1]


# ── 1. Módulo → proceso BPM ──────────────────────────────────────────────────

def _modulos_de_la_api() -> set[str]:
    from app.core.grc_catalog import discover_modules
    from app.main import app
    return set(discover_modules(app))


def _grupos_de_capacidades() -> set[str]:
    from app.core.capacidades import CAPACIDADES
    return {c.split(".", 1)[0] for c in CAPACIDADES}


def _procesos_validos() -> set[str]:
    from app.services.bpm.flujos.adaptadores import TIPOS as TIPOS_DE_FLUJO
    from app.services.bpmn_process_service import PROCESS_CATALOGUE
    return {e["key"] for e in PROCESS_CATALOGUE} | {f"flujo:{t}" for t in TIPOS_DE_FLUJO}


def test_cada_modulo_de_la_api_tiene_proceso_bpm_o_motivo():
    from app.core.procesos_de_modulo import PROCESOS_DE_MODULO, SIN_PROCESO
    modulos = _modulos_de_la_api()
    # Los exentos de GRC (portal-ai, ws…) también se declaran si aparecen; discover_modules ya los quita.
    declarados = set(PROCESOS_DE_MODULO) | set(SIN_PROCESO)
    assert modulos - declarados == set(), "módulo sin proceso BPM: añádelo a PROCESOS_DE_MODULO o, con motivo, a SIN_PROCESO"
    assert set(PROCESOS_DE_MODULO) & set(SIN_PROCESO) == set()
    from app.core.grc_catalog import GRC_EXEMPT_PREFIXES
    exentos = {p.split("/")[3] for p in GRC_EXEMPT_PREFIXES}
    assert declarados - modulos - exentos == set(), "módulo declarado que ya no existe en la API: quítalo"


def test_cada_grupo_de_capacidades_tiene_proceso_bpm_o_motivo():
    from app.core.procesos_de_modulo import PROCESOS_DE_CAPACIDAD, SIN_PROCESO_CAPACIDAD
    grupos = _grupos_de_capacidades()
    declarados = set(PROCESOS_DE_CAPACIDAD) | set(SIN_PROCESO_CAPACIDAD)
    assert grupos - declarados == set(), "grupo de capacidades sin proceso BPM"
    assert declarados - grupos == set(), "grupo declarado que ya no existe"
    assert set(PROCESOS_DE_CAPACIDAD) & set(SIN_PROCESO_CAPACIDAD) == set()


def test_los_procesos_enlazados_existen_y_no_estan_vacios():
    from app.core.procesos_de_modulo import PROCESOS_DE_CAPACIDAD, PROCESOS_DE_MODULO
    validos = _procesos_validos()
    for registro in (PROCESOS_DE_MODULO, PROCESOS_DE_CAPACIDAD):
        for modulo, procesos in registro.items():
            assert procesos, modulo
            assert set(procesos) <= validos, (modulo, set(procesos) - validos)


def test_cada_proceso_sembrado_lo_ejecuta_algun_modulo():
    from app.core.procesos_de_modulo import PROCESOS_DE_CAPACIDAD, PROCESOS_DE_MODULO, PROCESOS_SIN_MODULO
    from app.services.bpmn_process_service import PROCESS_CATALOGUE
    usados = {p for r in (PROCESOS_DE_MODULO, PROCESOS_DE_CAPACIDAD) for v in r.values() for p in v}
    sembrados = {e["key"] for e in PROCESS_CATALOGUE}
    assert sembrados - usados - set(PROCESOS_SIN_MODULO) == set(), "proceso sembrado que no enlaza ningún módulo"
    assert set(PROCESOS_SIN_MODULO) <= sembrados


def test_cada_excepcion_lleva_motivo():
    from app.core.procesos_de_modulo import PROCESOS_SIN_MODULO, SIN_PROCESO, SIN_PROCESO_CAPACIDAD
    from app.core.auditoria_de_escrituras import SIN_AUDITORIA_COMUN
    from app.services.rgpd_cobertura import SIN_COPIA_GENERICA
    for lista in (SIN_PROCESO, SIN_PROCESO_CAPACIDAD, PROCESOS_SIN_MODULO, SIN_COPIA_GENERICA, SIN_AUDITORIA_COMUN):
        for clave, motivo in lista.items():
            assert motivo and len(motivo.strip()) >= 15, clave


# ── 2. Datos personales → RGPD ───────────────────────────────────────────────

def test_cada_tabla_con_datos_personales_esta_en_la_copia_rgpd_o_justificada():
    import app.models  # noqa: F401
    from app.db.base import Base
    from app.services.rgpd_cobertura import (
        SIN_COPIA_GENERICA, es_de_credenciales, modelos_de_la_copia, tiene_datos_personales,
    )
    copia = set(modelos_de_la_copia())
    sin_cubrir = sorted(n for n, t in Base.metadata.tables.items()
                        if tiene_datos_personales(t) and n not in copia and n not in SIN_COPIA_GENERICA
                        and not es_de_credenciales(n))
    assert sin_cubrir == [], ("tabla con datos personales fuera de la copia RGPD genérica (¿modelo sin clase?): "
                              "cúbrela o justifícala en SIN_COPIA_GENERICA")
    assert set(SIN_COPIA_GENERICA) <= set(Base.metadata.tables), "excepción RGPD de una tabla que ya no existe"


def test_la_copia_rgpd_lleva_la_parte_generica():
    fuente = (RAIZ / "app/services/cab_service/gdpr.py").read_text(encoding="utf8")
    assert '"other_records": _copia_generica(db, user)' in fuente


def test_la_copia_generica_corre_en_la_empresa_y_sin_secretos(db):
    from app.models.user import User
    from app.services.rgpd_cobertura import copia_generica
    admin = db.query(User).filter(User.username == "admin").first()
    salida = copia_generica(db, admin, tope=5)
    assert set(salida) == {"tables", "truncated", "failed", "max_rows_per_table"}
    assert salida["failed"] == [], salida["failed"]
    for filas in salida["tables"].values():
        for fila in filas:
            assert not any(re.search(r"password|hash|secret|token", c, re.I) for c in fila)


# ── 3. Retención → bloqueo legal ─────────────────────────────────────────────

_PURGA = re.compile(r"^\s*(?:async\s+)?def\s+(\w*purg\w*|(?:_?caducad|_?retencion|_?retention|run_retention)\w*)\s*\(",
                    re.M)


def test_cada_purga_por_antiguedad_respeta_un_tipo_de_bloqueo_legal_o_tiene_motivo():
    from app.db.bloqueo_legal import RETENCIONES, TIPOS
    encontradas = set()
    for fichero in (RAIZ / "app").rglob("*.py"):
        if "__pycache__" in fichero.parts:
            continue
        rel = fichero.relative_to(RAIZ).as_posix()
        for m in _PURGA.finditer(fichero.read_text(encoding="utf8")):
            encontradas.add(f"{rel}::{m.group(1)}")
    assert encontradas - set(RETENCIONES) == set(), "función que purga sin entrada en bloqueo_legal.RETENCIONES"
    assert set(RETENCIONES) - encontradas == set(), "entrada de RETENCIONES de una función que ya no existe"
    for clave, destino in RETENCIONES.items():
        if destino.startswith("tipo:"):
            tipo = destino[5:]
            assert tipo == "*" or tipo in TIPOS, (clave, tipo)
        else:
            assert len(destino.strip()) >= 15, clave


def test_los_tipos_nuevos_se_pueden_bloquear_y_tienen_etiqueta():
    from app.db.bloqueo_legal import TIPOS
    from app.services.retencion import validar_bloqueo
    validar_bloqueo("collaboration_messages", "conversation_id")
    validar_bloqueo("superadmin_accesses", "user_id")
    for idioma in ("es", "en", "zh"):
        texto = (RAIZ / f"frontend/src/i18n/langs/{idioma}.mjs").read_text(encoding="utf8")
        for clave in ("collaboration_messages", "superadmin_accesses"):
            assert clave in TIPOS and f"retencion_tipo_{clave}:" in texto, (idioma, clave)


# ── 4. Auditoría común de las escrituras ─────────────────────────────────────

def test_la_auditoria_comun_esta_en_las_guardas_del_router():
    from app.core.auditoria_de_escrituras import auditar_escrituras
    from app.main import _ROUTER_GUARDS
    assert any(getattr(d, "dependency", None) is auditar_escrituras for d in _ROUTER_GUARDS)


def test_una_escritura_sin_auditoria_propia_deja_entrada_comun(client, db, admin_token):
    from app.models.enterprise import AuditLog
    antes = db.query(AuditLog).filter(AuditLog.action == "API_WRITE", AuditLog.resource == "okrs").count()
    r = client.post("/api/v1/okrs", json={"title": "Vigilante GRC", "period": "Q1", "year": 2026},
                    headers=auth(admin_token))
    assert r.status_code in (200, 201), r.text
    db.expire_all()
    filas = db.query(AuditLog).filter(AuditLog.action == "API_WRITE", AuditLog.resource == "okrs").all()
    assert len(filas) == antes + 1
    assert filas[-1].organization_id is not None and filas[-1].user_id is not None


def test_una_lectura_o_una_escritura_fallida_no_dejan_entrada(client, db, admin_token):
    from app.models.enterprise import AuditLog
    antes = db.query(AuditLog).filter(AuditLog.action == "API_WRITE").count()
    client.get("/api/v1/okrs", headers=auth(admin_token))
    client.post("/api/v1/okrs", json={}, headers=auth(admin_token))   # 422: no confirma nada
    db.expire_all()
    assert db.query(AuditLog).filter(AuditLog.action == "API_WRITE").count() == antes


def test_las_exclusiones_casan_con_rutas_reales():
    from app.core.auditoria_de_escrituras import excluida
    assert excluida("/api/v1/collaboration/messages")
    assert excluida("/api/v1/enterprise/notifications/read-all")
    assert not excluida("/api/v1/okrs")
    assert not excluida("/api/v1/imputations/timer/stop")
