"""Búsqueda híbrida (texto completo + vectores) con el filtro de permisos ANTES de ordenar (docs/DOCUMENTOS.md §17).

El orden de las cosas es lo que evita la fuga por cita (riesgo nº 1 de la propuesta, §5.14):

1. **Primero, qué puede leer la persona**, en SQL y en la misma consulta que ordena: empresa
   (`organization_id`, con RLS debajo), fragmentos no retirados, y por cada fuente su predicado
   (`fuentes/<fuente>.filtro`, el MISMO que la pantalla; para documentos el `legibles` de F1, sin
   papelera ni archivados). Se expresa como `EXISTS` correlacionado sobre la fuente.
2. **Después se ordena**: por texto completo (PostgreSQL: `tsv @@ to_tsquery('simple', …)` con
   `ts_rank_cd`; sin él, palabras con `LIKE` y puntuación tipo BM25 en Python sobre los
   candidatos ya filtrados) y por similitud de vectores (pgvector `<=>` con el índice HNSW; sin
   él, coseno en Python sobre los candidatos ya filtrados, con tope `CONOCIMIENTO_CANDIDATOS_MAX`).
   Nunca se ordena todo y se filtra después.
3. **Fusión** por rango recíproco (RRF, `CONOCIMIENTO_RRF_K`). Los aciertos solo por vector por
   debajo de `CONOCIMIENTO_UMBRAL_SIMILITUD` se descartan: sin nada por encima, abstención.

Degradación (D3): sin pgvector ni modelo de vectores, `modo = "texto"` y la respuesta lo dice
(`motivo`); nunca se rompe. La clasificación EFECTIVA de cada resultado (D6) se calcula aquí con la
regla de F1, no se fía de la copia guardada en el fragmento.

F5 (30-11-2026, docs/DOCUMENTOS.md §27): **texto completo por idioma** (además de `simple`, la columna
`tsv_idioma` con la configuración del idioma de cada fragmento, consultada con la del idioma de quien
busca; las dos se unen: nada de lo que se encontraba deja de encontrarse) y **cita por segundo** de
los medios transcritos (`segundo`, `segundo_fin`; el enlace abre el reproductor en ese segundo).

PENDIENTE 50 (09-12-2026): **búsqueda de imágenes**. La consulta se codifica también con el modelo local de texto
alineado con el de imágenes (`vectores.codificar_texto_para_imagenes`) y se compara con los fragmentos de firma
`imagen:…` con el MISMO filtro de permisos; su umbral es `CONOCIMIENTO_UMBRAL_IMAGEN` (otra escala) y la cita lleva
`origen = "imagen"`.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Optional

from sqlalchemy import and_, cast, desc, exists, func, literal, literal_column, or_, select

from app.services.conocimiento import ajustes, fuentes, vectores, vectores_pg
from app.core.codigos_de_error import error
from app.models.conocimiento import ConocimientoFragmento as F
from app.services.conocimiento import idioma as _idioma
from app.services.conocimiento.fuentes import documento
from app.services.documentos.comun import CLASIFICACIONES, empresa_de, maxima, por_encima, tope_ia_externa
from app.services.documentos.permisos import mapa as mapa_de

logger = logging.getLogger(__name__)

_PALABRA = re.compile(r"\w+", re.UNICODE)
_MAX_TERMINOS = 12
_TSV = "conocimiento_fragmentos.tsv"
_TSV_IDIOMA = "conocimiento_fragmentos.tsv_idioma"
_VEC = "conocimiento_fragmentos.embedding_vec"


@dataclass
class Resultado:
    fragmento_id: str
    fuente: str
    fuente_id: str
    titulo: Optional[str]
    texto: str
    version_id: Optional[str]
    version_num: Optional[int]
    pagina: Optional[int]
    parrafo: Optional[int]
    hoja: Optional[str]
    clasificacion: str
    puntuacion: float = 0.0
    similitud: Optional[float] = None
    rango_texto: Optional[float] = None
    segundo_ini: Optional[float] = None      # F5: medios transcritos
    segundo_fin: Optional[float] = None
    origen: Optional[str] = None             # PENDIENTE 50: «imagen» si el acierto es una imagen o un fotograma

    def cita(self, n: int, extracto: int, *, retener: bool = False) -> dict:
        adaptador = fuentes.de(self.fuente)
        salida = {
            "n": n, "fuente": self.fuente, "fuente_id": self.fuente_id, "documento_id": self.fuente_id
            if self.fuente == "documento" else None, "titulo": self.titulo, "version_id": self.version_id,
            "version": self.version_num, "pagina": self.pagina, "parrafo": self.parrafo, "hoja": self.hoja,
            "fragmento_id": self.fragmento_id, "clasificacion": self.clasificacion,
            "puntuacion": round(self.puntuacion, 6),
            "similitud": round(self.similitud, 4) if self.similitud is not None else None,
            "segundo": self.segundo_ini, "segundo_fin": self.segundo_fin, "origen": self.origen,
            "enlace": (adaptador.enlace(self.fuente_id, self.pagina, self.segundo_ini)
                       if self.segundo_ini is not None and self.fuente == "documento"
                       else adaptador.enlace(self.fuente_id, self.pagina)),
        }
        if retener:
            salida.update({"extracto": None, "extracto_retenido": True})
        else:
            recorte = self.texto[:extracto]
            salida.update({"extracto": recorte + ("…" if len(self.texto) > extracto else ""), "extracto_retenido": False})
        return salida


@dataclass
class Busqueda:
    resultados: list[Resultado] = field(default_factory=list)
    modo: str = "texto"                  # hibrida | texto
    motivo: Optional[str] = None         # por qué no es híbrida (sin_pgvector, sin_vectores, …)
    abstencion: bool = False
    texto_completo: bool = False         # PostgreSQL tsvector o palabras en Python

    @property
    def clasificacion_max(self) -> Optional[str]:
        return maxima(r.clasificacion for r in self.resultados)


# ── Términos ─────────────────────────────────────────────────────────────────

def huella_de(texto: str) -> str:
    return hashlib.sha256((texto or "").strip().lower().encode("utf-8")).hexdigest()


def terminos(consulta: str) -> list[str]:
    """Palabras que distinguen algo (las vacías de la KB fuera), sin repetir, en minúsculas."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.service_desk.kb_sugerencias import _VACIAS
    vistas: list[str] = []
    for p in _PALABRA.findall((consulta or "").lower()):
        plano = unicodedata.normalize("NFKD", p).encode("ascii", "ignore").decode()
        if p in vistas or p in _VACIAS or plano in _VACIAS:
            continue
        if len(p) < 2 and not any(ord(c) > 0x2E80 for c in p):   # CJK: un carácter sí significa
            continue
        vistas.append(p)
    return vistas[:_MAX_TERMINOS]


