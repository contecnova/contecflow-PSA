"""PENDIENTE 7b (09-12-2026): la limitación (art. 18) y el consentimiento se APLICAN en los tratamientos.

Un solo punto de decisión (`app/services/rgpd_tratamiento.py`); el motor analítico excluye la ficha de la persona y
anonimiza su referencia en el resto de vistas; la pantalla de consentimientos lee las finalidades del servidor.
"""
from app.db.session import sin_filtro_de_tenant
from app.models.cab import RgpdLimitacion
from app.models.enterprise import AuditLog
from app.models.user import User
from app.services import rgpd_tratamiento as rt
from app.services import bi_gdpr_service
from tests.conftest import auth


def _persona(db, org):
    with sin_filtro_de_tenant(db):
        return db.query(User).filter(User.organization_id == org).order_by(User.id).first()


def _org(db):
    with sin_filtro_de_tenant(db):
        return db.query(User.organization_id).filter(User.organization_id.isnot(None)).first()[0]


def test_la_limitacion_saca_a_la_persona_de_todas_las_finalidades_hasta_levantarla(db):
    org = _org(db)
    p = _persona(db, org)
    assert all(rt.puede_tratar(db, org, f, user_id=p.id) for f in rt.FINALIDADES)
    fila = RgpdLimitacion(organization_id=org, subject_user_id=p.id, motivo="exactitud impugnada")
    db.add(fila)
    db.flush()
    rt.olvidar(db)
    assert not any(rt.puede_tratar(db, org, f, user_id=p.id) for f in rt.FINALIDADES)
    from datetime import datetime, timezone
    fila.levantada_at = datetime.now(timezone.utc)
    db.flush()
    rt.olvidar(db)
    assert rt.puede_tratar(db, org, rt.ANALITICA, user_id=p.id)


def test_la_limitacion_por_correo_de_una_persona_interna_la_saca_tambien_por_su_id(db):
    org = _org(db)
    p = _persona(db, org)
    db.add(RgpdLimitacion(organization_id=org, subject_email=p.email.upper(), motivo="x"))
    db.flush()
    rt.olvidar(db)
    assert p.id in rt.ids_excluidos(db, org, rt.IA)
    assert not rt.puede_tratar(db, org, rt.GRABACION, email=p.email)


def test_retirar_el_consentimiento_saca_solo_de_esa_finalidad(db):
    org = _org(db)
    p = _persona(db, org)
    bi_gdpr_service.record_consent(db, user_id=p.id, consented=False, org_id=org, purpose="analytics")
    assert not rt.puede_tratar(db, org, rt.ANALITICA, user_id=p.id)
    assert rt.puede_tratar(db, org, rt.IA, user_id=p.id)
    bi_gdpr_service.record_consent(db, user_id=p.id, consented=True, org_id=org, purpose="analytics")
    assert rt.puede_tratar(db, org, rt.ANALITICA, user_id=p.id)


def test_con_consentimiento_expreso_exigido_solo_vale_quien_lo_dio(db, monkeypatch):
    org = _org(db)
    p = _persona(db, org)
    monkeypatch.setattr(rt, "_exige", lambda _db, f, _org: f is rt.IA)
    rt.olvidar(db)
    assert not rt.puede_tratar(db, org, rt.IA, user_id=p.id)
    assert p.id in rt.ids_excluidos(db, org, rt.IA)
    bi_gdpr_service.record_consent(db, user_id=p.id, consented=True, org_id=org, purpose="ai")
    assert rt.puede_tratar(db, org, rt.IA, user_id=p.id)
    assert rt.puede_tratar(db, org, rt.ANALITICA, user_id=p.id)   # la otra finalidad no lo exige


def test_filtrar_quita_las_filas_de_la_persona_y_deja_las_que_no_son_de_nadie(db):
    org = _org(db)
    p = _persona(db, org)
    bi_gdpr_service.record_consent(db, user_id=p.id, consented=False, org_id=org, purpose="analytics")
    quedan, quitadas = rt.filtrar(db, org, rt.ANALITICA, [{"user_id": p.id, "h": 1}, {"user_id": "otro", "h": 2},
                                                          {"user_id": None, "h": 3}])
    assert quitadas == 1 and [r["h"] for r in quedan] == [2, 3]


