"""Historia (ORDEN 67): colaboración, portal, avisos, reuniones, encuestas, formularios, auditorías,
certificaciones, GRC y OKR de 10 años de uso.

Todo cuelga de la plantilla, los clientes y los proyectos ya sembrados (`_util_c.cargar_base`):

- **Chat interno**: un equipo por departamento y uno de toda la empresa, canales de área, de proyecto
  (con su equipo), directos y grupos; conversaciones de trabajo con sentido (despliegues, revisiones,
  incidencias, demos, guardias…), hilos, menciones, reacciones, lecturas, fijados, guardados, ediciones
  y llamadas con transcripción.
- **Portal de clientes**: políticas por tema, conversaciones por cliente y proyecto con sus participantes,
  mensajes (con notas internas), reacciones y ediciones; mensajes heredados del portal (`client_messages`).
- **Avisos** (`notifications`) de todos los tipos del enum, coherentes con tareas, riesgos y proyectos, y
  menciones en tareas (`mentions`).
- **Reuniones** (`ai_meetings`) con acta: resumen, decisiones, riesgos, participantes, fragmentos y acciones
  enlazadas a tareas.
- **Encuestas**: NPS trimestral por cliente con tendencia propia (algunos se deterioran) y encuestas de
  satisfacción por proyecto; formularios públicos con sus envíos.
- **Auditorías** sobre el catálogo del código (tipos, plantillas, niveles LPA): programas anuales, planes,
  ámbitos, auditorías con respuestas, hallazgos, acciones y evidencias.
- **Certificaciones** sobre la biblioteca del código (marcos y controles): programas, aplicabilidad, pruebas,
  evidencias, entidades, auditores, certificados e incidentes NIS2.
- **GRC**: evidencias de cumplimiento y violaciones de segregación de funciones (reglas por defecto).
- **OKR** trimestrales y anuales con resultados clave y seguimientos; campañas 360 si faltan.

Códigos con la serie numérica de cada servicio (`AUD-0001`, `HAL-0001`, `PRA-0001`, `PLA-0001`,
`CERT-0001`, `NIS2-0001`) y la numeración común ajustada al final.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import text

from app.db.seed_parts.historia._contexto import _sin_tildes
from app.db.seed_parts.historia._util_b import M, Recuento, js
from app.db.seed_parts.historia._util_c import ajustar_numeracion, cargar_base, utc_dt

ORDEN = 67

UTC = timezone.utc
#: Nada sembrado después de ahora (el último día no llega al futuro).
AHORA = datetime.now(UTC) - timedelta(minutes=5)


def _id() -> str:
    return str(uuid.uuid4())


def _slug(texto: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", _sin_tildes(texto).lower()).strip("-")
    return s[:60] or "canal"


def _nombre_corto(nombre: str) -> str:
    partes = nombre.split()
    return " ".join(partes[:2]) if len(partes) > 1 else nombre


# ═══════════════════════════════════════════════════════════════════════════════
# Textos
# ═══════════════════════════════════════════════════════════════════════════════
#: Conversaciones de canal de proyecto. Marcadores: {p} proyecto, {c} cliente, {t}/{t2} tareas, {n} número,
#: {s} sprint, {v} versión, {d} día, {h} hora, {@} mención a otra persona del canal.
DIALOGOS_PROYECTO = [
    ["Buenos días. Hoy toca planificación del sprint {s} de {p}: a las {h} en la sala grande.",
     "Llevo preparada la propuesta de alcance; quedan {n} historias sin estimar.",
     "{@} ¿puedes repasar antes la estimación de «{t}»? Creo que se nos quedó corta.",
     "Sí, la reviso ahora. Me parece más bien de 8 puntos que de 5.",
     "Perfecto, lo ajustamos en la reunión."],
    ["Desplegada la versión {v} en preproducción.",
     "¿Incluye la corrección de «{t}»?",
     "Sí, y también el cambio de textos que pidió {c}.",
     "Lanzo las pruebas de regresión y os digo algo antes de las {h}.",
     "Regresión en verde salvo un aviso menor en el informe mensual, nada bloqueante.",
     "Entonces lo pasamos a producción el {d} en la ventana habitual."],
    ["{c} pide adelantar la entrega de «{t}» una semana. ¿Lo vemos viable?",
     "Con el equipo actual no: tendríamos que sacar «{t2}» del sprint.",
     "Lo hablo con su responsable y les propongo partir la entrega en dos.",
     "Me parece lo más sensato. Que quede reflejado como cambio de alcance.",
     "Hecho, abro la solicitud de cambio y la enlazo aquí."],
    ["Atención: el entorno de integración de {c} no responde desde las {h}.",
     "Confirmado, nos da timeout en la API de pedidos.",
     "He abierto incidencia con su equipo de sistemas.",
     "Mientras tanto seguimos con los tests en local con los datos simulados.",
     "Vuelve a responder. Era un certificado caducado en su balanceador.",
     "Gracias. Lo apunto en la lista de riesgos como dependencia externa."],
    ["Revisión de código de «{t}» lista, {@} cuando puedas échale un ojo.",
     "Mirado. Dos comentarios: falta un test del caso sin datos y el nombre de una variable.",
     "Corregido y subido.",
     "Aprobado. Puedes fusionarlo."],
    ["Recordatorio: el {d} es la demo con {c}. ¿Quién la presenta?",
     "La presento yo; {@} me acompañas para la parte técnica?",
     "Claro. Preparo los datos de ejemplo y el guion de 20 minutos.",
     "Incluid el cuadro de mando nuevo, es lo que más les interesa.",
     "Apuntado."],
    ["Retro del sprint {s}: lo mejor, que cerramos todo lo comprometido.",
     "Lo peor, las interrupciones por soporte; perdimos casi {n} horas.",
     "Propongo una persona de guardia rotativa para el soporte durante el sprint.",
     "De acuerdo. Lo probamos en el siguiente y lo valoramos en la próxima retro."],
    ["El consumo de horas de {p} va al {n} % con el 60 % del plazo.",
     "Es por el rediseño de la integración, que no estaba en la estimación inicial.",
     "Hay que comunicarlo ya al cliente y valorar si es cambio de alcance.",
     "Preparo un resumen con el detalle de horas por tarea para la reunión del {d}."],
    ["¿Alguien sabe dónde está el acta de la reunión de arranque con {c}?",
     "En la carpeta del proyecto, dentro de «Actas y seguimiento».",
     "Gracias, la tenía buscada en el correo."],
    ["Bloqueado con «{t}»: necesitamos los accesos a la base de datos de {c}.",
     "Los pedí el lunes. {@} ¿puedes insistir con su responsable de sistemas?",
     "Hecho. Me dicen que hoy antes de las {h} los tenemos.",
     "Ya tengo acceso. Desbloqueado."],
    ["Cerrada la fase de análisis de {p}. Documento funcional aprobado por {c}.",
     "¡Bien! Empezamos construcción el {d}.",
     "Subo el plan de sprints actualizado a la wiki del proyecto."],
    ["Se ha detectado un error en producción en «{t}»: los totales no cuadran con decimales.",
     "Lo reproduzco. Es el redondeo en la conversión de divisa.",
     "¿Hay que avisar a {c}?",
     "Sí, con la explicación y la fecha de corrección. Lo envío yo.",
     "Corrección desplegada en la versión {v}. Verificado con sus datos."],
    ["¿Hacemos la reunión de seguimiento con {c} en remoto o presencial este mes?",
     "Ellos prefieren presencial, en su oficina, el {d} a las {h}.",
     "Reservo el viaje entonces. ¿Vamos dos?",
     "Sí, tú y yo. Llevamos el informe de avance y la propuesta de la fase 2."],
    ["Pruebas de aceptación de «{t}»: {n} casos pasados y 2 con incidencias menores.",
     "Las incidencias son de textos, las corrijo hoy.",
     "Cuando estén, pedimos la firma del acta de aceptación a {c}."],
    ["Aviso: el {d} no estaré, tengo formación. {@} me cubres en la daily?",
     "Sin problema.",
     "Gracias, os dejo el tablero actualizado antes de irme."],
    ["Cierre de mes: recordad imputar todas las horas de {p} antes del viernes.",
     "Yo tengo pendientes dos días, lo hago ahora.",
     "Recordad poner la tarea correcta, que el informe va a {c} tal cual."],
    ["El proveedor de mensajería ha cambiado su API. Afecta a «{t}».",
     "¿Hay fecha de retirada de la versión anterior?",
     "En tres meses. Lo planificamos para el sprint {s}.",
     "Lo añado al backlog con prioridad alta."],
    ["{c} ha valorado la última entrega con un 9 en la encuesta. ¡Buen trabajo, equipo!",
     "👏 Gracias a todos.",
     "A seguir así con la fase siguiente."],
]

#: Conversaciones de canal de área (sin proyecto): {a} área, {n} número, {d} día, {h} hora, {@} mención.
DIALOGOS_AREA = [
    ["Recordatorio: mañana es la reunión mensual de {a} a las {h}.",
     "¿Hay orden del día?",
     "Sí: resultados del mes, vacaciones de verano y formación del trimestre.",
     "Gracias, lo añado al calendario."],
    ["Bienvenida a la nueva incorporación del equipo de {a}. {@} le haces de mentor estas semanas?",
     "Encantado. Le he preparado el plan de acogida y los accesos.",
     "¡Bienvenida! Cualquier cosa, por aquí."],
    ["¿Quién se apunta al curso de {curso}? Quedan {n} plazas.",
     "Yo me apunto.",
     "Yo también, si no coincide con la entrega del {d}.",
     "Os inscribo a los dos."],
    ["Calendario de vacaciones de verano: por favor, pedidlas en la aplicación antes del {d}.",
     "¿Hay mínimo de personas por semana?",
     "Sí, al menos la mitad del equipo en cada quincena.",
     "Entendido."],
    ["Compartid aquí buenas prácticas del mes. Empiezo: hemos reducido a la mitad el tiempo de las revisiones.",
     "Nosotros automatizamos el informe semanal; ahorra {n} horas al mes.",
     "Muy bien. ¿Lo documentáis en la wiki del área?",
     "Hecho, está en «Buenas prácticas»."],
    ["Objetivos del trimestre de {a} publicados en OKR. Revisadlos y comentad dudas.",
     "El segundo resultado clave me parece ambicioso.",
     "Lo es a propósito; lo revisamos a mitad de trimestre."],
    ["Mañana corte de red en la oficina de {h} a {h2} por mantenimiento.",
     "¿Afecta a la VPN?",
     "No, solo a la red de la oficina."],
    ["Encuesta de clima abierta hasta el {d}. Es anónima, por favor participad.",
     "Hecha.",
     "Hecha también."],
]

DIALOGOS_DIRECTOS = [
    ["Hola, ¿tienes cinco minutos para una duda de {t}?", "Sí, dime.",
     "No sé si imputarlo a la fase de análisis o a la de construcción.", "A construcción, el análisis ya está cerrado.",
     "Gracias."],
    ["¿Me pasas el informe de horas del mes pasado?", "Te lo dejo en la carpeta compartida.", "Perfecto, gracias."],
    ["¿Comemos juntos el {d}?", "Vale, a las 14:00.", "👍"],
    ["¿Puedes revisar mi parte de horas? Me dice que falta una imputación del martes.",
     "Lo miro. Tienes 6 horas, te faltan 2 de la reunión con cliente.", "Cierto, lo corrijo."],
    ["Te he mencionado en la tarea «{t}», cuando puedas.", "Visto, te respondo allí.", "Gracias."],
    ["¿Sabes quién lleva el contrato de {c}?", "La responsable de cuenta, en Ventas.", "Gracias, le escribo."],
    ["Mañana no llego hasta las 10, tengo médico.", "Sin problema, aviso en la daily.", "Gracias."],
    ["Buen trabajo con la presentación de ayer.", "¡Gracias! Me ayudó mucho tu revisión.", "😊"],
]

DIALOGOS_GRUPO = [
    ["Guardia de esta semana: {@} hasta el miércoles y después yo.",
     "Ok. Os dejo el teléfono de guardia actualizado en el canal.",
     "Recordad registrar las intervenciones como tickets."],
    ["Comité de cambios del {d}: hay {n} cambios propuestos.",
     "El de la base de datos de facturación necesita plan de vuelta atrás.",
     "Lo añado antes del comité.", "Aprobados los demás."],
    ["¿Preparamos la propuesta para {c}?", "Sí, la parte técnica la redacto yo.",
     "Yo la económica. Entrega el {d}.", "Perfecto, revisión conjunta el día antes."],
    ["Resumen de la semana: {n} tickets cerrados, ninguno fuera de SLA.", "¡Bien!",
     "Seguimos vigilando el servicio de correo, que tuvo picos el martes."],
]

REACCIONES = ("👍", "👀", "✅", "🎉", "🙏", "👏", "😊", "🚀")

CURSOS = ("Kubernetes", "gestión ágil de proyectos", "ciberseguridad básica", "Power BI", "inglés técnico",
          "Python para análisis de datos", "liderazgo de equipos", "RGPD para equipos técnicos")

PORTAL_DIALOGOS = {
    "project": [
        ["Hola, ¿podéis confirmarnos la fecha de la próxima entrega de {p}?",
         "Hola. La entrega está prevista para el {d}; os enviamos el detalle del alcance esta tarde.",
         "Gracias. ¿Incluye el informe de ventas por región?",
         "Sí, incluido, y también la exportación a Excel que pedisteis."],
        ["Hemos detectado que el filtro por fechas del informe mensual no funciona bien.",
         "Gracias por avisar. Lo reproducimos y os decimos algo hoy.",
         "Confirmado: era un problema de zona horaria. Corrección en la próxima versión.",
         "Perfecto, lo validamos en cuanto esté."],
        ["¿Podemos añadir un campo de referencia interna en los pedidos?",
         "Es un cambio pequeño; os enviamos la valoración en horas para aprobarla.",
         "Recibida la valoración. Aprobado.",
         "Gracias. Lo incluimos en el siguiente sprint."],
        ["Os adjuntamos el acta firmada de aceptación de la fase.",
         "Recibida, muchas gracias. Arrancamos la fase siguiente el lunes."],
    ],
    "billing": [
        ["Tenemos una duda sobre la factura del mes pasado: aparecen horas de una fase cerrada.",
         "Lo revisamos con finanzas y os respondemos en 48 horas.",
         "Eran horas de soporte posterior a la entrega; os adjuntamos el detalle por tarea.",
         "Entendido, gracias por la aclaración."],
        ["¿Podéis enviarnos la factura con el número de pedido de compra?",
         "Claro, ¿nos indicáis el número?",
         "Es el que os mandamos por correo la semana pasada.",
         "Reemitida con la referencia. Disculpad las molestias."],
    ],
    "general": [
        ["Buenos días, ¿quién es nuestro interlocutor durante las vacaciones de agosto?",
         "Durante agosto os atiende el equipo de soporte; el responsable de cuenta vuelve el 1 de septiembre.",
         "Perfecto, gracias."],
        ["Queremos organizar una formación para usuarios nuevos. ¿Tenéis disponibilidad?",
         "Sí, os proponemos dos sesiones de dos horas el {d}.",
         "Nos encaja la primera opción.",
         "Confirmado. Os enviamos la convocatoria."],
    ],
    "support": [
        ["Desde esta mañana el portal va muy lento para los usuarios de la oficina de {c}.",
         "Lo estamos revisando; hemos visto un pico de carga en la base de datos.",
         "Ya está normalizado: era un informe programado mal configurado. Lo hemos movido a la noche.",
         "Confirmamos que va bien. Gracias por la rapidez."],
        ["¿Podéis dar de alta a tres usuarios nuevos del departamento de compras?",
         "Claro, enviadnos nombre, correo y perfil de cada uno.",
         "Os los mandamos en el adjunto.", "Altas hechas; les llegará el correo de bienvenida."],
    ],
    "contract": [
        ["Queremos revisar las condiciones de la renovación del contrato de mantenimiento.",
         "Os enviamos la propuesta con la actualización de tarifas por IPC.",
         "¿Es posible mantener la bolsa de horas actual?", "Sí; lo reflejamos en la adenda."],
    ],
    "onboarding": [
        ["Somos el nuevo equipo de {c} que llevará el proyecto. ¿Por dónde empezamos?",
         "Bienvenidos. Os hemos dado acceso al portal y os proponemos una sesión de traspaso el {d}.",
         "Perfecto, ahí estaremos."],
    ],
    "quality": [
        ["Hemos encontrado varios errores de textos en la última entrega.",
         "Gracias; los recogemos en una lista y los corregimos en la próxima versión.",
         "Adjuntamos capturas de cada uno.", "Corregidos y desplegados en preproducción para vuestra revisión."],
    ],
    "legal": [
        ["Necesitamos firmar el acuerdo de encargo de tratamiento actualizado.",
         "Os lo enviamos para firma electrónica hoy mismo.", "Firmado. Gracias."],
    ],
    "security": [
        ["Necesitamos el informe de la última prueba de penetración para nuestra auditoría.",
         "Lo compartimos por el canal seguro; contiene información confidencial.",
         "Recibido, gracias."],
    ],
}

NOTAS_INTERNAS = ("Ojo: este cliente está sensible con los plazos tras el último retraso.",
                  "Consultar con finanzas antes de comprometer descuentos.",
                  "Escalar al responsable de cuenta si no hay respuesta en 24 h.")

NPS_COMENTARIOS = {
    "promoter": ("Equipo muy profesional y cercano; cumplen lo que prometen.",
                 "La calidad de las entregas ha mejorado mucho este año.",
                 "Muy buena comunicación y rapidez en el soporte.",
                 "Recomendaría vuestros servicios sin dudarlo."),
    "passive": ("Buen servicio, aunque los plazos a veces se alargan.",
                "Correcto en general; mejoraría la documentación.",
                "Cumplen, pero el precio es algo alto para el mercado.",
                "Buen trabajo técnico; falta algo de proactividad."),
    "detractor": ("Los retrasos de la última fase nos han causado problemas internos.",
                  "Demasiada rotación en el equipo asignado.",
                  "El soporte tarda en responder a las incidencias críticas.",
                  "No se cumplió el alcance acordado sin coste adicional."),
}

TAREAS_GENERICAS = ("Revisión del modelo de datos", "Integración con el ERP", "Pruebas de rendimiento",
                    "Migración de usuarios", "Informe de cuadro de mando", "Formación de usuarios clave")


# ═══════════════════════════════════════════════════════════════════════════════
# Entrada
# ═══════════════════════════════════════════════════════════════════════════════
def sembrar(db, ctx) -> dict[str, int]:
    r = Recuento(db, ctx)
    b = cargar_base(db, ctx)
    if not b.personas:
        return {}
    b.proyectos = [p for p in b.proyectos if p.inicio <= ctx.hoy]   # los que aún no han empezado no tienen historia
    d = _Datos(db, ctx, b)
    _colaboracion(db, ctx, r, b, d)
    _portal(db, ctx, r, b, d)
    _avisos(db, ctx, r, b, d)
    _reuniones(db, ctx, r, b, d)
    _encuestas(db, ctx, r, b, d)
    _formularios(db, ctx, r, b, d)
    _auditorias(db, ctx, r, b, d)
    _certificaciones(db, ctx, r, b, d)
    _grc(db, ctx, r, b, d)
    _okr(db, ctx, r, b, d)
    _campanas_360(db, ctx, r, b, d)
    return r.filas


class _Datos:
    """Lo que se consulta una vez: miembros de proyecto, tareas, riesgos, tickets y documentos."""

    def __init__(self, db, ctx, b):
        org = ctx.org_id
        self.por_id = {p.id: p for p in b.personas}
        self.miembros: dict[str, list[str]] = {}
        for pid, uid in db.execute(text("SELECT project_id, user_id FROM project_members WHERE organization_id=:o"),
                                   {"o": org}).all():
            if uid in self.por_id:
                self.miembros.setdefault(pid, []).append(uid)
        self.tareas: dict[str, list[tuple]] = {}
        for tid, pid, titulo, asig in db.execute(text(
                "SELECT id, project_id, title, assignee_id FROM tasks WHERE organization_id=:o "
                "AND parent_task_id IS NULL ORDER BY code"), {"o": org}).all():
            lista = self.tareas.setdefault(pid, [])
            if len(lista) < 60:
                lista.append((tid, titulo, asig))
        self.riesgos: dict[str, list[str]] = {}
        for pid, titulo in db.execute(text("SELECT project_id, title FROM risks WHERE organization_id=:o"),
                                      {"o": org}).all():
            self.riesgos.setdefault(pid, []).append(titulo)
        self.tickets = db.execute(text("SELECT id, number, title, assigned_to_user_id, created_at FROM sd_tickets "
                                       "WHERE organization_id=:o ORDER BY created_at LIMIT 5000"), {"o": org}).all()
        self.documentos = [x for (x,) in db.execute(text(
            "SELECT id FROM documents WHERE organization_id=:o AND eliminado_en IS NULL LIMIT 800"), {"o": org}).all()]
        self.admin = next((p.id for p in b.personas if p.rol == "admin"), b.personas[0].id)

    def miembros_de(self, proyecto, b) -> list[str]:
        ms = list(self.miembros.get(proyecto.id, []))
        if proyecto.pm_id and proyecto.pm_id in self.por_id and proyecto.pm_id not in ms:
            ms.insert(0, proyecto.pm_id)
        if len(ms) < 3:
            ms += [p.id for p in b.activas(proyecto.inicio)[:6] if p.id not in ms]
        return ms


def _rellenar(ctx, plantilla: str, valores: dict, nombres: list[str]) -> tuple[str, list[str]]:
    """Sustituye marcadores; `{@}` menciona a una persona de `nombres` (devuelve a quién)."""
    mencionados = []
    if "{@}" in plantilla and nombres:
        quien = ctx.elegir(nombres)
        mencionados.append(quien)
        plantilla = plantilla.replace("{@}", "@" + _nombre_corto(quien))
    else:
        plantilla = plantilla.replace("{@} ", "").replace("{@}", "")
    try:
        return plantilla.format(**valores), mencionados
    except (KeyError, IndexError):
        return plantilla, mencionados


def _valores(ctx, momento: date, proyecto=None, tareas=None, extra=None) -> dict:
    t = [x[1] for x in (tareas or [])] or list(TAREAS_GENERICAS)
    dia = momento + timedelta(days=ctx.rng.randint(1, 10))
    v = {"p": proyecto.name if proyecto else "", "c": (proyecto.client_name if proyecto else None) or "el cliente",
         "t": ctx.elegir(t), "t2": ctx.elegir(t), "n": ctx.rng.randint(2, 40), "s": ctx.rng.randint(1, 40),
         "v": f"{ctx.rng.randint(1, 6)}.{ctx.rng.randint(0, 20)}.{ctx.rng.randint(0, 9)}",
         "d": dia.strftime("%d/%m"), "h": f"{ctx.rng.randint(9, 17)}:{ctx.elegir(('00', '30'))}",
         "h2": f"{ctx.rng.randint(18, 21)}:00", "curso": ctx.elegir(CURSOS), "a": ""}
    v.update(extra or {})
    return v


# ═══════════════════════════════════════════════════════════════════════════════
# Chat interno
# ═══════════════════════════════════════════════════════════════════════════════
class _Chat:
    """Acumula conversaciones, mensajes y todo lo que cuelga de ellos para insertarlo en orden."""

    def __init__(self, ctx, ws_id, nombres):
        self.ctx, self.ws, self.nombres = ctx, ws_id, nombres
        self.convs, self.raices, self.respuestas, self.hilos = [], [], [], []
        self.menciones, self.reacciones, self.versiones, self.fijados, self.guardados = [], [], [], [], []
        self.lecturas: dict[tuple, dict] = {}
        self.ultimo: dict[str, tuple] = {}

    def conversacion(self, kind: str, creada: datetime) -> str:
        cid = _id()
        self.convs.append({"id": cid, "kind": kind, "workspace_id": self.ws, "is_archived": False,
                           "created_at": creada})
        return cid

    def dialogo(self, conv_id: str, lineas: list[str], gente: list[str], inicio: datetime, valores: dict,
                hilo: bool = False, sistema: bool = False) -> None:
        ctx = self.ctx
        if not gente:
            return
        hablan = ctx.elegir(gente, k=min(len(gente), ctx.rng.randint(2, 3))) if len(gente) > 1 else gente
        estado = {"momento": inicio, "raiz": None, "hilo_id": None}
        for n, plantilla in enumerate(lineas):
            if estado["momento"] > AHORA:
                self._cortar_hilo(estado, n)
                break
            self._mensaje(conv_id, len(lineas), gente, hablan, n, plantilla, valores, hilo, estado)

    def _cortar_hilo(self, estado: dict, n: int) -> None:
        if estado["hilo_id"] and self.hilos and self.hilos[-1]["id"] == estado["hilo_id"]:
            self.hilos[-1].update(reply_count=n - 1, last_reply_at=estado["momento"])

    def _mensaje(self, conv_id, n_lineas, gente, hablan, n, plantilla, valores, hilo, estado) -> None:
        ctx = self.ctx
        momento = estado["momento"]
        autor = hablan[n % len(hablan)]
        otros = [self.nombres[u] for u in gente if u != autor and u in self.nombres]
        cuerpo, mencion = _rellenar(ctx, plantilla, valores, otros)
        mid = _id()
        editado = ctx.rng.random() < 0.03
        fila = {"id": mid, "conversation_id": conv_id, "user_id": autor, "type": "text",
                "status": "edited" if editado else "visible", "body": cuerpo, "metadata_json": {},
                "has_attachments": False, "is_pinned": False, "is_redacted": False, "sent_at": momento,
                "edited_at": momento + timedelta(minutes=3) if editado else None}
        self._colocar(fila, conv_id, cuerpo, n_lineas, hilo, n, estado)
        if editado:
            self.versiones.append({"message_id": mid, "body": cuerpo.rstrip(".") + " (borrador)",
                                   "metadata_json": {}, "edited_by_user_id": autor, "change_type": "edit",
                                   "edited_at": momento + timedelta(minutes=3)})
        self._menciones(mid, mencion, gente, momento)
        self._reacciones(mid, gente, autor, momento)
        self.ultimo[conv_id] = (mid, momento)
        estado["momento"] = momento + timedelta(minutes=ctx.rng.randint(1, 45))
        if hilo and estado["raiz"] is not None and n == n_lineas - 1:
            self.hilos[-1]["last_reply_at"] = estado["momento"]

    def _colocar(self, fila, conv_id, cuerpo, n_lineas, hilo, n, estado) -> None:
        """Raíz o respuesta de hilo; el primer mensaje de un diálogo con hilo abre el hilo."""
        if hilo and estado["raiz"] is not None:
            fila.update(parent_message_id=estado["raiz"], thread_id=estado["hilo_id"])
            self.respuestas.append(fila)
        else:
            self.raices.append(fila)
        if n == 0 and hilo and n_lineas > 1:
            estado["raiz"], estado["hilo_id"] = fila["id"], _id()
            self.hilos.append({"id": estado["hilo_id"], "conversation_id": conv_id, "root_message_id": fila["id"],
                               "title": cuerpo[:120], "reply_count": n_lineas - 1,
                               "is_resolved": self.ctx.rng.random() < 0.7, "created_at": fila["sent_at"]})

    def _menciones(self, mid, mencion, gente, momento) -> None:
        for nombre in mencion:
            uid = next((u for u in gente if self.nombres.get(u) == nombre), None)
            if uid:
                self.menciones.append({"message_id": mid, "mentioned_user_id": uid, "is_everyone": False,
                                       "created_at": momento})

    def _reacciones(self, mid, gente, autor, momento) -> None:
        ctx = self.ctx
        if ctx.rng.random() < 0.22:
            for quien in ctx.elegir(gente, k=min(len(gente), ctx.rng.randint(1, 3))):
                if quien != autor:
                    self.reacciones.append({"message_id": mid, "user_id": quien, "emoji": ctx.elegir(REACCIONES),
                                            "created_at": momento + timedelta(minutes=ctx.rng.randint(1, 90))})

    def leer(self, conv_id: str, usuario: str) -> None:
        if conv_id in self.ultimo:
            mid, momento = self.ultimo[conv_id]
            self.lecturas[(conv_id, usuario)] = {"conversation_id": conv_id, "user_id": usuario,
                                                 "last_message_id": mid, "last_read_at": momento}


#: Grupos de trabajo por tema (título, departamentos que lo forman).
TEMAS_DE_GRUPO = [("Guardia de soporte", r"soporte|service desk|infra"), ("Comité de cambios", r"infra|ciber|soporte"),
                  ("Preventa y propuestas", r"ventas|consultor|gesti"), ("Comité de dirección", r"direcci|finanz|gesti")]


def _colaboracion(db, ctx, r, b, d) -> None:
    c = _Colaboracion(db, ctx, r, b, d)
    c.equipos_y_miembros()
    c.canales_de_empresa_y_area()
    c.canales_de_proyecto()
    c.slugs_unicos()
    c.directos()
    c.grupos_por_tema()
    c.grupos_de_cuenta()
    c.mensajes_de_sistema()
    c.fijados_y_guardados()
    c.ultima_actividad_y_lecturas()
    c.insertar()
    c.llamadas()


class _Colaboracion:
    """Chat interno: equipos, canales, directos, grupos, mensajes y llamadas (en este orden)."""

    def __init__(self, db, ctx, r, b, d):
        self.db, self.ctx, self.rng, self.r, self.b, self.d = db, ctx, ctx.rng, r, b, d
        ws = db.execute(text("SELECT id FROM collaboration_workspaces WHERE organization_id=:o"),
                        {"o": ctx.org_id}).scalar()
        if not ws:
            ws = r.insertar(M("collaboration_workspaces"), [{"name": "Espacio de trabajo", "settings": {},
                                                              "is_active": True}])[0]
        self.ws = ws
        self.nombres = {p.id: p.nombre for p in b.personas}
        self.chat = _Chat(ctx, ws, self.nombres)
        self.equipos, self.miembros_equipo = [], []
        self.equipo_de: dict[str, str] = {}
        self.gente_equipo: dict[str, list[str]] = {}
        self.canales, self.miembros_canal = [], []
        self.directos_, self.grupos_c, self.miembros_conv = [], [], []

    # ── Equipos: uno de toda la empresa y uno por departamento ──
    def equipos_y_miembros(self) -> None:
        ctx, b, d = self.ctx, self.b, self.d
        slugs_usados = set(x for (x,) in self.db.execute(
            text("SELECT slug FROM collaboration_teams WHERE workspace_id=:w"), {"w": self.ws}).all())
        grupos = [("Toda la empresa", b.personas)] + [(dep, gente) for dep, gente in sorted(b.departamentos.items())
                                                       if dep]
        for nombre, gente in grupos:
            slug = _slug(nombre)
            while slug in slugs_usados:
                slug += "-h"
            slugs_usados.add(slug)
            tid = _id()
            creado = utc_dt(min(p.alta for p in gente) if gente else ctx.inicio, 9)
            general = nombre == "Toda la empresa"
            self.equipos.append({"id": tid, "workspace_id": self.ws, "name": nombre, "slug": slug,
                                 "description": "Comunicación general de la empresa" if general
                                 else f"Equipo de {nombre}", "is_private": False, "is_archived": False,
                                 "created_by": d.admin, "created_at": creado})
            self._miembros_de_equipo(tid, gente, general)
        self.r.insertar(M("collaboration_teams"), self.equipos)
        self.r.insertar(M("collaboration_team_members"), self.miembros_equipo)
        self.empresa = self.equipos[0]["id"]

    def _miembros_de_equipo(self, tid, gente, general) -> None:
        jefe = next((p.id for p in gente if p.rol in ("admin", "manager")), gente[0].id if gente else None)
        for p in gente:
            self.miembros_equipo.append({"team_id": tid, "user_id": p.id,
                                         "role": "owner" if p.id == jefe else "member", "joined_at": utc_dt(p.alta, 9)})
            if not general:
                self.equipo_de.setdefault(p.id, tid)
        self.gente_equipo[tid] = [p.id for p in gente]

    # ── Canales ──
    def canal(self, team_id, nombre, tipo, gente, desde, hasta, dialogos, proyecto=None, por_canal=0, area=""):
        ctx, d = self.ctx, self.d
        hasta = min(hasta, ctx.hoy)
        desde = min(desde, hasta)
        cid = self.chat.conversacion("channel", utc_dt(desde, 8))
        ch_id = _id()
        self.canales.append({
            "id": ch_id, "workspace_id": self.ws, "team_id": team_id, "conversation_id": cid, "name": nombre,
            "slug": _slug(nombre), "topic": (f"Seguimiento de {proyecto.name}" if proyecto else f"Canal de {area or nombre}"),
            "description": None, "channel_type": tipo, "is_default": nombre == "general",
            "is_archived": bool(proyecto and proyecto.fin < ctx.hoy - timedelta(days=365)),
            "project_id": proyecto.id if proyecto else None, "created_by": gente[0] if gente else d.admin,
            "created_at": utc_dt(desde, 8)})
        for n, u in enumerate(gente):
            self.miembros_canal.append({"channel_id": ch_id, "user_id": u, "role": "owner" if n == 0 else "member",
                                        "notify_level": "all", "is_starred": self.rng.random() < 0.1,
                                        "is_muted": False, "joined_at": utc_dt(max(desde, d.por_id[u].alta), 9)})
        self._conversar_en_canal(cid, gente, desde, hasta, dialogos, proyecto, por_canal, area)
        for u in gente:
            if self.rng.random() < 0.85:
                self.chat.leer(cid, u)
        return cid, max((hasta - desde).days, 1)

    def _conversar_en_canal(self, cid, gente, desde, hasta, dialogos, proyecto, por_canal, area) -> None:
        ctx, d = self.ctx, self.d
        tareas = d.tareas.get(proyecto.id) if proyecto else None
        for _ in range(por_canal):
            momento = ctx.instante(desde, hasta)
            activos = [u for u in gente if d.por_id[u].activa_en(momento.date())] or gente
            self.chat.dialogo(cid, self.rng.choice(dialogos), activos, momento,
                              _valores(ctx, momento.date(), proyecto, tareas, {"a": area}), hilo=self.rng.random() < 0.3)

    def canales_de_empresa_y_area(self) -> None:
        ctx = self.ctx
        todos = [p.id for p in self.b.personas]
        self.canal(self.empresa, "general", "public", todos, ctx.inicio, ctx.hoy, DIALOGOS_AREA, por_canal=260,
                   area="la empresa")
        self.canal(self.empresa, "anuncios", "announcement", todos, ctx.inicio, ctx.hoy,
                   [[x[0]] for x in DIALOGOS_AREA], por_canal=120, area="la empresa")
        for e in self.equipos[1:]:
            gente = self.gente_equipo[e["id"]]
            if gente:
                self.canal(e["id"], "general", "public", gente, ctx.inicio, ctx.hoy, DIALOGOS_AREA,
                           por_canal=max(40, min(160, len(gente) * 6)), area=e["name"])

    def canales_de_proyecto(self) -> None:
        """Uno por proyecto, en el equipo del jefe de proyecto."""
        for pr in self.b.proyectos:
            gente = self.d.miembros_de(pr, self.b)
            equipo = self.equipo_de.get(pr.pm_id or gente[0], self.empresa)
            semanas = max((pr.fin - pr.inicio).days // 7, 1)
            nombre = f"{pr.code.lower()}-{_slug(pr.name)[:40]}"
            self.canal(equipo, nombre, "project", gente, pr.inicio, max(pr.fin, pr.inicio + timedelta(days=7)),
                       DIALOGOS_PROYECTO, proyecto=pr, por_canal=max(6, min(40, semanas // 2)))

    def slugs_unicos(self) -> None:
        vistos = set()
        for c in self.canales:
            while (c["team_id"], c["slug"]) in vistos:
                c["slug"] = (c["slug"] + "-" + str(self.rng.randint(2, 99)))[-80:]
            vistos.add((c["team_id"], c["slug"]))

    # ── Directos entre compañeros del mismo departamento ──
    def directos(self) -> None:
        pares = set()
        for gente in self.b.departamentos.values():
            if len(gente) < 2:
                continue
            for _ in range(min(60, len(gente) * 3)):
                self._directo(gente, pares)

    def _directo(self, gente, pares) -> None:
        ctx, d, rng = self.ctx, self.d, self.rng
        a, c = sorted(rng.sample([p.id for p in gente], 2))
        if (a, c) in pares:
            return
        desde = max(d.por_id[a].alta, d.por_id[c].alta)
        hasta = min(d.por_id[a].baja or ctx.hoy, d.por_id[c].baja or ctx.hoy)
        if hasta <= desde:
            return
        pares.add((a, c))
        cid = self.chat.conversacion("direct", utc_dt(desde, 9))
        self.directos_.append({"workspace_id": self.ws, "conversation_id": cid, "user_a_id": a, "user_b_id": c,
                               "created_at": utc_dt(desde, 9)})
        for _ in range(rng.randint(2, 6)):
            momento = ctx.instante(desde, hasta)
            self.chat.dialogo(cid, rng.choice(DIALOGOS_DIRECTOS), [a, c], momento,
                              _valores(ctx, momento.date(), None, None, {"c": self._un_cliente()}))
        self.chat.leer(cid, a)
        self.chat.leer(cid, c)

    def _un_cliente(self) -> str:
        return self.ctx.elegir(self.b.clientes).name if self.b.clientes else "el cliente"

    # ── Grupos ──
    def _grupo(self, titulo, gente, desde, cliente_user=None) -> str:
        cid = self.chat.conversacion("group", utc_dt(desde, 9))
        gid = _id()
        self.grupos_c.append({"id": gid, "workspace_id": self.ws, "conversation_id": cid, "title": titulo[:200],
                              "created_by": gente[0], "created_at": utc_dt(desde, 9)})
        for n, u in enumerate(gente):
            self.miembros_conv.append({"conversation_id": cid, "group_id": gid, "user_id": u, "is_admin": n == 0,
                                       "is_muted": False, "joined_at": utc_dt(max(desde, self.d.por_id[u].alta), 9)})
        if cliente_user:
            self.miembros_conv.append({"conversation_id": cid, "group_id": gid, "client_user_id": cliente_user,
                                       "is_admin": False, "is_muted": False, "joined_at": utc_dt(desde, 9)})
        return cid

    def grupos_por_tema(self) -> None:
        """Guardias, comité de cambios, preventa y dirección."""
        ctx, d = self.ctx, self.d
        for titulo, patron in TEMAS_DE_GRUPO:
            gente = [p.id for p in self.b.de_departamento(patron)][:14]
            if len(gente) < 2:
                gente = [p.id for p in self.b.personas[:8]]
            cid = self._grupo(titulo, gente, ctx.inicio)
            for _ in range(90):
                momento = ctx.instante()
                activos = [u for u in gente if d.por_id[u].activa_en(momento.date())] or gente
                self.chat.dialogo(cid, self.rng.choice(DIALOGOS_GRUPO), activos, momento,
                                  _valores(ctx, momento.date(), None, None, {"c": self._un_cliente()}))
            for u in gente:
                self.chat.leer(cid, u)

    def grupos_de_cuenta(self) -> None:
        """Con el contacto del cliente, para los 12 clientes con más proyectos."""
        b = self.b
        clientes_top = sorted(b.clientes, key=lambda c: -sum(1 for p in b.proyectos if p.client_id == c.id))[:12]
        for cl in clientes_top:
            prs = [p for p in b.proyectos if p.client_id == cl.id]
            if prs:
                self._grupo_de_cuenta(cl, prs)

    def _grupo_de_cuenta(self, cl, prs) -> None:
        ctx, d = self.ctx, self.d
        contactos = self.b.contactos_portal.get(cl.id) or []
        gente = list(dict.fromkeys(u for p in prs for u in d.miembros_de(p, self.b)))[:6]
        desde = min(p.inicio for p in prs)
        cid = self._grupo(f"Equipo de cuenta · {cl.name}", gente, desde,
                          contactos[0][0] if contactos else None)
        for _ in range(25):
            pr = ctx.elegir(prs)
            momento = ctx.instante(pr.inicio, pr.fin)
            self.chat.dialogo(cid, self.rng.choice(DIALOGOS_PROYECTO), gente, momento,
                              _valores(ctx, momento.date(), pr, d.tareas.get(pr.id)))
        for u in gente:
            self.chat.leer(cid, u)

    # ── Remates de los mensajes ──
    def mensajes_de_sistema(self) -> None:
        """Aviso de creación en algunos canales de proyecto."""
        for c in self.canales[:]:
            if c["project_id"] and self.rng.random() < 0.5:
                self.chat.raices.append({"id": _id(), "conversation_id": c["conversation_id"], "user_id": None,
                                         "type": "system", "status": "visible",
                                         "body": f"Se ha creado el canal #{c['slug']}.", "metadata_json": {},
                                         "has_attachments": False, "is_pinned": False, "is_redacted": False,
                                         "sent_at": c["created_at"], "edited_at": None})

    def fijados_y_guardados(self) -> None:
        rng, chat = self.rng, self.chat
        por_conv: dict[str, list[dict]] = {}
        for m in chat.raices:
            if m["type"] == "text":
                por_conv.setdefault(m["conversation_id"], []).append(m)
        for cid, ms in por_conv.items():
            for m in rng.sample(ms, min(len(ms), rng.choice((0, 1, 1, 2)))):
                m["is_pinned"] = True
                chat.fijados.append({"conversation_id": cid, "message_id": m["id"], "pinned_by": m["user_id"],
                                     "pinned_at": m["sent_at"] + timedelta(hours=1)})
        vistos_g = set()
        todos_m = chat.raices + chat.respuestas
        for m in rng.sample(todos_m, min(len(todos_m), 900)):
            lector = m["user_id"]
            if not lector or (lector, m["id"]) in vistos_g:
                continue
            vistos_g.add((lector, m["id"]))
            chat.guardados.append({"user_id": lector, "message_id": m["id"],
                                   "note": self.ctx.elegir((None, "Para revisar", "Importante", "Pendiente de responder")),
                                   "saved_at": m["sent_at"] + timedelta(minutes=5)})

    def ultima_actividad_y_lecturas(self) -> None:
        chat = self.chat
        for c in chat.convs:
            if c["id"] in chat.ultimo:
                c["last_message_id"], c["last_activity_at"] = chat.ultimo[c["id"]]
            else:
                c["last_activity_at"] = c["created_at"]
        conv_de_canal = {c["id"]: c["conversation_id"] for c in self.canales}
        for m in self.miembros_canal:
            lec = chat.lecturas.get((conv_de_canal[m["channel_id"]], m["user_id"]))
            m["last_read_message_id"] = lec["last_message_id"] if lec else None
            m["last_read_at"] = lec["last_read_at"] if lec else None

    def insertar(self) -> None:
        r, chat = self.r, self.chat
        for tabla, filas in (("collaboration_conversations", chat.convs), ("collaboration_channels", self.canales),
                             ("collaboration_channel_members", self.miembros_canal),
                             ("collaboration_direct_conversations", self.directos_),
                             ("collaboration_group_conversations", self.grupos_c),
                             ("collaboration_conversation_members", self.miembros_conv),
                             ("collaboration_messages", chat.raices), ("collaboration_threads", chat.hilos),
                             ("collaboration_messages", chat.respuestas), ("collaboration_mentions", chat.menciones),
                             ("collaboration_reactions", _sin_repetir(chat.reacciones, ("message_id", "user_id", "emoji"))),
                             ("collaboration_message_versions", chat.versiones),
                             ("collaboration_reads", list(chat.lecturas.values())),
                             ("collaboration_pinned_messages", chat.fijados),
                             ("collaboration_saved_messages", chat.guardados)):
            r.insertar(M(tabla), filas)

    # ── Llamadas (con transcripción las grabadas) ──
    def _gente_de_conversaciones(self) -> list[tuple]:
        rng = self.rng
        conv_gente = {}
        for c in self.canales:
            conv_gente[c["conversation_id"]] = [m["user_id"] for m in self.miembros_canal
                                                if m["channel_id"] == c["id"]][:8] \
                if c["project_id"] and rng.random() < 0.25 else None
        for x in self.directos_:
            conv_gente[x["conversation_id"]] = [x["user_a_id"], x["user_b_id"]]
        for x in self.grupos_c:
            conv_gente[x["conversation_id"]] = [m["user_id"] for m in self.miembros_conv
                                                if m["group_id"] == x["id"] and m.get("user_id")][:8]
        return [(k, v) for k, v in conv_gente.items() if v and len(v) >= 2]

    def llamadas(self) -> None:
        ctx, rng = self.ctx, self.rng
        candidatas = self._gente_de_conversaciones()
        llamadas, participantes, transcripciones = [], [], []
        for _ in range(900 if candidatas else 0):
            cid, gente = rng.choice(candidatas)
            inicio = ctx.instante()
            estado = ctx.elegir(("ended", "ended", "ended", "ended", "missed", "cancelled"))
            dur = rng.randint(180, 3600) if estado == "ended" else 0
            grabada = estado == "ended" and rng.random() < 0.2
            lid = _id()
            llamadas.append({"id": lid, "conversation_id": cid, "initiated_by": gente[0],
                             "kind": ctx.elegir(("audio", "video", "video")), "status": estado,
                             "livekit_room": f"cf-{uuid.uuid4().hex[:16]}", "started_at": inicio,
                             "ended_at": inicio + timedelta(seconds=dur), "duration_seconds": dur,
                             "is_recorded": grabada, "has_transcript": grabada, "has_summary": grabada,
                             "metadata_json": {}, "created_at": inicio})
            for n, u in enumerate(gente[:rng.randint(2, len(gente))]):
                participantes.append({"call_id": lid, "user_id": u, "joined_at": inicio,
                                      "left_at": inicio + timedelta(seconds=dur),
                                      "role": "host" if n == 0 else "participant",
                                      "is_speaker": n < 3, "network_quality": ctx.elegir(("good", "good", "fair"))})
            if grabada:
                transcripciones.append(self._transcripcion(lid, gente, inicio, dur))
        self.r.insertar(M("collaboration_calls"), llamadas)
        self.r.insertar(M("collaboration_call_participants"), participantes)
        self.r.insertar(M("collaboration_transcripts"), transcripciones)

    def _transcripcion(self, lid, gente, inicio, dur) -> dict:
        quien = [self.nombres[u] for u in gente[:3]]
        textos = [f"{_nombre_corto(quien[0])}: Repasamos el estado de la semana y los bloqueos.",
                  f"{_nombre_corto(quien[-1])}: La integración está terminada; falta la prueba con datos reales.",
                  f"{_nombre_corto(quien[0])}: Entonces la prueba el jueves y cerramos la tarea el viernes."]
        return {"call_id": lid, "language": "es", "text": "\n".join(textos),
                "segments_json": [{"speaker": t.split(":")[0], "text": t.split(": ", 1)[1]} for t in textos],
                "summary": "Estado semanal: integración terminada, prueba con datos reales el jueves y cierre el viernes.",
                "actions_json": [{"descripcion": "Prueba con datos reales", "responsable": quien[-1]}],
                "created_at": inicio + timedelta(seconds=dur + 60)}


def _sin_repetir(filas: list[dict], claves: tuple) -> list[dict]:
    """Las filas sin repetir la combinación de `claves` (la primera gana)."""
    unicas, vistas = [], set()
    for x in filas:
        clave = tuple(x[k] for k in claves)
        if clave not in vistas:
            vistas.add(clave)
            unicas.append(x)
    return unicas


# ═══════════════════════════════════════════════════════════════════════════════
# Portal de clientes
# ═══════════════════════════════════════════════════════════════════════════════
POLITICAS = {
    "general": dict(requires_client_message_approval=False, requires_team_message_approval=False,
                    redact_sensitive_content=False, assignment_mode="owner_based", first_response_hours=24,
                    escalation_hours=48),
    "project": dict(requires_client_message_approval=False, requires_team_message_approval=False,
                    redact_sensitive_content=False, assignment_mode="owner_based", first_response_hours=8,
                    escalation_hours=24),
    "billing": dict(requires_client_message_approval=False, requires_team_message_approval=True,
                    redact_sensitive_content=True, assignment_mode="role_pool", first_response_hours=24,
                    escalation_hours=72),
    "security": dict(requires_client_message_approval=False, requires_team_message_approval=True,
                     redact_sensitive_content=True, assignment_mode="role_pool", first_response_hours=4,
                     escalation_hours=8),
}
#: Temas propios de la empresa (la política por defecto de un tema desconocido es la de `general`).
for _tema, _horas in (("support", 8), ("contract", 48), ("onboarding", 24), ("quality", 24), ("legal", 72)):
    POLITICAS[_tema] = dict(POLITICAS["general"], first_response_hours=_horas, escalation_hours=_horas * 2,
                            requires_team_message_approval=_tema == "legal")


def _portal(db, ctx, r, b, d) -> None:
    politicas = _politicas_portal(db, ctx, r)
    acc = {"convs": [], "part": [], "msgs": [], "reacc": [], "vers": []}
    for cl in b.clientes:
        contactos = b.contactos_portal.get(cl.id) or []
        proyectos = [p for p in b.proyectos if p.client_id == cl.id] if contactos else []
        if not proyectos:
            continue
        gestor = cl.account_manager_id if cl.account_manager_id in d.por_id else (proyectos[0].pm_id or d.admin)
        for _ in range(min(100, 14 + len(proyectos) * 7)):
            _conversacion_portal(ctx, d, cl, proyectos, contactos, gestor, politicas, acc)
    for tabla, clave in (("portal_conversations", "convs"), ("portal_conversation_participants", "part"),
                         ("portal_conversation_messages", "msgs"), ("portal_conversation_reactions", "reacc"),
                         ("portal_conversation_message_versions", "vers")):
        r.insertar(M(tabla), acc[clave])
    _mensajes_heredados(ctx, r, b, d)


def _politicas_portal(db, ctx, r) -> dict:
    hay = {t: i for t, i in db.execute(text("SELECT topic_type, id FROM portal_conversation_policies "
                                            "WHERE organization_id=:o"), {"o": ctx.org_id}).all()}
    nuevas = []
    for tema, valores in POLITICAS.items():
        if tema not in hay:
            pid = _id()
            hay[tema] = pid
            nuevas.append({"id": pid, "topic_type": tema, "is_active": True, "allow_legacy_federation": False,
                           "sensitive_keywords": js(["contraseña", "iban", "tarjeta"]), **valores,
                           "created_at": utc_dt(ctx.inicio, 9)})
    r.insertar(M("portal_conversation_policies"), nuevas)
    return hay


def _formatear(plantilla: str, vals: dict) -> str:
    return plantilla.format(**vals) if "{" in plantilla else plantilla


def _conversacion_portal(ctx, d, cl, proyectos, contactos, gestor, politicas, acc) -> None:
    rng = ctx.rng
    pr = ctx.elegir(proyectos)
    tema = ctx.elegir(("project", "project", "project", "general", "billing", "security", "support",
                       "contract", "onboarding", "quality", "legal"))
    dialogo = ctx.elegir(PORTAL_DIALOGOS[tema])
    inicio = min(ctx.instante(pr.inicio, min(max(pr.fin, pr.inicio + timedelta(days=30)), ctx.hoy)),
                 AHORA - timedelta(days=3))
    cu_id, _cu_nombre = ctx.elegir(contactos)
    agente = pr.pm_id if pr.pm_id in d.por_id else gestor
    antigua = inicio.date() < ctx.hoy - timedelta(days=120)
    cid = _id()
    vals = _valores(ctx, inicio.date(), pr)
    primera = _formatear(dialogo[0], vals)
    filas, momento = _mensajes_portal(ctx, cid, pr, tema, dialogo, vals, inicio, cu_id, agente)
    if rng.random() < 0.2:
        acc["reacc"].append({"message_id": filas[-1]["id"], "client_user_id": cu_id, "emoji": "👍",
                             "created_at": momento})
    if rng.random() < 0.06:
        acc["vers"].append({"message_id": filas[0]["id"], "body": filas[0]["body"] + " Gracias.",
                            "raw_body": filas[0]["body"] + " Gracias.", "change_type": "edit",
                            "edited_by_client_id": cu_id, "edited_at": inicio + timedelta(minutes=2)})
        filas[0]["edited_at"] = inicio + timedelta(minutes=2)
    acc["msgs"] += filas
    estado = (("closed" if rng.random() < 0.7 else "archived") if antigua
              else ctx.elegir(("active", "active", "closed")))
    acc["convs"].append({"id": cid, "is_active": True, "client_org_id": cl.id, "project_id": pr.id,
                         "topic_type": tema, "source": "native", "title": primera[:140].rstrip(".?"),
                         "status": estado, "assignment_mode": POLITICAS[tema]["assignment_mode"],
                         "policy_id": politicas[tema],
                         "first_response_due_at": inicio + timedelta(hours=POLITICAS[tema]["first_response_hours"]),
                         "first_response_at": filas[1]["created_at"] if len(filas) > 1 else None,
                         "created_by_client_id": cu_id, "last_message_at": momento, "created_at": inicio,
                         "updated_at": momento})
    acc["part"] += [{"conversation_id": cid, "participant_type": "internal_user", "user_id": agente,
                     "role_in_conversation": "owner", "can_read": True, "can_write": True, "can_invite": True,
                     "can_close": True, "joined_at": inicio},
                    {"conversation_id": cid, "participant_type": "client_user", "client_user_id": cu_id,
                     "role_in_conversation": "requester", "can_read": True, "can_write": True, "can_invite": False,
                     "can_close": False, "joined_at": inicio}]
    if gestor != agente and rng.random() < 0.5:
        acc["part"].append({"conversation_id": cid, "participant_type": "internal_user", "user_id": gestor,
                            "role_in_conversation": "watcher", "can_read": True, "can_write": True,
                            "can_invite": False, "can_close": False, "joined_at": inicio})


def _mensajes_portal(ctx, cid, pr, tema, dialogo, vals, inicio, cu_id, agente) -> tuple[list, datetime]:
    """Cliente y equipo se alternan; a veces una nota interna tras la primera respuesta."""
    rng = ctx.rng
    restringido = tema in ("billing", "security")
    momento = inicio
    filas = []
    for k, plantilla in enumerate(dialogo):
        if momento > AHORA:
            break
        del_cliente = k % 2 == 0
        cuerpo = _formatear(plantilla, vals)
        filas.append({"id": _id(), "conversation_id": cid, "project_id": pr.id,
                      "sender_user_id": None if del_cliente else agente,
                      "sender_client_id": cu_id if del_cliente else None, "message_type": "text",
                      "body": cuerpo, "raw_body": cuerpo, "is_internal_note": False, "is_redacted": False,
                      "classification": "internal_restricted" if restringido else "public_client",
                      "grc_status": "allowed", "created_at": momento, "delivered_at": momento,
                      "read_at": momento + timedelta(minutes=rng.randint(5, 600))})
        momento += timedelta(hours=rng.randint(1, 30))
        if k == 1 and rng.random() < 0.25:
            filas.append({"id": _id(), "conversation_id": cid, "project_id": pr.id, "sender_user_id": agente,
                          "sender_client_id": None, "message_type": "text", "body": ctx.elegir(NOTAS_INTERNAS),
                          "raw_body": None, "is_internal_note": True, "is_redacted": False,
                          "classification": "internal_restricted", "grc_status": "allowed",
                          "created_at": momento, "delivered_at": momento, "read_at": None})
    return filas, momento


def _mensajes_heredados(ctx, r, b, d) -> None:
    """Mensajes del portal anteriores a las conversaciones: hilos por proyecto."""
    rng = ctx.rng
    legado = []
    for pr in b.proyectos:
        contactos = b.contactos_portal.get(pr.client_id) or []
        if not contactos or pr.inicio > ctx.hoy - timedelta(days=60) or rng.random() < 0.4:
            continue
        for _ in range(rng.randint(1, 4)):
            _hilo_heredado(ctx, d, pr, contactos, legado)
    r.insertar(M("client_messages"), legado)


def _hilo_heredado(ctx, d, pr, contactos, legado) -> None:
    rng = ctx.rng
    hilo = uuid.uuid4().hex[:16]
    dialogo = ctx.elegir(PORTAL_DIALOGOS["project"])
    momento = min(ctx.instante(pr.inicio, pr.fin), AHORA - timedelta(days=5))
    cu_id, _n = ctx.elegir(contactos)
    vals = _valores(ctx, momento.date(), pr)
    padre = None
    asunto = _formatear(dialogo[0], vals)[:120]
    for k, plantilla in enumerate(dialogo):
        if momento > AHORA:
            break
        mid = _id()
        del_cliente = k % 2 == 0
        legado.append({"id": mid, "project_id": pr.id, "thread_id": hilo, "parent_id": padre,
                       "subject": asunto if k == 0 else None, "body": _formatear(plantilla, vals),
                       "is_internal": False, "sender_client_id": cu_id if del_cliente else None,
                       "sender_user_id": None if del_cliente else (pr.pm_id or d.admin),
                       "is_read_by_client": True, "is_read_by_team": True, "created_at": momento})
        padre = padre or mid
        momento += timedelta(hours=rng.randint(2, 40))


# ═══════════════════════════════════════════════════════════════════════════════
# Avisos y menciones
# ═══════════════════════════════════════════════════════════════════════════════
GASTOS_AVISO = ("Tren AVE Madrid-Barcelona", "Hotel en Valencia (2 noches)", "Comida con cliente",
                "Taxi al aeropuerto", "Licencia de software de diseño", "Kilometraje visita a cliente")
TEXTOS_TICKET = {"ticket_assigned": "Ticket asignado", "ticket_replied": "Nueva respuesta en",
                 "ticket_resolved": "Resuelto", "ticket_sla_warning": "SLA en riesgo en",
                 "ticket_sla_breached": "SLA incumplido en", "ticket_escalated": "Escalado",
                 "ticket_created": "Nuevo ticket", "ticket_updated": "Actualizado"}
OPCIONES_AVISO = ["timesheet_reminder", "timesheet_approved", "system", "expense_approved", "expense_rejected",
                  "approval_requested", "security_alert", "info"]
OPCIONES_TAREA = ["task_assigned", "task_due_soon", "task_overdue", "task_mentioned", "mention"] * 2
OPCIONES_PROYECTO = ["sprint_started", "sprint_ending", "budget_warning", "project_risk_high",
                     "milestone_approved", "milestone_rejected"]


class _Avisos:
    """Avisos de 10 años por persona según lo que tenía entre manos (tareas, proyectos, tickets)."""

    def __init__(self, ctx, b, d):
        self.ctx, self.rng, self.b, self.d = ctx, ctx.rng, b, d
        self.filas, self.menciones = [], []
        self.proyectos_de: dict[str, list] = {}
        for pr in b.proyectos:
            for u in d.miembros_de(pr, b):
                self.proyectos_de.setdefault(u, []).append(pr)
        self.tickets_de: dict[str, list] = {}
        for t in d.tickets:
            if t.assigned_to_user_id:
                self.tickets_de.setdefault(t.assigned_to_user_id, []).append(t)
        # tipo → (título, cuerpo, url, recurso, con proyecto, con tarea); los de varios pasos, en métodos.
        self.por_tipo = {
            "task_assigned": lambda c: (f"Te han asignado la tarea «{c['t']}»", f"Proyecto {c['pr'].name}", "/tasks",
                                        "tasks", True, True),
            "task_due_soon": lambda c: (f"«{c['t']}» vence en 2 días", f"Proyecto {c['pr'].name}", "/tasks", "tasks",
                                        True, True),
            "task_overdue": lambda c: (f"Tarea vencida: «{c['t']}»", "Actualiza la fecha o el estado.", "/tasks",
                                       "tasks", True, True),
            "sprint_started": lambda c: (f"Sprint {self.rng.randint(1, 40)} en curso en {c['pr'].name}", None,
                                         "/sprints", "sprints", True, False),
            "sprint_ending": lambda c: (f"El sprint de {c['pr'].name} termina mañana", "Revisa tus tareas abiertas.",
                                        "/sprints", "sprints", True, False),
            "budget_warning": lambda c: (f"{c['pr'].name} ha consumido el {self.rng.choice((75, 80, 90, 100))} % del "
                                         f"presupuesto", None, "/projects", "projects", True, False),
            "project_risk_high": lambda c: (f"Riesgo alto en {c['pr'].name}: "
                                            f"{self.ctx.elegir(self.d.riesgos.get(c['pr'].id) or ['Retraso de dependencias externas'])}",
                                            None, "/risks", "risks", True, False),
            "milestone_approved": lambda c: self._hito(c, "aprobado"),
            "milestone_rejected": lambda c: self._hito(c, "rechazado"),
            "timesheet_reminder": lambda c: (f"Recuerda imputar tus horas de la semana {c['semana']}", None,
                                             "/timesheets", "timesheets", False, False),
            "timesheet_approved": lambda c: (f"Parte de horas de la semana {c['semana']} aprobado", None,
                                             "/timesheets", "timesheets", False, False),
            "expense_approved": lambda c: (f"Gasto aprobado: {self.ctx.elegir(GASTOS_AVISO)}", None, "/expenses",
                                           "expenses", False, False),
            "expense_rejected": lambda c: (f"Gasto rechazado: {self.ctx.elegir(GASTOS_AVISO)}",
                                           "Falta el justificante.", "/expenses", "expenses", False, False),
            "approval_requested": lambda c: ("Pendiente de aprobar: ausencia de "
                                             f"{_nombre_corto(self.ctx.elegir(self.b.personas).nombre)}", None,
                                             "/approvals", "approvals", False, False),
            "security_alert": lambda c: ("Inicio de sesión desde un dispositivo nuevo",
                                         "Si no has sido tú, cambia la contraseña.", "/profile", "security", False, False),
            "info": lambda c: ("Nueva política de teletrabajo publicada en la wiki", None, "/wiki", "wiki", False, False),
        }

    @staticmethod
    def _hito(c, verbo):
        return (f"{c['pr'].client_name or 'El cliente'} ha {verbo} el hito de {c['pr'].name}", None, "/projects",
                "projects", True, False)

    def aviso(self, u, momento, tipo, titulo, cuerpo, url, recurso=None, pr=None, tarea=None, ticket=None):
        rng = self.rng
        momento = min(momento, AHORA)
        reciente = momento.date() > self.ctx.hoy - timedelta(days=30)
        leida = not reciente or rng.random() < 0.6
        self.filas.append({"canal": "general", "user_id": u, "type": tipo, "title": titulo[:255], "body": cuerpo,
                           "action_url": url, "resource": recurso, "project_id": pr.id if pr else None,
                           "task_id": tarea, "ticket_id": ticket, "is_active": True, "is_read": leida,
                           "read_at": momento + timedelta(hours=rng.randint(1, 72)) if leida else None,
                           "delivered_email": rng.random() < 0.4, "delivered_push": False, "delivered_slack": False,
                           "created_at": momento})

    def de_persona(self, p) -> None:
        ctx = self.ctx
        mis = self.proyectos_de.get(p.id, [])
        fin = p.baja or ctx.hoy
        for _ in range(max(15, min(90, ((fin - p.alta).days // 35)))):
            momento = ctx.instante(p.alta, fin)
            pr = ctx.elegir([x for x in mis if x.inicio <= momento.date() <= x.fin] or mis) if mis else None
            tareas = self.d.tareas.get(pr.id, []) if pr else []
            tarea = ctx.elegir(tareas) if tareas else None
            tipo = ctx.elegir(self._opciones(p, pr, tarea))
            self._uno(p, momento, tipo, pr, tarea)

    def _opciones(self, p, pr, tarea) -> list[str]:
        return (OPCIONES_AVISO + (OPCIONES_TAREA if tarea else []) + (OPCIONES_PROYECTO if pr else [])
                + (list(TEXTOS_TICKET) if self.tickets_de.get(p.id) else []))

    def _uno(self, p, momento, tipo, pr, tarea) -> None:
        if tipo in ("task_mentioned", "mention"):
            return self._mencion(p, momento, tipo, pr, tarea)
        if tipo in TEXTOS_TICKET:
            return self._ticket(p, momento, tipo)
        if tipo not in self.por_tipo:
            return self.aviso(p.id, momento, "system", f"Novedades de contecflow de {momento.strftime('%m/%Y')}",
                              "Consulta las mejoras de este mes.", "/", None)
        c = {"pr": pr, "t": tarea[1] if tarea else "", "semana": momento.isocalendar()[1]}
        titulo, cuerpo, url, recurso, con_pr, con_tarea = self.por_tipo[tipo](c)
        self.aviso(p.id, momento, tipo, titulo, cuerpo, url, recurso, pr if con_pr else None,
                   tarea[0] if con_tarea else None)

    def _mencion(self, p, momento, tipo, pr, tarea) -> None:
        ctx = self.ctx
        t_tit = tarea[1]
        quien = ctx.elegir(self.b.personas)
        self.aviso(p.id, momento, tipo, f"{_nombre_corto(quien.nombre)} te ha mencionado en «{t_tit}»",
                   "¿Puedes revisar el último comentario?", "/tasks", "tasks", pr, tarea[0])
        if quien.id != p.id:
            self.menciones.append({"mentioned_user": p.id, "mentioned_by": quien.id, "entity_type": "task",
                                   "entity_id": tarea[0],
                                   "context_text": f"@{_nombre_corto(p.nombre)} ¿puedes revisar «{t_tit}» antes "
                                                   f"de la entrega?"[:500],
                                   "is_read": momento.date() < ctx.hoy - timedelta(days=15), "created_at": momento})

    def _ticket(self, p, momento, tipo) -> None:
        t = self.ctx.elegir(self.tickets_de[p.id])
        cuando = max(momento, t.created_at) if t.created_at and t.created_at.tzinfo else momento
        self.aviso(p.id, cuando, tipo, f"{TEXTOS_TICKET[tipo]} {t.number} · {t.title}", None, "/service-desk",
                   "sd_tickets", ticket=t.id)


def _avisos(db, ctx, r, b, d) -> None:
    a = _Avisos(ctx, b, d)
    for p in b.personas:
        a.de_persona(p)
    r.insertar(M("notifications"), a.filas)
    r.insertar(M("mentions"), a.menciones)


# ═══════════════════════════════════════════════════════════════════════════════
# Reuniones con acta
# ═══════════════════════════════════════════════════════════════════════════════
TIPOS_REUNION = [
    ("Reunión de arranque", ["Se acuerda el alcance de la primera fase y el calendario de hitos.",
                             "Interlocutor único por parte del cliente para validar entregables."],
     ["Disponibilidad de los usuarios clave en verano"]),
    ("Seguimiento quincenal", ["Se mantiene la fecha de entrega de la fase en curso.",
                               "Se prioriza la corrección de las incidencias de la última entrega."],
     ["Dependencia del proveedor de integración"]),
    ("Comité de dirección", ["Se aprueba la ampliación de presupuesto para la fase 2.",
                             "Revisión trimestral de indicadores con el patrocinador."],
     ["Desviación de horas en la fase de construcción"]),
    ("Demo de sprint", ["El cliente valida las historias presentadas.",
                        "Se incorporan dos mejoras de usabilidad al backlog."], []),
    ("Retrospectiva", ["Se crea una guardia rotativa para el soporte durante el sprint.",
                       "Se limita el trabajo en curso a tres tareas por persona."],
     ["Interrupciones frecuentes del equipo"]),
    ("Cierre de proyecto", ["Se firma el acta de cierre.", "Se traslada el servicio al equipo de soporte."],
     ["Conocimiento concentrado en pocas personas"]),
]
ACCIONES_REUNION = ("Enviar el calendario actualizado al cliente", "Preparar la valoración del cambio de alcance",
                    "Revisar la estimación de la fase siguiente", "Solicitar accesos al entorno de pruebas",
                    "Documentar la decisión en la wiki del proyecto", "Convocar la demo con los usuarios clave")


def _reuniones(db, ctx, r, b, d) -> None:
    rng = ctx.rng
    acc = {k: [] for k in ("reuniones", "participantes", "segmentos", "acciones", "eventos", "traducciones")}
    proyectos = [p for p in b.proyectos if (p.fin - p.inicio).days > 20]
    for pr in proyectos:
        gente = d.miembros_de(pr, b)[:6]
        n = max(2, min(8, (pr.fin - pr.inicio).days // 60))
        for k in range(n):
            tipo, momento = _tipo_y_momento_de_reunion(ctx, pr, k, n)
            _reunion(ctx, b, d, pr, gente, tipo, momento, acc)
    reuniones, participantes, segmentos = acc["reuniones"], acc["participantes"], acc["segmentos"]
    acciones, eventos, traducciones = acc["acciones"], acc["eventos"], acc["traducciones"]
    r.insertar(M("ai_meetings"), reuniones)
    r.insertar(M("ai_meeting_participants"), participantes)
    r.insertar(M("ai_meeting_segments"), segmentos)
    r.insertar(M("ai_meeting_actions"), acciones)
    r.insertar(M("ai_meeting_events"), eventos)
    r.insertar(M("ai_meeting_translations"), traducciones)
    ya = {u for (u,) in db.execute(text("SELECT user_id FROM ai_meeting_user_prefs WHERE organization_id=:o"),
                                   {"o": ctx.org_id}).all()}
    prefs = [{"user_id": p.id, "collect_teams": True, "collect_meet": rng.random() < 0.5,
              "bot_for_my_calendar": False, "language": "es", "updated_at": ctx.instante()}
             for p in b.activas(ctx.hoy)[:60] if p.id not in ya]
    r.insertar(M("ai_meeting_user_prefs"), prefs)


def _tipo_y_momento_de_reunion(ctx, pr, k, n):
    """Arranque la primera, cierre la última (si el proyecto acabó) y seguimiento entre medias."""
    rng = ctx.rng
    if k == 0:
        return TIPOS_REUNION[0], utc_dt(pr.inicio + timedelta(days=rng.randint(0, 7)), rng.randint(9, 16))
    if k == n - 1 and pr.fin < ctx.hoy:
        return TIPOS_REUNION[-1], utc_dt(pr.fin, rng.randint(9, 16))
    return ctx.elegir(TIPOS_REUNION[1:-1]), ctx.instante(pr.inicio, pr.fin)


def _reunion(ctx, b, d, pr, gente, tipo, momento, acc) -> None:
    rng = ctx.rng
    titulo, decisiones, riesgos = tipo
    dur = ctx.elegir((30, 45, 60, 90))
    mid = _id()
    nombres = [d.por_id[u].nombre for u in gente]
    contacto = (b.contactos_portal.get(pr.client_id) or [(None, None)])[0][1]
    todos = nombres + ([contacto] if contacto else [])
    reciente = momento.date() > ctx.hoy - timedelta(days=365)
    lineas = [f"{_nombre_corto(nombres[0])}: Empezamos con el estado general de {pr.name}.",
              f"{_nombre_corto(nombres[-1])}: La fase en curso va según lo previsto salvo la integración.",
              f"{_nombre_corto(contacto or nombres[0])}: Necesitamos ver el informe antes del comité.",
              f"{_nombre_corto(nombres[0])}: {decisiones[0]}"]
    acc["reuniones"].append({
        "id": mid, "project_id": pr.id, "client_id": pr.client_id, "title": f"{titulo} · {pr.name}"[:255],
        "meeting_date": momento, "ends_at": momento + timedelta(minutes=dur),
        "platform": ctx.elegir(("teams", "teams", "meet", "zoom", "upload")), "duration_min": dur,
        "participants": js(todos), "transcript": "\n".join(lineas) if reciente else None,
        "summary": f"{titulo} de {pr.name.rstrip('.')}. {decisiones[0]} {decisiones[-1]}",
        "decisions": js(decisiones), "risks_mentioned": js(riesgos),
        "open_questions": js(["¿Se mantiene la fecha de la siguiente entrega?"] if rng.random() < 0.4 else []),
        "status": "lista", "origin": ctx.elegir(("transcript", "teams", "upload")),
        "original_language": "es", "consent_required": True, "created_by": gente[0],
        "transcript_purged_at": None if reciente else momento + timedelta(days=365),
        "created_at": momento, "updated_at": momento + timedelta(minutes=dur + 10)})
    for n_p, u in enumerate(gente):
        acc["participantes"].append({"meeting_id": mid, "user_id": u, "name": d.por_id[u].nombre,
                                     "role": "organizer" if n_p == 0 else "attendee", "consent": True,
                                     "consent_method": "aviso", "consent_at": momento, "language": "es",
                                     "created_at": momento})
    if contacto:
        acc["participantes"].append({"meeting_id": mid, "name": contacto, "role": "external", "consent": True,
                                     "consent_method": "aviso", "consent_at": momento, "language": "es",
                                     "created_at": momento})
    if reciente:
        _transcripcion_de_reunion(ctx, pr, mid, titulo, lineas, momento, acc)
    _acciones_de_reunion(ctx, d, pr, gente, mid, momento, acc)
    for e, tipo_e in enumerate(("creada", "transcrita", "acta_generada")):
        acc["eventos"].append({"meeting_id": mid, "tipo": tipo_e, "actor_id": gente[0], "datos": js({}),
                               "created_at": momento + timedelta(minutes=dur + e * 5)})


def _transcripcion_de_reunion(ctx, pr, mid, titulo, lineas, momento, acc) -> None:
    for o, linea in enumerate(lineas):
        quien, dicho = linea.split(": ", 1)
        acc["segmentos"].append({"meeting_id": mid, "orden": o, "speaker": quien, "start_ms": o * 45000,
                                 "end_ms": o * 45000 + 40000, "text": dicho, "language": "es", "created_at": momento})
    if ctx.rng.random() < 0.15:
        acc["traducciones"].append({"meeting_id": mid, "language": "en",
                                    "contenido": js({"summary": f"{titulo} meeting for {pr.name}: decisions "
                                                                "agreed and next steps assigned."}),
                                    "provider": "local", "created_at": momento + timedelta(hours=1)})


def _acciones_de_reunion(ctx, d, pr, gente, mid, momento, acc) -> None:
    rng = ctx.rng
    tareas = d.tareas.get(pr.id, [])
    for _ in range(rng.randint(1, 3)):
        resp = ctx.elegir(gente)
        tarea = ctx.elegir(tareas) if tareas and rng.random() < 0.6 else None
        acc["acciones"].append({"meeting_id": mid, "description": ctx.elegir(ACCIONES_REUNION),
                                "assignee_name": d.por_id[resp].nombre, "assignee_id": resp,
                                "due_date": momento + timedelta(days=rng.randint(3, 15)),
                                "due_date_text": "en dos semanas", "task_id": tarea[0] if tarea else None,
                                "is_created": bool(tarea), "created_at": momento})


# ═══════════════════════════════════════════════════════════════════════════════
# Encuestas
# ═══════════════════════════════════════════════════════════════════════════════
def _encuestas(db, ctx, r, b, d) -> None:
    rng = ctx.rng
    nps = []
    for cl in b.clientes:
        if cl.kind in ("internal", "interno"):
            continue
        base = rng.uniform(6.0, 9.2)
        deriva = rng.choice((-0.25, -0.1, 0.0, 0.05, 0.12))        # por año: algunos se deterioran
        contactos = b.contactos_portal.get(cl.id) or []
        trimestre = max(cl.alta, ctx.inicio)
        while trimestre <= ctx.hoy:
            anios = (trimestre - cl.alta).days / 365
            for _ in range(rng.randint(2, 6)):
                nota = max(0, min(10, round(rng.gauss(base + deriva * anios, 1.4))))
                cat = "promoter" if nota >= 9 else ("passive" if nota >= 7 else "detractor")
                momento = ctx.instante(trimestre, min(trimestre + timedelta(days=30), ctx.hoy))
                nps.append({"client_id": cl.id, "score": nota, "category": cat,
                            "comment": ctx.elegir(NPS_COMENTARIOS[cat]) if rng.random() < 0.7 else None,
                            "respondent": ctx.elegir(contactos)[1] if contactos else ctx.nombre_persona(),
                            "source": ctx.elegir(("portal", "email", "encuesta_trimestral")), "survey_type": "nps",
                            "created_at": momento})
            trimestre += timedelta(days=91)
    r.insertar(M("client_nps"), nps)

    encuestas = []
    for pr in b.proyectos:
        contactos = b.contactos_portal.get(pr.client_id) or []
        if not contactos:
            continue
        for k in range(1 if (pr.fin - pr.inicio).days < 180 else 3):
            enviada = utc_dt(pr.inicio + timedelta(days=(pr.fin - pr.inicio).days * (k + 1) // 3), 10)
            if enviada.date() > ctx.hoy:
                continue
            reciente = enviada.date() > ctx.hoy - timedelta(days=14)
            estado = "pending" if reciente else ("completed" if rng.random() < 0.8 else "expired")
            punt = lambda: rng.choice((3, 4, 4, 4, 5, 5))  # noqa: E731
            fila = {"project_id": pr.id, "client_id": ctx.elegir(contactos)[0],
                    "title": f"Satisfacción con {pr.name} · {'cierre' if k == 2 else 'seguimiento'}",
                    "status": estado, "sent_at": enviada, "expires_at": enviada + timedelta(days=14)}
            if estado == "completed":
                fila.update(overall_satisfaction=punt(), communication_score=punt(), quality_score=punt(),
                            deadline_score=rng.choice((2, 3, 3, 4, 4, 5)), nps_score=rng.choice((6, 7, 8, 8, 9, 9, 10)),
                            would_recommend=rng.random() < 0.8, completed_at=enviada + timedelta(days=rng.randint(1, 10)),
                            comments=ctx.elegir(NPS_COMENTARIOS["promoter"] + NPS_COMENTARIOS["passive"]))
            encuestas.append(fila)
    r.insertar(M("client_surveys"), encuestas)


# ═══════════════════════════════════════════════════════════════════════════════
# Formularios públicos
# ═══════════════════════════════════════════════════════════════════════════════
FORMULARIOS = [
    ("Soporte técnico para clientes", "ticket", "Incidencias y consultas desde la web corporativa.", "soporte",
     ["No puedo acceder al portal", "Error al exportar el informe mensual", "Consulta sobre la factura de marzo",
      "Solicitud de alta de usuario", "El cuadro de mando no carga los datos"]),
    ("Petición de presupuesto", "task", "Solicitudes de presupuesto de nuevos proyectos.", "comercial",
     ["Presupuesto para implantación de CRM", "Auditoría de seguridad de la red", "Migración a la nube",
      "Desarrollo de app móvil para comerciales", "Cuadro de mando de ventas"]),
    ("Reclamaciones", "ticket", "Reclamaciones formales de clientes.", "reclamacion",
     ["Retraso en la entrega comprometida", "Facturación duplicada", "Incumplimiento del SLA de respuesta"]),
    ("Alta de proveedor", "task", "Proveedores que quieren homologarse.", "proveedores",
     ["Homologación como subcontrata de desarrollo", "Alta como proveedor de hardware",
      "Servicios de traducción técnica"]),
    ("Canal ético", "ticket", "Comunicaciones confidenciales (Ley 2/2023).", "etica",
     ["Posible conflicto de interés en una compra", "Comportamiento inadecuado en una reunión"]),
    ("Inscripción a jornadas", "task", "Inscripciones a jornadas y webinars.", "eventos",
     ["Inscripción al webinar de analítica", "Inscripción a la jornada de ciberseguridad",
      "Inscripción al taller de metodologías ágiles"]),
    ("Ejercicio de derechos RGPD", "ticket", "Acceso, rectificación, supresión u oposición.", "rgpd",
     ["Solicitud de acceso a mis datos", "Solicitud de supresión de datos de contacto", "Oposición a comunicaciones"]),
    ("Sugerencias de mejora", "task", "Ideas de clientes y usuarios para mejorar el servicio.", "mejora",
     ["Exportar el informe a PDF", "Modo oscuro en el portal", "Avisos por SMS de incidencias críticas"]),
    ("Solicitud de demostración", "task", "Peticiones de demo de nuestros servicios.", "demo",
     ["Demo del cuadro de mando", "Demo del portal de clientes", "Demo de la app móvil"]),
    ("Baja de servicio", "ticket", "Solicitudes de baja o cancelación.", "baja",
     ["Baja del servicio de mantenimiento", "Cancelación de licencias sobrantes"]),
]


def _formularios(db, ctx, r, b, d) -> None:
    rng = ctx.rng
    formularios, envios = [], []
    proyectos = [p for p in b.proyectos if p.status == "active"] or b.proyectos
    for nombre, tipo, desc, cat, asuntos in FORMULARIOS:
        fid = _id()
        creado = ctx.instante(ctx.inicio, ctx.inicio + timedelta(days=700))
        cuantos = rng.randint(120, 420) if cat != "etica" else rng.randint(15, 40)
        formularios.append({"id": fid, "name": nombre, "description": desc, "form_type": tipo,
                            "token": secrets.token_urlsafe(24), "is_active": cat != "eventos",
                            "target_project_id": ctx.elegir(proyectos).id if tipo == "task" else None,
                            "default_priority": "medium", "default_category": cat,
                            "success_message": "Gracias. Hemos recibido tu solicitud y te responderemos pronto.",
                            "notify_emails": js([]), "submission_count": cuantos, "created_by": d.admin,
                            "created_at": creado, "updated_at": creado})
        for _ in range(cuantos):
            quien = ctx.nombre_persona()
            asunto = ctx.elegir(asuntos)
            envios.append({"form_id": fid, "submitter_name": None if cat == "etica" and rng.random() < 0.6 else quien,
                           "submitter_email": None if cat == "etica" else ctx.email_de(quien),
                           "subject": asunto, "description": f"{asunto}. " + ctx.elegir((
                               "Os agradecería una respuesta lo antes posible.",
                               "Adjunto más detalle si lo necesitáis.",
                               "Es la segunda vez que lo comunicamos.",
                               "Quedo a la espera de vuestras noticias.")),
                           "priority": ctx.elegir(("low", "medium", "medium", "high")), "category": cat,
                           "created_entity_type": tipo, "ip_address": None,
                           "submitted_at": ctx.instante(creado.date(), ctx.hoy)})
    r.insertar(M("public_forms"), formularios)
    r.insertar(M("public_form_submissions"), envios)


# ═══════════════════════════════════════════════════════════════════════════════
# Auditorías
# ═══════════════════════════════════════════════════════════════════════════════
AMBITOS = [("Sede Madrid", "sede", [("Oficinas", "area"), ("CPD principal", "area"), ("Almacén de equipos", "area")]),
           ("Sede Barcelona", "sede", [("Oficinas", "area"), ("Sala de servidores", "area")]),
           ("Sede Valencia", "sede", [("Oficinas", "area")]),
           ("Procesos corporativos", "proceso", [("Gestión de proyectos", "proceso"), ("Service desk", "proceso"),
                                                 ("Compras y proveedores", "proceso"), ("Recursos humanos", "proceso"),
                                                 ("Desarrollo de software", "proceso")])]
PLANES = [("Auditoría interna ISO 9001", "interna", "iso9001_interna", "FREQ=YEARLY", 1),
          ("LPA de desarrollo de software", "lpa", "lpa", "FREQ=MONTHLY", 12),
          ("Inspección 5S del almacén de equipos", "cinco_s", "cinco_s", "FREQ=MONTHLY;INTERVAL=3", 4),
          ("Autoevaluación de proveedores", "autoevaluacion", "autoevaluacion_proveedor", "FREQ=YEARLY", 4),
          ("Auditoría de proveedor de nube", "proveedor", "proveedor", "FREQ=YEARLY", 1),
          ("Auditoría interna de seguridad de la información", "seguridad_informacion", None, "FREQ=YEARLY", 1),
          ("Inspección 5S de oficinas", "cinco_s", "cinco_s", "FREQ=MONTHLY", 12),
          ("LPA de service desk", "lpa", "lpa", "FREQ=WEEKLY", 26),
          ("Gemba walk de dirección", "gemba", "gemba", "FREQ=MONTHLY", 6),
          ("Inspección de seguridad y salud", "sst", "inspeccion_seguridad", "FREQ=MONTHLY", 4),
          ("Auditoría de medio ambiente", "medio_ambiente", "iso14001", "FREQ=YEARLY", 1),
          ("Evaluación de proveedores críticos", "proveedor", "proveedor", "FREQ=YEARLY", 6)]
HALLAZGOS = {
    "nc_mayor": ["No hay evidencia de revisión de accesos en el último semestre",
                 "Copias de seguridad sin pruebas de restauración documentadas"],
    "nc_menor": ["Procedimiento de altas de usuario sin actualizar", "Extintor con revisión caducada",
                 "Acta de revisión por la dirección sin firmar", "Registro de formación incompleto"],
    "observacion": ["Cableado sin etiquetar en el rack 3", "Puestos con documentación a la vista",
                    "Indicadores del proceso sin objetivo definido"],
    "oportunidad": ["Automatizar el informe mensual de indicadores", "Unificar las plantillas de actas"],
    "buena_practica": ["Tablero visual del equipo actualizado a diario"],
    "corregido_en_sitio": ["Salida de emergencia obstruida por cajas (retiradas durante la visita)"],
}


def _auditorias(db, ctx, r, b, d) -> None:
    a = _Auditorias(db, ctx, r, b, d)
    a.ambitos()
    a.programas_anuales()
    a.planes_y_auditorias()
    a.insertar()


class _Auditorias:
    """Ámbitos, programas anuales, planes y auditorías con respuestas, hallazgos, acciones y evidencias."""

    def __init__(self, db, ctx, r, b, d):
        # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
        from app.services.auditorias import catalogo
        self.db, self.ctx, self.rng, self.r, self.b, self.d = db, ctx, ctx.rng, r, b, d
        org = ctx.org_id
        with db.begin_nested():
            catalogo.sembrar(db, org)
        self.tipos = {c: (json.loads(cl) if isinstance(cl, str) else cl, pc)
                      for c, cl, pc in db.execute(text("SELECT clave, clasificaciones, plantilla_clave FROM aud_tipos "
                                                       "WHERE organization_id=:o"), {"o": org}).all()}
        self.plantillas = {c: (pid, v) for c, pid, v in db.execute(text(
            "SELECT clave, id, version_vigente FROM frm_plantillas WHERE organization_id=:o"), {"o": org}).all()}
        self.versiones = {(pid, n): vid for pid, n, vid in db.execute(text(
            "SELECT plantilla_id, numero, id FROM frm_versiones WHERE organization_id=:o"), {"o": org}).all()}
        self.preguntas: dict[str, list] = {}
        for vid, clave, tipo, pmax in db.execute(text(
                "SELECT version_id, clave, tipo, puntos_max FROM frm_preguntas WHERE organization_id=:o "
                "AND version_id IS NOT NULL AND tipo IN ('ok_nok_na','si_no_na','escala') ORDER BY orden"),
                {"o": org}).all():
            self.preguntas.setdefault(vid, []).append((clave, tipo, float(pmax or 1)))
        self.calidad = b.de_departamento(r"calidad|qa|complian|ciber") or b.personas[:10]
        self.programas: dict[int, str] = {}
        self.planes, self.auditorias = [], []
        self.respuestas, self.hallazgos, self.acciones, self.evidencias = [], [], [], []
        self.n_aud = self.n_hal = 0

    def ambitos(self) -> None:
        ctx, d = self.ctx, self.d
        ambitos = []
        n_amb = 0
        for nombre, nivel, hijos in AMBITOS:
            n_amb += 1
            pid = _id()
            ambitos.append({"id": pid, "codigo": f"AMB-{n_amb:03d}", "nombre": nombre, "nivel": nivel, "ruta": nombre,
                            "profundidad": 0, "responsable_id": ctx.elegir(self.calidad).id, "activo": True,
                            "created_by": d.admin, "created_at": utc_dt(ctx.inicio, 9)})
            for h, hn in hijos:
                n_amb += 1
                ambitos.append({"id": _id(), "padre_id": pid, "codigo": f"AMB-{n_amb:03d}", "nombre": h, "nivel": hn,
                                "ruta": f"{nombre} / {h}", "profundidad": 1,
                                "responsable_id": ctx.elegir(self.b.personas).id, "activo": True,
                                "created_by": d.admin, "created_at": utc_dt(ctx.inicio, 9)})
        hay_amb = {c for (c,) in self.db.execute(text("SELECT codigo FROM aud_ambitos WHERE organization_id=:o"),
                                                 {"o": ctx.org_id}).all()}
        ambitos = [a for a in ambitos if a["codigo"] not in hay_amb]
        self.r.insertar(M("aud_ambitos"), ambitos)
        self.ids_ambito = [a["id"] for a in ambitos] or [None]

    def programas_anuales(self) -> None:
        ctx, d = self.ctx, self.d
        filas_prog = []
        for n, anio in enumerate(range(ctx.inicio.year + 1, ctx.hoy.year + 1), start=1):
            pid = _id()
            self.programas[anio] = pid
            resp = ctx.elegir(self.calidad).id
            filas_prog.append({"id": pid, "codigo": f"PRA-{n:04d}", "nombre": f"Programa anual de auditorías {anio}",
                               "anio": anio, "objetivos": "Verificar la eficacia del sistema de gestión integrado y la "
                                                          "seguridad de la información; seguimiento de proveedores "
                                                          "críticos.",
                               "riesgos": "Cambios organizativos, nuevos clientes regulados y dependencia de proveedores.",
                               "alcance": "Todas las sedes y procesos certificados.", "responsable_id": resp,
                               "estado": "cerrado" if anio < ctx.hoy.year else "en_curso", "aprobado_por": d.admin,
                               "aprobado_en": utc_dt(date(anio - 1, 12, 15), 10), "created_by": resp,
                               "created_at": utc_dt(date(anio - 1, 12, 1), 10)})
        self.r.insertar(M("aud_programas"), filas_prog)

    def planes_y_auditorias(self) -> None:
        ctx = self.ctx
        for n, (nombre, tipo, plantilla, rrule, veces) in enumerate(PLANES, start=1):
            if tipo not in self.tipos:
                continue
            clave_pl = plantilla or self.tipos[tipo][1]
            self.planes.append({"id": _id(), "codigo": f"PLA-{n:04d}", "nombre": nombre, "tipo": tipo,
                                "plantilla_id": self.plantillas.get(clave_pl, (None,))[0],
                                "programa_id": self.programas.get(ctx.hoy.year),
                                "ambito_ids": self.rng.sample(self.ids_ambito, min(2, len(self.ids_ambito))),
                                "rrule": rrule, "ventana_dias": 7, "auditores": [p.id for p in self.calidad[:3]],
                                "estrategia": "rotacion", "aviso_dias": 3, "antelacion_dias": 30,
                                "generado_hasta": ctx.hoy + timedelta(days=180), "activo": False,
                                "created_by": self.d.admin, "created_at": utc_dt(ctx.inicio, 9),
                                "_veces": veces, "_plantilla": clave_pl})
        for plan in self.planes:
            self._auditorias_del_plan(plan)

    def _auditorias_del_plan(self, plan) -> None:
        ctx = self.ctx
        veces = plan.pop("_veces")
        pl = self.plantillas.get(plan.pop("_plantilla"))
        version = self.versiones.get((pl[0], pl[1])) if pl else None
        qs = self.preguntas.get(version, [])
        clasif = [c for c in (self.tipos[plan["tipo"]][0] or []) if c in HALLAZGOS] or ["nc_menor", "observacion"]
        for anio in range(ctx.inicio.year + 1, ctx.hoy.year + 1):
            for k in range(veces):
                prevista = date(anio, 1, 1) + timedelta(days=int(365 * (k + 0.5) / veces))
                if prevista <= ctx.hoy + timedelta(days=60):
                    self._auditoria(plan, anio, prevista, version, qs, clasif)

    def _estado(self, prevista) -> str:
        ctx = self.ctx
        if prevista > ctx.hoy:
            return "planificada"
        if prevista > ctx.hoy - timedelta(days=20):
            return ctx.elegir(("en_curso", "enviada", "en_revision"))
        return "anulada" if self.rng.random() < 0.03 else "cerrada"

    def _auditoria(self, plan, anio, prevista, version, qs, clasif) -> None:
        ctx, b = self.ctx, self.b
        self.n_aud += 1
        aid = _id()
        auditor = ctx.elegir(self.calidad)
        auditado = ctx.elegir(b.activas(min(prevista, ctx.hoy)) or b.personas)
        estado = self._estado(prevista)
        fila = {"id": aid, "origen": "auditorias", "codigo": f"AUD-{self.n_aud:04d}", "tipo": plan["tipo"],
                "titulo": f"{plan['nombre']} · {prevista.strftime('%m/%Y')}", "version_id": version,
                "plan_id": plan["id"], "programa_aud_id": self.programas.get(anio),
                "ambito_id": ctx.elegir(plan["ambito_ids"]) if plan["ambito_ids"] else None,
                "estado": estado, "fecha_prevista": prevista, "ventana_hasta": prevista + timedelta(days=7),
                "auditor_usuario_id": auditor.id, "responsable_id": auditor.id, "auditado_id": auditado.id,
                "equipo": [auditor.id], "idioma": "es", "sin_conexion": False, "creado_por": auditor.id,
                "plan": f"Revisión de {plan['nombre'].lower()} según el programa anual.",
                "created_at": utc_dt(prevista - timedelta(days=30), 9)}
        if estado in ("cerrada", "en_curso", "enviada", "en_revision"):
            self._ejecutar(fila, aid, auditor, estado, prevista, qs, clasif)
        self.auditorias.append(fila)

    def _ejecutar(self, fila, aid, auditor, estado, prevista, qs, clasif) -> None:
        rng = self.rng
        inicio = utc_dt(prevista + timedelta(days=rng.randint(0, 5)), 9)
        fila.update(fecha_inicio=inicio.date(), iniciada_en=inicio)
        puntos, posibles, fallos = self._respuestas(aid, auditor, inicio, qs)
        nota = round(100 * puntos / posibles, 1) if posibles else round(rng.uniform(70, 98), 1)
        fila.update(nota=nota, semaforo="verde" if nota >= 85 else ("ambar" if nota >= 70 else "rojo"))
        if estado != "en_curso":
            fila["enviada_en"] = inicio + timedelta(hours=3)
        if estado == "cerrada":
            fin = inicio + timedelta(days=rng.randint(1, 10))
            fila.update(fecha_fin=fin.date(), cerrada_en=fin,
                        conclusion="favorable" if nota >= 85 else ("con_condiciones" if nota >= 70 else "desfavorable"),
                        resultado=f"Nota {nota}. {len(fallos)} puntos con incumplimiento.")
        for rid in fallos or ([None] if rng.random() < 0.3 else []):
            self._hallazgo(aid, rid, auditor, estado, prevista, inicio, clasif)

    def _respuestas(self, aid, auditor, inicio, qs) -> tuple[float, float, list]:
        rng = self.rng
        puntos = posibles = 0.0
        fallos = []
        for clave, tipo_q, pmax in qs:
            malo = rng.random() < 0.12
            v, pts = _valor_de_respuesta(rng, tipo_q, pmax, malo)
            puntos += pts
            posibles += pmax
            rid = _id()
            self.respuestas.append({"id": rid, "auditoria_id": aid, "pregunta_clave": clave, "muestra": 0,
                                    "valor": v, "na": False, "puntos": pts, "puntos_max": pmax, "falla": malo,
                                    "comentario": "Ver hallazgo asociado." if malo else None,
                                    "respondida_por": auditor.id, "respondida_en": inicio, "recibida_en": inicio})
            if malo:
                fallos.append(rid)
        return puntos, posibles, fallos

    def _hallazgo(self, aid, rid, auditor, estado, prevista, inicio, clasif) -> None:
        ctx, rng = self.ctx, self.rng
        self.n_hal += 1
        tipo_h = ctx.elegir(clasif)
        hid = _id()
        cerrado = estado == "cerrada" and prevista < ctx.hoy - timedelta(days=90)
        self.hallazgos.append({
            "id": hid, "origen": "auditorias", "auditoria_id": aid, "respuesta_id": rid,
            "codigo": f"HAL-{self.n_hal:04d}", "tipo": tipo_h, "critica": tipo_h == "nc_mayor",
            "titulo": ctx.elegir(HALLAZGOS[tipo_h]),
            "descripcion": "Detectado durante la auditoría; evidencia en el expediente.",
            "estado": "cerrado" if cerrado else ctx.elegir(("abierto", "en_correccion", "corregido")),
            "fecha_limite": prevista + timedelta(days=60), "destino": "accion",
            "cerrado_por": auditor.id if cerrado else None,
            "cerrado_en": utc_dt(prevista + timedelta(days=rng.randint(20, 80))) if cerrado else None,
            "creado_por": auditor.id, "created_at": inicio})
        if tipo_h in ("nc_mayor", "nc_menor", "observacion"):
            self._accion(hid, tipo_h, auditor, prevista, inicio, cerrado)
        if self.d.documentos and rng.random() < 0.5:
            self.evidencias.append({"auditoria_id": aid, "respuesta_id": rid, "hallazgo_id": hid,
                                    "tipo": "adjunto", "document_id": ctx.elegir(self.d.documentos),
                                    "huella": hashlib.sha256(hid.encode()).hexdigest(), "anotada": False,
                                    "tomada_en": inicio, "subida_por": auditor.id, "created_at": inicio})

    def _accion(self, hid, tipo_h, auditor, prevista, inicio, cerrado) -> None:
        ctx = self.ctx
        resp = ctx.elegir(self.b.activas(min(prevista, ctx.hoy)) or self.b.personas)
        self.acciones.append({
            "origen": "auditorias", "hallazgo_id": hid,
            "clase": "correctiva" if tipo_h != "observacion" else "preventiva",
            "metodo": ctx.elegir(("simple", "cinco_porques", "ishikawa")),
            "analisis_causa": "Falta de un responsable claro del control y de recordatorios periódicos.",
            "plan": "Asignar responsable, actualizar el procedimiento y programar revisión trimestral.",
            "responsable_id": resp.id, "fecha_limite": prevista + timedelta(days=45),
            "estado": "verificada" if cerrado else ctx.elegir(("abierta", "en_curso", "hecha")),
            "hecho_por": resp.id if cerrado else None,
            "hecho_en": utc_dt(prevista + timedelta(days=30)) if cerrado else None,
            "verificado_por": auditor.id if cerrado else None,
            "verificado_en": utc_dt(prevista + timedelta(days=50)) if cerrado else None,
            "verificacion": "Comprobado en la revisión de seguimiento." if cerrado else None,
            "creado_por": auditor.id, "created_at": inicio})

    def insertar(self) -> None:
        db, ctx, r = self.db, self.ctx, self.r
        hay_cod = {c for (c,) in db.execute(text("SELECT codigo FROM aud_planes WHERE organization_id=:o"),
                                            {"o": ctx.org_id}).all()}
        r.insertar(M("aud_planes"), [p for p in self.planes if p["codigo"] not in hay_cod])
        for tabla, filas in (("aud_auditorias", self.auditorias), ("aud_respuestas", self.respuestas),
                             ("aud_hallazgos", self.hallazgos), ("aud_acciones", self.acciones),
                             ("aud_evidencias", self.evidencias)):
            r.insertar(M(tabla), filas)
        for modelo, pref in (("AUD", "aud_auditorias"), ("HAL", "aud_hallazgos"), ("PRA", "aud_programas"),
                             ("PLA", "aud_planes")):
            ajustar_numeracion(db, ctx, pref, "codigo", modelo, entidad=f"auditorias_{modelo.lower()}")


def _valor_de_respuesta(rng, tipo_q: str, pmax: float, malo: bool) -> tuple:
    """(valor, puntos) de una pregunta: escala 1-5 o sí/no y ok/nok."""
    if tipo_q == "escala":
        v = rng.randint(1, 2) if malo else rng.randint(4, 5)
        return v, pmax * (v - 1) / 4
    bueno, mal = ("ok", "nok") if tipo_q == "ok_nok_na" else ("si", "no")
    return (mal, 0.0) if malo else (bueno, pmax)


# ═══════════════════════════════════════════════════════════════════════════════
# Certificaciones
# ═══════════════════════════════════════════════════════════════════════════════
PROGRAMAS_CERT = [("iso27001", "ISO/IEC 27001 · SGSI corporativo", "certificado", 9, None),
                  ("tisax", "TISAX AL2 · clientes de automoción", "certificado", 7, "AL2"),
                  ("nis2", "NIS2 · adecuación a la directiva", "en_curso", 2, None),
                  ("sox", "SOX · controles generales de TI", "en_curso", 3, None),
                  ("iso27001", "ISO/IEC 27001 · centro de datos de Barcelona", "certificado", 7, None),
                  ("iso27001", "ISO/IEC 27001 · servicio gestionado de clientes", "certificado", 4, None),
                  ("tisax", "TISAX AL3 · prototipos", "en_curso", 1, "AL3"),
                  ("jsox", "J-SOX · filial japonesa", "en_curso", 2, None),
                  ("iec62443", "IEC 62443 · plataforma OT de clientes industriales", "en_curso", 1, None),
                  ("nis2", "NIS2 · cadena de suministro", "borrador", 0, None)]


def _certificaciones(db, ctx, r, b, d) -> None:
    c = _Certificaciones(db, ctx, r, b, d)
    c.entidades_y_auditores()
    for n, prog in enumerate(PROGRAMAS_CERT, start=1):
        c.programa(n, *prog)
    c.insertar()


class _Certificaciones:
    """Entidades certificadoras, programas con aplicabilidad, pruebas, evidencias, certificados e incidentes."""

    def __init__(self, db, ctx, r, b, d):
        from app.services.certificaciones import catalogo
        self.db, self.ctx, self.rng, self.r, self.b, self.d = db, ctx, ctx.rng, r, b, d
        org = ctx.org_id
        with db.begin_nested():
            catalogo.sembrar(db, org)
        self.marcos = {c: i for c, i in db.execute(text("SELECT clave, id FROM cert_marcos WHERE organization_id=:o"),
                                                   {"o": org}).all()}
        self.controles_de: dict[str, list] = {}
        for mid, cid, titulo in db.execute(text(
                "SELECT DISTINCT c.marco_id, c.control_id, k.titulo FROM cert_correspondencias c "
                "JOIN cert_controles k ON k.id=c.control_id WHERE c.organization_id=:o"), {"o": org}).all():
            self.controles_de.setdefault(mid, []).append((cid, titulo))
        self.seguridad = b.de_departamento(r"ciber|complian|legal|calidad|infra") or b.personas[:10]
        self.hechos = {c for (c,) in db.execute(text("SELECT codigo FROM cert_programas WHERE organization_id=:o"),
                                                {"o": org}).all()}
        self.programas, self.aplic, self.pruebas, self.evid, self.certs, self.incid = [], [], [], [], [], []
        self.n_inc = 0
        self.entidad = None

    def entidades_y_auditores(self) -> None:
        db, ctx = self.db, self.ctx
        org = ctx.org_id
        subs = [s for (s,) in db.execute(text("SELECT id FROM subcontractors WHERE organization_id=:o ORDER BY code"),
                                         {"o": org}).all()]
        ya_ent = {s for (s,) in db.execute(text("SELECT subcontractor_id FROM cert_entidades WHERE organization_id=:o"),
                                           {"o": org}).all()}
        entidades, auditores = [], []
        for s, tipo_e in [(s, t) for s in subs[:5] for t in ("certificadora", "laboratorio") if s not in ya_ent]:
            eid = _id()
            entidades.append({"id": eid, "tipo": tipo_e, "subcontractor_id": s,
                              "acreditaciones": js(["ENAC", "ISO/IEC 17021-1"]), "activo": True,
                              "created_at": utc_dt(ctx.inicio, 9)})
            for _ in range(2):
                nombre = ctx.nombre_persona()
                auditores.append({"entidad_id": eid, "nombre": nombre, "email": ctx.email_de(nombre),
                                  "cualificaciones": "Auditor jefe ISO/IEC 27001; IRCA",
                                  "independencia_declarada": True, "nda_firmado_el": ctx.inicio + timedelta(days=200),
                                  "desde": ctx.inicio + timedelta(days=200), "activo": True,
                                  "created_at": utc_dt(ctx.inicio, 9)})
        self.r.insertar(M("cert_entidades"), entidades)
        self.r.insertar(M("cert_auditores"), auditores)
        self.entidad = entidades[0]["id"] if entidades else None

    def programa(self, n, clave, nombre, estado, anios_atras, nivel) -> None:
        ctx = self.ctx
        codigo = f"CERT-{n:04d}"
        if clave not in self.marcos or codigo in self.hechos:
            return
        pid = _id()
        inicio = min(date(ctx.hoy.year - anios_atras, 2, 1), ctx.hoy - timedelta(days=30))
        resp = ctx.elegir(self.seguridad).id
        self.programas.append({"id": pid, "codigo": codigo, "nombre": nombre, "estado": estado,
                               "descripcion": f"Programa de {nombre.split(' · ')[0]} de la empresa.",
                               "alcance": js({"sedes": ["Madrid", "Barcelona"],
                                              "procesos": ["Desarrollo", "Service desk", "Infraestructura"]}),
                               "objetivos": js([{"marco": clave, "nivel": nivel}]), "responsable_id": resp,
                               "patrocinador_id": self.d.admin, "fecha_inicio": inicio,
                               "fecha_objetivo": inicio + timedelta(days=400), "creado_por": resp,
                               "created_at": utc_dt(inicio, 9)})
        for cid, titulo in self.controles_de.get(self.marcos[clave], [])[:120]:
            self._control(pid, cid, titulo, estado, inicio, resp)
        if estado == "certificado":
            self._certificados(pid, n, clave, nivel, inicio, resp)
        if clave == "nis2":
            self._incidentes_nis2(pid, inicio, resp)

    def _control(self, pid, cid, titulo, estado, inicio, resp) -> None:
        ctx, rng = self.ctx, self.rng
        apid = _id()
        implantado = estado == "certificado" or rng.random() < 0.6
        self.aplic.append({"id": apid, "programa_id": pid, "control_id": cid, "aplica": rng.random() > 0.05,
                           "justificacion": None,
                           "estado": "implantado" if implantado else ctx.elegir(("pendiente", "en_curso")),
                           "eficacia": ctx.elegir(("eficaz", "eficaz", "parcial")) if implantado else "sin_evaluar",
                           "responsable_id": ctx.elegir(self.seguridad).id,
                           "implantado_en": utc_dt(inicio + timedelta(days=rng.randint(60, 300))) if implantado else None,
                           "ultima_revision": ctx.fecha(inicio, ctx.hoy), "created_at": utc_dt(inicio, 9)})
        if implantado and rng.random() < 0.5:
            self.pruebas.append({"aplicabilidad_id": apid, "tipo": ctx.elegir(("diseno", "eficacia_operativa")),
                                 "periodo_desde": ctx.hoy - timedelta(days=365), "periodo_hasta": ctx.hoy,
                                 "poblacion": rng.randint(20, 400), "muestra": rng.randint(5, 25),
                                 "metodo": "Muestreo aleatorio sobre los registros del periodo.",
                                 "resultado": ctx.elegir(("superada", "superada", "con_excepciones")),
                                 "probado_por": ctx.elegir(self.seguridad).id,
                                 "probado_en": ctx.instante(ctx.hoy - timedelta(days=300), ctx.hoy),
                                 "created_at": ctx.instante(ctx.hoy - timedelta(days=300), ctx.hoy)})
        if implantado:
            desde = ctx.fecha(inicio, ctx.hoy)
            docs = self.d.documentos
            self.evid.append({"programa_id": pid, "aplicabilidad_id": apid, "control_id": cid,
                              "titulo": f"Evidencia · {titulo}"[:300],
                              "tipo": ctx.elegir(("documento", "registro", "informe_sistema")), "origen": "manual",
                              "document_id": ctx.elegir(docs) if docs and rng.random() < 0.4 else None,
                              "sha256": hashlib.sha256(apid.encode()).hexdigest(), "valida_desde": desde,
                              "caduca_el": desde + timedelta(days=365), "creado_por": resp,
                              "created_at": utc_dt(desde, 10)})

    def _certificados(self, pid, n, clave, nivel, inicio, resp) -> None:
        hoy = self.ctx.hoy
        emitido = inicio + timedelta(days=330)
        k = 0
        while emitido <= hoy:
            k += 1
            vigente = emitido + timedelta(days=3 * 365) > hoy
            self.certs.append({"programa_id": pid, "marco_id": self.marcos[clave],
                               "numero": f"{clave.upper()}-{emitido.year}-{n}{k:02d}", "entidad_id": self.entidad,
                               "alcance": "Desarrollo, soporte y operación de servicios TI.", "nivel": nivel,
                               "emitido_el": emitido, "valido_hasta": emitido + timedelta(days=3 * 365),
                               "estado": "vigente" if vigente else "caducado",
                               "proxima_auditoria": emitido + timedelta(days=365) if vigente else None,
                               "tipo_proxima": "seguimiento" if vigente else None, "creado_por": resp,
                               "created_at": utc_dt(emitido, 10)})
            emitido += timedelta(days=3 * 365)

    def _incidentes_nis2(self, pid, inicio, resp) -> None:
        ctx, rng = self.ctx, self.rng
        for _ in range(7):
            self.n_inc += 1
            det = ctx.instante(inicio, ctx.hoy)
            cerrado = det.date() < ctx.hoy - timedelta(days=30)
            self.incid.append({"programa_id": pid, "codigo": f"NIS2-{self.n_inc:04d}",
                               "titulo": ctx.elegir(("Caída del servicio de correo durante 6 horas",
                                                     "Acceso no autorizado a una cuenta de proveedor",
                                                     "Ransomware bloqueado en un portátil",
                                                     "Indisponibilidad del portal de clientes")),
                               "descripcion": "Incidente evaluado según los criterios de la directiva.",
                               "detectado_en": det, "significativo": rng.random() < 0.3, "transfronterizo": False,
                               "impacto": "Servicio degradado para varios clientes.",
                               "estado": "cerrado" if cerrado else "abierto", "autoridad": "INCIBE-CERT",
                               "alerta_enviada_en": det + timedelta(hours=20), "responsable_id": resp,
                               "creado_por": resp, "cerrado_en": det + timedelta(days=20) if cerrado else None,
                               "created_at": det})

    def insertar(self) -> None:
        for tabla, filas in (("cert_programas", self.programas), ("cert_aplicabilidad", self.aplic),
                             ("cert_pruebas", self.pruebas), ("cert_evidencias", self.evid),
                             ("cert_certificados", self.certs), ("cert_incidentes", self.incid)):
            self.r.insertar(M(tabla), filas)
        if self.programas:
            ajustar_numeracion(self.db, self.ctx, "cert_programas", "codigo", "CERT", entidad="auditorias_cert")


# ═══════════════════════════════════════════════════════════════════════════════
# GRC
# ═══════════════════════════════════════════════════════════════════════════════
CONTROLES_GRC = {
    "ISO27001": [("A.5.15", "Control de acceso"), ("A.5.24", "Gestión de incidentes"), ("A.8.13", "Copias de seguridad"),
                 ("A.8.8", "Gestión de vulnerabilidades técnicas"), ("A.6.3", "Concienciación y formación"),
                 ("A.5.19", "Seguridad en la relación con proveedores"), ("A.8.16", "Monitorización")],
    "SOC2": [("CC6.1", "Acceso lógico"), ("CC7.2", "Monitorización de sistemas"), ("CC8.1", "Gestión de cambios"),
             ("A1.2", "Recuperación ante desastres")],
}
TIPOS_EVIDENCIA_GRC = {"policy": "Política", "report": "Informe", "audit_log": "Registro de auditoría",
                       "ticket": "Ticket de seguimiento"}


def _grc(db, ctx, r, b, d) -> None:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.grc_sod import sembrar_reglas_por_defecto
    org = ctx.org_id
    rng = ctx.rng
    with db.begin_nested():
        sembrar_reglas_por_defecto(db, org, commit=False)
    evidencias = []
    for marco, controles in CONTROLES_GRC.items():
        for cid, nombre in controles:
            for anio in range(max(ctx.inicio.year, ctx.hoy.year - 8), ctx.hoy.year + 1):
                for tipo, etiqueta in TIPOS_EVIDENCIA_GRC.items():
                    if rng.random() < 0.35:
                        continue
                    momento = ctx.instante(date(anio, 1, 1), min(date(anio, 12, 31), ctx.hoy))
                    titulo = f"{etiqueta} · {nombre} · {anio}"
                    evidencias.append({"framework": marco, "control_id": cid, "evidence_type": tipo, "title": titulo,
                                       "description": f"Evidencia anual del control {cid} ({nombre}).",
                                       "artifact_uri": f"https://intranet.example.com/grc/{marco.lower()}/{cid}/{anio}",
                                       "artifact_hash": hashlib.sha256(titulo.encode()).hexdigest(),
                                       "metadata_json": js({"anio": anio, "revisado": True}),
                                       "created_by": ctx.elegir(b.personas).id, "created_at": momento})
    r.insertar(M("compliance_evidence"), evidencias)
    reglas = db.execute(text("SELECT id, module_a, action_a, module_b, action_b FROM grc_sod_rules "
                             "WHERE organization_id=:o"), {"o": org}).all()
    violaciones = []
    if reglas:
        for _ in range(240):
            regla = ctx.elegir(reglas)
            p = ctx.elegir(b.personas)
            momento = ctx.instante(p.alta, p.baja or ctx.hoy)
            resuelta = momento.date() < ctx.hoy - timedelta(days=20) or rng.random() < 0.5
            violaciones.append({"rule_id": regla.id, "user_id": p.id, "role": p.rol,
                                "context_type": regla.module_a, "context_id": None, "detected_at": momento,
                                "resolved": resuelta,
                                "resolved_at": momento + timedelta(days=rng.randint(1, 15)) if resuelta else None,
                                "resolution_note": ctx.elegir((
                                    "Aprobación reasignada a otra persona del comité.",
                                    "Excepción aceptada por dirección con control compensatorio.",
                                    "Permiso retirado tras la revisión de accesos.")) if resuelta else None,
                                "resolved_by": d.admin if resuelta else None})
    r.insertar(M("grc_sod_violations"), violaciones)


# ═══════════════════════════════════════════════════════════════════════════════
# OKR y campañas 360
# ═══════════════════════════════════════════════════════════════════════════════
OKRS = [("Mejorar la satisfacción de los clientes",
         [("NPS medio de clientes", "number", 50, "puntos"), ("Encuestas de proyecto con 4 o más", "percentage", 85, "%")]),
        ("Crecer en ingresos recurrentes",
         [("Ingresos de mantenimiento", "currency", 1_200_000, "€"), ("Nuevos contratos de soporte", "number", 12, "")]),
        ("Entregar a tiempo",
         [("Hitos entregados en fecha", "percentage", 90, "%"), ("Desviación media de horas", "percentage", 10, "%")]),
        ("Servicio de soporte excelente",
         [("Tickets resueltos dentro de SLA", "percentage", 95, "%"), ("CSAT medio", "number", 4.5, "/5")]),
        ("Equipo comprometido y formado",
         [("Horas de formación por persona", "number", 40, "h"), ("Rotación voluntaria anual", "percentage", 8, "%")]),
        ("Seguridad y cumplimiento",
         [("Vulnerabilidades críticas corregidas en plazo", "percentage", 95, "%"),
          ("Auditorías sin no conformidades mayores", "boolean", 1, "")])]
PERIODOS = {"q1": (1, 3), "q2": (4, 6), "q3": (7, 9), "q4": (10, 12)}


def _okr(db, ctx, r, b, d) -> None:
    rng = ctx.rng
    objetivos, krs, checkins = [], [], []
    deps = [dep for dep in b.departamentos if dep]
    for anio in range(ctx.inicio.year + 1, ctx.hoy.year + 1):
        for periodo, (m1, m2) in PERIODOS.items():
            ini, fin = date(anio, m1, 1), (date(anio, m2 % 12 + 1, 1) if m2 < 12 else date(anio + 1, 1, 1)) - timedelta(days=1)
            if ini > ctx.hoy:
                continue
            for titulo, resultados in rng.sample(OKRS, 3):
                equipo = ctx.elegir(deps) if deps and rng.random() < 0.6 else None
                dueno = ctx.elegir(b.de_departamento(re.escape(equipo), ini) if equipo else []) \
                    or ctx.elegir(b.activas(ini) or b.personas)
                terminado = fin < ctx.hoy
                oid = _id()
                logro = rng.uniform(0.45, 1.1)
                objetivos.append({"id": oid, "title": titulo + (f" · {equipo}" if equipo else ""),
                                  "description": f"Objetivo de {periodo.upper()} {anio}.", "owner_id": dueno.id,
                                  "team_id": equipo, "period": periodo, "year": anio,
                                  "status": "completed" if terminado else "active",
                                  "progress": round(min(logro, 1.0) * 100 if terminado else rng.uniform(20, 70), 1),
                                  "is_active": True, "created_at": utc_dt(ini, 9), "updated_at": utc_dt(min(fin, ctx.hoy), 9)})
                for kr_t, tipo, objetivo, unidad in resultados:
                    kid = _id()
                    actual = objetivo * (min(logro, 1.2) if terminado else rng.uniform(0.2, 0.8))
                    if tipo == "boolean":
                        actual = 1.0 if logro > 0.8 else 0.0
                    krs.append({"id": kid, "objective_id": oid, "title": kr_t, "kr_type": tipo,
                                "target_value": float(objetivo), "current_value": round(actual, 2), "unit": unidad,
                                "owner_id": dueno.id, "due_date": fin,
                                "progress": round(min(actual / objetivo, 1.0) * 100, 1) if objetivo else 0,
                                "is_active": True, "created_at": utc_dt(ini, 9), "updated_at": utc_dt(min(fin, ctx.hoy), 9)})
                    pasos = 3 if terminado else 2
                    for k in range(1, pasos + 1):
                        dia = ini + timedelta(days=(fin - ini).days * k // 3)
                        if dia > ctx.hoy:
                            break
                        checkins.append({"kr_id": kid, "value": round(actual * k / pasos, 2),
                                         "note": ctx.elegir(("Avance según lo previsto.", "Retraso por la carga del "
                                                             "trimestre; plan de recuperación en marcha.",
                                                             "Objetivo casi alcanzado.", None)),
                                         "author_id": dueno.id, "created_at": utc_dt(dia, 10)})
    r.insertar(M("okr_objectives"), objetivos)
    r.insertar(M("okr_key_results"), krs)
    r.insertar(M("okr_checkins"), checkins)


def _campanas_360(db, ctx, r, b, d) -> None:
    if db.execute(text("SELECT count(*) FROM review_360_campaigns WHERE organization_id=:o"),
                  {"o": ctx.org_id}).scalar():
        return
    filas = []
    for cid, inicio, fin, estado in db.execute(text(
            "SELECT id, start_date, end_date, status FROM review_cycles WHERE organization_id=:o"),
            {"o": ctx.org_id}).all():
        inicio = inicio or ctx.inicio
        jefes = [p for p in b.activas(inicio) if p.rol in ("manager", "admin")] or b.activas(inicio)[:5]
        for p in ctx.elegir(jefes, k=min(6, len(jefes))):
            cerrada = str(getattr(estado, "value", estado)) == "closed"
            filas.append({"cycle_id": cid, "subject_id": p.id, "status": "closed" if cerrada else "active",
                          "anonymity_threshold": 3, "is_active": True, "created_by": d.admin,
                          "created_at": utc_dt(inicio, 9),
                          "closed_at": utc_dt(fin or inicio + timedelta(days=45), 18) if cerrada else None})
    r.insertar(M("review_360_campaigns"), filas)
