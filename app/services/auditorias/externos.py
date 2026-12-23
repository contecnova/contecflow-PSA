"""Auditorías F5: externos que ejecutan y autoevaluaciones por los portales (docs/AUDITORIAS.md §14).

Tres caminos de fuera, UNA sola ejecución (la de F2: `ejecucion.aplicar_lote`, `ejecucion.completar_envio`,
`evidencias.subir_en`/`firmar_en`/`borrar_en` y la evaluación común `formularios/evaluar.py`; sin tercera lógica):

- **Auditor externo por enlace** (D6). Reutiliza `aud_accesos` y `aud_accesos_registro` (los de Certificaciones son
  sus filas `origen = 'certificacion'`, que siguen siendo de solo lectura en `/auditor/<token>`) y `cert_auditores`.
  Alcance mínimo: UNA auditoría o UN plan del módulo; modo `lectura` o `ejecucion`; plazo (tope
  `externos_max_dias` de la empresa); revocable; solo se guarda la huella SHA-256 del token. Si la empresa lo pide
  (`externos_codigo`) o quien lo concede lo marca, antes de entrar hay que pedir un **código de un solo uso** que llega
  al correo del auditor (huella y caducidad de 10 min); con él se abre una **sesión** (huella; 8 h como mucho y nunca
  más allá del acceso). Los fallos cuentan (`externos_intentos_max`): al llegar al tope el acceso se bloquea 15 min.
  Token no válido, caducado o revocado: el MISMO 401 (`aud_acceso_no_valido`), sin decir cuál (no enumeración);
  una auditoría fuera del alcance: 404 como si no existiera. Cada consulta y cada acción quedan en la
  auditoría encadenada (actor «externo», con el acceso y la IP); las consultas, marcadas como registro de
  acceso (D-15, migración 243: antes también en `aud_accesos_registro`, retirada).
- **Proveedor** desde su portal (`/supplier-portal`, contactos del portal de su proveedor; `proveedores/portal.py`).
- **Cliente** desde el portal de clientes (`/portal`, `ClientUser` de su empresa cliente).

La empresa asigna un formulario (versión publicada) a proveedores o clientes (`asignar_autoevaluaciones`): nace
una auditoría por destinatario con `ejecutor_externo` y `externo_objeto_id`, avisos en la campana y correo en el
idioma de cada contacto. La responden (con evidencias y firma) y la empresa la revisa con la revisión de siempre
(F2: hallazgos propuestos → hallazgos → acciones). Una auditoría de fuera no la toma nadie de dentro (409
`aud_ejecucion_externa`) y los de fuera no ven nunca otras auditorías ni otras empresas.

Independencia (D14) y SoD: quien es el auditado de la auditoría no le concede el acceso a su auditor (regla
`ser_auditado` ↔ `auditar`, registrada); con independencia exigida por el tipo, el auditor externo no puede tener
conflictos de interés declarados (409). La revisión y el cierre los hace una persona interna, que nunca es el
ejecutor.
"""
from __future__ import annotations

from app.db.buscar_texto import empieza_por
import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.auditorias import (
    ORIGEN_MODULO, AudAcceso, AudAmbito, AudAuditoria, AudEvidencia, AudPlan,
)
from app.services.auditorias import ejecucion
from app.services.auditorias.comun import (
    RECURSO, auditar, avisar, denegar_por_sod, nombre_de, org_de, propio, puede,
)
from app.services.auditorias.datos import DEFECTOS, config, config_para_guardar
from app.services.auditorias.ejecucion import PLANIFICACION
from app.services.auditorias.nucleo import TERMINADOS, ahora, hoy, iso, participa, tipo_de
from app.services.formato_regional import IDIOMA_DE_RESPALDO
from app.core.constantes import MAX_EXPORTACION_POR_PETICION, MAX_LISTA_COMPLETA, MAX_LISTA_SIN_PAGINAR

logger = logging.getLogger("contecflow.auditorias")

#: Minutos que vale el código de un solo uso; horas de la sesión que abre; minutos de bloqueo tras el tope.
CODIGO_MINUTOS = 10
SESION_HORAS = 8
BLOQUEO_MINUTOS = 15
#: Familias de tipo que se pueden asignar a cada portal.
FAMILIAS_DE_PORTAL = {"proveedor": ("proveedor", "autoevaluacion"), "cliente": ("cliente", "autoevaluacion")}
#: Ruta de la pantalla del auditor externo (sin sesión) y secciones de los portales.
URL_EXTERNA = "/auditoria-externa/{token}"
SECCION_DEL_PORTAL = "autoevaluaciones"
#: Campos de la configuración de externos: (mínimo, máximo) o None si es sí/no.
CAMPOS_DE_CONFIGURACION = {"externos_codigo": None, "externos_max_dias": (1, 365), "externos_intentos_max": (1, 20),
                           # PENDIENTE 37: auditoría in situ sola si la autoevaluación llega en rojo, a N días.
                           "in_situ_si_rojo": None, "in_situ_dias": (1, 365)}


def huella(valor: str) -> str:
    return hashlib.sha256((valor or "").encode()).hexdigest()


def _aware(d):
    from datetime import timezone
    return d if d is None or d.tzinfo else d.replace(tzinfo=timezone.utc)


# ── Quién actúa desde fuera ──────────────────────────────────────────────────

@dataclass
class Actor:
    """Quien ejecuta desde fuera. `bloqueo` es lo que bloquea la auditoría (el auditor, el proveedor o el cliente:
    en los portales pueden colaborar varias personas de la misma entidad) y `clave`, la persona concreta (registro,
    respuestas, evidencias y RGPD)."""
    org: str
    tipo: str                       # auditor | proveedor | cliente
    objeto_id: str                  # cert_auditores.id | subcontractors.id | clients.id
    bloqueo: str
    clave: str
    nombre: str
    user: object = None             # el contacto del proveedor es un usuario (rol subcontractor)
    acceso: Optional[AudAcceso] = None
    ip: Optional[str] = None
    idioma: Optional[str] = None
    escribir: bool = True

    @property
    def user_id(self) -> Optional[str]:
        return getattr(self.user, "id", None)


def auditar_externo(db: Session, actor: Actor, accion: str, que: str, id_: Optional[str],
                    nombre: Optional[str] = None, despues: Optional[dict] = None, meta: Optional[dict] = None) -> None:
    """Toda acción de un externo en la auditoría encadenada (recurso `auditorias`), con quién y el acceso.

    La IP (01-12-2026, migración 260) va a su tabla (`ip_de_accesos_externos`, con plazo y supresión); la
    entrada de la cadena solo lleva su referencia y su huella (docs/seguridad/ip_de_accesos_externos.md)."""
    from app.services.ip_de_accesos_externos import registrar
    acceso_id = actor.acceso.id if actor.acceso is not None else None
    extra = {"externo": actor.clave, "ejecutor_externo": actor.tipo, "acceso_id": acceso_id, **(meta or {})}
    extra.update(registrar(db, org=actor.org, ip=actor.ip, origen=RECURSO, acceso_id=acceso_id, externo=actor.clave))
    if actor.user is not None:
        auditar(db, actor.user, accion, que, id_, nombre, despues=despues, meta=extra)
        return
    from app.services.audit import audit_log
    audit_log(db, None, accion, RECURSO, id_, f"{que}:{nombre or id_ or ''}"[:255], new_values=despues,
              metadata={"entidad": que, "actor": "externo", **extra},
              organization_id=actor.org, user_name=f"externo:{actor.tipo}")