def test_la_exclusion_queda_en_la_cadena_sin_decir_quien(db):
    org = _org(db)
    rt.registrar_exclusion(db, org, rt.IA, "prueba", 2)
    db.flush()
    with sin_filtro_de_tenant(db):
        e = db.query(AuditLog).filter(AuditLog.resource == rt.RECURSO_AUDITORIA).order_by(AuditLog.created_at.desc()).first()
    assert e is not None and e.action == "RGPD_TRATAMIENTO_EXCLUIDO"
    assert '"personas": 2' in (e.metadata_ or "") and "user_id" not in (e.metadata_ or "")


def test_el_motor_excluye_la_ficha_y_anonimiza_la_referencia():
    from app.services.analitica.sql.politica import ContextoPolitica, VistaPermitida, aplicar
    ctx = ContextoPolitica("o1", {
        "ana_v_imputaciones": VistaPermitida("imputaciones", ("usuario_id", "horas"), {}, None,
                                             ("usuario_id", ("u9",), False)),
        "ana_v_personas": VistaPermitida("personas", ("id", "nombre"), {}, None, ("id", ("u9",), True)),
    })
    sql = aplicar("SELECT p.nombre, SUM(i.horas) FROM ana_v_imputaciones i JOIN ana_v_personas p "
                  "ON p.id = i.usuario_id GROUP BY p.nombre", ctx, lectura="postgres", escritura="postgres").sql
    assert "CASE WHEN usuario_id IN ('u9') THEN NULL ELSE usuario_id END AS usuario_id" in sql
    assert "NOT (id IN ('u9'))" in sql


def test_el_alcance_del_motor_lleva_las_exclusiones_y_el_recibo_solo_cuantas(db):
    from app.services.analitica.gobierno.alcance import alcance_de
    org = _org(db)
    p = _persona(db, org)
    bi_gdpr_service.record_consent(db, user_id=p.id, consented=False, org_id=org, purpose="analytics")
    alcance = alcance_de(db, p, {"analitica.ver"})
    assert p.id in alcance.excluidos
    assert alcance.como_dict() == {"tipo": "empresa", "personas_excluidas": len(alcance.excluidos)}


