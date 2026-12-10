"""Vigilante de la salida: nada técnico llega a la persona (docs/MOTOR_ANALITICO.md §18).

Fallo de origen (30-11-2026): «Ana Torres ha imputado 66.2 horas al proyecto
9a9ae322-…» y una aclaración que decía «La vista `ana_v_personas` contiene una columna
`rol`… Considerar "Interno" a los roles X, Y, Z (por favor, especifica)». El usuario habla
de proyectos, clientes y personas por su código y nombre, y de datos por sus etiquetas de
negocio; nunca ve un id, una vista, una tabla ni una columna técnica.

La primera defensa está antes (las vistas exponen código y nombre, el compilador devuelve
las dimensiones-id por sus columnas `legibles`, los prompts lo prohíben). Esto es la
última, y no depende de que el modelo se porte bien:

- **Tabla** (`presentar`): cada columna técnica (un id del catálogo: el `id` de una entidad
  o el origen de una relación n:1, o una columna cuyos valores son UUID) se SUSTITUYE por
  la etiqueta de la fila a la que apunta (código · nombre), leída por el camino de la
  política (empresa, alcance de la persona y sensibilidad de columnas: lo que no puede ver
  sale como seudónimo «Persona 1»); si no se sabe a qué apunta, se ESCONDE. Cada columna
  lleva su etiqueta de negocio (`etiquetas`), los códigos del `value_map` salen con su
  etiqueta y las unidades del catálogo (h, %) van en la cabecera.
- **Texto** (`vigilar_texto`): UUID → su etiqueta (si no se conoce, el flujo usa el texto
  determinista); vistas `ana_v_*` → etiqueta de la entidad; columnas y tablas técnicas →
  etiqueta de negocio.
- **Aclaración** (`vigilar_aclaracion`): lo mismo en el motivo, las dudas y las opciones;
  las opciones de marcador («X, Y, Z», «(por favor, especifica)», «…») se quitan y, si la
  duda habla de una columna con códigos, las opciones salen de su `value_map` (valores
  reales). Sin dudas útiles no se repregunta.

Todo es-en-zh; nada escrito a mano por entidad: sale del catálogo semántico de la empresa.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Optional
from app.services.formato_regional import IDIOMA_DE_RESPALDO, idioma_en_curso

logger = logging.getLogger("contecflow.analitica")

#: UUID en cualquier parte de un texto o como valor.
UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_UUID_EXACTO = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_VISTA = re.compile(r"\bana_v_[A-Za-z0-9_]+\b")
_ENTRE_COMILLAS = re.compile(r"`([^`\n]{1,80})`")
_SNAKE = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
#: Opciones que son marcadores, no valores reales.
_MARCADOR = re.compile(
    r"\b[XYZ]\b(?:\s*,\s*\b[XYZ]\b)+"                       # X, Y, Z
    r"|\(\s*(?:por favor|please|请)[^)]*\)"                  # (por favor, especifica)
    r"|\b(?:especifica|especificar|indica cu[aá]les|specify|which ones)\b|请说明|请指定"
    r"|\.\.\.|…|<[^>]{1,40}>|\[[^\]]{1,40}\]",
    re.IGNORECASE)
_ID_SEGURO = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
#: Columnas que pone el propio motor (no el catálogo): «¿por qué ha cambiado?» y las métricas calculadas.
_COLUMNAS_DEL_SISTEMA = ("periodo_a", "periodo_b", "diferencia", "aporte_pct", "total", "etiqueta", "valor")
_MAX_IDS = 1000

_TEXTOS = {
    "es": {"periodo": "Periodo", "oculto": "identificador oculto", "historico": "todo el histórico disponible",
           "del_al": "del {a} al {b}", "desde": "desde el {a}", "hasta": "hasta el {b}", "entre": "entre el {a} y el {b}",
           "aviso_oculta": "Se ha ocultado una columna técnica sin nombre legible.",
           "aviso_seudonimo": "Algunas filas se muestran con un seudónimo: no tienes acceso a su nombre.",
           "aviso_texto": "El texto se ha corregido para no mostrar identificadores técnicos.",
           "col_periodo_a": "Periodo A", "col_periodo_b": "Periodo B", "col_diferencia": "Diferencia",
           "col_aporte_pct": "Aporte (%)", "col_total": "Total", "col_etiqueta": "Concepto", "col_valor": "Valor", "col_metrica": "Métrica"},
    "en": {"periodo": "Period", "oculto": "hidden identifier", "historico": "all available history",
           "del_al": "from {a} to {b}", "desde": "since {a}", "hasta": "until {b}", "entre": "between {a} and {b}",
           "aviso_oculta": "A technical column without a readable name has been hidden.",
           "aviso_seudonimo": "Some rows are shown with a pseudonym: you do not have access to their name.",
           "aviso_texto": "The text has been corrected so that no technical identifiers are shown.",
           "col_periodo_a": "Period A", "col_periodo_b": "Period B", "col_diferencia": "Difference",
           "col_aporte_pct": "Contribution (%)", "col_total": "Total", "col_etiqueta": "Item", "col_valor": "Value", "col_metrica": "Metric"},
    "zh": {"periodo": "期间", "oculto": "已隐藏的标识符", "historico": "全部可用历史",
           "del_al": "{a} 至 {b}", "desde": "自 {a} 起", "hasta": "截至 {b}", "entre": "{a} 至 {b} 之间",
           "aviso_oculta": "已隐藏一个没有可读名称的技术列。",
           "aviso_seudonimo": "部分行以化名显示：您无权查看其名称。",
           "aviso_texto": "文本已更正，不显示技术标识符。",
           "col_periodo_a": "期间 A", "col_periodo_b": "期间 B", "col_diferencia": "差额",
           "col_aporte_pct": "贡献 (%)", "col_total": "合计", "col_etiqueta": "项目", "col_valor": "数值", "col_metrica": "指标"},
}


def t(idioma: str, clave: str, **datos: Any) -> str:
    textos = _TEXTOS.get(idioma) or _TEXTOS[IDIOMA_DE_RESPALDO]
    try:
        return textos[clave].format(**datos)
    except (KeyError, ValueError):
        return textos.get(clave, clave)


# ── Catálogo de etiquetas ────────────────────────────────────────────────────

@dataclass
class Catalogo:
    """Etiquetas de negocio de la empresa en un idioma (sale de `analitica_entidades/columnas/metricas`)."""
    idioma: str = field(default_factory=idioma_en_curso)  # PENDIENTE 64: sin idioma, la cadena
    #: clave de entidad -> {"etiqueta", "vista"}
    entidades: dict = field(default_factory=dict)
    #: (entidad, columna) -> {"etiqueta", "unidad", "value_map": {código: etiqueta}}
    columnas: dict = field(default_factory=dict)
    #: clave de métrica -> {"etiqueta", "expresion", "entidad_base"}
    metricas: dict = field(default_factory=dict)
    #: tablas base de la semilla (`users`, `imputations`…) -> clave de entidad
    tablas: dict = field(default_factory=dict)
    esquema: Any = None

    def etiqueta_de_entidad(self, clave: str) -> str:
        return (self.entidades.get(clave) or {}).get("etiqueta") or _humanizar(clave)

    def por_vista(self, vista: str) -> Optional[str]:
        vista = (vista or "").lower()
        return next((k for k, e in self.entidades.items() if (e.get("vista") or "").lower() == vista), None)

    def etiqueta_de_destino(self, destino: str, base: Optional[str] = None) -> str:
        """Cómo se llama una fila de `destino` vista desde quien apunta a ella («Proyecto», «Persona»).

        La relación desde `base` primero; después, por orden (determinista).
        """
        relaciones = [r for r in (getattr(self.esquema, "relaciones", ()) or ()) if r.destino == destino]
        relaciones.sort(key=lambda r: (r.origen != base, r.origen, r.columna_origen))
        for r in relaciones:
            col = self.columnas.get((r.origen, r.columna_origen.lower()))
            if col and col.get("etiqueta"):
                return col["etiqueta"]
        return self.etiqueta_de_entidad(destino)

    def columna_por_nombre(self, nombre: str, base: Optional[str] = None) -> Optional[tuple[str, str]]:
        """(entidad, columna) de un nombre de columna del resultado: `<entidad>_<columna>`, de la base o único."""
        n = (nombre or "").lower()
        for (e, c) in self.columnas:
            if n == f"{e}_{c}":
                return (e, c)
        if base and (base, n) in self.columnas:
            return (base, n)
        candidatos = sorted((e, c) for (e, c) in self.columnas if c == n)
        if len(candidatos) == 1:
            return candidatos[0]
        # La misma columna CON CÓDIGOS en varias entidades, con la misma etiqueta y los mismos códigos (p. ej.
        # `tipo_personal`). Nunca un id ni una columna genérica (`nombre`, `codigo`): no dicen de qué entidad son.
        if candidatos and n != "id" and not n.endswith("_id"):
            firmas = {(self.columnas[x]["etiqueta"], tuple(sorted((self.columnas[x].get("value_map") or {}).items())))
                      for x in candidatos}
            if len(firmas) == 1 and next(iter(firmas))[1]:
                return candidatos[0]
        return None


#: Alias de agregado que pone el SQL libre (`total_horas`, `horas_totales`, `suma_coste`…): prefijo o sufijo.
#: Solo sumas: una media o un máximo NO se etiqueta como la columna (diría otra cosa).
_AGREGADO = re.compile(r"^(?:total|totales|suma|sum)_(.+)$|^(.+?)_(?:total|totales|suma|sum|sumadas|imputadas)$")
_SUMA = re.compile(r"^(?:total|totales|suma|sum)_|_(?:total|totales|suma|sum|sumadas|imputadas)$")


def columna_agregada(cat: "Catalogo", nombre: str, base: Optional[str] = None) -> Optional[tuple[str, str]]:
    """(entidad, columna) del catálogo que agrega un alias del SQL libre («total_horas» → horas); None si no."""
    m = _AGREGADO.match((nombre or "").lower())
    if not m:
        return None
    resto = m.group(1) or m.group(2)
    par = cat.columna_por_nombre(resto, base)
    if par is not None:
        return par
    # La misma columna en varias entidades con la misma etiqueta y unidad (p. ej. `horas`): sirve cualquiera.
    candidatos = sorted(k for k in cat.columnas if k[1] == resto)
    firmas = {(cat.columnas[k]["etiqueta"], cat.columnas[k].get("unidad")) for k in candidatos}
    return candidatos[0] if candidatos and len(firmas) == 1 else None


def _humanizar(nombre: str) -> str:
    limpio = re.sub(r"[_\s]+", " ", str(nombre or "")).strip()
    return limpio[:1].upper() + limpio[1:] if limpio else ""


def catalogo(db, org: str, idioma: str, esquema=None, metricas: Optional[list] = None) -> Catalogo:
    """El catálogo de etiquetas de la empresa. Nunca lanza: sin catálogo, se humanizan los nombres."""
    from app.services.analitica.ajustes import cargar, texto
    cat = Catalogo(idioma=idioma, esquema=esquema)
    try:
        from app.models.analitica import AnaliticaColumna, AnaliticaEntidad
        # Punto 41 (09-12-2026, caso 3 de RENDIMIENTO): las filas que ya leyó `esquema_de` en esta petición.
        filas_e = getattr(esquema, "filas_entidades", ()) if esquema is not None else ()
        entidades = list(filas_e) if filas_e else \
            db.query(AnaliticaEntidad).filter(AnaliticaEntidad.organization_id == org).all()
        por_id = {}
        for e in entidades:
            cat.entidades[e.clave] = {"etiqueta": texto(e.etiqueta_i18n, idioma) or _humanizar(e.clave),
                                      "vista": e.vista}
            por_id[e.id] = e.clave
        filas_c = getattr(esquema, "filas_columnas", ()) if filas_e else ()
        for c in (filas_c or db.query(AnaliticaColumna).filter(AnaliticaColumna.organization_id == org)):
            clave = por_id.get(c.entidad_id)
            if clave is None:
                continue
            mapa = cargar(c.value_map, {}) or {}
            cat.columnas[(clave, c.columna.lower())] = {
                "etiqueta": texto(c.etiqueta_i18n, idioma) or _humanizar(c.columna), "unidad": c.unidad,
                "value_map": {str(k): (texto(v, idioma) if isinstance(v, dict) else str(v)) for k, v in mapa.items()}}
        from app.services.analitica.catalogo.vistas import semilla
        for e in semilla("entidades").get("entidades") or []:
            if e.get("tabla"):
                cat.tablas[str(e["tabla"]).lower()] = e["clave"]
    except Exception:  # noqa: BLE001  sin catálogo se sigue: los nombres se humanizan
        logger.warning("analitica: no se pudo leer el catálogo de etiquetas", exc_info=True)
    for m in metricas or []:
        cat.metricas[m.clave] = {"etiqueta": texto(m.etiqueta_i18n, idioma) or _humanizar(m.clave),
                                 "expresion": m.expresion or "", "entidad_base": m.entidad_base}
    return cat


def catalogo_desde_semilla(idioma: Optional[str] = None, metricas: Optional[list] = None) -> Catalogo:
    """El catálogo de la semilla de producto tal cual (sin base de datos: ensayo y pruebas)."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.services.analitica.ajustes import texto
    from app.services.analitica.catalogo.esquema import desde_semilla
    from app.services.analitica.catalogo.vistas import nombre_de_vista, semilla
    datos = semilla("entidades")
    cat = Catalogo(idioma=idioma, esquema=desde_semilla(datos))
    for e in datos.get("entidades") or []:
        cat.entidades[e["clave"]] = {"etiqueta": texto(e.get("etiqueta") or {}, idioma) or _humanizar(e["clave"]),
                                     "vista": nombre_de_vista(e["clave"])}
        if e.get("tabla"):
            cat.tablas[str(e["tabla"]).lower()] = e["clave"]
        for c in e.get("columnas") or []:
            mapa = c.get("value_map") or {}
            cat.columnas[(e["clave"], c["columna"].lower())] = {
                "etiqueta": texto(c.get("etiqueta") or {}, idioma) or _humanizar(c["columna"]),
                "unidad": c.get("unidad"),
                "value_map": {str(k): (texto(v, idioma) if isinstance(v, dict) else str(v)) for k, v in mapa.items()}}
    for m in metricas or []:
        cat.metricas[m["clave"]] = {"etiqueta": texto(m.get("etiqueta") or {}, idioma) or _humanizar(m["clave"]),
                                    "expresion": m.get("expresion") or "", "entidad_base": m.get("entidad_base")}
    return cat