def _like(t: str) -> str:
    return "%" + t.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


# ── Consulta base: lo legible, antes de nada ─────────────────────────────────

def _condiciones(db, user, org, F, mapa, *, fuentes_ids: Optional[dict] = None,
                 fuentes_solo: Optional[tuple] = None, alcance: Optional[dict] = None) -> list:
    """Empresa + no retirados + `OR` de los predicados de cada fuente (EXISTS correlacionado).

    `fuentes_solo` acota a esas fuentes (p. ej. la KB para las sugerencias del Service Desk) y
    `alcance` se pasa a cada adaptador (`solo_publico`, `solo_publicado`)."""
    por_fuente = []
    for nombre, adaptador in fuentes.adaptadores().items():
        if fuentes_solo and nombre not in fuentes_solo:
            continue
        Modelo, union, predicado = adaptador.filtro(db, user, F, mapa, alcance)
        legible = exists(select(literal(1)).select_from(Modelo).where(union, predicado).correlate(F))
        cond = and_(F.fuente == nombre, legible)
        if fuentes_ids and nombre in fuentes_ids:
            cond = and_(cond, F.fuente_id.in_(list(fuentes_ids[nombre]) or [""]))
        elif fuentes_ids:
            continue   # se pidió acotar a otras fuentes: esta no entra
        por_fuente.append(cond)
    return [F.organization_id == org, F.retirado_en.is_(None), or_(*por_fuente) if por_fuente else literal(False)]


# ── Texto ────────────────────────────────────────────────────────────────────

