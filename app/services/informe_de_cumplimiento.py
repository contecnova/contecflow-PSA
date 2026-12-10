"""Informe de evidencias de cumplimiento, medido sobre el sistema vivo (revisión 2026-11).

Lo que ya tenía el gestor documental: un documento para entregar a un
auditor (ISO 27001, SOC 2, ENS) que no se rellena a mano. Cada control se MIDE
en el momento sobre los datos de la empresa y dice de dónde sale la cifra.

Estados:
- `pass`: medido y cumple;
- `attention`: medido y no cumple (o cumple a medias);
- `info`: medido, sin umbral que aplicar (es contexto para el auditor);
- `not_measurable`: la aplicación no lo puede ver (p. ej. las copias de
  seguridad, que se hacen fuera). Se dice en vez de inventarlo.

Los umbrales son ajustes de la empresa (grupo `audit`):
`COMPLIANCE_STALE_ACCOUNT_DAYS`, `COMPLIANCE_GDPR_MAX_DAYS`,
`COMPLIANCE_MFA_MIN_COVERAGE_PCT` y `COMPLIANCE_MIN_PASSWORD_LENGTH`.

El informe se firma con la misma clave Ed25519 que la exportación del registro
de auditoría (`cadena_auditoria`): el auditor comprueba la firma con la clave
pública, y la cabeza de la cadena va dentro.
"""
from __future__ import annotations
import logging

import base64
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from app.services.textos_de_salida import texto


def _control(id_: str, estado: str, medido: dict, fuente: str, marcos: tuple[str, ...]) -> dict:
    return {"id": id_, "status": estado, "measured": medido, "source": fuente, "frameworks": list(marcos)}


def _umbral(db, clave: str, org) -> float:
    from app.core.config import settings
    from app.services.settings_service import get_runtime_float
    valor = get_runtime_float(db, clave, org)
    return float(valor if valor is not None else getattr(settings, clave))


def _ajuste_general(db, clave: str, org):
    from app.models.settings import AppSetting
    filas = db.query(AppSetting).filter(AppSetting.key == clave,
                                        (AppSetting.organization_id == org) | AppSetting.organization_id.is_(None)).all()
    propia = next((f for f in filas if f.organization_id == org), None)
    return (propia or (filas[0] if filas else None)).value if filas else None


