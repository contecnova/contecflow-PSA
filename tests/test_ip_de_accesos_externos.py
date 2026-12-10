"""IP de las consultas de los externos por enlace, fuera de la cadena de auditoría (01-12-2026, migración 260).

Docs: docs/seguridad/ip_de_accesos_externos.md. Lo que se comprueba:
- la entrada de la cadena ya no lleva la IP en claro (ni columna ni metadata): lleva `ip_ref` e `ip_huella`;
- el registro del acceso y la copia RGPD enseñan la IP desde su tabla;
- la supresión del auditor la borra sin romper la cadena, salvo bloqueo legal;
- la retención borra las vencidas y respeta el bloqueo legal;
- una IP cambiada en su tabla no se da por buena (la huella la sella la cadena);
- la migración 260 es la única cabeza, autónoma y solo aditiva.
"""
from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import auth
from tests.test_auditorias_f2 import _plantilla_publicada, _preparar
from tests.test_auditorias_f5 import BASE, _auditor, _auditoria, _enlace, _org

REPO = Path(__file__).resolve().parents[1]
MIG = REPO / "alembic" / "versions" / "260_ip_de_accesos_externos.py"


def _lecturas(db):
    from app.models.enterprise import AuditLog
    return db.query(AuditLog).filter(AuditLog.resource == "auditorias", AuditLog.action == "EXTERNAL_READ").all()


def _consulta(client, db, admin_token, clave):
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, clave)
    aid = _auditoria(client, admin_token, pid)
    au = _auditor(db, email=f"{clave}@example.com")
    d = _enlace(client, admin_token, au.id, aid)
    # El cliente de pruebas no trae una IP válida (`ip_del_cliente` da None): la consulta se hace con el
    # mismo camino que la ruta (`resolver` + `apuntar`), con una IP de documentación.
    from app.services.auditorias.externos import apuntar, resolver
    _x, actor = resolver(db, d["token"], ip="203.0.113.5", exigir_sesion=False)
    apuntar(db, actor, "vista", None)
    db.commit()
    return au, d


def test_la_cadena_lleva_referencia_y_huella_y_no_la_ip(client, db, admin_token):
    from app.models.ip_de_accesos_externos import IpDeAccesoExterno
    au, d = _consulta(client, db, admin_token, "ip_ext_1")
    filas = db.query(IpDeAccesoExterno).filter(IpDeAccesoExterno.externo == f"auditor:{au.id}").all()
    assert filas and all(f.origen == "auditorias" and f.acceso_id == d["id"] and f.ip for f in filas)
    lecturas = [e for e in _lecturas(db) if e.resource_id == d["id"]]
    assert lecturas
    for e in lecturas:
        meta = json.loads(e.metadata_)
        assert e.ip_address is None and "ip" not in meta
        assert meta["ip_ref"] in {f.id for f in filas} and len(meta["ip_huella"]) == 64
    reg = client.get(f"{BASE}/accesos/{d['id']}/registro", headers=auth(admin_token)).json()["data"]
    assert reg and all(x["ip"] == filas[0].ip for x in reg)


def test_la_supresion_borra_la_ip_sin_romper_la_cadena_salvo_bloqueo(client, db, admin_token):
    from app.db.cadena_auditoria import verificar
    from app.models.governance import LegalHold
    from app.models.ip_de_accesos_externos import IpDeAccesoExterno
    from app.services.auditorias.externos import copia_rgpd
    from app.services.certificaciones.rgpd import _suprimir
    org = _org(db)
    au, d = _consulta(client, db, admin_token, "ip_ext_2")
    otro, d2 = _consulta(client, db, admin_token, "ip_ext_3")
    clave, clave2 = f"auditor:{au.id}", f"auditor:{otro.id}"
    assert copia_rgpd(db, [clave], org)["audit_external_access_ips"]
    roturas_antes = verificar(db, org)["breaks_total"]
    db.add(LegalHold(organization_id=org, case_reference="caso-ip", entity="ip_de_accesos_externos",
                     field="externo", value=clave2, is_active=True))
    db.commit()
    _suprimir(db, au)
    _suprimir(db, otro)
    db.commit()
    assert db.query(IpDeAccesoExterno).filter(IpDeAccesoExterno.externo == clave).count() == 0
    assert db.query(IpDeAccesoExterno).filter(IpDeAccesoExterno.externo == clave2).count() > 0   # bloqueo legal
    assert verificar(db, org)["breaks_total"] == roturas_antes
    reg = client.get(f"{BASE}/accesos/{d['id']}/registro", headers=auth(admin_token)).json()["data"]
    assert reg and all(x["ip"] is None for x in reg)