# ── Tabla ────────────────────────────────────────────────────────────────────

@dataclass
class Presentacion:
    columnas: list
    filas: list
    #: columna -> etiqueta de negocio (cabecera de la tabla y del gráfico)
    etiquetas: dict = field(default_factory=dict)
    #: columna -> unidad del catálogo (h, %, moneda…)
    unidades: dict = field(default_factory=dict)
    #: id técnico -> etiqueta con que se ha sustituido (para corregir el texto)
    ids: dict = field(default_factory=dict)
    #: columna numérica sumable -> total de las filas devueltas
    totales: dict = field(default_factory=dict)
    ocultas: list = field(default_factory=list)
    avisos: list = field(default_factory=list)


def _parece_uuid(valores: list) -> bool:
    no_nulos = [v for v in valores if v is not None and v != ""]
    if not no_nulos:
        return False
    uuids = sum(1 for v in no_nulos if isinstance(v, str) and _UUID_EXACTO.match(v.strip()))
    return uuids * 2 >= len(no_nulos)


def destino_de_columna(cat: Catalogo, nombre: str, base: Optional[str] = None):
    """(es_tecnica, entidad destino | None) de una columna del resultado."""
    esquema = cat.esquema
    n = (nombre or "").lower()
    par = cat.columna_por_nombre(n, base)
    if par is not None and esquema is not None:
        destino = esquema.destino_de_id(par[0], par[1])
        if destino is not None:
            return True, destino
        return False, None
    if esquema is not None:
        for r in esquema.relaciones:
            origen = r.columna_origen.lower()
            if n == origen or n.endswith("_" + origen):
                return True, esquema.entidad(r.destino)
        for e in esquema.entidades.values():
            if n in (f"{e.clave}_id", f"{e.clave.rstrip('s')}_id"):
                return True, e
    if n == "id" or n.endswith("_id"):
        return True, (esquema.entidad(base) if (esquema is not None and base and n == "id") else None)
    return False, None


