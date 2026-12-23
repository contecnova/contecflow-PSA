"""Vigilante: ninguna frase fija en castellano devuelta a la persona fuera del catálogo (30-11-2026).

Regla (docs/GUIA_DE_DISENO.md, «Textos que devuelve el servidor»): todo texto que el servidor
devuelve a una persona sale de `app/services/textos_de_salida*.py` (`texto`, `texto_para`,
`rotulo`) o de un código de error (`app/core/codigos_de_error.py` + `err_srv`), en su idioma.

Es estático y barato: lee el fuente con `ast` (no importa `app`). Heurística:

* **qué cuenta como frase en castellano**: un literal (o la parte fija de un f-string) con
  acentos/ñ/¿/¡, o con dos palabras gramaticales castellanas (de, la, para, con, que...), o con
  una palabra típica de los mensajes (correctamente, eliminado, falta, solicitud...);
* **dónde**: argumentos `detail=`, `message=`, `motivo=`, `reason=`, `title=`, `titulo=`,
  `body=`, `cuerpo=`, `texto=`, `label=`, `error=`, `aviso=`, `recomendacion=`, `resumen=`... y
  esos mismos campos como clave de un diccionario; los argumentos de `HTTPException(...)`,
  `notify_user(...)` y `avisar(...)`; lo que se añade a listas de mensajes para la persona
  (`errores`, `errors`, `issues`, `warnings`, `avisos`, `recommendations`, y desde el 01-12-2026
  `notas` y `parts`); y, desde el 01-12-2026 (cierre del 12d):
  - el texto que devuelve una función con `return "..."` (o un f-string);
  - las **tablas código → etiqueta** escritas a mano: un diccionario de 3 o más entradas con claves
    tipo código (`in_progress`) y, en al menos la mitad, valores que son rótulos en castellano
    (frase, acento o palabra con terminación castellana: «Borrador», «Activo», «Pendiente»...). Las
    tablas por idioma (`{"es": {...}, "en": {...}}`) no cuentan: ya están traducidas.
* **qué no cuenta**: docstrings y comentarios; llamadas a `logger`/`log`/`print`; `summary=` y
  `description=` (documentación de la API para desarrolladores); `detail=` de una llamada que ya
  lleva código (`error`, `error_http`, `error_con_codigo`, `ErrorConCodigo`, `desde_valor` o
  `code=`): la interfaz pinta el código en el idioma de la persona y `detail` es el texto de
  siempre para clientes antiguos de la API.

Cupo 0: cada excepción va en `EXCEPCIONES` (fichero entero) o `EXCEPCIONES_DE_LITERAL`
(fichero + comienzo del literal), siempre con su motivo. Añadir una exige justificarla.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"

# ── Heurística ────────────────────────────────────────────────────────────────

_ACENTO = re.compile(r"[áéíóúñÁÉÍÓÚÑ¿¡]")
_GRAMATICALES = re.compile(r"\b(de|del|la|el|los|las|para|con|que|por|una|sin|hay|se|no|esta|este|su|sus|al|ya|y|"
                           r"en|un|tu|tus|te)\b", re.I)
_VOCABULARIO = re.compile(
    r"\b(correctamente|mensaje|usuario|usuaria|guardad[oa]s?|eliminad[oa]s?|cread[oa]s?|actualizad[oa]s?|"
    r"enviad[oa]s?|borrad[oa]s?|configurad[oa]s?|encontrad[oa]s?|aprobad[oa]s?|rechazad[oa]s?|cancelad[oa]s?|"
    r"completad[oa]s?|asignad[oa]s?|desactivad[oa]s?|activad[oa]s?|restaurad[oa]s?|revocad[oa]s?|"
    r"conectad[oa]s?|procesad[oa]s?|importad[oa]s?|quitad[oa]s?|cerrad[oa]s?|abiert[oa]s?|pendientes?|"
    r"falta|faltan|necesitan?|debe|puede|tiene|solicitud|tarea|proyecto|factura|cliente|empresa|equipo|aviso|nuevo|nueva|"
    r"ninguna?|todos?|todas?|desde|hasta|entre|sobre|tras)\b", re.I)
_IDENTIFICADOR = re.compile(r"[a-z0-9_.:\-/{}%]+")


def es_castellano(texto: str) -> bool:
    t = (texto or "").strip()
    if len(t) < 4 or (" " not in t and not _ACENTO.search(t)):
        return False
    if _IDENTIFICADOR.fullmatch(t):
        return False
    if _ACENTO.search(t):
        return True
    if len(_GRAMATICALES.findall(t)) >= 2 and re.search(r"[A-Za-z]{3,}", t):
        return True
    return bool(_VOCABULARIO.search(t)) and len(t.split()) >= 2


#: Campos con texto para la persona (argumento con nombre o clave de diccionario).
CAMPOS = {"detail", "message", "mensaje", "msg", "motivo", "reason", "texto", "text", "title", "titulo", "body",
          "cuerpo", "recomendacion", "recommendation", "recomendaciones", "resumen", "summary", "action", "accion",
          "why", "porque", "explicacion", "explanation", "narrativa", "narrative", "subject", "asunto", "label",
          "etiqueta", "hint", "pista", "aviso", "warning", "advertencia", "error", "descripcion", "nota", "note",
          "conclusion", "sugerencia", "suggestion", "headline", "insight", "respuesta", "answer", "status_text"}
#: Llamadas cuyos argumentos posicionales llegan a la persona.
LLAMADAS = {"HTTPException", "notify_user", "avisar"}
#: Listas de mensajes para la persona (`errores.append("...")`). 01-12-2026: también las notas que
#: los canales añaden al ticket y las partes de un texto compuesto.
LISTAS = {"errores", "errors", "issues", "warnings", "avisos", "recommendations", "recomendaciones", "dependencies",
          "notas", "parts"}
#: Claves de un diccionario por idioma (sus valores ya son traducciones, no una tabla en castellano).
IDIOMAS = {"es", "en", "zh", "fr", "de", "it", "pt", "pl", "ca", "eu", "gl"}
#: Terminaciones típicas de un rótulo castellano de una sola palabra («Borrador», «Activo», «Pendiente»).
_ROTULO_CASTELLANO = re.compile(r"[A-ZÁÉÍÓÚ][a-záéíóúñ]+(ado|ada|ido|ida|ción|sión|ente|ivo|iva|ero|era|oso|osa|"
                                r"dor|dora|miento|ancia|encia|aje|eza)s?")
#: Llamadas que ya llevan código traducible: su `detail=` es el texto heredado.
CON_CODIGO = {"error", "error_http", "error_con_codigo", "ErrorConCodigo", "desde_valor"}
#: Argumentos con nombre que son documentación para desarrolladores (OpenAPI).
DOCUMENTACION = {"summary", "description"}

# ── Excepciones (con su motivo) ───────────────────────────────────────────────

EXCEPCIONES: dict[str, str] = {
    "app/db/auditoria_inmutable.py": "DDL de PostgreSQL (funciones y disparadores de la auditoría inmutable); sus "
                                     "mensajes son errores de la base para el log, nunca llegan a la persona",
    "app/core/codigos_de_error.py": "es el catálogo de códigos de error (castellano de respaldo del `detail`)",
    "app/core/comprobacion_de_produccion.py": "avisos de arranque para quien despliega (log), no para la persona",
    "app/core/security.py": "el motivo se convierte en código con `codigo_de_politica_de_contrasena`; "
                            "el texto es el `detail` heredado",
    "app/core/validacion.py": "`detail` heredado de un error con código (`CODIGO` + `params`)",
    "app/db/rls.py": "diagnóstico de la base de datos para quien despliega",
    "app/services/bpmn_process_service.py": "XML BPMN (datos técnicos del motor)",
    "app/services/invoice_pdf.py": "tabla propia de 8 idiomas (`ETIQUETAS`) del PDF de factura",
    "app/services/signature_pdf.py": "tabla propia por idioma del certificado de firma",
    "app/services/service_desk/pagina_de_estado_publica.py": "tabla propia por idioma (`TEXTOS`) del widget público",
    "app/services/widget_de_formulario.py": "tabla propia por idioma (`TEXTOS`) del widget público",
    "app/services/formato_regional.py": "instrucción de idioma para el modelo de IA (prompt)",
    "app/services/analitica/pregunta/prompts.py": "prompt del modelo de IA",
    "app/services/analitica/pregunta/contexto.py": "contexto del prompt del modelo de IA",
    "app/services/analitica/pregunta/conversaciones.py": "contexto del prompt del modelo de IA",
    "app/services/ai_chat/tool_execution/prompt.py": "prompt del modelo de IA",
    "app/services/ai_chat/core_service.py": "prompt del modelo de IA",
    "app/services/conocimiento/preguntar.py": "prompt del modelo de IA",
    "app/services/catalogos_de_fabrica.py": "motivo del contexto de sistema (auditoría interna)",
    "app/services/certificaciones/catalogo.py": "validación del catálogo YAML del repositorio (para desarrolladores)",
    "app/services/auditorias/catalogo.py": "validación del catálogo YAML del repositorio (para desarrolladores)",
    "app/services/formularios/biblioteca.py": "validación de la biblioteca YAML del repositorio (para desarrolladores)",
    "app/services/ticket_a_pr/motor.py": "motor simulado de pruebas (no llega a ninguna persona)",
    # La interfaz pinta el código (`alm_uso.err_fuente.<código>`); `mensaje` es solo el respaldo.
    "app/services/alm_uso/proveedores/google.py": "avisos con `codigo` que traduce la interfaz",
    "app/services/alm_uso/proveedores/internos.py": "avisos con `codigo` que traduce la interfaz",
    "app/services/alm_uso/proveedores/jamf.py": "avisos con `codigo` que traduce la interfaz",
    "app/services/alm_uso/proveedores/microsoft.py": "avisos con `codigo` que traduce la interfaz",
    "app/services/alm_uso/proveedores/okta.py": "avisos con `codigo` que traduce la interfaz",
    # Catálogos con clave que la interfaz traduce (`pol.dominio_*`, `pol.campo_*`, `cuaderno.tag_*`).
    "app/services/politicas/dominios/catalogo.py": "etiqueta del dominio: la interfaz la traduce por clave",
    "app/services/cuaderno/config.py": "etiquetas de fábrica: la interfaz las traduce por `key` (`cuaderno.tag_*`)",
    # 01-12-2026 (cierre del 12d): el contenido de ejemplo que se copia a la empresa (políticas de gastos y
    # licencias, regla de ausencias, biblioteca de demanda) ya sale del catálogo en el idioma de la empresa:
    # sus cuatro excepciones «PENDIENTE» se retiraron.
    # Documentación para desarrolladores y auditores técnicos (no llega a la interfaz).
    "app/core/procesos_de_modulo.py": "documentación de qué proceso de BPM cubre cada módulo (para desarrolladores)",
    "app/db/empresa_obligatoria.py": "documentación de por qué cada tabla admite filas sin empresa (para desarrolladores)",
    "app/services/rgpd_cobertura.py": "motivo técnico de la cobertura RGPD de cada tabla (lo comprueba un test; "
                                      "para el auditor técnico)",
    # Prompts del modelo de IA.
    "app/services/cuaderno/ia.py": "instrucciones del modelo de IA (prompt)",
    # 10-12-2026 (punto 62 de la lista): prompts nuevos (visión, punto 50; PIR con IA, 09-12-2026) y el ejecutor de
    # actualizaciones del anfitrión (punto 53), que corre sin la aplicación ni su catálogo de textos.
    "app/services/conocimiento/vision.py": "instrucción del modelo de visión (prompt)",
    "app/services/pir/ia.py": "contexto del prompt del modelo de IA (el cambio o proyecto de origen)",
    "app/services/actualizaciones/ejecutor.py": "diario técnico del ejecutor del anfitrión (solo biblioteca estándar, sin catálogo de textos)",
    "app/services/analitica/pregunta/verificacion.py": "fallos explicados al modelo de IA (prompt)",
}
#: (fichero, comienzo del literal) -> motivo.
EXCEPCIONES_DE_LITERAL: dict[tuple[str, str], str] = {
    ("app/services/approval_engine/timeouts.py", "Escalado automáticamente"):
        "prefijo de las notas guardadas antes del 30-11-2026 (se compara, no se muestra)",
    ("app/services/proveedores/grc.py", "subcontractors con data_access"):
        "descripción técnica de la fuente de la evidencia (para el auditor técnico)",
    ("app/services/proveedores/grc.py", "supplier_documents caducados"):
        "descripción técnica de la fuente de la evidencia (para el auditor técnico)",
    ("app/services/service_desk/inbound_mail.py", "ya procesado"):
        "motivo interno del procesado de un correo entrante (estado de la máquina, no se muestra)",
    ("app/services/service_desk/inbound_mail.py", "sin remitente"):
        "motivo interno del procesado de un correo entrante (estado de la máquina, no se muestra)",
    ("app/services/service_desk/inbound_mail.py", "sin empresa destinataria"):
        "motivo interno del procesado de un correo entrante (estado de la máquina, no se muestra)",
    # 01-12-2026: los `return` de texto que el vigilante mira desde el cierre del 12d.
    ("app/services/service_desk/inbound_mail.py", "respuesta automática"):
        "motivo interno del procesado de un correo entrante (estado de la máquina, no se muestra)",
    ("app/services/service_desk/inbound_mail.py", "envío masivo"):
        "motivo interno del procesado de un correo entrante (estado de la máquina, no se muestra)",
    ("app/services/service_desk/inbound_mail.py", "remitente automático"):
        "motivo interno del procesado de un correo entrante (estado de la máquina, no se muestra)",
    ("app/services/service_desk/inbound_mail.py", "verificación de identificador"):
        "motivo interno del procesado de un correo entrante (estado de la máquina, no se muestra)",
    ("app/services/documents_service.py", "\nArchivo: "):
        "descripción técnica de una imagen que entra al resumen con IA del documento (entrada del modelo)",
    ("app/services/politicas/dominios/licencias.py", "Licencias (recuperación)"):
        "etiqueta del dominio: la interfaz la traduce por clave (`pol.dominio_licencias`); es el respaldo",
    # `parts` del perfil semántico: texto que solo lee el modelo de embeddings (nunca una persona).
    ("app/services/semantic_classifier.py", "Ticket resuelto: "):
        "perfil semántico de una persona para el modelo de embeddings (no se muestra)",
    ("app/services/semantic_classifier.py", "Tarea completada: "):
        "perfil semántico de una persona para el modelo de embeddings (no se muestra)",
    ("app/services/semantic_engine_service.py", "Ticket resuelto: "):
        "perfil semántico de una persona para el modelo de embeddings (no se muestra)",
    ("app/services/semantic_engine_service.py", "Tarea completada: "):
        "perfil semántico de una persona para el modelo de embeddings (no se muestra)",
}
#: Tablas código → etiqueta en castellano que se quedan, (fichero, primera clave) -> motivo.
EXCEPCIONES_DE_TABLA: dict[tuple[str, str], str] = {
    ("app/services/conectores_marketplace/proveedores/netsuite.py", "cliente"):
        "consultas SuiteQL que se mandan a NetSuite (conectores del marketplace), no textos para la persona",
    ("app/services/ai_provider_service/rutas.py", "nexusassist"):
        "nombre de cada función de IA: la interfaz lo traduce por clave (`ia_hub.modulo_<clave>`); es el respaldo",
    ("app/core/permisos_de_proyecto.py", "project_level_none"):
        "`detail` heredado de un error con código (`permiso_proyecto_denegado` + `motivo`)",
    ("app/core/abac_registry.py", "/api/v1/client-errors"):
        "motivo de cada prefijo fuera de ABAC (documentación que exige un test; para desarrolladores)",
    ("app/core/grc_catalog.py", "/api/v1/auth"):
        "motivo de cada prefijo fuera de la matriz GRC (documentación que exige un test; para desarrolladores)",
    ("app/worker.py", "app.worker.run_scheduled_rotation"):
        "motivo de cada tarea de plataforma sin empresa (documentación del contexto de sistema)",
    ("app/worker.py", "app.worker.deliver_webhook"):
        "de dónde sale la empresa de cada tarea por sujeto (documentación del contexto de tenant; para desarrolladores)",
    ("app/services/semantic_classifier.py", "basic"):
        "nivel de habilidad dentro del perfil semántico para el modelo de embeddings (no se muestra)",
}

_EXCLUIDOS_DE_RAIZ = ("app/services/textos_de_salida", "app/db/seed", "app/alembic")


# ── Recorrido ─────────────────────────────────────────────────────────────────

def _nombre(f: ast.expr) -> str:
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return ""


def _textos(n: ast.AST):
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        yield n.value
    elif isinstance(n, ast.JoinedStr):
        yield "".join(v.value for v in n.values if isinstance(v, ast.Constant))
    elif isinstance(n, ast.BinOp):
        yield from _textos(n.left)
        yield from _textos(n.right)
    elif isinstance(n, ast.IfExp):
        yield from _textos(n.body)
        yield from _textos(n.orelse)
    elif isinstance(n, ast.BoolOp):
        for v in n.values:
            yield from _textos(v)
    elif isinstance(n, (ast.List, ast.Tuple)):
        for v in n.elts:
            yield from _textos(v)


def _es_log(llamada: ast.Call) -> bool:
    f = llamada.func
    if isinstance(f, ast.Name) and f.id == "print":
        return True
    return isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in (
        "logger", "log", "logging", "_log", "_logger", "LOG")


def _rotulo_castellano(texto: str) -> bool:
    t = (texto or "").strip()
    return es_castellano(t) or bool(_ACENTO.search(t)) or bool(_ROTULO_CASTELLANO.fullmatch(t))


def _es_tabla_de_rotulos(n: ast.Dict) -> bool:
    """`{código: "Rótulo"}` con 3 o más entradas y al menos la mitad de rótulos castellanos."""
    if len(n.keys) < 3:
        return False
    claves = [k.value for k in n.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
    valores = [v.value for v in n.values if isinstance(v, ast.Constant) and isinstance(v.value, str)]
    if len(claves) != len(n.keys) or len(valores) != len(n.values) or set(claves) <= IDIOMAS:
        return False
    if not all(_IDENTIFICADOR.fullmatch(c) for c in claves):
        return False
    return sum(1 for v in valores if _rotulo_castellano(v)) * 2 >= len(valores)


def hallazgos(rel: str, fuente: str) -> list[tuple[int, str, str]]:
    """(línea, contexto, literal) de cada frase castellana devuelta a la persona en `fuente`."""
    try:
        arbol = ast.parse(fuente)
    except SyntaxError:
        return [(0, "sintaxis", "el fichero no se puede leer")]
    salida = []

    def anotar(nodo, contexto, valor):
        for t in _textos(valor):
            if es_castellano(t):
                salida.append((getattr(nodo, "lineno", 0), contexto, t))

    # Diccionarios dentro del valor de un idioma (`{"es": {"estado": {...}}}`): ya traducidos, no son tabla.
    por_idioma = set()
    for n in ast.walk(arbol):
        if isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values, strict=False):
                if isinstance(k, ast.Constant) and k.value in IDIOMAS and isinstance(v, ast.Dict):
                    por_idioma.update(id(d) for d in ast.walk(v) if isinstance(d, ast.Dict))

    for n in ast.walk(arbol):
        if isinstance(n, ast.Return) and n.value is not None:
            anotar(n, "return", n.value)
        if isinstance(n, ast.Dict) and id(n) not in por_idioma and _es_tabla_de_rotulos(n):
            primera = n.keys[0].value
            if (rel, primera) not in EXCEPCIONES_DE_TABLA:
                salida.append((n.lineno, "tabla código→etiqueta", f"{primera}: {n.values[0].value}"))
        if isinstance(n, ast.Call):
            if _es_log(n):
                continue
            nombre = _nombre(n.func)
            con_codigo = nombre in CON_CODIGO or any(k.arg == "code" for k in n.keywords)
            for kw in n.keywords:
                if kw.arg in DOCUMENTACION or (kw.arg == "detail" and con_codigo):
                    continue
                if kw.arg in CAMPOS:
                    anotar(n, f"{nombre}({kw.arg}=)", kw.value)
            if nombre in LLAMADAS and not (nombre == "HTTPException" and con_codigo):
                for a in n.args:
                    anotar(n, f"{nombre}()", a)
            if (nombre == "append" and isinstance(n.func, ast.Attribute)
                    and isinstance(n.func.value, ast.Name) and n.func.value.id in LISTAS):
                for a in n.args:
                    anotar(n, f"{n.func.value.id}.append()", a)
        elif isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values, strict=False):
                if isinstance(k, ast.Constant) and k.value in CAMPOS and v is not None:
                    anotar(v, f"{{{k.value!r}: ...}}", v)
    return salida


def _exceptuado(rel: str, literal: str) -> bool:
    if rel in EXCEPCIONES:
        return True
    return any(rel == f and literal.startswith(p) for (f, p) in EXCEPCIONES_DE_LITERAL)


def test_ninguna_excepcion_queda_pendiente():
    """01-12-2026 (cierre del 12d): no queda ninguna excepción «PENDIENTE»; cada una dice por qué se queda."""
    fuente = Path(__file__).read_text(encoding="utf-8")
    inicio = fuente.index("EXCEPCIONES: dict")
    fin = fuente.index("_EXCLUIDOS_DE_RAIZ =")
    assert "PENDIENTE" not in fuente[inicio:fin].upper().replace("«PENDIENTE»", "")
    for (rel, _), motivo in EXCEPCIONES_DE_TABLA.items():
        assert (RAIZ / rel).exists() and motivo.strip(), rel


def test_la_heuristica_ve_las_tablas_y_los_return():
    fuente = (
        "ESTADOS = {'draft': 'Borrador', 'active': 'Activo', 'pending': 'Pendiente'}\n"
        "POR_IDIOMA = {'es': {'a': 'Borrador', 'b': 'Activo', 'c': 'Pendiente'}, 'en': {'a': 'Draft'}}\n"
        "JIRA = {'highest': 'Highest', 'high': 'High', 'medium': 'Medium'}\n"
        "def f():\n"
        "    return 'Cliente externo sin nombre'\n"
        "def g(notas):\n"
        "    notas.append(f'[adjunto rechazado: {1}]')\n"
    )
    h = hallazgos("app/services/x.py", fuente)
    contextos = [c for _, c, _ in h]
    assert contextos.count("tabla código→etiqueta") == 1          # la de castellano; ni la por idioma ni la de Jira
    assert "return" in contextos and "notas.append()" in contextos


def _medir() -> list[str]:
    malos = []
    for p in sorted(APP.rglob("*.py")):
        rel = p.relative_to(RAIZ).as_posix()
        if rel.startswith(_EXCLUIDOS_DE_RAIZ):
            continue
        for linea, contexto, literal in hallazgos(rel, p.read_text(encoding="utf-8")):
            if not _exceptuado(rel, literal):
                malos.append(f"{rel}:{linea} {contexto} {literal[:90]!r}")
    return malos


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_ninguna_frase_fija_en_castellano_devuelta_a_la_persona():
    malos = _medir()
    assert not malos, (
        "Frases fijas en castellano que llegan a la persona (cupo 0). Pásalas al catálogo "
        "(`app/services/textos_de_salida_respuestas.py` o el bloque de su módulo) y usa `texto(clave)` "
        "(idioma de la petición), `texto_para(db, clave, user_id=...)` (idioma del destinatario) o un "
        "código de error. Si de verdad no llega a nadie, añádela a EXCEPCIONES con su motivo:\n"
        + "\n".join(malos))


def test_cada_excepcion_existe_y_tiene_motivo():
    for rel, motivo in EXCEPCIONES.items():
        assert (RAIZ / rel).exists(), f"excepción de un fichero que ya no existe: {rel}"
        assert motivo.strip(), rel
    for (rel, _), motivo in EXCEPCIONES_DE_LITERAL.items():
        assert (RAIZ / rel).exists(), f"excepción de un fichero que ya no existe: {rel}"
        assert motivo.strip(), rel


def test_la_heuristica_reconoce_frases_y_respeta_lo_que_no_cuenta():
    fuente = (
        "from fastapi import HTTPException\n"
        "def a(db, uid):\n"
        "    notify_user(db, uid, 'system', 'Tu ausencia está aprobada')\n"
        "    return {'message': 'Cliente eliminado correctamente'}\n"
        "def b():\n"
        "    raise error(404, 'no_encontrado', detail='Proyecto no encontrado', que='proyecto')\n"
        "def c():\n"
        "    logger.info('Se ha procesado la cola de la empresa')\n"
        "    return {'message': texto('ok.cliente_eliminado'), 'status': 'in_progress'}\n"
        "def d(errores):\n"
        "    errores.append(f'la regla {1} necesita nombre')\n"
    )
    h = hallazgos("app/services/x.py", fuente)
    textos = [t for _, _, t in h]
    assert "Tu ausencia está aprobada" in textos
    assert "Cliente eliminado correctamente" in textos
    assert any("necesita nombre" in t for t in textos)
    assert not any("Proyecto no encontrado" in t for t in textos)     # detail de un error con código
    assert not any("procesado la cola" in t for t in textos)          # log
    assert not es_castellano("in_progress") and not es_castellano("alm.chk.charger")
    assert es_castellano("Sesión cerrada") and es_castellano("Mensaje enviado a Slack correctamente")


def test_las_claves_nuevas_tienen_los_tres_idiomas_y_los_mismos_datos():
    """El bloque `textos_de_salida_respuestas` (leído del fuente): es/en/zh en cada clave, mismos `{datos}`."""
    fuente = (APP / "services" / "textos_de_salida_respuestas.py").read_text(encoding="utf-8")
    arbol = ast.parse(fuente)
    tabla = next(n.value for n in arbol.body if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", "") ==
                 "TEXTOS_RESPUESTAS")
    vistas = set()
    for k, v in zip(tabla.keys, tabla.values, strict=False):
        clave = k.value
        assert clave not in vistas, f"clave repetida: {clave}"
        vistas.add(clave)
        variantes = {ik.value: iv.value for ik, iv in zip(v.keys, v.values, strict=False)}
        for idioma in ("es", "en", "zh"):
            assert (variantes.get(idioma) or "").strip(), (clave, idioma)
        datos = {i: sorted(set(re.findall(r"\{(\w+)\}", t))) for i, t in variantes.items()}
        assert len({tuple(d) for d in datos.values()}) == 1, (clave, datos)
    portal = [c for c in vistas if c.startswith(("portal.", "sesion.", "correo.restablecer.", "sms.", "chat.aviso.",
                                                 "ia.sin_proveedor"))]
    for clave in portal:
        v = next(vv for kk, vv in zip(tabla.keys, tabla.values, strict=False) if kk.value == clave)
        idiomas = {ik.value for ik in v.keys}
        assert {"es", "en", "zh", "fr", "de", "it", "pt", "pl"} <= idiomas, (clave, idiomas)


def test_las_claves_del_bloque_no_pisan_otras_del_catalogo():
    """Ninguna clave de `textos_de_salida_respuestas` existe ya en otro bloque de `textos_de_salida*`."""
    def claves(ruta: Path) -> set[str]:
        salida = set()
        for n in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Dict):
                for k, v in zip(n.keys, n.values, strict=False):
                    if isinstance(k, ast.Constant) and isinstance(k.value, str) and isinstance(v, ast.Dict) \
                            and any(isinstance(ik, ast.Constant) and ik.value == "es" for ik in v.keys):
                        salida.add(k.value)
        return salida
    propias = claves(APP / "services" / "textos_de_salida_respuestas.py")
    for otra in sorted((APP / "services").glob("textos_de_salida*.py")):
        if otra.name == "textos_de_salida_respuestas.py":
            continue
        pisadas = propias & claves(otra)
        assert not pisadas, f"{otra.name} ya define {sorted(pisadas)}"


def test_el_idioma_de_la_peticion_llega_al_catalogo():
    """`texto(clave)` sin idioma responde en el de la petición (middleware `IdiomaDeLaPeticionMiddleware`)."""
    from app.core import idioma_de_la_peticion as idp
    from app.services.textos_de_salida import texto
    marca = idp.fijar("zh")
    try:
        assert texto("ok.cliente_eliminado") == "客户已删除"
    finally:
        idp.restaurar(marca)
    assert texto("ok.cliente_eliminado", "en") == "Client deleted"
    assert idp._de_las_cabeceras([(b"x-idioma", b"en")]) == "en"
    assert idp._de_las_cabeceras([(b"accept-language", b"zh-CN,zh;q=0.9")]) == "zh"
    assert idp._de_las_cabeceras([]) is None