def _por_texto(db, F, condiciones, terms: list[str], limite: int, candidatos_max: int,
               configuracion: Optional[str] = None) -> dict[str, float]:
    if not terms:
        return {}
    if vectores_pg.hay_texto_completo(db):
        # Solo letras y cifras: nada de operadores de tsquery que lleguen del usuario.
        limpios = [x for x in (re.sub(r"[^\w]|_", "", t) for t in terms) if x]
        if not limpios:
            return {}
        consulta = " | ".join(f"{t}:*" for t in limpios)
        tsq = func.to_tsquery("simple", consulta)
        tsv = literal_column(_TSV)
        rango = func.ts_rank_cd(tsv, tsq)
        coincide = tsv.op("@@")(tsq)
        if configuracion and vectores_pg.hay_texto_por_idioma(db):
            # F5: también con raíces del idioma de quien busca (la configuración, como parámetro).
            # import tardío: sqlalchemy.dialects.postgresql no se carga al arrancar
            from sqlalchemy.dialects.postgresql import REGCONFIG
            tsq_i = func.to_tsquery(cast(literal(configuracion), REGCONFIG), consulta)
            tsv_i = literal_column(_TSV_IDIOMA)
            rango = func.greatest(rango, func.coalesce(func.ts_rank_cd(tsv_i, tsq_i), 0))
            coincide = or_(coincide, tsv_i.op("@@")(tsq_i))
        filas = (db.query(F.id, rango.label("rango")).filter(*condiciones, coincide)
                 .order_by(desc("rango")).limit(limite).all())
        return {i: float(r or 0) for i, r in filas}
    # Sin texto completo (SQLite u otra base): candidatos ya filtrados por permisos, puntuados aquí.
    filas = (db.query(F.id, F.texto, F.titulo)
             .filter(*condiciones, or_(*[func.lower(F.texto).like(_like(t), escape="\\") for t in terms]))
             .order_by(F.created_at.desc()).limit(candidatos_max).all())
    if not filas:
        return {}
    textos = {i: f"{titulo or ''} {texto or ''}".lower() for i, texto, titulo in filas}
    df = {t: sum(1 for x in textos.values() if t in x) for t in terms}
    n = len(textos)
    puntos = {}
    for i, x in textos.items():
        largo = max(1, len(x) / 500)
        s = 0.0
        for t in terms:
            tf = x.count(t)
            if tf:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * (tf * 2.2) / (tf + 1.2 * largo)
        if s > 0:
            puntos[i] = s
    return dict(sorted(puntos.items(), key=lambda kv: kv[1], reverse=True)[:limite])


# ── Vectores ─────────────────────────────────────────────────────────────────

def vectores_de_consulta(db, org, consulta: str) -> dict[str, list[float]]:
    """`{firma: vector}` de la consulta, con el proveedor de la empresa y con el local (D5).

    Los fragmentos clasificados por encima del tope se codificaron en local aunque la empresa use
    un proveedor externo (D6): para encontrarlos hace falta también el vector local.
    """
    salida: dict[str, list[float]] = {}
    if not (consulta or "").strip():
        return salida
    v, firma = vectores.codificar([consulta], db=db, org=org)
    if v and firma:
        salida[firma] = v[0]
    if not any(f.startswith("local:") for f in salida):
        local = vectores.codificar_uno(consulta)
        firma_local = vectores.firma_local()
        if local and firma_local:
            salida[firma_local] = local
    # PENDIENTE 50: la consulta también en el espacio de las imágenes (modelo local), para encontrar imágenes y
    # fotogramas por lo que se ve en ellos.
    imagen, firma_imagen = vectores.codificar_texto_para_imagenes(db, org, consulta)
    if imagen and firma_imagen:
        salida[firma_imagen] = imagen
    return salida


def _por_vector(db, F, condiciones, consultas: dict[str, list[float]], limite: int, candidatos_max: int,
                umbrales: Optional[dict[str, float]] = None) -> dict[str, float]:
    """Similitud por fragmento; con `umbrales` (`{firma: mínimo}`, PENDIENTE 50) cada acierto se queda solo si llega al
    de su firma (la escala texto → imagen es otra que texto → texto) y se devuelve el margen sobre él más el
    mínimo común, para ordenar juntos los dos espacios."""
    if not consultas:
        return {}
    similitudes: dict[str, float] = {}
    firma_de: dict[str, str] = {}
    if vectores_pg.hay_pgvector(db):
        columna = literal_column(_VEC)
        for firma, v in consultas.items():
            n = len(v)
            distancia = literal_column(f"{_VEC}::vector({int(n)})").op("<=>")(
                cast(literal(json.dumps(v)), vectores_pg.Vector(n)))
            filas = (db.query(F.id, (literal(1.0) - distancia).label("similitud"))
                     .filter(*condiciones, F.modelo_vector == firma, columna.isnot(None),
                             func.vector_dims(columna) == n)
                     .order_by(distancia).limit(limite).all())
            for i, s in filas:
                if float(s or 0) > similitudes.get(i, -1.0):
                    similitudes[i], firma_de[i] = float(s or 0), firma
        return _con_umbrales(similitudes, firma_de, umbrales)
    filas = (db.query(F.id, F.embedding, F.modelo_vector)
             .filter(*condiciones, F.embedding.isnot(None), F.modelo_vector.in_(list(consultas)))
             .order_by(F.created_at.desc()).limit(candidatos_max).all())
    for i, emb, firma in filas:
        try:
            similitudes[i] = vectores.coseno(consultas[firma], json.loads(emb))
            firma_de[i] = firma
        except (ValueError, TypeError, KeyError):
            continue
    similitudes = _con_umbrales(similitudes, firma_de, umbrales)
    return dict(sorted(similitudes.items(), key=lambda kv: kv[1], reverse=True)[:limite])


