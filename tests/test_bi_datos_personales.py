"""PENDIENTE 25 (06-12-2026): datos personales en los bloques JSON de BI (`app_settings` `bi.*`).

Copia (art. 15), supresión (art. 17) dentro del JSON y retención `bi_instantaneas_de_datos` con bloqueo legal.
"""
import json

import pytest


def _bloque(db, org, clave, datos):
    from app.models.settings import AppSetting
    fila = AppSetting(organization_id=org, key=clave, value=json.dumps(datos))
    db.add(fila)
    db.commit()
    return fila


def _persona(db):
    from app.models.user import User
    return db.query(User).filter(User.username == "admin").first()


def test_la_copia_lleva_sus_registros_de_microsoft_365(db):
    from app.services import bi_datos_personales as bdp
    u = _persona(db)
    _bloque(db, u.organization_id, "bi.o365.data.teams_activity", {"rows": [
        {"User Principal Name": u.email.upper(), "Display Name": u.full_name, "Team Chat Message Count": "4"},
        {"User Principal Name": "otra@ejemplo.test", "Display Name": "Otra", "Team Chat Message Count": "9"},
    ]})
    copia = bdp.copia(db, u)["bi_settings_records"]
    registros = copia["bi.o365.data.teams_activity"]["records"]
    assert len(registros) == 1 and registros[0]["Team Chat Message Count"] == "4"


def test_la_supresion_seudonimiza_dentro_del_json_y_respeta_lo_ajeno(db):
    from app.services import bi_datos_personales as bdp
    u = _persona(db)
    fila = _bloque(db, u.organization_id, "bi.delivery.log", [
        {"recipients": [u.email, "otra@ejemplo.test"], "owner": u.full_name, "title": u.full_name}])
    originales = {u.email: "seudo@erased.invalid", u.full_name: "[ERASED]"}
    informe = bdp.suprimir(db, u, {u.organization_id}, originales)
    db.commit()
    db.refresh(fila)
    datos = json.loads(fila.value)[0]
    assert datos["recipients"] == ["seudo@erased.invalid", "otra@ejemplo.test"]
    assert datos["owner"] == "[ERASED]"
    assert datos["title"] == u.full_name, "el nombre fuera de una clave de identidad no se toca"
    assert sum(informe.values()) == 2


def test_retencion_solo_las_copias_y_el_bloqueo_legal_las_protege(db):
    from app.db.bloqueo_legal import BloqueoLegalActivo
    from app.models.governance import LegalHold
    from app.services import retencion
    u = _persona(db)
    org = u.organization_id
    copia = _bloque(db, org, "bi.etl.sync_data.demo." + org, {"rows": [{"email": u.email}]})
    _bloque(db, org, "bi.o365.config", {"tenant_id": "t"})
    previa = retencion.vista_previa(db, org, "bi_instantaneas_de_datos", 0)
    assert previa["expired"] >= 1
    db.add(LegalHold(organization_id=org, case_reference="CASO-BI-25", entity="bi_instantaneas_de_datos",
                     field="key", value=copia.key, is_active=True, created_by=u.id))
    db.commit()
    db.delete(copia)
    with pytest.raises(BloqueoLegalActivo):
        db.flush()
    db.rollback()
