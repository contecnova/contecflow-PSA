"""Auditorías F0: modelo de datos, migración 225 desde Certificaciones y compatibilidad (30-11-2026).

Docs: docs/AUDITORIAS.md. Lo crítico:
- la migración 225 y los modelos casan (20 tablas, `organization_id` NOT NULL, únicos por empresa);
- la copia desde Certificaciones conserva ids y valores, la segunda pasada no copia nada, la
  comprobación PARA sin borrar si algo no cuadra, y la bajada devuelve las filas;
- aislamiento entre empresas en las tablas nuevas y en la fachada de Certificaciones;
- las rutas de Certificaciones responden igual leyendo de `aud_*` y no ven lo del módulo;
- semillas (tipos, niveles LPA y plantillas) completas en es/en/zh, idempotentes y congeladas;
- capacidades, BPM y GRC (bloqueo legal, retención, RGPD) conocen el módulo.
"""
from __future__ import annotations

import importlib.util
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
import sqlalchemy as sa

from tests.conftest import auth
from tests.test_certificaciones import _otra_empresa, _programa, _usuario, contenido  # noqa: F401 (fixture)

REPO = Path(__file__).resolve().parents[1]
BASE = "/api/v1/certificaciones"
IDIOMAS = ("es", "en", "zh")


def _m225():
    spec = importlib.util.spec_from_file_location("m225", REPO / "alembic" / "versions" / "225_auditorias.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── Modelo y migración casan ─────────────────────────────────────────────────

def test_migracion_225_encadenada_y_igual_que_los_modelos():
    from app.db.base import Base
    from app.models import auditorias, formularios
    m = _m225()
    assert m.down_revision == "224_indice_de_conocimiento"
    assert m.TABLAS == formularios.TABLAS + auditorias.TABLAS
    assert len(m.TABLAS) == 20
    definicion = m._definicion()
    # F3 (migración 231, docs/AUDITORIAS.md §12): columnas añadidas después; la 225 sigue congelada.
    spec = importlib.util.spec_from_file_location("m231", REPO / "alembic" / "versions" / "231_auditorias_f3.py")
    m231 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m231)
    posteriores = m231.nombres_de_columnas()
    # F4 (migración 234, docs/AUDITORIAS.md §13): más columnas de `aud_configuracion`.
    spec = importlib.util.spec_from_file_location("m234", REPO / "alembic" / "versions" / "234_auditorias_f4.py")
    m234 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m234)
    for tabla, cols in m234.nombres_de_columnas().items():
        posteriores[tabla] = posteriores.get(tabla, set()) | cols
    # F5 (migración 236, docs/AUDITORIAS.md §14): externos y portales.
    spec = importlib.util.spec_from_file_location("m236", REPO / "alembic" / "versions" / "236_auditorias_f5.py")
    m236 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m236)
    for tabla, cols in m236.nombres_de_columnas().items():
        posteriores[tabla] = posteriores.get(tabla, set()) | cols
    # F7 (migración 241, docs/AUDITORIAS.md §16): `frm_preguntas.extra`.
    spec = importlib.util.spec_from_file_location("m241", REPO / "alembic" / "versions" / "241_formularios_comunes.py")
    m241 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m241)
    for tabla, cols in m241.nombres_de_columnas().items():
        posteriores[tabla] = posteriores.get(tabla, set()) | cols
    # En campo (migración 274, PENDIENTE 37; docs/AUDITORIAS.md §17): vídeo, in situ, QR del ámbito y copias de fuera.
    spec = importlib.util.spec_from_file_location("m274", REPO / "alembic" / "versions" / "274_auditorias_en_campo.py")
    m274 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m274)
    for tabla, cols in m274.nombres_de_columnas().items():
        posteriores[tabla] = posteriores.get(tabla, set()) | cols
    for tabla in m.TABLAS:
        cols = {c.name: c for c in definicion[tabla][0] if isinstance(c, sa.Column)}
        assert cols["organization_id"].nullable is False, tabla
        if tabla in auditorias.RETIRADAS:      # retirada después (D-15, migración 243): ya no está en los modelos
            assert tabla not in Base.metadata.tables, tabla
            continue
        assert set(cols) | posteriores.get(tabla, set()) == set(Base.metadata.tables[tabla].c.keys()), tabla
        for nombre, columnas in definicion[tabla][2].items():
            assert columnas[0] == "organization_id", (tabla, nombre)
    # Los únicos de los modelos empiezan por la empresa.
    for tabla in (t for t in m.TABLAS if t not in auditorias.RETIRADAS):
        for ix in Base.metadata.tables[tabla].indexes:
            if ix.unique:
                assert ix.columns.keys()[0] == "organization_id", (tabla, ix.name)