def _entidad_por_nombre(cat: Catalogo, nombre: str):
    """La entidad cuyo nombre (singular o plural, o su etiqueta) es el de la columna; None si no hay una sola."""
    if cat.esquema is None:
        return None
    n = (nombre or "").strip().lower()
    hallazgos = [e for e in cat.esquema.entidades.values()
                 if n in (e.clave.lower(), e.clave.lower().rstrip("s"), e.clave.lower()[:-2] if e.clave.endswith("es")
                          else e.clave.lower(), (cat.etiqueta_de_destino(e.clave) or "").lower())]
    return hallazgos[0] if len(hallazgos) == 1 else None


def _resolver(db, ctx, destino, ids: list) -> tuple[dict, bool]:
    """{id: «código · nombre»} por el camino de la política (empresa, alcance y columnas que la persona ve).

    Devuelve (etiquetas, completas). `completas` es False si la persona no puede ver ninguna legible.
    """
    politica = getattr(ctx, "politica", None)
    permitida = politica.vistas.get(destino.vista.lower()) if politica is not None else None
    if permitida is None:
        return {}, False
    visibles = {c.lower() for c in permitida.columnas_visibles}
    legibles = [c for c in destino.legibles if c.lower() in visibles]
    seguros = [i for i in dict.fromkeys(str(x) for x in ids) if _ID_SEGURO.match(i)][:_MAX_IDS]
    if not legibles or not seguros or "id" not in visibles:
        return {}, bool(legibles)
    from app.services.analitica.motor.ejecutar import dialecto_principal
    from app.services.analitica.sql.politica import aplicar
    from app.services.analitica.sql.sesion import ejecutar_principal
    from sqlglot import exp
    # Identificadores del catálogo y valores como literales (`exp.convert`): nada concatenado.
    sql = (exp.select(exp.column("id"), *(exp.column(c) for c in legibles)).from_(destino.vista)
           .where(exp.column("id").isin(*(exp.convert(i) for i in seguros))).sql(dialect="postgres"))
    try:
        seguro = aplicar(sql, politica, lectura="postgres", escritura=dialecto_principal(db))
        lim = ctx.limites
        res = ejecutar_principal(db, seguro.sql, ctx.org, limite=len(seguros) + 1,
                                 tiempo_max_ms=lim.tiempo_max_ms, coste_max=lim.coste_max)
    except Exception:  # noqa: BLE001  sin etiquetas: seudónimos (nunca el id)
        logger.info("analitica: no se pudieron leer las etiquetas de %s", destino.clave, exc_info=True)
        return {}, True
    salida = {}
    for fila in res.filas:
        partes = [str(v).strip() for v in fila[1:] if v is not None and str(v).strip()]
        if partes:
            salida[str(fila[0])] = " · ".join(dict.fromkeys(partes))
    return salida, True


