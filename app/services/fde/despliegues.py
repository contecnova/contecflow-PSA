"""Ficha de despliegue por cliente (PENDIENTE 75, docs/FDE.md §1.2).

- Un despliegue por cliente y entorno (`dev|pre|pro|otro`), con alojamiento, región, versión, URL pública, estado,
  FDE responsable, configuración NO secreta, referencia de credenciales en el gestor de accesos privilegiados (nunca
  el secreto: `credenciales_ref` se rechaza si parece un secreto), repositorio de Git, integraciones del hub
  (`integration_instances`: se enlazan, no se duplican) y runbook (markdown o un artículo de la base de conocimiento).
  El documento de arquitectura es un documento del gestor enlazado a la ficha (`__ficha__ = fde_despliegue`).
- **Historial**: si el despliegue tiene repositorio, sale de `git_deployments` (mismo `repo_full_name` y entorno);
  si no, de la cadena de auditoría (acción `DEPLOY` con la versión anterior y la nueva). No hay tabla de historial.
"""
from __future__ import annotations

import json
import re
from typing import Optional

from app.core.codigos_de_error import error
from app.models.fde import ALOJAMIENTOS, ENTORNOS, ESTADOS_DE_DESPLIEGUE
from app.services.audit import audit_log
from app.services.fde import comun

#: Una referencia es un identificador (ruta del gestor, «pam://cofre/entrada»…): sin espacios ni «=». Lo que lleve
#: palabras de secreto con valor, o sea largo y sin separadores (una clave pegada), se rechaza.
_REFERENCIA = re.compile(r"^[A-Za-z0-9_.:/@#+-]{1,200}$")
_PARECE_SECRETO = re.compile(r"(password|passwd|pwd|secret|token|apikey|api_key|private)[^/]*[:=]", re.I)
_CLAVE_PEGADA = re.compile(r"^[A-Za-z0-9+/_-]{32,}={0,2}$")
_SECRETO_EN_CONFIG = re.compile(r"password|passwd|secret|token|api_?key|private|credential|credencial", re.I)

_CAMPOS = ("nombre", "entorno", "alojamiento", "region", "version", "url", "estado", "responsable_user_id",
           "configuracion", "credenciales_ref", "repositorio", "entorno_git", "integraciones", "runbook",
           "runbook_kb_id")


def _validar_referencia(ref: Optional[str]) -> Optional[str]:
    ref = (ref or "").strip()
    if not ref:
        return None
    if not _REFERENCIA.fullmatch(ref) or _PARECE_SECRETO.search(ref) or _CLAVE_PEGADA.fullmatch(ref):
        raise error(422, "fde_credencial_con_secreto")
    return ref


def _validar_configuracion(valor) -> Optional[dict]:
    if valor in (None, "", {}):
        return None
    if not isinstance(valor, dict):
        raise error(422, "fde_valor_no_permitido", campo="configuracion", valor=type(valor).__name__, validos="{}")
    texto = json.dumps(valor)
    if len(texto) > 20000:
        raise error(422, "fde_valor_no_permitido", campo="configuracion", valor=str(len(texto)), validos="≤ 20000")

    def _claves(d):
        for k, v in d.items():
            yield str(k)
            if isinstance(v, dict):
                yield from _claves(v)
    if any(_SECRETO_EN_CONFIG.search(k) for k in _claves(valor)):
        raise error(422, "fde_credencial_con_secreto")
    return valor


def _integraciones(db, org: str, ids) -> list[str]:
    from app.models.marketplace import IntegrationInstance as I
    ids = [i for i in (ids or []) if isinstance(i, str)]
    if not ids:
        return []
    validas = {i for (i,) in db.query(I.id).filter(I.organization_id == org, I.id.in_(ids)).all()}
    if len(validas) != len(set(ids)):
        raise error(404, "no_encontrado", que="integracion")
    return list(dict.fromkeys(ids))


