"""PENDIENTE 128: la fila de auditoría se encadena al confirmar, no al insertar (candado solo en el commit)."""
from app.core.config import settings
from app.db import cadena_auditoria as cadena
from app.models.enterprise import AuditLog
from app.models.mfa import Organization


def _fila(org, i):
    return AuditLog(action="UPDATE", resource="projects", resource_id=f"p{i}", resource_name=f"P{i}",
                    user_name="Ana", new_values="{}", organization_id=org)


def _cadena(db, org):
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        return db.query(AuditLog).filter(AuditLog.organization_id == org).order_by(AuditLog.seq).all()


def test_sin_seq_hasta_el_commit_y_encadenada_despues(db, monkeypatch):
    monkeypatch.setattr(settings, "AUDITORIA_ENCADENAR", "al_confirmar")
    db.add(Organization(id="org-128", name="Org 128", slug="org-128"))
    db.commit()
    a, b = _fila("org-128", 1), _fila("org-128", 2)
    db.add_all([a, b])
    db.flush()
    assert a.seq is None and b.seq is None             # insertadas, sin candado ni cadena todavía
    db.commit()
    filas = _cadena(db, "org-128")
    assert [f.seq for f in filas] == [1, 2]
    assert filas[0].prev_hash == cadena.CERO and filas[1].prev_hash == filas[0].entry_hash
    assert cadena.verificar(db, "org-128")["ok"]


def test_sin_flush_previo_tambien_se_encadena(db, monkeypatch):
    """`before_commit` llega antes del flush final: una fila añadida y sin volcar también se encadena (22-12-2026)."""
    monkeypatch.setattr(settings, "AUDITORIA_ENCADENAR", "al_confirmar")
    db.add(Organization(id="org-128d", name="Org 128d", slug="org-128d"))
    db.commit()
    db.add_all([_fila("org-128d", 1), _fila("org-128d", 2)])
    db.commit()                                       # sin db.flush() antes
    assert [f.seq for f in _cadena(db, "org-128d")] == [1, 2]
    assert cadena.verificar(db, "org-128d")["ok"]


def test_volcada_y_sin_volcar_en_la_misma_transaccion_sin_update_de_las_nuevas(db, monkeypatch):
    """23-12-2026: las ya volcadas van en un solo `UPDATE` en lote; las aún sin volcar se insertan encadenadas."""
    from sqlalchemy import event
    from tests.conftest import engine
    monkeypatch.setattr(settings, "AUDITORIA_ENCADENAR", "al_confirmar")
    db.add(Organization(id="org-128e", name="Org 128e", slug="org-128e"))
    db.commit()
    db.add_all([_fila("org-128e", 1), _fila("org-128e", 2)])
    db.flush()
    db.add_all([_fila("org-128e", 3), _fila("org-128e", 4)])
    sentencias = []
    escuchar = lambda *a, **k: sentencias.append(str(a[2]))  # noqa: E731
    event.listen(engine, "before_cursor_execute", escuchar)
    try:
        db.commit()
    finally:
        event.remove(engine, "before_cursor_execute", escuchar)
    assert sum(1 for x in sentencias if x.startswith("UPDATE audit_logs")) == 1
    filas = _cadena(db, "org-128e")
    assert [(f.seq, f.resource_id) for f in filas] == [(1, "p1"), (2, "p2"), (3, "p3"), (4, "p4")]
    assert cadena.verificar(db, "org-128e")["ok"]


def test_rollback_no_deja_pendientes(db, monkeypatch):
    monkeypatch.setattr(settings, "AUDITORIA_ENCADENAR", "al_confirmar")
    db.add(Organization(id="org-128b", name="Org 128b", slug="org-128b"))
    db.commit()
    db.add(_fila("org-128b", 1))
    db.flush()
    db.rollback()
    assert not db.info.get(cadena._PENDIENTES)
    db.add(_fila("org-128b", 2))
    db.commit()
    assert [f.seq for f in _cadena(db, "org-128b")] == [1]


def test_modo_al_insertar_sigue_disponible(db, monkeypatch):
    monkeypatch.setattr(settings, "AUDITORIA_ENCADENAR", "al_insertar")
    db.add(Organization(id="org-128c", name="Org 128c", slug="org-128c"))
    db.commit()
    f = _fila("org-128c", 1)
    db.add(f)
    db.flush()
    assert f.seq == 1
    db.commit()