def _es_sumable(cat: Catalogo, columna: str, base: Optional[str], valores: list) -> bool:
    if not valores or not all(v is None or (isinstance(v, (int, float)) and not isinstance(v, bool)) for v in valores):
        return False
    m = cat.metricas.get(columna)
    if m is not None:
        return bool(re.match(r"^\s*(SUM|COUNT)\s*\(", m.get("expresion") or "", re.IGNORECASE))
    par = cat.columna_por_nombre(columna, base)
    if par is None and _SUMA.search((columna or "").lower()):
        par = columna_agregada(cat, columna, base)
    return bool(par and (cat.columnas[par].get("unidad") in ("h", "moneda")))


def _unidad(cat: Catalogo, columna: str, base: Optional[str]) -> Optional[str]:
    m = cat.metricas.get(columna)
    if m is not None:
        base_m = m.get("entidad_base")
        unidades = {cat.columnas[(base_m, c.lower())].get("unidad")
                    for c in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", m.get("expresion") or "")
                    if (base_m, c.lower()) in cat.columnas}
        unidades.discard(None)
        if len(unidades) == 1 and re.match(r"^\s*(SUM|AVG|MIN|MAX)\s*\(", m.get("expresion") or "", re.IGNORECASE):
            return unidades.pop()
        return None
    par = cat.columna_por_nombre(columna, base) or columna_agregada(cat, columna, base)
    return cat.columnas[par].get("unidad") if par else None


