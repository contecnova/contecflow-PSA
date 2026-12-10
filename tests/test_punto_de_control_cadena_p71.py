"""PENDIENTE 71 (10-12-2026, docs/DECISIONES.md §11): punto de control de la cadena de auditoría.

La verificación completa programada (beat) deja hasta qué fila quedó verificada la cadena; el informe de
cumplimiento verifica solo el tramo nuevo enlazándolo con la huella guardada. Cada prueba manipula la base como
alguien con acceso a ella (SQL directo, sin la clave).
"""
from __future__ import annotations

import base64
import os
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.core.config import settings
from app.db.session import con_empresa, sin_filtro_de_tenant
from app.models.enterprise import AuditLog, PuntoDeControlDeLaCadena
from app.services import punto_de_control_de_la_cadena as pc

ORG = "1"


@pytest.fixture
def llavero(monkeypatch):
    a = base64.b64encode(os.urandom(32)).decode()
    monkeypatch.setattr(settings, "AUDIT_CHAIN_KEYS", a, raising=False)
    return a


@pytest.fixture
def alertas(monkeypatch):
    enviadas = []
    from app.services.seguridad_de_cuentas import alertas as m
    monkeypatch.setattr(m, "a_los_admins", lambda db, org, clave, **p: enviadas.append((org, clave, p)) or 1)
    return enviadas


def _escribir(db, n):
    for i in range(n):
        db.add(AuditLog(action="UPDATE", resource="projects", resource_id=f"p{i}", resource_name=f"P{i}",
                        user_name="Ana", new_values='{"status": "active"}', organization_id=ORG))
        db.commit()


def _filas(db):
    with sin_filtro_de_tenant(db):
        return db.query(AuditLog).filter(AuditLog.organization_id == ORG).order_by(AuditLog.seq).all()


def _programada(db):
    with con_empresa(db, ORG):
        r = pc.verificar_y_avanzar(db, ORG)
        db.commit()
    db.expire_all()
    return r


def _informe(db):
    with con_empresa(db, ORG):
        return pc.para_el_informe(db, ORG)


def _punto(db):
    with con_empresa(db, ORG):
        return pc.de_la_empresa(db, ORG)


def test_sin_punto_de_control_verifica_entera_como_antes(db, llavero):
    _escribir(db, 3)
    r = _informe(db)
    total = len(_filas(db))
    assert r["mode"] == "full" and r["ok"] and r["rows_checked"] == r["rows_verified_now"] == total >= 3
    assert r["checkpoint"] is None and str(total) in r["evidence"]


def test_el_punto_de_control_avanza_y_el_informe_verifica_solo_el_tramo_nuevo(db, llavero, alertas):
    _escribir(db, 3)
    cabeza = len(_filas(db))
    r = _programada(db)
    assert r["ok"] and r["advanced"] and r["checkpoint_seq"] == cabeza
    p = _punto(db)
    assert p.seq == cabeza and p.ultima_ok and pc.firma_valida(p)
    # La verificación programada deja su rastro en la cadena (fila cabeza+1, ya en el tramo nuevo).
    verify = [f for f in _filas(db) if f.action == "VERIFY" and f.resource == pc.RECURSO]
    assert len(verify) == 1 and verify[0].seq == cabeza + 1
    _escribir(db, 2)
    inf = _informe(db)
    assert inf["mode"] == "incremental" and inf["ok"]
    assert inf["rows_verified_now"] == 3 and inf["rows_checked"] == len(_filas(db))
    assert inf["checkpoint"]["seq"] == cabeza and str(cabeza) in inf["evidence"]
    assert inf["head"]["seq"] == _filas(db)[-1].seq
    # Segunda noche: avanza hasta la nueva cabeza.
    assert _programada(db)["checkpoint_seq"] == cabeza + 3
    assert alertas == []


def test_una_ruptura_en_el_tramo_nuevo_se_ve_en_el_informe(db, llavero):
    _escribir(db, 2)
    _programada(db)
    _escribir(db, 2)
    victima = _filas(db)[-1]
    db.execute(text("UPDATE audit_logs SET new_values = '{}' WHERE id = :i"), {"i": victima.id})
    db.commit()
    db.expire_all()
    inf = _informe(db)
    assert inf["mode"] == "incremental" and not inf["ok"] and inf["breaks_total"] >= 1


def test_una_fila_vieja_cambiada_la_encuentra_la_programada_y_el_punto_no_avanza(db, llavero, alertas):
    _escribir(db, 3)
    _programada(db)
    antes = _punto(db).seq
    db.execute(text("UPDATE audit_logs SET new_values = '{}' WHERE id = :i"), {"i": _filas(db)[0].id})
    db.commit()
    db.expire_all()
    _escribir(db, 1)
    r = _programada(db)
    assert not r["ok"] and not r["advanced"] and r["breaks_total"] >= 1
    p = _punto(db)
    assert p.seq == antes and p.ultima_ok is False and p.ultima_rotura_seq == 1 and pc.firma_valida(p)
    assert [c for _, c, _ in alertas] == ["seguridad.alerta.cadena_rota"]
    inf = _informe(db)    # el tramo nuevo está bien, pero la última completa no: atención
    assert inf["mode"] == "incremental" and not inf["ok"] and inf["breaks_total"] >= 1
    assert inf["checkpoint"]["last_full_run_ok"] is False