def test_las_finalidades_salen_del_servidor_y_no_se_admite_otra(client, admin_token):
    r = client.get("/api/v1/bi/gdpr/purposes", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert {"analytics", "ai"} <= set(r.json()["items"])
    r = client.post("/api/v1/bi/gdpr/consent", headers=auth(admin_token),
                    json={"user_id": "x", "granted": True, "purpose": "otra_cosa"})
    assert r.status_code == 422 and "rgpd_proposito_no_valido" in r.text


# ── Enganches en los tratamientos ─────────────────────────────────────────────

def _limitar(db, org, **sujeto):
    db.add(RgpdLimitacion(organization_id=org, motivo="x", **sujeto))
    db.flush()
    rt.olvidar(db)


def test_filtrar_cuerpo_quita_las_filas_de_la_persona_y_deja_totales_y_filas_sin_persona():
    from app.api.v1.ruta_rgpd import filtrar_cuerpo
    import json
    cuerpo = json.dumps({"data": {"total": 3, "items": [{"user_id": "u1", "h": 1}, {"usuario_id": "u2", "h": 2},
                                                        {"h": 3}]}}).encode()
    nuevo, n = filtrar_cuerpo(cuerpo, {"u1"})
    assert n == 1 and json.loads(nuevo)["data"] == {"total": 3, "items": [{"usuario_id": "u2", "h": 2}, {"h": 3}]}
    assert filtrar_cuerpo(cuerpo, set()) == (None, 0)
    assert filtrar_cuerpo(b"no es json", {"u1"}) == (None, 0)


def test_la_ruta_solo_filtra_lecturas_y_respeta_las_marcas():
    from app.api.v1 import ruta_rgpd as rr

    def f():
        return None

    def leer(clase, endpoint, metodo="GET"):
        return clase("/x", endpoint, methods=[metodo])._filtra()

    assert leer(rr.RutaConRgpd, f) and not leer(rr.RutaConRgpd, f, "POST")
    assert not leer(rr.RutaConRgpd, rr.uso_operativo(lambda: None))
    assert not leer(rr.RutaConRgpdSoloMarcadas, lambda: None)
    assert leer(rr.RutaConRgpdSoloMarcadas, rr.analitica_de_personas(lambda: None))


def test_quitar_personas_acotar_consulta_y_bloqueo_por_ticket(db):
    org = _org(db)
    p = _persona(db, org)
    _limitar(db, org, subject_user_id=p.id)
    otros = rt.quitar_personas(db, org, rt.ANALITICA, [p, object()], "prueba", id_de=lambda o: getattr(o, "id", None))
    assert p not in otros and len(otros) == 1
    with sin_filtro_de_tenant(db):
        q = rt.acotar_consulta(db.query(User).filter(User.organization_id == org), db, org, rt.IA, User.id, "prueba")
        assert p.id not in {u.id for u in q}
        q = rt.acotar_consulta(db.query(User).filter(User.organization_id == org), db, org, rt.IA, User.id, "prueba",
                               propio=p.id)
        assert p.id in {u.id for u in q}   # quien pregunta siempre ve lo suyo

    class _Ticket:
        organization_id, requester_user_id, requester_email = org, p.id, None
    assert rt.bloqueado_ticket(db, _Ticket, rt.IA, "prueba")
    _Ticket.requester_user_id = None
    assert not rt.bloqueado_ticket(db, _Ticket, rt.IA, "prueba")
    # Una sola entrada por sitio y sesión, aunque se consulte varias veces.
    db.flush()
    with sin_filtro_de_tenant(db):
        assert db.query(AuditLog).filter(AuditLog.action == "RGPD_TRATAMIENTO_EXCLUIDO",
                                         AuditLog.resource_name == "prueba", AuditLog.resource_id == "ia").count() == 1


def test_reunion_sin_las_palabras_de_quien_esta_fuera_de_la_ia_y_limitado_cuenta_como_no_a_grabar(db):
    from types import SimpleNamespace as N
    from app.services.reuniones import consultas
    from app.services.reuniones.analisis import codigo_sin_texto, texto_para_analizar
    org = _org(db)
    p = _persona(db, org)
    _limitar(db, org, subject_email="cliente@ejemplo.com")
    dentro = N(id="pa", user_id=p.id, email=None)
    fuera = N(id="pb", user_id=None, email="Cliente@Ejemplo.com")
    seg = [N(participant_id="pa", user_id=p.id, text="hola", speaker="A", start_ms=0, end_ms=1),
           N(participant_id="pb", user_id=None, text="secreto", speaker="B", start_ms=1, end_ms=2)]
    reunion = N(organization_id=org, participantes=[dentro, fuera], segmentos=seg, transcript="hola secreto")
    texto = texto_para_analizar(reunion, db)
    assert "hola" in texto and "secreto" not in texto
    assert consultas.participante_fuera(db, reunion, fuera, rt.GRABACION)
    assert not consultas.participante_fuera(db, reunion, dentro, rt.GRABACION)
    plana = N(organization_id=org, participantes=[dentro, fuera], segmentos=[], transcript="hola secreto")
    assert texto_para_analizar(plana, db) == "" and codigo_sin_texto(db, plana) == "rgpd_ia_excluida"


def test_textos_nuevos_en_todos_sus_idiomas():
    from app.core.codigos_de_error import MENSAJES, MENSAJES_DEL_OPERADOR
    from app.services.textos_de_salida import TEXTOS
    from app.services.traduccion.textos_del_sistema import AVISOS
    assert {"rgpd_ia_excluida", "rgpd_grabacion_limitada"} <= set(MENSAJES) | set(MENSAJES_DEL_OPERADOR)
    assert set(TEXTOS["rgpd.ia_excluida"]) >= {"es", "en", "zh"}
    assert len(AVISOS["ia_rgpd_excluida"]) == len(AVISOS["ia_limite_de_uso"]) == 8
