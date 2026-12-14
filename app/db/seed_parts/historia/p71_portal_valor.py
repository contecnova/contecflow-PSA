"""Historia · portal de valor, bloques 1-4 (PENDIENTE 76, docs/portal/PORTAL_DE_VALOR.md): diez años por cliente.

ORDEN 71: después de `p70_fde` (valor publicado, despliegues) y de los dominios de clientes, finanzas, service desk
y colaboración. Para **todas** las empresas cliente con proyectos de la empresa demo, datos ficticios y
reproducibles (`ctx.rng`):

- **informes ejecutivos** mensuales desde el primer proyecto (publicados y enviados; el del último mes, en borrador
  para revisar) con su foto de cifras y la redacción de plantilla en el idioma del cliente (el PDF se genera al
  pedirlo, con `s3_service`); destinatarios elegidos por el cliente;
- **aprobaciones** del cliente (presupuesto, cambio de alcance, hito, acta, pase a producción) por el motor común:
  flujo por defecto con paso `cliente`, solicitudes y decisiones con `approver_client_user_id` y firma; las más
  recientes, pendientes de decidir;
- **pagos online** de facturas cobradas en los dos últimos años (doble de pruebas, sin dinero real);
- **mantenimientos** anunciados al cliente (pasados y próximos, con impacto y nota), **riesgos** que se le enseñan
  con su texto de negocio y **demos** de entregas;
- **votos** de los usuarios del portal en las peticiones de su empresa (alimentan el peso de las necesidades del FDE).

Idempotente por la marca de `sembrar_historia` (una entrada `SEED_HISTORIA` por módulo).
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select, update

ORDEN = 71

TIPOS = (("presupuesto", "Presupuesto de la fase {n}"), ("cambio_alcance", "Ampliación de alcance: {area}"),
         ("hito", "Aceptación del hito {n}"), ("acta", "Acta del comité de seguimiento de {mes}"),
         ("pase_produccion", "Pase a producción de la versión {n}.0"))
AREAS = ("informes de dirección", "integración con el ERP", "nuevo almacén", "app móvil", "portal de proveedores",
         "facturación electrónica", "conciliación bancaria", "panel comercial")
PETICIONES = ("Exportar los informes a Excel", "Aviso por correo al cerrar una incidencia", "Firma desde el móvil",
              "Panel de consumo de horas por fase", "Acceso de solo lectura para auditores", "Descarga masiva de facturas",
              "Integración con nuestro directorio de usuarios", "Recordatorio de aprobaciones pendientes",
              "Informe mensual en inglés", "Historial de cambios de cada entregable")
# Ficha de cada petición (14-12-2026): explicación, justificación de negocio y área, para que al abrirla haya qué leer.
DETALLE_DE_PETICION = {
    "Exportar los informes a Excel": (
        "Cada mes copiamos a mano las tablas del informe de avance a una hoja de cálculo para cruzarlas con nuestro "
        "presupuesto interno.\n\nNecesitamos un botón que descargue el informe en Excel con las mismas columnas y "
        "filtros que vemos en pantalla, incluidos los totales por fase.",
        "Dirección financiera dedica unas 6 horas al mes a esta copia y se han colado errores en dos cierres.",
        "Informes"),
    "Aviso por correo al cerrar una incidencia": (
        "Cuando el equipo cierra una incidencia no nos enteramos hasta que entramos en el portal.\n\nQueremos un "
        "correo a quien la abrió y al responsable de la cuenta, con el resumen de la solución y un enlace para "
        "reabrirla si no está resuelta.",
        "Hay incidencias cerradas que nadie valida y se reabren semanas después, cuando el contexto ya se ha perdido.",
        "Soporte"),
    "Firma desde el móvil": (
        "Los responsables de área aprueban entregas y presupuestos fuera de la oficina.\n\nPedimos poder firmar las "
        "aprobaciones desde el móvil con el mismo valor que desde el ordenador.",
        "Las aprobaciones esperan de media 4 días por viajes; eso retrasa el arranque de cada fase.",
        "Aprobaciones"),
    "Panel de consumo de horas por fase": (
        "Queremos ver en un único panel las horas consumidas frente a las previstas en cada fase del proyecto, con la "
        "tendencia de las últimas semanas.\n\nAhora solo vemos el total y no sabemos qué fase se está desviando.",
        "Comité de seguimiento: decidir a tiempo si se reprioriza alcance antes de agotar la bolsa de horas.",
        "Seguimiento del proyecto"),
    "Acceso de solo lectura para auditores": (
        "Nuestro auditor externo necesita consultar entregables, aprobaciones y actas durante la auditoría anual.\n\n"
        "Pedimos un tipo de usuario que solo pueda leer, con fecha de caducidad y sin ver facturas.",
        "Requisito de la auditoría ISO 9001: hoy exportamos documentos a mano y no queda rastro de qué se consultó.",
        "Usuarios y permisos"),
    "Descarga masiva de facturas": (
        "Contabilidad descarga una a una las facturas del trimestre para el cierre.\n\nNecesitamos seleccionar un "
        "periodo y bajar todas las facturas en un único fichero comprimido.",
        "Cierre trimestral: unas 40 facturas por trimestre y descargarlas lleva casi una mañana.",
        "Facturación"),
    "Integración con nuestro directorio de usuarios": (
        "Damos de alta y de baja a mano a los usuarios del portal cuando alguien entra o sale de la empresa.\n\n"
        "Queremos que el portal use nuestro directorio corporativo para entrar y para las bajas automáticas.",
        "Seguridad: en la última revisión aparecieron dos usuarios activos de personas que ya no estaban.",
        "Usuarios y permisos"),
    "Recordatorio de aprobaciones pendientes": (
        "A veces una aprobación se queda olvidada en la bandeja.\n\nPedimos un recordatorio por correo a los dos días "
        "y otro al responsable de la cuenta si pasa una semana sin decisión.",
        "Las aprobaciones olvidadas han parado dos entregas este año.",
        "Aprobaciones"),
    "Informe mensual en inglés": (
        "Nuestra matriz recibe el informe mensual y lo traduce internamente.\n\nNecesitamos poder elegir el idioma del "
        "informe para cada destinatario.",
        "El informe llega a la matriz con una semana de retraso por la traducción.",
        "Informes"),
    "Historial de cambios de cada entregable": (
        "Cuando un entregable cambia de versión no sabemos qué se ha modificado respecto a la anterior.\n\nQueremos ver "
        "en cada entregable la lista de versiones con la fecha, quién la subió y un resumen del cambio.",
        "Evitar revisar de nuevo documentos completos cuando solo ha cambiado un apartado.",
        "Entregables"),
}
# Respuesta del equipo según el estado (con estimación desde «estimada»).
RESPUESTA_DEL_EQUIPO = {
    "reviewing": "La estamos analizando con el equipo técnico; os contestamos con una estimación esta semana.",
    "estimated": "Viable sin cambiar la arquitectura. Os pasamos estimación de esfuerzo y plazo para que decidáis.",
    "approved": "Aprobada. La planificamos en el siguiente sprint y os avisaremos cuando esté en pruebas.",
    "in_development": "En desarrollo. Tendréis una versión para validar en el entorno de pruebas antes de publicarla.",
    "done": "Entregada y publicada. Podéis verla ya en el portal; cualquier ajuste, abrid una incidencia.",
    "rejected": "No encaja en el alcance del contrato actual; lo valoramos como ampliación en la próxima revisión.",
}
MANTENIMIENTOS = (("Actualización de la base de datos", "degradado"), ("Renovación de certificados", "sin_corte"),
                  ("Migración de servidores", "corte"), ("Parche de seguridad mensual", "sin_corte"),
                  ("Ampliación de almacenamiento", "degradado"))
NOTAS = {"sin_corte": "No notará ningún corte; puede seguir trabajando con normalidad.",
         "degradado": "El servicio irá algo más lento durante la ventana; evite cierres masivos.",
         "corte": "El servicio no estará disponible durante la ventana; le avisaremos al terminar."}
RIESGOS = ("Posible retraso de dos semanas por la disponibilidad del equipo del cliente.",
           "La integración con el sistema actual puede necesitar más pruebas de lo previsto.",
           "Dependemos de la entrega de datos maestros limpios para cumplir la fecha.",
           "El cambio de normativa puede obligar a revisar el alcance del informe fiscal.")


def _meses(desde: date, hasta: date):
    d = desde.replace(day=1)
    while d <= hasta:
        yield d
        d = (d + timedelta(days=32)).replace(day=1)


def _dt(d: date, hora: int = 9) -> datetime:
    return datetime(d.year, d.month, d.day, hora, 0, tzinfo=timezone.utc)


def _cuentas(db, ctx) -> list[dict]:
    """Empresas cliente con proyectos: proyectos, usuarios del portal y desde cuándo."""
    from app.models.client_portal import ClientUser, client_user_projects
    from app.models.clients import Client
    from app.models.project import Project
    proyectos: dict[str, list] = {}
    for p in db.execute(select(Project.id, Project.code, Project.client_id, Project.start_date, Project.currency)
                        .where(Project.organization_id == ctx.org_id, Project.client_id.isnot(None))).all():
        proyectos.setdefault(p.client_id, []).append(p)
    if not proyectos:
        return []
    usuarios: dict[str, set] = {}
    for cu in db.execute(select(ClientUser.id, ClientUser.client_org_id, ClientUser.project_id)
                         .where(ClientUser.organization_id == ctx.org_id)).all():
        if cu.client_org_id:
            usuarios.setdefault(cu.client_org_id, set()).add(cu.id)
    por_proyecto = {p.id: c for c, ps in proyectos.items() for p in ps}
    for cu_id, pid in db.execute(select(client_user_projects.c.client_user_id, client_user_projects.c.project_id)).all():
        if pid in por_proyecto:
            usuarios.setdefault(por_proyecto[pid], set()).add(cu_id)
    salida = []
    for c in db.execute(select(Client.id, Client.name, Client.created_at)
                        .where(Client.organization_id == ctx.org_id, Client.id.in_(list(proyectos)))
                        .order_by(Client.name)).all():
        ps = proyectos[c.id]
        inicio = min((p.start_date for p in ps if p.start_date), default=ctx.inicio)
        salida.append({"id": c.id, "nombre": c.name, "proyectos": ps, "usuarios": sorted(usuarios.get(c.id, ())),
                       "desde": max(inicio, ctx.inicio), "moneda": next((p.currency for p in ps if p.currency), "EUR")})
    return salida


def _informes(db, ctx, cuentas) -> dict:
    from app.models.portal_valor import DestinatarioDeInforme, InformeEjecutivo
    from app.services.portal_valor.informes import plantilla
    from app.services.textos_de_salida import TEXTOS  # noqa: F401 (carga el bloque del portal)
    filas, destinatarios, n = [], [], 0
    ultimo = (ctx.hoy.replace(day=1) - timedelta(days=1)).replace(day=1)
    for c in cuentas:
        resultados = ctx.rng.randint(2, 6)
        for mes in _meses(c["desde"], ultimo):
            n += 1
            conseguidos = min(resultados, int(resultados * min(1.0, (mes - c["desde"]).days / 1500)))
            resueltas = ctx.rng.randint(3, 40)
            datos = {"periodo": f"{mes:%Y-%m}", "cliente": c["nombre"],
                     "valor": {"resultados": resultados, "conseguidos": conseguidos,
                               "pct": round(100 * conseguidos / resultados), "destacados": []},
                     "servicio": {"resueltas": resueltas, "a_tiempo": int(resueltas * ctx.rng.uniform(.8, 1)),
                                  "abiertas": ctx.rng.randint(0, 8), "sla_pct": ctx.rng.randint(82, 100)},
                     "proyecto": {"avance_pct": min(100, 5 + (mes - c["desde"]).days // 12),
                                  "horas_mes": round(ctx.rng.uniform(40, 420), 1),
                                  "hitos_cumplidos": ctx.rng.randint(0, 2), "proximos_hitos": []}}
            borrador = mes == ultimo
            generado = _dt(mes + timedelta(days=34), 7)
            publicado = generado + timedelta(hours=ctx.rng.randint(2, 30))
            filas.append({"codigo": f"INF-{n:04d}", "client_id": c["id"], "periodo": f"{mes:%Y-%m}",
                          "estado": "borrador" if borrador else "publicado", "idioma": "es", "datos": datos,
                          "texto": plantilla(datos, "es"), "motor": "ia" if mes.year >= 2025 else "plantilla",
                          "generado_at": generado, "created_at": generado,
                          "publicado_at": None if borrador else publicado,
                          "enviar_desde": None if borrador else publicado + timedelta(hours=12),
                          "enviado_at": None if borrador else publicado + timedelta(hours=12),
                          "enviados": 0 if borrador else ctx.rng.randint(1, 3)})
        for i in range(ctx.rng.randint(1, 3)):
            destinatarios.append({"client_id": c["id"], "email": f"direccion{i + 1}.{n}@cliente.example.com",
                                  "nombre": ctx.nombre_persona(), "activo": True,
                                  "creado_por_client_user_id": c["usuarios"][0] if c["usuarios"] else None})
    ctx.insertar_masivo(db, InformeEjecutivo, filas)
    ctx.insertar_masivo(db, DestinatarioDeInforme, destinatarios)
    from app.db.seed_parts.historia._util_c import ajustar_numeracion
    ajustar_numeracion(db, ctx, "portal_informes_ejecutivos", "codigo", "INF-", "portal_informe")
    return {"portal_informes_ejecutivos": len(filas), "portal_informe_destinatarios": len(destinatarios)}


def _flujo(db, ctx) -> str:
    from app.models.billing_reports import ApprovalWorkflow
    from app.services.portal_valor.aprobaciones import asegurar_flujo
    asegurar_flujo(db, ctx.org_id)
    return db.execute(select(ApprovalWorkflow.id).where(ApprovalWorkflow.organization_id == ctx.org_id,
                                                        ApprovalWorkflow.entity_type == "portal_aprobacion")).scalar()


def _aprobaciones(db, ctx, cuentas, personas) -> dict:
    import uuid
    from app.models.billing_reports import ApprovalDecision, ApprovalRequest
    from app.models.portal_valor import AprobacionDelCliente
    wf = _flujo(db, ctx)
    fichas, solicitudes, decisiones, n = [], [], [], 0
    for c in cuentas:
        if not c["usuarios"]:
            continue
        fecha = c["desde"] + timedelta(days=ctx.rng.randint(20, 80))
        while fecha <= ctx.hoy:
            n += 1
            tipo, plantilla_titulo = ctx.rng.choice(TIPOS)
            titulo = plantilla_titulo.format(n=ctx.rng.randint(1, 6), area=ctx.rng.choice(AREAS),
                                             mes=f"{fecha:%m/%Y}")
            p = ctx.rng.choice(c["proyectos"])
            reciente = (ctx.hoy - fecha).days < 25
            estado = "pendiente" if reciente else ctx.elegir(("aprobada", "rechazada", "retirada"),
                                                             pesos=(80, 14, 6))
            importe = ctx.importe(2_000, 60_000) if tipo in ("presupuesto", "cambio_alcance") else None
            ficha_id, req_id = str(uuid.uuid4()), str(uuid.uuid4())
            creada = _dt(fecha, 10)
            decidida = creada + timedelta(days=ctx.rng.randint(1, 9), hours=ctx.rng.randint(0, 7))
            cliente = ctx.rng.choice(c["usuarios"])
            codigo = f"APC-{n:04d}"
            firma = None
            if estado in ("aprobada", "rechazada"):
                base = {"codigo": codigo, "titulo": titulo, "importe": float(importe) if importe else None}
                firma = {"nombre": ctx.nombre_persona(), "cargo": ctx.elegir(("Director financiero", "CEO",
                                                                             "Responsable de sistemas")),
                         "decision": "aprobar" if estado == "aprobada" else "rechazar",
                         "fecha": decidida.isoformat(), "ip": f"10.{n % 250}.0.{n % 200 + 1}",
                         "sha256": hashlib.sha256(json.dumps(base, sort_keys=True).encode()).hexdigest()}
            solicitante = ctx.rng.choice(personas)
            fichas.append({"id": ficha_id, "codigo": codigo, "client_id": c["id"], "project_id": p.id, "tipo": tipo,
                           "titulo": titulo, "descripcion": f"Para su revisión y firma: {titulo.lower()}.",
                           "importe": importe, "moneda": c["moneda"] if importe else None,
                           "approval_request_id": req_id, "estado": estado,
                           "fecha_limite": fecha + timedelta(days=15), "solicitado_por": solicitante,
                           "decidido_por_client_user_id": cliente if firma else None,
                           "decidido_at": decidida if estado != "pendiente" else None, "firma": firma,
                           "created_at": creada})
            final = {"aprobada": "approved", "rechazada": "rejected", "retirada": "cancelled"}.get(estado)
            solicitudes.append({"id": req_id, "workflow_id": wf, "entity_type": "portal_aprobacion",
                                "entity_id": ficha_id, "entity_summary": f"{codigo} · {titulo}",
                                "requested_by": solicitante, "current_step": 1, "status": final or "pending",
                                "final_decision": final, "completed_at": decidida if final else None,
                                "step_started_at": creada, "created_at": creada,
                                "contexto": json.dumps({"client_id": c["id"], "category": tipo,
                                                        "project_id": p.id})})
            if firma:
                decisiones.append({"request_id": req_id, "step_order": 1, "approver_id": None,
                                   "approver_client_user_id": cliente, "decision": final, "decided_at": decidida})
            fecha += timedelta(days=ctx.rng.randint(45, 120))
    ctx.insertar_masivo(db, ApprovalRequest, solicitudes)
    ctx.insertar_masivo(db, AprobacionDelCliente, fichas)
    ctx.insertar_masivo(db, ApprovalDecision, decisiones)
    from app.db.seed_parts.historia._util_c import ajustar_numeracion
    ajustar_numeracion(db, ctx, "portal_aprobaciones", "codigo", "APC-", "portal_aprobacion")
    return {"portal_aprobaciones": len(fichas), "approval_requests": len(solicitudes),
            "approval_decisions": len(decisiones)}


def _pagos(db, ctx, cuentas) -> dict:
    from app.models.billing_reports import Invoice
    from app.models.portal_valor import PagoDelPortal
    usuarios = {c["id"]: c["usuarios"] for c in cuentas}
    desde = ctx.hoy - timedelta(days=730)
    filas, n = [], 0
    for f in db.execute(select(Invoice.id, Invoice.client_id, Invoice.total, Invoice.currency, Invoice.paid_date)
                        .where(Invoice.organization_id == ctx.org_id, Invoice.status == "paid",
                               Invoice.client_id.in_(list(usuarios)), Invoice.paid_date >= desde)).all():
        if not usuarios.get(f.client_id) or ctx.rng.random() > .35:
            continue
        n += 1
        filas.append({"codigo": f"PAG-{n:04d}", "client_id": f.client_id, "invoice_id": f.id,
                      "client_user_id": ctx.rng.choice(usuarios[f.client_id]), "pasarela": "doble",
                      "referencia_externa": f"doble_{n:08x}", "importe": f.total or 0, "moneda": f.currency or "EUR",
                      "estado": "completado", "completado_at": _dt(f.paid_date, 11),
                      "created_at": _dt(f.paid_date, 10)})
    ctx.insertar_masivo(db, PagoDelPortal, filas)
    from app.db.seed_parts.historia._util_c import ajustar_numeracion
    ajustar_numeracion(db, ctx, "portal_pagos", "codigo", "PAG-", "portal_pago")
    return {"portal_pagos": len(filas)}


def _mantenimientos(db, ctx, cuentas) -> dict:
    from app.models.cab import MaintenanceWindow
    from app.models.fde import ClienteDespliegue
    despliegues: dict[str, list] = {}
    for d in db.execute(select(ClienteDespliegue.id, ClienteDespliegue.client_id)
                        .where(ClienteDespliegue.organization_id == ctx.org_id)).all():
        despliegues.setdefault(d.client_id, []).append(d.id)
    filas = []
    for c in cuentas:
        fecha = c["desde"] + timedelta(days=ctx.rng.randint(30, 120))
        while fecha <= ctx.hoy + timedelta(days=40):
            nombre, impacto = ctx.rng.choice(MANTENIMIENTOS)
            inicio = _dt(fecha, ctx.rng.choice((1, 2, 22)))
            filas.append({"name": nombre, "start_dt": inicio, "end_dt": inicio + timedelta(hours=ctx.rng.randint(1, 4)),
                          "environment": "production", "client_id": c["id"],
                          "despliegue_id": ctx.rng.choice(despliegues[c["id"]]) if despliegues.get(c["id"]) else None,
                          "visible_en_portal": True, "impacto": impacto, "nota_cliente": NOTAS[impacto],
                          "created_at": inicio - timedelta(days=10)})
            fecha += timedelta(days=ctx.rng.randint(60, 150))
        # Siempre uno próximo para la demo.
        prox = _dt(ctx.hoy + timedelta(days=ctx.rng.randint(3, 20)), 2)
        filas.append({"name": "Parche de seguridad mensual", "start_dt": prox, "end_dt": prox + timedelta(hours=2),
                      "environment": "production", "client_id": c["id"], "visible_en_portal": True,
                      "impacto": "sin_corte", "nota_cliente": NOTAS["sin_corte"], "created_at": prox - timedelta(days=7)})
    ctx.insertar_masivo(db, MaintenanceWindow, filas)
    return {"maintenance_windows": len(filas)}


def _transparencia(db, ctx, cuentas) -> dict:
    """Riesgos que ve el cliente (con su texto) y demos de entregas entregadas (actualiza filas existentes)."""
    from app.models.pipeline import Risk
    from app.models.resources import Deliverable
    pids = [p.id for c in cuentas for p in c["proyectos"]]
    riesgos = db.execute(select(Risk.id).where(Risk.organization_id == ctx.org_id, Risk.project_id.in_(pids))).all()
    visibles = [r for (r,) in riesgos if ctx.rng.random() < .3]
    for i, rid in enumerate(visibles):
        db.execute(update(Risk).where(Risk.id == rid).values(visible_en_portal=True,
                                                             descripcion_cliente=RIESGOS[i % len(RIESGOS)]))
    entregas = db.execute(select(Deliverable.id, Deliverable.code).where(
        Deliverable.organization_id == ctx.org_id, Deliverable.project_id.in_(pids))).all()
    demos = [e for e in entregas if ctx.rng.random() < .25]
    for e in demos:
        db.execute(update(Deliverable).where(Deliverable.id == e.id)
                   .values(demo_url=f"https://demo.example.com/{e.code.lower()}"))
    return {"risks (visibles en el portal)": len(visibles), "deliverables (con demo)": len(demos)}


def _peticiones(db, ctx, cuentas) -> int:
    """Peticiones del portal (origen «portal») de cada empresa con usuarios: lo que luego se vota."""
    from app.models.client_portal import FeatureRequest, FeatureRequestPriority, FeatureRequestStatus
    estados = (FeatureRequestStatus.new, FeatureRequestStatus.reviewing, FeatureRequestStatus.estimated,
               FeatureRequestStatus.approved, FeatureRequestStatus.in_development, FeatureRequestStatus.done,
               FeatureRequestStatus.rejected)
    filas = []
    for c in cuentas:
        if not c["usuarios"]:
            continue
        for titulo in ctx.elegir(PETICIONES, k=ctx.rng.randint(3, 6)):
            filas.append({"code": ctx.codigo("FR", 4), "project_id": ctx.elegir(c["proyectos"]).id,
                          "client_id": ctx.elegir(c["usuarios"]), "title": titulo,
                          "priority": ctx.elegir(list(FeatureRequestPriority)),
                          "status": ctx.elegir(estados, pesos=(3, 3, 2, 2, 2, 2, 1)), "origen": "portal",
                          "submitted_at": _dt(ctx.fecha(max(c["desde"], ctx.hoy - timedelta(days=720)), ctx.hoy))})
    for i, f in enumerate(filas):
        f.update(_ficha(f["title"], f["status"].value, i))
    return len(ctx.insertar_masivo(db, FeatureRequest, filas))


def _ficha(titulo: str, estado: str, i: int) -> dict:
    """Explicación, justificación, área y respuesta del equipo (sin tocar el generador: la demo sigue igual)."""
    descripcion, justificacion, area = DETALLE_DE_PETICION[titulo]
    datos = {"description": descripcion, "business_justification": justificacion, "affected_area": area,
             "pm_response": RESPUESTA_DEL_EQUIPO.get(estado),
             # Mismas claves en todas las filas: la inserción masiva no admite filas con columnas distintas.
             "estimated_hours": None, "estimated_delivery_weeks": None, "estimated_cost": None}
    if estado in ("estimated", "approved", "in_development", "done"):
        horas = 8 * (2 + i % 6)
        datos.update(estimated_hours=horas, estimated_delivery_weeks=1 + i % 5, estimated_cost=horas * 70)
    return datos


def _votos(db, ctx, cuentas) -> dict:
    from app.models.client_portal import FeatureRequest
    from app.models.portal_valor import VotoDelPortal
    creadas = _peticiones(db, ctx, cuentas)
    filas = []
    for c in cuentas:
        if not c["usuarios"]:
            continue
        frs = db.execute(select(FeatureRequest.id, FeatureRequest.submitted_at, FeatureRequest.status).where(
            FeatureRequest.organization_id == ctx.org_id,
            FeatureRequest.project_id.in_([p.id for p in c["proyectos"]]))).all()
        for fr in frs:
            for u in ctx.rng.sample(c["usuarios"], k=ctx.rng.randint(0, len(c["usuarios"]))):
                creada = (fr.submitted_at or _dt(c["desde"])) + timedelta(days=ctx.rng.randint(1, 60))
                hecho = str(getattr(fr.status, "value", fr.status)) == "done"
                filas.append({"client_id": c["id"], "feature_request_id": fr.id, "client_user_id": u,
                              "created_at": creada, "avisado_at": creada + timedelta(days=90) if hecho else None})
    ctx.insertar_masivo(db, VotoDelPortal, filas)
    return {"feature_requests": creadas, "portal_votos": len(filas)}


def sembrar(db, ctx) -> dict[str, int]:
    from app.models.user import User, UserRole
    cuentas = _cuentas(db, ctx)
    if not cuentas:
        return {}
    personas = [u for (u,) in db.execute(select(User.id).where(
        User.organization_id == ctx.org_id, User.is_active.is_(True),
        User.role.in_((UserRole.pm, UserRole.team_lead, UserRole.employee))).order_by(User.username))] or \
        [u for (u,) in db.execute(select(User.id).where(User.organization_id == ctx.org_id).limit(1))]
    recuento: dict[str, int] = {}
    for paso in (lambda: _informes(db, ctx, cuentas), lambda: _aprobaciones(db, ctx, cuentas, personas),
                 lambda: _pagos(db, ctx, cuentas), lambda: _mantenimientos(db, ctx, cuentas),
                 lambda: _transparencia(db, ctx, cuentas), lambda: _votos(db, ctx, cuentas)):
        recuento.update(paso())
    return recuento