def etiqueta_de_columna(cat: Catalogo, columna: str, base: Optional[str] = None) -> str:
    n = (columna or "").lower()
    if n == "periodo":
        return t(cat.idioma, "periodo")
    if n in _COLUMNAS_DEL_SISTEMA and n not in cat.metricas and cat.columna_por_nombre(n, base) is None:
        return t(cat.idioma, f"col_{n}")
    m = cat.metricas.get(columna)
    if m is not None:
        etiqueta = m["etiqueta"]
    else:
        par = cat.columna_por_nombre(n, base)
        agregada = columna_agregada(cat, n, base) if par is None else None
        if agregada is not None:
            etiqueta = cat.columnas[agregada]["etiqueta"]
        elif par is None:
            # Ambigua (`nombre`, `codigo` en varias entidades): su etiqueta si es la misma en todas.
            comunes = {v["etiqueta"] for (_e, c), v in cat.columnas.items() if c == n}
            etiqueta = comunes.pop() if len(comunes) == 1 else _humanizar(columna)
        else:
            e, c = par
            ent = cat.esquema.entidad(e) if cat.esquema is not None else None
            legibles = [x.lower() for x in (getattr(ent, "legibles", ()) or ())]
            propia = cat.columnas[par]["etiqueta"]
            if c in legibles and e != base:
                quien = cat.etiqueta_de_destino(e, base)
                etiqueta = quien if len(legibles) == 1 else f"{quien} · {propia}"
            else:
                etiqueta = propia
    unidad = _unidad(cat, columna, base)
    if unidad in ("h", "%") and f"({unidad})" not in etiqueta:
        etiqueta = f"{etiqueta} ({unidad})"
    return etiqueta


def _legibles_contiguas(cat: Catalogo, columnas: list, i: int, destino, base: Optional[str]) -> list[int]:
    """Índices de las legibles de `destino` que van justo detrás de la columna `i` (como las pone el compilador)."""
    mismas = {(destino.clave, x.lower()) for x in destino.legibles}
    salida = []
    for j in range(i + 1, len(columnas)):
        if cat.columna_por_nombre(columnas[j], base) not in mismas:
            break
        salida.append(j)
    return salida


def _seudonimo_si_vacia(cat: Catalogo, pres: Presentacion, i: int, propias: list[int], destino,
                        base: Optional[str]) -> None:
    """Fila con id pero sin etiqueta (la persona no ve esa fila): «Persona 1», nunca vacío ni el id."""
    quien = _quien(cat, pres.columnas[i], destino, base)
    seudonimos: dict[str, str] = {}
    for f in pres.filas:
        v = f[i] if i < len(f) else None
        if v is None or v == "":
            continue
        if all((f[j] if j < len(f) else None) in (None, "") for j in propias):
            clave = str(v)
            seudonimos.setdefault(clave, f"{quien} {len(seudonimos) + 1}")
            f[propias[0]] = seudonimos[clave]
            pres.ids[clave] = seudonimos[clave]
    if seudonimos:
        pres.avisos.append(t(cat.idioma, "aviso_seudonimo"))


def presentar(db, ctx, cat: Catalogo, columnas: list, filas: list, *, base: Optional[str] = None) -> Presentacion:
    """La tabla que ve la persona: sin ids, con etiquetas de negocio y códigos traducidos. Nunca lanza."""
    columnas = [str(c) for c in columnas or []]
    filas = [list(f) for f in filas or []]
    pres = Presentacion(columnas=list(columnas), filas=filas)
    try:
        _presentar(db, ctx, cat, pres, base)
    except Exception:  # noqa: BLE001  la vigilancia no deja sin respuesta: se esconde lo técnico
        logger.warning("analitica: fallo al presentar el resultado", exc_info=True)
        indices = [i for i, c in enumerate(pres.columnas)
                   if destino_de_columna(cat, c, base)[0] or _parece_uuid([f[i] for f in pres.filas])]
        pres.columnas = [c for i, c in enumerate(pres.columnas) if i not in indices]
        pres.filas = [[v for i, v in enumerate(f) if i not in indices] for f in pres.filas]
        pres.etiquetas = {c: _humanizar(c) for c in pres.columnas}
    return pres


