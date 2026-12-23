"""Integration Marketplace service.

Manages the connector catalog and per-organisation integration instances.

Auditoria 2026-08 (hallazgo 22). Este modulo era la puerta de
`/api/v1/integrations/*`, y **habia una segunda puerta al mismo sitio** en
`endpoints/service_desk/connectors_marketplace.py` (`/sd/connectors/*`), con sus
propias consultas escritas a mano. Cada una era mejor en algo distinto y ninguna
lo era en todo:

* la de integraciones **valida** `sync_direction` y `sync_frequency` contra una
  lista blanca y **cifra** la configuracion; la del Service Desk no hacia
  ninguna de las dos cosas;
* la del Service Desk lista lo instalado con un `JOIN`; la de integraciones
  hacia **una consulta por instancia** para traer su conector;
* la del Service Desk **no sembraba** el catalogo, asi que en un despliegue
  nuevo devolvia una lista vacia mientras la otra devolvia los conectores.

Y el defecto con consecuencia: una instancia creada por la puerta del Service
Desk se quedaba **sin configuracion**, porque ese endpoint no la recibia. Quien
la consume la lee asi —comprobado en `endpoints/salesforce_sync.py`—:

    config = config_de_instancia(db, inst)   # D-16: almacén común de credenciales

...y sin `instance_url` ni `access_token` responde **503 «credentials
incomplete»**. No hay endpoint para rellenarla despues, asi que la integracion
quedaba instalada y muerta para siempre.

Ahora las dos puertas comparten la validacion, el sembrado, la visibilidad del
conector y el cifrado. Las dos conservan la forma de su respuesta: son API
publicada y no habia razon para cambiarla de paso.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.marketplace import IntegrationConnector
from app.models.marketplace import IntegrationInstance
from app.core.codigos_de_error import error
from app.services.catalogos_de_fabrica import sembrar_globales_si_faltan
from app.services.conectores_marketplace.proveedores import SLUGS
from app.services.integration_credentials_service import (
    CONEXION_MARKETPLACE,
    guardar_secreto_de_conexion,
    secreto_de_conexion,
)
from app.services.textos_de_salida import TEXTOS, texto_para

logger = logging.getLogger(__name__)

#: Sentidos de sincronizacion admitidos. Estaban como literal local dentro de
#: `install_integration_connector`, y la otra puerta no los comprobaba.
SENTIDOS_DE_SINCRONIZACION = {"inbound", "outbound", "bidirectional"}

#: Frecuencias admitidas, igual que arriba.
FRECUENCIAS_DE_SINCRONIZACION = {"realtime", "hourly", "daily", "manual"}

#: Sentidos que el código de cada conector hace de verdad, cuando no son todos. Salesforce hace los
#: tres (salesforce_service.SENTIDOS_IMPLEMENTADOS); los 7 de `conectores_marketplace` solo traen
#: datos (entrada): lo que leen de RR. HH., ERP, DevOps o Google es la fuente de verdad.
def sentidos_del_conector(slug: Optional[str]) -> tuple:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.salesforce_service import SENTIDOS_IMPLEMENTADOS
    if slug == "salesforce":
        return SENTIDOS_IMPLEMENTADOS
    if slug in SLUGS:
        return ("inbound",)
    return tuple(sorted(SENTIDOS_DE_SINCRONIZACION))


def sentido_para(slug: Optional[str], pedido: Optional[str]) -> str:
    """El sentido pedido, o el del conector si no se pide; 422 si ese conector no lo hace."""
    posibles = sentidos_del_conector(slug)
    sentido = pedido or ("bidirectional" if "bidirectional" in posibles else posibles[0])
    if sentido not in posibles:
        raise error(422, "campo_no_valido_opciones", detail=f"Invalid sync_direction for {slug}. Allowed: "
            f"{list(posibles)}", campo="sync_direction", opciones=list(posibles))
    return sentido


#: El orden con el que el Service Desk destaca los conectores de su dominio.
#: Estaba en duro en el cuerpo del endpoint.
CONECTORES_DESTACADOS = [
    "jira", "slack", "teams", "pagerduty",
]

#: PENDIENTE 133 (22-12-2026): conectores del catálogo de serie que nunca tuvieron código en el marketplace
#: (medido: ninguna línea lee una instalación suya; solo `salesforce` y los 7 de `conectores_marketplace`).
#: Salen de `CONNECTOR_CATALOG` y, en las bases ya sembradas, `_conectores_visibles` esconde sus filas
#: globales: no se listan ni se pueden instalar (404). Las filas no se borran (ni las instalaciones que
#: hubiera, que nunca hicieron nada). Sus datos para analítica siguen en los conectores ETL de BI
#: (`app/integrations/bi_etl_connectors.py`), que dicen ellos mismos si les falta algo.
CONECTORES_SIN_CODIGO = frozenset({"hubspot", "zendesk", "servicenow"})

#: 19-11-2026: base de los logos configurable (CONNECTOR_LOGO_BASE_URL): una
#: instalación sin salida a internet o con su propio CDN los sirve desde su host.
_LOGOS = settings.CONNECTOR_LOGO_BASE_URL.rstrip("/")

#: 09-12-2026 (PENDIENTE 42): el catálogo solo trae conectores con código detrás. La primera parte
#: retiró los 7 que no lo tenían (migración 277); la segunda los programó de verdad
#: (`app/services/conectores_marketplace/`, con test de cada uno) y la migración 279 los reactiva en
#: las bases ya sembradas. `is_certified` solo con código y test.
CONNECTOR_CATALOG = [
    {"name": "Salesforce CRM", "slug": "salesforce", "category": "crm",
     "description": "Opportunity sync: inbound, outbound or bidirectional with conflict rules.",
     "auth_scheme": "oauth2", "is_certified": True,
     "logo_url": f"{_LOGOS}/salesforce.svg"},
    {"name": "SAP S/4HANA", "slug": "sap_s4", "category": "erp",
     "description": "Imports customers, billing documents and journal entries (OData).",
     "auth_scheme": "api_key", "is_certified": True,
     "logo_url": f"{_LOGOS}/sap.svg"},
    {"name": "Oracle NetSuite", "slug": "netsuite", "category": "erp",
     "description": "Imports customers, invoices and journal entries (SuiteQL).",
     "auth_scheme": "oauth2", "is_certified": True,
     "logo_url": f"{_LOGOS}/netsuite.svg"},
    {"name": "Workday HCM", "slug": "workday", "category": "hris",
     "description": "Imports workers and time off.",
     "auth_scheme": "oauth2", "is_certified": True,
     "logo_url": f"{_LOGOS}/workday.svg"},
    {"name": "BambooHR", "slug": "bamboohr", "category": "hris",
     "description": "Imports employees and approved time off.",
     "auth_scheme": "api_key", "is_certified": True,
     "logo_url": f"{_LOGOS}/bamboohr.svg"},
    {"name": "Greenhouse ATS", "slug": "greenhouse", "category": "hris",
     "description": "Imports open jobs and candidates for resource planning.",
     "auth_scheme": "api_key", "is_certified": True,
     "logo_url": f"{_LOGOS}/greenhouse.svg"},
    {"name": "Azure DevOps", "slug": "azure_devops", "category": "devops",
     "description": "Imports work items and Git repositories.",
     "auth_scheme": "api_key", "is_certified": True,
     "logo_url": f"{_LOGOS}/azuredevops.svg"},
    {"name": "Google Workspace", "slug": "google_workspace", "category": "comms",
     "description": "Imports users, calendar events and Drive file metadata.",
     "auth_scheme": "oauth2", "is_certified": True,
     "logo_url": f"{_LOGOS}/google.svg"},
    {"name": "Jira Software", "slug": "jira", "category": "devops",
     "description": "Bidirectional issue sync, sprint import and webhook events.",
     "auth_scheme": "api_key", "is_certified": True,
     "logo_url": f"{_LOGOS}/jira.svg"},
    {"name": "GitHub", "slug": "github", "category": "devops",
     "description": "PR status, commit activity and deployment events.",
     "auth_scheme": "oauth2", "is_certified": True,
     "logo_url": f"{_LOGOS}/github.svg"},
    {"name": "GitLab", "slug": "gitlab", "category": "devops",
     "description": "CI/CD pipelines, merge requests and issue tracking.",
     "auth_scheme": "oauth2", "is_certified": False,
     "logo_url": f"{_LOGOS}/gitlab.svg"},
    {"name": "Slack", "slug": "slack", "category": "comms",
     "description": "Task creation, time logging and rich Block Kit notifications.",
     "auth_scheme": "oauth2", "is_certified": True,
     "logo_url": f"{_LOGOS}/slack.svg"},
    {"name": "Microsoft Teams", "slug": "teams", "category": "comms",
     "description": "Adaptive card notifications and bot commands.",
     "auth_scheme": "oauth2", "is_certified": True,
     "logo_url": f"{_LOGOS}/teams.svg"},
    {"name": "Xero", "slug": "xero", "category": "finance",
     "description": "Invoice sync, expense reimbursements and payment status.",
     "auth_scheme": "oauth2", "is_certified": True,
     "logo_url": f"{_LOGOS}/xero.svg"},
    {"name": "QuickBooks Online", "slug": "quickbooks", "category": "finance",
     "description": "Sync invoices, payments and project-level P&L.",
     "auth_scheme": "oauth2", "is_certified": True,
     "logo_url": f"{_LOGOS}/quickbooks.svg"},
    {"name": "DocuSign", "slug": "docusign", "category": "legal",
     "description": "Trigger e-signature workflows for contracts and SOWs.",
     "auth_scheme": "oauth2", "is_certified": True,
     "logo_url": f"{_LOGOS}/docusign.svg"},
    {"name": "Stripe", "slug": "stripe", "category": "finance",
     "description": "Payment links, milestone billing and subscription management.",
     "auth_scheme": "api_key", "is_certified": True,
     "logo_url": f"{_LOGOS}/stripe.svg"},
    {"name": "AWS S3", "slug": "aws_s3", "category": "storage",
     "description": "Store project documents and backups in S3 buckets.",
     "auth_scheme": "api_key", "is_certified": True,
     "logo_url": f"{_LOGOS}/awss3.svg"},
    {"name": "Okta", "slug": "okta", "category": "iam",
     "description": "SSO, SCIM user provisioning and group sync.",
     "auth_scheme": "api_key", "is_certified": True,
     "logo_url": f"{_LOGOS}/okta.svg"},
]


def _descripcion(db: Session, conector, *, user_id: Optional[str] = None,
                 org_id: Optional[str] = None) -> Optional[str]:
    """Descripción del conector en el idioma de quien mira.

    La del catálogo de serie se sembró en inglés (`description` en BD): sale por
    clave (`marketplace.desc.<slug>`) mientras siga siendo la sembrada; si la
    empresa la cambió, o el conector es propio, sale como se guardó.
    """
    clave = f"marketplace.desc.{conector.slug}"
    sembrada = next((i["description"] for i in CONNECTOR_CATALOG if i["slug"] == conector.slug), None)
    if clave in TEXTOS and conector.description == sembrada:
        return texto_para(db, clave, user_id=user_id, org_id=org_id)
    return conector.description


def config_de_instancia(db: Session, inst) -> dict:
    """La configuración de una instancia instalada (con sus secretos), del almacén común de
    credenciales (D-16 resto, migración 253: antes `integration_instances.encrypted_config`)."""
    texto = secreto_de_conexion(db, CONEXION_MARKETPLACE, inst.id, "config") if inst is not None else None
    try:
        datos = json.loads(texto or "{}")
    except (TypeError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def _seed_connectors(db: Session) -> None:
    # 30-11-2026 (multitenant.md §7.5): el catálogo de serie es global, nunca de la empresa que abre.
    sembrar_globales_si_faltan(db, IntegrationConnector, (dict(item) for item in CONNECTOR_CATALOG))


def validar_parametros_de_sincronizacion(
    sync_direction: str, sync_frequency: str
) -> None:
    """422 si el sentido o la frecuencia no estan en la lista blanca.

    La puerta del Service Desk no comprobaba ninguno de los dos, asi que
    aceptaba cualquier cadena y la guardaba. Quien despues lee
    `sync_frequency` para decidir cada cuanto sincronizar no sabe que hacer con
    un valor inventado.
    """
    if sync_direction not in SENTIDOS_DE_SINCRONIZACION:
        raise error(422, "campo_no_valido_opciones", detail="Invalid sync_direction. Allowed: "
            f"{sorted(SENTIDOS_DE_SINCRONIZACION)}", campo="sync_direction", opciones=sorted(SENTIDOS_DE_SINCRONIZACION))
    if sync_frequency not in FRECUENCIAS_DE_SINCRONIZACION:
        raise error(422, "campo_no_valido_opciones", detail="Invalid sync_frequency. Allowed: "
            f"{sorted(FRECUENCIAS_DE_SINCRONIZACION)}", campo="sync_frequency", opciones=sorted(FRECUENCIAS_DE_SINCRONIZACION))


def _conectores_visibles(db: Session, organization_id: Optional[str]):
    """Los conectores activos que puede ver una organizacion.

    El catalogo que trae el producto se guarda con `organization_id = NULL`
    —`IntegrationConnector` declara `_tenant_filter_include_global`—, asi que la
    visibilidad es «los globales, mas los propios». Las dos puertas leian el
    catalogo **sin filtro alguno**: hoy no hay conectores privados y por tanto
    no habia fuga, pero el modelo permite crearlos y entonces la habria.
    """
    q = db.query(IntegrationConnector).filter(
        IntegrationConnector.is_active == True,
        # PENDIENTE 133: los de serie sin código no se ofrecen (los propios de una empresa, sí).
        ~(IntegrationConnector.organization_id.is_(None) & IntegrationConnector.slug.in_(CONECTORES_SIN_CODIGO)),
    )
    if organization_id:
        return q.filter(
            (IntegrationConnector.organization_id == organization_id)
            | (IntegrationConnector.organization_id.is_(None))
        )
    return q.filter(IntegrationConnector.organization_id.is_(None))


def _instancias_con_conector(db: Session, organization_id: str):
    """Las instalaciones de una organizacion junto a su conector, en una consulta."""
    return (
        db.query(IntegrationInstance, IntegrationConnector)
        .join(
            IntegrationConnector,
            IntegrationConnector.id == IntegrationInstance.connector_id,
        )
        .filter(
            IntegrationInstance.organization_id == organization_id,
            IntegrationInstance.is_enabled == True,
        )
        .all()
    )


def crear_instancia(
    db: Session,
    *,
    connector: IntegrationConnector,
    organization_id: str,
    name: str,
    config: Optional[dict],
    sync_direction: str,
    sync_frequency: str,
    user_id: str,
) -> IntegrationInstance:
    """Guarda una instalacion con su configuracion CIFRADA.

    El cifrado es lo que la puerta del Service Desk no hacia — porque no
    recibia configuracion en absoluto. 23-11-2026 (03, «si falla el cifrado,
    guarda en claro»): ya no hay respaldo en claro; si no se puede cifrar, la
    instalación falla y no se guarda ningún secreto.
    """
    config_json = json.dumps(config or {})

    instancia = IntegrationInstance(
        organization_id=organization_id,
        connector_id=connector.id,
        name=name,
        sync_direction=sync_direction,
        sync_frequency=sync_frequency,
        is_enabled=True,
        created_by=user_id,
    )
    db.add(instancia)
    db.flush()
    # D-16 resto (migración 253): la configuración (con sus secretos) va cifrada al almacén común de
    # credenciales (`conexion.marketplace`, `conexion_id` = id de la instancia), con auditoría.
    guardar_secreto_de_conexion(db, proveedor=CONEXION_MARKETPLACE, conexion_id=instancia.id, clave="config",
                                valor=config_json, organization_id=instancia.organization_id, actor_id=user_id)
    db.commit()
    db.refresh(instancia)
    return instancia


# ── La puerta del Service Desk ──────────────────────────────────────────────

def catalogo_para_service_desk(
    db: Session,
    user,
    *,
    category: Optional[str] = None,
    certified_only: bool = False,
) -> list[dict]:
    """El catalogo con los conectores de soporte primero.

    Ahora **siembra** el catalogo, como la otra puerta: sin eso, en un
    despliegue nuevo este endpoint devolvia una lista vacia.
    """
    _seed_connectors(db)

    org_id = getattr(user, "organization_id", None)
    q = _conectores_visibles(db, org_id)
    if category:
        q = q.filter(IntegrationConnector.category == category)
    if certified_only:
        q = q.filter(IntegrationConnector.is_certified == True)

    filas = q.all()
    filas.sort(key=lambda c: (
        CONECTORES_DESTACADOS.index(c.slug)
        if c.slug in CONECTORES_DESTACADOS else len(CONECTORES_DESTACADOS) + 1,
        (c.name or "").lower(),
    ))
    return [
        {
            "id": c.id,
            "name": c.name,
            "slug": c.slug,
            "category": c.category,
            "description": _descripcion(db, c, user_id=getattr(user, "id", None), org_id=org_id),
            "docs_url": c.docs_url,
            "auth_scheme": c.auth_scheme,
            "is_certified": c.is_certified,
        }
        for c in filas
    ]


def instalados_para_service_desk(db: Session, user) -> list[dict]:
    """Lo instalado por la organizacion del sujeto, con su conector."""
    org_id = getattr(user, "organization_id", None)
    if not org_id:
        return []
    return [
        {
            "id": inst.id,
            "name": inst.name,
            "connector": {
                "id": conn.id,
                "name": conn.name,
                "slug": conn.slug,
                "category": conn.category,
            },
            "sync_direction": inst.sync_direction,
            "sync_frequency": inst.sync_frequency,
            "is_enabled": inst.is_enabled,
            "last_sync_at": inst.last_sync_at,
            "last_sync_status": inst.last_sync_status,
        }
        for inst, conn in _instancias_con_conector(db, org_id)
    ]


def instalar_por_id(db: Session, user, datos: dict) -> IntegrationInstance:
    """Instala un conector buscandolo por su id, con las mismas comprobaciones.

    La otra puerta lo busca por `slug`; esta por `id`, que es lo que ya recibia
    su endpoint. Lo demas —lista blanca, visibilidad y cifrado— es identico.
    """
    org_id = getattr(user, "organization_id", None)
    if not org_id:
        raise error(400, "sin_empresa", detail="organization_id no disponible")

    sentido = datos.get("sync_direction")
    frecuencia = datos.get("sync_frequency") or "hourly"
    validar_parametros_de_sincronizacion(sentido or "inbound", frecuencia)

    _seed_connectors(db)
    connector = (
        _conectores_visibles(db, org_id)
        .filter(IntegrationConnector.id == datos["connector_id"])
        .first()
    )
    if not connector:
        raise error(404, "no_encontrado", detail="Connector not found", que="conector")
    sentido = sentido_para(connector.slug, sentido)

    return crear_instancia(
        db,
        connector=connector,
        organization_id=org_id,
        name=datos["name"],
        config=datos.get("config"),
        sync_direction=sentido,
        sync_frequency=frecuencia,
        user_id=getattr(user, "id", None),
    )


def list_marketplace_connectors(
    category: Optional[str],
    certified_only: bool,
    organization_id: Optional[str],
    db: Session,
) -> list:
    _seed_connectors(db)

    q = _conectores_visibles(db, organization_id)
    if category:
        q = q.filter(IntegrationConnector.category == category.lower())
    if certified_only:
        q = q.filter(IntegrationConnector.is_certified == True)
    connectors = q.order_by(IntegrationConnector.name).all()

    installed_slugs: set = set()
    if organization_id:
        instances = db.query(IntegrationInstance).filter(
            IntegrationInstance.organization_id == organization_id,
            IntegrationInstance.is_enabled == True,
        ).all()
        # N+1 eliminado (auditoría 2026-08 §7): una consulta por instancia instalada.
        connector_ids = [inst.connector_id for inst in instances if inst.connector_id]
        if connector_ids:
            installed_slugs.update(
                slug for (slug,) in db.query(IntegrationConnector.slug).filter(
                    IntegrationConnector.id.in_(connector_ids)
                ).all()
            )

    return [
        {
            "id": c.id, "name": c.name, "slug": c.slug, "category": c.category,
            "description": _descripcion(db, c, org_id=organization_id),
            "logo_url": c.logo_url, "docs_url": c.docs_url,
            "auth_scheme": c.auth_scheme, "is_certified": c.is_certified,
            "is_installed": c.slug in installed_slugs,
            # PENDIENTE 42: lo que pide su pantalla de configuración, lo que trae y en qué sentidos.
            **_capacidades(c.slug),
        }
        for c in connectors
    ]


def _capacidades(slug: str) -> dict:
    # import tardío: ciclo con app.services.conectores_marketplace.sincronizacion
    from app.services.conectores_marketplace import sincronizacion as sinc
    return {"con_codigo": sinc.tiene_codigo(slug), "campos": sinc.campos(slug), "entidades": sinc.entidades(slug),
            "sentidos": list(sentidos_del_conector(slug))}


def install_integration_connector(
    connector_slug: str, name: str, config: dict,
    sync_direction: Optional[str], sync_frequency: str,
    organization_id: Optional[str], user_id: str, db: Session,
) -> dict:
    validar_parametros_de_sincronizacion(sync_direction or "inbound", sync_frequency)

    _seed_connectors(db)

    connector = (
        _conectores_visibles(db, organization_id)
        .filter(IntegrationConnector.slug == connector_slug)
        # M-MOD2 (migracion 200): el de la empresa antes que el del catalogo global.
        .order_by(IntegrationConnector.organization_id.is_(None))
        .first()
    )
    if not connector:
        raise error(404, "no_encontrado", detail=f"Connector '{connector_slug}' not found in marketplace", que="conector")
    if not organization_id:
        raise error(400, "sin_empresa", detail="User has no associated organization")
    sync_direction = sentido_para(connector.slug, sync_direction)

    instance = crear_instancia(
        db,
        connector=connector,
        organization_id=organization_id,
        name=name,
        config=config,
        sync_direction=sync_direction,
        sync_frequency=sync_frequency,
        user_id=user_id,
    )
    return {
        "id": instance.id, "name": instance.name,
        "connector": connector_slug,
        "sync_direction": instance.sync_direction,
        "sync_frequency": instance.sync_frequency,
        "is_enabled": instance.is_enabled,
        "created": True,
    }


def list_integration_instances(organization_id: Optional[str], db: Session) -> list:
    if not organization_id:
        return []
    # Auditoria 2026-08: esto hacia UNA CONSULTA POR INSTANCIA para traer su
    # conector, mientras la puerta del Service Desk resolvia lo mismo con un
    # `JOIN`. Se usa el `JOIN`, que es la version buena de las dos.
    filas = _instancias_con_conector(db, organization_id)
    result = []
    for inst, conn in filas:
        result.append({
            "id": inst.id, "name": inst.name,
            "connector_slug": conn.slug if conn else None,
            "connector_name": conn.name if conn else None,
            "connector_category": conn.category if conn else None,
            "sync_direction": inst.sync_direction,
            "sync_frequency": inst.sync_frequency,
            "is_enabled": inst.is_enabled,
            "last_sync_at": str(inst.last_sync_at) if inst.last_sync_at else None,
            "last_sync_status": inst.last_sync_status,
            "last_sync_records": inst.last_sync_records,
            "last_error": inst.last_error,
        })
    return result


def uninstall_integration_connector(
    instance_id: str, organization_id: Optional[str], db: Session, user=None,
) -> None:
    inst = db.query(IntegrationInstance).filter(
        IntegrationInstance.id == instance_id,
        IntegrationInstance.organization_id == organization_id,
        IntegrationInstance.is_enabled == True,
    ).first()
    if not inst:
        raise error(404, "no_encontrado", detail="Integration instance not found", que="integracion")
    inst.is_enabled = False
    # PENDIENTE 42: fuera lo traído por la instalación (salvo bloqueo legal) y sus credenciales.
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    # import tardío: ciclo con app.services.conectores_marketplace.sincronizacion
    from app.services.conectores_marketplace.sincronizacion import al_desinstalar
    borrados = al_desinstalar(db, inst, getattr(user, "id", None))
    audit_log(db, user, "DELETE", "integration_instance", inst.id, inst.name,
              new_values={"registros_borrados": borrados}, organization_id=inst.organization_id)
    db.commit()
