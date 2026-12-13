"""Autoservicio del portal (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.4).

Peticiones (`PET-`): alta y baja de usuarios de su empresa, un servicio del catálogo (precio y plazo de
`sd_service_items` visibles para clientes), horas o una bolsa de horas, formación (responsable de formación) y la
tarea de una reunión. Circuito:

1. **Aprobación interna del cliente**: lo pide un usuario que no es administrador de su empresa, o un pedido con
   importe por encima de `PORTAL_AUTOSERVICIO_IMPORTE_SIN_APROBACION` → `pendiente_cliente`; lo aprueba otro
   administrador (papel `administrador`) de su empresa, nunca quien lo pidió (SoD en el cliente).
2. **Equipo** (`clientes.gestionar`): `pendiente` → `en_curso` → `hecha` (o `rechazada`). Al hacerse un alta se crea
   el usuario del portal con la invitación de siempre (`client_portal_service.clientes.create_client`); si la
   empresa tiene SSO del portal, entra con su SSO (mismo correo). La baja lo archiva o borra
   (`usuarios.eliminar_o_archivar`). Formación: la asignación a la persona o al papel.

Los papeles del cliente (`portal_papeles`) los gestiona su administrador; el primero lo pone el equipo.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from sqlalchemy import or_

from app.core.codigos_de_error import error
from app.models.portal_autoservicio import (ESTADOS_DE_PETICION, TIPOS_DE_PETICION, PapelDelPortal,
                                            PeticionDelPortal)
from app.services.portal_servicio import comun

_ABIERTAS = ("pendiente_cliente", "pendiente", "en_curso")
#: Lo que pasa por la aprobación interna del cliente (altas, bajas y lo que cuesta dinero).
_CON_APROBACION = ("alta_usuario", "baja_usuario", "servicio", "horas", "bolsa")


# ── Papeles ────────────────────────────────────────────────────────────────────────────────────────────────────────

def usuarios_y_papeles(db, cliente) -> dict:
    """Usuarios de su empresa con sus papeles (lo ve cualquiera; lo cambia el administrador)."""
    client_id = comun.cliente_de(db, cliente)
    org = cliente.organization_id
    usuarios = comun.usuarios_del_cliente(db, org, client_id)
    papeles: dict[str, list[str]] = {}
    for cu_id, papel in db.query(PapelDelPortal.client_user_id, PapelDelPortal.papel).filter(
            PapelDelPortal.organization_id == org, PapelDelPortal.client_id == client_id):
        papeles.setdefault(cu_id, []).append(papel)
    return {"usuarios": [{"clave": u.id, "nombre": u.full_name, "correo": u.email, "cargo": u.job_title,
                          "papeles": sorted(papeles.get(u.id, [])), "ultimo_acceso": comun.iso(u.last_login),
                          "con_sso": bool(u.sso_config_id), "soy_yo": u.id == cliente.id}
                         for u in sorted(usuarios, key=lambda u: u.full_name or "")],
            "papeles": comun.papeles_validos(db, org),
            "soy_admin": comun.tiene_papel(db, cliente, comun.PAPEL_ADMIN),
            "sso": _tiene_sso(db, org)}


def _tiene_sso(db, org: str) -> bool:
    from app.models.enterprise import SSOConfig
    return db.query(SSOConfig.id).filter(SSOConfig.organization_id == org, SSOConfig.ambito == "portal",
                                         SSOConfig.is_active.isnot(False)).first() is not None


def poner_papel(db, org: str, client_id: str, client_user_id: str, papel: str, quitar: bool, actor_cliente=None,
                actor=None) -> None:
    if papel not in comun.papeles_validos(db, org):
        raise error(422, "valor_no_valido", valor=papel)
    fila = db.query(PapelDelPortal).filter(PapelDelPortal.organization_id == org,
                                           PapelDelPortal.client_user_id == client_user_id,
                                           PapelDelPortal.papel == papel).first()
    if quitar and fila is not None:
        db.delete(fila)
    elif not quitar and fila is None:
        db.add(PapelDelPortal(organization_id=org, client_id=client_id, client_user_id=client_user_id, papel=papel))
    datos = {"papel": papel, "quitar": quitar}
    if actor_cliente is not None:
        comun.auditar_cliente(db, actor_cliente, "role", "client_user", client_user_id, papel, datos)
    else:
        comun.auditar(db, actor, "role", "client_user", client_user_id, papel, datos)


def cambiar_papel(db, cliente, client_user_id: str, papel: str, quitar: bool) -> dict:
    comun.exigir_papel(db, cliente, comun.PAPEL_ADMIN)
    client_id = comun.cliente_de(db, cliente)
    if client_user_id not in {u.id for u in comun.usuarios_del_cliente(db, cliente.organization_id, client_id)}:
        raise error(404, "no_encontrado", que="usuario")
    if quitar and papel == comun.PAPEL_ADMIN and client_user_id == cliente.id:
        raise error(409, "portal_aprueba_otro")     # nadie se quita a sí mismo el último poder de administrar
    poner_papel(db, cliente.organization_id, client_id, client_user_id, papel, quitar, actor_cliente=cliente)
    db.commit()
    return usuarios_y_papeles(db, cliente)


# ── Peticiones del cliente ─────────────────────────────────────────────────────────────────────────────────────────

def _publica(db, p: PeticionDelPortal, personas: Optional[dict] = None) -> dict:
    personas = personas or {}
    return {"codigo": p.codigo, "tipo": p.tipo, "titulo": p.titulo, "estado": p.estado, "datos": p.datos or {},
            "horas": comun.num(p.horas), "importe": comun.num(p.importe), "moneda": p.moneda,
            "plazo_dias": p.plazo_dias, "creada": comun.iso(p.created_at), "resuelta": comun.iso(p.resuelto_at),
            "nota_cliente": p.nota_cliente, "nota_equipo": p.nota_equipo,
            "solicitante": personas.get(p.solicitado_por), "aprobador": personas.get(p.aprobado_por_cliente),
            "aprobada_cliente": comun.iso(p.aprobado_cliente_at)}


def _personas(db, ids) -> dict:
    from app.models.client_portal import ClientUser
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {u.id: comun.ref_persona_portal(u) for u in db.query(ClientUser).filter(ClientUser.id.in_(ids))}


def catalogo(db, cliente) -> list[dict]:
    """Servicios del catálogo visibles para clientes, con precio y plazo."""
    from app.models.service_desk.catalog import ServiceItem
    filas = db.query(ServiceItem).filter(ServiceItem.organization_id == cliente.organization_id,
                                         ServiceItem.is_visible_to_clients.is_(True)).limit(500).all()
    salida = []
    for s in filas:
        if getattr(s, "is_active", True) is False:
            continue
        horas = s.sla_resolution_hours
        salida.append({"clave": s.id, "nombre": s.name, "descripcion": getattr(s, "description", None),
                       "precio": comun.num(getattr(s, "internal_price", None)),
                       "plazo_dias": round(horas / 24, 1) if horas else None,
                       "requiere_aprobacion": bool(getattr(s, "requires_approval", False))})
    return sorted(salida, key=lambda s: s["nombre"] or "")


def mias(db, cliente) -> dict:
    client_id = comun.cliente_de(db, cliente)
    org = cliente.organization_id
    filas = db.query(PeticionDelPortal).filter(PeticionDelPortal.organization_id == org,
                                               PeticionDelPortal.client_id == client_id).order_by(
        PeticionDelPortal.created_at.desc()).limit(500).all()
    personas = _personas(db, [x for p in filas for x in (p.solicitado_por, p.aprobado_por_cliente)])
    soy_admin = comun.tiene_papel(db, cliente, comun.PAPEL_ADMIN)
    salida = []
    for p in filas:
        d = _publica(db, p, personas)
        d["puedo_aprobar"] = soy_admin and p.estado == "pendiente_cliente" and p.solicitado_por != cliente.id
        d["mia"] = p.solicitado_por == cliente.id
        salida.append(d)
    return {"peticiones": salida, "soy_admin": soy_admin, "tipos": list(TIPOS_DE_PETICION)}


def _necesita_aprobacion(db, cliente, importe: Optional[float]) -> bool:
    if not comun.tiene_papel(db, cliente, comun.PAPEL_ADMIN):
        # la aprueba un administrador de su empresa; si la empresa aún no tiene ninguno, va directa al equipo
        return bool(comun.usuarios_con_papel(db, cliente.organization_id, comun.cliente_de(db, cliente),
                                             comun.PAPEL_ADMIN))
    umbral = float(comun.ajustes(db, cliente.organization_id).PORTAL_AUTOSERVICIO_IMPORTE_SIN_APROBACION or 0)
    return bool(importe) and (umbral <= 0 or float(importe) > umbral)


def _alta(db, cliente, client_id, datos, idioma) -> dict:
    from app.services.textos_de_salida import texto
    if not datos.get("correo") or not datos.get("nombre"):
        raise error(422, "valor_no_valido", valor="correo")
    _exigir_correo_libre(db, cliente.organization_id, datos["correo"])
    return {"titulo": texto("ps.peticion.alta", idioma, nombre=datos["nombre"])}


def _baja(db, cliente, client_id, datos, idioma) -> dict:
    from app.services.textos_de_salida import texto
    persona = _usuario_de_mi_empresa(db, cliente, client_id, datos.get("usuario"))
    datos["nombre"], datos["correo"] = persona.full_name, persona.email
    return {"titulo": texto("ps.peticion.baja", idioma, nombre=persona.full_name)}


def _servicio(db, cliente, client_id, datos, idioma) -> dict:
    from app.services.textos_de_salida import texto
    servicio = next((s for s in catalogo(db, cliente) if s["clave"] == datos.get("servicio")), None)
    if servicio is None:
        raise error(404, "no_encontrado", que="servicio")
    plazo = servicio["plazo_dias"]
    datos["servicio_nombre"] = servicio["nombre"]
    return {"titulo": texto("ps.peticion.servicio", idioma, nombre=servicio["nombre"]),
            "servicio_id": servicio["clave"], "importe": servicio["precio"],
            "plazo": int(plazo) if plazo is not None else None}


def _horas_o_bolsa(tipo: str):
    def leer(db, cliente, client_id, datos, idioma) -> dict:
        from app.services.textos_de_salida import texto
        try:
            horas = Decimal(str(datos.get("horas") or 0))
        except Exception:  # noqa: BLE001
            raise error(422, "valor_no_valido", valor="horas")
        if horas <= 0:
            raise error(422, "valor_no_valido", valor="horas")
        return {"titulo": texto(f"ps.peticion.{tipo}", idioma, horas=f"{horas:g}"), "horas": horas,
                "importe": datos.get("importe")}
    return leer


def _formacion(db, cliente, client_id, datos, idioma) -> dict:
    from app.services.textos_de_salida import texto
    comun.exigir_papel(db, cliente, comun.PAPEL_FORMACION)
    return {"titulo": texto("ps.peticion.formacion", idioma,
                            tema=str(datos.get("tema") or datos.get("curso") or "")[:200])}


def _accion_reunion(db, cliente, client_id, datos, idioma) -> dict:
    # La crea `agenda.accion_a_peticion` con el título ya puesto.
    return {"titulo": str(datos.get("titulo") or "")[:300]}


_LECTORES = {"alta_usuario": _alta, "baja_usuario": _baja, "servicio": _servicio,
             "horas": _horas_o_bolsa("horas"), "bolsa": _horas_o_bolsa("bolsa"), "formacion": _formacion}


def _avisar_al_pedir(db, cliente, p: PeticionDelPortal) -> None:
    if p.estado != "pendiente_cliente":
        _al_equipo(db, p)
        return
    for admin in comun.usuarios_con_papel(db, p.organization_id, p.client_id, comun.PAPEL_ADMIN):
        if admin.id != cliente.id:
            comun.avisar_usuario(db, p.organization_id, admin, "ps.aviso.peticion_por_aprobar", "autoservicio",
                                 codigo=p.codigo, titulo=p.titulo)


def pedir(db, cliente, tipo: str, datos: dict) -> dict:
    """Nueva petición de autoservicio con su aprobación interna cuando toca."""
    if tipo not in TIPOS_DE_PETICION:
        raise error(422, "valor_no_valido", valor=tipo)
    client_id = comun.cliente_de(db, cliente)
    org = cliente.organization_id
    datos = {k: v for k, v in (datos or {}).items() if v not in (None, "")}
    leido = _LECTORES.get(tipo, _accion_reunion)(db, cliente, client_id, datos, getattr(cliente, "language", None))
    importe = leido.get("importe")
    con_aprobacion = tipo in _CON_APROBACION and _necesita_aprobacion(db, cliente, importe)
    estado = "pendiente_cliente" if con_aprobacion else "pendiente"
    p = PeticionDelPortal(organization_id=org, codigo=comun.codigo_nuevo(db, "portal_peticion", org),
                          client_id=client_id, tipo=tipo, titulo=leido["titulo"][:300], datos=datos, estado=estado,
                          solicitado_por=cliente.id, servicio_id=leido.get("servicio_id"), horas=leido.get("horas"),
                          importe=Decimal(str(importe)) if importe not in (None, "") else None, moneda=None,
                          plazo_dias=leido.get("plazo"))
    db.add(p)
    db.flush()
    comun.auditar_cliente(db, cliente, "create", "portal_peticion", p.id, p.codigo, {"tipo": tipo, "estado": estado})
    _avisar_al_pedir(db, cliente, p)
    db.commit()
    return _publica(db, p, _personas(db, [cliente.id]))


def _al_equipo(db, p: PeticionDelPortal) -> None:
    comun.avisar_equipo(db, p.organization_id, "clientes.gestionar", "ps.aviso.peticion_nueva",
                        f"/portal-autoservicio?peticion={p.codigo}", codigo=p.codigo, titulo=p.titulo)
    from app.services.portal_servicio import integraciones
    integraciones.notificar(db, p.organization_id, p.client_id, "peticion", titulo=f"{p.codigo} · {p.titulo}")


def _exigir_correo_libre(db, org: str, correo: str) -> None:
    from sqlalchemy import func
    from app.models.client_portal import ClientUser
    if db.query(ClientUser.id).filter(ClientUser.organization_id == org,
                                      func.lower(ClientUser.email) == correo.strip().lower()).first():
        raise error(409, "portal_usuario_ya_existe")


def _usuario_de_mi_empresa(db, cliente, client_id: str, clave: Optional[str]):
    for u in comun.usuarios_del_cliente(db, cliente.organization_id, client_id):
        if u.id == clave:
            return u
    raise error(404, "no_encontrado", que="usuario")


def _peticion(db, org: str, codigo: str, client_id: Optional[str] = None) -> PeticionDelPortal:
    q = db.query(PeticionDelPortal).filter(PeticionDelPortal.organization_id == org,
                                           or_(PeticionDelPortal.codigo == codigo, PeticionDelPortal.id == codigo))
    if client_id:
        q = q.filter(PeticionDelPortal.client_id == client_id)
    p = q.first()
    if p is None:
        raise error(404, "no_encontrado", que="peticion")
    return p


def decidir_cliente(db, cliente, codigo: str, aprobar: bool, nota: Optional[str]) -> dict:
    """El administrador de la empresa aprueba o rechaza lo que pidió otro (SoD en el cliente)."""
    comun.exigir_papel(db, cliente, comun.PAPEL_ADMIN)
    p = _peticion(db, cliente.organization_id, codigo, comun.cliente_de(db, cliente))
    if p.estado != "pendiente_cliente":
        raise error(409, "estado_no_valido_valor", estado=p.estado)
    if p.solicitado_por == cliente.id:
        raise error(403, "portal_aprueba_otro")
    p.aprobado_por_cliente, p.aprobado_cliente_at = cliente.id, comun.ahora()
    p.nota_cliente = (nota or None) and nota[:500]
    p.estado = "pendiente" if aprobar else "rechazada"
    comun.auditar_cliente(db, cliente, "approve" if aprobar else "reject", "portal_peticion", p.id, p.codigo,
                          {"estado": p.estado})
    if aprobar:
        _al_equipo(db, p)
    _avisar_solicitante(db, p)
    db.commit()
    return _publica(db, p, _personas(db, [p.solicitado_por, p.aprobado_por_cliente]))


def cancelar(db, cliente, codigo: str) -> dict:
    p = _peticion(db, cliente.organization_id, codigo, comun.cliente_de(db, cliente))
    if p.solicitado_por != cliente.id and not comun.tiene_papel(db, cliente, comun.PAPEL_ADMIN):
        raise error(403, "portal_sin_permiso", permiso=comun.PAPEL_ADMIN)
    if p.estado not in ("pendiente_cliente", "pendiente"):
        raise error(409, "estado_no_valido_valor", estado=p.estado)
    p.estado = "cancelada"
    comun.auditar_cliente(db, cliente, "cancel", "portal_peticion", p.id, p.codigo, {"estado": "cancelada"})
    db.commit()
    return _publica(db, p)


def _avisar_solicitante(db, p: PeticionDelPortal) -> None:
    from app.models.client_portal import ClientUser
    if not p.solicitado_por:
        return
    cu = db.query(ClientUser).filter(ClientUser.id == p.solicitado_por).first()
    if cu is not None and p.estado in ("en_curso", "hecha", "rechazada"):
        comun.avisar_usuario(db, p.organization_id, cu, f"ps.aviso.peticion_{p.estado}", "autoservicio",
                             codigo=p.codigo, titulo=p.titulo)


# ── Equipo (back) ──────────────────────────────────────────────────────────────────────────────────────────────────

def listar_equipo(db, org: str, estado: Optional[str] = None, client_id: Optional[str] = None) -> list[dict]:
    q = db.query(PeticionDelPortal).filter(PeticionDelPortal.organization_id == org)
    if estado:
        q = q.filter(PeticionDelPortal.estado == estado)
    else:
        q = q.filter(PeticionDelPortal.estado != "pendiente_cliente")   # lo que aún decide el cliente no es nuestro
    if client_id:
        q = q.filter(PeticionDelPortal.client_id == client_id)
    filas = q.order_by(PeticionDelPortal.created_at.desc()).limit(1000).all()
    personas = _personas(db, [x for p in filas for x in (p.solicitado_por, p.aprobado_por_cliente)])
    refs = comun.refs_clientes(db, org, {p.client_id for p in filas})
    return [{**_publica(db, p, personas), "cliente": refs.get(p.client_id)} for p in filas]


def resolver(db, user, codigo: str, estado: str, nota: Optional[str]) -> dict:
    """El equipo avanza la petición; al hacerla, aplica el alta, la baja o la formación."""
    if estado not in ("en_curso", "hecha", "rechazada"):
        raise error(422, "valor_no_valido", valor=estado)
    org = user.organization_id
    p = _peticion(db, org, codigo)
    if p.estado not in ("pendiente", "en_curso"):
        raise error(409, "estado_no_valido_valor", estado=p.estado)
    resultado = None
    if estado == "hecha":
        resultado = _aplicar(db, user, p)
    antes = p.estado
    p.estado, p.nota_equipo = estado, (nota or None) and nota[:1000]
    if estado in ("hecha", "rechazada"):
        p.resuelto_por, p.resuelto_at = user.id, comun.ahora()
    comun.auditar(db, user, "resolve", "portal_peticion", p.id, p.codigo, {"estado": estado, "resultado": resultado},
                  {"estado": antes})
    _avisar_solicitante(db, p)
    db.commit()
    return {**_publica(db, p, _personas(db, [p.solicitado_por, p.aprobado_por_cliente])), "resultado": resultado}


def _aplicar(db, user, p: PeticionDelPortal) -> Optional[str]:
    d = p.datos or {}
    if p.tipo == "alta_usuario":
        from app.schemas.client_portal import ClientCreateIn
        from app.services.client_portal_service.clientes import create_client
        alta = create_client(ClientCreateIn(client_org_id=p.client_id, full_name=d["nombre"], email=d["correo"],
                                            job_title=d.get("cargo"), can_view_budget=False,
                                            can_approve_deliverables=False), db, actor=user)
        cu_id = (alta or {}).get("id") if isinstance(alta, dict) else getattr(alta, "id", None)
        if cu_id:
            for papel in d.get("papeles") or []:
                if papel in comun.papeles_validos(db, p.organization_id):
                    poner_papel(db, p.organization_id, p.client_id, cu_id, papel, False, actor=user)
            from app.services.portal_servicio import formacion_asignar
            formacion_asignar.al_dar_de_alta(db, p.organization_id, cu_id)
        return "sso" if _tiene_sso(db, p.organization_id) else "invitacion"
    if p.tipo == "baja_usuario":
        from app.models.client_portal import ClientUser
        from app.services.client_portal_service.usuarios import eliminar_o_archivar
        cu = db.query(ClientUser).filter(ClientUser.organization_id == p.organization_id,
                                         ClientUser.email == d.get("correo")).first()
        if cu is not None:
            return (eliminar_o_archivar(db, user, cu.id) or {}).get("resultado")
        return None
    return None


ESTADOS = ESTADOS_DE_PETICION