def _quien(cat: Catalogo, col: str, destino, base: Optional[str]) -> str:
    """Cómo se llama lo que identifica el id de `col` («Responsable», «Proyecto»…), para etiqueta y seudónimo."""
    par = cat.columna_por_nombre(col, base)
    return ((cat.columnas.get(par) or {}).get("etiqueta") if par and par[1] != "id" else None) \
        or cat.etiqueta_de_destino(destino.clave, base)


def _etiqueta_ya_viene(cat: Catalogo, pres: Presentacion, i: int, destino, base: Optional[str]) -> bool:
    """¿Ya viene la etiqueta de este id? El compilador la pone JUSTO DETRÁS del id (§18.7): si llega vacía
    (fuera del alcance de quien pregunta), seudónimo por id; después el id sobra."""
    propias = _legibles_contiguas(cat, pres.columnas, i, destino, base)
    if propias:
        _seudonimo_si_vacia(cat, pres, i, propias, destino, base)
        return True
    mismas = {(destino.clave, x.lower()) for x in destino.legibles}
    otro_id = any(j != i and destino_de_columna(cat, otra, base)[1] is destino
                  for j, otra in enumerate(pres.columnas))
    ya = any(cat.columna_por_nombre(otra, base) in mismas for j, otra in enumerate(pres.columnas) if j != i)
    return ya and not otro_id


def _sustituir_ids(db, ctx, cat: Catalogo, pres: Presentacion, i: int, destino, valores: list,
                   base: Optional[str]) -> None:
    """Cada id de la columna `i` por su etiqueta (código · nombre) o, si no se puede leer, por un seudónimo."""
    col = pres.columnas[i]
    ids = [str(v) for v in valores if v is not None and v != ""]
    etiquetas, _ = _resolver(db, ctx, destino, ids)
    quien = _quien(cat, col, destino, base)
    seudonimos: dict[str, str] = {}
    for f in pres.filas:
        v = f[i] if i < len(f) else None
        if v is None or v == "":
            continue
        clave = str(v)
        if clave in etiquetas:
            f[i] = etiquetas[clave]
        elif not _ID_SEGURO.match(clave):
            continue   # ya es una etiqueta («PRJ-0001 · Portal», «Persona 1»): no es un id
        else:
            seudonimos.setdefault(clave, f"{quien} {len(seudonimos) + 1}")
            f[i] = seudonimos[clave]
        pres.ids[clave] = f[i]
    if seudonimos:
        pres.avisos.append(t(cat.idioma, "aviso_seudonimo"))
    pres.etiquetas[col] = quien


def _sobra_o_se_etiqueta(db, ctx, cat: Catalogo, pres: Presentacion, i: int, base: Optional[str]) -> bool:
    """Trata la columna `i` si es un id: True si hay que esconderla; si no, sus ids quedan sustituidos."""
    col = pres.columnas[i]
    valores = [f[i] if i < len(f) else None for f in pres.filas]
    tecnica, destino = destino_de_columna(cat, col, base)
    if not tecnica and not _parece_uuid(valores):
        return False
    if destino is None:
        # SQL libre: `i.proyecto_id AS proyecto` (valores UUID con el nombre de una entidad).
        destino = _entidad_por_nombre(cat, col)
    if destino is not None and _etiqueta_ya_viene(cat, pres, i, destino, base):
        return True
    if destino is None or not destino.legibles:
        if valores:
            pres.avisos.append(t(cat.idioma, "aviso_oculta"))
        return True
    _sustituir_ids(db, ctx, cat, pres, i, destino, valores, base)
    return False


def _esconder(pres: Presentacion, esconder: list[int]) -> None:
    if not esconder:
        return
    pres.ocultas = [c for i, c in enumerate(pres.columnas) if i in esconder]
    pres.columnas = [c for i, c in enumerate(pres.columnas) if i not in esconder]
    pres.filas = [[v for i, v in enumerate(f) if i not in esconder] for f in pres.filas]


def _traducir_codigos(pres: Presentacion, i: int, mapa: dict) -> None:
    for f in pres.filas:
        if i < len(f) and isinstance(f[i], str) and f[i] in mapa:
            f[i] = mapa[f[i]]


def _etiquetar_columna(cat: Catalogo, pres: Presentacion, i: int, col: str, base: Optional[str]) -> None:
    """Etiqueta, códigos con su etiqueta, unidad y total de la columna `i`."""
    par = cat.columna_por_nombre(col, base)
    mapa = (cat.columnas.get(par) or {}).get("value_map") if par else None
    if mapa and col not in pres.etiquetas:
        _traducir_codigos(pres, i, mapa)
    pres.etiquetas.setdefault(col, etiqueta_de_columna(cat, col, base))
    unidad = _unidad(cat, col, base)
    if unidad:
        pres.unidades[col] = unidad
    valores = [f[i] if i < len(f) else None for f in pres.filas]
    if len(pres.filas) > 1 and _es_sumable(cat, col, base, valores):
        pres.totales[col] = round(sum(v for v in valores if v is not None), 4)


