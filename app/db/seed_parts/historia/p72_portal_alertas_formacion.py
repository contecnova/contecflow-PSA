"""Historia · portal de servicio, bloques 5-7 (PENDIENTE 76, docs/portal/PORTAL_SERVICIO.md): diez años por cliente.

ORDEN 72: después de `p71_portal_valor` y de los dominios de clientes, CMDB (`p66`), colaboración (`p67`) y FDE (`p70`).
Para las empresas cliente con usuarios del portal de la empresa demo, datos ficticios y reproducibles (`ctx.rng`):

- **alertas** de 10 años con las amenazas reales de cada época (WannaCry, Meltdown, Log4Shell, MOVEit, xz…), con su
  circuito completo (redacta uno, aprueba otro: SoD), destinatarios y **acuses** (leída, medida aplicada); las antiguas
  caducadas, alguna retirada, dos en revisión y un borrador automático de la fuente CVE;
- **formación del portal**: catálogo publicado y aprobado de los siete tipos (curso, documento, presentación, vídeo,
  enlace, cuestionario y ruta; los ficheros, pequeños, en el almacén vía `s3_service`), asignaciones en los **4
  niveles** (todos, cliente, papel, persona), reglas automáticas, inscripciones con avance, notas, vencidas y
  **certificados** `CER-`;
- **papeles** del portal (administrador, responsable de formación), **peticiones de autoservicio** en todos los
  estados, **reservas** de reunión, **comentarios** en la documentación compartida, integraciones (apagadas) y el
  primer acceso guiado.

Idempotente por la marca de `sembrar_historia` y por la huella propia (alertas `ALR-` de la empresa demo).
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select, update

ORDEN = 72

#: (fecha, tipo, gravedad, título, referencia, cuerpo, pasos, pide medida). Amenazas reales, textos propios.
ALERTAS = (
    (date(2016, 3, 15), "amenaza", "aviso", "Ransomware Locky en adjuntos de facturas falsas", None,
     "Circulan correos con facturas en Word que piden activar macros y cifran los equipos.",
     "No active macros en documentos recibidos por correo. Reenvíe a soporte cualquier factura inesperada.", False),
    (date(2016, 10, 24), "amenaza", "info", "Botnet Mirai: cambie las contraseñas por defecto de cámaras y routers",
     None, "Dispositivos IoT con la contraseña de fábrica se usan para ataques de denegación de servicio.",
     "Cambie la contraseña por defecto de cámaras, grabadores y routers de su oficina.", True),
    (date(2017, 5, 13), "vulnerabilidad", "critica", "WannaCry: aplique el parche MS17-010 de inmediato",
     "CVE-2017-0144", "Un gusano explota SMBv1 sin parchear y cifra los equipos de toda la red.",
     "Confirme que todos los Windows tienen MS17-010 y desactive SMBv1.", True),
    (date(2017, 6, 28), "amenaza", "critica", "NotPetya: borrado masivo disfrazado de ransomware", None,
     "Malware destructivo que se propaga por la red interna con credenciales robadas.",
     "Revise copias de seguridad desconectadas y limite los administradores locales.", True),
    (date(2018, 1, 4), "vulnerabilidad", "aviso", "Meltdown y Spectre: actualice sistemas y navegadores",
     "CVE-2017-5754", "Fallos de los procesadores permiten leer memoria de otros procesos.",
     "Instale las actualizaciones del sistema, del navegador y del firmware que publique su fabricante.", True),
    (date(2018, 5, 25), "buenas_practicas", "info", "Entra en vigor el RGPD: lo que cambia en su portal", None,
     "Explicamos cómo tratamos sus datos y cómo pedir una copia o su supresión desde «Mis datos».", None, False),
    (date(2019, 5, 15), "vulnerabilidad", "critica", "BlueKeep: escritorio remoto expuesto en riesgo",
     "CVE-2019-0708", "Fallo en RDP que permite ejecutar código sin credenciales en sistemas antiguos.",
     "Parchee los equipos con RDP y no publique el escritorio remoto en Internet.", True),
    (date(2020, 1, 13), "vulnerabilidad", "critica", "Citrix ADC: mitigación urgente", "CVE-2019-19781",
     "Ataques activos contra pasarelas Citrix sin la mitigación del fabricante.",
     "Aplique la mitigación y el parche del fabricante; revise accesos sospechosos.", True),
    (date(2020, 3, 16), "phishing", "aviso", "Correos falsos sobre la COVID-19 y el teletrabajo", None,
     "Campañas que suplantan a organismos sanitarios y a soporte para robar credenciales de VPN.",
     "No introduzca su contraseña desde enlaces recibidos por correo; entre siempre desde el portal.", False),
    (date(2020, 12, 14), "amenaza", "critica", "SolarWinds Orion: cadena de suministro comprometida", None,
     "Una actualización legítima del producto incluía una puerta trasera.",
     "Si usa Orion, aísle el servidor y siga la guía del fabricante.", True),
    (date(2021, 3, 3), "vulnerabilidad", "critica", "ProxyLogon: Exchange local en riesgo", "CVE-2021-26855",
     "Fallos en Exchange Server explotados para instalar webshells.",
     "Aplique las actualizaciones de Exchange y busque indicadores de compromiso.", True),
    (date(2021, 12, 10), "vulnerabilidad", "critica", "Log4Shell: revise sus aplicaciones Java", "CVE-2021-44228",
     "La biblioteca Log4j permite ejecutar código remoto con una cadena en cualquier campo registrado.",
     "Actualice Log4j a 2.17 o superior; revisamos las aplicaciones que le mantenemos.", True),
    (date(2022, 5, 30), "vulnerabilidad", "aviso", "Follina: documentos de Office que ejecutan código",
     "CVE-2022-30190", "Un documento puede ejecutar código a través de la herramienta de diagnóstico de Windows.",
     "Aplique la mitigación publicada y desconfíe de documentos inesperados.", True),
    (date(2023, 6, 1), "vulnerabilidad", "critica", "MOVEit Transfer: robo masivo de datos", "CVE-2023-34362",
     "Inyección SQL explotada para robar ficheros de servidores MOVEit.",
     "Si lo usa, aplique el parche y revise los ficheros descargados.", True),
    (date(2023, 10, 25), "vulnerabilidad", "critica", "Citrix Bleed: secuestro de sesiones", "CVE-2023-4966",
     "Fuga de memoria en NetScaler que permite reutilizar sesiones abiertas.",
     "Parchee y cierre todas las sesiones activas tras actualizar.", True),
    (date(2024, 3, 29), "vulnerabilidad", "critica", "xz-utils: puerta trasera en Linux", "CVE-2024-3094",
     "Las versiones 5.6.0 y 5.6.1 de xz incluían código malicioso que afectaba a SSH.",
     "Compruebe la versión de xz y vuelva a una versión segura.", True),
    (date(2024, 7, 19), "mantenimiento", "aviso", "Caída global por una actualización de seguridad defectuosa", None,
     "Una actualización de un agente de seguridad dejó millones de Windows sin arrancar.",
     "Si algún equipo no arranca, contacte con soporte: tenemos el procedimiento de recuperación.", False),
    (date(2025, 2, 10), "phishing", "aviso", "Suplantación de su proveedor de facturación electrónica", None,
     "Correos con facturas falsas que piden cambiar la cuenta bancaria de cobro.",
     "Confirme siempre por teléfono cualquier cambio de cuenta bancaria.", False),
    (date(2025, 9, 15), "novedad", "info", "Nuevo centro de formación en su portal", None,
     "Ya puede hacer los cursos asignados y descargar sus certificados desde «Mi formación».", None, False),
    (date(2026, 4, 8), "vulnerabilidad", "critica", "Fallo crítico en cortafuegos perimetrales: actualice ya",
     "CVE-2026-0142", "Ejecución remota sin autenticación en la interfaz de gestión expuesta.",
     "Actualice el firmware y no publique la gestión del cortafuegos en Internet.", True),
    (date(2026, 11, 20), "buenas_practicas", "info", "Active la verificación en dos pasos", None,
     "La mayoría de accesos indebidos se evitan con un segundo factor.",
     "Actívela en su perfil del portal y en el correo de su empresa.", False),
)
#: Notas al marcar «medida aplicada».
NOTAS = ("Parche aplicado en todos los equipos.", "Revisado con nuestro proveedor de sistemas.",
         "Aplicado en producción; pendiente el entorno de pruebas.", "Sin equipos afectados en nuestra red.")

#: (código, tipo, título, horas, con certificado, validez en meses, nivel)
CURSOS = (
    ("CUR-0001", "curso", "Primeros pasos en el portal", 0.5, False, None, "basico"),
    ("CUR-0002", "documento", "Guía de uso de la mesa de servicio", 1.0, False, None, "basico"),
    ("CUR-0003", "presentacion", "Cómo pedir cambios y aprobar entregables", 0.5, False, None, "basico"),
    ("CUR-0004", "video", "Seguridad básica para usuarios", 0.75, True, 24, "basico"),
    ("CUR-0005", "cuestionario", "Test de concienciación sobre phishing", 0.25, True, 12, "basico"),
    ("CUR-0006", "enlace", "Buenas prácticas de contraseñas (guía externa)", 0.25, False, None, "basico"),
    ("CUR-0007", "curso", "Informes y cuadros de mando del portal", 1.5, True, 24, "intermedio"),
    ("CUR-0008", "documento", "Protección de datos para responsables", 1.0, True, 24, "avanzado"),
    ("CUR-0009", "ruta", "Ruta de bienvenida al servicio", 2.0, True, 36, "basico"),
)
PREGUNTAS = {"preguntas": [
    {"texto": "Recibe un correo de su banco con un enlace urgente. ¿Qué hace?",
     "opciones": ["Pulso el enlace", "Entro por la web oficial", "Reenvío a mis compañeros"], "correcta": 1},
    {"texto": "¿Qué dato no debe enviar nunca por correo?",
     "opciones": ["Su contraseña", "Su nombre", "El número de una incidencia"], "correcta": 0},
    {"texto": "Un adjunto inesperado pide activar macros. ¿Qué hace?",
     "opciones": ["Las activo", "Aviso a soporte sin abrirlo", "Lo abro en otro equipo"], "correcta": 1}]}
SERVICIOS = ("Alta de un nuevo puesto de trabajo", "Ampliación de licencias", "Revisión de seguridad anual",
             "Formación a medida para su equipo")
COMENTARIOS = ("¿Esta versión incluye el cambio que pedimos en la última reunión?",
               "Revisado por nuestro equipo, conforme.", "Falta el anexo de pruebas en esta versión.",
               "¿Podemos tener este documento también en inglés?")
RESPUESTAS = ("Sí, está en el apartado 3.", "Gracias, lo añadimos en la próxima versión.",
              "Lo tienen ya en la versión 2.")


def _dt(d: date, hora: int = 9) -> datetime:
    return datetime(d.year, d.month, d.day, hora, 0, tzinfo=timezone.utc)


def _cuentas(db, ctx) -> dict[str, list]:
    """{client_id: [(id, nombre, alta)]} de los usuarios del portal activos con empresa cliente."""
    from app.models.client_portal import ClientUser
    salida: dict[str, list] = {}
    for cu in db.execute(select(ClientUser.id, ClientUser.full_name, ClientUser.client_org_id, ClientUser.created_at)
                         .where(ClientUser.organization_id == ctx.org_id, ClientUser.client_org_id.isnot(None),
                                ClientUser.is_active.isnot(False)).order_by(ClientUser.created_at)).all():
        salida.setdefault(cu.client_org_id, []).append(
            (cu.id, cu.full_name, cu.created_at.date() if cu.created_at else ctx.inicio))
    return salida


def _papeles(ctx, cuentas) -> tuple[list[dict], dict, dict]:
    filas, admins, formacion = [], {}, {}
    for client_id, us in cuentas.items():
        admins[client_id] = us[0][0]
        formacion[client_id] = us[min(1, len(us) - 1)][0]
        filas.append({"client_id": client_id, "client_user_id": us[0][0], "papel": "administrador"})
        filas.append({"client_id": client_id, "client_user_id": formacion[client_id], "papel": "responsable_formacion"})
        if len(us) > 2:
            filas.append({"client_id": client_id, "client_user_id": us[2][0], "papel": "usuario_clave"})
    # sin repetir (administrador y responsable pueden ser la misma persona)
    vistas, unicas = set(), []
    for f in filas:
        k = (f["client_user_id"], f["papel"])
        if k not in vistas:
            vistas.add(k)
            unicas.append(f)
    return unicas, admins, formacion


def _alertas(db, ctx, cuentas, equipo, aprobadores, recuento) -> list[str]:
    from app.models.portal_alertas import AcuseDeAlerta, AlertaDelPortal
    wf = _flujo(db, ctx)
    filas, acuses = [], []
    clientes = list(cuentas)
    for n, (dia, tipo, grav, titulo, ref, cuerpo, pasos, medida) in enumerate(ALERTAS, 1):
        if dia > ctx.hoy:
            continue
        autor = ctx.elegir(equipo)
        aprobador = ctx.elegir([a for a in aprobadores if a != autor] or aprobadores)
        hasta = dia + timedelta(days=60 if grav == "critica" else 30)
        caducada = hasta < ctx.hoy
        retirada = n == 6
        destino = {"modo": "todos"}
        if grav == "critica" and n % 3 == 0 and clientes:
            destino = {"modo": "clientes", "clientes": ctx.rng.sample(clientes, max(1, len(clientes) // 2))}
        fila = {"id": str(uuid.uuid4()), "approval_request_id": str(uuid.uuid4()),
                "codigo": f"ALR-{n:04d}", "tipo": tipo, "gravedad": grav, "idioma": "es", "titulo": titulo,
                "cuerpo": cuerpo, "pasos": pasos, "pide_medida": medida,
                "enlaces": [{"texto": ref, "url": f"https://nvd.nist.gov/vuln/detail/{ref}"}] if ref else [],
                "fuente": "cve" if ref else "propio", "fuente_ref": ref,
                "fuente_url": f"https://nvd.nist.gov/vuln/detail/{ref}" if ref else None,
                "vigente_desde": _dt(dia), "vigente_hasta": _dt(hasta, 23),
                "estado": "retirada" if retirada else ("caducada" if caducada else "publicada"),
                "destino": destino, "creado_por": autor, "enviado_por": autor, "enviado_at": _dt(dia, 8),
                "aprobado_por": aprobador, "aprobado_at": _dt(dia, 8) + timedelta(minutes=40),
                "publicado_por": autor, "publicado_at": _dt(dia), "created_at": _dt(dia, 7),
                "retirado_por": autor if retirada else None, "retirado_at": _dt(dia + timedelta(days=3)) if retirada else None,
                "motivo_retirada": "Sustituida por la guía publicada en la sección de documentación." if retirada else None}
        filas.append(fila)
    ids = ctx.insertar_masivo(db, AlertaDelPortal, filas)
    recuento["portal_alertas"] = len(ids)
    # (`approval_request_id` de la alerta solo mientras está en la bandeja: se limpia abajo.)
    # Circuito de aprobación del motor común (tipo `portal_alerta`): cada publicada pasó por él (aprobada).
    solicitudes, decisiones = [], []
    for f in filas:
        solicitudes.append(_solicitud(wf, f, f["creado_por"], "approved", f["aprobado_at"]))
        decisiones.append({"request_id": f["approval_request_id"], "step_order": 1, "approver_id": f["aprobado_por"],
                           "decision": "approved", "decided_at": f["aprobado_at"],
                           "note": "Revisada: texto y destinatarios correctos."})
        f["approval_request_id"] = None   # ya decidida (la alerta no está en la bandeja)
    for alerta_id, f in zip(ids, filas, strict=True):
        dia = f["vigente_desde"].date()
        destinos = f["destino"].get("clientes") or clientes
        for client_id in destinos:
            for cu_id, _nombre, alta in cuentas.get(client_id, []):
                if alta > dia:
                    continue
                leida = ctx.rng.random() < (0.92 if f["gravedad"] == "critica" else 0.75)
                aplicada = leida and f["pide_medida"] and ctx.rng.random() < 0.7
                momento = f["vigente_desde"] + timedelta(hours=ctx.rng.randint(1, 72))
                acuses.append({"alerta_id": alerta_id, "client_id": client_id, "client_user_id": cu_id,
                               "avisado_at": f["vigente_desde"], "leida_at": momento if leida else None,
                               "aplicada_at": momento + timedelta(hours=ctx.rng.randint(2, 96)) if aplicada else None,
                               "nota": ctx.elegir(NOTAS) if aplicada else None,
                               "reenvios": 0 if leida or f["gravedad"] != "critica" else 1,
                               "created_at": f["vigente_desde"]})
    recuento["portal_alerta_acuses"] = len(ctx.insertar_masivo(db, AcuseDeAlerta, acuses))
    # Circuito en curso: dos en revisión y un borrador automático de la fuente CVE (sin autor).
    n = len(filas)
    pendientes = [
        {"codigo": f"ALR-{n + 1:04d}", "tipo": "phishing", "gravedad": "aviso", "idioma": "es",
         "titulo": "Campaña de facturas falsas con códigos QR", "cuerpo": "Correos con un QR que lleva a un falso acceso.",
         "pasos": "No escanee códigos QR de correos inesperados.", "estado": "revision", "destino": {"modo": "todos"},
         "creado_por": equipo[0], "enviado_por": equipo[0], "enviado_at": _dt(ctx.hoy - timedelta(days=1)),
         "created_at": _dt(ctx.hoy - timedelta(days=1), 7)},
        {"codigo": f"ALR-{n + 2:04d}", "tipo": "mantenimiento", "gravedad": "info", "idioma": "es",
         "titulo": "Ventana de mantenimiento del portal el próximo sábado", "estado": "revision",
         "cuerpo": "El sábado de 7:00 a 9:00 el portal estará en mantenimiento y no se podrá entrar.",
         "pasos": "Deje enviadas antes sus peticiones urgentes; las incidencias críticas siguen por teléfono.",
         "vigente_desde": _dt(ctx.hoy + timedelta(days=1), 8), "vigente_hasta": _dt(ctx.hoy + timedelta(days=7), 9),
         "destino": {"modo": "todos"}, "creado_por": equipo[-1], "enviado_por": equipo[-1],
         "enviado_at": _dt(ctx.hoy), "created_at": _dt(ctx.hoy, 7)},
        {"codigo": f"ALR-{n + 3:04d}", "tipo": "vulnerabilidad", "gravedad": "critica", "idioma": "en",
         "titulo": "CVE-2026-1187 (CVSS 9.8)", "cuerpo": "Remote code execution in a widely used web server module.",
         "estado": "borrador", "fuente": "cve", "fuente_ref": "CVE-2026-1187", "automatica": True,
         "fuente_url": "https://nvd.nist.gov/vuln/detail/CVE-2026-1187", "pide_medida": True,
         "destino": {"modo": "todos"}, "propuesta": {"modo": "todos"}, "created_at": _dt(ctx.hoy, 6)},
    ]
    # En revisión: solicitud pendiente en la bandeja; una rechazada vuelve a borrador (con la nota).
    for p_ in pendientes[:2]:
        p_["id"], p_["approval_request_id"] = str(uuid.uuid4()), str(uuid.uuid4())
        solicitudes.append(_solicitud(wf, p_, p_["creado_por"], "pending", None))
    rechazada = {"id": str(uuid.uuid4()), "codigo": f"ALR-{n + 4:04d}", "tipo": "novedad", "gravedad": "info",
                 "idioma": "es", "titulo": "Cambio de horario de soporte en verano", "estado": "borrador",
                 "cuerpo": "De julio a septiembre el soporte atiende de 8:00 a 15:00; las críticas, siempre.",
                 "destino": {"modo": "todos"}, "creado_por": equipo[0], "enviado_por": equipo[0],
                 "enviado_at": _dt(ctx.hoy - timedelta(days=5)), "created_at": _dt(ctx.hoy - timedelta(days=5), 7),
                 "nota_aprobacion": "Falta indicar el teléfono de guardia."}
    req_rechazo = str(uuid.uuid4())
    solicitudes.append(_solicitud(wf, {**rechazada, "approval_request_id": req_rechazo}, equipo[0], "rejected",
                                  _dt(ctx.hoy - timedelta(days=4))))
    decisiones.append({"request_id": req_rechazo, "step_order": 1, "approver_id": aprobadores[0],
                       "decision": "rejected", "decided_at": _dt(ctx.hoy - timedelta(days=4)),
                       "note": rechazada["nota_aprobacion"]})
    pendientes.append(rechazada)
    from app.models.billing_reports import ApprovalDecision, ApprovalRequest
    recuento["approval_requests"] = len(ctx.insertar_masivo(db, ApprovalRequest, solicitudes))
    recuento["portal_alertas"] += len(ctx.insertar_masivo(db, AlertaDelPortal, pendientes))
    recuento["approval_decisions"] = len(ctx.insertar_masivo(db, ApprovalDecision, decisiones))
    db.execute(update(AlertaDelPortal).where(AlertaDelPortal.organization_id == ctx.org_id,
                                             AlertaDelPortal.estado.in_(("publicada", "caducada", "retirada")))
               .values(approval_request_id=None))
    return ids


def _solicitud(wf: str, f: dict, solicitante, estado: str, cuando) -> dict:
    final = None if estado == "pending" else estado
    creada = f.get("enviado_at") or f.get("created_at")
    return {"id": f["approval_request_id"], "workflow_id": wf, "entity_type": "portal_alerta", "entity_id": f["id"],
            "entity_summary": f"{f['codigo']} · {f['titulo']}", "requested_by": solicitante, "current_step": 1,
            "status": estado, "final_decision": final, "completed_at": cuando if final else None,
            "step_started_at": creada, "created_at": creada,
            "contexto": json.dumps({"tipo": f.get("tipo"), "gravedad": f.get("gravedad")})}


def _flujo(db, ctx) -> str:
    """El flujo de aprobación de alertas del portal (un paso, rol administrador); lo crea si no hay."""
    from app.models.billing_reports import ApprovalStep, ApprovalWorkflow
    wf = db.execute(select(ApprovalWorkflow.id).where(ApprovalWorkflow.organization_id == ctx.org_id,
                                                      ApprovalWorkflow.entity_type == "portal_alerta",
                                                      ApprovalWorkflow.is_active.is_(True))).scalar()
    if wf:
        return wf
    w = ApprovalWorkflow(organization_id=ctx.org_id, name="Aprobación de alertas del portal",
                         entity_type="portal_alerta", is_active=True, is_default=True,
                         description="Toda alerta pasa por un administrador distinto de quien la redacta (SoD).")
    db.add(w)
    db.flush()
    db.add(ApprovalStep(organization_id=ctx.org_id, workflow_id=w.id, step_order=1, name="Administración",
                        approver_type="role", approver_role="admin", timeout_hours=24, on_timeout="escalate"))
    db.flush()
    return w.id


def _ficheros_de_cursos(ctx) -> dict[str, tuple[str, str, str, str]]:
    """Ficheros pequeños de los contenidos con fichero (vía `s3_service`): {código: (clave, nombre, mime, sha)}."""
    from app.db.seed_parts.historia._util_c import fichero
    from app.services.portal_servicio import comun
    salida = {}
    for codigo, tipo, titulo, *_ in CURSOS:
        formato = {"documento": "pdf", "presentacion": "pptx"}.get(tipo)
        if not formato:
            continue
        contenido = fichero(formato, titulo, [f"{titulo}.", "Material del centro de formación del portal."])
        nombre = f"{codigo}.{formato}"
        mime = "application/pdf" if formato == "pdf" else \
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        clave, sha = comun.guardar_fichero(contenido, nombre, f"curso-{codigo}", ctx.org_id, 1, mime)
        salida[codigo] = (clave, nombre, mime, sha)
    return salida


def _filas_de_cursos(ctx, equipo, aprobadores, inicio) -> list[dict]:
    ficheros = _ficheros_de_cursos(ctx)
    filas = []
    for codigo, tipo, titulo, horas, cert, validez, nivel in CURSOS:
        autor = ctx.elegir(equipo)
        aprobador = ctx.elegir([a for a in aprobadores if a != autor] or aprobadores)
        f = ficheros.get(codigo)
        filas.append({
            "codigo": codigo, "title": titulo, "destinatario": "portal", "tipo_contenido": tipo, "idioma": "es",
            "nivel": nivel, "category": "portal", "duration_h": horas, "is_active": True, "version": 1,
            "description": f"{titulo}: contenido del centro de formación del portal.",
            "url": {"video": "https://media.example.com/formacion/seguridad-basica.mp4",
                    "enlace": "https://www.example.com/guia-contrasenas"}.get(tipo),
            "contenido_clave": f[0] if f else None, "contenido_nombre": f[1] if f else None,
            "contenido_mime": f[2] if f else None, "contenido_sha256": f[3] if f else None,
            "cuestionario": PREGUNTAS if tipo in ("cuestionario", "video") else None,
            "ruta": ["CUR-0001", "CUR-0002", "CUR-0005"] if tipo == "ruta" else None,
            "con_certificado": cert, "validez_meses": validez, "estado_publicacion": "publicado",
            "creado_por": autor, "aprobado_por": aprobador, "aprobado_at": _dt(inicio, 10),
            "publicado_at": _dt(inicio, 11), "created_at": _dt(inicio, 9)})
    # Uno en borrador (por aprobar) para el circuito.
    filas.append({"codigo": "CUR-0010", "title": "Novedades del portal 2027", "destinatario": "portal",
                  "tipo_contenido": "presentacion", "idioma": "es", "category": "portal", "is_active": True,
                  "estado_publicacion": "borrador", "creado_por": equipo[0], "created_at": _dt(ctx.hoy, 9)})
    return filas


def _asignaciones_y_reglas(db, ctx, cuentas, curso, equipo, inicio, recuento) -> None:
    from app.models.portal_formacion import AsignacionDeFormacion, ReglaDeFormacion
    clientes = list(cuentas)
    # Asignaciones en los 4 niveles.
    asig = [
        {"course_id": curso["CUR-0001"][0], "nivel": "todos", "obligatoria": False, "origen": "manual"},
        {"course_id": curso["CUR-0005"][0], "nivel": "todos", "obligatoria": True, "plazo_dias": 30,
         "origen": "manual"},
        {"course_id": curso["CUR-0009"][0], "nivel": "rol", "papel": "usuario_clave", "obligatoria": True,
         "plazo_dias": 45, "origen": "manual"},
        {"course_id": curso["CUR-0008"][0], "nivel": "rol", "papel": "administrador", "obligatoria": True,
         "plazo_dias": 60, "origen": "manual"},
    ]
    for client_id in clientes[: max(1, len(clientes) // 2)]:
        asig.append({"course_id": curso["CUR-0007"][0], "nivel": "cliente", "client_id": client_id,
                     "obligatoria": False, "origen": "manual"})
    for client_id in clientes[:3]:
        asig.append({"course_id": curso["CUR-0004"][0], "nivel": "persona",
                     "client_user_id": cuentas[client_id][-1][0], "obligatoria": True,
                     "plazo": ctx.hoy + timedelta(days=20), "origen": "manual"})
    for a in asig:
        a.setdefault("creado_por", equipo[0])
        a.setdefault("created_at", _dt(inicio, 12))
    asig_ids = ctx.insertar_masivo(db, AsignacionDeFormacion, asig)
    recuento["portal_formacion_asignaciones"] = len(asig_ids)
    reglas = [{"evento": "alta_usuario", "course_id": curso["CUR-0009"][0], "obligatoria": True, "plazo_dias": 30,
               "activa": True, "creado_por": equipo[0]},
              {"evento": "alerta", "course_id": curso["CUR-0005"][0], "tipo_alerta": "phishing", "obligatoria": True,
               "plazo_dias": 15, "activa": True, "creado_por": equipo[0]},
              {"evento": "despliegue", "course_id": curso["CUR-0003"][0], "obligatoria": False, "activa": False,
               "creado_por": equipo[0]}]
    recuento["portal_formacion_reglas"] = len(ctx.insertar_masivo(db, ReglaDeFormacion, reglas))


def _cursos_de(ctx, cu_id, client_id, formacion_resp) -> dict:
    elegidos = {"CUR-0001": (False, None), "CUR-0005": (True, 30)}
    if cu_id == formacion_resp.get(client_id):
        elegidos["CUR-0008"] = (True, 60)
    if ctx.rng.random() < 0.4:
        elegidos["CUR-0007"] = (False, None)
    return elegidos


def _inscripciones(db, ctx, cuentas, curso, formacion_resp, inicio, recuento) -> None:
    """Inscripciones con avance y certificados (por usuario del portal)."""
    from app.models.training import Certification, CourseEnrollment, CourseStatus
    inscripciones, certificados = [], []
    n_cert = 0
    for client_id, us in cuentas.items():
        for cu_id, nombre, _alta in us:
            for codigo, (obligatoria, dias) in _cursos_de(ctx, cu_id, client_id, formacion_resp).items():
                c_id, c = curso[codigo]
                asignado = inicio + timedelta(days=ctx.rng.randint(0, max(1, (ctx.hoy - inicio).days - 1)))
                plazo = asignado + timedelta(days=dias) if dias else None
                r = ctx.rng.random()
                hecho = r < 0.6
                avance = 100 if hecho else (ctx.rng.choice((0, 20, 45, 70)) if r < 0.9 else 0)
                fin = min(ctx.hoy, asignado + timedelta(days=ctx.rng.randint(1, 25)))
                nota = ctx.rng.choice((67, 100, 100, 67, 100)) if hecho and c.get("cuestionario") else None
                inscripciones.append({
                    "course_id": c_id, "client_user_id": cu_id, "client_id": client_id, "obligatoria": obligatoria,
                    "plazo": plazo, "avance_pct": avance, "intentos": 1 if nota is not None else 0,
                    "score": nota, "start_date": asignado, "end_date": fin if hecho else None,
                    "status": CourseStatus.completed if hecho else (CourseStatus.in_progress if avance
                                                                     else CourseStatus.planned),
                    "completado_at": _dt(fin, 16) if hecho else None,
                    "ultima_actividad_at": _dt(fin if hecho else asignado, 15),
                    "posicion": {"pagina": 3} if 0 < avance < 100 and c["tipo_contenido"] == "documento" else None,
                    "created_at": _dt(asignado, 8)})
                if hecho and c.get("con_certificado"):
                    n_cert += 1
                    caduca = fin + timedelta(days=30 * (c.get("validez_meses") or 24))
                    certificados.append({
                        "name": c["title"], "issuer": "Portal de servicio", "cert_id": f"CER-{n_cert:04d}",
                        "obtained_at": fin, "expires_at": caduca, "client_user_id": cu_id, "client_id": client_id,
                        "course_id": c_id, "notes": f"Nota {nota} %" if nota is not None else None,
                        "pdf_sha256": hashlib.sha256(f"CER-{n_cert:04d}·{nombre}".encode()).hexdigest(),
                        "created_at": _dt(fin, 17)})
    recuento["training_enrollments"] = len(ctx.insertar_masivo(db, CourseEnrollment, inscripciones))
    recuento["user_certifications"] = len(ctx.insertar_masivo(db, Certification, certificados))


def _formacion(db, ctx, cuentas, formacion_resp, equipo, aprobadores, recuento) -> None:
    from app.models.training import Course
    inicio = max(ctx.inicio, date(2025, 9, 1))
    filas = _filas_de_cursos(ctx, equipo, aprobadores, inicio)
    ids = ctx.insertar_masivo(db, Course, filas)
    recuento["training_courses"] = len(ids)
    curso = {f["codigo"]: (i, f) for i, f in zip(ids, filas, strict=True)}
    _asignaciones_y_reglas(db, ctx, cuentas, curso, equipo, inicio, recuento)
    _inscripciones(db, ctx, cuentas, curso, formacion_resp, inicio, recuento)


def _peticiones(db, ctx, cuentas, admins, equipo, recuento) -> None:
    from app.models.portal_autoservicio import PeticionDelPortal
    estados = ("hecha", "hecha", "hecha", "rechazada", "en_curso", "pendiente", "pendiente_cliente", "cancelada")
    peticiones, n = [], 0
    for client_id, us in cuentas.items():
        for _k in range(ctx.rng.randint(3, 7)):
            n += 1
            cu_id, nombre, alta = ctx.elegir(us)
            tipo = ctx.elegir(("alta_usuario", "baja_usuario", "servicio", "horas", "bolsa", "formacion"))
            estado = ctx.elegir(estados)
            dia = alta + timedelta(days=ctx.rng.randint(0, max(1, (ctx.hoy - alta).days)))
            horas = ctx.elegir((8, 16, 40, 80)) if tipo in ("horas", "bolsa") else None
            persona = ctx.nombre_persona()
            titulo, datos = {
                "alta_usuario": (f"Alta de usuario: {persona}", {"nombre": persona, "correo": ctx.email_de(persona),
                                                                  "papel": "usuario_clave"}),
                "baja_usuario": (f"Baja de usuario: {nombre}", {"nombre": nombre}),
                "servicio": ((s := ctx.elegir(SERVICIOS)) and f"Pedido de servicio: {s}", {"servicio_nombre": s}),
                "horas": (f"Pedido de {horas} horas", {"horas": horas}),
                "bolsa": (f"Bolsa de {horas} horas", {"horas": horas}),
                "formacion": ("Solicitud de formación: informes del portal", {"tema": "informes del portal"}),
            }[tipo]
            resuelta = estado in ("hecha", "rechazada")
            peticiones.append({
                "codigo": f"PET-{n:04d}", "client_id": client_id, "tipo": tipo, "titulo": titulo, "datos": datos,
                "estado": estado, "solicitado_por": cu_id, "horas": horas,
                "importe": horas * 55 if horas else None, "moneda": "EUR" if horas else None,
                "aprobado_por_cliente": admins[client_id] if tipo in ("alta_usuario", "horas", "bolsa", "servicio")
                and estado not in ("pendiente_cliente",) and admins[client_id] != cu_id else None,
                "resuelto_por": ctx.elegir(equipo) if resuelta else None,
                "resuelto_at": _dt(dia + timedelta(days=2), 12) if resuelta else None,
                "nota_equipo": "Hecho; ya puede usarlo." if estado == "hecha" else (
                    "Fuera del contrato actual; lo vemos en la próxima revisión." if estado == "rechazada" else None),
                "created_at": _dt(dia, 10)})
    recuento["portal_peticiones"] = len(ctx.insertar_masivo(db, PeticionDelPortal, peticiones))


def _reservas(db, ctx, cuentas, equipo, recuento) -> None:
    """Reservas (pasadas confirmadas y próximas solicitadas)."""
    from app.models.portal_autoservicio import ReservaDelPortal
    reservas = []
    for client_id, us in list(cuentas.items())[:12]:
        for k in range(3):
            dia = ctx.hoy + timedelta(days=(-30 + 20 * k))
            inicio = _dt(dia, 10 + k)
            reservas.append({"client_id": client_id, "client_user_id": us[0][0], "con_user_id": ctx.elegir(equipo),
                             "motivo": ctx.elegir(("Revisión mensual del servicio", "Dudas sobre el informe",
                                                   "Planificar la siguiente fase")),
                             "inicio": inicio, "fin": inicio + timedelta(minutes=30),
                             "estado": "hecha" if dia < ctx.hoy else ("confirmada" if k == 1 else "solicitada"),
                             "created_at": inicio - timedelta(days=5)})
    recuento["portal_reservas"] = len(ctx.insertar_masivo(db, ReservaDelPortal, reservas))


def _comentarios(db, ctx, cuentas, equipo, recuento) -> None:
    """Comentarios en documentos compartidos (visibles al cliente) de sus proyectos."""
    from app.models.portal_autoservicio import ComentarioDeDocumento
    from app.models.project import Project
    from app.services.client_portal_service.documentos import documentos_de_proyectos
    proyectos: dict[str, list] = {}
    for pid, cid in db.execute(select(Project.id, Project.client_id).where(
            Project.organization_id == ctx.org_id, Project.client_id.in_(list(cuentas) or [""]))).all():
        proyectos.setdefault(cid, []).append(pid)
    comentarios = []
    for client_id, pids in proyectos.items():
        us = cuentas.get(client_id) or []
        for d in documentos_de_proyectos(db, pids)[:15]:
            if not us or d.is_visible_to_client is not True or ctx.rng.random() < 0.5:
                continue
            cuando = (getattr(d, "created_at", None) or _dt(ctx.hoy)) + timedelta(days=ctx.rng.randint(1, 20))
            comentarios.append({"document_id": d.id, "client_id": client_id, "client_user_id": ctx.elegir(us)[0],
                                "texto": ctx.elegir(COMENTARIOS), "created_at": cuando})
            comentarios.append({"document_id": d.id, "client_id": client_id, "user_id": ctx.elegir(equipo),
                                "texto": ctx.elegir(RESPUESTAS), "created_at": cuando + timedelta(hours=5)})
    recuento["portal_doc_comentarios"] = len(ctx.insertar_masivo(db, ComentarioDeDocumento, comentarios))


def _integraciones_y_primer_acceso(db, ctx, cuentas, admins, recuento) -> None:
    """Integraciones (APAGADAS: la demo no llama a nadie) y primer acceso guiado."""
    from app.models.portal_autoservicio import IntegracionDelCliente, PrimerAcceso
    integraciones = [{"client_id": c, "tipo": t, "nombre": f"Canal de avisos ({t})",
                      "url": f"https://hooks.example.com/{t}/{i}", "eventos": ["alerta", "peticion"], "activa": False,
                      "creado_por": admins[c]}
                     for i, (c, t) in enumerate(zip(list(cuentas)[:6], ("teams", "slack", "webhook") * 2, strict=False))]
    recuento["portal_integraciones"] = len(ctx.insertar_masivo(db, IntegracionDelCliente, integraciones))
    pasos = ("idioma", "avisos", "formacion", "alertas", "documentacion")
    primeros = []
    for us in cuentas.values():
        for cu_id, _n, alta in us:
            hechos = list(pasos[: ctx.rng.randint(1, len(pasos))])
            primeros.append({"client_user_id": cu_id, "pasos": hechos,
                             "terminado_at": _dt(alta + timedelta(days=2)) if len(hechos) == len(pasos) else None})
    recuento["portal_primer_acceso"] = len(ctx.insertar_masivo(db, PrimerAcceso, primeros))


def _autoservicio(db, ctx, cuentas, admins, equipo, recuento) -> None:
    _peticiones(db, ctx, cuentas, admins, equipo, recuento)
    _reservas(db, ctx, cuentas, equipo, recuento)
    _comentarios(db, ctx, cuentas, equipo, recuento)
    _integraciones_y_primer_acceso(db, ctx, cuentas, admins, recuento)


def sembrar(db, ctx) -> dict[str, int]:
    from app.db.seed_parts.historia._util_c import ajustar_numeracion, cargar_base, ya_hay
    from app.models.portal_alertas import AlertaDelPortal
    from app.models.portal_autoservicio import PapelDelPortal
    if ya_hay(db, ctx, AlertaDelPortal, AlertaDelPortal.codigo == "ALR-0001"):
        return {}
    cuentas = _cuentas(db, ctx)
    if not cuentas:
        return {}
    base = cargar_base(db, ctx)
    activas = base.activas(ctx.hoy) or base.personas
    equipo = [p.id for p in activas[:12]] or [None]
    aprobadores = [p.id for p in activas if p.rol in ("admin", "director")][:5] or equipo[-2:]
    recuento: dict[str, int] = {}
    filas, admins, formacion_resp = _papeles(ctx, cuentas)
    recuento["portal_papeles"] = len(ctx.insertar_masivo(db, PapelDelPortal, filas))
    _alertas(db, ctx, cuentas, equipo, aprobadores, recuento)
    _formacion(db, ctx, cuentas, formacion_resp, equipo, aprobadores, recuento)
    _autoservicio(db, ctx, cuentas, admins, equipo, recuento)
    for tabla, columna, prefijo, entidad in (("portal_alertas", "codigo", "ALR", "portal_alerta"),
                                             ("portal_peticiones", "codigo", "PET", "portal_peticion"),
                                             ("training_courses", "codigo", "CUR", "portal_curso"),
                                             ("user_certifications", "cert_id", "CER", "portal_certificado")):
        ajustar_numeracion(db, ctx, tabla, columna, prefijo, entidad)
    return recuento