def generar(db, org: str) -> dict:
    from app.core.config import settings
    from app.db.session import con_empresa
    from app.models.bookings import ApiKey
    from app.models.billing_reports import SodViolation
    from app.models.cab import GDPRRequest, GDPRRequestStatus
    from app.models.enterprise import SSOConfig
    from app.models.mfa import Organization, WebAuthnCredential
    from app.models.user import User, UserRole
    from app.services import ai_provider_service
    from app.services.settings_service import get_runtime_bool, get_runtime_int

    ahora = datetime.now(timezone.utc)
    controles: list[dict] = []
    # PENDIENTE 57 (09-12-2026): en la empresa del informe (`con_empresa`), no sin filtro. Los controles de
    # una docena de módulos corrían sin filtro de empresa: los que no acotaban a mano (turnos, festivos y
    # sedes del horario efectivo, que usa el control de horas extra) mezclaban filas de otras empresas.
    with con_empresa(db, org):
        empresa = db.get(Organization, org)
        # Revisión GRC 2026-11b: con varias empresas por usuario, sus miembros
        # son los de su ficha y los que tienen pertenencia (el mismo criterio
        # que el filtro de tenant); antes sólo contaban los de su ficha.
        from app.db.session import _miembros_de
        activos = db.query(User).filter(_miembros_de(User, org), User.is_active.is_(True))
        n_activos = activos.count()

        # ── Acceso ──────────────────────────────────────────────────────────
        exige = bool(getattr(empresa, "require_mfa", False))
        controles.append(_control("mfa_required", "pass" if exige else "attention", {"require_mfa": exige},
                                  "organizations.require_mfa", ("ISO27001 A.8.5", "SOC2 CC6.1", "ENS op.acc.5")))
        ids = [u for (u,) in activos.with_entities(User.id)]
        # Auditoria 2026-11: lo que exige el login (auth_core._segundo_factor_o_sesion):
        # `users.mfa_enabled` con `users.mfa_secret`, o una passkey activa. Antes se
        # contaba `mfa_configs`, el segundo sistema TOTP que el login no miraba.
        con_totp = {u for (u,) in activos.filter(User.mfa_enabled.is_(True), User.mfa_secret.isnot(None))
                    .with_entities(User.id)}
        con_llave = {u for (u,) in db.query(WebAuthnCredential.user_id).filter(
            WebAuthnCredential.user_id.in_(ids), WebAuthnCredential.is_active.is_(True)).distinct()} if ids else set()
        cubiertos = len(con_totp | con_llave)
        pct = round(100 * cubiertos / n_activos, 1) if n_activos else 0.0
        minimo = _umbral(db, "COMPLIANCE_MFA_MIN_COVERAGE_PCT", org)
        controles.append(_control("mfa_coverage", "pass" if n_activos and pct >= minimo else "attention",
                                  {"active_users": n_activos, "with_second_factor": cubiertos, "pct": pct,
                                   "totp": len(con_totp), "passkey": len(con_llave), "min_pct": minimo},
                                  "users.mfa_enabled + users.mfa_secret (TOTP) y webauthn_credentials activas, usuarios activos",
                                  ("ISO27001 A.8.5", "SOC2 CC6.1")))
        sso = db.query(SSOConfig).filter(SSOConfig.organization_id == org, SSOConfig.is_active.is_(True),
                                         SSOConfig.is_deleted.is_(False)).count()
        controles.append(_control("sso", "info", {"active_providers": sso}, "sso_configs", ("ISO27001 A.5.16",)))
        # Segunda auditoría 2026-11: la política SSO de la empresa. Un proveedor
        # activo que da de alta usuarios sin limitar dominios deja entrar a
        # cualquiera con cuenta en ese IdP: eso pide atención.
        proveedores = db.query(SSOConfig).filter(SSOConfig.organization_id == org, SSOConfig.is_active.is_(True),
                                                 SSOConfig.is_deleted.is_(False)).all()
        dominios = sorted({d.strip().lower() for p in proveedores for d in (p.allowed_domains or "").split(",")
                           if d.strip()})
        abiertos = [p.name or getattr(p.provider, "value", p.provider) for p in proveedores
                    if p.auto_create_users and not (p.allowed_domains or "").strip()]
        controles.append(_control(
            "sso_policy", "info" if not proveedores else ("attention" if abiertos else "pass"),
            {"sso_configured": bool(proveedores), "require_mfa": exige, "allowed_domains": dominios,
             "providers_auto_create_without_domains": abiertos},
            "sso_configs activas (allowed_domains, auto_create_users) + organizations.require_mfa",
            ("ISO27001 A.5.16", "ISO27001 A.8.5", "SOC2 CC6.1")))
        # Segunda auditoría 2026-11: cambiar o restablecer la contraseña revoca
        # los refrescos (auth_service.revocar_sesiones_del_usuario, llamado por
        # `POST /auth/change-password` y `complete_password_reset`). Es un
        # control del código; la cifra es la evidencia de uso en la empresa.
        from app.models.sessions import UserSession
        from app.services.auth_service import tokens_y_cookies as _tokens
        mecanismo = hasattr(_tokens, "revocar_sesiones_del_usuario")
        revocadas = db.query(UserSession).filter(
            UserSession.user_id.in_(ids or [""]),
            UserSession.revoke_reason.in_(("password_change", "password_reset"))).count()
        # M99 (auditoría 22-11-2026): «pass» solo con EVIDENCIA de uso (sesiones
        # revocadas de verdad); que la función exista (`hasattr`) era tautológico.
        controles.append(_control("session_revocation",
                                  "attention" if not mecanismo else ("pass" if revocadas else "info"),
                                  {"on_password_change": mecanismo, "on_password_reset": mecanismo,
                                   "sessions_revoked_by_password_events": revocadas},
                                  "auth_service.revocar_sesiones_del_usuario + user_sessions.revoke_reason",
                                  ("ISO27001 A.8.5", "SOC2 CC6.1", "ENS op.acc.5")))
        longitud = int(get_runtime_int(db, "MIN_PASSWORD_LENGTH", org) or settings.MIN_PASSWORD_LENGTH)
        exigida = int(_umbral(db, "COMPLIANCE_MIN_PASSWORD_LENGTH", org))
        controles.append(_control("password_policy", "pass" if longitud >= exigida else "attention",
                                  {"min_length": longitud, "required": exigida}, "ajuste MIN_PASSWORD_LENGTH",
                                  ("ISO27001 A.5.17", "ENS op.acc.5")))
        inactividad = str(_ajuste_general(db, "idle_timeout_enabled", org) or "false").lower() == "true"
        controles.append(_control("idle_logout", "pass" if inactividad else "attention",
                                  {"enabled": inactividad,
                                   "minutes": _ajuste_general(db, "idle_timeout_minutes", org)},
                                  "app_settings idle_timeout_*", ("ISO27001 A.8.5", "ENS op.acc.6")))

        # ── Cuentas y privilegios ───────────────────────────────────────────
        admins = activos.filter(User.role == UserRole.admin).count()
        controles.append(_control("admins", "info", {"active_admins": admins, "active_users": n_activos},
                                  "users.role = admin", ("ISO27001 A.8.2", "SOC2 CC6.3")))
        dias = int(_umbral(db, "COMPLIANCE_STALE_ACCOUNT_DAYS", org))
        limite = ahora - timedelta(days=dias)
        dormidas = activos.filter((User.last_login.is_(None)) | (User.last_login < limite)).count()
        controles.append(_control("stale_accounts", "pass" if dormidas == 0 else "attention",
                                  {"active_without_login_in_days": dormidas, "days": dias},
                                  "users.last_login de los activos", ("ISO27001 A.5.18", "SOC2 CC6.2")))
        claves = db.query(ApiKey).filter(ApiKey.organization_id == org, ApiKey.is_active.is_(True))
        sin_caducidad = claves.filter(ApiKey.expires_at.is_(None)).count()
        controles.append(_control("api_keys", "pass" if sin_caducidad == 0 else "attention",
                                  {"active": claves.count(), "without_expiry": sin_caducidad},
                                  "api_keys activas", ("ISO27001 A.5.17", "SOC2 CC6.1")))
        sod = db.query(SodViolation).filter(SodViolation.organization_id == org,
                                            SodViolation.resolved.is_(False)).count()
        controles.append(_control("sod_open", "pass" if sod == 0 else "attention", {"open_violations": sod},
                                  "grc_sod_violations sin resolver", ("SOC2 CC6.3", "ISO27001 A.5.3")))

        # ── Registro y datos ────────────────────────────────────────────────
        # PENDIENTE 71 (10-12-2026, DECISIONES §11): hasta el punto de control de la verificación completa
        # programada (beat) y el tramo nuevo ahora; sin punto de control, entera como antes.
        from app.services.punto_de_control_de_la_cadena import para_el_informe as _cadena_para_el_informe
        cadena = _cadena_para_el_informe(db, org)
        controles.append(_control("audit_chain", "pass" if cadena["ok"] and cadena["rows_checked"] else "attention",
                                  {k: cadena[k] for k in ("ok", "rows_checked", "rows_verified_now", "breaks_total",
                                                          "head", "mode", "checkpoint", "evidence")},
                                  "audit_logs: punto de control de la verificación completa programada "
                                  "(audit_chain_checkpoints) + tramo nuevo verificado ahora"
                                  if cadena["mode"] == "incremental" else "audit_logs, cadena verificada entera ahora",
                                  ("ISO27001 A.8.15", "SOC2 CC7.2", "ENS op.exp.8")))
        try:
            from app.db import rls
            aislamiento = rls.estado(db.connection())
        except Exception as e:   # se informa, no se inventa
            logging.getLogger(__name__).debug("generar: excepcion ignorada", exc_info=True)
            aislamiento = {"armed": False, "reason": texto("cumplimiento.no_medido", error=type(e).__name__)}
        controles.append(_control("db_isolation", "pass" if aislamiento.get("armed") else "attention",
                                  {"armed": bool(aislamiento.get("armed")), "reason": aislamiento.get("reason")},
                                  "pg_roles + pg_class (RLS)", ("ISO27001 A.8.3", "SOC2 CC6.1")))
        kms = (settings.KMS_PROVIDER or "").lower() == "aws" and bool(getattr(settings, "AWS_KMS_KEY_ID", ""))
        rotacion = bool(get_runtime_bool(db, "KEY_ROTATION_ENABLED", org))
        # M99: «pass» exige clave en KMS y rotación; con clave local es «attention»
        # (antes bastaba con la rotación activada).
        controles.append(_control("secrets_encryption", "pass" if (rotacion and kms) else "attention",
                                  {"kms": kms, "local_key": not kms, "key_rotation_enabled": rotacion},
                                  "KMS_PROVIDER, KEY_ROTATION_ENABLED", ("ISO27001 A.8.24",)))
        plazo = int(_umbral(db, "COMPLIANCE_GDPR_MAX_DAYS", org))
        abiertas = db.query(GDPRRequest).filter(GDPRRequest.organization_id == org, GDPRRequest.status.in_(
            [GDPRRequestStatus.pending, GDPRRequestStatus.processing]))
        vencidas = abiertas.filter(GDPRRequest.created_at < ahora - timedelta(days=plazo)).count()
        # Migración 263 (PENDIENTE 7): las solicitudes de BI ya están en `gdpr_requests` (registro único);
        # antes se sumaban aparte desde el bloque `bi.gdpr.dsr` (revisión GRC 16-11-2026).
        controles.append(_control("gdpr_requests", "pass" if vencidas == 0 else "attention",
                                  {"open": abiertas.count(), "older_than_days": vencidas, "days": plazo},
                                  "gdpr_requests pendientes y vencidas (registro único, también las de BI)",
                                  ("RGPD art. 12.3",)))
        tope = ai_provider_service.presupuesto_diario(db, org)
        controles.append(_control("ai_spend_cap", "info", {"daily_budget_usd": tope,
                                                          "spent_today_usd": round(ai_provider_service.gasto_de_hoy(db, org), 4)},
                                  "AI_DAILY_BUDGET_USD + ai_usage_logs de hoy", ()))
        # 18-11-2026: horas extra. Límites = los de las reglas publicadas del
        # dominio `horas_extra` (p. ej. el máximo legal de 80 h/año pagadas).
        from app.services.horas_extra.consultas import cumplimiento as horas_extra
        he = horas_extra(db, org, [u.id for u in activos.all()])
        controles.append(_control(
            "overtime_limits",
            "info" if not he["limites_publicados"] else ("pass" if he["personas_por_encima"] == 0 else "attention"),
            {k: he[k] for k in ("activo", "limites_publicados", "personas_por_encima", "personas_cerca")},
            "peticiones_de_horas_extra vivas del año frente a las reglas publicadas del dominio horas_extra",
            ("ET art. 35", "ISO27001 A.5.36")))
        controles.append(_control(
            "overtime_unauthorized",
            "pass" if he["dias_sin_autorizar_30d"] == 0 and he["declaraciones_pendientes_de_mas_de_30d"] == 0
            else "attention",
            {k: he[k] for k in ("control", "dias_sin_autorizar_30d", "horas_sin_autorizar_30d",
                                "personas_sin_autorizar_30d", "declaraciones_pendientes_de_mas_de_30d")},
            "imputations de los últimos 30 días frente al horario efectivo y las horas extra aprobadas",
            ("ET art. 34.9 (registro de jornada)", "ET art. 35.5")))
        # Revisión GRC 2026-11b: la retención y el bloqueo legal existen desde la
        # revisión 2026-11 y el informe no los mencionaba.
        from app.models.governance import LegalHold, RetentionPolicy
        politicas = db.query(RetentionPolicy).filter(RetentionPolicy.organization_id == org,
                                                     RetentionPolicy.is_active.is_(True)).count()
        bloqueos = db.query(LegalHold).filter(LegalHold.organization_id == org, LegalHold.is_active.is_(True)).count()
        controles.append(_control("retention", "info", {"active_policies": politicas, "active_legal_holds": bloqueos},
                                  "retention_policies y legal_holds activos", ("ISO27001 A.5.33", "RGPD art. 5.1.e")))
        # 19-11-2026: asistente de reuniones (terceros con contrato, retención
        # separada de audio y transcripción, aviso y consentimiento).
        from app.services.reuniones.cumplimiento import controles as controles_de_reuniones
        controles.extend(controles_de_reuniones(db, org, _control))
        # 19-11-2026: CMDB de software (vulnerabilidades fuera de SLA, fin de vida en
        # producción, CIs y aplicaciones sin propietario, excepciones, avisos al día).
        from app.services.cmdb_software.cumplimiento import controles as controles_de_software
        controles.extend(controles_de_software(db, org, _control))
        # Rev. 193: clientes internos (responsable, presupuesto, segregación de cargos, cuenta ERP).
        from app.services.clientes_internos.cumplimiento import controles as controles_internos
        controles.extend(controles_internos(db, org, _control))
        # 22-11-2026 (rev. 194): índice de riesgo sobre el umbral, explotados abiertos, mitigaciones caducadas.
        from app.services.cmdb_software.riesgo.cumplimiento import controles as controles_de_riesgo
        controles.extend(controles_de_riesgo(db, org, _control))
        # Migracion 189: GRC de terceros (DPA, documentos, revisiones, accesos).
        from app.services.proveedores.grc import controles as controles_de_terceros
        for id_, estado, medido, fuente, marcos in controles_de_terceros(db, org):
            controles.append(_control(id_, estado, medido, fuente, marcos))
        # Migración 195: flujo de demanda (bypass de comité, estancadas, decisiones sin
        # justificación e integridad del log de transiciones).
        from app.services.demanda.cumplimiento import controles as controles_de_demanda
        controles.extend(controles_de_demanda(db, org, _control))
        # 23-11-2026: políticas de cuenta (MFA por política, contraseñas caducadas,
        # privilegios, recertificación, bypass, inmutabilidad del registro...).
        from app.services.seguridad_de_cuentas.cumplimiento import controles as controles_de_cuentas
        controles.extend(controles_de_cuentas(db, org, _control))
        # 30-11-2026: acceso privilegiado de la plataforma (superadmin con empresa elegida,
        # registro agregado de lecturas y «entrar como»; docs/seguridad/multitenant.md §7).
        from app.services.lecturas_de_superadmin import controles as controles_de_plataforma
        controles.extend(controles_de_plataforma(db, org, _control))
        # 30-11-2026: analítica conversacional (recibos firmados, certificación con SoD, auditoría de
        # preguntas, columnas sensibles y tope de gasto de IA; docs/MOTOR_ANALITICO.md §7).
        from app.services.analitica.gobierno.cumplimiento import controles as controles_de_analitica
        controles.extend(controles_de_analitica(db, org, _control))
        # 30-11-2026: gestor documental F1 (revisión periódica, disposición, clasificación D6, papelera y
        # bloqueo legal; docs/DOCUMENTOS.md §11).
        from app.services.documentos.cumplimiento import controles as controles_documentales
        controles.extend(controles_documentales(db, org, _control))
        # 30-11-2026: Auditorías F6 (programa de auditoría interna ejecutado, acciones correctivas a tiempo y LPA al
        # día; docs/AUDITORIAS.md §15.3). Certificaciones los toma como medida automática de sus controles comunes.
        from app.services.auditorias.cumplimiento import controles as controles_de_auditorias
        controles.extend(controles_de_auditorias(db, org, _control))
        controles.append(_control("backups", "not_measurable", {},
                                  "las copias se hacen fuera de la aplicación (base de datos y almacenamiento)",
                                  ("ISO27001 A.8.13", "SOC2 A1.2")))
        primera = db.query(func.min(User.created_at)).filter(User.organization_id == org).scalar()

    resumen = {e: sum(c["status"] == e for c in controles) for e in ("pass", "attention", "info", "not_measurable")}
    return {"format": "contecflow-compliance-report/v1", "organization_id": org,
            "organization_name": getattr(empresa, "name", None), "generated_at": ahora.isoformat(),
            "company_since": primera.isoformat() if primera else None,
            "summary": resumen, "controls": controles, "audit_chain_head": cadena["head"]}