def registrar_sincronizacion_externa(db: Session, actor: Actor, a: AudAuditoria, que: str, datos: Optional[dict],
                                    n: Optional[int] = None) -> None:
    """PENDIENTE 37: lo que llega del dispositivo de una persona de fuera tras trabajar sin conexión (igual que
    `sincronizacion.registrar_sincronizacion` de dentro: quién, dispositivo, captura y sincronización). Sin commit."""
    from app.services.auditorias.sincronizacion import _meta_de_sincronizacion
    meta = _meta_de_sincronizacion(datos)
    if meta is None:
        return
    a.sin_conexion = True
    if meta["dispositivo"]:
        a.dispositivo = meta["dispositivo"][:120]
    auditar_externo(db, actor, "SYNC_OFFLINE", "auditoria", a.id, a.codigo,
                    meta={**meta, "que": que, "n": n, "sincronizado_en": iso(ahora())})


# ── Accesos por enlace (auditorias.administrar) ──────────────────────────────

def _vigente(x: AudAcceso) -> bool:
    momento = ahora()
    return x.revocado_en is None and _aware(x.desde) <= momento <= _aware(x.hasta)


def ser_acceso(db: Session, x: AudAcceso) -> dict:
    from app.models.certificaciones import CertAuditor
    au = db.get(CertAuditor, x.auditor_id) if x.auditor_id else None
    a = db.get(AudAuditoria, x.auditoria_id) if x.auditoria_id else None
    p = db.get(AudPlan, x.plan_id) if x.plan_id else None
    return {"id": x.id, "auditor_id": x.auditor_id, "auditor": au.nombre if au else None,
            "auditoria_id": x.auditoria_id, "auditoria": a.codigo if a else None,
            "plan_id": x.plan_id, "plan": p.codigo if p else None, "modo": x.modo,
            "desde": iso(x.desde), "hasta": iso(x.hasta), "revocado_en": iso(x.revocado_en),
            "revocado_por": nombre_de(db, x.revocado_por), "creado_por": nombre_de(db, x.creado_por),
            "ultimo_uso_en": iso(x.ultimo_uso_en), "usos": x.usos or 0, "vigente": _vigente(x),
            "exige_codigo": bool(x.exige_codigo), "idioma": x.idioma,
            "bloqueado_hasta": iso(x.bloqueado_hasta) if x.bloqueado_hasta and _aware(x.bloqueado_hasta) > ahora()
            else None}


def _accesos_del_modulo(db: Session, org: str):
    return db.query(AudAcceso).filter(AudAcceso.organization_id == org, AudAcceso.origen == ORIGEN_MODULO)


def listar_accesos(db: Session, usuario, auditoria_id: Optional[str] = None,
                   plan_id: Optional[str] = None) -> list[dict]:
    q = _accesos_del_modulo(db, org_de(usuario))
    if auditoria_id:
        q = q.filter(AudAcceso.auditoria_id == auditoria_id)
    if plan_id:
        q = q.filter(AudAcceso.plan_id == plan_id)
    return [ser_acceso(db, x) for x in q.order_by(AudAcceso.created_at.desc()).limit(500).all()]


def _acceso_propio(db: Session, usuario, acceso_id: str) -> AudAcceso:
    x = propio(db, AudAcceso, acceso_id, usuario, "acceso")
    if x.origen != ORIGEN_MODULO:
        raise error(404, "no_encontrado", que="aud_acceso")
    return x


def _idioma(v) -> Optional[str]:
    from app.services.traduccion.idiomas import normalizar
    return normalizar(v) if v else None


def _auditor_habilitado(db: Session, usuario, datos: dict):
    """El auditor externo de la empresa, activo, con NDA firmado e independencia declarada."""
    from app.models.certificaciones import CertAuditor
    au = propio(db, CertAuditor, datos.get("auditor_id"), usuario, "auditor_externo")
    if not au.activo or au.suprimido_en is not None:
        raise error(409, "cert_auditor_inactivo")
    if not au.nda_firmado_el:
        raise error(409, "cert_auditor_sin_nda")
    if not au.independencia_declarada:
        raise error(409, "cert_auditor_sin_independencia")
    return au


def _periodo(c, datos: dict, au) -> tuple:
    """Días pedidos (con el máximo de la empresa), desde ahora, dentro del periodo de acceso del auditor."""
    maximo = int(c.externos_max_dias or DEFECTOS["externos_max_dias"])
    dias = int(datos.get("dias") or min(7, maximo))
    if dias < 1 or dias > maximo:
        raise error(422, "aud_acceso_demasiado_largo", maximo=maximo)
    desde = ahora()
    hasta = desde + timedelta(days=dias)
    if (au.hasta and hasta.date() > au.hasta) or (au.desde and desde.date() < au.desde):
        raise error(409, "cert_acceso_fuera_de_periodo")
    return dias, desde, hasta


def _alcance(db: Session, usuario, datos: dict) -> tuple[Optional[AudAuditoria], Optional[AudPlan], str]:
    """La auditoría (del módulo y sin terminar) o el plan del enlace, y la clave de su tipo."""
    if datos.get("auditoria_id"):
        a = propio(db, AudAuditoria, datos["auditoria_id"], usuario, "auditoria")
        if a.origen != ORIGEN_MODULO:
            raise error(409, "aud_de_certificacion")
        if a.estado in TERMINADOS:
            raise error(409, "aud_estado_no_permite", estado=a.estado)
        return a, None, a.tipo
    plan = propio(db, AudPlan, datos["plan_id"], usuario, "plan")
    return None, plan, plan.tipo


def _ceder_auditoria(db: Session, usuario, a: AudAuditoria, au, modo: str, independiente: bool) -> None:
    """D14 / SoD: el auditado no elige ni da entrada a quien le audita. En modo ejecución, la auditoría pasa al
    auditor externo (si nadie la tiene bloqueada)."""
    if independiente and a.auditado_id and a.auditado_id == usuario.id:
        denegar_por_sod(db, usuario, usuario.id, "ser_auditado", "auditar", "auditoria", a.id)
    if modo != "ejecucion":
        return
    if a.ejecutor_externo and a.ejecutor_externo != "auditor":
        raise error(409, "aud_ejecucion_externa")
    if a.bloqueada_por or (a.bloqueada_por_externo and a.externo_objeto_id != au.id):
        raise error(409, "aud_bloqueada", quien=nombre_de(db, a.bloqueada_por) or "")
    if a.estado in PLANIFICACION:
        a.auditor_usuario_id = None
        a.estado = "asignada"
    a.ejecutor_externo, a.externo_objeto_id, a.auditor_externo_id = "auditor", au.id, au.id


def conceder(db: Session, usuario, datos: dict) -> dict:
    """Enlace para un auditor externo (`cert_auditores`) sobre UNA auditoría o UN plan del módulo. Devuelve el token
    una sola vez (solo se guarda su huella) y lo manda al correo del auditor en su idioma."""
    org = org_de(usuario)
    if bool(datos.get("auditoria_id")) == bool(datos.get("plan_id")):
        raise error(422, "aud_alcance_unico")
    modo = datos.get("modo") or "ejecucion"
    if modo not in ("lectura", "ejecucion"):
        raise error(422, "aud_campo_no_valido", campo="modo")
    au = _auditor_habilitado(db, usuario, datos)
    c = config(db, org)
    dias, desde, hasta = _periodo(c, datos, au)
    exige_codigo = bool(c.externos_codigo) or bool(datos.get("exige_codigo"))
    if exige_codigo and not au.email:
        raise error(409, "aud_acceso_sin_correo")
    a, plan, tipo_clave = _alcance(db, usuario, datos)
    from app.services.auditorias import catalogo
    t = catalogo.tipo(db, org, tipo_clave)
    independiente = bool(t.exige_independencia) if t is not None else bool(c.independencia_por_defecto)
    if independiente and (au.conflictos_interes or "").strip():
        raise error(409, "aud_externo_con_conflicto")
    if a is not None:
        _ceder_auditoria(db, usuario, a, au, modo, independiente)
    token = secrets.token_urlsafe(32)
    x = AudAcceso(organization_id=org, origen=ORIGEN_MODULO, auditor_id=au.id, auditoria_id=a.id if a else None,
                  plan_id=plan.id if plan else None, modo=modo, token_hash=huella(token), desde=desde, hasta=hasta,
                  creado_por=usuario.id, usos=0, exige_codigo=exige_codigo, intentos_fallidos=0,
                  idioma=_idioma(datos.get("idioma")))
    db.add(x)
    db.flush()
    auditar(db, usuario, "GRANT", "acceso", x.id, (a.codigo if a else plan.codigo),
            despues={"auditor_id": au.id, "modo": modo, "dias": dias, "hasta": iso(hasta),
                     "exige_codigo": exige_codigo, "auditoria_id": x.auditoria_id, "plan_id": x.plan_id})
    url = URL_EXTERNA.format(token=token)
    if au.email:
        _correo(db, org, au.email, x.idioma, "acceso", ref=(a.codigo if a else plan.codigo), url=_absoluta(url),
                hasta=iso(hasta)[:10])
    db.commit()
    return {**ser_acceso(db, x), "token": token, "url": url}


