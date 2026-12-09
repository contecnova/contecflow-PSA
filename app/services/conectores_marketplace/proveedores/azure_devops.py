"""Azure DevOps Services (REST, `https://learn.microsoft.com/rest/api/azure/devops`).

Autenticación: token de acceso personal (PAT) por HTTP Basic con usuario vacío, contra
`{CONECTOR_AZURE_DEVOPS_API_BASE}/{organizacion}` y `api-version=CONECTOR_AZURE_DEVOPS_API_VERSION`.
Lee, como Jira y GitHub en contecflow:

- `work_item`: consulta WIQL (`POST /{proyecto}/_apis/wit/wiql`; por defecto los cambiados en los
  últimos `CONECTOR_DIAS_ATRAS` días, o la `wiql` de la instalación) y sus campos por lotes de 200
  (`POST /{proyecto}/_apis/wit/workitemsbatch`). El correo es el de la persona asignada (para casarla
  con su usuario de contecflow).
- `repositorio`: `GET /{proyecto}/_apis/git/repositories`.
"""
from __future__ import annotations

from urllib.parse import quote

from app.core.config import settings
from app.services.conectores_marketplace.base import Campo, Contexto, ErrorDeConector, Registro, fecha, texto

CAMPOS = (Campo("organizacion"), Campo("proyecto"), Campo("pat", secreto=True), Campo("wiql", obligatorio=False))
ENTIDADES = ("work_item", "repositorio")
_LOTE = 200
_CAMPOS_WI = ["System.Id", "System.Title", "System.State", "System.WorkItemType", "System.AssignedTo",
              "System.ChangedDate", "System.CreatedDate", "Microsoft.VSTS.Scheduling.DueDate"]


def _base(ctx: Contexto) -> str:
    return f"{settings.CONECTOR_AZURE_DEVOPS_API_BASE.rstrip('/')}/{quote(ctx.obligatorio('organizacion'), safe='')}"


def _proyecto(ctx: Contexto) -> str:
    return quote(ctx.obligatorio("proyecto"), safe="")


def _kw(ctx: Contexto, **extra) -> dict:
    return {"auth": ("", ctx.obligatorio("pat")),
            "params": {"api-version": settings.CONECTOR_AZURE_DEVOPS_API_VERSION, **extra}}


def probar(ctx: Contexto) -> dict:
    p = ctx.http.get(f"{_base(ctx)}/_apis/projects/{_proyecto(ctx)}", **_kw(ctx))
    if not isinstance(p, dict) or not p.get("name"):
        raise ErrorDeConector("BAD_RESPONSE", "Azure DevOps no devolvió el proyecto")
    return {"ok": True, "verificado": "credencial_y_uso", "proyecto": p.get("name")}


def _ids(ctx: Contexto) -> list:
    # WIQL que se manda a Azure DevOps (no SQL local), con un entero propio.
    dias = int(ctx.dias_atras)
    consulta = ctx.opcional("wiql") or (
        "SELECT [System.Id] FROM WorkItems WHERE [System.TeamProject] = @project "  # noqa: S608
        f"AND [System.ChangedDate] >= @Today - {dias} ORDER BY [System.ChangedDate] DESC")
    tope = ctx.tam_pagina * ctx.max_paginas
    r = ctx.http.json("POST", f"{_base(ctx)}/{_proyecto(ctx)}/_apis/wit/wiql", json={"query": consulta},
                      **_kw(ctx, **{"$top": tope}))
    ids = [w.get("id") for w in (r or {}).get("workItems") or [] if w.get("id") is not None]
    if len(ids) >= tope:
        ctx.avisar("TRUNCATED", entidad="work_item", tope=tope)
    return ids


def leer(ctx: Contexto, entidad: str):
    if entidad == "work_item":
        ids = _ids(ctx)
        for i in range(0, len(ids), _LOTE):
            r = ctx.http.json("POST", f"{_base(ctx)}/{_proyecto(ctx)}/_apis/wit/workitemsbatch",
                              json={"ids": ids[i:i + _LOTE], "fields": _CAMPOS_WI}, **_kw(ctx))
            for w in (r or {}).get("value") or []:
                f = w.get("fields") or {}
                asignado = f.get("System.AssignedTo") or {}
                yield Registro("work_item", str(w.get("id")), codigo=f"#{w.get('id')}",
                               nombre=texto(f.get("System.Title")), estado=texto(f.get("System.State"), 80),
                               correo=texto(asignado.get("uniqueName") if isinstance(asignado, dict) else None, 320),
                               inicio=fecha(f.get("System.CreatedDate")),
                               fin=fecha(f.get("Microsoft.VSTS.Scheduling.DueDate")),
                               datos={"tipo": f.get("System.WorkItemType"),
                                      "cambiado": f.get("System.ChangedDate")})
    elif entidad == "repositorio":
        r = ctx.http.get(f"{_base(ctx)}/{_proyecto(ctx)}/_apis/git/repositories", **_kw(ctx))
        for repo in (r or {}).get("value") or []:
            rama = str(repo.get("defaultBranch") or "").removeprefix("refs/heads/")
            yield Registro("repositorio", str(repo.get("id")), nombre=texto(repo.get("name")), estado=texto(rama, 80),
                           datos={"url": repo.get("webUrl")})