def firmar(doc: dict) -> dict:
    """Añade la clave pública y la firma Ed25519 (la misma que la cadena de auditoría).

    M99 (auditoría 22-11-2026): la clave que viaja en el documento no prueba
    nada por sí sola (quien falsifica el informe pone la suya). Se añade su
    huella (`public_key_sha256`) y dónde está la publicada
    (`GET /enterprise/audit-log/chain/public-key`): se verifica contra ESA. Y ya
    no se usa la API privada de `cadena_auditoria` (baja).
    """
    from app.db import cadena_auditoria
    doc = {**doc, "public_key_pem": cadena_auditoria.clave_publica_pem(),
           "public_key_sha256": cadena_auditoria.huella_de_clave_publica(),
           "public_key_source": "GET /api/v1/enterprise/audit-log/chain/public-key",
           "signature_alg": "Ed25519 over the canonical JSON of this document without «signature»; "
                            "verify with the PUBLISHED key (its SHA-256 must match public_key_sha256)"}
    doc["signature"] = base64.b64encode(cadena_auditoria.firmar_bytes(cadena_auditoria.canonico(doc))).decode()
    return doc


def firmar_y_registrar(db, usuario, informe: dict) -> dict:
    """Firma el informe, deja traza de la exportacion y confirma."""
    from app.services.audit import audit_log
    doc = firmar(informe)
    audit_log(db, usuario, "EXPORT", "compliance_report", resource_name="signed report",
              metadata={"summary": doc["summary"]})
    db.commit()
    return doc