def revocar(db: Session, usuario, acceso_id: str) -> dict:
    x = _acceso_propio(db, usuario, acceso_id)
    if x.revocado_en is None:
        x.revocado_en, x.revocado_por = ahora(), usuario.id
        x.sesion_hash = x.sesion_hasta = x.codigo_hash = x.codigo_hasta = None
        auditar(db, usuario, "REVOKE", "acceso", x.id)
        db.commit()
    return ser_acceso(db, x)


def registro(db: Session, usuario, acceso_id: str) -> list[dict]:
    x = _acceso_propio(db, usuario, acceso_id)
    from app.services.audit import metadatos, registros_de_acceso
    from app.services.ip_de_accesos_externos import ips_de
    filas = registros_de_acceso(db, resources=(RECURSO,), resource_id=x.id, actions=("EXTERNAL_READ",),
                                organization_id=x.organization_id).limit(MAX_LISTA_COMPLETA).all()
    metas = [metadatos(r) for r in filas]
    return [{"recurso": meta.get("recurso"), "detalle": meta.get("detalle"), "ip": ip, "en": iso(r.created_at)}
            for r, meta, ip in zip(filas, metas, ips_de(db, filas, metas), strict=True)]


# ── El enlace por dentro: token, código, sesión y alcance ────────────────────

def resolver(db: Session, token: str, *, sesion: Optional[str] = None, ip: Optional[str] = None,
             exigir_sesion: bool = True) -> tuple[AudAcceso, Actor]:
    """El acceso vigente del token. La sesión viene en contexto de sistema: se busca la huella entre empresas y se
    publica la empresa del acceso. Cualquier fallo del token responde igual (401 `aud_acceso_no_valido`)."""
    from app.models.certificaciones import CertAuditor
    if not token or len(token) < 20 or len(token) > 200:
        raise error(401, "aud_acceso_no_valido")
    x = db.query(AudAcceso).filter(AudAcceso.token_hash == huella(token), AudAcceso.origen == ORIGEN_MODULO).first()
    if x is None or not _vigente(x):
        raise error(401, "aud_acceso_no_valido")
    au = db.get(CertAuditor, x.auditor_id) if x.auditor_id else None
    if au is None or au.organization_id != x.organization_id or not au.activo or au.suprimido_en is not None:
        raise error(401, "aud_acceso_no_valido")
    from app.db.session import publicar_empresa
    publicar_empresa(db, x.organization_id)
    if x.bloqueado_hasta is not None and _aware(x.bloqueado_hasta) > ahora():
        raise error(429, "aud_acceso_bloqueado", minutos=BLOQUEO_MINUTOS)
    if exigir_sesion and x.exige_codigo and not sesion_valida(x, sesion):
        raise error(401, "aud_codigo_necesario")
    actor = Actor(org=x.organization_id, tipo="auditor", objeto_id=au.id, bloqueo=f"auditor:{au.id}",
                  clave=f"auditor:{au.id}", nombre=au.nombre, acceso=x, ip=(ip or "")[:64] or None,
                  idioma=x.idioma, escribir=x.modo == "ejecucion")
    return x, actor


def sesion_valida(x: AudAcceso, sesion: Optional[str]) -> bool:
    if not sesion or not x.sesion_hash or x.sesion_hasta is None or _aware(x.sesion_hasta) <= ahora():
        return False
    return hmac.compare_digest(x.sesion_hash, huella(sesion))


def apuntar(db: Session, actor: Actor, recurso: str, detalle: Optional[str] = None) -> None:
    """Cada consulta del enlace: una entrada de la auditoría encadenada marcada como registro de acceso (D-15)."""
    x = actor.acceso
    if x is None:
        return
    x.usos = (x.usos or 0) + 1
    x.ultimo_uso_en = ahora()
    meta = {"recurso": recurso[:60], "detalle": (detalle or "")[:300] or None, "registro_de_acceso": True}
    # La IP la apunta `auditar_externo` en su tabla (migración 260), por los dos caminos.
    auditar_externo(db, actor, "EXTERNAL_READ", "acceso", x.id, recurso, meta=meta)


def _correo_enmascarado(email: Optional[str]) -> Optional[str]:
    if not email or "@" not in email:
        return None
    nombre, _, dominio = email.partition("@")
    return f"{nombre[:1]}***@{dominio}"


def inicio(db: Session, token: str, sesion: Optional[str], ip: Optional[str]) -> dict:
    """Lo primero que pide la pantalla: si hace falta el código o, si no, el alcance (sus auditorías)."""
    from app.models.certificaciones import CertAuditor
    x, actor = resolver(db, token, sesion=sesion, ip=ip, exigir_sesion=False)
    au = db.get(CertAuditor, x.auditor_id)
    base = {"auditor": au.nombre if au else None, "hasta": iso(x.hasta), "modo": x.modo, "idioma": x.idioma}
    if x.exige_codigo and not sesion_valida(x, sesion):
        apuntar(db, actor, "inicio", "sin_codigo")
        db.commit()
        return {**base, "requiere_codigo": True, "correo": _correo_enmascarado(au.email if au else None)}
    lista = [resumen_externo(db, a) for a in auditorias_del_alcance(db, x)]
    apuntar(db, actor, "vista", None)
    db.commit()
    return {**base, "requiere_codigo": False, "auditorias": lista}


def pedir_codigo(db: Session, token: str, ip: Optional[str]) -> dict:
    """Manda un código de 6 cifras al correo del auditor (solo se guarda su huella; vale 10 minutos)."""
    from app.models.certificaciones import CertAuditor
    x, actor = resolver(db, token, ip=ip, exigir_sesion=False)
    if not x.exige_codigo:
        raise error(409, "aud_codigo_no_exigido")
    au = db.get(CertAuditor, x.auditor_id)
    if au is None or not au.email:
        raise error(409, "aud_acceso_sin_correo")
    codigo = f"{secrets.randbelow(1_000_000):06d}"
    x.codigo_hash = huella(f"{x.id}:{codigo}")
    x.codigo_hasta = ahora() + timedelta(minutes=CODIGO_MINUTOS)
    apuntar(db, actor, "codigo", "enviado")
    _correo(db, x.organization_id, au.email, x.idioma, "codigo", codigo=codigo, minutos=CODIGO_MINUTOS)
    db.commit()
    return {"enviado": True, "caduca_en": iso(x.codigo_hasta), "correo": _correo_enmascarado(au.email)}