def _umbrales(consultas: dict, aj) -> Optional[dict[str, float]]:
    """PENDIENTE 50: `{firma de imagen: su umbral, "": el común}` si la consulta va también a las imágenes."""
    umbrales = {f: aj.umbral_imagen for f in consultas if f.startswith(vectores.PREFIJO_IMAGEN)}
    if umbrales:
        umbrales[""] = aj.umbral_similitud
    return umbrales or None


def _con_umbrales(similitudes: dict[str, float], firma_de: dict[str, str],
                  umbrales: Optional[dict[str, float]]) -> dict[str, float]:
    """Sin umbrales, igual. Con ellos, las de imagen pasan a la escala de texto: base + (s − umbral de imagen), y las
    que no llegan a su umbral quedan por debajo del común (fuera salvo que también salgan por texto)."""
    if not umbrales:
        return similitudes
    base = umbrales.get("", 0.0)
    salida = {}
    for i, s in similitudes.items():
        f = firma_de.get(i, "")
        salida[i] = base + (s - umbrales[f]) if f in umbrales else s
    return salida


# ── Entrada ──────────────────────────────────────────────────────────────────

def _acotado(db, org, documento_ids: Optional[list[str]], carpeta_id: Optional[str]) -> Optional[dict]:
    """Documentos a los que se limita la búsqueda (los pedidos, los de la carpeta o ambos); `None` = sin límite."""
    if not (documento_ids or carpeta_id):
        return None
    ids = set(documento_ids or [])
    if carpeta_id:
        en_carpeta = set(documento.de_la_carpeta(db, org, carpeta_id))
        ids = (ids & en_carpeta) if documento_ids else en_carpeta
    return {documento.FUENTE: ids}


def _busqueda_vacia(db, consultas) -> Busqueda:
    """La búsqueda sin resultados, con su modo y, si no es híbrida completa, el motivo."""
    busqueda = Busqueda(texto_completo=vectores_pg.hay_texto_completo(db))
    if consultas:
        busqueda.modo = "hibrida"
        if not vectores_pg.hay_pgvector(db):
            busqueda.motivo = "sin_pgvector"
    else:
        busqueda.motivo = "sin_vectores"
    return busqueda


def _fusion_rrf(ordenes, rrf_k: float) -> dict[str, float]:
    """Fusión por rango recíproco (RRF) de las listas ordenadas."""
    puntos: dict[str, float] = {}
    for orden in ordenes:
        for rango, i in enumerate(orden, start=1):
            puntos[i] = puntos.get(i, 0.0) + 1.0 / (rrf_k + rango)
    return puntos


def _clasificaciones(db, user, filas: dict, m) -> dict[str, dict]:
    """Clasificación vigente de cada fuente de los fragmentos elegidos, por adaptador."""
    clasificaciones: dict[str, dict] = {}
    for nombre, adaptador in fuentes.adaptadores().items():
        ids = {f.fuente_id for f in filas.values() if f.fuente == nombre}
        clasificaciones[nombre] = adaptador.clasificaciones(db, user, ids, m)
    return clasificaciones


def _resultado(f, clasificaciones: dict, m, puntuacion: float, similitud, rango_texto) -> Resultado:
    return Resultado(
        fragmento_id=f.id, fuente=f.fuente, fuente_id=f.fuente_id, titulo=f.titulo, texto=f.texto,
        version_id=f.version_id, version_num=f.version_num, pagina=f.pagina, parrafo=f.parrafo, hoja=f.hoja,
        segundo_ini=f.segundo_ini, segundo_fin=f.segundo_fin,
        origen="imagen" if (f.modelo_vector or "").startswith(vectores.PREFIJO_IMAGEN) else None,
        clasificacion=(clasificaciones.get(f.fuente, {}).get(f.fuente_id) or f.clasificacion
                       or (m.defecto if m is not None else "interno")),
        puntuacion=puntuacion, similitud=similitud, rango_texto=rango_texto)


