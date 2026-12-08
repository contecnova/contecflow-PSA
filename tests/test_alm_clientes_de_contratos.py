"""PENDIENTE 26 (06-12-2026): clientes de un contrato de ALM.

Antes se buscaban en `client_contract_links` (contratos del pipeline) y la lista salía siempre vacía. Ahora son los
clientes enlazados a las licencias del contrato y el cliente de su proyecto; un enlace desvinculado no cuenta.
"""


def test_los_clientes_salen_de_sus_licencias_y_de_su_proyecto(db):
    from app.models.alm import ALMContract, ALMContractType, ALMLicense, LicenseType
    from app.models.clients import Client, ClientLicenseLink
    from app.models.project import Project, ProjectType
    from app.models.user import User
    from app.services.alm_service import clientes_de_contratos, clientes_de_licencias

    org = db.query(User).filter(User.username == "admin").first().organization_id
    a = Client(organization_id=org, name="Alfa ALM 26")
    b = Client(organization_id=org, name="Beta ALM 26")
    c = Client(organization_id=org, name="Gamma ALM 26")
    db.add_all([a, b, c])
    db.flush()
    proyecto = Project(organization_id=org, code="PRJ-ALM-26", name="Proyecto ALM 26",
                       project_type=ProjectType.consulting, client_id=b.id)
    db.add(proyecto)
    db.flush()
    contrato = ALMContract(organization_id=org, title="Contrato ALM 26", type=list(ALMContractType)[0],
                           project_id=proyecto.id)
    db.add(contrato)
    db.flush()
    lic = ALMLicense(organization_id=org, name="Licencia ALM 26", type=list(LicenseType)[0], contract_id=contrato.id)
    db.add(lic)
    db.flush()
    db.add_all([ClientLicenseLink(organization_id=org, client_id=a.id, license_id=lic.id),
                ClientLicenseLink(organization_id=org, client_id=b.id, license_id=lic.id),
                ClientLicenseLink(organization_id=org, client_id=c.id, license_id=lic.id, is_active=False)])
    db.commit()

    nombres = [x["name"] for x in clientes_de_contratos([contrato.id], db)[contrato.id]]
    assert nombres == ["Alfa ALM 26", "Beta ALM 26"], "sin repetidos, ordenados y sin el desvinculado"
    assert [x["name"] for x in clientes_de_licencias([lic.id], db)[lic.id]] == ["Alfa ALM 26", "Beta ALM 26"]