def verificar_codigo(db: Session, token: str, codigo: str, ip: Optional[str]) -> dict:
    """Código bueno → sesión (huella; 8 h como mucho y nunca más que el acceso). Cada fallo cuenta: al llegar al tope
    de la empresa, el acceso se bloquea 15 minutos y el código deja de valer."""
    x, actor = resolver(db, token, ip=ip, exigir_sesion=False)
    momento = ahora()
    bueno = (x.codigo_hash is not None and x.codigo_hasta is not None and _aware(x.codigo_hasta) > momento
             and hmac.compare_digest(x.codigo_hash, huella(f"{x.id}:{(codigo or '').strip()}")))
    if not bueno:
        maximo = int(config(db, x.organization_id).externos_intentos_max or DEFECTOS["externos_intentos_max"])
        x.intentos_fallidos = (x.intentos_fallidos or 0) + 1
        bloqueado = x.intentos_fallidos >= maximo
        if bloqueado:
            x.bloqueado_hasta = momento + timedelta(minutes=BLOQUEO_MINUTOS)
            x.intentos_fallidos = 0
            x.codigo_hash = x.codigo_hasta = None
        apuntar(db, actor, "codigo", "bloqueado" if bloqueado else "fallido")
        auditar_externo(db, actor, "CODE_FAIL", "acceso", x.id, meta={"bloqueado": bloqueado})
        db.commit()
        raise error(429 if bloqueado else 401, "aud_acceso_bloqueado" if bloqueado else "aud_codigo_no_valido",
                    minutos=BLOQUEO_MINUTOS)
    sesion = secrets.token_urlsafe(32)
    x.sesion_hash = huella(sesion)
    x.sesion_hasta = min(momento + timedelta(hours=SESION_HORAS), _aware(x.hasta))
    x.codigo_hash = x.codigo_hasta = None
    x.intentos_fallidos = 0
    apuntar(db, actor, "codigo", "verificado")
    auditar_externo(db, actor, "CODE_OK", "acceso", x.id)
    db.commit()
    return {"sesion": sesion, "hasta": iso(x.sesion_hasta)}


def auditorias_del_alcance(db: Session, x: AudAcceso, *, con_anuladas: bool = False) -> list[AudAuditoria]:
    """Solo lo del alcance: la auditoría del acceso o, para un plan, sus auditorías aún sin persona interna o ya de
    este auditor. Nunca otras auditorías ni otras empresas. `con_anuladas` solo para guardar como copia lo hecho sin
    conexión en una auditoría que la empresa anuló mientras tanto (PENDIENTE 37: no se pierde nada)."""
    q = db.query(AudAuditoria).filter(AudAuditoria.organization_id == x.organization_id,
                                      AudAuditoria.origen == ORIGEN_MODULO)
    if not con_anuladas:
        q = q.filter(AudAuditoria.estado != "anulada")
    if x.auditoria_id:
        return q.filter(AudAuditoria.id == x.auditoria_id).all()
    if not x.plan_id:
        return []
    return [a for a in q.filter(AudAuditoria.plan_id == x.plan_id).order_by(AudAuditoria.fecha_prevista).limit(500)
            if _del_plan_para_este_auditor(a, x)]


def auditoria_del_alcance(db: Session, x: AudAcceso, auditoria_id: str, *, con_anuladas: bool = False) -> AudAuditoria:
    """La auditoría pedida si está en el alcance del acceso (misma regla que `auditorias_del_alcance`); si no, 404.

    PENDIENTE 106 (22-12-2026, rendimiento): una consulta por id (empresa, origen y, si el acceso es de un plan, ese
    plan) en vez de cargar hasta 500 auditorías del plan en CADA petición del enlace para quedarse con una."""
    q = db.query(AudAuditoria).filter(AudAuditoria.id == auditoria_id,
                                      AudAuditoria.organization_id == x.organization_id,
                                      AudAuditoria.origen == ORIGEN_MODULO)
    if not con_anuladas:
        q = q.filter(AudAuditoria.estado != "anulada")
    a = None
    if x.auditoria_id:
        a = q.first() if auditoria_id == x.auditoria_id else None
    elif x.plan_id:
        a = q.filter(AudAuditoria.plan_id == x.plan_id).first()
        if a is not None and not _del_plan_para_este_auditor(a, x):
            a = None
    if a is None:
        raise error(404, "no_encontrado", que="aud_auditoria")
    return a


def _del_plan_para_este_auditor(a: AudAuditoria, x: AudAcceso) -> bool:
    """De un plan: las ya de este auditor externo o las aún sin nadie (ni externo, ni persona interna, ni bloqueo)."""
    if a.ejecutor_externo == "auditor" and a.externo_objeto_id == x.auditor_id:
        return True
    return not a.ejecutor_externo and not a.auditor_usuario_id and not a.bloqueada_por


# ── Lo que ve el externo (sin nada interno) ──────────────────────────────────

def resumen_externo(db: Session, a: AudAuditoria) -> dict:
    t = tipo_de(db, a)
    return {"id": a.id, "codigo": a.codigo, "titulo": a.titulo, "tipo_nombres": (t.nombres if t else None) or {},
            "estado": a.estado, "fecha_prevista": iso(a.fecha_prevista), "ventana_hasta": iso(a.ventana_hasta),
            "enviada_en": iso(a.enviada_en), "idioma": a.idioma or IDIOMA_DE_RESPALDO}


def _permisos(a: AudAuditoria, actor: Actor) -> dict:
    mia = a.bloqueada_por_externo == actor.bloqueo
    libre = not a.bloqueada_por and (not a.bloqueada_por_externo or mia)
    return {"empezar": actor.escribir and a.estado in PLANIFICACION and libre,
            "responder": actor.escribir and a.estado == "en_curso" and mia,
            "enviar": actor.escribir and a.estado == "en_curso" and mia}


def ficha_externa(db: Session, a: AudAuditoria, actor: Actor) -> dict:
    """Formulario congelado, respuestas, evidencias, evaluación común y permisos; sin hallazgos, nombres internos
    ni nada de otras auditorías."""
    from app.models.formularios import FrmVersion
    from app.services.auditorias.sin_conexion import _ambito_minimo, politica
    defi = ejecucion.definicion(db, a)
    respuestas, filas = ejecucion.respuestas_de(db, a)
    por_id = {r.id: k for k, r in filas.items()}
    evid = db.query(AudEvidencia).filter(AudEvidencia.organization_id == a.organization_id,
                                         AudEvidencia.auditoria_id == a.id).order_by(AudEvidencia.created_at).all()
    v = db.get(FrmVersion, a.version_id) if a.version_id else None
    pol = politica(db, a.organization_id)
    return {**resumen_externo(db, a), "definicion": defi,
            "idiomas": (v.idiomas if v is not None else None) or [IDIOMA_DE_RESPALDO],
            "respuestas": respuestas,
            "evidencias": [{"id": e.id, "tipo": e.tipo, "pregunta": por_id.get(e.respuesta_id)} for e in evid
                           if e.tipo != "firma"],
            "firma_auditor": bool(a.firma_auditor_document_id),
            "evaluacion": ejecucion.evaluacion(db, a, defi),
            "opciones": ejecucion.opciones_de(db, a),            # umbrales del tipo y nivel LPA (misma evaluación)
            "ubicacion_permitida": ejecucion.ubicacion_permitida(db, a),
            "politica": {k: pol[k] for k in ("fotos_max", "foto_max_kb", "video_max_kb", "firma_exigida",
                                             "dias_copia_local", "borrar_local_al_salir")},
            # PENDIENTE 37: el dispositivo guarda lo hecho sin conexión en una copia local cifrada por persona de
            # fuera y empresa; `almacen` la nombra sin ids (huella), el ámbito trae el QR para comprobar el sitio.
            "almacen": almacen_de(actor),
            "ambito": _ambito_minimo(db, a),
            "permisos": _permisos(a, actor)}