def test_la_retencion_borra_las_vencidas_y_respeta_el_bloqueo(db):
    from app.models.governance import LegalHold
    from app.models.ip_de_accesos_externos import IpDeAccesoExterno
    from app.services.ip_de_accesos_externos import purgar_vencidas, registrar
    org = _org(db)
    vieja = registrar(db, org=org, ip="10.0.0.1", origen="certificaciones", externo="auditor:viejo")["ip_ref"]
    bloqueada = registrar(db, org=org, ip="10.0.0.2", origen="certificaciones", externo="auditor:retenido")["ip_ref"]
    nueva = registrar(db, org=org, ip="10.0.0.3", origen="certificaciones", externo="auditor:nuevo")["ip_ref"]
    hace = datetime.now(timezone.utc) - timedelta(days=400)
    for ref in (vieja, bloqueada):
        db.get(IpDeAccesoExterno, ref).created_at = hace
    db.add(LegalHold(organization_id=org, case_reference="caso-ret", entity="ip_de_accesos_externos",
                     field="externo", value="auditor:retenido", is_active=True))
    db.commit()
    assert purgar_vencidas(db, org) >= 1
    db.commit()
    db.expire_all()
    assert db.get(IpDeAccesoExterno, vieja) is None
    assert db.get(IpDeAccesoExterno, bloqueada) is not None and db.get(IpDeAccesoExterno, nueva) is not None


def test_una_ip_cambiada_no_se_da_por_buena(db):
    from app.models.ip_de_accesos_externos import IpDeAccesoExterno
    from app.services.ip_de_accesos_externos import integra, ips_de, registrar

    class _Entrada:
        ip_address = None

    org = _org(db)
    meta = registrar(db, org=org, ip="192.0.2.7", origen="auditorias", externo="auditor:x")
    fila = db.get(IpDeAccesoExterno, meta["ip_ref"])
    e = _Entrada()
    e.organization_id = org
    assert integra(fila, meta["ip_huella"]) and ips_de(db, [e], [meta]) == ["192.0.2.7"]
    fila.ip = "198.51.100.9"
    db.flush()
    assert not integra(fila, meta["ip_huella"]) and ips_de(db, [e], [meta]) == [None]
    # Las entradas anteriores a la 260 siguen enseñando la IP que llevaban.
    e.ip_address = "203.0.113.1"
    assert ips_de(db, [e], [{}]) == ["203.0.113.1"]
    db.rollback()


def test_el_tipo_se_puede_bloquear_y_la_purga_esta_registrada():
    from app.db.bloqueo_legal import RETENCIONES, TIPOS
    from app.services.retencion import validar_bloqueo
    validar_bloqueo("ip_de_accesos_externos", "externo")
    assert RETENCIONES["app/services/ip_de_accesos_externos.py::purgar_vencidas"] == "tipo:ip_de_accesos_externos"
    for idioma in ("es", "en", "zh"):
        texto = (REPO / f"frontend/src/i18n/langs/{idioma}.mjs").read_text(encoding="utf8")
        assert "ip_de_accesos_externos" in TIPOS and "retencion_tipo_ip_de_accesos_externos:" in texto
        assert "EXTERNAL_ACCESS_IP_RETENTION_DAYS:" in texto


def test_migracion_260_unica_cabeza_autonoma_y_aditiva():
    spec = importlib.util.spec_from_file_location("m260", MIG)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.revision == "260_ip_de_accesos_externos" and m.down_revision == "259_coste_de_preguntas_en_numeric"
    fuente = MIG.read_text(encoding="utf8")
    assert "from app" not in fuente and "drop_table" not in fuente.split("def downgrade")[0]
    hijas = [p for p in (REPO / "alembic" / "versions").glob("*.py")
             if "down_revision = \"260_ip_de_accesos_externos\"" in p.read_text(encoding="utf8")]
    # 10-12-2026 (PENDIENTE 62): ya no es la última; la cadena sigue lineal (una sola hija).
    assert len(hijas) <= 1