def _ver(db, org: str, d, nombres: dict, completo: bool = False) -> dict:
    datos = {
        "id": d.id, "codigo": d.codigo, "nombre": d.nombre, "client_id": d.client_id, "entorno": d.entorno,
        "alojamiento": d.alojamiento, "region": d.region, "version": d.version, "url": d.url, "estado": d.estado,
        "responsable_user_id": d.responsable_user_id, "responsable": nombres.get(d.responsable_user_id),
        "repositorio": d.repositorio, "tiene_credenciales": bool(d.credenciales_ref),
        "actualizado": comun.iso(d.updated_at or d.created_at),
    }
    if completo:
        from app.models.marketplace import IntegrationInstance as I
        integ = []
        if d.integraciones:
            integ = [{"id": i.id, "nombre": i.name, "activa": bool(i.is_enabled),
                      "ultima_sincronizacion": comun.iso(i.last_sync_at), "estado": i.last_sync_status}
                     for i in db.query(I).filter(I.organization_id == org, I.id.in_(d.integraciones))]
        kb = None
        if d.runbook_kb_id:
            from app.models.service_desk.knowledge import KBArticle
            a = db.query(KBArticle).filter(KBArticle.organization_id == org, KBArticle.id == d.runbook_kb_id).first()
            if a is not None:
                kb = {"id": a.id, "codigo": a.number, "titulo": a.title}
        datos.update({"configuracion": d.configuracion or {}, "credenciales_ref": d.credenciales_ref,
                      "entorno_git": d.entorno_git, "integraciones": integ, "runbook": d.runbook,
                      "runbook_kb": kb, "historial": historial(db, org, d)})
    return datos


def resumen_de_cliente(db, org: str, client_id: str) -> list[dict]:
    return resumen_de_clientes(db, org, [client_id])[client_id]


def resumen_de_clientes(db, org: str, client_ids: list) -> dict:
    """Despliegues activos de varios clientes en UNA consulta (13-12-2026, N+1 de `/fde/cuentas`)."""
    from app.models.fde import ClienteDespliegue as D
    salida: dict = {c: [] for c in client_ids}
    if not client_ids:
        return salida
    for d in db.query(D).filter(D.organization_id == org, D.client_id.in_(list(client_ids)), D.is_active.is_(True)) \
            .order_by(D.entorno, D.codigo).all():
        salida[d.client_id].append({"codigo": d.codigo, "nombre": d.nombre, "entorno": d.entorno, "estado": d.estado,
                                    "version": d.version})
    return salida


def listar(db, user, client_id: Optional[str] = None, incluir_retirados: bool = False) -> list[dict]:
    from app.models.fde import ClienteDespliegue as D
    org = user.organization_id
    q = db.query(D).filter(D.organization_id == org)
    if client_id:
        comun.exigir_cuenta(db, user, client_id)
        q = q.filter(D.client_id == client_id)
    else:
        visibles = comun.clientes_visibles(db, user)
        if visibles is not None:
            q = q.filter(D.client_id.in_(visibles or {""}))
    if not incluir_retirados:
        q = q.filter(D.is_active.is_(True))
    filas = q.order_by(D.codigo).all()
    nombres = comun.nombres_de_usuarios(db, org, (d.responsable_user_id for d in filas))
    clientes = comun.nombres_de_clientes(db, org, (d.client_id for d in filas))
    return [{**_ver(db, org, d, nombres), "cliente": clientes.get(d.client_id)} for d in filas]


def _despliegue(db, org: str, codigo: str):
    from app.models.fde import ClienteDespliegue as D
    d = db.query(D).filter(D.organization_id == org, D.codigo == comun.codigo_dado(codigo)).first()
    if d is None:
        raise error(404, "no_encontrado", que="despliegue")
    return d


def ficha(db, user, codigo: str) -> dict:
    org = user.organization_id
    d = _despliegue(db, org, codigo)
    c = comun.exigir_cuenta(db, user, d.client_id)
    return {**_ver(db, org, d, comun.nombres_de_usuarios(db, org, [d.responsable_user_id]), completo=True),
            "cliente": c.name}


def _url(valor) -> Optional[str]:
    url = comun.texto(valor, 500)
    if url and ("@" in url.split("//", 1)[-1].split("/", 1)[0] or _PARECE_SECRETO.search(url)):
        raise error(422, "fde_credencial_con_secreto")       # nada de usuario:clave@ ni ?token= en la URL
    return url


def _existe_o_404(db, modelo, org: str, ident, que: str):
    if ident and not db.query(modelo.id).filter(modelo.organization_id == org, modelo.id == ident).first():
        raise error(404, "no_encontrado", que=que)
    return ident or None


def _responsable(db, org, valor):
    from app.models.user import User
    return _existe_o_404(db, User, org, valor, "usuario")


def _articulo(db, org, valor):
    from app.models.service_desk.knowledge import KBArticle
    return _existe_o_404(db, KBArticle, org, valor, "articulo")