def almacen_de(actor: Actor) -> str:
    """Nombre de la copia local de una persona de fuera en una empresa: huella, nunca sus ids."""
    return "ext-" + huella(f"{actor.org}|{actor.clave}")[:32]


# ── Ejecutar desde fuera (la ejecución común de F2) ──────────────────────────

def _exigir_escritura(actor: Actor) -> None:
    if not actor.escribir:
        raise error(403, "aud_acceso_solo_lectura")


def _exigir_mia(a: AudAuditoria, actor: Actor) -> None:
    _exigir_escritura(actor)
    if a.estado != "en_curso":
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    if a.bloqueada_por_externo != actor.bloqueo:
        raise error(403, "aud_no_eres_el_auditor")


def _usuario_de_documentos(db: Session, a: AudAuditoria, actor: Actor):
    """A nombre de quién quedan los documentos (Documentos exige una persona): el contacto del proveedor o, para el
    auditor por enlace y el cliente, el responsable de la auditoría. Quién lo subió de verdad queda en
    `subida_por_externo` y en la auditoría encadenada."""
    if actor.user is not None:
        return actor.user
    from app.models.user import User
    for uid in (a.responsable_id, a.creado_por):
        u = db.get(User, uid) if uid else None
        if u is not None and u.organization_id == a.organization_id:
            return u
    raise error(409, "aud_sin_responsable")


def empezar(db: Session, actor: Actor, a: AudAuditoria, datos: Optional[dict] = None,
            dispositivo: Optional[str] = None) -> dict:
    datos = datos or {}
    _exigir_escritura(actor)
    if a.estado == "en_curso" and a.bloqueada_por_externo == actor.bloqueo:
        return ficha_externa(db, a, actor)             # idempotente
    if a.estado not in PLANIFICACION:
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    if a.bloqueada_por or (a.bloqueada_por_externo and a.bloqueada_por_externo != actor.bloqueo):
        raise error(409, "aud_bloqueada", quien="")
    if actor.tipo == "auditor":
        # Plan: la primera vez que la empieza, queda suya (nadie de dentro la puede tomar ya).
        a.ejecutor_externo, a.externo_objeto_id, a.auditor_externo_id = "auditor", actor.objeto_id, actor.objeto_id
    a.bloqueada_por_externo = actor.bloqueo
    a.estado = "en_curso"
    a.iniciada_en = ahora()
    a.fecha_inicio = a.fecha_inicio or hoy()
    a.dispositivo = (dispositivo or "")[:120] or None
    from app.models.formularios import FrmVersion
    idioma = _idioma(datos.get("idioma"))
    v = db.get(FrmVersion, a.version_id) if a.version_id else None
    if idioma and (v is None or idioma in (v.idiomas or [IDIOMA_DE_RESPALDO])):
        a.idioma = idioma
    if ejecucion.ubicacion_permitida(db, a) and datos.get("ubicacion"):
        a.ubicacion_inicio = ejecucion._ubicacion(datos["ubicacion"])
    from app.services.auditorias import ambitos
    qr = ambitos.comprobar(db, a, datos.get("ambito_qr"))
    auditar_externo(db, actor, "START", "auditoria", a.id, a.codigo, despues={"estado": a.estado, **(qr or {})})
    registrar_sincronizacion_externa(db, actor, a, "empezar", datos.get("sin_conexion"))
    db.commit()
    return ficha_externa(db, a, actor)


def responder(db: Session, actor: Actor, a: AudAuditoria, lote: list, sin_conexion: Optional[dict] = None) -> dict:
    _exigir_mia(a, actor)
    ev, _ = ejecucion.aplicar_lote(db, a, lote, respondida_por=actor.user_id, externo=actor.clave)
    auditar_externo(db, actor, "ANSWER", "auditoria", a.id, a.codigo,
                    despues={"n": len(lote), "nota": ev["nota"], "semaforo": ev["semaforo"]})
    registrar_sincronizacion_externa(db, actor, a, "respuestas", sin_conexion, len(lote))
    db.commit()
    return {"evaluacion": ev, "guardadas": len(lote)}


def subir(db: Session, actor: Actor, a: AudAuditoria, fichero, contenido: bytes, *, tipo: str,
          pregunta: Optional[str] = None, tomada_en: Optional[str] = None, anotada: bool = False,
          sin_conexion: Optional[dict] = None) -> dict:
    from app.services.auditorias import evidencias
    _exigir_mia(a, actor)
    if not contenido:
        raise error(422, "aud_campo_no_valido", campo="fichero")
    evidencias._limite_kb(db, a.organization_id, tipo, contenido)
    salida, e = evidencias.subir_en(db, a, _usuario_de_documentos(db, a, actor), fichero, contenido, tipo=tipo,
                                    pregunta=pregunta, tomada_en=tomada_en, anotada=anotada,
                                    subida_por=actor.user_id, externo=actor.clave)
    if e is not None:
        auditar_externo(db, actor, "CREATE", "evidencia", e.id, a.codigo,
                        despues={"tipo": tipo, "pregunta": pregunta, "huella": e.huella,
                                 "document_id": e.document_id, "anotada": bool(anotada)})
        registrar_sincronizacion_externa(db, actor, a, "evidencia", sin_conexion)
        db.commit()
    return salida


def borrar_evidencia(db: Session, actor: Actor, evidencia_id: str) -> dict:
    """Solo lo que subió el mismo ejecutor (entidad) y mientras está en curso."""
    from app.services.auditorias import evidencias
    e = db.get(AudEvidencia, evidencia_id) if evidencia_id else None
    if e is None or e.organization_id != actor.org:
        raise error(404, "no_encontrado", que="aud_evidencia")
    a = db.get(AudAuditoria, e.auditoria_id)
    if a is None or a.organization_id != actor.org or not (e.subida_por_externo or "").startswith(actor.bloqueo):
        raise error(404, "no_encontrado", que="aud_evidencia")
    _exigir_mia(a, actor)
    doc_id = evidencias.borrar_en(db, e)
    auditar_externo(db, actor, "DELETE", "evidencia", evidencia_id, a.codigo, despues={"document_id": doc_id})
    db.commit()
    return {"borrada": True}


def firmar(db: Session, actor: Actor, a: AudAuditoria, fichero, contenido: bytes,
           sin_conexion: Optional[dict] = None) -> dict:
    """La firma de quien ejecuta (el auditor externo o la persona del proveedor o del cliente que responde)."""
    from app.services.auditorias import evidencias
    _exigir_mia(a, actor)
    e = evidencias.firmar_en(db, a, _usuario_de_documentos(db, a, actor), fichero, contenido, "auditor",
                             subida_por=actor.user_id, externo=actor.clave)
    if e is not None:
        auditar_externo(db, actor, "SIGN", "auditoria", a.id, a.codigo, despues={"rol": "auditor",
                                                                                   "huella": e.huella})
        registrar_sincronizacion_externa(db, actor, a, "firma", sin_conexion)
        db.commit()
    return ficha_externa(db, a, actor)


def enviar(db: Session, actor: Actor, a: AudAuditoria, datos: Optional[dict] = None) -> dict:
    datos = datos or {}
    if a.estado == "enviada" and a.bloqueada_por_externo == actor.bloqueo and datos.get("sin_conexion"):
        return ficha_externa(db, a, actor)    # PENDIENTE 37: reintento del dispositivo (el envío ya llegó)
    _exigir_mia(a, actor)
    ev, huella_respuestas = ejecucion.completar_envio(db, a, datos)
    from app.services.auditorias import ambitos, in_situ
    qr = ambitos.comprobar(db, a, datos.get("ambito_qr"))
    auditar_externo(db, actor, "SUBMIT", "auditoria", a.id, a.codigo,
                    despues={"nota": ev["nota"], "semaforo": ev["semaforo"], "huella_respuestas": huella_respuestas,
                             "hallazgos_propuestos": len(ev["hallazgos_propuestos"]), **(qr or {})})
    registrar_sincronizacion_externa(db, actor, a, "enviar", datos.get("sin_conexion"))
    for uid in {a.responsable_id, a.creado_por} - {None}:
        avisar(db, uid, "enviada_externo", a.codigo, a.id, ejecucion.URL.format(id=a.id), quien=actor.nombre,
               nota="—" if ev["nota"] is None else str(ev["nota"]))
    # PENDIENTE 37: autoevaluación en rojo → auditoría in situ automática si la empresa lo pide.
    in_situ.si_hace_falta(db, a)
    db.commit()
    return ficha_externa(db, a, actor)