def test_las_tablas_de_certificaciones_ya_no_estan_en_los_modelos():
    from app.db.base import Base
    from app.models import certificaciones
    for tabla in certificaciones.TABLAS_EN_AUDITORIAS:
        assert tabla not in Base.metadata.tables
    fk = next(iter(Base.metadata.tables["cert_paquetes"].c.acceso_id.foreign_keys))
    assert fk.column.table.name == "aud_accesos"


# ── Migración de datos desde Certificaciones ─────────────────────────────────

def _base_con_certificaciones():
    """SQLite nueva con el esquema actual y las 5 tablas antiguas de Certificaciones con datos."""
    from app.db.base import Base
    import app.models  # noqa: F401
    m = _m225()
    eng = sa.create_engine("sqlite://")
    Base.metadata.create_all(eng)
    with eng.begin() as conn:
        md = sa.MetaData()
        md.reflect(conn)
        # Las tablas de la 225 retiradas después (D-15, migración 243) existían cuando corría la 225.
        from app.models.auditorias import RETIRADAS
        for tabla in RETIRADAS:
            sa.Table(tabla, md, *m._definicion()[tabla][0]).create(conn)
        for tabla in m.LEGADAS:
            columnas = m._definicion_legada()[tabla][0]
            sa.Table(tabla, md, *columnas).create(conn)
        ahora = datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc)
        for org in ("org-a", "org-b"):
            conn.execute(sa.text(f"INSERT INTO cert_accesos (id, organization_id, auditor_id, programa_id, token_hash, "
                                 f"desde, hasta, usos) VALUES ('acc-{org}', '{org}', 'aud-1', 'prog-{org}', "
                                 f"'h-{org}', :d, :d, 3)"), {"d": ahora})
            conn.execute(sa.text(f"INSERT INTO cert_accesos_registro (id, organization_id, acceso_id, recurso, ip) "
                                 f"VALUES ('reg-{org}', '{org}', 'acc-{org}', 'programa', '10.0.0.1')"))
            conn.execute(sa.text(
                f"INSERT INTO cert_auditorias (id, organization_id, programa_id, codigo, tipo, estado, fecha_inicio, "
                f"auditor_id, plan, agenda, conclusion) VALUES ('a-{org}', '{org}', 'prog-{org}', 'AUD-0001', "
                f"'certificacion_f2', 'cerrada', :f, 'aud-1', 'Plan', '[]', 'favorable')"), {"f": date(2026, 11, 1)})
            conn.execute(sa.text(
                f"INSERT INTO cert_hallazgos (id, organization_id, auditoria_id, programa_id, codigo, tipo, titulo, "
                f"estado) VALUES ('h-{org}', '{org}', 'a-{org}', 'prog-{org}', 'HAL-0001', 'nc_mayor', 'Sin copias', "
                f"'abierto')"))
            conn.execute(sa.text(
                f"INSERT INTO cert_acciones (id, organization_id, hallazgo_id, plan, estado, analisis_causa) "
                f"VALUES ('x-{org}', '{org}', 'h-{org}', 'Copias diarias', 'hecha', 'Sin política')"))
    return eng, m