def buscar(db, user, consulta: str, *, limite: Optional[int] = None, documento_ids: Optional[list[str]] = None,
           carpeta_id: Optional[str] = None, org: Optional[str] = None, fuentes_solo: Optional[tuple] = None,
           alcance: Optional[dict] = None, idioma: Optional[str] = None) -> Busqueda:
    """Los fragmentos más pertinentes que `user` puede leer. No audita (lo hace quien llama).

    `user=None` (F4): lector sin sesión de personal (portal de clientes o trabajo de sistema): solo
    la KB publicada responde (ver `fuentes/__init__`); la empresa sale de `org` o de la sesión.
    """

    org = org or (empresa_de(db, user) if user is not None else (getattr(db, "info", None) or {}).get("organization_id"))
    aj = ajustes.de_busqueda(db, org)
    k = min(limite or aj.top_k, aj.candidatos_max)
    necesita_mapa = user is not None and (not fuentes_solo or documento.FUENTE in fuentes_solo)
    m = mapa_de(db, user, org=org) if necesita_mapa else None

    acotado = _acotado(db, org, documento_ids, carpeta_id)
    condiciones = _condiciones(db, user, org, F, m, fuentes_ids=acotado, fuentes_solo=fuentes_solo, alcance=alcance)

    terms = terminos(consulta)
    lengua = idioma or (_idioma.detectar(consulta, None, minimo=1) if consulta else None)
    configuracion = _idioma.configuracion(db, org, lengua) if lengua else None
    por_texto = _por_texto(db, F, condiciones, terms, k * 3, aj.candidatos_max, configuracion)
    consultas = vectores_de_consulta(db, org, consulta)
    por_vector = _por_vector(db, F, condiciones, consultas, k * 3, aj.candidatos_max, _umbrales(consultas, aj))
    por_vector = {i: s for i, s in por_vector.items() if s >= aj.umbral_similitud or i in por_texto}

    busqueda = _busqueda_vacia(db, consultas)
    puntos = _fusion_rrf((por_texto, por_vector), aj.rrf_k)
    elegidos = [i for i, _ in sorted(puntos.items(), key=lambda kv: kv[1], reverse=True)[:k]]
    if not elegidos:
        busqueda.abstencion = True
        return busqueda

    filas = {f.id: f for f in db.query(F).filter(F.id.in_(elegidos), F.organization_id == org).all()}
    clasificaciones = _clasificaciones(db, user, filas, m)
    for i in elegidos:
        f = filas.get(i)
        if f is None:
            continue
        busqueda.resultados.append(_resultado(f, clasificaciones, m, puntos[i], por_vector.get(i), por_texto.get(i)))
    busqueda.abstencion = not busqueda.resultados
    return busqueda


def retener(db, org, resultado: Resultado, canal: str) -> bool:
    """D6: ¿no se puede devolver en claro este resultado por este canal (lo lee otro modelo de IA)?"""
    if canal not in ajustes.CANALES_HACIA_IA:
        return False
    return resultado.clasificacion in CLASIFICACIONES and por_encima(resultado.clasificacion, tope_ia_externa(db, org))


def buscar_auditado(db, user, consulta: str, *, canal: str, limite: Optional[int] = None,
                    documento_ids: Optional[list[str]] = None, carpeta_id: Optional[str] = None) -> dict:
    """Búsqueda para la pantalla, Nexus y MCP: resultados, modo y una entrada en la auditoría encadenada.

    La auditoría lleva la huella de la consulta (no el texto), el canal y qué se devolvió (fuente,
    versión, página); nunca el contenido.
    """
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    texto = (consulta or "").strip()[:1000]
    if not texto:
        raise error(422, "conocimiento_consulta_vacia")
    org = empresa_de(db, user)
    if not org:
        raise error(409, "empresa_requerida", tabla="conocimiento_fragmentos")
    aj = ajustes.de_busqueda(db, org)
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    b = buscar(db, user, texto, limite=limite, documento_ids=documento_ids, carpeta_id=carpeta_id, org=org,
               idioma=idioma_de_salida(db, user_id=user.id, org_id=org))
    items = [r.cita(n, aj.extracto, retener=retener(db, org, r, canal)) for n, r in enumerate(b.resultados, start=1)]
    entrada = audit_log(db, user, "CONOCIMIENTO_BUSQUEDA", "conocimiento", None, None, metadata={
        "canal": canal, "consulta_huella": huella_de(texto), "modo": b.modo, "motivo": b.motivo,
        "resultados": [{"fuente": r.fuente, "fuente_id": r.fuente_id, "version_id": r.version_id,
                        "pagina": r.pagina, "clasificacion": r.clasificacion} for r in b.resultados],
    })
    if getattr(entrada, "organization_id", None) is None:
        entrada.organization_id = org
    db.commit()
    return {"items": items, "total": len(items), "modo": b.modo, "motivo": b.motivo, "abstencion": b.abstencion,
            "texto_completo": b.texto_completo}