def contenido_de_evidencia(db: Session, actor: Actor, a: AudAuditoria, evidencia_id: str) -> tuple[bytes, str, str]:
    from app.services.auditorias.evidencias import _bytes_de_documento
    e = db.get(AudEvidencia, evidencia_id) if evidencia_id else None
    if e is None or e.organization_id != a.organization_id or e.auditoria_id != a.id or not e.document_id \
            or e.tipo == "firma":
        raise error(404, "no_encontrado", que="aud_evidencia")
    auditar_externo(db, actor, "VIEW", "evidencia", e.id, a.codigo)
    if actor.acceso is not None:
        apuntar(db, actor, "evidencia", e.id)
    db.commit()
    return _bytes_de_documento(db, e.document_id, a.organization_id)


def contenido_de_imagen(db: Session, actor: Actor, a: AudAuditoria, document_id: str) -> tuple[bytes, str, str]:
    """Imagen del estándar para quien la hace desde fuera (F6, docs/AUDITORIAS.md §15.5): SOLO si una pregunta de
    ESTA auditoría la usa (las de su versión congelada o las copiadas del banco LPA). Cualquier otro documento de la
    empresa da 404, como si no existiera; la consulta queda en el registro del enlace y en la auditoría encadenada."""
    from app.models.formularios import FrmPregunta
    from app.services.auditorias.evidencias import _bytes_de_documento
    usada = bool(document_id) and a.version_id is not None and db.query(FrmPregunta.id).filter(
        FrmPregunta.organization_id == a.organization_id, FrmPregunta.version_id == a.version_id,
        FrmPregunta.imagen_document_id == document_id).first() is not None
    if not usada and document_id:
        preguntas = (a.preguntas_banco or {}).get("preguntas") or [] if isinstance(a.preguntas_banco, dict) else []
        usada = any(isinstance(p, dict) and p.get("imagen_document_id") == document_id for p in preguntas)
    if not usada:
        raise error(404, "no_encontrado", que="documento")
    auditar_externo(db, actor, "VIEW", "imagen_estandar", document_id, a.codigo)
    if actor.acceso is not None:
        apuntar(db, actor, "imagen", document_id)
    db.commit()
    return _bytes_de_documento(db, document_id, a.organization_id)


# ── Portales: proveedor y cliente ────────────────────────────────────────────

def actor_de_proveedor(db: Session, user, escribir: bool = False) -> Actor:
    from app.services.proveedores import portal
    w, sub = portal.exigir(db, user, escribir=escribir)
    return Actor(org=sub.organization_id, tipo="proveedor", objeto_id=sub.id, bloqueo=f"proveedor:{sub.id}",
                 clave=f"proveedor:{sub.id}:{user.id}", nombre=w.name or sub.name, user=user,
                 idioma=getattr(user, "language", None))


def actor_de_cliente(cliente) -> Actor:
    if not getattr(cliente, "client_org_id", None) or not getattr(cliente, "organization_id", None):
        raise error(403, "aud_portal_sin_cliente")
    return Actor(org=cliente.organization_id, tipo="cliente", objeto_id=cliente.client_org_id,
                 bloqueo=f"cliente:{cliente.client_org_id}", clave=f"cliente:{cliente.client_org_id}:{cliente.id}",
                 nombre=cliente.full_name or "", idioma=getattr(cliente, "language", None))


def _del_portal(db: Session, actor: Actor, *, con_anuladas: bool = False):
    q = db.query(AudAuditoria).filter(AudAuditoria.organization_id == actor.org,
                                      AudAuditoria.origen == ORIGEN_MODULO,
                                      AudAuditoria.ejecutor_externo == actor.tipo,
                                      AudAuditoria.externo_objeto_id == actor.objeto_id)
    return q if con_anuladas else q.filter(AudAuditoria.estado != "anulada")


def portal_listar(db: Session, actor: Actor) -> list[dict]:
    filas = _del_portal(db, actor).order_by(AudAuditoria.fecha_prevista.desc().nullslast(),
                                            AudAuditoria.created_at.desc()).limit(200).all()
    return [{**resumen_externo(db, a), "permisos": _permisos(a, actor)} for a in filas]


def portal_auditoria(db: Session, actor: Actor, auditoria_id: str, *, con_anuladas: bool = False) -> AudAuditoria:
    """`con_anuladas` solo para guardar como copia lo hecho sin conexión (PENDIENTE 37)."""
    a = _del_portal(db, actor, con_anuladas=con_anuladas).filter(AudAuditoria.id == auditoria_id).first() \
        if auditoria_id else None
    if a is None:
        raise error(404, "no_encontrado", que="aud_auditoria")
    return a


def ficha_por_enlace(db: Session, actor: Actor, a: AudAuditoria) -> dict:
    """Ficha para el auditor externo por enlace: deja apuntada la consulta y la confirma (01-12-2026:
    la transacción, aquí y no en el endpoint)."""
    apuntar(db, actor, "auditoria", a.codigo)
    datos = ficha_externa(db, a, actor)
    db.commit()
    return datos


def portal_ficha(db: Session, actor: Actor, auditoria_id: str) -> dict:
    a = portal_auditoria(db, actor, auditoria_id)
    auditar_externo(db, actor, "VIEW", "auditoria", a.id, a.codigo)
    db.commit()
    return ficha_externa(db, a, actor)


# ── Asignar autoevaluaciones (auditorias.gestionar) ──────────────────────────

def _destino(db: Session, org: str, destino: str, objeto_id: str):
    """El proveedor o el cliente de la empresa (404 si es de otra o no existe)."""
    if destino == "proveedor":
        from app.models.enterprise import Subcontractor as Modelo
    elif destino == "cliente":
        from app.models.clients import Client as Modelo
    else:
        raise error(422, "aud_campo_no_valido", campo="destino")
    fila = db.get(Modelo, objeto_id) if objeto_id else None
    if fila is None or fila.organization_id != org:
        raise error(404, "no_encontrado", que=f"aud_{destino}")
    if destino == "proveedor" and ((fila.lifecycle_status or "active") == "offboarded" or fila.is_active is False):
        raise error(409, "aud_destino_inactivo")
    return fila


def contactos(db: Session, org: str, destino: str, objeto_id: str) -> list[dict]:
    """Quién responde en el portal: contactos del portal del proveedor (usuarios) o usuarios activos del cliente."""
    if destino == "proveedor":
        from app.models.enterprise import SubcontractorWorker
        from app.models.user import User
        salida = []
        for w in db.query(SubcontractorWorker).filter(SubcontractorWorker.organization_id == org,
                                                      SubcontractorWorker.subcontractor_id == objeto_id,
                                                      SubcontractorWorker.supplier_portal.is_(True)).all():
            if w.is_active is False or not w.user_id:
                continue
            u = db.get(User, w.user_id)
            if u is not None and u.organization_id == org and u.is_active is not False:
                salida.append({"tipo": "usuario", "id": u.id, "email": u.email or w.email,
                               "idioma": getattr(u, "language", None)})
        return salida
    from app.models.client_portal import ClientUser
    return [{"tipo": "cliente", "id": c.id, "email": c.email, "idioma": c.language}
            for c in db.query(ClientUser).filter(ClientUser.organization_id == org, ClientUser.client_org_id == objeto_id,
                                                 ClientUser.is_active.is_(True), ClientUser.archived_at.is_(None)).all()]


