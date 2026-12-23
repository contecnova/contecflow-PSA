"""Derecho de supresión: borrar los datos personales de una persona (revisión 2026-11).

Medido antes: había dos borrados distintos —`bi_gdpr_service.execute_erasure`
(Gobierno del dato) y `cab_service._gdpr_erase_user` (Enterprise)— y ninguno
tocaba las copias del nombre o del correo en otras tablas, ni las credenciales,
ni el almacén analítico. El de Enterprise además guardaba el correo original en
la propia solicitud.

Uno solo, y genérico (sin lista de tablas a mano):

1. La ficha de `users`: correo y usuario seudónimos, nombre «[ERASED]», el resto
   de datos de contacto vacíos, desactivada y sin contraseña. El `id` se queda:
   horas, gastos y facturas siguen cuadrando, ya sin nadie identificable.
2. Cualquier columna de texto de cualquier tabla cuyo valor sea EXACTAMENTE su
   correo, su nombre completo o su usuario (de las empresas a las que pertenece),
   menos `audit_logs`: es la evidencia encadenada y reescribirla rompe la cadena.
3. Sus credenciales: las filas suyas de las tablas de sesiones, MFA, passkeys,
   tokens, claves de API y suscripciones push.
4. `dim_user` del almacén analítico. Si no se puede, el informe lo dice.

Segunda auditoría 2026-11:

- `audit_logs` queda fuera A PROPÓSITO (RGPD art. 17.3.b/e: obligación legal y
  defensa de reclamaciones; además `user_name` entra en la huella encadenada y
  reescribirlo rompería la cadena de la empresa). Es una decisión, no un olvido.
- Bloqueo legal: si hay un bloqueo legal activo sobre la persona (un
  `LegalHold` de alguna de sus empresas cuyo valor es su id, su correo o su
  `usuario), la supresión se rechaza con 409 y la lista de casos, ANTES de
  reescribir nada (`exigir_sin_bloqueo_legal`).

Auditoría 2026-11-22 (A-RZ1), corregido el 23-11-2026:

- **Ámbito obligatorio.** Solo se tocan filas de las empresas de la persona:
  tablas con `organization_id` u `org_id` y, en ellas, solo las de sus
  empresas. Antes se incluían las filas con empresa NULL, las tablas `org_id`
  se reescribían en toda la base y, si la persona no tenía empresa, el ámbito
  era la base entera. Sin empresas, no se reescribe ninguna copia.
- **Lista blanca de columnas de identidad.** El correo se busca en cualquier
  columna de texto (es inequívoco); el nombre y el usuario, solo en columnas
  de identidad (`_COLUMNAS_DE_IDENTIDAD`: nombre, autor, solicitante...). Antes
  un «Juan García» homónimo o una etiqueta igual al nombre se borraban.
- **Seudónimo con clave.** HMAC-SHA256 con `SECRET_KEY` en vez de
  `sha256(correo)[:16]`, que se revertía con un diccionario de correos.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import re

from sqlalchemy import String, Text, delete, update
from sqlalchemy.orm import Session
from app.core.codigos_de_error import error
from app.db.base import Base
from app.db.session import sin_filtro_de_tenant
from app.services.auditorias import rgpd as rgpd_auditorias

logger = logging.getLogger(__name__)

BORRADO = "[ERASED]"
# 23-11-2026: también el historial de contraseñas y los dispositivos de confianza.
# 29-11-2026 (multitenant §6.2): y su vínculo con el bot de Teams (aadObjectId) y sus códigos.
_CREDENCIALES = re.compile(r"mfa|passkey|webauthn|oauth_token|api_key|user_session|push_subscription|refresh_token"
                           r"|password_history|trusted_device|vinculos_de_bot|codigos_de_verificacion")

#: Columnas donde una copia del NOMBRE o del USUARIO es la persona y no un
#: texto que coincide por casualidad (23-11-2026, A-RZ1).
_COLUMNAS_DE_IDENTIDAD = re.compile(
    r"(^|_)(name|nombre|full_name|username|user_name|author|autor|owner|requester|solicitante|"
    r"assignee|asignado|reporter|creator|created_by|updated_by|approver|aprobador|reviewer|"
    r"contact|contacto|employee|empleado|participant|participante|speaker|attendee|signer|"
    r"firmante|sender|remitente|recipient|destinatario|actor|by)($|_)", re.I)

#: Columnas de empresa por las que se acota (las 11 tablas `org_id` incluidas).
_COLUMNAS_DE_EMPRESA = ("organization_id", "org_id")


def _seudonimo(valor: str) -> str:
    """Seudónimo estable y NO reversible sin la clave del despliegue."""
    from app.core.config import settings
    clave = (getattr(settings, "SECRET_KEY", "") or "").encode()
    return hmac.new(clave, (valor or "").encode(), hashlib.sha256).hexdigest()[:16]


def _empresas_de(db: Session, user) -> set:
    empresas = {user.organization_id} if user.organization_id else set()
    try:
        from app.services.entrada_service import organizaciones_del_usuario
        empresas |= {o.id for o in organizaciones_del_usuario(db, user)}
    except Exception:   # sin membresías: su empresa de ficha
        logger.debug("sin membresías para %s", user.id, exc_info=True)
    return empresas


def bloqueos_de_la_persona(db: Session, user) -> list:
    """Bloqueos legales activos, en sus empresas, cuyo valor la identifica (id, correo o usuario)."""
    # import tardío: ciclo con app.db.bloqueo_legal
    from app.db.bloqueo_legal import bloqueos_activos
    valores = {str(v) for v in (user.id, user.email, user.username) if v}
    return [b for org in sorted(_empresas_de(db, user)) for b in bloqueos_activos(db, org)
            if b.value in valores]


def exigir_sin_bloqueo_legal(db: Session, user) -> None:
    """409 con los casos si la persona está bajo bloqueo legal: no se suprime nada."""
    casos = sorted({b.case_reference for b in bloqueos_de_la_persona(db, user)})
    if casos:
        raise error(409, "bloqueo_legal_no_suprimible", casos=", ".join(casos),
                    detail="La persona está bajo bloqueo legal y no se puede suprimir: " + ", ".join(casos))


def _suprimir_en_modulos(db: Session, user) -> dict:
    """Supresión propia de cada módulo, ANTES de seudonimizar la ficha (buscan el correo original).

    Devuelve lo que informa cada uno, con las claves del informe de `suprimir_persona`.
    """
    # 19-11-2026: en las reuniones también se tacha lo que DIJO (no es una copia
    # exacta de su nombre) y se borra el audio. Antes de seudonimizar el correo,
    # que es lo que identifica su participación.
    # import tardío: ciclo con app.services.reuniones.rgpd
    from app.services.reuniones import rgpd as rgpd_reuniones
    reuniones = rgpd_reuniones.suprimir(db, None, user_id=user.id, email=user.email)
    # Migracion 202: sus cuadernos («Mi cuaderno») se borran enteros (páginas, adjuntos,
    # dibujos, audios e instantáneas) y se quita lo compartido con ella (docs/CUADERNO.md).
    # import tardío: ciclo con app.services.cuaderno.rgpd
    from app.services.cuaderno import rgpd as rgpd_cuaderno
    cuadernos = rgpd_cuaderno.suprimir(db, None, user.id)
    # (Migracion 207: las conversaciones de Ask-the-Data se migraron al motor en la 215 y sus
    # tablas se borran en la 218; las cubre `rgpd_analitica` de abajo.)
    # Migracion 215: sus conversaciones, preguntas y valoraciones del motor analitico (lo que
    # esta bajo bloqueo legal se queda anonimizado; docs/MOTOR_ANALITICO.md §7).
    # import tardío: ciclo con app.services.analitica.gobierno.rgpd
    from app.services.analitica.gobierno import rgpd as rgpd_analitica
    analitica = rgpd_analitica.suprimir(db, user)
    # Migracion 224: sus preguntas a los documentos (lo bloqueado se queda anonimizado); los
    # fragmentos de documentos son de la empresa y se quedan (docs/DOCUMENTOS.md §21).
    # import tardío: ciclo con app.services.conocimiento.rgpd
    from app.services.conocimiento import rgpd as rgpd_conocimiento
    conocimiento = rgpd_conocimiento.suprimir(db, user)
    # Migracion 225: ubicaciones de sus evidencias y auditorias (D8) y su id en los equipos; lo
    # auditado, fotos y firmas se conservan (registro de la empresa; docs/AUDITORIAS.md §6).
    auditorias = rgpd_auditorias.suprimir(db, user)
    # 30-11-2026 (F5b del motor analitico): sus comentarios de panel se tachan y sus reacciones se
    # quitan (tabla y JSON en ajustes); antes de seudonimizar la ficha (docs/MOTOR_ANALITICO.md §17.6).
    # import tardío: ciclo con app.services.bi_collaboration_service
    from app.services.bi_collaboration_service import rgpd as rgpd_paneles
    paneles = rgpd_paneles.suprimir(db, user)
    # Migracion 204: datos personales en las variables de los procesos BPM (las
    # marcadas `personal` de lo que arrancó y cualquier valor que sea su correo,
    # nombre, usuario o id); se salta lo que está bajo bloqueo legal. Antes de
    # seudonimizar la ficha: el correo original es lo que se busca.
    from app.services import bpmn_gobierno
    procesos_bpm = bpmn_gobierno.suprimir(db, user)
    # Migracion 206: su id en la lista JSON de participantes de las PIR (no es
    # clave ajena) y su nombre en la satisfaccion; antes de seudonimizar la ficha.
    # import tardío: ciclo con app.services.pir.rgpd
    from app.services.pir import rgpd as rgpd_pir
    pir = rgpd_pir.suprimir(db, user)
    # Migracion 200: sus llamadas al agente de voz (por la huella de su telefono),
    # antes de borrar el telefono de la ficha. El bloqueo legal ya se comprobo.
    # import tardío: ciclo con app.services.service_desk.voice_agent_service
    from app.services.service_desk.voice_agent_service import suprimir_rgpd as suprimir_voz
    voz = 0
    for org in sorted(_empresas_de(db, user)):
        voz += suprimir_voz(db, getattr(user, "phone", None), org)
    return {"reuniones": reuniones, "sesiones_de_voz": voz, "cuadernos": cuadernos,
            "procesos_bpm": procesos_bpm, "pir": pir, "analitica": analitica,
            "conocimiento": conocimiento, "auditorias": auditorias, "paneles_bi": paneles}


def _valores_a_reescribir(user) -> tuple[dict, set]:
    """Copias a buscar → su sustituto, y cuáles solo cuentan en columnas de identidad (nombre y usuario)."""
    originales = {}
    if user.email:
        originales[user.email] = _seudonimo(user.email) + "@erased.invalid"
    de_identidad = set()
    for v in (user.full_name, user.username):
        if v and len(v.strip()) >= 3 and v not in originales:
            originales[v] = BORRADO
            de_identidad.add(v)
    return originales, de_identidad


def _seudonimizar_ficha(db: Session, user, originales: dict) -> None:
    """1. La ficha: correo y usuario seudónimos, nombre borrado, contacto vacío, sin acceso ni MFA."""
    user.email = originales.get(user.email) or f"{_seudonimo(user.id)}@erased.invalid"
    user.username = f"deleted_{_seudonimo(user.id)}"
    user.full_name = BORRADO
    for campo in ("first_name", "last_name", "phone", "avatar_url", "job_title", "bio", "linkedin_url"):
        if hasattr(user, campo):
            setattr(user, campo, None)
    user.is_active = False
    if hasattr(user, "hashed_password"):
        user.hashed_password = None
    # Su segundo factor: el secreto TOTP vive en la ficha (auditoria 2026-11).
    user.mfa_secret = None
    user.mfa_enabled = False
    # PENDIENTE 63 [M4]: el vínculo con la identidad del proveedor SSO (sub) identifica a la persona.
    user.sso_subject = None
    user.sso_provider = None
    db.flush()


def _borrar_credenciales(db: Session, nombre: str, tabla, user, informe: dict) -> None:
    """3. Credenciales: se borran sus filas de la tabla."""
    n = db.execute(delete(tabla).where(tabla.columns["user_id"] == user.id)).rowcount
    if n:
        informe["credenciales"][nombre] = n


def _reescribir_columna(db: Session, nombre: str, tabla, c, ambito, originales: dict, de_identidad: set,
                        informe: dict) -> None:
    """Sustituye en la columna `c` (solo filas de `ambito`) cada copia exacta de sus valores originales."""
    largo = getattr(c.type, "length", None)
    for original, nuevo in originales.items():
        if original in de_identidad and not _COLUMNAS_DE_IDENTIDAD.search(c.name):
            continue
        if largo and len(original) > largo:
            continue
        valor = nuevo if not largo or len(nuevo) <= largo else BORRADO[:largo]
        cond = (c == original) & ambito
        n = db.execute(update(tabla).where(cond).values({c.name: valor})).rowcount
        if n:
            informe["tablas"][f"{nombre}.{c.name}"] = informe["tablas"].get(f"{nombre}.{c.name}", 0) + n


def _reescribir_copias(db: Session, nombre: str, tabla, originales: dict, de_identidad: set, empresas: set,
                       informe: dict) -> None:
    """2. Copias exactas de su correo, nombre o usuario, SOLO en filas de sus empresas (ámbito obligatorio)."""
    cols = tabla.columns
    textos = [c for c in cols if isinstance(c.type, (String, Text)) and not c.primary_key and not c.foreign_keys]
    if not textos or not originales or not empresas:
        return
    columna_empresa = next((cols[n] for n in _COLUMNAS_DE_EMPRESA if n in cols), None)
    if columna_empresa is None:
        return   # sin columna de empresa no hay ámbito: no se toca
    ambito = columna_empresa.in_(sorted(empresas))
    for c in textos:
        if c.name not in _COLUMNAS_DE_EMPRESA:
            _reescribir_columna(db, nombre, tabla, c, ambito, originales, de_identidad, informe)


def _pedir_recarga_del_almacen(user, empresas: set, informe: dict) -> None:
    """4. Almacén analítico: el DuckDB POR EMPRESA del motor (el compartido se retiró en la F4).

    Cada empresa en la que estaba se recarga entera en segundo plano, para que su nombre no
    quede en el fichero hasta la próxima carga completa.
    """
    try:
        from app.core.segundo_plano import encolar
        from app.services.analitica.motor.almacen import cargar_empresa
        for org in empresas or [getattr(user, "organization_id", None)]:
            if org:
                encolar(cargar_empresa, org_id=org, completa=True, _organizacion=org)
        informe["almacen"] = "carga completa pedida"
    except Exception as exc:
        informe["almacen"] = f"NO se pudo pedir la recarga ({type(exc).__name__}); sale en la próxima carga completa"
        logger.warning("supresión de %s: no se pudo pedir la recarga del almacén", user.id, exc_info=True)


def suprimir_persona(db: Session, user) -> dict:
    """Borra los datos personales de `user`. Devuelve qué se tocó, tabla a tabla. No hace commit.

    Bajo bloqueo legal activo lanza 409 sin tocar nada.
    """

    exigir_sin_bloqueo_legal(db, user)
    de_modulos = _suprimir_en_modulos(db, user)
    originales, de_identidad = _valores_a_reescribir(user)
    empresas = _empresas_de(db, user)

    informe: dict = {"user_id": user.id, "tablas": {}, "credenciales": {}, "almacen": None, **de_modulos}
    # PENDIENTE 25 (06-12-2026): sus copias dentro de los bloques JSON de BI (`app_settings` `bi.*`: uso de
    # Microsoft 365 por persona, datos de conectores, versiones, envíos), con los mismos seudónimos; antes de
    # seudonimizar la ficha (se busca el correo original).
    from app.services import bi_datos_personales
    informe["bloques_bi"] = bi_datos_personales.suprimir(db, user, empresas, originales)
    # PENDIENTE 27 (06-12-2026): su nombre en los documentos del expediente de demanda (ahora en `metadatos`).
    # import tardío: ciclo con app.services.demanda.documentos
    from app.services.demanda import documentos as documentos_de_demanda
    informe["documentos_de_demanda"] = documentos_de_demanda.suprimir(
        db, empresas, {v: originales[v] for v in de_identidad})
    _seudonimizar_ficha(db, user, originales)

    with sin_filtro_de_tenant(db):
        for nombre, tabla in Base.metadata.tables.items():
            # Revisión GRC 2026-11b: `audit_logs` es la evidencia encadenada
            # (app/db/cadena_auditoria.py) y `user_name` entra en la huella:
            # reescribirlo rompía la cadena de la empresa y el informe de
            # cumplimiento pasaba a «attention». Se conserva, como en la
            # retención (RGPD art. 17.3.b/e: obligación legal y defensa).
            if nombre in ("users", "audit_logs"):
                continue
            if "user_id" in tabla.columns and _CREDENCIALES.search(nombre):
                _borrar_credenciales(db, nombre, tabla, user, informe)
            else:
                _reescribir_copias(db, nombre, tabla, originales, de_identidad, empresas, informe)
    _pedir_recarga_del_almacen(user, empresas, informe)
    return informe
