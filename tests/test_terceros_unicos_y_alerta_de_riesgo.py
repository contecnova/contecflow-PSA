"""D-19 (maestro único de terceros, migración 255) y D-32 (alerta de riesgo de proyecto), 01-12-2026.

docs/propuestas/DUPLICADOS.md D-19 y D-32. Sin ejecutar al escribirlos (orden de la ronda): van en la
prueba general.
"""
from __future__ import annotations

import importlib.util
import json
import uuid
from pathlib import Path

import sqlalchemy as sa

from tests.conftest import auth

REPO = Path(__file__).resolve().parents[1]
VERSIONES = REPO / "alembic" / "versions"
NOMBRE = "255_terceros_maestro_unico"


def _modulo():
    spec = importlib.util.spec_from_file_location(NOMBRE, VERSIONES / f"{NOMBRE}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ── Migración 255 ─────────────────────────────────────────────────────────────

def test_255_encadenada_autonoma_y_declarada():
    m = _modulo()
    assert m.revision == NOMBRE and m.down_revision == "254_riesgo_de_proyecto_unico"
    fuente = (VERSIONES / f"{NOMBRE}.py").read_text(encoding="utf8")
    assert "from app.services" not in fuente and "import app.services" not in fuente
    assert NOMBRE in (REPO / "docs" / "DESPLIEGUE.md").read_text(encoding="utf8")
    assert NOMBRE in (REPO / "alembic" / "NAMING_CONVENTION.md").read_text(encoding="utf8")


def _esquema_254(conn):
    """Lo mínimo de las tablas que toca la 255, como estaban en la 254 (SQLite)."""
    md = sa.MetaData()
    sa.Table("organizations", md, sa.Column("id", sa.String(36), primary_key=True))
    sa.Table("users", md, sa.Column("id", sa.String(36), primary_key=True))
    sa.Table("alm_vendors", md,
             sa.Column("id", sa.String(36), primary_key=True),
             sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id"), nullable=False),
             sa.Column("name", sa.String(200), nullable=False), sa.Column("category", sa.String(20)),
             sa.Column("website", sa.String(500)), sa.Column("support_email", sa.String(200)),
             sa.Column("support_phone", sa.String(50)), sa.Column("support_url", sa.String(500)),
             sa.Column("account_manager", sa.String(200)), sa.Column("account_number", sa.String(100)),
             sa.Column("tax_id", sa.String(50)), sa.Column("address", sa.Text()), sa.Column("country", sa.String(3)),
             sa.Column("notes", sa.Text()), sa.Column("is_active", sa.Boolean()),
             sa.Column("created_at", sa.DateTime(timezone=True)), sa.Column("updated_at", sa.DateTime(timezone=True)))
    sa.Table("subcontractors", md,
             sa.Column("id", sa.String(36), primary_key=True),
             sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id"), nullable=False),
             sa.Column("code", sa.String(20), nullable=False), sa.Column("name", sa.String(255), nullable=False),
             sa.Column("company", sa.String(255)), sa.Column("email", sa.String(255)), sa.Column("phone", sa.String(50)),
             sa.Column("country", sa.String(100)), sa.Column("vat_number", sa.String(50)),
             sa.Column("currency", sa.String(3)), sa.Column("is_active", sa.Boolean()), sa.Column("notes", sa.Text()),
             sa.Column("created_at", sa.DateTime(timezone=True)), sa.Column("updated_at", sa.DateTime(timezone=True)),
             sa.Column("kind", sa.String(20), nullable=False, server_default="company"),
             sa.Column("lifecycle_status", sa.String(20), nullable=False, server_default="active"),
             sa.Column("website", sa.String(500)), sa.Column("address", sa.Text()),
             sa.Column("training_enabled", sa.Boolean(), nullable=False, server_default="0"),
             sa.Column("data_access", sa.Boolean(), nullable=False, server_default="0"),
             sa.Column("alm_vendor_id", sa.String(36), sa.ForeignKey("alm_vendors.id", ondelete="SET NULL")))
    sa.Table("alm_contracts", md, sa.Column("id", sa.String(36), primary_key=True),
             sa.Column("vendor_id", sa.String(36), sa.ForeignKey("alm_vendors.id", ondelete="SET NULL")))
    sa.Table("vendor_scores", md, sa.Column("id", sa.String(36), primary_key=True),
             sa.Column("vendor_id", sa.String(36), sa.ForeignKey("alm_vendors.id", ondelete="CASCADE"), nullable=False))
    sa.Table("sw_products", md, sa.Column("id", sa.String(36), primary_key=True),
             sa.Column("alm_vendor_id", sa.String(36), sa.ForeignKey("alm_vendors.id", ondelete="SET NULL")))
    sa.Table("cert_entidades", md, sa.Column("id", sa.String(36), primary_key=True),
             sa.Column("organization_id", sa.String(36), nullable=False),
             sa.Column("nombre", sa.String(200), nullable=False), sa.Column("tipo", sa.String(30)),
             sa.Column("subcontractor_id", sa.String(36), sa.ForeignKey("subcontractors.id", ondelete="SET NULL")),
             sa.Column("contacto_email", sa.String(255)), sa.Column("web", sa.String(300)),
             sa.Column("activo", sa.Boolean()), sa.Column("created_at", sa.DateTime(timezone=True)))
    sa.Table("cert_proveedores", md, sa.Column("id", sa.String(36), primary_key=True),
             sa.Column("organization_id", sa.String(36), nullable=False),
             sa.Column("subcontractor_id", sa.String(36), sa.ForeignKey("subcontractors.id", ondelete="SET NULL")),
             sa.Column("nombre", sa.String(200), nullable=False), sa.Column("criticidad", sa.String(10)),
             sa.Column("created_at", sa.DateTime(timezone=True)))
    sa.Table("audit_logs", md, sa.Column("id", sa.String(36), primary_key=True),
             sa.Column("organization_id", sa.String(36)), sa.Column("user_id", sa.String(36)),
             sa.Column("user_name", sa.String(255)), sa.Column("ip_address", sa.String(45)),
             sa.Column("user_agent", sa.String(500)), sa.Column("action", sa.String(50)),
             sa.Column("resource", sa.String(100)), sa.Column("resource_id", sa.String(36)),
             sa.Column("resource_name", sa.String(255)), sa.Column("old_values", sa.Text()),
             sa.Column("new_values", sa.Text()), sa.Column("metadata", sa.Text()),
             sa.Column("created_at", sa.DateTime(timezone=True)))
    md.create_all(conn)
    sa.Index("uq_cert_entidades_org_nombre", md.tables["cert_entidades"].c.organization_id,
             md.tables["cert_entidades"].c.nombre, unique=True).create(conn)


def _correr(conn, funcion):
    from alembic.operations import Operations
    from alembic.runtime.migration import MigrationContext
    ctx = MigrationContext.configure(conn)
    with Operations.context(ctx):
        funcion()


def test_255_sube_sin_perder_nada_y_baja_de_verdad():
    m = _modulo()
    motor = sa.create_engine("sqlite://")
    with motor.begin() as conn:
        _esquema_254(conn)
        x = lambda sql, **p: conn.execute(sa.text(sql), p)  # noqa: E731
        x("INSERT INTO organizations (id) VALUES ('o1')")
        # Un fabricante enlazado a una subcontrata (se fusiona) y otro suelto (pasa con su id).
        x("INSERT INTO alm_vendors (id, organization_id, name, category, tax_id, support_email, is_active) "
          "VALUES ('v1', 'o1', 'Microsoft', 'software', 'B111', 'soporte@ms.example', 1)")
        x("INSERT INTO alm_vendors (id, organization_id, name, category, is_active) VALUES ('v2', 'o1', 'Dell', 'hardware', 1)")
        x("INSERT INTO subcontractors (id, organization_id, code, name, is_active, alm_vendor_id, kind, lifecycle_status,"
          " training_enabled, data_access) VALUES ('s1', 'o1', 'SUB-0001', 'Microsoft Ibérica', 1, 'v1', 'company', 'active', 0, 0)")
        x("INSERT INTO alm_contracts (id, vendor_id) VALUES ('c1', 'v1'), ('c2', 'v2')")
        x("INSERT INTO vendor_scores (id, vendor_id) VALUES ('vs1', 'v1')")
        x("INSERT INTO sw_products (id, alm_vendor_id) VALUES ('p1', 'v2')")
        # Una empresa colaboradora sin enlace con el nombre de la subcontrata (se une a ella) y un
        # proveedor crítico que no existe (tercero nuevo).
        x("INSERT INTO cert_entidades (id, organization_id, nombre, tipo, contacto_email, activo) "
          "VALUES ('e1', 'o1', 'microsoft ibérica', 'consultora', 'c@ms.example', 1)")
        x("INSERT INTO cert_proveedores (id, organization_id, nombre, criticidad) VALUES ('k1', 'o1', 'AWS', 'alta')")

        _correr(conn, m.upgrade)

        tablas = set(sa.inspect(conn).get_table_names())
        assert "alm_vendors" not in tablas
        assert "alm_vendor_id" not in {c["name"] for c in sa.inspect(conn).get_columns("subcontractors")}
        terceros = {r["id"]: dict(r) for r in x("SELECT * FROM subcontractors").mappings()}
        # Fusionado: la subcontrata conserva su nombre, gana el rol y lo que no tenía.
        s1 = terceros["s1"]
        assert set(json.loads(s1["roles"])) == {"subcontrata", "fabricante", "certificacion"}
        assert s1["vat_number"] == "B111" and s1["support_email"] == "soporte@ms.example"
        assert s1["name"] == "Microsoft Ibérica" and s1["email"] == "c@ms.example"
        # Suelto: mismo id.
        assert json.loads(terceros["v2"]["roles"]) == ["fabricante"] and terceros["v2"]["category"] == "hardware"
        # Claves de ALM: el fusionado apunta a la subcontrata; el suelto, a su mismo id.
        assert x("SELECT vendor_id FROM alm_contracts WHERE id = 'c1'").scalar() == "s1"
        assert x("SELECT vendor_id FROM alm_contracts WHERE id = 'c2'").scalar() == "v2"
        assert x("SELECT subcontractor_id FROM vendor_scores WHERE id = 'vs1'").scalar() == "s1"
        assert x("SELECT vendor_id FROM sw_products WHERE id = 'p1'").scalar() == "v2"
        # Evaluaciones sobre el tercero único.
        assert x("SELECT subcontractor_id FROM cert_entidades WHERE id = 'e1'").scalar() == "s1"
        nuevo = x("SELECT subcontractor_id FROM cert_proveedores WHERE id = 'k1'").scalar()
        assert terceros[nuevo]["name"] == "AWS" and json.loads(terceros[nuevo]["roles"]) == ["proveedor"]
        # La copia de cada fila de origen está en la auditoría común (bloque marcado).
        copias = [json.loads(r[0]) for r in x("SELECT metadata FROM audit_logs WHERE action = 'MERGE'")]
        assert {(c["importado_de"], c["id_original"]) for c in copias} == {
            ("alm_vendors", "v1"), ("alm_vendors", "v2"), ("cert_entidades", "e1"), ("cert_proveedores", "k1")}
        assert all(c["bloque"] == NOMBRE for c in copias)

        _correr(conn, m.downgrade)

        assert {r[0] for r in x("SELECT id FROM alm_vendors")} == {"v1", "v2"}
        assert x("SELECT name FROM alm_vendors WHERE id = 'v1'").scalar() == "Microsoft"
        assert x("SELECT vendor_id FROM alm_contracts WHERE id = 'c1'").scalar() == "v1"
        assert x("SELECT vendor_id FROM vendor_scores WHERE id = 'vs1'").scalar() == "v1"
        assert x("SELECT alm_vendor_id FROM sw_products WHERE id = 'p1'").scalar() == "v2"
        assert x("SELECT alm_vendor_id FROM subcontractors WHERE id = 's1'").scalar() == "v1"
        assert x("SELECT nombre FROM cert_entidades WHERE id = 'e1'").scalar() == "microsoft ibérica"
        assert x("SELECT subcontractor_id FROM cert_entidades WHERE id = 'e1'").scalar() is None
        assert x("SELECT nombre FROM cert_proveedores WHERE id = 'k1'").scalar() == "AWS"
        # Los terceros que solo existían por la fusión (Dell, AWS) ya no están; la subcontrata sí.
        assert {r[0] for r in x("SELECT id FROM subcontractors")} == {"s1"}
        assert x("SELECT vat_number FROM subcontractors WHERE id = 's1'").scalar() is None


# ── Ficha única ───────────────────────────────────────────────────────────────

def test_roles_y_filtro():
    from types import SimpleNamespace
    from app.services.proveedores import terceros
    s = SimpleNamespace(roles=None)
    assert terceros.roles_de(s) == ["subcontrata"]
    assert terceros.anadir_rol(s, "fabricante") and terceros.roles_de(s) == ["subcontrata", "fabricante"]
    assert not terceros.anadir_rol(s, "fabricante")
    assert terceros.quitar_rol(s, "subcontrata") and terceros.roles_de(s) == ["fabricante"]


def test_alm_vendors_es_la_ficha_unica(client, admin_token):
    h = auth(admin_token)
    nombre = f"Fabricante {uuid.uuid4().hex[:6]}"
    r = client.post("/api/v1/alm/vendors", json={"name": nombre, "category": "cloud", "vat_number": "B999"}, headers=h)
    assert r.status_code == 200, r.text
    v = r.json()["data"]
    assert v["roles"] == ["fabricante"] and v["vat_number"] == "B999" and v["code"].startswith("SUB-")
    # La misma ficha en Proveedores, con la misma forma.
    subs = client.get("/api/v1/enterprise/subcontractors", params={"role": "fabricante"}, headers=h).json()["items"]
    assert any(s["id"] == v["id"] and s["category"] == "cloud" for s in subs)
    # Darlo de alta otra vez con el mismo nombre no repite la ficha.
    otra = client.post("/api/v1/alm/vendors", json={"name": nombre.upper()}, headers=h).json()["data"]
    assert otra["id"] == v["id"]


def test_alm_vendors_rechaza_categoria_rara(client, admin_token):
    r = client.post("/api/v1/alm/vendors", json={"name": f"X {uuid.uuid4().hex[:6]}", "category": "nada"},
                    headers=auth(admin_token))
    assert r.status_code == 422 and r.json().get("code") == "proveedor_categoria_no_valida"


def test_el_contrato_de_alm_exige_un_tercero_de_la_empresa(client, admin_token):
    r = client.post("/api/v1/alm/contracts", json={"title": "T", "type": "support", "vendor_id": "no-existe"},
                    headers=auth(admin_token))
    assert r.status_code == 422


def test_la_ficha_trae_las_tres_evaluaciones(client, admin_token):
    h = auth(admin_token)
    v = client.post("/api/v1/alm/vendors", json={"name": f"Eval {uuid.uuid4().hex[:6]}"}, headers=h).json()["data"]
    client.post(f"/api/v1/activity/alm/vendors/{v['id']}/scores", json={"period": "2026", "sla_score": 8.0},
                headers=h)
    ficha = client.get(f"/api/v1/suppliers/{v['id']}/profile", headers=h).json()["data"]
    assert set(ficha["evaluations"]) == {"risk", "certification", "performance"}
    assert ficha["evaluations"]["performance"][0]["period"] == "2026"


def test_proveedor_critico_sin_ficha_crea_o_reutiliza_el_tercero(client, admin_token):
    h = auth(admin_token)
    nombre = f"Crítico {uuid.uuid4().hex[:6]}"
    a = client.post("/api/v1/certificaciones/proveedores", json={"nombre": nombre}, headers=h)
    assert a.status_code == 201, a.text
    b = client.post("/api/v1/certificaciones/proveedores", json={"nombre": nombre.lower()}, headers=h)
    assert a.json()["data"]["subcontractor_id"] == b.json()["data"]["subcontractor_id"]
    assert a.json()["data"]["nombre"] == nombre


# ── D-32: alerta de riesgo de proyecto ────────────────────────────────────────

def test_d32_alerta_lee_la_fuente_unica_y_no_se_duplica(db, monkeypatch):
    from app.models.alert import Alert, AlertType
    from app.models.project import Project, ProjectStatus
    from app.services import alert_service, riesgo_de_proyecto
    p = db.query(Project).filter(Project.status == ProjectStatus.active).first()
    if p is None:
        return
    nivel = {"v": "critical"}
    llamadas = []

    def vigente(_db, proyecto, **_k):
        llamadas.append(proyecto.id)
        return {"nivel": nivel["v"], "level": "high", "prevision": {"nivel": nivel["v"]}}

    monkeypatch.setattr(riesgo_de_proyecto, "vigente", vigente)
    motor = alert_service.AlertEngine(db)
    motor._check_project_risk()
    assert p.id in llamadas
    abiertas = db.query(Alert).filter(Alert.alert_type == AlertType.project_risk, Alert.project_id == p.id,
                                      Alert.is_resolved == False).all()  # noqa: E712
    assert len(abiertas) == 1 and abiertas[0].value == 4
    # Otra pasada: no se duplica.
    alert_service.AlertEngine(db)._check_project_risk()
    assert db.query(Alert).filter(Alert.alert_type == AlertType.project_risk, Alert.project_id == p.id,
                                  Alert.is_resolved == False).count() == 1  # noqa: E712
    # Baja a «medio» (por debajo del umbral por defecto, 3): se resuelve sola.
    nivel["v"] = "medium"
    alert_service.AlertEngine(db)._check_project_risk()
    db.refresh(abiertas[0])
    assert abiertas[0].is_resolved is True


def test_d32_el_umbral_es_de_la_empresa():
    from app.services.advanced_config_service import DEFAULT_ALERT_CONFIGS
    fila = next(d for d in DEFAULT_ALERT_CONFIGS if d[0] == "project_risk")
    assert fila[3] == 3 and fila[4] == "level"