def test_el_punto_de_control_no_tapa_un_truncamiento(db, llavero, alertas):
    """«Borrar las últimas solo se ve contra una cabeza guardada»: el punto de control ES esa cabeza."""
    _escribir(db, 4)
    _programada(db)
    p = _punto(db).seq
    db.execute(text("DELETE FROM audit_logs WHERE organization_id = :o AND seq >= :s"), {"o": ORG, "s": p - 1})
    db.commit()
    db.expire_all()
    inf = _informe(db)
    assert not inf["ok"] and inf["breaks_total"] >= 1      # la cadena es más corta que el punto: ruptura
    r = _programada(db)
    assert not r["ok"] and not r["advanced"] and _punto(db).seq == p    # no retrocede ni avanza
    assert "seguridad.alerta.cadena_rota" in [c for _, c, _ in alertas]


def test_un_punto_de_control_cambiado_en_la_base_no_se_usa(db, llavero, alertas):
    _escribir(db, 3)
    _programada(db)
    db.execute(text("UPDATE audit_chain_checkpoints SET seq = seq + 50 WHERE organization_id = :o"), {"o": ORG})
    db.commit()
    db.expire_all()
    inf = _informe(db)
    assert inf["mode"] == "full" and inf["ok"] and inf["rows_checked"] == len(_filas(db))
    r = _programada(db)
    assert not r["ok"] and _punto(db).seq is None
    assert [c for _, c, _ in alertas] == ["seguridad.alerta.cadena_punto_no_valido"]
    assert _programada(db)["advanced"]       # la noche siguiente vuelve a quedar un punto bueno


def test_rotacion_de_claves_con_la_anterior_en_el_llavero(db, llavero, monkeypatch):
    _escribir(db, 2)
    _programada(db)
    vieja_id = _punto(db).chain_key_id
    nueva = base64.b64encode(os.urandom(32)).decode()
    monkeypatch.setattr(settings, "AUDIT_CHAIN_KEYS", f"{nueva},{llavero}", raising=False)
    _escribir(db, 2)                         # firmadas con la nueva
    inf = _informe(db)
    assert inf["mode"] == "incremental" and inf["ok"]       # el punto firmado con la vieja sigue valiendo
    assert _programada(db)["ok"] and _punto(db).chain_key_id != vieja_id
    # Quitar la vieja del llavero (lo que no se debe hacer): ni el punto ni la cadena verifican.
    monkeypatch.setattr(settings, "AUDIT_CHAIN_KEYS", nueva, raising=False)
    _escribir(db, 1)
    assert _informe(db)["ok"]               # punto firmado con la nueva y tramo con la nueva: bien
    assert not _programada(db)["ok"]        # la completa ve las filas viejas sin clave


def test_con_la_ultima_programada_demasiado_vieja_verifica_entera(db, llavero, monkeypatch):
    _escribir(db, 2)
    _programada(db)
    with con_empresa(db, ORG):
        p = pc.de_la_empresa(db, ORG)
        p.ultima_en = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(hours=72)
        pc._firmar(p)
        db.commit()
    db.expire_all()
    monkeypatch.setattr(settings, "AUDIT_CHAIN_CHECKPOINT_MAX_AGE_HOURS", 48)
    inf = _informe(db)
    assert inf["mode"] == "full" and inf["ok"] and "48" in inf["evidence"]
    monkeypatch.setattr(settings, "AUDIT_CHAIN_CHECKPOINT_MAX_AGE_HOURS", 0)
    assert _informe(db)["mode"] == "incremental"


def test_el_informe_de_cumplimiento_usa_el_punto_de_control(db, llavero):
    from app.services.informe_de_cumplimiento import generar
    _escribir(db, 2)
    _programada(db)
    c = next(x for x in generar(db, ORG)["controls"] if x["id"] == "audit_chain")
    assert c["status"] == "pass" and c["measured"]["mode"] == "incremental"
    assert c["measured"]["checkpoint"]["seq"] == _punto(db).seq and c["measured"]["evidence"]


def test_la_tarea_esta_en_el_beat_con_el_horario_del_ajuste():
    from app.worker import celery_app
    e = celery_app.conf.beat_schedule["auditoria-verificar-cadena"]
    assert e["task"] == "app.worker.auditoria_verificar_cadena"
    assert e["schedule"].hour == {settings.AUDIT_CHAIN_CHECKPOINT_HOUR}
    assert e["schedule"].minute == {settings.AUDIT_CHAIN_CHECKPOINT_MINUTE}
    assert "app.worker.auditoria_verificar_cadena" in celery_app.tasks


def test_tabla_por_empresa():
    assert "organization_id" in PuntoDeControlDeLaCadena.__table__.c
    assert not PuntoDeControlDeLaCadena.__table__.c.organization_id.nullable