#: campo → cómo se valida el valor que llega (los que no llegan no se tocan; ver `guardar`).
_VALIDAR = {
    "entorno": lambda db, org, v: comun.opcion("entorno", v, ENTORNOS, "pro"),
    "alojamiento": lambda db, org, v: comun.opcion("alojamiento", v, ALOJAMIENTOS, "nube_propia"),
    "estado": lambda db, org, v: comun.opcion("estado", v, ESTADOS_DE_DESPLIEGUE, "activo"),
    "region": lambda db, org, v: comun.texto(v, 60),
    "version": lambda db, org, v: comun.texto(v, 60),
    "url": lambda db, org, v: _url(v),
    "responsable_user_id": _responsable,
    "configuracion": lambda db, org, v: _validar_configuracion(v),
    "credenciales_ref": lambda db, org, v: _validar_referencia(v),
    "repositorio": lambda db, org, v: comun.texto(v, 256),
    "entorno_git": lambda db, org, v: comun.texto(v, 128),
    "integraciones": lambda db, org, v: _integraciones(db, org, v) or None,
    "runbook": lambda db, org, v: comun.texto(v, 100000),
    "runbook_kb_id": _articulo,
}
#: Valores por defecto de un despliegue nuevo (los que exigen un valor de catálogo).
_POR_DEFECTO = {"entorno": "pro", "alojamiento": "nube_propia", "estado": "activo"}


def _sin_secreto(valores: Optional[dict]) -> Optional[dict]:
    """La referencia de credenciales tampoco viaja entera a la cadena: solo si la hay."""
    return None if valores is None else {**valores, "credenciales_ref": bool(valores.get("credenciales_ref"))}


def guardar(db, user, datos: dict, codigo: Optional[str] = None) -> dict:
    """Crea (sin `codigo`) o cambia un despliegue. Un cambio de versión deja una entrada `DEPLOY` en la cadena."""
    from app.models.fde import ClienteDespliegue as D
    org = user.organization_id
    d = _despliegue(db, org, codigo) if codigo else None
    c = comun.exigir_cuenta(db, user, d.client_id if d is not None else datos.get("client_id"))
    antes = None if d is None else {k: getattr(d, k) for k in _CAMPOS}
    if d is None:
        d = D(organization_id=org, client_id=c.id, codigo=comun.codigo_nuevo(db, "fde_despliegue", org),
              **_POR_DEFECTO)
        db.add(d)
    nombre = comun.texto(datos.get("nombre", d.nombre), 255)
    if not nombre:
        raise error(422, "campo_obligatorio", campo="nombre")
    d.nombre = nombre
    for campo, validar in _VALIDAR.items():
        if campo in datos:
            setattr(d, campo, validar(db, org, datos[campo]))
    d.is_active = d.estado != "retirado"
    db.flush()
    etiqueta = f"{d.codigo} · {d.nombre}"
    audit_log(db, user, "UPDATE" if antes else "CREATE", "cliente_despliegues", d.id, etiqueta,
              old_values=_sin_secreto(antes), new_values=_sin_secreto({k: getattr(d, k) for k in _CAMPOS}),
              organization_id=org)
    if antes is not None and (antes.get("version") or None) != (d.version or None):
        audit_log(db, user, "DEPLOY", "cliente_despliegues", d.id, etiqueta,
                  old_values={"version": antes.get("version")}, new_values={"version": d.version, "entorno": d.entorno},
                  organization_id=org)
    db.commit()
    return ficha(db, user, d.codigo)


def historial(db, org: str, d, limite: int = 50) -> list[dict]:
    """Despliegues de Git (si hay repositorio) o cambios de versión de la cadena de auditoría."""
    if d.repositorio:
        from app.models.git_integration import GitDeployment as G
        entorno = d.entorno_git or {"pro": "production", "pre": "staging", "dev": "development"}.get(d.entorno, d.entorno)
        filas = (db.query(G).filter(G.organization_id == org, G.repo_full_name == d.repositorio,
                                    G.environment == entorno)
                 .order_by(G.deployed_at.desc().nullslast(), G.created_at.desc()).limit(limite).all())
        if filas:
            return [{"origen": "git", "fecha": comun.iso(g.deployed_at or g.created_at), "version": g.sha,
                     "estado": getattr(g.status, "value", g.status), "url": g.deploy_url} for g in filas]
    from app.models.enterprise import AuditLog
    from app.services.audit import valores
    filas = (db.query(AuditLog).filter(AuditLog.organization_id == org, AuditLog.resource == "cliente_despliegues",
                                       AuditLog.resource_id == d.id, AuditLog.action.in_(("DEPLOY", "CREATE")))
             .order_by(AuditLog.created_at.desc()).limit(limite).all())
    salida = []
    for a in filas:
        nuevos = valores(a.new_values) or {}
        viejos = valores(a.old_values) or {}
        if a.action == "CREATE" and not nuevos.get("version"):
            continue
        salida.append({"origen": "auditoria", "fecha": comun.iso(a.created_at), "version": nuevos.get("version"),
                       "anterior": viejos.get("version") if isinstance(viejos, dict) else None,
                       "por": a.user_name})
    return salida