def test_migracion_conserva_ids_y_valores_y_la_segunda_pasada_no_copia_nada():
    eng, m = _base_con_certificaciones()
    with eng.begin() as conn:
        primera = m.migrar_certificaciones(conn, borrar=False)
        assert primera["copiadas"] == {"cert_accesos": 2, "cert_accesos_registro": 2, "cert_auditorias": 2,
                                       "cert_hallazgos": 2, "cert_acciones": 2}
        # Tipos de familia certificación por empresa (los 7 de siempre).
        assert conn.execute(sa.text("SELECT COUNT(*) FROM aud_tipos WHERE familia = 'certificacion'")).scalar() == 14
        segunda = m.migrar_certificaciones(conn, borrar=False)
        assert set(segunda["copiadas"].values()) == {0}
        a = conn.execute(sa.text("SELECT origen, codigo, tipo, programa_cert_id, auditor_externo_id, conclusion "
                                 "FROM aud_auditorias WHERE id = 'a-org-a'")).one()
        assert tuple(a) == ("certificacion", "AUD-0001", "certificacion_f2", "prog-org-a", "aud-1", "favorable")
        x = conn.execute(sa.text("SELECT clase, metodo, plan, analisis_causa, estado FROM aud_acciones "
                                 "WHERE id = 'x-org-b'")).one()
        assert tuple(x) == ("correctiva", "simple", "Copias diarias", "Sin política", "hecha")
        assert conn.execute(sa.text("SELECT modo, programa_cert_id, usos FROM aud_accesos WHERE id = 'acc-org-a'")
                            ).one() == ("lectura", "prog-org-a", 3)
        # Con todo comprobado, se retiran las tablas de origen; nada se pierde.
        tercera = m.migrar_certificaciones(conn, borrar=True)
        assert set(tercera["borradas"]) == set(m.LEGADAS)
        assert not set(m.LEGADAS) & set(sa.inspect(conn).get_table_names())
        for tabla in ("aud_auditorias", "aud_hallazgos", "aud_acciones", "aud_accesos", "aud_accesos_registro"):
            assert conn.execute(sa.text(f"SELECT COUNT(*) FROM {tabla}")).scalar() == 2, tabla  # noqa: S608
        assert m.migrar_certificaciones(conn) == {"sin_origen": True}


def test_si_la_copia_no_cuadra_para_sin_borrar():
    eng, m = _base_con_certificaciones()
    with eng.begin() as conn:
        m.migrar_certificaciones(conn, borrar=False)
        conn.execute(sa.text("UPDATE aud_hallazgos SET titulo = 'otro' WHERE id = 'h-org-a'"))
        with pytest.raises(m.MigracionNoCuadra) as e:
            m.migrar_certificaciones(conn, borrar=True)
        assert "h-org-a" in str(e.value) and "no se ha borrado nada" in str(e.value)
        assert set(m.LEGADAS) <= set(sa.inspect(conn).get_table_names())


def test_la_bajada_devuelve_las_filas_con_los_mismos_ids():
    eng, m = _base_con_certificaciones()
    with eng.begin() as conn:
        antes = {t: sorted(r[0] for r in conn.execute(sa.text(f"SELECT id FROM {t}"))) for t in m.LEGADAS}  # noqa: S608
        m.migrar_certificaciones(conn, borrar=True)
        assert m.datos_propios_del_modulo(conn) == {}
        md = sa.MetaData()
        md.reflect(conn)
        for tabla in m.LEGADAS:
            sa.Table(tabla, md, *m._definicion_legada()[tabla][0]).create(conn)
        informe = m.devolver_a_certificaciones(conn)
        assert informe["cert_auditorias"] == 2
        despues = {t: sorted(r[0] for r in conn.execute(sa.text(f"SELECT id FROM {t}"))) for t in m.LEGADAS}  # noqa: S608
        assert despues == antes
        assert conn.execute(sa.text("SELECT programa_id, auditor_id FROM cert_auditorias WHERE id = 'a-org-b'")
                            ).one() == ("prog-org-b", "aud-1")


def test_la_bajada_se_niega_si_el_modulo_tiene_datos_propios():
    eng, m = _base_con_certificaciones()
    with eng.begin() as conn:
        m.migrar_certificaciones(conn, borrar=True)
        conn.execute(sa.text("INSERT INTO aud_auditorias (id, organization_id, origen, codigo, tipo, estado, "
                             "sin_conexion) VALUES ('propia', 'org-a', 'auditorias', 'AUD-0002', 'interna', "
                             "'planificada', 0)"))
        assert m.datos_propios_del_modulo(conn) == {"aud_auditorias": 1}


# ── Fachada de Certificaciones sobre las tablas nuevas ───────────────────────