def _presentar(db, ctx, cat: Catalogo, pres: Presentacion, base: Optional[str]) -> None:
    esconder = [i for i in range(len(pres.columnas)) if _sobra_o_se_etiqueta(db, ctx, cat, pres, i, base)]
    _esconder(pres, esconder)
    # Etiquetas, códigos con su etiqueta, unidades y totales.
    for i, col in enumerate(pres.columnas):
        _etiquetar_columna(cat, pres, i, col, base)
    pres.avisos = list(dict.fromkeys(pres.avisos))


# ── Respuesta completa: la capa única de TODAS las salidas del motor (§18.7) ──

@dataclass
class Lector:
    """Lo que la lectura de etiquetas necesita de quien pregunta: empresa, política (alcance y columnas) y límites."""
    org: str
    politica: Any
    limites: Any


def presentar_respuesta(db, lector, cat: Catalogo, respuesta: dict, *, base: Optional[str] = None) -> dict:
    """Una respuesta del motor (`columnas`, `filas`, `avisos`…) lista para la persona. Nunca lanza.

    `columnas` siguen siendo las claves estables (contrato de la API); `etiquetas` da la cabecera de negocio
    (idioma de quien pregunta, con su unidad), `unidades` y `totales` lo que el texto y la pantalla citan; las
    filas, sin ids (sustituidos por código · nombre o seudónimo; los que sobran, escondidos) y con los códigos
    traducidos. La usan la consulta de métricas, el SQL validado, los informes, los paneles, Nexus/MCP y las
    exportaciones (`cabecera`).
    """
    pres = presentar(db, lector, cat, respuesta.get("columnas") or [], respuesta.get("filas") or [], base=base)
    return {**respuesta, "columnas": pres.columnas, "filas": pres.filas, "etiquetas": pres.etiquetas,
            "unidades": pres.unidades, "totales": pres.totales,
            "avisos": list(dict.fromkeys([*(respuesta.get("avisos") or []), *pres.avisos]))}


def cabecera(respuesta: dict, idioma: Optional[str] = None) -> list[str]:
    """La cabecera de negocio de una respuesta ya presentada (exportaciones y modelo de Nexus).

    Sin etiqueta del catálogo, las columnas fijas de las métricas calculadas (`etiqueta`, `valor`,
    `total`...) salen con su texto `col_<nombre>` en `idioma`; el resto, humanizado."""
    etiquetas = respuesta.get("etiquetas") or {}
    textos = _TEXTOS.get(idioma or "") or {}
    return [str(etiquetas.get(c) or textos.get(f"col_{c}") or _humanizar(c)) for c in respuesta.get("columnas") or []]


# ── Periodo ──────────────────────────────────────────────────────────────────

_FECHA_SQL = re.compile(r"'(\d{4}-\d{2}-\d{2})")


def periodo(idioma: str, *, consulta: Optional[dict] = None, sql: Optional[str] = None) -> str:
    """El periodo al que se refieren las cifras, para el texto (es/en/zh)."""
    inicio = fin = None
    tiempo = (consulta or {}).get("time") if isinstance(consulta, dict) else None
    if isinstance(tiempo, dict) and (tiempo.get("start") or tiempo.get("end")):
        from app.services.analitica.metricas.compilador import fecha_del_limite
        try:
            inicio = fecha_del_limite(tiempo["start"], "inicio")[:10] if tiempo.get("start") else None
            fin = fecha_del_limite(tiempo["end"], "fin")[:10] if tiempo.get("end") else None
        except Exception:  # noqa: BLE001
            logger.warning("periodo: excepcion ignorada", exc_info=True)
            inicio = fin = None
    elif sql:
        fechas = sorted(set(_FECHA_SQL.findall(sql)))
        if len(fechas) >= 2:
            return t(idioma, "entre", a=fechas[0], b=fechas[-1])
        if len(fechas) == 1:
            return t(idioma, "desde", a=fechas[0])
    if inicio and fin:
        return t(idioma, "del_al", a=inicio, b=fin)
    if inicio:
        return t(idioma, "desde", a=inicio)
    if fin:
        return t(idioma, "hasta", b=fin)
    return t(idioma, "historico")


# ── Texto ────────────────────────────────────────────────────────────────────

