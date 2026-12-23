"""Historia · conocimiento (ORDEN 64): wikis, base de conocimiento, lecciones, cuaderno y gestor documental.

Diez años de conocimiento de la empresa demo, coherente con la plantilla, los clientes y los proyectos
ya sembrados (`_util_c.cargar_base`):

- **Wiki**: un espacio por área (procedimientos, políticas y guías con secciones de verdad e historial
  de cambios por año) y uno por proyecto (inicio, arquitectura, entornos, plan de pruebas, runbook,
  lecciones y actas de seguimiento mensuales). Bloques en el formato del editor (`[{type, content}]`),
  versiones con nota de cambio, plantillas propias y etiquetas de espacio aplicadas a las páginas.
- **Base de conocimiento** (`sd_kb_articles`, número `KB-NNNN`): artículos de soporte por producto y
  generación (los de productos retirados, archivados), procedimientos por cliente, versiones, traducciones
  en/zh de los públicos, correcciones, preguntas sin respuesta (huecos) y avisos de calidad.
- **Lecciones aprendidas**: lecciones de tickets, problemas, sprints e incidentes (además de las de
  proyecto de `p30`), con acciones y valoraciones de uso.
- **Cuaderno**: por persona activa, cuadernos, secciones y páginas (1:1, notas de proyecto, llamadas,
  formación…) en el JSON del editor con casillas, etiquetas, menciones y referencias; las casillas,
  etiquetas y enlaces se sacan del contenido con el propio servicio (`cuaderno.contenido`).
- **Gestor documental**: árbol por área, proyecto y cliente, niveles de clasificación propios, tipos,
  documentos con versiones y **ficheros reales pequeños** (PDF/DOCX/XLSX/PPTX generados en memoria y
  guardados con `s3_service.file_storage`), enlaces, favoritos, permisos por departamento y etiquetas.
- **Preguntas al asistente** (`conocimiento_preguntas`) con citas a lo sembrado y valoración.

Idempotencia: la da `sembrar_historia` (entrada SEED_HISTORIA del módulo). Sin `ctx.codigo` en los
números que la numeración común convierte a entero (KB-, LEC-).
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
import uuid
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import text

from app.db.seed_parts.historia._util_b import M, Recuento
from app.db.seed_parts.historia._util_c import (
    MIME, ajustar_numeracion, cargar_base, fichero, guardar_fichero, siguiente_numero,
)
import io
import time
import zipfile
from xml.sax.saxutils import escape

ORDEN = 64

#: Proyectos con espacio de wiki propio (los más recientes primero; el resto comparte el de su área).
MAX_ESPACIOS_DE_PROYECTO = 400
#: Actas mensuales como máximo por proyecto en su wiki.
MAX_ACTAS_WIKI = 8
#: Documentos con fichero real en el almacén (los más recientes; los demás, solo metadatos e historial).
MAX_FICHEROS = 500
#: Páginas de cuaderno por persona activa (aprox.).
PAGINAS_CUADERNO = (8, 16)


def _uid() -> str:
    return str(uuid.uuid4())


def _slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:180] or "pagina"


def _dt(d: date, hora: int = 9, minuto: int = 0) -> datetime:
    return datetime(d.year, d.month, d.day, hora % 24, minuto % 60, tzinfo=timezone.utc)


# ── DOCX y XLSX mínimos (OOXML válido, ~2 KB, sin plantillas): ~100 veces más rápidos que
#    python-docx/openpyxl, que cargan su plantilla en cada fichero. PDF y PPTX, con `_util_c.fichero`.
def _esc(texto) -> str:
    return escape(str(texto))


def _zip(partes: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, contenido in partes.items():
            z.writestr(nombre, contenido)
    return buf.getvalue()


_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/'
         'package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
         'relationships/officeDocument" Target="{t}"/></Relationships>')


def _docx(titulo: str, parrafos: list[str], tabla) -> bytes:
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    cuerpo = f'<w:p><w:pPr><w:jc w:val="left"/></w:pPr><w:r><w:rPr><w:b/><w:sz w:val="32"/></w:rPr><w:t>{_esc(titulo)}</w:t></w:r></w:p>'
    cuerpo += "".join(f'<w:p><w:r><w:t xml:space="preserve">{_esc(p)}</w:t></w:r></w:p>' for p in parrafos)
    if tabla:
        filas = "".join("<w:tr>" + "".join(f"<w:tc><w:p><w:r><w:t>{_esc(c)}</w:t></w:r></w:p></w:tc>" for c in f) + "</w:tr>"
                        for f in tabla)
        rejilla = "".join('<w:gridCol w:w="2400"/>' for _ in tabla[0])
        cuerpo += f"<w:tbl><w:tblGrid>{rejilla}</w:tblGrid>{filas}</w:tbl><w:p/>"
    return _zip({
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/'
                               'package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.'
                               'relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/'
                               'document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        "_rels/.rels": _RELS.format(t="word/document.xml"),
        "word/document.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {w}><w:body>{cuerpo}</w:body></w:document>',
    })


def _xlsx(titulo: str, parrafos: list[str], tabla) -> bytes:
    # import tardío: openpyxl.utils no se carga al arrancar
    from openpyxl.utils import get_column_letter
    filas = [[titulo]] + [list(f) for f in (tabla or [[p] for p in parrafos])]
    xml_filas = []
    for i, fila in enumerate(filas, start=1):
        celdas = []
        for j, v in enumerate(fila, start=1):
            ref = f"{get_column_letter(j)}{i}"
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                celdas.append(f'<c r="{ref}"><v>{v}</v></c>')
            else:
                celdas.append(f'<c r="{ref}" t="inlineStr"><is><t>{_esc(v)}</t></is></c>')
        xml_filas.append(f'<row r="{i}">{"".join(celdas)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    return _zip({
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/'
                               'package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.'
                               'relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/'
                               'workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                               '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.'
                               'spreadsheetml.worksheet+xml"/></Types>',
        "_rels/.rels": _RELS.format(t="xl/workbook.xml"),
        "xl/workbook.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook {ns} {rel}><sheets>'
                           '<sheet name="Datos" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.'
                                      'openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.'
                                      'openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
                                      '</Relationships>',
        "xl/worksheets/sheet1.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet {ns}><sheetData>'
                                    f'{"".join(xml_filas)}</sheetData></worksheet>',
    })


def _fichero(formato: str, titulo: str, parrafos: list[str], tabla=None) -> bytes:
    if formato == "docx":
        return _docx(titulo, parrafos, tabla)
    if formato == "xlsx":
        return _xlsx(titulo, parrafos, tabla)
    return fichero(formato, titulo, parrafos, tabla)


# ══════════════════════════════════════════════════════════════════════════════
# Textos: wiki de áreas
# ══════════════════════════════════════════════════════════════════════════════
#: (slug, nombre, patrón de departamento de los autores, descripción, páginas)
#: página = (título, [(apartado, texto | [lista])])
AREAS_WIKI = [
    ("infraestructura", "Sistemas e Infraestructura", r"Infraestructura|Ciberseguridad",
     "Procedimientos de operación, arquitectura de la plataforma y guías del equipo de sistemas.", [
         ("Alta de un servidor virtual", [
             ("Objetivo", "Dejar un servidor nuevo operativo, inventariado en la CMDB y monitorizado en menos de un día laborable."),
             ("Requisitos previos", ["Petición aprobada en el catálogo de servicios", "Centro de coste y responsable funcional",
                                     "Tamaño (vCPU, RAM, disco) validado por arquitectura"]),
             ("Procedimiento", ["Clonar la plantilla endurecida vigente del hipervisor", "Asignar IP desde el IPAM y registrar el DNS",
                                "Unir al dominio y aplicar la política de grupo del entorno",
                                "Instalar el agente de monitorización y el de copias", "Dar de alta el CI y sus relaciones en la CMDB"]),
             ("Verificación", "Comprobar que el CI aparece como operativo, que la primera copia termina bien y que llegan métricas al panel."),
         ]),
         ("Política de copias de seguridad", [
             ("Alcance", "Servidores de producción, bases de datos, buzones y repositorios de código."),
             ("Retención", ["Diarias: 30 días", "Semanales: 12 semanas", "Mensuales: 12 meses", "Anuales: 7 años (obligación legal)"]),
             ("Pruebas de restauración", "Cada trimestre se restaura al menos un servidor y una base de datos completos en el entorno aislado y se deja evidencia en el registro de pruebas."),
             ("Responsables", "El equipo de infraestructura opera las copias; seguridad revisa los informes mensuales."),
         ]),
         ("Plan de recuperación ante desastres", [
             ("Objetivos", "RTO de 4 horas y RPO de 1 hora para los servicios críticos; 24 horas para el resto."),
             ("Escenarios", ["Caída del centro de datos principal", "Ransomware en servidores de ficheros",
                             "Pérdida del proveedor de nube", "Corte prolongado de comunicaciones"]),
             ("Activación", "La declara el responsable de guardia junto con dirección de operaciones; se abre un incidente mayor y se convoca el comité de crisis."),
             ("Simulacros", "Un simulacro completo al año y dos parciales; las conclusiones se registran como lecciones aprendidas."),
         ]),
         ("Rotación de certificados TLS", [
             ("Por qué", "Un certificado caducado tumba integraciones y el portal de clientes sin previo aviso."),
             ("Inventario", "Todos los certificados están en la CMDB con su fecha de caducidad; el aviso salta 30 días antes."),
             ("Pasos", ["Generar la CSR con clave de 2048 bits o superior", "Solicitar la emisión a la autoridad interna o pública",
                        "Instalar en el balanceador y en los nodos", "Verificar la cadena completa con un escáner externo"]),
         ]),
         ("Parcheo mensual de servidores", [
             ("Calendario", "Segundo martes de cada mes: preproducción; jueves siguiente: producción en la ventana de mantenimiento."),
             ("Cambio estándar", "El parcheo se registra como cambio estándar con su modelo aprobado por el CAB."),
             ("Excepciones", "Los sistemas que no se pueden parchear quedan con control compensatorio y fecha de revisión."),
         ]),
         ("Acceso remoto por VPN", [
             ("Quién puede usarla", "Toda la plantilla con portátil corporativo y segundo factor activado."),
             ("Configuración", ["Instalar el cliente desde el portal de software", "Elegir el perfil «Corporativo»",
                                "Autenticar con usuario y MFA"]),
             ("Problemas frecuentes", "Si no conecta, revisar la hora del equipo y la caducidad de la contraseña antes de abrir un ticket."),
         ]),
         ("Monitorización y alertas", [
             ("Qué se vigila", ["Disponibilidad de servicios", "CPU, memoria y disco", "Latencia de las APIs", "Caducidad de certificados"]),
             ("Umbrales", "Aviso al 80 % y crítico al 95 % de uso sostenido durante 10 minutos."),
             ("Escalado", "Las alertas críticas abren un incidente P2 y avisan a la guardia; si afectan a varios clientes, se valora incidente mayor."),
         ]),
         ("Gestión de cuentas privilegiadas", [
             ("Principio", "Nadie trabaja a diario con cuenta de administrador: se eleva por tiempo limitado y queda registrado."),
             ("Elevación", "Se pide en la herramienta con motivo y ticket; caduca a las 8 horas como máximo."),
             ("Revisión", "Seguridad revisa cada trimestre las elevaciones y las cuentas de servicio."),
         ]),
         ("Inventario y CMDB", [
             ("Fuentes", "El descubrimiento automático actualiza servidores y software cada noche; el resto se mantiene a mano."),
             ("Calidad", "Cada responsable de servicio revisa sus CI una vez al trimestre."),
         ]),
     ]),
    ("desarrollo", "Desarrollo de Software", r"Backend|Frontend|Diseno|Calidad",
     "Guías de ingeniería, convenciones de código y flujo de entrega continua.", [
         ("Guía de estilo de código", [
             ("Principios", ["Legibilidad antes que ingenio", "Funciones cortas con un solo propósito",
                             "Nombres de dominio en castellano en la capa de negocio"]),
             ("Herramientas", "Linters y formateadores se ejecutan en el pipeline; un fallo bloquea la fusión."),
             ("Revisión", "Toda fusión necesita una aprobación de otra persona del equipo."),
         ]),
         ("Flujo de ramas y revisiones", [
             ("Ramas", "Rama principal siempre desplegable; ramas cortas por tarea con el código del ticket en el nombre."),
             ("Peticiones de fusión", "Descripción con el porqué, pruebas realizadas y capturas si hay cambios visuales."),
             ("Fusión", "Se fusiona con rebase cuando el pipeline está en verde y hay una aprobación."),
         ]),
         ("Despliegue continuo", [
             ("Entornos", ["Desarrollo: cada fusión", "Preproducción: cada día a las 13:00", "Producción: martes y jueves con cambio aprobado"]),
             ("Vuelta atrás", "Cada despliegue conserva la versión anterior; volver atrás es un solo paso del pipeline."),
             ("Comunicación", "El despliegue a producción se anuncia en el canal del proyecto y en la página de estado si hay corte."),
         ]),
         ("Convenciones de API REST", [
             ("Rutas", "Sustantivos en plural, versión en la ruta (/api/v1) y filtros por parámetros de consulta."),
             ("Errores", "Siempre el mismo formato con código, mensaje y detalle; nunca trazas al cliente."),
             ("Paginación", "Por cursor en listados grandes; límite máximo de 200 elementos."),
         ]),
         ("Migraciones de base de datos", [
             ("Reglas", ["Una sola cabeza de migraciones", "Toda migración con vuelta atrás probada",
                         "Nunca borrar columnas en el mismo despliegue que deja de usarlas"]),
             ("Datos", "Las migraciones de datos grandes van por lotes y fuera del horario de máxima carga."),
         ]),
         ("Estrategia de pruebas", [
             ("Pirámide", "Muchas pruebas unitarias, las justas de integración y pocas extremo a extremo sobre los flujos críticos."),
             ("Cobertura", "No es un objetivo en sí: se exige en la lógica de negocio y en los cálculos económicos."),
             ("Datos de prueba", "Siempre ficticios; nunca copias de producción con datos personales."),
         ]),
         ("Accesibilidad y diseño", [
             ("Norma", "Nivel AA de WCAG 2.1 en todas las pantallas nuevas."),
             ("Kit de componentes", "Se usan los componentes del kit; si falta algo, se añade al kit, no a la pantalla."),
         ]),
         ("Gestión de dependencias", [
             ("Actualización", "Revisión mensual de dependencias; las vulnerabilidades críticas se corrigen en la semana."),
             ("Licencias", "Solo licencias permisivas aprobadas por legal; el pipeline avisa de las demás."),
         ]),
     ]),
    ("service-desk", "Service Desk", r"Soporte|Service Desk",
     "Cómo trabajamos en soporte: prioridades, escalado, guardias y comunicación con el cliente.", [
         ("Matriz de prioridades", [
             ("Cálculo", "La prioridad sale del impacto (empresa, departamento, usuario) y la urgencia; el agente puede ajustarla con motivo."),
             ("Tiempos objetivo", ["P1: respuesta 30 min, resolución 4 h", "P2: respuesta 2 h, resolución 8 h",
                                   "P3: respuesta 8 h, resolución 3 días", "P4: respuesta 2 días, resolución 10 días"]),
             ("Pausas", "El reloj se para cuando esperamos al cliente o a un tercero, nunca por falta de recursos propios."),
         ]),
         ("Cómo escalar a segundo nivel", [
             ("Cuándo", "Si no hay solución documentada en la base de conocimiento o se necesita acceso que el primer nivel no tiene."),
             ("Cómo", ["Documentar lo probado en el ticket", "Reasignar al grupo de segundo nivel adecuado",
                       "Avisar al cliente del cambio y del siguiente paso"]),
         ]),
         ("Guardias fuera de horario", [
             ("Turnos", "Rotación semanal de lunes a lunes; el cuadrante está en la herramienta de guardias."),
             ("Activación", "Solo P1 y P2 de clientes con contrato 24x7 activan la guardia."),
             ("Compensación", "Se compensa según el convenio y las horas se imputan en la tarea de guardia."),
         ]),
         ("Gestión de incidentes mayores", [
             ("Declaración", "Cuando un servicio crítico cae para varios clientes o se prevé más de 2 horas de corte."),
             ("Roles", ["Responsable del incidente", "Responsable de comunicación", "Equipo técnico"]),
             ("Comunicación", "Actualización en la página de estado cada 30 minutos aunque no haya novedades."),
             ("Cierre", "Revisión posterior en 5 días laborables con causas y acciones."),
         ]),
         ("Encuestas de satisfacción", [
             ("Cuándo", "Al resolver cada ticket se envía una encuesta de 1 a 5 con comentario opcional."),
             ("Seguimiento", "Las valoraciones de 1 y 2 las revisa el coordinador en 48 horas y llama al cliente."),
         ]),
         ("Plantillas de respuesta", [
             ("Uso", "Las respuestas predefinidas ahorran tiempo, pero siempre se personalizan con el nombre y el contexto."),
             ("Mantenimiento", "El equipo revisa las plantillas cada trimestre y retira las que no se usan."),
         ]),
         ("Gestión de problemas", [
             ("Detección", "Tres incidentes parecidos en una semana abren un problema para buscar la causa raíz."),
             ("Errores conocidos", "Mientras no hay solución definitiva, se publica la solución temporal en la base de conocimiento."),
         ]),
     ]),
    ("datos-ia", "Datos e Inteligencia Artificial", r"IA|Data",
     "Gobierno del dato, ciclo de vida de los modelos y buenas prácticas de analítica.", [
         ("Gobierno del dato", [
             ("Propiedad", "Cada conjunto de datos tiene un responsable de negocio y uno técnico."),
             ("Calidad", "Indicadores de completitud, unicidad y frescura publicados en el panel de calidad."),
             ("Privacidad", "Datos personales seudonimizados en los entornos de análisis."),
         ]),
         ("Ciclo de vida de los modelos", [
             ("Fases", ["Exploración", "Entrenamiento con validación cruzada", "Revisión por pares",
                        "Despliegue en sombra", "Producción con vigilancia de deriva"]),
             ("Reentrenamiento", "Mensual o cuando la deriva supera el umbral acordado."),
             ("Documentación", "Ficha del modelo con datos de entrenamiento, métricas y limitaciones conocidas."),
         ]),
         ("Vigilancia de deriva", [
             ("Métricas", "PSI sobre las variables principales y error medio frente a la realidad."),
             ("Alertas", "Aviso con PSI > 0,1 y crítico con PSI > 0,25 o error un 20 % peor que el de validación."),
         ]),
         ("Uso responsable de la IA", [
             ("Proveedor", "Se elige el proveedor y el modelo del catálogo; nunca uno fijo en el código."),
             ("Datos", "No se envían datos clasificados por encima del tope de la IA externa."),
             ("Supervisión", "Las acciones con efecto requieren aprobación de una persona."),
         ]),
         ("Catálogo de métricas", [
             ("Definición", "Cada métrica tiene una definición única, su fórmula y su responsable."),
             ("Certificación", "Las métricas certificadas son las únicas que se usan en informes a dirección."),
         ]),
     ]),
    ("rrhh", "Personas (RRHH)", r"RRHH",
     "Todo lo que necesitas saber como persona de la empresa: acogida, vacaciones, formación y evaluación.", [
         ("Manual de acogida", [
             ("Primer día", ["Recogida del portátil y la tarjeta", "Reunión con tu responsable", "Formación de seguridad básica"]),
             ("Primera semana", "Presentación al equipo, acceso a los proyectos asignados y plan de formación inicial."),
             ("Contactos", "RRHH para dudas laborales, soporte para incidencias técnicas y tu responsable para lo demás."),
         ]),
         ("Política de vacaciones y permisos", [
             ("Días", "23 días laborables al año más los de libre disposición del convenio."),
             ("Solicitud", "Con al menos 15 días de antelación desde la herramienta; las aprueba tu responsable."),
             ("Coberturas", "En proyectos con cliente, coordinar la cobertura antes de pedir más de una semana."),
         ]),
         ("Teletrabajo", [
             ("Modalidad", "Hasta 3 días a la semana en remoto, acordados con el equipo."),
             ("Equipamiento", "Portátil, pantalla y silla ergonómica a cargo de la empresa."),
             ("Seguridad", "Siempre por VPN y nunca en redes públicas sin ella."),
         ]),
         ("Evaluación del desempeño", [
             ("Ciclo", "Anual, con revisión intermedia en junio."),
             ("Fuentes", "Autoevaluación, responsable y, en puestos de coordinación, evaluación 360."),
             ("Resultado", "Plan de desarrollo con objetivos medibles para el año siguiente."),
         ]),
         ("Plan de formación", [
             ("Presupuesto", "Cada persona dispone de un presupuesto anual de formación y 40 horas en jornada."),
             ("Certificaciones", "La empresa paga el examen de las certificaciones del plan de carrera."),
         ]),
         ("Registro de jornada", [
             ("Obligación", "Es obligatorio registrar la jornada cada día; se hace al imputar las horas."),
             ("Horas extra", "Solo con aprobación previa; se compensan con descanso o se pagan según convenio."),
         ]),
     ]),
    ("finanzas", "Finanzas y Administración", r"Finanzas|Gestion",
     "Procesos económicos: cierre mensual, facturación, gastos y presupuestos.", [
         ("Cierre mensual", [
             ("Calendario", ["Día 1-2: imputaciones cerradas", "Día 3: facturación de horas", "Día 5: provisiones y conciliación",
                             "Día 7: cuenta de resultados a dirección"]),
             ("Bloqueo", "Al cerrar el periodo no se puede imputar ni modificar; se reabre solo con aprobación de finanzas."),
         ]),
         ("Facturación a clientes", [
             ("Modelos", ["Precio cerrado por hitos", "Tiempo y materiales mensual", "Cuota de mantenimiento", "Bolsa de horas"]),
             ("Revisión", "El jefe de proyecto revisa el borrador de factura antes del día 3."),
             ("Cobro", "Seguimiento de impagados a los 15, 30 y 60 días."),
         ]),
         ("Política de gastos y viajes", [
             ("Límites", "Alojamiento hasta 120 € por noche en España y 160 € en el extranjero; dietas según convenio."),
             ("Justificantes", "Foto del ticket en la herramienta en un plazo de 30 días."),
             ("Aprobación", "Responsable directo y, por encima de 1.000 €, finanzas."),
         ]),
         ("Presupuesto anual", [
             ("Campaña", "Se abre en octubre; cada área presenta su propuesta antes del 15 de noviembre."),
             ("Seguimiento", "Desviaciones de más del 10 % requieren nota explicativa en el cierre."),
         ]),
     ]),
    ("comercial", "Comercial y Marketing", r"Ventas|Marketing",
     "Proceso de venta, propuestas y relación con clientes.", [
         ("Proceso de preventa", [
             ("Calificación", "Presupuesto, autoridad, necesidad y plazo antes de dedicar horas de preventa."),
             ("Propuesta", "Equipo de preventa con un jefe de proyecto y un arquitecto; revisión de riesgos antes de enviar."),
             ("Seguimiento", "Toda oportunidad con su actividad registrada y próxima acción con fecha."),
         ]),
         ("Plantilla de propuesta", [
             ("Estructura", ["Resumen ejecutivo", "Entendimiento de la necesidad", "Solución y alcance",
                             "Plan y equipo", "Condiciones económicas", "Anexos"]),
             ("Revisión", "Legal revisa las condiciones si se aparta del contrato marco."),
         ]),
         ("Gestión de cuentas clave", [
             ("Plan de cuenta", "Revisión trimestral con objetivos, riesgos y oportunidades de crecimiento."),
             ("Salud del cliente", "Se sigue el indicador de salud (satisfacción, entregas, presupuesto y actividad)."),
         ]),
     ]),
    ("calidad", "Calidad, Seguridad y Cumplimiento", r"Calidad|Legal|Ciberseguridad",
     "Sistema de gestión, auditorías, protección de datos y seguridad de la información.", [
         ("Sistema de gestión de la calidad (ISO 9001)", [
             ("Alcance", "Diseño, desarrollo, implantación y soporte de soluciones tecnológicas."),
             ("Procesos", ["Comercial", "Gestión de proyectos", "Soporte", "Compras", "Personas", "Mejora continua"]),
             ("Indicadores", "Satisfacción del cliente, entregas en plazo, cumplimiento de SLA y no conformidades cerradas."),
         ]),
         ("Protección de datos (RGPD)", [
             ("Principios", "Minimización, limitación de la finalidad y conservación solo el tiempo necesario."),
             ("Derechos", "Las solicitudes de acceso, rectificación o supresión se atienden en menos de un mes."),
             ("Brechas", "Cualquier sospecha se comunica de inmediato a seguridad; la notificación a la autoridad es en 72 horas."),
         ]),
         ("Seguridad de la información (ISO 27001)", [
             ("Riesgos", "Análisis anual de riesgos con plan de tratamiento aprobado por dirección."),
             ("Controles", "Declaración de aplicabilidad revisada cada año."),
             ("Formación", "Concienciación anual obligatoria y simulacros de phishing trimestrales."),
         ]),
         ("Auditorías internas", [
             ("Programa", "Programa anual que cubre todos los procesos al menos una vez cada tres años."),
             ("Hallazgos", "Cada no conformidad tiene análisis de causa y acción con responsable y fecha."),
         ]),
         ("Gestión documental y retención", [
             ("Clasificación", "Público, interno, confidencial y restringido, con los niveles propios de la empresa."),
             ("Retención", "Contratos 10 años desde su fin; nóminas 4 años; currículos 1 año."),
         ]),
     ]),
    ("pmo", "PMO y Metodología", r"PMO|Consultor|Direcci",
     "Metodología de proyectos, plantillas y gobierno de la cartera.", [
         ("Metodología de proyectos", [
             ("Fases", ["Inicio", "Planificación", "Ejecución y seguimiento", "Cierre"]),
             ("Entregables mínimos", ["Acta de constitución", "Plan de proyecto", "Informes de estado", "Acta de aceptación", "Informe de cierre"]),
             ("Ágil", "Los proyectos ágiles trabajan en sprints de dos semanas con revisión y retrospectiva."),
         ]),
         ("Gestión de riesgos", [
             ("Identificación", "En el arranque y en cada comité; cada riesgo con probabilidad, impacto y responsable."),
             ("Respuesta", "Evitar, mitigar, transferir o aceptar, con acción concreta y fecha."),
         ]),
         ("Control de cambios", [
             ("Solicitud", "Todo cambio de alcance se registra con impacto en plazo y coste."),
             ("Aprobación", "Lo aprueba el comité de seguimiento; si supera el 10 % del presupuesto, dirección."),
         ]),
         ("Informe de estado", [
             ("Frecuencia", "Quincenal en proyectos activos, mensual en los de mantenimiento."),
             ("Contenido", "Semáforo, avance frente a plan, hitos, riesgos, cambios y decisiones pendientes."),
         ]),
         ("Gobierno de la cartera", [
             ("Priorización", "Criterios ponderados: valor estratégico, retorno, riesgo y capacidad."),
             ("Puertas", "Cada proyecto pasa puertas de aprobación antes de planificar y antes de ejecutar."),
         ]),
     ]),
]

CAMBIOS_DEL_ANIO = [
    "Revisión anual del contenido y de los responsables.", "Actualización de los pasos tras el cambio de herramienta.",
    "Incorporadas las conclusiones de la auditoría interna.", "Aclarado el procedimiento de escalado.",
    "Añadidos los nuevos umbrales acordados con dirección.", "Eliminadas referencias a sistemas retirados.",
    "Incluidas las preguntas frecuentes del último trimestre.", "Ajustado al nuevo convenio y calendario laboral.",
]
NOTAS_DE_VERSION_WIKI = ["Página creada", "Corrección de erratas", "Actualización tras la reunión de seguimiento",
                         "Añadida la sección de verificación", "Revisión del responsable del área",
                         "Actualizados contactos y enlaces", "Aclarados los pasos 2 y 3", "Revisión anual"]

# ══════════════════════════════════════════════════════════════════════════════
# Textos: wiki de proyecto
# ══════════════════════════════════════════════════════════════════════════════
TECNOLOGIAS = ["Python y FastAPI", "Java y Spring Boot", ".NET 6", "Node.js", "React", "Angular", "PostgreSQL",
               "SQL Server", "Oracle", "Kubernetes", "Azure", "AWS", "SAP S/4HANA", "Power BI", "Kafka", "Redis"]
DECISIONES = [
    "Se descarta la réplica síncrona por la latencia entre sedes; se usa réplica asíncrona con RPO de 5 minutos.",
    "La autenticación se delega en el proveedor de identidad del cliente mediante OIDC.",
    "Los ficheros adjuntos se guardan en almacenamiento de objetos, no en la base de datos.",
    "La integración con el ERP será por colas para no depender de su disponibilidad.",
    "Se adopta arquitectura modular en lugar de microservicios por el tamaño del equipo.",
    "Los informes se generan de forma asíncrona y se avisa al usuario al terminar.",
    "Se mantiene la base de datos actual del cliente; solo se añaden vistas para la analítica.",
    "El front se construye con el kit de componentes corporativo del cliente.",
]
ASUNTOS_ACTA = [
    "Revisión del avance del sprint y de los hitos del mes", "Estado de las integraciones con los sistemas del cliente",
    "Validación de los requisitos pendientes", "Seguimiento de riesgos abiertos", "Planificación de la puesta en producción",
    "Resultados de las pruebas de aceptación", "Revisión de incidencias detectadas en preproducción",
    "Control de cambios solicitados por el cliente", "Facturación del periodo y horas consumidas",
]
ACUERDOS = [
    "El cliente enviará los datos de prueba antes del viernes.", "Se aplaza la integración con el ERP al siguiente sprint.",
    "Se aprueba el cambio de alcance con impacto de dos semanas.", "El equipo preparará una demo para el comité de dirección.",
    "Se refuerza el equipo con una persona de QA durante un mes.", "Se valida el diseño de las pantallas de informes.",
    "Se acuerda la ventana de puesta en producción para el fin de semana.", "El cliente nombra a un responsable funcional único.",
]


# ══════════════════════════════════════════════════════════════════════════════
# Textos: base de conocimiento
# ══════════════════════════════════════════════════════════════════════════════
#: familia → [(producto, desde, hasta | None)]
PRODUCTOS = {
    "puesto": [("Windows 7", 2016, 2020), ("Windows 10", 2016, None), ("Windows 11", 2022, None), ("macOS", 2018, None)],
    "ofimatica": [("Office 2013", 2016, 2018), ("Office 2016", 2016, 2021), ("Microsoft 365", 2019, None)],
    "vpn": [("Cisco AnyConnect", 2016, 2020), ("FortiClient", 2020, None)],
    "identidad": [("Active Directory", 2016, 2021), ("Entra ID", 2021, None)],
    "erp": [("SAP ECC", 2016, 2023), ("SAP S/4HANA", 2022, None)],
    "crm": [("Dynamics CRM 2016", 2016, 2020), ("Dynamics 365", 2020, None)],
    "colaboracion": [("Skype Empresarial", 2016, 2021), ("Microsoft Teams", 2019, None)],
    "ficheros": [("el servidor de ficheros (unidad H:)", 2016, 2021), ("OneDrive", 2019, None), ("SharePoint Online", 2020, None)],
    "movil": [("Android", 2016, None), ("iOS", 2016, None)],
    "impresion": [("las impresoras Ricoh", 2016, 2022), ("la impresión segura PaperCut", 2021, None)],
    "red": [("la Wi-Fi corporativa", 2016, None)],
    "plataforma": [("contecflow", 2016, None)],
    "desarrollo": [("Jenkins", 2016, 2021), ("GitLab CI", 2021, None), ("Docker Desktop", 2018, None), ("Kubernetes", 2020, None)],
    "telefonia": [("la centralita Alcatel", 2016, 2020), ("Teams Phone", 2020, None)],
}
#: familia → [(clave, título, síntoma, causa, [pasos])]; {p} = producto
TEMAS_KB = {
    "puesto": [
        ("espacio", "Cómo liberar espacio en disco en {p}", "El equipo avisa de que queda poco espacio y las aplicaciones van lentas.",
         "Archivos temporales, descargas antiguas y copias locales de la sincronización ocupan el disco.",
         ["Vaciar la papelera y la carpeta de descargas", "Ejecutar el liberador de espacio del sistema",
          "Dejar los archivos de OneDrive solo en la nube", "Si sigue por debajo del 10 %, abrir un ticket para revisar el equipo"]),
        ("lento", "El equipo va lento tras actualizar {p}", "Tras la actualización el arranque tarda varios minutos y el ventilador no para.",
         "La indexación y la optimización posteriores a la actualización se ejecutan en segundo plano durante horas.",
         ["Dejar el equipo encendido y conectado a la corriente una noche", "Reiniciar al día siguiente",
          "Comprobar en el administrador de tareas qué proceso consume CPU", "Si persiste, solicitar una revisión al segundo nivel"]),
        ("monitor", "Cómo conectar un segundo monitor en {p}", "La segunda pantalla no muestra imagen o duplica la principal.",
         "El modo de proyección está en «duplicar» o el adaptador no es compatible.",
         ["Conectar el cable con el equipo encendido", "Abrir la configuración de pantalla y elegir «extender»",
          "Ajustar la posición y la resolución", "Si no detecta la pantalla, probar otro cable o puerto"]),
        ("cifrado", "Cómo comprobar el cifrado del disco en {p}", "La herramienta de cumplimiento marca el equipo como no cifrado.",
         "El cifrado no terminó o se suspendió durante una actualización.",
         ["Abrir la configuración de seguridad del dispositivo", "Comprobar el estado del cifrado",
          "Reanudar el cifrado si está suspendido", "Guardar la clave de recuperación en el portal corporativo"]),
    ],
    "ofimatica": [
        ("outlook_sync", "Outlook no sincroniza el correo ({p})", "Los correos nuevos no llegan o la carpeta de enviados no se actualiza.",
         "El perfil de Outlook está dañado o el archivo de datos sin conexión supera el tamaño máximo.",
         ["Cerrar Outlook y comprobar la conexión", "Reparar la cuenta desde la configuración de cuentas",
          "Crear un perfil nuevo si la reparación no funciona", "Reducir el periodo de correo sin conexión a 12 meses"]),
        ("word_recuperar", "Cómo recuperar un documento de Word sin guardar ({p})", "Word se cerró inesperadamente y no aparece el documento.",
         "El autoguardado no estaba activado o el archivo estaba en una carpeta local.",
         ["Abrir Word y revisar el panel de recuperación de documentos", "Buscar en «Recuperar documentos no guardados»",
          "Activar el autoguardado guardando en OneDrive o SharePoint"]),
        ("excel_bloqueo", "Excel se bloquea al abrir libros grandes ({p})", "Excel deja de responder al abrir libros de más de 50 MB.",
         "Complementos antiguos y fórmulas volátiles recalculadas en cada cambio.",
         ["Abrir Excel en modo seguro", "Desactivar los complementos que no se usen", "Pasar el cálculo a manual mientras se edita",
          "Guardar el libro en formato binario si es muy grande"]),
        ("firma", "Cómo configurar la firma corporativa en Outlook ({p})", "La firma no aparece o sale sin el logotipo.",
         "La firma no se ha configurado en este equipo o la imagen está bloqueada.",
         ["Descargar la firma desde la intranet", "Pegarla en Archivo > Opciones > Correo > Firmas", "Asignarla a mensajes nuevos y respuestas"]),
        ("licencia", "Error de activación de la licencia de {p}", "Aparece el aviso «Producto sin licencia» en la barra superior.",
         "La licencia no está asignada al usuario o se superó el número de instalaciones.",
         ["Cerrar sesión en todas las aplicaciones de Office y volver a entrar", "Comprobar en el portal que la licencia está asignada",
          "Desactivar instalaciones antiguas", "Si no hay licencia asignada, pedirla en el catálogo de servicios"]),
    ],
    "vpn": [
        ("no_conecta", "La VPN no conecta desde casa ({p})", "El cliente de VPN se queda en «conectando» y acaba con error de tiempo.",
         "La red doméstica bloquea el puerto, la hora del equipo está desfasada o la contraseña ha caducado.",
         ["Comprobar que hay Internet sin la VPN", "Sincronizar la hora del equipo", "Probar desde la red del móvil",
          "Cambiar la contraseña si caducó y volver a intentarlo"]),
        ("instalar", "Cómo instalar y configurar {p}", "Necesitas trabajar en remoto y no tienes el cliente de VPN.",
         "El cliente no viene en la imagen estándar de todos los equipos.",
         ["Abrir el portal de software corporativo", "Instalar el cliente de VPN", "Elegir el perfil «Corporativo»",
          "Entrar con usuario y segundo factor"]),
        ("cortes", "La VPN se desconecta cada pocos minutos ({p})", "La conexión se cae y vuelve continuamente.",
         "Ahorro de energía del adaptador de red o Wi-Fi inestable.",
         ["Desactivar el ahorro de energía del adaptador", "Conectar por cable si es posible", "Actualizar el cliente a la última versión"]),
    ],
    "identidad": [
        ("contrasena", "Cómo restablecer tu contraseña ({p})", "No recuerdas la contraseña o ha caducado.",
         "La contraseña caduca cada 90 días o se ha olvidado.",
         ["Ir a la página de autoservicio de contraseñas", "Verificar tu identidad con el segundo factor",
          "Elegir una contraseña nueva que cumpla la política", "Actualizarla en el móvil y en la VPN"]),
        ("bloqueo", "Cuenta bloqueada por intentos fallidos ({p})", "Al entrar aparece «La cuenta está bloqueada».",
         "Un dispositivo con la contraseña antigua sigue intentando entrar.",
         ["Esperar 15 minutos al desbloqueo automático", "Quitar la contraseña antigua del móvil y del correo",
          "Si se repite, abrir un ticket para localizar el dispositivo"]),
        ("mfa", "Cómo configurar el segundo factor (MFA) ({p})", "Te pide configurar la verificación en dos pasos.",
         "La empresa exige segundo factor para todos los accesos.",
         ["Instalar la aplicación de autenticación en el móvil", "Escanear el código QR de la página de seguridad",
          "Confirmar con el código de 6 dígitos", "Guardar los códigos de recuperación en lugar seguro"]),
    ],
    "erp": [
        ("autorizacion", "Error de autorización al contabilizar en {p}", "Al contabilizar aparece un mensaje de falta de autorización.",
         "El rol asignado no incluye la sociedad o la clase de documento.",
         ["Anotar la transacción y el mensaje exacto", "Solicitar la ampliación del rol en el catálogo",
          "Esperar la aprobación del responsable del proceso"]),
        ("rol", "Cómo solicitar un rol nuevo en {p}", "Necesitas acceso a una transacción que no tienes.",
         "Los roles se asignan por puesto y requieren aprobación.",
         ["Abrir la petición «Acceso a ERP» del catálogo", "Indicar el rol y el motivo", "La aprueban tu responsable y el dueño del proceso"]),
        ("informe_vacio", "El informe de pedidos no muestra datos en {p}", "El informe sale vacío aunque hay pedidos en el periodo.",
         "Los filtros por defecto limitan a una organización de compras distinta.",
         ["Revisar la variante del informe", "Ampliar la organización de compras", "Guardar una variante propia con los filtros correctos"]),
    ],
    "crm": [
        ("importar", "Cómo importar contactos desde Excel en {p}", "Necesitas cargar muchos contactos de una vez.",
         "El alta manual es lenta y propensa a errores.",
         ["Descargar la plantilla de importación", "Rellenar una fila por contacto sin celdas combinadas",
          "Importar desde el asistente y revisar el informe de errores"]),
        ("duplicados", "Oportunidades duplicadas en {p}", "Aparecen dos oportunidades iguales para el mismo cliente.",
         "Se creó una desde el correo y otra a mano.",
         ["Usar la detección de duplicados", "Combinar los registros conservando la actividad", "Avisar al responsable de la cuenta"]),
    ],
    "colaboracion": [
        ("audio", "No se oye el audio en las reuniones de {p}", "Los demás no te oyen o tú no los oyes.",
         "El dispositivo de audio seleccionado no es el correcto.",
         ["Abrir la configuración de dispositivos de la reunión", "Elegir los auriculares correctos", "Hacer una llamada de prueba"]),
        ("pantalla", "Cómo compartir pantalla en {p}", "No encuentras cómo enseñar tu pantalla en una reunión.",
         "El botón de compartir está en la barra de la reunión.",
         ["Pulsar «Compartir»", "Elegir la ventana o la pantalla completa", "Detener el uso compartido al terminar"]),
        ("sala", "Cómo crear una reunión periódica en {p}", "Necesitas una reunión semanal con el mismo enlace.",
         "Las reuniones sueltas generan un enlace distinto cada vez.",
         ["Crear la reunión desde el calendario", "Marcar la periodicidad", "Invitar a los asistentes y al canal del proyecto"]),
    ],
    "ficheros": [
        ("recuperar", "Cómo recuperar un archivo borrado en {p}", "Has borrado un archivo por error.",
         "Los archivos borrados se conservan un tiempo antes de eliminarse definitivamente.",
         ["Abrir la papelera de reciclaje del sitio o de la unidad", "Seleccionar el archivo y restaurarlo",
          "Si han pasado más de 30 días, abrir un ticket para restaurarlo desde la copia"]),
        ("permisos", "Sin permisos para acceder a una carpeta de {p}", "Aparece «Acceso denegado» al abrir una carpeta compartida.",
         "No perteneces al grupo con permiso sobre la carpeta.",
         ["Pedir acceso desde el propio aviso", "El propietario de la carpeta aprueba la solicitud", "Volver a abrir la carpeta pasados unos minutos"]),
        ("conflictos", "Conflictos de sincronización en {p}", "Aparecen copias de archivos con el nombre del equipo.",
         "Dos personas editaron el mismo archivo sin conexión.",
         ["Abrir ambas copias y comparar", "Conservar la versión correcta", "Borrar la copia en conflicto"]),
    ],
    "movil": [
        ("correo", "Cómo configurar el correo corporativo en {p}", "Quieres recibir el correo del trabajo en el móvil.",
         "El correo solo se permite en la aplicación gestionada.",
         ["Instalar la aplicación de correo corporativa", "Entrar con tu usuario y segundo factor", "Aceptar las políticas de protección de datos"]),
        ("mdm", "Cómo inscribir el móvil en la gestión de dispositivos ({p})", "Las aplicaciones corporativas piden inscribir el dispositivo.",
         "La empresa exige gestionar los dispositivos que acceden a datos corporativos.",
         ["Instalar el portal de empresa", "Iniciar sesión y seguir el asistente", "Esperar a que el dispositivo aparezca como conforme"]),
    ],
    "impresion": [
        ("no_aparece", "La impresora no aparece en la lista ({p})", "No encuentras la impresora de tu planta.",
         "La cola de impresión no está instalada en el equipo.",
         ["Abrir el portal de impresión", "Instalar la cola de tu sede", "Imprimir una página de prueba"]),
        ("liberar", "Cómo liberar trabajos de impresión ({p})", "El documento no sale por la impresora.",
         "La impresión segura retiene el trabajo hasta que te identificas.",
         ["Acercar la tarjeta al lector de la impresora", "Elegir los trabajos y pulsar «Imprimir»", "Los trabajos no liberados se borran a las 24 horas"]),
    ],
    "red": [
        ("wifi", "No conecta a {p}", "El portátil ve la red pero no consigue conectarse.",
         "El certificado del equipo ha caducado o el perfil está dañado.",
         ["Olvidar la red y volver a conectar", "Reiniciar el equipo conectado por cable para renovar el certificado", "Si sigue fallando, abrir un ticket"]),
        ("invitados", "Cómo dar acceso a invitados en {p}", "Una visita necesita Internet.",
         "La red corporativa no admite equipos externos.",
         ["Pedir el código de invitado en recepción", "Conectar a la red de invitados", "El código caduca al final del día"]),
    ],
    "plataforma": [
        ("imputar", "Cómo imputar horas en {p}", "Necesitas registrar las horas trabajadas en tus proyectos.",
         "Las horas se imputan cada día a la tarea en la que se ha trabajado.",
         ["Abrir «Mis imputaciones»", "Elegir el día, el proyecto y la tarea", "Indicar las horas y una descripción breve",
          "Enviar la semana antes del lunes siguiente"]),
        ("vacaciones", "Cómo solicitar vacaciones en {p}", "Quieres pedir días de vacaciones.",
         "Las ausencias se piden y se aprueban en la herramienta.",
         ["Abrir «Ausencias» y pulsar «Nueva solicitud»", "Elegir el tipo y las fechas", "Tu responsable recibe la solicitud para aprobarla"]),
        ("gastos", "Cómo aprobar gastos pendientes en {p}", "Tienes gastos de tu equipo pendientes de aprobar.",
         "Los gastos esperan en tu bandeja de aprobaciones.",
         ["Abrir la bandeja de aprobaciones", "Revisar el justificante y la política", "Aprobar o rechazar con comentario"]),
        ("ticket_portal", "Cómo abrir un ticket desde el portal de clientes de {p}", "Un cliente necesita comunicar una incidencia.",
         "El portal de clientes es el canal preferente de soporte.",
         ["Entrar en el portal con su usuario", "Pulsar «Nueva solicitud» y elegir el servicio", "Describir el problema y adjuntar capturas",
          "Seguir el estado y responder desde el propio ticket"]),
        ("exportar", "Cómo exportar un informe a Excel en {p}", "Necesitas los datos de un informe en una hoja de cálculo.",
         "Todos los listados e informes admiten exportación.",
         ["Abrir el informe y aplicar los filtros", "Pulsar «Exportar» y elegir Excel", "Abrir el fichero descargado"]),
        ("proyecto_no_visible", "No veo un proyecto en mi lista de {p}", "Un proyecto en el que trabajas no aparece.",
         "No formas parte del equipo del proyecto o está cerrado.",
         ["Revisar el filtro de estado de la lista", "Pedir al jefe de proyecto que te añada al equipo", "Los proyectos cerrados se ven en el histórico"]),
    ],
    "desarrollo": [
        ("espacio_pipeline", "El pipeline falla por falta de espacio ({p})", "La ejecución termina con «No space left on device».",
         "Las imágenes y cachés antiguas llenan el disco del ejecutor.",
         ["Relanzar en otro ejecutor", "Limpiar imágenes y volúmenes sin uso", "Abrir ticket a plataforma si se repite"]),
        ("preproduccion", "Cómo desplegar en preproducción ({p})", "Necesitas probar una rama en preproducción.",
         "Preproducción se despliega desde la rama principal o con una etiqueta.",
         ["Fusionar en la rama principal o crear la etiqueta", "Lanzar el trabajo de despliegue", "Comprobar la versión en la página de salud"]),
        ("credenciales", "Credenciales caducadas del registro de imágenes ({p})", "El despliegue falla al descargar la imagen.",
         "El token del registro caducó.",
         ["Renovar el token en el gestor de secretos", "Actualizar la variable del proyecto", "Relanzar el despliegue"]),
    ],
    "telefonia": [
        ("desvio", "Cómo desviar llamadas a tu móvil ({p})", "Quieres recibir en el móvil las llamadas de tu extensión.",
         "El desvío se configura por persona.",
         ["Abrir la configuración de llamadas", "Activar el desvío al número móvil", "Hacer una llamada de prueba"]),
        ("buzon", "Cómo configurar el buzón de voz ({p})", "El buzón de voz no tiene saludo personal.",
         "El saludo se graba la primera vez.",
         ["Llamar al buzón desde tu extensión", "Seguir las instrucciones para grabar el saludo", "Activar el aviso por correo"]),
    ],
}
ERRORES_KB = {
    "puesto": [("0x80070005", "acceso denegado al instalar actualizaciones"), ("INACCESSIBLE_BOOT_DEVICE", "pantalla azul al arrancar")],
    "ofimatica": [("0x8004010F", "no se puede acceder al archivo de datos de Outlook"), ("AADSTS50076", "se requiere autenticación multifactor")],
    "vpn": [("412", "el servidor rechazó la conexión"), ("-14", "no se pudo validar el certificado del servidor")],
    "identidad": [("0xC000006A", "contraseña incorrecta en el inicio de sesión"), ("AADSTS50053", "cuenta bloqueada temporalmente")],
    "erp": [("M7 001", "material sin datos de compras"), ("F5 155", "período contable cerrado")],
    "crm": [("0x80040217", "registro no encontrado"), ("0x80048306", "limite de almacenamiento alcanzado")],
    "colaboracion": [("CAA20002", "no se puede iniciar sesión en el cliente de escritorio"), ("4c7", "la reunión no admite más participantes")],
    "ficheros": [("0x8007016A", "el proveedor de archivos en la nube no se está ejecutando"), ("0x80070570", "archivo dañado e ilegible")],
    "movil": [("NO_COMPLIANT", "el dispositivo no cumple la política"), ("CERT_EXPIRED", "el certificado del perfil caducó")],
    "impresion": [("SC-542", "atasco en la unidad de fusión"), ("ERR-QUOTA", "cuota de impresión agotada")],
    "red": [("802.1X-22", "autenticación de red rechazada"), ("DHCP-NOADDR", "sin dirección IP asignada")],
    "plataforma": [("periodo_cerrado", "el periodo está cerrado y no admite imputaciones"), ("sin_permiso", "no tienes permiso para esta acción")],
    "desarrollo": [("ImagePullBackOff", "no se puede descargar la imagen del contenedor"), ("exit code 137", "proceso terminado por falta de memoria")],
    "telefonia": [("SIP 486", "línea ocupada"), ("SIP 403", "llamada no autorizada en tu perfil")],
}
#: Traducciones en/zh de algunos temas públicos (título, resumen, pasos).
TRADUCCIONES_KB = {
    "contrasena": {"en": ("How to reset your password ({p})", "Reset an expired or forgotten password with self-service.",
                          ["Go to the password self-service page", "Verify your identity with the second factor",
                           "Choose a new password that meets the policy", "Update it on your phone and in the VPN"]),
                   "zh": ("如何重置密码（{p}）", "通过自助服务重置过期或忘记的密码。",
                          ["打开密码自助服务页面", "使用第二因素验证身份", "设置符合策略的新密码", "在手机和 VPN 中更新密码"])},
    "bloqueo": {"en": ("Account locked after failed attempts ({p})", "Why your account gets locked and how to fix it.",
                       ["Wait 15 minutes for the automatic unlock", "Remove the old password from your phone and mail", "If it happens again, open a ticket"]),
                "zh": ("多次失败后账户被锁定（{p}）", "账户被锁定的原因及解决方法。",
                       ["等待 15 分钟自动解锁", "从手机和邮件中删除旧密码", "如再次发生，请提交工单"])},
    "mfa": {"en": ("How to set up multi-factor authentication ({p})", "Set up the second factor required for every sign-in.",
                   ["Install the authenticator app on your phone", "Scan the QR code on the security page", "Confirm with the 6-digit code",
                    "Keep the recovery codes in a safe place"]),
            "zh": ("如何设置多重身份验证（{p}）", "设置每次登录所需的第二因素。",
                   ["在手机上安装身份验证应用", "扫描安全页面上的二维码", "输入 6 位验证码确认", "妥善保存恢复代码"])},
    "imputar": {"en": ("How to log your hours in {p}", "Log the hours worked on your projects every day.",
                       ["Open «My time entries»", "Choose the day, project and task", "Enter the hours and a short description", "Submit the week before the following Monday"]),
                "zh": ("如何在 {p} 中登记工时", "每天登记在项目上的工作时间。",
                       ["打开“我的工时”", "选择日期、项目和任务", "填写工时和简短说明", "在下周一前提交本周工时"])},
    "vacaciones": {"en": ("How to request holidays in {p}", "Request and track your leave in the tool.",
                          ["Open «Absences» and click «New request»", "Choose the type and the dates", "Your manager receives the request for approval"]),
                   "zh": ("如何在 {p} 中申请休假", "在系统中申请并跟踪休假。",
                          ["打开“缺勤”并点击“新申请”", "选择类型和日期", "您的上级会收到审批请求"])},
    "ticket_portal": {"en": ("How to open a ticket from the {p} client portal", "The client portal is the preferred support channel.",
                             ["Sign in to the portal", "Click «New request» and choose the service", "Describe the problem and attach screenshots",
                              "Follow the status and reply from the ticket"]),
                      "zh": ("如何通过 {p} 客户门户提交工单", "客户门户是首选的支持渠道。",
                             ["登录门户", "点击“新请求”并选择服务", "描述问题并附上截图", "在工单中跟踪状态并回复"])},
    "no_conecta": {"en": ("The VPN does not connect from home ({p})", "Checks to do before opening a ticket.",
                          ["Check that the Internet works without the VPN", "Sync the computer clock", "Try from your phone's hotspot",
                           "Change your password if it expired and try again"]),
                   "zh": ("在家无法连接 VPN（{p}）", "提交工单前请先检查以下事项。",
                          ["确认不使用 VPN 时可以上网", "同步电脑时间", "尝试使用手机热点", "如密码已过期请修改后重试"])},
    "recuperar": {"en": ("How to recover a deleted file in {p}", "Deleted files are kept for a while before being removed.",
                         ["Open the recycle bin of the site or drive", "Select the file and restore it", "After 30 days, open a ticket to restore it from backup"]),
                  "zh": ("如何在 {p} 中恢复已删除的文件", "已删除的文件在永久删除前会保留一段时间。",
                         ["打开站点或驱动器的回收站", "选择文件并还原", "超过 30 天请提交工单从备份恢复"])},
}
CATEGORIA_POR_FAMILIA = {"identidad": "Accesos", "puesto": "Infraestructura", "red": "Infraestructura",
                         "desarrollo": "Infraestructura", "plataforma": "Solicitudes", "vpn": "Accesos"}
NOTAS_DE_VERSION_KB = ["Primera versión", "Revisión técnica", "Actualizados los pasos tras el cambio de versión",
                       "Añadida la causa más frecuente", "Aclaración del síntoma con capturas",
                       "Revisión anual del contenido", "Ajuste de redacción tras comentarios del portal"]
#: Artículos por cliente: (título, resumen, apartados)
KB_DE_CLIENTE = [
    ("Conexión a los entornos de {c}", "Cómo acceder a los entornos de desarrollo, preproducción y producción del cliente.",
     [("Accesos", "Se entra por la VPN del cliente con usuario nominal; la cuenta la gestiona su equipo de sistemas."),
      ("Entornos", ["Desarrollo: acceso libre del equipo", "Preproducción: acceso con aviso al responsable del cliente",
                    "Producción: solo con cambio aprobado y ventana acordada"]),
      ("Contacto", "Para altas y bajas de accesos, escribir al responsable técnico del cliente indicando el proyecto.")]),
    ("Procedimiento de soporte de {c}", "Niveles, horario y escalado acordados en el contrato de soporte.",
     [("Horario", "Laborables de 8:00 a 18:00; P1 con guardia 24x7 si el contrato lo incluye."),
      ("Escalado", ["Primer nivel: service desk", "Segundo nivel: equipo del proyecto", "Tercer nivel: arquitectura y proveedor"]),
      ("Comunicación", "Toda incidencia se registra en el portal; las llamadas se confirman por escrito en el ticket.")]),
    ("Ventanas de mantenimiento de {c}", "Cuándo se pueden hacer cambios en los sistemas del cliente.",
     [("Ventana ordinaria", "Martes y jueves de 20:00 a 23:00, con aviso de 48 horas."),
      ("Congelación", "Sin cambios en cierres de mes ni en campañas comerciales del cliente."),
      ("Emergencias", "Cambio de emergencia con aprobación telefónica del responsable del cliente.")]),
    ("Preguntas frecuentes del servicio para {c}", "Respuestas a las dudas más habituales del equipo del cliente.",
     [("Altas de usuarios", "Se piden desde el portal con la plantilla de alta; plazo de 2 días laborables."),
      ("Informes", "El informe mensual de servicio se publica en el portal los primeros 5 días del mes."),
      ("Facturación", "Las horas fuera de contrato se presupuestan y aprueban antes de hacerse.")]),
]

# ══════════════════════════════════════════════════════════════════════════════
# Textos: lecciones, cuaderno, documentos y preguntas
# ══════════════════════════════════════════════════════════════════════════════
LECCIONES_EXTRA = [
    ("ticket", "operacion", "evitar", "Cambiar contraseñas de servicio sin inventario de dónde se usan",
     "Tras rotar la contraseña de una cuenta de servicio dejaron de funcionar tres integraciones nocturnas.",
     "No había inventario de los sistemas que usaban la cuenta.", "Inventariar cuentas de servicio y rotarlas con el gestor de secretos."),
    ("problem", "tecnica", "evitar", "Discos de registro sin rotación en servidores de aplicación",
     "Un servidor se quedó sin disco por los ficheros de registro y cayó el portal de clientes.",
     "La rotación de registros no estaba en la plantilla del servidor.", "Incluir la rotación en la plantilla endurecida y vigilar el disco al 80 %."),
    ("major_incident", "comunicacion", "repetir", "Página de estado actualizada cada 30 minutos durante la caída",
     "Durante el corte del ERP los clientes valoraron la información constante.",
     "El responsable de comunicación tenía plantillas preparadas.", "Mantener las plantillas de comunicación y el rol desde el primer minuto."),
    ("sprint", "estimacion", "evitar", "Comprometer historias sin criterios de aceptación",
     "La mitad del sprint se fue en aclarar qué se esperaba de dos historias.",
     "Se aceptaron historias sin refinar por presión de plazo.", "No entra en el sprint ninguna historia sin criterios de aceptación."),
    ("security_incident", "seguridad", "evitar", "Credenciales en repositorios de código",
     "Se publicó por error una clave de acceso en un repositorio interno.",
     "No había escaneo de secretos en el pipeline.", "Escaneo de secretos obligatorio y rotación inmediata de lo expuesto."),
    ("pir", "operacion", "repetir", "Ensayar la vuelta atrás antes de cada migración",
     "La migración falló a mitad, pero la vuelta atrás ensayada devolvió el servicio en 20 minutos.",
     "El plan de vuelta atrás estaba probado en preproducción.", "Ensayar siempre la vuelta atrás y cronometrarla."),
    ("ticket", "cliente", "repetir", "Llamar al cliente en las valoraciones bajas",
     "Las llamadas tras valoraciones de 1 y 2 recuperaron la confianza de varios clientes.",
     "El coordinador revisaba las valoraciones cada día.", "Mantener la revisión diaria y la llamada en 48 horas."),
    ("problem", "proveedor", "evitar", "Depender de un único proveedor de comunicaciones",
     "Un corte del proveedor dejó una sede sin servicio durante una jornada.",
     "No había línea de respaldo.", "Contratar línea de respaldo con otro operador en las sedes críticas."),
    ("manual", "equipo", "repetir", "Documentar el conocimiento antes de una baja prolongada",
     "El relevo funcionó porque la persona dejó documentado su trabajo en la wiki.",
     "Se planificó una semana de traspaso.", "Plan de traspaso documentado para toda ausencia de más de dos semanas."),
    ("sprint", "calidad", "repetir", "Pruebas automáticas de regresión antes de cada entrega",
     "Las entregas con regresión automatizada no tuvieron incidencias en producción.",
     "Se invirtió un sprint en automatizar.", "Reservar capacidad en cada sprint para mantener las pruebas."),
]
ACCIONES_LECCION = [
    "Actualizar la plantilla del proyecto con la recomendación", "Formar al equipo en la práctica recomendada",
    "Añadir la comprobación a la lista de verificación de arranque", "Revisar el procedimiento en la wiki del área",
    "Automatizar el control en el pipeline", "Incluir el punto en el comité de seguimiento",
    "Comunicar la lección al resto de jefes de proyecto", "Medir el efecto en el próximo trimestre",
]
NOTAS_USO_LECCION = ["Aplicada en el arranque del proyecto", "Muy útil para la planificación", "No aplica a este tipo de proyecto",
                     "La tuvimos en cuenta en la oferta", "Evitó repetir el problema", None, None]

CURSOS = ["Scrum Master", "AWS Solutions Architect", "ITIL 4 Foundation", "Kubernetes para desarrolladores",
          "Power BI avanzado", "Negociación con clientes", "Ciberseguridad para todos", "PMP", "Liderazgo de equipos",
          "Python para análisis de datos", "Azure Fundamentals", "Inglés técnico"]
IDEAS = ["Automatizar el informe mensual de horas del cliente", "Plantilla común para las actas de seguimiento",
         "Panel con el estado de los certificados por cliente", "Reunión quincenal de lecciones aprendidas",
         "Bot que avise de las imputaciones pendientes el viernes", "Catálogo de componentes reutilizables entre proyectos",
         "Revisar la estimación con datos de proyectos parecidos", "Guía de arranque rápido para nuevos del equipo"]
PENDIENTES = ["Revisar la propuesta antes de enviarla", "Preparar la demo del jueves", "Cerrar las imputaciones de la semana",
              "Responder al correo del cliente sobre el cambio", "Actualizar el plan del proyecto", "Pedir acceso al entorno de preproducción",
              "Enviar el acta de la reunión", "Revisar los gastos del viaje", "Validar los casos de prueba", "Preparar el comité de seguimiento",
              "Llamar al proveedor por la renovación", "Revisar las incidencias abiertas del cliente"]

PREGUNTAS = [
    ("¿Cuántos días de vacaciones tengo al año?", "wiki", "Política de vacaciones y permisos",
     "Tienes 23 días laborables al año más los de libre disposición del convenio; se piden con 15 días de antelación."),
    ("¿Cómo se pide el teletrabajo?", "wiki", "Teletrabajo", "Hasta 3 días por semana en remoto, acordados con tu equipo; siempre por VPN."),
    ("¿Cuánto tiempo se guardan las copias de seguridad?", "wiki", "Política de copias de seguridad",
     "Diarias 30 días, semanales 12 semanas, mensuales 12 meses y anuales 7 años."),
    ("¿Qué tiempo de respuesta tiene un P1?", "wiki", "Matriz de prioridades", "Respuesta en 30 minutos y resolución en 4 horas."),
    ("¿Cómo restablezco mi contraseña?", "kb", "Cómo restablecer tu contraseña",
     "Desde la página de autoservicio, verificando tu identidad con el segundo factor."),
    ("¿Cuál es el límite de alojamiento en viajes?", "wiki", "Política de gastos y viajes", "120 € por noche en España y 160 € en el extranjero."),
    ("¿Cuándo se cierra el mes?", "wiki", "Cierre mensual", "Las imputaciones se cierran los días 1-2 y la cuenta de resultados sale el día 7."),
    ("¿Qué hago si la VPN no conecta?", "kb", "La VPN no conecta desde casa",
     "Comprueba Internet sin VPN, sincroniza la hora y cambia la contraseña si caducó."),
    ("¿Quién aprueba un cambio de alcance?", "wiki", "Control de cambios",
     "El comité de seguimiento; si supera el 10 % del presupuesto, dirección."),
    ("¿Cuánto se tarda en atender una solicitud RGPD?", "wiki", "Protección de datos (RGPD)", "Menos de un mes desde que se recibe."),
    ("¿Cuál es el RTO de los servicios críticos?", "wiki", "Plan de recuperación ante desastres", "4 horas, con RPO de 1 hora."),
    ("¿Qué entregables mínimos tiene un proyecto?", "wiki", "Metodología de proyectos",
     "Acta de constitución, plan, informes de estado, acta de aceptación e informe de cierre."),
    ("¿Cuál fue el margen del proyecto de migración del ERP del año pasado?", None, None, None),
    ("¿Hay plantilla para la oferta técnica?", "wiki", "Plantilla de propuesta",
     "Sí: resumen ejecutivo, necesidad, solución, plan y equipo, condiciones y anexos."),
    ("¿Qué salario tiene el equipo de soporte?", None, None, None),
]


#: Colores de las etiquetas de los espacios de wiki.
COLORES_WIKI = ("blue", "green", "amber", "purple", "red", "teal")
#: Departamentos que escriben y revisan la base de conocimiento.
SOPORTE_KB = r"Soporte|Infraestructura|Ciberseguridad|Backend"


def _md_kb(titulo, sintoma, causa, pasos, extra=None) -> str:
    """Cuerpo markdown de un artículo: síntoma, causa, solución y, si se da, más información."""
    partes = [f"## Síntoma\n\n{sintoma}", f"## Causa\n\n{causa}",
              "## Solución\n\n" + "\n".join(f"{i}. {p}" for i, p in enumerate(pasos, 1))]
    if extra:
        partes.append(f"## Más información\n\n{extra}")
    return f"# {titulo}\n\n" + "\n\n".join(partes) + "\n"


# Nodos del editor del cuaderno (párrafo, título, etiqueta, referencia y mención).
def _np(*nodos) -> dict:
    return {"type": "paragraph", "content": [n if isinstance(n, dict) else {"type": "text", "text": n} for n in nodos]}


def _nh(t: str) -> dict:
    return {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": t}]}


def _ntag(clave: str) -> dict:
    return {"type": "noteTag", "attrs": {"key": clave}}


def _nref(tipo_obj: str, oid: str, etiqueta: str) -> dict:
    return {"type": "objectRef", "attrs": {"type": tipo_obj, "id": oid, "label": etiqueta}}


def _nmencion(por_id: dict, pid):
    per = por_id.get(pid)
    return {"type": "mention", "attrs": {"id": pid, "label": per.nombre if per else "Responsable"}} if per else "el equipo"


class _Gen:
    """Generador del módulo: comparte azar, base y recuento."""

    def __init__(self, db, ctx):
        self.db, self.ctx, self.rng = db, ctx, ctx.rng
        self.r = Recuento(db, ctx)
        self.base = cargar_base(db, ctx)
        self.admin = next((p.id for p in self.base.personas if p.rol == "admin"), None) or \
            (self.base.personas[0].id if self.base.personas else None)
        self.wiki_por_titulo: dict[str, str] = {}
        self.kb_por_titulo: dict[str, tuple[str, str]] = {}
        self.docs_creados: list[dict] = []

    # ── utilidades ────────────────────────────────────────────────────────────
    def ins(self, tabla: str, filas: list[dict]) -> list:
        """Inserta recortando los textos al largo de cada columna."""
        if not filas:
            return []
        t = getattr(M(tabla), "__table__", M(tabla))
        largos = {c.name: getattr(c.type, "length", None) for c in t.c}
        for f in filas:
            for k, v in f.items():
                n = largos.get(k)
                if n and isinstance(v, str) and len(v) > n:
                    f[k] = v[:n]
        return self.r.insertar(M(tabla), filas)

    def persona(self, d: date, patron: str | None = None):
        cand = self.base.de_departamento(patron, d) if patron else []
        cand = cand or self.base.activas(d) or self.base.personas
        return self.rng.choice(cand) if cand else None

    def pid(self, d: date, patron: str | None = None):
        p = self.persona(d, patron)
        return p.id if p else self.admin

    def entre(self, desde: date, hasta: date) -> date:
        desde = max(desde, self.ctx.inicio)
        hasta = min(hasta, self.ctx.hoy)
        if hasta < desde:
            hasta = desde
        return self.ctx.fecha(desde, hasta)

    @staticmethod
    def bloques(titulo_h1: str | None, secciones: list[tuple[str, object]]) -> list[dict]:
        salida = []
        if titulo_h1:
            salida.append({"id": _uid()[:8], "type": "heading1", "content": titulo_h1})
        for nombre, cuerpo in secciones:
            salida.append({"id": _uid()[:8], "type": "heading2", "content": nombre})
            if isinstance(cuerpo, (list, tuple)):
                salida += [{"id": _uid()[:8], "type": "bullet", "content": str(x)} for x in cuerpo]
            else:
                salida.append({"id": _uid()[:8], "type": "paragraph", "content": str(cuerpo)})
        return salida

    @staticmethod
    def texto_de_bloques(bloques: list[dict]) -> str:
        return " ".join(str(b.get("content")) for b in bloques if b.get("content"))

    # ══════════════════════════════════════════════════════════════════════════
    # Wiki
    # ══════════════════════════════════════════════════════════════════════════
    def plantillas_wiki(self) -> None:
        filas = []
        for nombre, desc, icono, secciones in [
            ("Procedimiento operativo", "Objetivo, requisitos, pasos y verificación", "list-checks",
             [("Objetivo", ""), ("Requisitos previos", []), ("Procedimiento", []), ("Verificación", "")]),
            ("Acta de reunión", "Asistentes, orden del día, acuerdos y acciones", "users",
             [("Asistentes", []), ("Orden del día", []), ("Acuerdos", []), ("Acciones", [])]),
            ("Decisión de arquitectura", "Contexto, decisión, alternativas y consecuencias", "git-branch",
             [("Contexto", ""), ("Decisión", ""), ("Alternativas descartadas", []), ("Consecuencias", "")]),
            ("Runbook de servicio", "Arranque, parada, comprobaciones y contactos", "server",
             [("Descripción del servicio", ""), ("Arranque y parada", []), ("Comprobaciones de salud", []), ("Contactos y escalado", "")]),
            ("Revisión posterior a incidente", "Resumen, línea temporal, causas y acciones", "alert-triangle",
             [("Resumen", ""), ("Línea temporal", []), ("Causa raíz", ""), ("Acciones correctivas", [])]),
            ("Guía de usuario", "Para qué sirve, cómo se usa y preguntas frecuentes", "book-open",
             [("Para qué sirve", ""), ("Cómo se usa", []), ("Preguntas frecuentes", [])]),
            ("Plan de pruebas", "Alcance, casos, entornos y criterios de salida", "check-square",
             [("Alcance", ""), ("Casos de prueba", []), ("Entornos", ""), ("Criterios de salida", [])]),
            ("Ficha de cliente", "Contactos, servicios contratados, SLA y particularidades", "building",
             [("Contactos", []), ("Servicios contratados", []), ("Acuerdos de nivel de servicio", ""), ("Particularidades", "")]),
            ("Onboarding del equipo", "Accesos, herramientas y primeras tareas", "user-plus",
             [("Accesos", []), ("Herramientas", []), ("Primeras tareas", [])]),
            ("Notas de versión", "Novedades, correcciones y avisos", "tag",
             [("Novedades", []), ("Correcciones", []), ("Avisos al actualizar", "")]),
        ]:
            filas.append(dict(id=_uid(), name=nombre, description=desc, icon=icono, is_system=False,
                              content=json.dumps(self.bloques(None, secciones), ensure_ascii=False),
                              created_by=self.admin, created_at=_dt(self.entre(self.ctx.inicio, self.ctx.inicio + timedelta(days=400)))))
        self.ins("wiki_templates", filas)

    def _pagina(self, paginas, versiones, enlaces, etiquetas_espacio, espacio_id, titulo, bloques, creada: date,
                autor: str, padre=None, orden=0, visibilidad="team", versiones_extra=None):
        pid = _uid()
        contenido = json.dumps(bloques, ensure_ascii=False)
        texto = self.texto_de_bloques(bloques)
        n_vers = versiones_extra if versiones_extra is not None else self.rng.choice((1, 1, 2, 2, 3, 4))
        fechas = sorted(self.entre(creada, creada + timedelta(days=900)) for _ in range(n_vers - 1))
        fechas = [creada] + fechas
        for i, f in enumerate(fechas, start=1):
            if i < len(fechas):    # versiones anteriores: menos contenido
                parcial = bloques[:max(2, int(len(bloques) * (0.5 + 0.5 * i / len(fechas))))]
                c, t = json.dumps(parcial, ensure_ascii=False), self.texto_de_bloques(parcial)
            else:
                c, t = contenido, texto
            versiones.append(dict(id=_uid(), page_id=pid, version_num=i, title=titulo, content=c, content_text=t,
                                  change_note=NOTAS_DE_VERSION_WIKI[0] if i == 1 else self.rng.choice(NOTAS_DE_VERSION_WIKI[1:]),
                                  created_by=autor if i == 1 else self.pid(f), created_at=_dt(f, self.rng.randint(8, 18))))
        paginas.append(dict(id=pid, space_id=espacio_id, parent_id=padre, title=titulo, slug=_slug(titulo), is_active=True,
                            content=contenido, content_text=texto, visibility=visibilidad, is_published=True,
                            sort_order=orden, created_by=autor, updated_by=versiones[-1]["created_by"],
                            created_at=_dt(creada, 10), updated_at=_dt(fechas[-1], 12)))
        if etiquetas_espacio:
            for et in self.rng.sample(etiquetas_espacio, k=min(len(etiquetas_espacio), self.rng.choice((0, 1, 1, 2)))):
                enlaces.append(dict(id=_uid(), etiqueta_id=et, objeto_tipo="wiki_page", wiki_page_id=pid,
                                    created_by=autor, created_at=_dt(creada, 11)))
        return pid

    def wikis(self) -> None:
        w = SimpleNamespace(espacios=[], paginas=[], versiones=[], etiquetas=[], enlaces=[])
        for area in AREAS_WIKI:
            self._espacio_de_area(w, *area)
        for p in sorted(self.base.proyectos, key=lambda p: p.inicio, reverse=True)[:MAX_ESPACIOS_DE_PROYECTO]:
            self._espacio_de_proyecto(w, p)
        self.ins("wiki_spaces", w.espacios)
        self.ins("etiquetas", w.etiquetas)
        # Primero las páginas raíz y luego las hijas (clave ajena al padre).
        self.ins("wiki_pages", [p for p in w.paginas if not p["parent_id"]])
        self.ins("wiki_pages", [p for p in w.paginas if p["parent_id"]])
        self.ins("wiki_versions", w.versiones)
        self.ins("etiquetas_enlaces", w.enlaces)

    def _pagina_w(self, w, ets, espacio_id, titulo, bloques, creada: date, autor: str, **extra):
        return self._pagina(w.paginas, w.versiones, w.enlaces, ets, espacio_id, titulo, bloques, creada, autor, **extra)

    def _etiquetas_de_espacio(self, w, eid: str, nombres: tuple[str, ...], autor: str, creado: date) -> list[str]:
        ets = []
        for et_nombre in nombres:
            ets.append(_uid())
            w.etiquetas.append(dict(id=ets[-1], ambito="espacio", contexto="wiki", space_id=eid, nombre=et_nombre,
                                    color=self.rng.choice(COLORES_WIKI), is_active=True, created_by=autor,
                                    created_at=_dt(creado)))
        return ets

    def _espacio_de_area(self, w, slug, nombre, patron, desc, temas) -> None:
        """Espacio de un área: sus páginas con su resumen rápido y el historial de cambios por año."""
        ctx = self.ctx
        eid = _uid()
        creado = self.entre(ctx.inicio, ctx.inicio + timedelta(days=120))
        responsable = self.pid(creado, patron)
        w.espacios.append(dict(id=eid, project_id=None, name=nombre, slug=slug, is_active=True, description=desc,
                               is_public=False, created_by=responsable, created_at=_dt(creado)))
        ets = self._etiquetas_de_espacio(w, eid, ("Procedimiento", "Política", "Guía", "Obsoleto", "Revisado"),
                                         responsable, creado)
        for orden, (titulo, secciones) in enumerate(temas):
            creada = self.entre(creado, creado + timedelta(days=700))
            autor = self.pid(creada, patron)
            padre = self._pagina_w(w, ets, eid, titulo, self.bloques(titulo, secciones), creada, autor, orden=orden,
                                   versiones_extra=self.rng.randint(2, 6))
            self.wiki_por_titulo[titulo] = padre
            # Preguntas frecuentes de cada página
            faq = [(s[0], s[1] if isinstance(s[1], str) else "; ".join(s[1])) for s in secciones[:3]]
            self._pagina_w(w, ets, eid, f"Resumen rápido · {titulo}", self.bloques(None, faq),
                           self.entre(creada, creada + timedelta(days=300)), autor, padre=padre, orden=0)
        # Historial de cambios del área por año
        raiz = self._pagina_w(w, [], eid, f"Historial de cambios · {nombre}",
                              self.bloques(nombre, [("Para qué sirve", "Registro anual de los cambios de este espacio.")]),
                              creado, responsable, orden=99, versiones_extra=1)
        for anio in range(ctx.inicio.year, ctx.hoy.year + 1):
            d = self.entre(date(anio, 12, 1), date(anio, 12, 28))
            cambios = self.rng.sample(CAMBIOS_DEL_ANIO, k=3)
            self._pagina_w(w, [], eid, f"Cambios de {anio}",
                           self.bloques(None, [("Resumen", f"Cambios aprobados en {anio} en el espacio {nombre}."),
                                               ("Cambios", cambios)]), d, self.pid(d, patron), padre=raiz,
                           orden=anio, versiones_extra=1)

    def _espacio_de_proyecto(self, w, p) -> None:
        """Espacio de un proyecto: páginas de inicio a cierre y actas mensuales."""
        eid = _uid()
        creado = p.inicio
        pm = p.pm_id or self.pid(creado)
        w.espacios.append(dict(id=eid, project_id=p.id, name=f"{p.code} · {p.name}", slug=_slug(f"proy-{p.code}"),
                               is_active=True, description=f"Documentación del proyecto {p.name} para {p.client_name or 'uso interno'}.",
                               is_public=False, created_by=pm, created_at=_dt(creado)))
        ets = self._etiquetas_de_espacio(w, eid, ("Decisión", "Pendiente de validar", "Cliente"), pm, creado)
        dur = (p.fin - p.inicio).days
        for orden, (titulo, secciones) in enumerate(self._paginas_de_proyecto(p, dur)):
            d = self.entre(creado, creado + timedelta(days=max(30, dur // 2)))
            self._pagina_w(w, ets, eid, titulo, self.bloques(titulo, secciones), d,
                           pm if orden == 0 else self.pid(d), orden=orden)
        self._actas_wiki(w, p, eid, ets, pm)

    def _paginas_de_proyecto(self, p, dur: int) -> list[tuple[str, list]]:
        tecnos = self.rng.sample(TECNOLOGIAS, 3)
        cliente = p.client_name or "la organización"
        paginas_p = [
            ("Inicio del proyecto", [("Objetivo", f"{p.name} para {cliente}."),
                                     ("Alcance", ["Análisis y diseño", "Construcción por iteraciones", "Pruebas de aceptación", "Puesta en producción y soporte inicial"]),
                                     ("Fechas", f"Del {p.inicio:%d/%m/%Y} al {p.fin:%d/%m/%Y} ({max(dur, 1)} días)."),
                                     ("Equipo y contactos", "El jefe de proyecto coordina; el responsable funcional del cliente valida las entregas.")]),
            ("Arquitectura y decisiones técnicas", [("Tecnologías", tecnos),
                                                    ("Decisiones", self.rng.sample(DECISIONES, 3)),
                                                    ("Riesgos técnicos", "Rendimiento con el volumen real del cliente y dependencias de sistemas externos.")]),
            ("Entornos y accesos", [("Entornos", ["Desarrollo", "Preproducción", "Producción"]),
                                    ("Accesos", f"Los accesos a los sistemas de {cliente} se piden a su equipo de sistemas con 48 horas de antelación."),
                                    ("Despliegues", "Ver la guía de despliegue continuo del área de desarrollo.")]),
            ("Plan de pruebas", [("Alcance", "Pruebas funcionales, de integración, de rendimiento y de aceptación."),
                                 ("Criterios de salida", ["Sin incidencias bloqueantes", "Menos de 5 incidencias menores abiertas", "Aceptación firmada por el cliente"])]),
        ]
        if p.status in ("closed", "completed", "active"):
            paginas_p.append(("Runbook de soporte", [("Servicio", f"Soporte de la solución entregada a {cliente}."),
                                                     ("Comprobaciones", ["Disponibilidad de la aplicación", "Ejecución de los procesos nocturnos", "Errores en el registro"]),
                                                     ("Escalado", "Primer nivel en service desk; segundo nivel en el equipo del proyecto.")]))
        if p.status in ("closed", "completed"):
            paginas_p.append(("Lecciones aprendidas", [("Lo que funcionó", self.rng.sample([l[3] for l in LECCIONES_EXTRA if l[2] == "repetir"], 2)),
                                                       ("Lo que evitaríamos", self.rng.sample([l[3] for l in LECCIONES_EXTRA if l[2] == "evitar"], 2))]))
        return paginas_p

    def _actas_wiki(self, w, p, eid: str, ets: list[str], pm: str) -> None:
        """Actas mensuales de seguimiento (hasta MAX_ACTAS_WIKI) bajo una página índice."""
        actas = self._pagina_w(w, [], eid, "Actas de seguimiento",
                               self.bloques(None, [("Índice", "Actas de las reuniones de seguimiento con el cliente.")]),
                               p.inicio, pm, orden=50, versiones_extra=1)
        mes, n = p.inicio.replace(day=1), 0
        while mes <= p.fin and n < MAX_ACTAS_WIKI:
            d = self.entre(mes + timedelta(days=5), mes + timedelta(days=25))
            if d > self.ctx.hoy:
                break
            self._pagina_w(w, ets, eid, f"Acta de seguimiento {d:%d/%m/%Y}",
                           self.bloques(None, [("Asistentes", "Equipo del proyecto y responsables del cliente."),
                                               ("Orden del día", self.rng.sample(ASUNTOS_ACTA, 3)),
                                               ("Acuerdos", self.rng.sample(ACUERDOS, 2))]),
                           d, pm, padre=actas, orden=n, versiones_extra=self.rng.choice((1, 1, 2)))
            mes = (mes + timedelta(days=32)).replace(day=1)
            n += 1

    # ══════════════════════════════════════════════════════════════════════════
    # Base de conocimiento
    # ══════════════════════════════════════════════════════════════════════════
    def kb(self) -> None:
        ctx, db = self.ctx, self.db
        cats = dict(db.execute(text("SELECT name, id FROM sd_service_categories WHERE organization_id = :o"),
                               {"o": ctx.org_id}).all())
        self.kb_items = [r[0] for r in db.execute(text("SELECT id FROM sd_service_items WHERE organization_id = :o"),
                                                  {"o": ctx.org_id}).all()]
        cat_def = cats.get("Incidencias") or next(iter(cats.values()), None)
        self.kb_n = siguiente_numero(db, ctx, "sd_kb_articles", "number", "KB")
        self.kb_articulos, self.kb_versiones, self.kb_traducciones = [], [], []
        for familia, productos in PRODUCTOS.items():
            categoria = cats.get(CATEGORIA_POR_FAMILIA.get(familia, "Incidencias")) or cat_def
            for producto, desde, hasta in productos:
                self._kb_producto(familia, producto, desde, hasta, categoria)
        self._kb_de_clientes(cats.get("Solicitudes de servicio") or cat_def)
        self.ins("sd_kb_articles", self.kb_articulos)
        self.ins("sd_kb_article_versions", self.kb_versiones)
        self.ins("sd_kb_article_translations", self.kb_traducciones)
        ajustar_numeracion(db, ctx, "sd_kb_articles", "number", "KB")
        self._calidad_kb(self.kb_articulos)

    def _kb_estado(self, creado: date, hasta: date | None) -> str:
        """Archivado si el producto ya no existe; los muy recientes, en cualquier punto del ciclo."""
        if hasta and hasta < self.ctx.hoy:
            return "archived"
        if creado > self.ctx.hoy - timedelta(days=20):
            return self.rng.choice(("draft", "in_review", "published"))
        return "published"

    def _kb_articulo(self, titulo, resumen, cuerpo_md, cuerpos_previos, creado: date, hasta: date | None, publico: bool,
                     categoria, tags) -> tuple[str, str, date]:
        """Un artículo con sus versiones (las previas, con menos contenido). Devuelve (id, estado, creado)."""
        ctx = self.ctx
        aid = _uid()
        numero = f"KB-{self.kb_n:04d}"
        self.kb_n += 1
        autor = self.pid(creado, SOPORTE_KB)
        revisor = self.pid(creado, SOPORTE_KB)
        estado = self._kb_estado(creado, hasta)
        antiguedad = max((ctx.hoy - creado).days, 1)
        vistas = int(self.rng.uniform(0.2, 3.0) * antiguedad) if estado != "draft" else 0
        fechas = [creado] + sorted(self.entre(creado, hasta or ctx.hoy) for _ in cuerpos_previos)
        todas = list(cuerpos_previos) + [cuerpo_md]
        for i, (f, c) in enumerate(zip(fechas, todas, strict=True), start=1):
            self.kb_versiones.append(dict(id=_uid(), article_id=aid, version=i, title=titulo, body=c, summary=resumen, tags=tags,
                                          status=estado if i == len(todas) else "published",
                                          change_note=NOTAS_DE_VERSION_KB[0] if i == 1 else self.rng.choice(NOTAS_DE_VERSION_KB[1:]),
                                          changed_by_user_id=autor if i == 1 else self.pid(f, SOPORTE_KB), created_at=_dt(f, 11)))
        items = self.kb_items
        self.kb_articulos.append(dict(id=aid, number=numero, title=titulo, body=cuerpo_md, summary=resumen, status=estado,
                                      category_id=categoria, tags=tags, is_public=publico,
                                      service_item_id=self.rng.choice(items) if items and self.rng.random() < 0.4 else None,
                                      view_count=vistas, deflection_count=int(vistas * self.rng.uniform(0.02, 0.15)) if publico else 0,
                                      is_ai_generated=self.rng.random() < 0.05, helpful_count=int(vistas * self.rng.uniform(0.01, 0.08)),
                                      not_helpful_count=int(vistas * self.rng.uniform(0.0, 0.02)), author_id=autor,
                                      reviewer_id=revisor if estado in ("published", "archived") else None,
                                      review_comment="Revisado y conforme." if estado == "published" and self.rng.random() < 0.3 else None,
                                      created_at=_dt(creado, 10), updated_at=_dt(fechas[-1], 12),
                                      published_at=_dt(creado + timedelta(days=self.rng.randint(0, 5)), 13)
                                      if estado in ("published", "archived") else None))
        self.kb_por_titulo.setdefault(titulo.split(" (")[0], (aid, numero))
        return aid, estado, creado

    def _kb_producto(self, familia: str, producto: str, desde: int, hasta: int | None, categoria) -> None:
        """Los artículos de un producto: sus temas (con traducciones) y sus mensajes de error."""
        ini = max(date(desde, 1, 15), self.ctx.inicio)
        fin = date(hasta, 12, 31) if hasta else None
        for tema in TEMAS_KB.get(familia, []):
            self._kb_tema(familia, producto, ini, fin, categoria, *tema)
        for codigo, significado in ERRORES_KB.get(familia, []):
            titulo = f"Error «{codigo}»: {significado} en {producto}"
            sint = f"Aparece el mensaje de error «{codigo}» ({significado})."
            causa = "La configuración local no coincide con la del servidor o falta un permiso."
            pasos = ["Anotar la hora exacta y la acción que se estaba haciendo", "Reiniciar la aplicación y repetir la acción",
                     "Comprobar la conexión y la sesión", f"Si el error «{codigo}» persiste, abrir un ticket con una captura"]
            creado = self.entre(ini, fin or self.ctx.hoy)
            self._kb_articulo(titulo, sint, _md_kb(titulo, sint, causa, pasos), [], creado, fin, familia not in ("desarrollo",),
                              categoria, f"{familia},error")

    def _kb_tema(self, familia, producto, ini: date, fin: date | None, categoria, clave, tit, sint, causa, pasos) -> None:
        titulo = tit.format(p=producto)
        titulo = titulo[0].upper() + titulo[1:]
        creado = self.entre(ini, min(fin or self.ctx.hoy, ini + timedelta(days=500)))
        cuerpo = _md_kb(titulo, sint, causa, pasos, f"Si el problema continúa, abre un ticket en el portal indicando «{titulo}».")
        previos = [_md_kb(titulo, sint, causa, pasos[:max(1, len(pasos) - k)]) for k in range(self.rng.randint(1, 4), 0, -1)]
        publico = familia not in ("desarrollo", "erp")
        aid, estado, cre = self._kb_articulo(titulo, sint, cuerpo, previos, creado, fin, publico, categoria,
                                             f"{familia},{clave}")
        trad = TRADUCCIONES_KB.get(clave)
        if trad and publico and estado == "published":
            self._kb_traducciones(trad, producto, aid, cre)

    def _kb_traducciones(self, trad: dict, producto: str, aid: str, cre: date) -> None:
        for idioma, (t_en, r_en, pasos_en) in trad.items():
            t_loc = t_en.format(p=producto)
            cab = ("Solution", "Steps") if idioma == "en" else ("解决方法", "步骤")
            cuerpo_t = f"# {t_loc}\n\n## {cab[0]}\n\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(pasos_en, 1)) + "\n"
            f = self.entre(cre + timedelta(days=10), cre + timedelta(days=400))
            pub = self.rng.random() < 0.8
            self.kb_traducciones.append(dict(id=_uid(), article_id=aid, language=idioma, title=t_loc, summary=r_en,
                                             body=cuerpo_t, status="published" if pub else "in_review",
                                             provider="manual" if self.rng.random() < 0.3 else "ia",
                                             source_updated_at=_dt(cre, 12), generated_by_user_id=self.pid(f, SOPORTE_KB),
                                             reviewed_by_user_id=self.pid(f, SOPORTE_KB) if pub else None,
                                             reviewed_at=_dt(f + timedelta(days=2), 10) if pub else None,
                                             created_at=_dt(f, 9), updated_at=_dt(f, 9)))

    def _kb_de_clientes(self, categoria) -> None:
        """Artículos por cliente (procedimientos internos), con una o dos versiones previas."""
        ctx = self.ctx
        for c in [c for c in self.base.clientes if (c.kind or "externo") != "interno"]:
            for titulo_t, resumen, secciones in KB_DE_CLIENTE:
                titulo = titulo_t.format(c=c.name)
                creado = self.entre(max(c.alta, ctx.inicio) + timedelta(days=15), max(c.alta, ctx.inicio) + timedelta(days=200))
                cuerpo = f"# {titulo}\n\n" + "\n\n".join(
                    f"## {s}\n\n" + ("\n".join(f"- {x}" for x in b) if isinstance(b, list) else b) for s, b in secciones) + "\n"
                primera = f"# {titulo}\n\n## {secciones[0][0]}\n\n{secciones[0][1] if isinstance(secciones[0][1], str) else ''}\n"
                segunda = f"# {titulo}\n\n" + "\n\n".join(f"## {s}\n\n{b if isinstance(b, str) else '; '.join(b)}"
                                                         for s, b in secciones[:2]) + "\n"
                previos = [primera, segunda] if self.rng.random() < 0.5 else [primera]
                self._kb_articulo(titulo, resumen, cuerpo, previos, creado, None, False, categoria, "cliente,procedimiento")

    def _calidad_kb(self, articulos: list[dict]) -> None:
        # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
        from app.services.service_desk.kb_calidad import clave_de
        ctx = self.ctx
        publicados = [a for a in articulos if a["status"] == "published"]
        correcciones, huecos, avisos = [], [], []
        preguntas_correccion = [
            ("¿La VPN funciona con la red de invitados?", "No. La red de invitados no permite la VPN corporativa; usa la Wi-Fi corporativa o la red del móvil."),
            ("¿Puedo imputar horas de un mes cerrado?", "No. Pide la reapertura del periodo a finanzas con el motivo; si la aprueban, tendrás 48 horas."),
            ("¿Cuántos dispositivos puedo inscribir?", "Hasta tres dispositivos por persona: portátil, móvil y tableta."),
            ("¿Se puede usar WhatsApp para hablar con clientes?", "Solo el canal de WhatsApp del service desk; nunca cuentas personales."),
            ("¿El autoguardado funciona con archivos locales?", "No. El autoguardado solo funciona con archivos en OneDrive o SharePoint."),
            ("¿Cuánto tarda en llegar un portátil nuevo?", "Entre 5 y 10 días laborables desde la aprobación de la petición."),
            ("¿Cómo cambio el idioma del portal de clientes?", "Desde el menú de usuario, en «Idioma»; se guarda para las próximas sesiones."),
            ("¿Hay que reiniciar tras instalar la VPN?", "Sí, la primera vez es necesario reiniciar para que se cargue el adaptador virtual."),
            ("¿Puedo pedir una licencia de Visio?", "Sí, desde el catálogo; requiere la aprobación de tu responsable por su coste."),
            ("¿Dónde veo las ventanas de mantenimiento?", "En la página de estado y en el calendario de cambios del service desk."),
        ]
        for i, (preg, resp) in enumerate(preguntas_correccion * 6):
            d = self.entre(ctx.inicio + timedelta(days=365 * 3), ctx.hoy)
            correcciones.append(dict(id=_uid(), question=preg if i < 10 else f"{preg[:-1]} (variante {i // 10 + 1})?",
                                     answer=resp, is_public=self.rng.random() < 0.6,
                                     status="active" if self.rng.random() < 0.85 else "archived",
                                     article_id=self.rng.choice(publicados)["id"] if publicados and self.rng.random() < 0.5 else None,
                                     usage_count=self.rng.randint(0, 60), last_used_at=_dt(self.entre(d, ctx.hoy), 10),
                                     created_by=self.pid(d, r"Soporte"), created_at=_dt(d, 9)))
        temas_hueco = ["configurar la impresora en casa", "pedir un segundo monitor", "acceso al ERP desde el móvil",
                       "cambiar el método de pago de una factura", "exportar el calendario a Outlook", "recuperar un chat borrado",
                       "solicitar una tarjeta de empresa", "dar de alta a un proveedor nuevo", "ver mis nóminas antiguas",
                       "instalar software no homologado", "conectar el portátil a la televisión de la sala", "renovar el certificado digital",
                       "usar la VPN en el extranjero", "pedir un aparcamiento en la sede", "cambiar el titular de un contrato",
                       "descargar el informe de horas del cliente", "acceder al histórico de tickets cerrados", "traducir un artículo de ayuda"]
        origenes = ("portal_chat", "portal_bot", "assistant", "indice_pantalla", "indice_portal", "indice_valoracion")
        claves = set()
        for tema in temas_hueco:
            for formulacion in ("¿Cómo puedo {t}?", "No encuentro cómo {t}", "¿Quién se encarga de {t}?",
                                "Necesito ayuda para {t}", "¿Se puede {t}?", "Pasos para {t}", "¿Dónde se gestiona {t}?"):
                preg = formulacion.format(t=tema)
                clave = clave_de(preg)
                if clave in claves:
                    continue
                claves.add(clave)
                d1 = self.entre(ctx.inicio + timedelta(days=365 * 4), ctx.hoy - timedelta(days=5))
                d2 = self.entre(d1, ctx.hoy)
                estado = self.rng.choice(("open", "open", "open", "answered", "dismissed"))
                seguimiento = self.rng.choice(("pendiente", "en_curso", "hecho")) if estado == "open" else "hecho"
                huecos.append(dict(id=_uid(), question_key=clave, question=preg, source=self.rng.choice(origenes),
                                   times_asked=self.rng.randint(1, 40), status=estado,
                                   article_id=self.rng.choice(publicados)["id"] if estado == "answered" and publicados else None,
                                   first_asked_at=_dt(d1, 10), last_asked_at=_dt(d2, 16),
                                   closed_by=self.pid(d2, r"Soporte") if estado != "open" else None,
                                   owner_id=self.pid(d1, r"Soporte") if self.rng.random() < 0.6 else None,
                                   due_date=d1 + timedelta(days=14) if self.rng.random() < 0.5 else None,
                                   follow_status=seguimiento))
        for a in self.rng.sample(publicados, k=min(80, len(publicados))):
            cuando = a["updated_at"].date()
            estado = self.rng.choice(("open", "open", "resolved", "dismissed"))
            avisos.append(dict(id=_uid(), kind="stale", article_id=a["id"], other_article_id=None,
                               detail=f"Sin cambios desde {cuando:%d/%m/%Y}.", score=None, dedupe_key=f"stale:{a['id']}:{cuando}",
                               status=estado, first_seen_at=_dt(self.entre(cuando + timedelta(days=365), ctx.hoy), 3),
                               last_seen_at=_dt(ctx.hoy - timedelta(days=self.rng.randint(0, 30)), 3),
                               closed_by=self.pid(ctx.hoy, r"Soporte") if estado != "open" else None))
        pares = [(a, b) for a, b in zip(publicados[::7], publicados[3::7], strict=False) if a["id"] != b["id"]][:40]
        for a, b in pares:
            contradice = self.rng.random() < 0.4
            avisos.append(dict(id=_uid(), kind="contradiction", article_id=a["id"], other_article_id=b["id"],
                               detail=(f"«{a['title']}» y «{b['title']}» indican pasos distintos para el mismo caso."
                                       if contradice else "Tratan temas parecidos pero no se contradicen."),
                               score=round(self.rng.uniform(0.72, 0.97), 4), dedupe_key=f"contradiction:{a['id']}:{b['id']}",
                               status="open" if contradice else "checked",
                               first_seen_at=_dt(self.entre(ctx.hoy - timedelta(days=400), ctx.hoy), 4),
                               last_seen_at=_dt(ctx.hoy - timedelta(days=self.rng.randint(0, 20)), 4), closed_by=None))
        self.ins("sd_kb_corrections", correcciones)
        self.ins("sd_kb_gaps", huecos)
        self.ins("sd_kb_findings", avisos)

    # ══════════════════════════════════════════════════════════════════════════
    # Lecciones aprendidas (además de las de proyecto de p30)
    # ══════════════════════════════════════════════════════════════════════════
    def lecciones(self) -> None:
        ctx, db = self.ctx, self.db
        n = siguiente_numero(db, ctx, "lecciones", "codigo", "LEC")
        nuevas = []
        for anio in range(ctx.inicio.year, ctx.hoy.year + 1):
            for origen, cat, tipo, titulo, paso, causa, recom in self.rng.sample(LECCIONES_EXTRA, k=6):
                d = self.entre(date(anio, 1, 10), date(anio, 12, 20))
                proyecto = self.rng.choice(self.base.proyectos_en(d) or self.base.proyectos)
                estado = self.rng.choice(("validada", "validada", "validada", "en_revision", "borrador", "archivada"))
                autor = self.pid(d)
                nuevas.append(dict(id=_uid(), codigo=f"LEC-{n:04d}", titulo=titulo, tipo=tipo, categoria=cat,
                                   severidad=self.rng.choice(("baja", "media", "alta")), que_paso=paso, causa=causa,
                                   impacto=self.rng.choice(("Retraso de una semana en la entrega.", "Horas extra no facturables.",
                                                            "Queja formal del cliente.", "Sin impacto en el cliente.",
                                                            "Ahorro de tiempo en las siguientes entregas.")),
                                   recomendacion=recom, estado=estado, origen_tipo=origen,
                                   origen_ref=f"{origen} de {d:%m/%Y}", proyecto_id=proyecto.id if origen in ("sprint", "manual", "pir") else None,
                                   cliente_id=proyecto.client_id if origen in ("ticket", "pir") else None,
                                   tipo_proyecto=proyecto.project_type, etiquetas=f"{cat},{origen}",
                                   autor_id=autor, validada_por=self.pid(d, r"PMO|Direcci|Calidad") if estado == "validada" else None,
                                   validada_en=_dt(d + timedelta(days=self.rng.randint(2, 20)), 10) if estado == "validada" else None,
                                   created_at=_dt(d, 10), updated_at=_dt(d, 10)))
                n += 1
        self.ins("lecciones", nuevas)
        ajustar_numeracion(db, ctx, "lecciones", "codigo", "LEC", entidad="lesson")
        todas = db.execute(text("SELECT id, created_at, estado, proyecto_id FROM lecciones WHERE organization_id = :o"),
                           {"o": ctx.org_id}).all()
        acciones, usos = [], []
        for l in todas:
            creada = (l.created_at or _dt(ctx.inicio)).date()
            for desc in self.rng.sample(ACCIONES_LECCION, k=self.rng.randint(1, 3)):
                limite = creada + timedelta(days=self.rng.randint(15, 120))
                estado = ("hecha" if limite < ctx.hoy - timedelta(days=30) and self.rng.random() < 0.8
                          else self.rng.choice(("abierta", "en_curso", "descartada")))
                acciones.append(dict(id=_uid(), leccion_id=l.id, descripcion=desc, responsable_id=self.pid(creada),
                                     fecha_limite=limite, estado=estado,
                                     resultado="Hecho y comunicado al equipo." if estado == "hecha" else None,
                                     cerrada_en=_dt(min(limite, ctx.hoy), 12) if estado == "hecha" else None,
                                     created_by=self.pid(creada), created_at=_dt(creada, 11)))
            if l.estado == "validada":
                for _ in range(self.rng.randint(0, 6)):
                    d = self.entre(creada, ctx.hoy)
                    destino = self.rng.choice(self.base.proyectos_en(d) or self.base.proyectos)
                    valor = self.rng.choice(("util", "util", "aplicada", "aplicada", "no_aplica"))
                    usos.append(dict(id=_uid(), leccion_id=l.id, contexto_tipo="project", contexto_id=destino.id, valor=valor,
                                     nota=self.rng.choice(NOTAS_USO_LECCION), user_id=destino.pm_id or self.pid(d),
                                     created_at=_dt(d, 12)))
        self.ins("leccion_acciones", acciones)
        self.ins("leccion_usos", usos)

    # ══════════════════════════════════════════════════════════════════════════
    # Cuaderno
    # ══════════════════════════════════════════════════════════════════════════
    def cuaderno(self) -> None:
        # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
        from app.services.cuaderno import contenido as cc
        ctx = self.ctx
        plantillas = []
        for orden, (clave, nombre, desc, apartados) in enumerate([
            ("uno_a_uno", "Reunión 1:1", "Seguimiento individual con tu responsable", ["Cómo estás", "Avances", "Bloqueos", "Acuerdos"]),
            ("visita_cliente", "Visita a cliente", "Notas de una visita o llamada con cliente", ["Asistentes", "Temas tratados", "Próximos pasos"]),
            ("diario_guardia", "Diario de guardia", "Lo que pasó durante la guardia", ["Avisos recibidos", "Acciones", "Pendiente para el relevo"]),
            ("retro_personal", "Retrospectiva personal", "Qué fue bien, qué mejorar y qué probar", ["Bien", "Mejorar", "Probar"]),
            ("preparar_comite", "Preparar comité", "Guion para el comité de seguimiento", ["Estado", "Riesgos", "Decisiones a pedir"]),
            ("formacion", "Notas de formación", "Lo aprendido en un curso", ["Ideas clave", "Aplicación en mi trabajo"]),
        ]):
            doc = {"type": "doc", "content": []}
            for a in apartados:
                doc["content"].append({"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": a}]})
                doc["content"].append({"type": "paragraph"})
            plantillas.append(dict(id=_uid(), key=clave, name=nombre, description=desc,
                                   content=json.dumps(cc.validar(doc), ensure_ascii=False), is_active=True, sort_order=orden,
                                   created_by=self.admin, updated_by=self.admin, created_at=_dt(ctx.inicio + timedelta(days=200))))
        self.ins("notebook_templates", plantillas)

        clientes_con_nombre = [c for c in self.base.clientes]
        cuadernos, secciones, paginas, items, enlaces, compartidos, etiquetas = [], [], [], [], [], [], []
        activos = [p for p in self.base.personas if p.baja is None]
        por_id = {p.id: p for p in self.base.personas}
        for persona in activos:
            alta = max(persona.alta, ctx.inicio)
            # Etiqueta privada propia
            clave_priv = f"u_{_slug(persona.nombre.split()[0]).replace('-', '_')}_{self.rng.randint(10, 99)}"
            etiquetas.append(dict(id=_uid(), ambito="privada", contexto="cuaderno", owner_id=persona.id, clave=clave_priv,
                                  nombre=self.rng.choice(("Para el comité", "Seguir la semana que viene", "Hablar con RRHH",
                                                          "Idea de mejora", "Cliente")),
                                  color=self.rng.choice(("blue", "green", "amber", "purple", "red", "teal")), is_active=True,
                                  created_by=persona.id, created_at=_dt(alta)))
            etiquetas_validas = ["todo", "important", "question", "idea", "call", "critical", clave_priv]
            nb_principal, nb_rapido = _uid(), _uid()
            cuadernos.append(dict(id=nb_principal, owner_id=persona.id, title="Mi cuaderno", color="blue", sort_order=0,
                                  is_quick=False, en_indice=self.rng.random() < 0.3, created_at=_dt(alta), updated_at=_dt(ctx.hoy)))
            cuadernos.append(dict(id=nb_rapido, owner_id=persona.id, title="Notas rápidas", color="amber", sort_order=99,
                                  is_quick=True, en_indice=False, created_at=_dt(alta), updated_at=_dt(ctx.hoy)))
            secs = {}
            for nb, titulo, color, orden in ((nb_principal, "General", "blue", 0), (nb_principal, "Proyectos", "green", 1),
                                             (nb_principal, "Reuniones", "purple", 2), (nb_rapido, "Notas", "amber", 0)):
                sid = _uid()
                secs[titulo] = (nb, sid)
                secciones.append(dict(id=sid, notebook_id=nb, owner_id=persona.id, title=titulo, color=color, sort_order=orden,
                                      created_at=_dt(alta), updated_at=_dt(ctx.hoy)))
            if self.rng.random() < 0.15:
                compartidos.append(dict(id=_uid(), notebook_id=nb_principal, section_id=secs["Proyectos"][1],
                                        target_type="department" if persona.departamento and self.rng.random() < 0.5 else "user",
                                        target_id=persona.departamento if persona.departamento and self.rng.random() < 0.5
                                        else (persona.manager_id or self.admin),
                                        permission=self.rng.choice(("read", "read", "edit")), created_by=persona.id,
                                        created_at=_dt(self.entre(alta, ctx.hoy))))
            n_pag = self.rng.randint(*PAGINAS_CUADERNO)
            for k in range(n_pag):
                d = self.entre(max(alta, ctx.hoy - timedelta(days=365 * 4)), ctx.hoy)
                tipo = self.rng.choice(("uno_a_uno", "proyecto", "cliente", "pendientes", "ideas", "formacion", "rapida"))
                doc, titulo, seccion = self._pagina_cuaderno(tipo, d, persona, por_id, clientes_con_nombre, etiquetas_validas)
                doc = cc.validar(doc)
                nb, sid = secs[seccion]
                pg = _uid()
                paginas.append(dict(id=pg, section_id=sid, notebook_id=nb, owner_id=persona.id, parent_id=None, title=titulo,
                                    content=json.dumps(doc, ensure_ascii=False), content_text=cc.texto_plano(doc), sort_order=k,
                                    version=self.rng.randint(1, 6), template_key=tipo if tipo in ("uno_a_uno", "formacion") else None,
                                    created_by=persona.id, updated_by=persona.id, created_at=_dt(d, 9),
                                    updated_at=_dt(self.entre(d, d + timedelta(days=20)), 17)))
                for pos, e in enumerate(cc.elementos(doc)):
                    items.append(dict(id=_uid(), page_id=pg, notebook_id=nb, owner_id=persona.id, kind=e["kind"],
                                      tag_key=e.get("tag_key"), block_id=e.get("block_id"), text=e.get("text") or "",
                                      checked=bool(e.get("checked")), due_date=e.get("due_date"), remind_at=e.get("remind_at"),
                                      reminded_at=e.get("remind_at") if e.get("remind_at") and e["remind_at"].date() < ctx.hoy else None,
                                      position=pos, created_at=_dt(d, 9)))
                for tipo_obj, oid in sorted(cc.enlaces(doc)):
                    enlaces.append(dict(id=_uid(), page_id=pg, object_type=tipo_obj, object_id=oid, relation="mention",
                                        created_by=persona.id, created_at=_dt(d, 9)))
        self.ins("etiquetas", etiquetas)
        self.ins("notebooks", cuadernos)
        self.ins("notebook_sections", secciones)
        self.ins("notebook_pages", paginas)
        self.ins("notebook_items", items)
        self.ins("notebook_links", enlaces)
        self.ins("notebook_shares", compartidos)

    def _pagina_cuaderno(self, tipo, d, persona, por_id, clientes, etiquetas):
        """(documento, título, sección) de una página del cuaderno del tipo pedido."""
        proyecto = self.rng.choice(self.base.proyectos_en(d) or self.base.proyectos)
        if tipo == "cliente" and not clientes:
            tipo = "rapida"
        nota = {"uno_a_uno": self._nota_uno_a_uno, "proyecto": self._nota_proyecto, "cliente": self._nota_cliente,
                "pendientes": self._nota_pendientes, "ideas": self._nota_ideas, "formacion": self._nota_formacion,
                }.get(tipo, self._nota_rapida)
        return nota(SimpleNamespace(d=d, persona=persona, por_id=por_id, clientes=clientes, etiquetas=etiquetas,
                                    proyecto=proyecto))

    def _tareas(self, textos: list[str], base_d: date) -> dict:
        salida = []
        for t in textos:
            vence = base_d + timedelta(days=self.rng.randint(1, 14))
            hecha = vence < self.ctx.hoy and self.rng.random() < 0.85
            attrs = {"checked": hecha, "bid": _uid()[:12], "due": vence.isoformat()}
            if self.rng.random() < 0.3:
                attrs["remind"] = _dt(vence - timedelta(days=1), 9).isoformat()
            salida.append({"type": "taskItem", "attrs": attrs, "content": [_np(t)]})
        return {"type": "taskList", "content": salida}

    def _nota_uno_a_uno(self, n) -> tuple[dict, str, str]:
        rng, d, proyecto = self.rng, n.d, n.proyecto
        jefe = n.persona.manager_id
        doc = [_nh("Cómo estoy"), _np(rng.choice(("Bien, con carga alta este mes.", "Tranquilo, con ganas de un reto nuevo.",
                                                  "Algo saturado por el cierre del proyecto."))),
               _nh("Avances"), _np("Seguimos en ", _nref("project", proyecto.id, f"{proyecto.code} · {proyecto.name}"),
                                   "; " + rng.choice(ACUERDOS).lower()),
               _nh("Acuerdos con "), _np(_nmencion(n.por_id, jefe) if jefe else "mi responsable", " ",
                                         _ntag(rng.choice(n.etiquetas))),
               self._tareas(rng.sample(PENDIENTES, 2), d)]
        return {"type": "doc", "content": doc}, f"1:1 del {d:%d/%m/%Y}", "Reuniones"

    def _nota_proyecto(self, n) -> tuple[dict, str, str]:
        rng, proyecto = self.rng, n.proyecto
        doc = [_nh("Contexto"), _np(_nref("project", proyecto.id, f"{proyecto.code} · {proyecto.name}"), " para ",
                                    proyecto.client_name or "uso interno"),
               _nh("Notas"), _np(rng.choice(DECISIONES), " ", _ntag("important")),
               _np(rng.choice(ASUNTOS_ACTA) + "."), _nh("Pendiente"), self._tareas(rng.sample(PENDIENTES, 3), n.d)]
        return {"type": "doc", "content": doc}, f"Notas · {proyecto.name}"[:200], "Proyectos"

    def _nota_cliente(self, n) -> tuple[dict, str, str]:
        rng, d = self.rng, n.d
        c = rng.choice(n.clientes)
        doc = [_nh("Llamada"), _np(_nref("client", c.id, c.name), f" · {d:%d/%m/%Y}"),
               _np(rng.choice(("Piden adelantar la entrega al mes que viene.", "Preguntan por la renovación del contrato de soporte.",
                               "Quejas por los tiempos de respuesta de la última semana.", "Interés en ampliar el alcance a otra sede.")),
                   " ", _ntag("call")),
               _nh("Próximos pasos"), self._tareas(rng.sample(PENDIENTES, 2), d)]
        return {"type": "doc", "content": doc}, f"Llamada con {c.name}"[:200], "General"

    def _nota_pendientes(self, n) -> tuple[dict, str, str]:
        d = n.d
        return ({"type": "doc", "content": [_nh(f"Semana del {d:%d/%m/%Y}"), self._tareas(self.rng.sample(PENDIENTES, 4), d),
                                             _np("Ojo con el cierre del mes ", _ntag("critical"))]},
                f"Pendientes semana {d.isocalendar()[1]}/{d.year}", "General")

    def _nota_ideas(self, n) -> tuple[dict, str, str]:
        idea = self.rng.choice(IDEAS)
        return ({"type": "doc", "content": [_nh("Idea"), _np(idea, " ", _ntag("idea")), _nh("Por qué"),
                                             _np("Ahorraría horas cada mes y reduciría errores manuales."),
                                             _np("¿Lo comentamos en el comité? ", _ntag("question"))]},
                idea[:200], "General")

    def _nota_formacion(self, n) -> tuple[dict, str, str]:
        d = n.d
        curso = self.rng.choice(CURSOS)
        return ({"type": "doc", "content": [_nh("Curso"), _np(f"{curso} · {d:%m/%Y}"), _nh("Ideas clave"),
                                             _np("Aplicar lo aprendido en el siguiente proyecto del equipo."),
                                             self._tareas([f"Compartir el resumen de {curso} con el equipo"], d)]},
                f"Formación · {curso}", "General")

    def _nota_rapida(self, n) -> tuple[dict, str, str]:
        return ({"type": "doc", "content": [_np(self.rng.choice(PENDIENTES) + ".", " ", _ntag(self.rng.choice(n.etiquetas)))]},
                f"Nota rápida {n.d:%d/%m}", "Notas")

    # ══════════════════════════════════════════════════════════════════════════
    # Gestor documental
    # ══════════════════════════════════════════════════════════════════════════
    def _niveles_y_tipos(self) -> dict[str, str]:
        ctx, db = self.ctx, self.db
        existentes = {r[0] for r in db.execute(text("SELECT clave FROM niveles_de_clasificacion WHERE organization_id = :o"),
                                               {"o": ctx.org_id}).all()}
        niveles = [("difusion_publica", "Difusión pública", "publico", "Material comercial y publicaciones aprobadas.", "success"),
                   ("uso_interno_rrhh", "Interno · RRHH", "confidencial", "Documentación de personas: solo RRHH y dirección.", "warning"),
                   ("cliente_nda", "Confidencial de cliente (NDA)", "confidencial", "Información recibida del cliente bajo acuerdo de confidencialidad.", "warning"),
                   ("secreto_comercial", "Secreto comercial", "restringido", "Precios, márgenes y estrategia comercial.", "danger"),
                   ("solo_direccion", "Solo dirección", "restringido", "Actas del comité de dirección y cuentas antes de su publicación.", "danger")]
        self.ins("niveles_de_clasificacion", [
            dict(id=_uid(), clave=c, nombre=n, descripcion=d, base=b, orden=i * 10 + 5, color=col,
                 exportable=b != "restringido", prototipo=False, activo=True, created_at=_dt(ctx.inicio + timedelta(days=30)),
                 updated_at=_dt(ctx.inicio + timedelta(days=30)))
            for i, (c, n, b, d, col) in enumerate(niveles) if c not in existentes])
        tipos = dict(db.execute(text("SELECT clave, id FROM documentos_tipos WHERE organization_id = :o"), {"o": ctx.org_id}).all())
        nuevos = []
        for clave, es, en, zh, clas, ret, rev in [
            ("politica", "Política", "Policy", "政策", "interno", None, 12),
            ("informe_financiero", "Informe financiero", "Financial report", "财务报告", "confidencial", 3650, None),
            ("acta_comite", "Acta del comité de dirección", "Board minutes", "董事会会议纪要", "restringido", 3650, None),
            ("informe_auditoria", "Informe de auditoría", "Audit report", "审计报告", "confidencial", 2190, None),
            ("presentacion", "Presentación", "Presentation", "演示文稿", None, None, None),
        ]:
            if clave not in tipos:
                tid = _uid()
                tipos[clave] = tid
                nuevos.append(dict(id=tid, clave=clave, nombres={"es": es, "en": en, "zh": zh}, descripciones={}, campos=[],
                                   clasificacion_minima=clas, retencion_dias=ret, disposicion="aprobar" if ret else "conservar",
                                   requiere_aprobacion=clave in ("politica", "acta_comite"), revision_meses=rev, activo=True,
                                   orden=100 + len(nuevos), created_by=self.admin, created_at=_dt(ctx.inicio + timedelta(days=40)),
                                   updated_at=_dt(ctx.inicio + timedelta(days=40))))
        self.ins("documentos_tipos", nuevos)
        return tipos

    def _carpeta(self, carpetas: list, padre: dict, nombre: str, **campos) -> dict:
        cid = _uid()
        fila = dict(id=cid, padre_id=padre["id"], nombre=nombre, ruta=f"{padre['ruta']}{cid}/",
                    profundidad=padre["profundidad"] + 1, hereda_permisos=True, created_by=self.admin,
                    created_at=_dt(self.ctx.inicio + timedelta(days=10)), updated_at=_dt(self.ctx.inicio + timedelta(days=10)), **campos)
        carpetas.append(fila)
        return fila

    def _carpetas_de_ficha(self, carpetas: list, proyectos: list[tuple], clientes: list[tuple]) -> dict:
        """Las carpetas de ficha (proyecto/cliente) como las crea `documentos.carpetas.carpeta_de_ficha` (contenedor
        «Proyectos»/«Clientes», entidad e id de la ficha, nombre de la ficha), pero por lotes: las que ya existan se
        reutilizan y las demás se añaden a `carpetas`."""
        # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
        from app.services.documentos import carpetas as svc
        ctx, db = self.ctx, self.db
        salida = {}
        for entidad, filas in (("project", proyectos), ("client", clientes)):
            if not filas:
                continue
            svc.carpeta_de_ficha(db, ctx.org_id, entidad, filas[0][0])     # crea raíz y contenedor si faltan
            contenedor = {"project": "proyectos", "client": "clientes"}[entidad]
            cont = db.execute(text("SELECT id, ruta, profundidad FROM documentos_carpetas WHERE organization_id = :o "
                                   "AND entidad = :e AND entidad_id = :o"), {"o": ctx.org_id, "e": contenedor}).first()
            existentes = {r.entidad_id: {"id": r.id, "ruta": r.ruta, "profundidad": r.profundidad or 0}
                          for r in db.execute(text("SELECT id, ruta, profundidad, entidad_id FROM documentos_carpetas "
                                                   "WHERE organization_id = :o AND entidad = :e"),
                                              {"o": ctx.org_id, "e": entidad}).all()}
            padre = {"id": cont.id, "ruta": cont.ruta, "profundidad": cont.profundidad or 0}
            for fid, nombre in filas:
                salida[(entidad, fid)] = existentes.get(fid) or self._carpeta(carpetas, padre, (nombre or contenedor)[:255],
                                                                              entidad=entidad, entidad_id=fid)
        return salida

    def documentos(self) -> None:
        ctx = self.ctx
        tipos = self._niveles_y_tipos()
        sub, proyectos, ficha_proy, ficha_cli = self._carpetas_documentales()
        # Documentos: (título, tipo, formato, clasificación, carpeta, fecha, autor, enlaces, párrafos, tabla)
        docs = []
        for anio in range(ctx.inicio.year, ctx.hoy.year + 1):
            docs += self._docs_del_anio(anio, sub)
            docs += self._docs_del_mes(anio, sub)
        for p in proyectos:
            docs += self._docs_de_proyecto(p, tipos, ficha_proy[p.id], ficha_cli)
        self._crear_documentos(docs)

    def _carpetas_documentales(self) -> tuple[dict, list, dict, dict]:
        """Árbol de carpetas (áreas, corporativo, fichas de proyecto y cliente) con sus permisos.
        Devuelve (subcarpetas corporativas, proyectos, carpetas por proyecto, carpetas por cliente)."""
        # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
        from app.services.documentos import carpetas as svc
        ctx, db = self.ctx, self.db
        raiz = svc.raiz(db, ctx.org_id)
        r = {"id": raiz.id, "ruta": raiz.ruta, "profundidad": raiz.profundidad or 0}
        carpetas, permisos = [], []
        self._carpetas_de_areas(carpetas, permisos, r)
        sub = self._carpetas_corporativas(carpetas, permisos, r)
        # Carpetas de proyecto y cliente (las de ficha, por el servicio) con subcarpetas
        proyectos = sorted(self.base.proyectos, key=lambda p: p.inicio, reverse=True)[:300]
        externos = [c for c in self.base.clientes if (c.kind or "externo") != "interno"]
        fichas = self._carpetas_de_ficha(carpetas, [(p.id, p.name or p.code) for p in proyectos],
                                         [(c.id, c.name) for c in externos])
        ficha_proy = {p.id: {n: self._carpeta(carpetas, fichas[("project", p.id)], n)
                             for n in ("01 Gestión", "02 Análisis y diseño", "03 Entregables", "04 Actas")}
                      for p in proyectos}
        ficha_cli = {cl.id: {n: self._carpeta(carpetas, fichas[("client", cl.id)], n,
                                              clasificacion="cliente_nda" if n == "Contratos" else None)
                             for n in ("Contratos", "Ofertas", "Correspondencia")}
                     for cl in externos}
        for nivel in sorted({c["profundidad"] for c in carpetas}):    # padres antes que hijas
            self.ins("documentos_carpetas", [c for c in carpetas if c["profundidad"] == nivel])
        self.ins("documentos_permisos", permisos)
        return sub, proyectos, ficha_proy, ficha_cli

    def _carpetas_de_areas(self, carpetas: list, permisos: list, r: dict) -> None:
        """Una carpeta por área (lectura para la plantilla) y dentro una por departamento (edición para él)."""
        ctx = self.ctx
        deps_por_area = {}
        for a, d in self.db.execute(text("SELECT a.name, d.name FROM areas a JOIN departments d ON d.area_id = a.id "
                                         "WHERE a.organization_id = :o ORDER BY 1, 2"), {"o": ctx.org_id}).all():
            deps_por_area.setdefault(a, []).append(d)
        for area, deps in deps_por_area.items():
            fa = self._carpeta(carpetas, r, area)
            for dep in deps:
                fd = self._carpeta(carpetas, fa, dep, clasificacion="interno")
                permisos.append(dict(id=_uid(), carpeta_id=fd["id"], department=dep, access_level="editor", denegar=False,
                                     granted_by=self.admin, granted_at=_dt(ctx.inicio + timedelta(days=12))))
            permisos.append(dict(id=_uid(), carpeta_id=fa["id"], role="employee", access_level="viewer", denegar=False,
                                 granted_by=self.admin, granted_at=_dt(ctx.inicio + timedelta(days=12))))

    def _carpetas_corporativas(self, carpetas: list, permisos: list, r: dict) -> dict:
        """Documentación común con su clasificación y retención; el comité, vetado a la plantilla."""
        ctx = self.ctx
        corp = self._carpeta(carpetas, r, "Corporativo · documentación común", clasificacion="interno")
        sub = {n: self._carpeta(carpetas, corp, n, clasificacion=c, retencion_dias=ret) for n, c, ret in [
            ("Políticas", "interno", None), ("Comité de dirección", "solo_direccion", 3650),
            ("Cierres contables", "confidencial", 3650), ("Auditorías", "confidencial", 2190),
            ("Personas", "uso_interno_rrhh", 1460), ("Comunicación", "difusion_publica", None)]}
        permisos.append(dict(id=_uid(), carpeta_id=sub["Comité de dirección"]["id"], role="employee", access_level="viewer",
                             denegar=True, granted_by=self.admin, granted_at=_dt(ctx.inicio + timedelta(days=12))))
        permisos.append(dict(id=_uid(), carpeta_id=sub["Personas"]["id"], department="RRHH", access_level="admin", denegar=False,
                             granted_by=self.admin, granted_at=_dt(ctx.inicio + timedelta(days=12))))
        return sub

    def _docs_del_anio(self, anio: int, sub: dict) -> list[tuple]:
        """Documentos corporativos anuales (política, calendario, formación, presupuesto, auditoría, RAT, memoria)."""
        hoy = self.ctx.hoy
        if date(anio, 1, 20) > hoy:
            return []

        def f(m, d=15):
            return min(date(anio, m, d), hoy)
        return [
            (f"Política de seguridad de la información {anio}", "politica", "pdf", "interno", sub["Políticas"], f(1, 20), r"Ciberseguridad|Calidad",
             [], ["Objeto y alcance de la política de seguridad.", "Roles y responsabilidades del comité de seguridad.",
                  "Clasificación de la información y uso aceptable.", "Revisión anual por dirección."], None),
            (f"Calendario laboral {anio}", "other", "pdf", "difusion_publica", sub["Comunicación"], f(1, 5), r"RRHH",
             [], [f"Festivos nacionales y locales de {anio}.", "Jornada intensiva de julio y agosto.", "Días de libre disposición."], None),
            (f"Plan de formación {anio}", "other", "xlsx", "interno", sub["Personas"], f(2, 10), r"RRHH",
             [], [], [["Curso", "Plazas", "Horas", "Coste (€)"]] + [[c, self.rng.randint(4, 20), self.rng.choice((8, 16, 24, 40)),
                                                                      self.rng.randint(800, 9000)] for c in self.rng.sample(CURSOS, 6)]),
            (f"Presupuesto anual {anio}", "informe_financiero", "xlsx", "secreto_comercial", sub["Cierres contables"], f(1, 10), r"Finanzas",
             [], [], [["Partida", "Presupuesto (€)", "Real año anterior (€)"]] + [[pt, self.rng.randint(50, 900) * 1000, self.rng.randint(50, 900) * 1000]
                                                                                 for pt in ("Personal", "Subcontratación", "Licencias", "Viajes", "Formación", "Marketing", "Instalaciones")]),
            (f"Informe de auditoría interna ISO 9001 {anio}", "informe_auditoria", "pdf", "confidencial", sub["Auditorías"], f(11, 20), r"Calidad",
             [], ["Alcance: todos los procesos del sistema de gestión.", f"{self.rng.randint(0, 3)} no conformidades menores y {self.rng.randint(2, 8)} observaciones.",
                  "Conclusión: el sistema es eficaz y se mantiene la certificación."], None),
            (f"Registro de actividades de tratamiento {anio}", "legal", "xlsx", "confidencial", sub["Auditorías"], f(3, 1), r"Legal",
             [], [], [["Actividad", "Base jurídica", "Conservación"], ["Nóminas", "Contrato laboral", "4 años"],
                      ["Clientes", "Contrato", "10 años"], ["Candidatos", "Consentimiento", "1 año"], ["Videovigilancia", "Interés legítimo", "30 días"]]),
            (f"Memoria anual {anio}", "presentacion", "pptx", "difusion_publica", sub["Comunicación"], f(12, 15), r"Marketing|Direcci",
             [], [f"Memoria anual {anio}", "Crecimiento de la cartera de clientes y nuevos proyectos.",
                  "Personas: incorporaciones, formación y bienestar.", "Objetivos para el próximo año."], None),
        ]

    def _docs_del_mes(self, anio: int, sub: dict) -> list[tuple]:
        """Cierre contable y acta del comité de cada mes dentro de la historia."""
        docs = []
        for mes in range(1, 13):
            dm = date(anio, mes, 8)
            if dm > self.ctx.hoy or dm < self.ctx.inicio:
                continue
            docs.append((f"Cierre contable {dm:%m-%Y}", "informe_financiero", "xlsx", "confidencial", sub["Cierres contables"], dm, r"Finanzas",
                         [], [], [["Concepto", "Importe (€)"], ["Ingresos", self.rng.randint(800, 2500) * 1000],
                                  ["Gastos de personal", self.rng.randint(400, 1500) * 1000], ["Otros gastos", self.rng.randint(80, 400) * 1000]]))
            docs.append((f"Acta del comité de dirección {dm:%m-%Y}", "acta_comite", "docx", "solo_direccion", sub["Comité de dirección"],
                         dm + timedelta(days=self.rng.randint(0, 10)), r"Direcci",
                         [], ["Asistentes: dirección general y responsables de área.", f"Revisión de resultados de {dm:%m/%Y}.",
                              self.rng.choice(ACUERDOS), "Próximo comité el mes que viene."], None))
        return docs

    def _docs_de_proyecto(self, p, tipos: dict, cps: dict, ficha_cli: dict) -> list[tuple]:
        """Requisitos, plan, arranque, pruebas y acta de un proyecto; oferta y contrato si es de cliente; manual si cerró."""
        ctx = self.ctx
        d_acta = self.entre(p.inicio, min(p.fin, ctx.hoy))
        cliente = p.client_name or "uso interno"
        enl = [("project", p.id)] + ([("client", p.client_id)] if p.client_id else [])
        fin = min(p.fin, ctx.hoy)
        docs = [
            (f"{p.code} · Especificación de requisitos", "requirements", "docx", "cliente_nda" if p.client_id else "interno",
             cps["02 Análisis y diseño"], self.entre(p.inicio, p.inicio + timedelta(days=40)), None, enl,
             [f"Requisitos funcionales y no funcionales de {p.name}.", "Casos de uso principales y reglas de negocio.",
              f"Validados por el responsable funcional de {cliente}."], None),
            (f"{p.code} · Planificación", "proyecto_plan" if "proyecto_plan" in tipos else "other", "xlsx", "interno", cps["01 Gestión"],
             self.entre(p.inicio, p.inicio + timedelta(days=20)), None, enl, [],
             [["Fase", "Inicio", "Fin"], ["Análisis", f"{p.inicio:%d/%m/%Y}", f"{p.inicio + timedelta(days=30):%d/%m/%Y}"],
              ["Construcción", f"{p.inicio + timedelta(days=31):%d/%m/%Y}", f"{fin - timedelta(days=30):%d/%m/%Y}"],
              ["Pruebas y aceptación", f"{fin - timedelta(days=29):%d/%m/%Y}", f"{fin:%d/%m/%Y}"]]),
            (f"{p.code} · Presentación de arranque", "presentacion", "pptx", "interno", cps["01 Gestión"], p.inicio, None, enl,
             [f"Arranque de {p.name}", "Objetivos y alcance acordados.", "Equipo, roles y forma de trabajo.", "Calendario y próximos pasos."], None),
            (f"{p.code} · Plan de pruebas", "deliverable", "xlsx", "interno", cps["03 Entregables"],
             self.entre(p.inicio + timedelta(days=30), fin), None, enl, [],
             [["Caso", "Resultado esperado", "Estado"]] + [[f"CP-{i:03d}", self.rng.choice(("Se guarda el registro", "Se envía el aviso",
                                                                                             "Se genera el informe", "Se rechaza el dato erróneo")),
                                                            self.rng.choice(("Superado", "Superado", "Fallido", "Pendiente"))] for i in range(1, 9)]),
            (f"{p.code} · Acta de seguimiento {d_acta:%m-%Y}", "meeting_notes", "docx", "interno", cps["04 Actas"],
             d_acta, None, enl,
             ["Asistentes: equipo del proyecto y cliente.", *self.rng.sample(ASUNTOS_ACTA, 2), *self.rng.sample(ACUERDOS, 2)], None),
        ]
        if p.client_id and p.client_id in ficha_cli:
            docs.append((f"Oferta técnica y económica · {p.name}", "proposal", "pdf", "secreto_comercial", ficha_cli[p.client_id]["Ofertas"],
                         p.inicio - timedelta(days=self.rng.randint(20, 60)), r"Ventas|Consultor", enl,
                         [f"Propuesta para {cliente}.", "Entendimiento de la necesidad y solución propuesta.",
                          "Plan, equipo y condiciones económicas.", "Validez de la oferta: 60 días."], None))
            docs.append((f"Contrato · {p.name}", "contract", "pdf", "cliente_nda", ficha_cli[p.client_id]["Contratos"],
                         p.inicio - timedelta(days=self.rng.randint(1, 15)), r"Legal|Ventas", enl,
                         [f"Contrato entre la empresa y {cliente}.", "Objeto, plazo y precio.", "Confidencialidad y protección de datos.",
                          "Firmado por ambas partes."], None))
        if p.status in ("closed", "completed"):
            docs.append((f"{p.code} · Manual de usuario", "deliverable", "docx", "interno", cps["03 Entregables"],
                         self.entre(fin - timedelta(days=30), fin), None, enl,
                         [f"Manual de usuario de {p.name}.", "Acceso y navegación.", "Operaciones habituales paso a paso.", "Preguntas frecuentes."], None))
        return docs

    def _crear_documentos(self, docs) -> None:
        ctx = self.ctx
        documentos, versiones, enlaces, favoritos, etiquetas, enlaces_et = [], [], [], [], [], []
        tipos = dict(self.db.execute(text("SELECT clave, id FROM documentos_tipos WHERE organization_id = :o"),
                                     {"o": ctx.org_id}).all())
        nombres_libres = ["borrador", "firmado", "cliente", "revisar", "plantilla", "final", "anexo", "urgente"]
        ids_libres = {}
        for nombre in nombres_libres:
            ids_libres[nombre] = _uid()
            etiquetas.append(dict(id=ids_libres[nombre], ambito="libre", contexto="documentos", nombre=nombre, is_active=True,
                                  created_by=self.admin, created_at=_dt(ctx.inicio + timedelta(days=60))))
        usados_fav = set()
        bytes_total = ficheros = 0
        con_fichero = set(sorted(range(len(docs)), key=lambda i: docs[i][5], reverse=True)[:MAX_FICHEROS])
        for n_doc, (titulo, tipo, formato, clas, carpeta, fecha, patron, enl, parrafos, tabla) in enumerate(docs):
            fecha = max(min(fecha, ctx.hoy), ctx.inicio)
            did = _uid()
            autor = self.pid(fecha, patron)
            n_vers = self.rng.choice((1, 1, 2, 2, 3, 4))
            fechas = [fecha] + sorted(self.entre(fecha, fecha + timedelta(days=200)) for _ in range(n_vers - 1))
            nombre_fichero = f"{_slug(titulo)[:80]}.{formato}"
            for i, fv in enumerate(fechas, start=1):
                ultima = i == len(fechas)
                if ultima and n_doc in con_fichero:
                    contenido = _fichero(formato, titulo, parrafos or [titulo], tabla)
                    clave, tam = guardar_fichero(ctx, contenido, nombre_fichero, did, i)
                    huella = hashlib.sha256(contenido).hexdigest()
                    bytes_total += tam
                    ficheros += 1
                else:   # versiones anteriores y documentos antiguos: solo metadatos (historial)
                    clave, tam, huella = f"documents/{ctx.org_id}/{did}/v{i}/{uuid.uuid4().hex}.{formato}", None, None
                requiere = tipo in ("politica", "acta_comite", "proyecto_acta_aceptacion")
                versiones.append(dict(id=_uid(), document_id=did, version_num=i, file_key=clave, file_name=nombre_fichero,
                                      file_size=tam, file_mime_type=MIME.get(formato), almacen="documentos",
                                      change_note="Versión inicial" if i == 1 else self.rng.choice(
                                          ("Revisión tras comentarios del cliente", "Corrección de erratas", "Actualización de datos",
                                           "Versión aprobada", "Incorporados los cambios del comité")),
                                      created_by=autor if i == 1 else self.pid(fv, patron), created_at=_dt(fv, 10),
                                      estado="vigente" if ultima else "obsoleto", vigente_desde=_dt(fv, 10),
                                      obsoleto_desde=None if ultima else _dt(fechas[i], 10), huella=huella,
                                      enviada_por=autor if requiere else None,
                                      aprobada_por=self.pid(fv, r"Direcci|Calidad") if requiere else None,
                                      aprobada_en=_dt(fv, 12) if requiere else None))
            requiere = tipo in ("politica", "acta_comite")
            tipo_id = tipos.get(tipo) or tipos.get("other")
            revision = fechas[-1] + timedelta(days=365) if tipo == "politica" else None
            documentos.append(dict(id=did, title=titulo[:500], description=(parrafos[0] if parrafos else titulo)[:1000],
                                   requires_approval=requiere, approval_status="approved" if requiere else None,
                                   approved_by=versiones[-1]["aprobada_por"] if requiere else None,
                                   approved_at=versiones[-1]["aprobada_en"] if requiere else None, is_archived=False,
                                   created_by=autor, updated_by=versiones[-1]["created_by"], created_at=_dt(fecha, 10),
                                   updated_at=_dt(fechas[-1], 10), carpeta_id=carpeta["id"], tipo_id=tipo_id,
                                   metadatos={"subido_por_cliente": None, "proveedor": "local", "av": "clean", "av_en": None,
                                              "dlp": "allowed", "dlp_hallazgos": None, "cuarentena": False, "vista_previa": None,
                                              "vista_previa_estado": "none", "texto": None},
                                   clasificacion=clas, estado_indice="pendiente" if n_doc in con_fichero else "sin_texto",
                                   proxima_revision=revision,
                                   conservar_hasta=(fecha + timedelta(days=3650)) if tipo in ("contract", "informe_financiero", "acta_comite") else None))
            for entidad, eid in enl:
                enlaces.append(dict(id=_uid(), documento_id=did, entidad=entidad, entidad_id=eid, rol=None, created_by=autor,
                                    created_at=_dt(fecha, 10)))
            for nombre in self.rng.sample(nombres_libres, k=self.rng.choice((0, 0, 1, 2))):
                enlaces_et.append(dict(id=_uid(), etiqueta_id=ids_libres[nombre], objeto_tipo="documento", documento_id=did,
                                       created_by=autor, created_at=_dt(fecha, 11)))
            if self.rng.random() < 0.12:
                quien = self.pid(fechas[-1])
                if (quien, did) not in usados_fav:
                    usados_fav.add((quien, did))
                    favoritos.append(dict(id=_uid(), documento_id=did, user_id=quien, created_at=_dt(fechas[-1], 15)))
            self.docs_creados.append({"id": did, "titulo": titulo, "version_id": versiones[-1]["id"], "clasificacion": clas})
        self.ins("documents", documentos)
        self.ins("document_versions", versiones)
        self.ins("documentos_enlaces", enlaces)
        self.ins("documentos_favoritos", favoritos)
        self.ins("etiquetas", etiquetas)
        self.ins("etiquetas_enlaces", enlaces_et)
        print(f"    p64: {ficheros} ficheros en el almacén ({bytes_total // 1024} KB)")

    # ══════════════════════════════════════════════════════════════════════════
    # Preguntas al asistente
    # ══════════════════════════════════════════════════════════════════════════
    def preguntas(self) -> None:
        ctx = self.ctx
        filas = []
        canales = ("pantalla", "pantalla", "nexus", "service_desk", "mcp")
        for _ in range(900):
            d = self.entre(max(ctx.inicio, ctx.hoy - timedelta(days=365 * 3)), ctx.hoy)
            preg, fuente, titulo, resp = self.rng.choice(PREGUNTAS)
            citas = []
            if fuente == "wiki" and titulo in self.wiki_por_titulo:
                citas = [{"n": 1, "fuente": "wiki", "fuente_id": self.wiki_por_titulo[titulo], "titulo": titulo, "version_id": None,
                          "version": None, "pagina": None, "parrafo": self.rng.randint(1, 6), "hoja": None, "segundo": None,
                          "segundo_fin": None, "fragmento_id": None, "clasificacion": "interno", "origen": "texto"}]
            elif fuente == "kb":
                kb = next((v for k, v in self.kb_por_titulo.items() if k.startswith(titulo)), None)
                if kb:
                    citas = [{"n": 1, "fuente": "kb", "fuente_id": kb[0], "titulo": f"{kb[1]} · {titulo}", "version_id": None,
                              "version": None, "pagina": None, "parrafo": 3, "hoja": None, "segundo": None, "segundo_fin": None,
                              "fragmento_id": None, "clasificacion": "publico", "origen": "texto"}]
            if not resp or not citas:
                modo, respuesta, abst = "abstencion", None, True
            else:
                modo, respuesta, abst = self.rng.choice(("generada", "generada", "local", "extractos")), resp, False
            valoracion = None if abst or self.rng.random() < 0.6 else self.rng.choice((1, 1, 1, 1, -1))
            filas.append(dict(id=_uid(), user_id=self.pid(d), canal=self.rng.choice(canales), pregunta=preg,
                              pregunta_huella=hashlib.sha256(preg.strip().lower().encode()).hexdigest(), idioma="es",
                              respuesta=respuesta, citas=citas, modo=modo, abstencion=abst,
                              busqueda=self.rng.choice(("hibrida", "hibrida", "texto")),
                              proveedor=None if modo in ("abstencion", "extractos") else self.rng.choice(("local", "catalogo")),
                              clasificacion_max=citas[0]["clasificacion"] if citas else None, ms=self.rng.randint(180, 4200),
                              valoracion=valoracion,
                              valoracion_comentario=("La respuesta era justo lo que necesitaba." if valoracion == 1 and self.rng.random() < 0.3
                                                     else "No responde a lo que preguntaba." if valoracion == -1 else None),
                              valorada_en=_dt(d, 17) if valoracion else None, created_at=_dt(d, self.rng.randint(8, 19))))
        self.ins("conocimiento_preguntas", filas)


def sembrar(db, ctx) -> dict[str, int]:
    g = _Gen(db, ctx)
    if not g.base.personas:
        return {}
    for paso in (g.plantillas_wiki, g.wikis, g.kb, g.lecciones, g.cuaderno, g.documentos, g.preguntas):
        t0 = time.monotonic()
        paso()
        print(f"    p64.{paso.__name__}: {time.monotonic() - t0:.1f} s")
    return g.r.filas
