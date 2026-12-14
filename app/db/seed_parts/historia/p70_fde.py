"""Historia · contecflow para FDE (PENDIENTE 75, docs/FDE.md §4): diez años de cuentas desplegadas.

ORDEN 70 (lo reservó el coordinador): usa la siembra base (`usuarios`, `clientes`, `proyectos` precargados en
`ctx`). Datos 100 % ficticios y reproducibles (`ctx.rng`):

- asignaciones FDE ↔ cliente con rotaciones (líder, FDE y apoyo; las antiguas terminadas);
- despliegues por cliente en dev/pre/pro con repositorio y su **historial en `git_deployments`** (versiones
  mensuales desde el alta: el historial sale de ahí, no de una tabla propia);
- resultados de valor con **mediciones mensuales** (manual, BI o integración) y ahorro estimado;
- peticiones de campo (`feature_requests` con `origen = campo`) agrupadas en **necesidades** de varios clientes;
- **activos reutilizables** usados en varios clientes (y despliegues) con la versión usada;
- **incorporaciones** de fuentes de datos en todas las fases (de «acceso pedido» a «validada por» el cliente);
- **estancias** en cliente in situ y en remoto sin solapes por persona;
- competencias FDE, ruta formativa y plantilla de evaluación (`carrera`; el rol de ejemplo y su menú se preparan
  desde la pantalla con `org.administrar`, porque escriben un ajuste de la empresa con su propio commit).

Idempotente por la marca de `sembrar_historia` (una entrada `SEED_HISTORIA` por módulo).
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select

ORDEN = 70

ENTORNOS = (("pro", "production"), ("pre", "staging"), ("dev", "development"))
INDICADORES = (
    ("Tiempo de cierre contable", "días", 12, 4, 60_000), ("Tickets resueltos sin escalar", "%", 55, 85, 40_000),
    ("Horas de conciliación manual al mes", "h", 320, 60, 90_000), ("Pedidos procesados al día", "pedidos", 800, 1500, 120_000),
    ("Exactitud de la previsión de demanda", "%", 62, 88, 75_000), ("Tiempo medio de alta de cliente", "días", 9, 2, 30_000),
)
FUENTES = ("ERP financiero", "CRM", "Almacén de datos", "Ficheros de nóminas", "Plataforma de comercio electrónico",
           "Sistema de incidencias", "Hojas de cálculo de previsión", "Registro de sensores")
ACTIVOS = (
    ("Conector ERP genérico", "conector"), ("Script de migración de maestros", "script"),
    ("Transformación de asientos contables", "transformacion"), ("Plantilla Terraform multi-región", "plantilla_despliegue"),
    ("Prompt de clasificación de tickets", "prompt"), ("Cuadro de valor entregado", "cuadro_bi"),
    ("Conector CRM", "conector"), ("Validador de calidad de datos", "script"), ("Plantilla Helm de la plataforma", "plantilla_despliegue"),
    ("Cuadro de salud de la cuenta", "cuadro_bi"), ("Prompt de resumen de reuniones", "prompt"),
    ("Normalizador de direcciones", "transformacion"),
)
NECESIDADES = (
    ("Exportar informes a Excel con formato", "media"), ("Inicio de sesión único con el directorio del cliente", "alta"),
    ("API de importación masiva", "alta"), ("Auditoría de cambios exportable", "media"),
    ("Panel de valor para el comité de dirección", "critica"), ("Conector con SAP S/4HANA", "alta"),
    ("Modo sin conexión en móvil", "baja"), ("Plantillas de despliegue en la nube del cliente", "media"),
)
# 14-12-2026: las peticiones de campo traen explicación, justificación y área, como las del portal (p71),
# para que la ficha de la petición tenga algo que leer. Sin llamadas al generador: el resto de la demo no cambia.
DETALLE_DE_CAMPO = {
    "Exportar informes a Excel con formato": (
        "Necesitamos sacar los informes mensuales a Excel conservando colores, totales y anchos de columna.\n\n"
        "Hoy los exportamos en CSV y alguien del equipo los rehace a mano antes de cada comité.",
        "Ahorra unas 4 horas al mes por informe y evita errores al copiar cifras.", "Informes"),
    "Inicio de sesión único con el directorio del cliente": (
        "Queremos entrar con las cuentas corporativas de nuestro directorio, sin usuario y contraseña aparte.\n\n"
        "Las altas y bajas de personal deben reflejarse solas.",
        "Lo exige nuestra política de seguridad; sin ello no podemos ampliar el número de usuarios.", "Seguridad"),
    "API de importación masiva": (
        "Cargar de una vez miles de registros (proyectos, horas, contactos) desde nuestros sistemas.\n\n"
        "Hoy solo podemos hacerlo de uno en uno o con ficheros pequeños.",
        "Sin carga masiva la migración del resto de divisiones se alarga meses.", "Integraciones"),
    "Auditoría de cambios exportable": (
        "Poder descargar quién cambió qué y cuándo, filtrado por fechas y por proyecto.\n\n"
        "Lo piden nuestros auditores externos una vez al año.",
        "Requisito de la auditoría anual; hoy se prepara a mano con capturas.", "Cumplimiento"),
    "Panel de valor para el comité de dirección": (
        "Un panel de una página con el valor entregado, el ahorro y los riesgos abiertos, listo para el comité.\n\n"
        "Que se pueda proyectar y exportar a PDF.",
        "El comité decide la renovación del contrato con estas cifras.", "Dirección"),
    "Conector con SAP S/4HANA": (
        "Sincronizar pedidos, facturas y centros de coste con nuestro SAP S/4HANA.\n\n"
        "Ahora se introducen dos veces, en SAP y aquí.",
        "Elimina la doble entrada y los descuadres de cierre de mes.", "Integraciones"),
    "Modo sin conexión en móvil": (
        "Que los técnicos de campo puedan registrar partes sin cobertura y que se envíen al recuperarla.",
        "En planta y en sótanos no hay cobertura; hoy apuntan en papel.", "Movilidad"),
    "Plantillas de despliegue en la nube del cliente": (
        "Plantillas para desplegar los entornos en nuestra propia cuenta de nube, con nuestras reglas de red.",
        "Nuestra política obliga a alojar los datos en cuentas propias.", "Infraestructura"),
}
FASES = ("acceso_pedido", "acceso_concedido", "conectada", "calidad_revisada", "mapeo_hecho", "validada_por")
CIUDADES = ("Madrid", "Barcelona", "Valencia", "Bilbao", "Sevilla", "Lisboa", "París", "Múnich")


def _meses(desde: date, hasta: date):
    d = desde.replace(day=1)
    while d <= hasta:
        yield d
        d = (d + timedelta(days=32)).replace(day=1)


def _personas(db, ctx) -> list[str]:
    from app.models.user import User, UserRole
    filas = db.execute(select(User.id).where(User.organization_id == ctx.org_id, User.is_active.is_(True),
                                             User.role.in_((UserRole.employee, UserRole.team_lead, UserRole.pm)))
                       .order_by(User.username)).all()
    return [f[0] for f in filas]


def _clientes(db, ctx) -> list[tuple[str, str]]:
    from app.models.clients import Client
    from app.models.project import Project
    con_proyecto = {c for (c,) in db.execute(select(Project.client_id).where(
        Project.organization_id == ctx.org_id, Project.client_id.isnot(None)).distinct())}
    filas = db.execute(select(Client.id, Client.name).where(Client.organization_id == ctx.org_id)
                       .order_by(Client.name)).all()
    return [(i, n) for i, n in filas if i in con_proyecto][:14] or [(i, n) for i, n in filas][:14]


#: Personas con las que se entra en la demo: cada una lidera al menos una cuenta vigente (13-12-2026: con el sorteo,
#: `ana.torres` veía «No llevas ninguna cuenta» en FDE; en la demo no puede quedar nada vacío).
PERSONAS_DE_LA_DEMO = ("ana.torres", "luis.vega", "marta.gil", "carlos.ruiz", "sara.lope", "diego.mora", "elena.pardo")


def _fijos(db, ctx, personas) -> list[str]:
    from app.models.user import User
    ids = dict(db.execute(select(User.username, User.id).where(User.organization_id == ctx.org_id,
                                                               User.username.in_(PERSONAS_DE_LA_DEMO))).all())
    return [ids[u] for u in PERSONAS_DE_LA_DEMO if u in ids and ids[u] in personas]


def _asignaciones(ctx, clientes, personas, fijos=()) -> tuple[list[dict], dict]:
    """Rotaciones de 1-3 años; la última vigente. Devuelve filas y {cliente: [(user, desde, hasta)]}.
    Las primeras cuentas las lidera, vigente y sin rotar, una persona de `fijos` (las de entrar en la demo)."""
    filas, por_cliente = [], {}
    for n, (cid, _) in enumerate(clientes):
        por_cliente[cid] = []
        inicio = ctx.fecha(ctx.inicio, ctx.hoy - timedelta(days=400))
        equipo = ctx.elegir(personas, k=min(len(personas), ctx.rng.randint(2, 4)))
        fijo = fijos[n] if n < len(fijos) else None
        if fijo:
            equipo = [fijo] + [u for u in equipo if u != fijo]
            filas.append({"user_id": fijo, "client_id": cid, "papel": "lider", "desde": inicio, "hasta": None})
            por_cliente[cid].append((fijo, inicio, ctx.hoy))
        for i, uid in enumerate(equipo):
            if fijo and i == 0:
                continue
            papel = ("lider", "fde", "apoyo")[min(i, 2)]
            desde = inicio
            while desde < ctx.hoy:
                hasta = desde + timedelta(days=ctx.rng.randint(365, 1100))
                vigente = hasta >= ctx.hoy
                filas.append({"user_id": uid, "client_id": cid, "papel": papel, "desde": desde,
                              "hasta": None if vigente else hasta})
                por_cliente[cid].append((uid, desde, ctx.hoy if vigente else hasta))
                if vigente:
                    break
                # Rota: la siguiente etapa la lleva otra persona con el mismo papel.
                uid = ctx.elegir(personas)
                desde = hasta + timedelta(days=1)
    return filas, por_cliente


def _despliegues(db, ctx, clientes, por_cliente) -> tuple[dict, dict]:
    from app.models.fde import ClienteDespliegue as D
    from app.models.git_integration import DeployStatus, GitDeployment as G, GitProvider
    filas, git, por_cliente_dsp = [], [], {}
    for cid, nombre in clientes:
        alta = min(d for _u, d, _h in por_cliente[cid])
        repo = f"demo-fde/{ctx.usuario_de(nombre).replace('.', '-')}-plataforma"
        entornos = ENTORNOS if ctx.rng.random() < 0.7 else ENTORNOS[:1]
        alojamiento = ctx.elegir(("nube_propia", "nube_cliente", "local"), pesos=(5, 3, 1))
        por_cliente_dsp[cid] = []
        for entorno, git_env in entornos:
            version, n, ultimo = None, 0, None
            for mes in _meses(alta, ctx.hoy):
                if ctx.rng.random() < 0.55:
                    continue
                n += 1
                version = f"{mes.year % 100}.{mes.month}.{n}"
                estado = DeployStatus.failure if ctx.rng.random() < 0.06 else DeployStatus.success
                cuando = ctx.instante(mes, min(mes + timedelta(days=27), ctx.hoy))
                ultimo = max(ultimo or cuando, cuando)
                git.append({"provider": GitProvider.github, "repo_full_name": repo, "environment": git_env,
                            "status": estado, "sha": f"v{version}", "deployed_at": cuando, "created_at": cuando,
                            "updated_at": cuando})
            responsable = ctx.elegir([u for u, _d, _h in por_cliente[cid]])
            fila = {"client_id": cid, "codigo": ctx.codigo("DSP", 4), "nombre": f"{nombre} · {entorno.upper()}",
                    "entorno": entorno, "alojamiento": alojamiento,
                    "region": ctx.elegir(("eu-west-1", "eu-central-1", "eu-south-2", "on-premise")),
                    "version": version, "url": f"https://{entorno}.{ctx.usuario_de(nombre).replace('.', '-')}.example.com",
                    "estado": ctx.elegir(("activo", "activo", "activo", "degradado", "caido")) if entorno == "pro" else "activo",
                    "responsable_user_id": responsable,
                    "configuracion": {"zona_horaria": "Europe/Madrid", "replicas": ctx.rng.randint(1, 6),
                                      "modulos": ctx.elegir(("finanzas", "proyectos", "soporte", "bi"), k=2)},
                    "credenciales_ref": f"pam://cofre-clientes/{ctx.usuario_de(nombre)}/{entorno}",
                    "repositorio": repo, "entorno_git": git_env,
                    "runbook": f"# Runbook {entorno.upper()}\n\n1. Comprobar salud.\n2. Desplegar con la plantilla.\n"
                               "3. Verificar y avisar al cliente.",
                    "is_active": True, "created_at": ctx.instante(alta, alta + timedelta(days=30))}
            # 13-12-2026 (PENDIENTE 74): «actualizado» = su último despliegue (antes, el día de la siembra en todos).
            fila["updated_at"] = max(ultimo or fila["created_at"], fila["created_at"])
            filas.append(fila)
            por_cliente_dsp[cid].append(fila)
    ids = ctx.insertar_masivo(db, D, filas)
    for f, i in zip(filas, ids, strict=True):
        f["id"] = i
    return {"cliente_despliegues": len(ids), "git_deployments": len(ctx.insertar_masivo(db, G, git))}, por_cliente_dsp


def _contactos(db, ctx) -> dict:
    from app.models.clients import ClientContact
    salida: dict[str, list] = {}
    for cid, ident in db.execute(select(ClientContact.client_id, ClientContact.id).where(
            ClientContact.organization_id == ctx.org_id)):
        salida.setdefault(cid, []).append(ident)
    return salida


def _valor(db, ctx, clientes, por_cliente, contactos) -> dict:
    from app.models.fde import ValorMedicion as M, ValorResultado as R
    resultados, mediciones = [], []
    for cid, _ in clientes:
        alta = min(d for _u, d, _h in por_cliente[cid])
        for indicador, unidad, partida, objetivo, ahorro in ctx.elegir(INDICADORES, k=ctx.rng.randint(2, 4)):
            inicio = ctx.fecha(alta, max(alta, ctx.hoy - timedelta(days=200)))
            meses = list(_meses(inicio, ctx.hoy))
            cumple = ctx.rng.random() < 0.6
            fin = meses[min(len(meses) - 1, ctx.rng.randint(6, 30))] if cumple else None
            estado = "conseguido" if cumple and fin and fin < ctx.hoy - timedelta(days=60) else \
                ctx.elegir(("en_curso", "en_curso", "no_conseguido", "propuesto"))
            rid = len(resultados)
            resultados.append({"codigo": ctx.codigo("VAL", 4), "client_id": cid, "indicador": indicador,
                               "unidad": unidad, "valor_partida": partida, "objetivo": objetivo,
                               "fecha_comprometida": inicio + timedelta(days=ctx.rng.randint(180, 720)),
                               "estado": estado, "responsable_contacto_id": ctx.elegir(contactos.get(cid) or [None]),
                               "ahorro_anual": float(ahorro), "publicado_en_portal": ctx.rng.random() < 0.5,
                               "created_at": ctx.instante(inicio, inicio)})
            if estado == "propuesto":
                continue
            pasos = max(1, len(meses) if not fin else meses.index(fin) + 1)
            for n, mes in enumerate(meses):
                avance = min(1.0, (n + 1) / pasos) * (1.0 if cumple else 0.7)
                valor = partida + (objetivo - partida) * avance + ctx.rng.uniform(-0.04, 0.04) * abs(objetivo - partida)
                mediciones.append({"_r": rid, "fecha": mes + timedelta(days=27), "valor": round(valor, 2),
                                   "fuente": ctx.elegir(("manual", "bi", "integracion"), pesos=(2, 3, 2))})
    ids = ctx.insertar_masivo(db, R, resultados)
    for m in mediciones:
        m["resultado_id"] = ids[m.pop("_r")]
    mediciones = [m for m in mediciones if m["fecha"] <= ctx.hoy]
    return {"valor_resultados": len(ids), "valor_mediciones": len(ctx.insertar_masivo(db, M, mediciones))}


def _campo(db, ctx, clientes, personas) -> dict:
    from app.models.client_portal import FeatureRequest as F, FeatureRequestPriority, FeatureRequestStatus
    from app.models.epics import Epic
    from app.models.fde import NecesidadDeProducto as N, NecesidadPeticion as NP
    from app.models.project import Project
    proyectos: dict[str, list] = {}
    for pid, cid in db.execute(select(Project.id, Project.client_id).where(
            Project.organization_id == ctx.org_id, Project.client_id.isnot(None))):
        proyectos.setdefault(cid, []).append(pid)
    epicas = [e for (e,) in db.execute(select(Epic.id).where(Epic.organization_id == ctx.org_id).limit(40))]
    peticiones, necesidades, enlaces = [], [], []
    for n, (titulo, urgencia) in enumerate(NECESIDADES):
        estado = ctx.elegir(("abierta", "abierta", "aceptada", "entregada", "descartada"))
        necesidades.append({"codigo": ctx.codigo("NEC", 4), "titulo": titulo, "estado": estado, "urgencia": urgencia,
                            "descripcion": f"Varias cuentas piden: {titulo.lower()}.",
                            "epic_id": ctx.elegir(epicas) if estado in ("aceptada", "entregada") and epicas else None,
                            "created_by_user_id": ctx.elegir(personas), "created_at": ctx.instante()})
        for cid, _ in ctx.elegir(clientes, k=ctx.rng.randint(2, 5)):
            if not proyectos.get(cid):
                continue
            enlaces.append((n, len(peticiones)))
            peticiones.append({"code": ctx.codigo("FR", 4), "project_id": ctx.elegir(proyectos[cid]),
                               "title": titulo, "description": DETALLE_DE_CAMPO[titulo][0],
                               "business_justification": DETALLE_DE_CAMPO[titulo][1],
                               "affected_area": DETALLE_DE_CAMPO[titulo][2],
                               "priority": ctx.elegir(list(FeatureRequestPriority)),
                               "status": ctx.elegir((FeatureRequestStatus.new, FeatureRequestStatus.reviewing,
                                                     FeatureRequestStatus.approved, FeatureRequestStatus.in_development,
                                                     FeatureRequestStatus.done)),
                               "origen": "campo", "submitted_at": ctx.instante()})
    ids_f = ctx.insertar_masivo(db, F, peticiones)
    ids_n = ctx.insertar_masivo(db, N, necesidades)
    filas_np = [{"necesidad_id": ids_n[a], "feature_request_id": ids_f[b]} for a, b in enlaces]
    return {"feature_requests": len(ids_f), "necesidades_de_producto": len(ids_n),
            "necesidad_peticiones": len(ctx.insertar_masivo(db, NP, filas_np))}


def _activos(db, ctx, clientes, personas, despliegues) -> dict:
    from app.models.fde import ActivoReutilizable as A, ActivoUso as U
    activos = [{"codigo": ctx.codigo("ACT", 4), "nombre": nombre, "tipo": tipo,
                "descripcion": f"{nombre}: pieza reutilizable entre cuentas.",
                "repositorio": f"demo-fde/activos/{ctx.usuario_de(nombre).replace('.', '-')}",
                "version": f"{ctx.rng.randint(1, 4)}.{ctx.rng.randint(0, 9)}.0", "autor_user_id": ctx.elegir(personas),
                "estado": ctx.elegir(("validado", "validado", "borrador", "obsoleto")),
                "created_at": ctx.instante()} for nombre, tipo in ACTIVOS]
    ids = ctx.insertar_masivo(db, A, activos)
    usos = []
    for i, a in zip(ids, activos, strict=True):
        for cid, _ in ctx.elegir(clientes, k=ctx.rng.randint(2, 6)):
            dsp = ctx.elegir(despliegues.get(cid) or [None])
            usos.append({"activo_id": i, "client_id": cid, "despliegue_id": dsp["id"] if dsp else None,
                         "version_usada": a["version"], "desde": ctx.fecha()})
    return {"activos_reutilizables": len(ids), "activo_usos": len(ctx.insertar_masivo(db, U, usos))}


def _incorporacion(db, ctx, clientes, por_cliente, contactos) -> dict:
    from app.models.fde import IncorporacionFuente as F
    filas = []
    for cid, _ in clientes:
        equipo = [u for u, _d, _h in por_cliente[cid]]
        for nombre in ctx.elegir(FUENTES, k=ctx.rng.randint(2, 4)):
            hechas = ctx.rng.randint(0, len(FASES))
            fecha = ctx.fecha(ctx.inicio, ctx.hoy - timedelta(days=120))
            fases = {}
            for fase in FASES[:hechas]:
                fecha = min(ctx.hoy, fecha + timedelta(days=ctx.rng.randint(2, 25)))
                dato = {"fecha": fecha.isoformat(), "por": ctx.elegir(equipo)}
                if fase == "calidad_revisada":
                    dato["resultado"] = ctx.elegir(("ok", "con_reservas", "ko"), pesos=(5, 3, 1))
                if fase == "validada_por" and contactos.get(cid):
                    dato["contacto"] = ctx.elegir(contactos[cid])
                fases[fase] = dato
            filas.append({"codigo": ctx.codigo("FUE", 4), "client_id": cid, "nombre": nombre, "fases": fases,
                          "responsable_contacto_id": ctx.elegir(contactos.get(cid) or [None])})
    return {"incorporacion_fuentes": len(ctx.insertar_masivo(db, F, filas))}


def _estancias(db, ctx, por_cliente) -> dict:
    from app.models.fde import EstanciaEnCliente as E
    filas, ocupado = [], {}
    tramos = sorted((d, u, cid, h) for cid, lista in por_cliente.items() for u, d, h in lista)
    for desde, uid, cid, hasta in tramos:
        dia = max(desde, ocupado.get(uid, desde))
        while dia < hasta:
            dia += timedelta(days=ctx.rng.randint(10, 60))
            fin = dia + timedelta(days=ctx.rng.randint(1, 4))
            if fin > hasta or fin > ctx.hoy + timedelta(days=30):
                break
            modalidad = ctx.elegir(("in_situ", "remoto"), pesos=(3, 2))
            filas.append({"codigo": ctx.codigo("EST", 5), "user_id": uid, "client_id": cid, "desde": dia,
                          "hasta": fin, "modalidad": modalidad,
                          "ubicacion": ctx.elegir(CIUDADES) if modalidad == "in_situ" else None})
            dia = fin + timedelta(days=1)
        ocupado[uid] = max(ocupado.get(uid, dia), dia)
    return {"estancias_en_cliente": len(ctx.insertar_masivo(db, E, filas))}


def sembrar(db, ctx) -> dict[str, int]:
    from app.models.fde import AsignacionFde
    personas, clientes = _personas(db, ctx), _clientes(db, ctx)
    if not personas or not clientes:
        print("  historia.p70_fde: sin personas o clientes en la siembra base; nada que sembrar")
        return {}
    filas, por_cliente = _asignaciones(ctx, clientes, personas, _fijos(db, ctx, personas))
    recuento = {"fde_asignaciones": len(ctx.insertar_masivo(db, AsignacionFde, filas))}
    contactos = _contactos(db, ctx)
    parcial, despliegues = _despliegues(db, ctx, clientes, por_cliente)
    recuento.update(parcial)
    recuento.update(_valor(db, ctx, clientes, por_cliente, contactos))
    recuento.update(_campo(db, ctx, clientes, personas))
    recuento.update(_activos(db, ctx, clientes, personas, despliegues))
    recuento.update(_incorporacion(db, ctx, clientes, por_cliente, contactos))
    recuento.update(_estancias(db, ctx, por_cliente))
    recuento.update(_carrera(db, ctx))
    return recuento


def _carrera(db, ctx) -> dict:
    """Competencias FDE, ruta formativa y plantilla de evaluación (el servicio, sin su commit)."""
    from app.services.fde import carrera
    lengua = carrera._idioma(db, ctx.org_id)
    with db.begin_nested():
        competencias = carrera._competencias(db, ctx.org_id, lengua)
        cursos = carrera._cursos(db, ctx.org_id, lengua)
        evaluacion = carrera._evaluacion(db, None, ctx.org_id, lengua)
    return {"skills": competencias, "training_courses": cursos, "review_cycles": evaluacion}
