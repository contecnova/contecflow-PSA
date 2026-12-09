"""SAP S/4HANA (API OData v2 publicadas en SAP Business Accelerator Hub).

Autenticación, según la instalación (`autenticacion`):

- `basica`: usuario y contraseña del usuario de comunicación (Communication Arrangement), lo
  habitual en S/4HANA Cloud;
- `oauth2`: credenciales de cliente (`client_credentials`) contra la `token_url` del sistema
  (SAP BTP / S/4HANA con OAuth 2.0), con el token guardado cifrado y renovado.

Lee (paginación `$top`/`$skip`, respuesta `d.results`):

- `cliente`: `API_BUSINESS_PARTNER/A_Customer` (número, nombre, NIF/IVA); se concilia con los
  clientes de contecflow por NIF o, si no, por nombre.
- `factura`: `API_BILLING_DOCUMENT_SRV/A_BillingDocument` desde `hoy - CONECTOR_DIAS_ATRAS`.
- `asiento`: `API_JOURNALENTRYITEMBASIC_SRV/A_JournalEntryItemBasic` (apuntes) en la misma ventana.
"""
from __future__ import annotations

from app.services.conectores_marketplace import oauth
from app.services.conectores_marketplace.base import (
    Campo, Contexto, ErrorDeConector, Registro, fecha, numero, texto,
)

CAMPOS = (
    Campo("base_url", tipo="url"),
    Campo("autenticacion", tipo="opcion", opciones=("basica", "oauth2"), defecto="basica"),
    Campo("usuario", obligatorio=False), Campo("contrasena", obligatorio=False, secreto=True),
    Campo("token_url", obligatorio=False, tipo="url"), Campo("client_id", obligatorio=False),
    Campo("client_secret", obligatorio=False, secreto=True), Campo("sap_client", obligatorio=False),
)
ENTIDADES = ("cliente", "factura", "asiento")

_RUTAS = {
    "cliente": ("/sap/opu/odata/sap/API_BUSINESS_PARTNER/A_Customer",
                "Customer,CustomerName,CustomerFullName,VATRegistration,TaxNumber1,DeletionIndicator", None),
    "factura": ("/sap/opu/odata/sap/API_BILLING_DOCUMENT_SRV/A_BillingDocument",
                "BillingDocument,BillingDocumentDate,TotalNetAmount,TransactionCurrency,SoldToParty,"
                "BillingDocumentIsCancelled,OverallBillingStatus", "BillingDocumentDate"),
    "asiento": ("/sap/opu/odata/sap/API_JOURNALENTRYITEMBASIC_SRV/A_JournalEntryItemBasic",
                "CompanyCode,FiscalYear,AccountingDocument,LedgerGLLineItem,PostingDate,GLAccount,"
                "AmountInCompanyCodeCurrency,CompanyCodeCurrency,DocumentItemText", "PostingDate"),
}


def _base(ctx: Contexto) -> str:
    return ctx.obligatorio("base_url").rstrip("/")


def _credencial(ctx: Contexto, forzar: bool = False) -> dict:
    """Los argumentos de autenticación de la petición."""
    if (ctx.opcional("autenticacion") or "basica") == "oauth2":
        cuerpo = {"grant_type": "client_credentials"}
        t = oauth.token(ctx, ctx.obligatorio("token_url"), cuerpo,
                        auth=(ctx.obligatorio("client_id"), ctx.obligatorio("client_secret")), forzar=forzar)
        return {"headers": {"Authorization": f"Bearer {t}", "Accept": "application/json"}}
    return {"auth": (ctx.obligatorio("usuario"), ctx.obligatorio("contrasena")),
            "headers": {"Accept": "application/json"}}


def _get(ctx: Contexto, url: str, params: dict) -> dict:
    if ctx.opcional("sap_client"):
        params = {**params, "sap-client": ctx.opcional("sap_client")}

    def llamar(cred):
        return ctx.http.get(url, params=params, **cred)
    return oauth.con_renovacion(ctx, lambda f: _credencial(ctx, f), llamar)


def _resultados(cuerpo) -> list:
    d = (cuerpo or {}).get("d") if isinstance(cuerpo, dict) else None
    if not isinstance(d, dict) or not isinstance(d.get("results"), list):
        raise ErrorDeConector("BAD_RESPONSE", "SAP no devolvió una lista OData")
    return d["results"]


def _paginas(ctx: Contexto, entidad: str):
    ruta, campos, campo_fecha = _RUTAS[entidad]
    params = {"$format": "json", "$select": campos, "$top": ctx.tam_pagina}
    if campo_fecha:
        params["$filter"] = f"{campo_fecha} ge datetime'{ctx.desde.isoformat()}T00:00:00'"
    for n in range(ctx.max_paginas):
        filas = _resultados(_get(ctx, f"{_base(ctx)}{ruta}", {**params, "$skip": n * ctx.tam_pagina}))
        yield from filas
        if len(filas) < ctx.tam_pagina:
            return
    ctx.avisar("TRUNCATED", entidad=entidad, paginas=ctx.max_paginas)


def probar(ctx: Contexto) -> dict:
    ruta = _RUTAS["cliente"][0]
    _resultados(_get(ctx, f"{_base(ctx)}{ruta}", {"$format": "json", "$top": 1, "$select": "Customer"}))
    return {"ok": True, "verificado": "credencial_y_uso", "autenticacion": ctx.opcional("autenticacion") or "basica"}


def leer(ctx: Contexto, entidad: str):
    for f in _paginas(ctx, entidad):
        if entidad == "cliente":
            yield Registro("cliente", str(f.get("Customer")), codigo=texto(f.get("Customer"), 120),
                           nombre=texto(f.get("CustomerFullName") or f.get("CustomerName")),
                           nif=texto(f.get("VATRegistration") or f.get("TaxNumber1"), 50),
                           estado="borrado" if f.get("DeletionIndicator") else "activo")
        elif entidad == "factura":
            yield Registro("factura", str(f.get("BillingDocument")), codigo=texto(f.get("BillingDocument"), 120),
                           nombre=texto(f.get("SoldToParty")), inicio=fecha(f.get("BillingDocumentDate")),
                           importe=numero(f.get("TotalNetAmount")), moneda=texto(f.get("TransactionCurrency"), 3),
                           estado="anulada" if f.get("BillingDocumentIsCancelled") else texto(f.get("OverallBillingStatus"), 80),
                           datos={"cliente_externo": f.get("SoldToParty")})
        elif entidad == "asiento":
            clave = "/".join(str(f.get(k) or "") for k in ("CompanyCode", "FiscalYear", "AccountingDocument",
                                                             "LedgerGLLineItem"))
            yield Registro("asiento", clave, codigo=texto(f.get("AccountingDocument"), 120),
                           nombre=texto(f.get("DocumentItemText")), inicio=fecha(f.get("PostingDate")),
                           importe=numero(f.get("AmountInCompanyCodeCurrency")),
                           moneda=texto(f.get("CompanyCodeCurrency"), 3),
                           datos={"sociedad": f.get("CompanyCode"), "ejercicio": f.get("FiscalYear"),
                                  "cuenta": f.get("GLAccount")})