def destinos(db: Session, usuario, destino: str) -> list[dict]:
    """Proveedores o clientes a los que se puede asignar (con cuántos contactos del portal tienen)."""
    org = org_de(usuario)
    if destino == "proveedor":
        from app.models.enterprise import Subcontractor as Modelo
    elif destino == "cliente":
        from app.models.clients import Client as Modelo
    else:
        raise error(422, "aud_campo_no_valido", campo="destino")
    salida = []
    for f in db.query(Modelo).filter(Modelo.organization_id == org).order_by(Modelo.name).limit(MAX_LISTA_SIN_PAGINAR).all():
        if destino == "proveedor" and ((f.lifecycle_status or "active") == "offboarded" or f.is_active is False):
            continue
        salida.append({"id": f.id, "nombre": f.name, "contactos": len(contactos(db, org, destino, f.id))})
    return salida


def _nombre_del_destino(db: Session, a: AudAuditoria) -> Optional[str]:
    if a.ejecutor_externo == "proveedor":
        from app.models.enterprise import Subcontractor as Modelo
    elif a.ejecutor_externo == "cliente":
        from app.models.clients import Client as Modelo
    elif a.ejecutor_externo == "auditor":
        from app.models.certificaciones import CertAuditor as Modelo
    else:
        return None
    f = db.get(Modelo, a.externo_objeto_id) if a.externo_objeto_id else None
    if f is None or f.organization_id != a.organization_id:
        return None
    return getattr(f, "name", None) or getattr(f, "nombre", None)


def asignar_autoevaluaciones(db: Session, usuario, datos: dict) -> dict:
    """Una auditoría por proveedor o cliente con la versión publicada elegida; aviso y correo a sus contactos."""
    org = org_de(usuario)
    destino = datos.get("destino")
    if destino not in FAMILIAS_DE_PORTAL:
        raise error(422, "aud_campo_no_valido", campo="destino")
    ids = list(dict.fromkeys(x for x in (datos.get("ids") or []) if x))
    if not ids or len(ids) > 200:
        raise error(422, "aud_campo_no_valido", campo="ids")
    tipo = datos.get("tipo") or "autoevaluacion"
    base = {k: datos[k] for k in ("titulo", "plantilla_id", "version_id", "fecha_prevista", "ventana_hasta", "idioma",
                                  "responsable_id") if datos.get(k) is not None}
    creadas, sin_contactos = [], []
    for objeto_id in ids:
        fila = _destino(db, org, destino, objeto_id)
        amb = db.query(AudAmbito).filter(AudAmbito.organization_id == org, AudAmbito.objeto_tipo == destino,
                                         AudAmbito.objeto_id == objeto_id).first()
        a = ejecucion.nueva(db, usuario, {**base, "tipo": tipo, **({"ambito_id": amb.id} if amb else {})},
                            familias=FAMILIAS_DE_PORTAL[destino],
                            externo={"ejecutor": destino, "objeto_id": objeto_id})
        lista = contactos(db, org, destino, objeto_id)
        if not lista:
            sin_contactos.append(fila.name)
        for c in lista:
            _avisar_contacto(db, a, c)
        creadas.append({**ejecucion.resumen(db, a), "destino": fila.name, "contactos": len(lista)})
    db.commit()
    return {"creadas": creadas, "sin_contactos": sin_contactos}


def _avisar_contacto(db: Session, a: AudAuditoria, c: dict) -> None:
    """Aviso en su campana (la de la aplicación o la del portal) y correo, en el idioma de esa persona."""
    from app.services.textos_de_salida import texto
    from app.services.formato_regional import idioma_de_salida
    fecha = iso(a.ventana_hasta or a.fecha_prevista) or "—"
    if c["tipo"] == "usuario":
        avisar(db, c["id"], "autoevaluacion", a.codigo, a.id, "/supplier-portal?seccion=autoevaluaciones",
               fecha=fecha)
        url = _absoluta("/supplier-portal?seccion=autoevaluaciones")
        idioma = idioma_de_salida(db, user_id=c["id"], org_id=a.organization_id, preferido=c.get("idioma"))
    else:
        idioma = idioma_de_salida(db, org_id=a.organization_id, preferido=c.get("idioma"))
        try:
            from app.services.avisos_del_portal import avisar_al_cliente
            avisar_al_cliente(db, organization_id=a.organization_id, client_user_id=c["id"],
                              titulo=texto("aud.aviso.autoevaluacion", idioma, ref=a.codigo),
                              cuerpo=texto("aud.aviso.autoevaluacion_cuerpo", idioma, ref=a.codigo, fecha=fecha),
                              tipo="autoevaluacion", seccion=SECCION_DEL_PORTAL)
        except Exception:
            logger.warning("Auditorías: no se pudo avisar al cliente %s", c["id"], exc_info=True)
        url = _absoluta(f"/portal?seccion={SECCION_DEL_PORTAL}")
    if c.get("email"):
        _correo(db, a.organization_id, c["email"], idioma, "autoevaluacion", ref=a.codigo, url=url, fecha=fecha)


def listar_autoevaluaciones(db: Session, usuario, destino: Optional[str] = None) -> list[dict]:
    """Lo asignado fuera (proveedores, clientes y auditores por enlace), con el nombre del destinatario."""
    org = getattr(usuario, "organization_id", None)
    if not org:
        return []
    q = db.query(AudAuditoria).filter(AudAuditoria.organization_id == org, AudAuditoria.origen == ORIGEN_MODULO,
                                      AudAuditoria.ejecutor_externo.isnot(None))
    if destino:
        q = q.filter(AudAuditoria.ejecutor_externo == destino)
    gestiona = puede(db, usuario, "auditorias.gestionar")
    return [{**ejecucion.resumen(db, a), "destino": _nombre_del_destino(db, a)}
            for a in q.order_by(AudAuditoria.created_at.desc()).limit(500).all()
            if gestiona or participa(a, usuario.id)]


# ── Configuración de externos (auditorias.administrar) ───────────────────────

def ver_configuracion(db: Session, usuario) -> dict:
    c = config(db, org_de(usuario))
    return {k: (bool(getattr(c, k)) if r is None else int(getattr(c, k) or DEFECTOS[k]))
            for k, r in CAMPOS_DE_CONFIGURACION.items()}


def guardar_configuracion(db: Session, usuario, datos: dict) -> dict:
    org = org_de(usuario)
    c = config_para_guardar(db, org)
    antes = ver_configuracion(db, usuario)
    for k, rango in CAMPOS_DE_CONFIGURACION.items():
        if k not in datos or datos[k] is None:
            continue
        if rango is None:
            setattr(c, k, bool(datos[k]))
            continue
        try:
            v = int(datos[k])
        except (TypeError, ValueError) as exc:
            raise error(422, "aud_campo_no_valido", campo=k) from exc
        if not rango[0] <= v <= rango[1]:
            raise error(422, "aud_campo_no_valido", campo=k)
        setattr(c, k, v)
    c.updated_por = usuario.id
    db.flush()
    auditar(db, usuario, "UPDATE", "configuracion", c.id, "externos", antes=antes,
            despues=ver_configuracion(db, usuario))
    db.commit()
    return ver_configuracion(db, usuario)


# ── Correo (sistema común) ───────────────────────────────────────────────────

def _absoluta(ruta: str) -> str:
    from app.core.config import settings
    return f"{(getattr(settings, 'FRONTEND_URL', '') or '').rstrip('/')}{ruta}"