def test_certificaciones_escribe_en_aud_con_origen_y_mismo_id(db, contenido):  # noqa: F811
    from app.models.auditorias import AudAccion, AudAuditoria, AudHallazgo
    from app.services.certificaciones import auditorias
    admin = _usuario(db, "admin-test-id")
    p = _programa(db, admin)
    a = auditorias.crear(db, admin, {"programa_id": p.id, "tipo": "interna"})
    h = auditorias.crear_hallazgo(db, admin, a["id"], {"tipo": "nc_menor", "titulo": "Sin MFA"})
    x = auditorias.crear_accion(db, admin, h["id"], {"plan": "Exigir MFA"})
    fila = db.get(AudAuditoria, a["id"])
    assert fila.origen == "certificacion" and fila.programa_cert_id == p.id and fila.tipo == "interna"
    assert db.get(AudHallazgo, h["id"]).origen == "certificacion"
    assert db.get(AudAccion, x["id"]).clase == "correctiva"


def test_la_ficha_de_certificaciones_por_auditorias_no_ve_lo_del_modulo(client, db, contenido,  # noqa: F811
                                                                        admin_token):
    from app.models.auditorias import AudAuditoria
    from app.services.auditorias import catalogo
    from tests.test_auditorias_f2 import _preparar
    admin = _preparar(db)
    p = _programa(db, admin)
    catalogo.sembrar_tipos(db, admin.organization_id)
    db.add(AudAuditoria(organization_id=admin.organization_id, codigo="AUD-0001", tipo="cinco_s",
                        estado="planificada"))
    db.commit()
    # Las rutas `/certificaciones/auditorias` se retiraron (PENDIENTE 33, docs/integraciones/RUTAS_OBSOLETAS.md):
    # la ficha de Certificaciones sale por las de Auditorías con `programa_cert_id` (F6, §15.2; la retirada la
    # vigila `test_auditorias_f6.py`).
    r = client.post("/api/v1/auditorias", headers=auth(admin_token), json={"programa_cert_id": p.id, "tipo": "interna"})
    assert r.status_code == 201, r.text
    d = r.json()["data"]
    # El código se cuenta sobre toda la tabla: no choca con la auditoría del módulo.
    assert d["codigo"] == "AUD-0002"
    assert set(d) >= {"id", "codigo", "programa_id", "tipo", "marco", "estado", "auditor_id", "agenda", "muestras",
                      "hallazgos", "hallazgos_abiertos"}
    lista = client.get("/api/v1/auditorias", headers=auth(admin_token),
                       params={"ficha": "certificacion"}).json()["data"]
    assert [x["codigo"] for x in lista] == ["AUD-0002"]
    r = client.post(f"/api/v1/auditorias/{d['id']}/hallazgos", headers=auth(admin_token),
                    json={"tipo": "nc_mayor", "titulo": "Sin copias"})
    assert r.status_code == 201, r.text
    lista = client.get("/api/v1/auditorias", headers=auth(admin_token),
                       params={"ficha": "certificacion", "programa_cert_id": p.id}).json()["data"]
    assert [(x["codigo"], x["hallazgos"]) for x in lista] == [("AUD-0002", 1)]


def test_otra_empresa_no_ve_las_auditorias_ni_los_tipos(db, contenido):  # noqa: F811
    from app.core.errores import ErrorDeDominio
    from app.models.auditorias import AudTipo
    from app.services.auditorias import catalogo, datos
    from app.services.certificaciones import auditorias
    admin = _usuario(db, "admin-test-id")
    ajeno = _otra_empresa(db)
    p = _programa(db, admin)
    a = auditorias.crear(db, admin, {"programa_id": p.id, "tipo": "interna"})
    catalogo.sembrar_tipos(db, ajeno.organization_id)
    db.commit()
    assert datos.listar_auditorias(db, ajeno) == []
    assert auditorias.listar(db, ajeno) == []
    with pytest.raises(ErrorDeDominio) as e:
        datos.obtener(db, ajeno, a["id"])
    assert e.value.status_code == 404
    with pytest.raises(ErrorDeDominio):
        auditorias.detalle(db, ajeno, a["id"])
    # Cada empresa tiene sus tipos (único por empresa y clave).
    assert db.query(AudTipo).filter(AudTipo.clave == "interna").count() == 2


