"""10-12-2026 (PENDIENTE 64, hueco GRC): la copia RGPD (acceso y portabilidad) lleva las preferencias de la persona."""
from app.models.user import User, UserPreference
from app.services.cab_service.gdpr import _gdpr_portability_export


def test_la_copia_lleva_sus_preferencias(db):
    pm = db.query(User).filter(User.id == "pm-test-id").first()
    db.add(UserPreference(organization_id=pm.organization_id, user_id=pm.id, language="zh", theme_mode="oscuro"))
    db.commit()
    copia = _gdpr_portability_export(db, pm)
    assert copia["preferences"]["language"] == "zh" and copia["preferences"]["theme_mode"] == "oscuro"


def test_sin_preferencias_la_copia_lo_dice(db):
    pm = db.query(User).filter(User.id == "pm-test-id").first()
    db.query(UserPreference).filter(UserPreference.user_id == pm.id).delete()
    db.commit()
    assert _gdpr_portability_export(db, pm)["preferences"] is None
