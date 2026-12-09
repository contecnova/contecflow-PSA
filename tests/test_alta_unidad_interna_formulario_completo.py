"""Alta de una unidad interna con el formulario completo, como en la captura del 08-12-2026 (500 «Internal Server
Error» al pulsar «Create unit»): empresa del grupo, responsable de negocio, showback, catálogo de servicios y
contacto principal nuevo, con los vacíos que manda el formulario (null) en el resto."""
from __future__ import annotations

from tests.conftest import auth


def _carga(org_id, owner_id, nombre="Planta Ficticia"):
    return {
        "name": nombre, "short_name": "", "tax_id": "", "phone": "", "email": "", "website": "", "address": "",
        "city": "", "country": "", "status": "active", "industry": "other", "notes": "",
        "kind": "interno", "internal_type": "departamento", "department_id": None, "area_id": None,
        "cost_center_id": None, "group_organization_id": org_id, "business_owner_id": owner_id,
        "finance_mode": "showback", "cost_method": "catalogo", "internal_rate_table_id": None,
        "transfer_markup_pct": None, "erp_account": None,
        "contact_name": "Persona Ficticia", "contact_role": "Plant Manager",
        "contact_email": "persona.ficticia@example.com", "contact_phone": "+34900000000",
    }


def test_alta_de_unidad_interna_con_el_formulario_completo(db, client, admin_token):
    yo = client.get("/api/v1/auth/me", headers=auth(admin_token)).json()
    yo = yo.get("data", yo)
    r = client.post("/api/v1/clients", json=_carga(yo["organization_id"], yo["id"]), headers=auth(admin_token))
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["kind"] == "interno" and d["contact_name"] == "Persona Ficticia" and d["primary_contact_id"]
    # Segunda unidad con el mismo contacto (el formulario avisa de que se reutiliza): tampoco falla.
    r = client.post("/api/v1/clients", json=_carga(yo["organization_id"], yo["id"], "Planta Ficticia 2"),
                    headers=auth(admin_token))
    assert r.status_code == 200, r.text