def _correo(db: Session, org: str, para: str, idioma: Optional[str], clave: str, **params) -> None:
    """Correo por la puerta común (`notification_service`, encolable) con el texto en el idioma del destinatario
    (`aud.correo.<clave>_asunto` / `_cuerpo`, 8 idiomas). No rompe el flujo si falla."""
    try:
        from html import escape
        from app.core.segundo_plano import encolar
        from app.services.formato_regional import idioma_de_salida
        from app.services.notification_service import send_email_notification
        from app.services.textos_de_salida import nombre_de_marca, texto as texto_de_salida
        idioma = idioma_de_salida(db, org_id=org, preferido=idioma)
        marca = nombre_de_marca(db, org)
        seguros = {k: escape(str(v)) for k, v in params.items()}
        asunto = texto_de_salida(f"aud.correo.{clave}_asunto", idioma, marca=marca, **params)
        cuerpo = texto_de_salida(f"aud.correo.{clave}_cuerpo", idioma, marca=escape(marca), **seguros)
        encolar(send_email_notification, para, asunto, cuerpo, _organizacion=org, _sesion=db)
    except Exception:
        logger.warning("Auditorías: correo %s no enviado (org=%s)", clave, org, exc_info=True)


# ── RGPD de externos (los llama `cab_service/gdpr.py`) ───────────────────────

def _claves_de(prefijos: list[str]):
    from sqlalchemy import or_
    return lambda col: or_(*[empieza_por(col, p) for p in prefijos])


def copia_de_ips(db: Session, org: str, prefijos: list[str]) -> list[dict]:
    from app.services.ip_de_accesos_externos import copia
    return copia(db, org, prefijos)


def copia_rgpd(db: Session, prefijos: list[str], org: str) -> dict:
    """Lo que un externo respondió y subió (por su clave: `auditor:<id>`, `cliente:<cliente>:<persona>`…)."""
    from app.models.auditorias import AudRespuesta
    if not prefijos:
        return {}
    filtro = _claves_de(prefijos)
    respuestas = db.query(AudRespuesta).filter(AudRespuesta.organization_id == org,
                                               filtro(AudRespuesta.respondida_por_externo)).limit(MAX_EXPORTACION_POR_PETICION).all()
    evid = db.query(AudEvidencia).filter(AudEvidencia.organization_id == org,
                                         filtro(AudEvidencia.subida_por_externo)).limit(MAX_EXPORTACION_POR_PETICION).all()
    return {"audit_external_answers": [{"auditoria_id": r.auditoria_id, "pregunta": r.pregunta_clave,
                                        "valor": r.valor, "na": r.na, "comentario": r.comentario,
                                        "respondida_en": iso(r.respondida_en)} for r in respuestas],
            "audit_external_evidence": [{"auditoria_id": e.auditoria_id, "tipo": e.tipo,
                                         "document_id": e.document_id, "tomada_en": iso(e.tomada_en)}
                                        for e in evid],
            # 01-12-2026 (migración 260): la IP de sus consultas por enlace (auditorías y certificaciones).
            "audit_external_access_ips": copia_de_ips(db, org, prefijos),
            # PENDIENTE 37 (migración 274): lo que hizo sin conexión y quedó como copia (respuestas, evidencias con
            # su ubicación, dispositivo, captura y recepción).
            "audit_external_offline_copies": _copias_de(db, org, filtro)}


def _copias_de(db: Session, org: str, filtro) -> list[dict]:
    from app.models.auditorias import AudCopiaSinConexion
    return [{"auditoria_id": c.auditoria_id, "dispositivo": c.dispositivo, "motivo": c.motivo,
             "respuestas": c.respuestas or [], "evidencias": c.evidencias or [], "estado": c.estado,
             "capturado_desde": iso(c.capturado_desde), "capturado_hasta": iso(c.capturado_hasta),
             "recibida_en": iso(c.recibida_en)}
            for c in db.query(AudCopiaSinConexion).filter(AudCopiaSinConexion.organization_id == org,
                                                          filtro(AudCopiaSinConexion.externo)).limit(MAX_EXPORTACION_POR_PETICION).all()]


def suprimir_rgpd(db: Session, prefijos: list[str], org: str) -> dict:
    """Seudonimiza quién fue (la clave del externo) en respuestas, evidencias y bloqueos, salvo bloqueo legal. Lo
    respondido, las fotos y las firmas se conservan como registro de la empresa (art. 17.3.b/e). No confirma."""
    from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
    from app.models.auditorias import AudRespuesta
    informe = {"respuestas": 0, "evidencias": 0, "auditorias": 0, "held": 0}
    if not prefijos:
        return informe
    filtro = _claves_de(prefijos)
    bloqueos = bloqueos_activos(db, org)
    seudonimo = f"suprimido:{secrets.token_hex(6)}"
    for e in db.query(AudEvidencia).filter(AudEvidencia.organization_id == org,
                                           filtro(AudEvidencia.subida_por_externo)).all():
        if _bloqueo_de("auditoria_evidencias", e, bloqueos) is not None:
            informe["held"] += 1
            continue
        e.subida_por_externo, e.ubicacion = seudonimo, None
        informe["evidencias"] += 1
    for r in db.query(AudRespuesta).filter(AudRespuesta.organization_id == org,
                                           filtro(AudRespuesta.respondida_por_externo)).all():
        r.respondida_por_externo = seudonimo
        informe["respuestas"] += 1
    for a in db.query(AudAuditoria).filter(AudAuditoria.organization_id == org,
                                           filtro(AudAuditoria.bloqueada_por_externo)).all():
        if _bloqueo_de("auditorias", a, bloqueos) is not None:
            informe["held"] += 1
            continue
        a.bloqueada_por_externo, a.dispositivo = seudonimo, None
        informe["auditorias"] += 1
    # PENDIENTE 37 (migración 274): sus copias sin conexión: fuera quién, el dispositivo y la ubicación de las
    # evidencias (salvo bloqueo legal `auditoria_copias_sin_conexion`); las respuestas se conservan como registro.
    from app.models.auditorias import AudCopiaSinConexion
    informe["copias_sin_conexion"] = 0
    for c in db.query(AudCopiaSinConexion).filter(AudCopiaSinConexion.organization_id == org,
                                                  filtro(AudCopiaSinConexion.externo)).all():
        if _bloqueo_de("auditoria_copias_sin_conexion", c, bloqueos) is not None:
            informe["held"] += 1
            continue
        c.externo, c.dispositivo = seudonimo, None
        c.evidencias = [{**x, "ubicacion": None} for x in (c.evidencias or [])] or None
        informe["copias_sin_conexion"] += 1
    # 01-12-2026 (migración 260): la IP de sus consultas por enlace se borra (salvo bloqueo legal); la cadena
    # solo guarda su referencia y su huella (docs/seguridad/ip_de_accesos_externos.md).
    from app.services.ip_de_accesos_externos import suprimir as suprimir_ips
    informe["ips_de_consultas"] = suprimir_ips(db, org, prefijos)
    return informe


def prefijos_de(db: Session, org: str, *, cuentas_del_portal: Optional[list] = None,
                email: Optional[str] = None) -> list[str]:
    """Las claves de externo de una persona: sus cuentas del portal de clientes y su ficha de auditor externo."""
    from app.models.client_portal import ClientUser
    salida = []
    for cid in cuentas_del_portal or []:
        c = db.get(ClientUser, cid)
        if c is not None and c.organization_id == org and c.client_org_id:
            salida.append(f"cliente:{c.client_org_id}:{c.id}")
    if email:
        from app.services.certificaciones.rgpd import auditores_por_email
        salida += [f"auditor:{a.id}" for a in auditores_por_email(db, email, org)]
    return salida