def _etiqueta_de_identificador(cat: Catalogo, ident: str) -> Optional[str]:
    """La etiqueta de negocio de un nombre técnico (vista, tabla o columna); None si no lo es."""
    i = (ident or "").strip().lower()
    if not i:
        return None
    if i.startswith("ana_v_"):
        clave = cat.por_vista(i) or i[len("ana_v_"):]
        return cat.etiqueta_de_entidad(clave)
    if "." in i:
        ent, _, col = i.rpartition(".")
        clave = cat.por_vista(ent) or cat.tablas.get(ent) or ent
        if (clave, col) in cat.columnas:
            return cat.columnas[(clave, col)]["etiqueta"]
        i = col
    if i in cat.tablas:
        return cat.etiqueta_de_entidad(cat.tablas[i])
    if i in cat.entidades:
        return cat.etiqueta_de_entidad(i)
    if i in cat.metricas:
        return cat.metricas[i]["etiqueta"]
    par = cat.columna_por_nombre(i)
    if par is not None:
        return cat.columnas[par]["etiqueta"]
    candidatos = {v["etiqueta"] for (e, c), v in cat.columnas.items() if c == i}
    if len(candidatos) == 1:
        return candidatos.pop()
    return None


def limpiar(texto: str, cat: Catalogo, ids: Optional[dict] = None) -> tuple[str, bool, bool]:
    """(texto limpio, se_cambio, quedan_ids_desconocidos)."""
    if not texto:
        return texto or "", False, False
    original = texto
    ids = ids or {}
    desconocidos = False

    def _uuid(m):
        nonlocal desconocidos
        if m.group(0) in ids:
            return str(ids[m.group(0)])
        desconocidos = True
        return f"[{t(cat.idioma, 'oculto')}]"

    texto = UUID.sub(_uuid, texto)
    for valor, etiqueta in ids.items():   # ids que no son UUID (p. ej. enteros con prefijo) también
        if valor and len(valor) >= 8 and valor in texto:
            texto = texto.replace(valor, str(etiqueta))

    def _comillas(m):
        etiqueta = _etiqueta_de_identificador(cat, m.group(1))
        if etiqueta:
            return f"«{etiqueta}»"
        return f"«{_humanizar(m.group(1))}»" if _SNAKE.fullmatch(m.group(1).strip()) else m.group(1)

    texto = _ENTRE_COMILLAS.sub(_comillas, texto)
    texto = _VISTA.sub(lambda m: _etiqueta_de_identificador(cat, m.group(0)) or "", texto)

    def _snake(m):
        etiqueta = _etiqueta_de_identificador(cat, m.group(0))
        return etiqueta or m.group(0)

    texto = _SNAKE.sub(_snake, texto)
    texto = re.sub(r"[ \t]{2,}", " ", texto)
    return texto, texto != original, desconocidos


def hay_algo_tecnico(texto: str, cat: Optional[Catalogo] = None) -> bool:
    """¿Queda en el texto un UUID, una vista `ana_v_*` o un identificador técnico conocido?"""
    if not texto:
        return False
    if UUID.search(texto) or _VISTA.search(texto):
        return True
    if cat is not None:
        for m in _SNAKE.finditer(texto):
            if _etiqueta_de_identificador(cat, m.group(0)):
                return True
    return False


def vigilar_texto(texto: str, cat: Catalogo, pres: Optional[Presentacion] = None) -> tuple[str, bool, bool]:
    """El texto de la respuesta sin nada técnico. (texto, corregido, quedan_ids_desconocidos)."""
    return limpiar(texto, cat, pres.ids if pres is not None else None)


# ── Aclaración ───────────────────────────────────────────────────────────────

def _opciones_del_catalogo(cat: Catalogo, texto: str) -> list[str]:
    """Si la duda habla de una columna con códigos, sus valores reales (etiquetas del `value_map`)."""
    bajo = (texto or "").lower()
    for (_e, c), v in sorted(cat.columnas.items()):
        mapa = v.get("value_map") or {}
        if not mapa:
            continue
        nombres = {c, c.replace("_", " "), (v.get("etiqueta") or "").lower()}
        if any(n and re.search(rf"(?<!\w){re.escape(n)}(?!\w)", bajo) for n in nombres):
            return list(dict.fromkeys(str(x) for x in mapa.values() if x))
    return []


def vigilar_aclaracion(veredicto, cat: Catalogo):
    """La aclaración en lenguaje de negocio y con opciones reales. Modifica y devuelve `veredicto`."""
    from app.services.analitica.pregunta.aclarar import MAX_OPCIONES
    veredicto.motivo = limpiar(veredicto.motivo or "", cat)[0]
    dudas = []
    for d in veredicto.preguntas or []:
        texto = limpiar(d.get("texto") or "", cat)[0].strip()
        if not texto:
            continue
        opciones = []
        for o in d.get("opciones") or []:
            limpia = limpiar(str(o), cat)[0].strip()
            if not limpia or _MARCADOR.search(limpia) or UUID.search(limpia):
                continue
            opciones.append(limpia)
        if not opciones:
            opciones = _opciones_del_catalogo(cat, f"{d.get('texto') or ''} {veredicto.motivo}")
        dudas.append({"texto": texto, "opciones": list(dict.fromkeys(opciones))[:MAX_OPCIONES]})
    veredicto.preguntas = dudas
    veredicto.hay_que_preguntar = bool(veredicto.hay_que_preguntar and dudas)
    return veredicto