def test_arbol_de_ambitos(db):
    from app.core.errores import ErrorDeDominio
    from app.services.auditorias import datos
    admin = _usuario(db, "admin-test-id")
    sede = datos.crear_ambito(db, admin, {"nombre": "Sede Norte", "nivel": "sede"})
    planta = datos.crear_ambito(db, admin, {"nombre": "Planta 1", "nivel": "planta", "padre_id": sede.id})
    linea = datos.crear_ambito(db, admin, {"nombre": "Línea A", "nivel": "linea", "padre_id": planta.id,
                                           "objeto_tipo": "cmdb", "objeto_id": "ci-1"})
    db.commit()
    assert linea.ruta == f"/{sede.id}/{planta.id}/{linea.id}/" and linea.profundidad == 2
    assert set(datos.descendientes(db, admin.organization_id, sede)) == {sede.id, planta.id, linea.id}
    with pytest.raises(ErrorDeDominio):
        datos.crear_ambito(db, admin, {"nombre": "X", "objeto_tipo": "nave_espacial", "objeto_id": "1"})
    ajeno = _otra_empresa(db)
    with pytest.raises(ErrorDeDominio):
        datos.crear_ambito(db, ajeno, {"nombre": "Intruso", "padre_id": sede.id})


# ── Semillas ─────────────────────────────────────────────────────────────────

def test_semilla_de_tipos_y_niveles_completa_en_tres_idiomas():
    from app.models.auditorias import FAMILIAS
    from app.services.auditorias import catalogo
    c = catalogo.cargar(forzar=True)
    assert c["errores"] == []
    claves = {t["clave"] for t in c["tipos"]}
    assert {"interna", "certificacion_f1", "certificacion_f2", "seguimiento", "renovacion", "cliente",
            "regulatoria"} <= claves
    assert {t["familia"] for t in c["tipos"]} == set(FAMILIAS)       # D5: todas las familias sembradas
    for t in c["tipos"]:
        assert all(t["nombres"][i].strip() for i in IDIOMAS), t["clave"]
        assert not t.get("ubicacion", False), t["clave"]               # D8: apagada por defecto
    assert [n["nivel"] for n in c["niveles"]] == [1, 2, 3, 4]


def test_biblioteca_de_plantillas_completa_en_tres_idiomas():
    from app.services.formularios import biblioteca
    c = biblioteca.cargar(forzar=True)
    assert c["errores"] == []
    assert set(c["plantillas"]) == {"cinco_s", "lpa", "iso9001_interna", "iso14001", "iso45001", "gemba",
                                    "proveedor", "inspeccion_seguridad",
                                    "autoevaluacion_proveedor"}   # F5 (docs/AUDITORIAS.md §14)
    for clave, p in c["plantillas"].items():
        assert all(p["nombres"][i].strip() for i in IDIOMAS), clave
        for s in p["secciones"]:
            assert all(s["titulos"][i].strip() for i in IDIOMAS), (clave, s["clave"])
            for q in s["preguntas"]:
                assert all(q["textos"][i].strip() for i in IDIOMAS), (clave, q["clave"])
    # Los tipos apuntan a plantillas que existen.
    from app.services.auditorias import catalogo
    for t in catalogo.cargar(forzar=True)["tipos"]:
        assert t.get("plantilla") is None or t["plantilla"] in c["plantillas"], t["clave"]


def test_siembra_idempotente_congelada_y_por_empresa(db):
    from app.models.auditorias import AudNivelLpa, AudTipo
    from app.models.formularios import FrmBanco, FrmPlantilla, FrmVersion
    from app.services.auditorias import catalogo
    from app.services.formularios import biblioteca, esquema
    admin = _usuario(db, "admin-test-id")
    org = admin.organization_id
    primero = catalogo.sembrar(db, org)
    db.commit()
    # 9 desde F5 (30-11-2026): + `autoevaluacion_proveedor` (docs/AUDITORIAS.md §14).
    assert primero["plantillas"]["creadas"] + primero["plantillas"]["sin_cambios"] == 9
    segundo = catalogo.sembrar(db, org)
    db.commit()
    assert segundo["tipos"]["creados"] == 0 and segundo["niveles_lpa"] == 0
    assert segundo["plantillas"]["creadas"] == 0 and segundo["plantillas"]["sin_cambios"] == 9
    assert db.query(FrmPlantilla).filter(FrmPlantilla.organization_id == org).count() == 9
    assert db.query(FrmBanco).filter(FrmBanco.organization_id == org, FrmBanco.clave == "lpa_proceso").count() == 1
    assert db.query(AudNivelLpa).filter(AudNivelLpa.organization_id == org).count() == 4
    # Versión 1 publicada y congelada con su huella.
    v = biblioteca.version_vigente(db, org, "cinco_s")
    assert v.numero == 1 and v.estado == "publicada" and esquema.intacta(db, v)
    with pytest.raises(Exception):
        esquema.exigir_editable(v)
    # Lo editado por la empresa no se pisa.
    t = db.query(AudTipo).filter(AudTipo.organization_id == org, AudTipo.clave == "cinco_s").one()
    t.editado, t.umbral_verde = True, 90.0
    db.commit()
    catalogo.sembrar_tipos(db, org)
    db.commit()
    assert db.get(AudTipo, t.id).umbral_verde == 90.0
    assert db.query(FrmVersion).filter(FrmVersion.organization_id == org).count() == 9


# ── Capacidades, BPM y GRC ───────────────────────────────────────────────────

def test_capacidades_en_backend_y_frontend():
    from app.core.capacidades import CAPACIDADES
    ts = (REPO / "frontend" / "src" / "permisos" / "capacidades.ts").read_text(encoding="utf8")
    for c in ("auditorias.ver", "auditorias.ejecutar", "auditorias.gestionar", "auditorias.plantillas",
              "auditorias.administrar"):
        assert c in CAPACIDADES and f"'{c}'" in ts
    assert CAPACIDADES["auditorias.administrar"].roles == ("admin",)
    assert "subcontractor" not in CAPACIDADES["auditorias.ver"].roles


def test_procesos_bpm_del_modulo_en_el_catalogo():
    from app.services.bpmn_process_service import PROCESS_CATALOGUE
    claves = {e["key"]: e for e in PROCESS_CATALOGUE}
    assert len(claves["audit_execution"]["steps"]) == 8
    assert len(claves["audit_nonconformity_capa"]["steps"]) == 8
    assert "cert_audit_capa" in claves                       # se conserva como variante
    for idioma in IDIOMAS:
        texto = (REPO / "frontend" / "src" / "pages" / "bpm" / "catalogo" / "textosLineales" / f"{idioma}.ts"
                 ).read_text(encoding="utf8")
        assert '"audit_execution"' in texto and '"audit_nonconformity_capa"' in texto


def test_bloqueo_legal_retencion_y_rgpd_conocen_el_modulo():
    from app.db.bloqueo_legal import TIPOS
    # D-15 (migración 243): los registros de accesos ya no son tipos (están en la auditoría común).
    assert "auditoria_accesos_registro" not in TIPOS and "cert_accesos_registro" not in TIPOS
    for clave in ("auditorias", "auditoria_evidencias", "cert_auditorias"):
        tipo = TIPOS[clave]
        modelo = tipo.modelo()
        for campo in tipo.campos:
            assert hasattr(modelo, campo), (clave, campo)
    for idioma in IDIOMAS:
        texto = (REPO / "frontend" / "src" / "i18n" / "langs" / f"{idioma}.mjs").read_text(encoding="utf8")
        for clave in ("auditorias", "auditoria_evidencias"):
            assert f"retencion_tipo_{clave}:" in texto, (idioma, clave)


def test_rgpd_copia_y_quita_la_ubicacion(db):
    from app.models.auditorias import AudAuditoria, AudEvidencia
    from app.services.auditorias import catalogo, rgpd
    admin = _usuario(db, "admin-test-id")
    org = admin.organization_id
    catalogo.sembrar_tipos(db, org)
    a = AudAuditoria(organization_id=org, codigo="AUD-0901", tipo="inspeccion", auditor_usuario_id=admin.id,
                     ubicacion_inicio={"lat": 40.4, "lon": -3.7}, equipo=[admin.id, "otro"])
    db.add(a)
    db.flush()
    db.add(AudEvidencia(organization_id=org, auditoria_id=a.id, tipo="foto", subida_por=admin.id,
                        ubicacion={"lat": 40.4, "lon": -3.7}))
    db.commit()
    copia = rgpd.copia(db, admin.id, org)
    assert copia["audits"][0]["codigo"] == "AUD-0901" and copia["audit_evidence"][0]["ubicacion"]
    informe = rgpd.suprimir(db, admin)
    db.commit()
    assert informe["ubicaciones_evidencias"] == 1 and informe["ubicaciones_auditorias"] == 1
    fila = db.get(AudAuditoria, a.id)
    assert fila.ubicacion_inicio is None and fila.equipo == ["otro"]
