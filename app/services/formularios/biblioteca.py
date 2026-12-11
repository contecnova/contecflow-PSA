"""Biblioteca de plantillas sembradas (`app/data/auditorias/plantillas/*.yaml`, migración 225).

- `cargar()` lee y VALIDA las plantillas (se cachea por fecha de los ficheros): clave
  única, uso y tipos de pregunta conocidos, claves de sección y pregunta únicas,
  textos en es/en/zh, evidencia válida. Lo que está mal queda fuera y se informa en
  `errores` (no rompe la siembra del resto).
- `sembrar(db, org)` por empresa, idempotente: crea la plantilla con su versión 1
  PUBLICADA (congelada con su huella) y sus bancos. Si la semilla cambia y la
  plantilla no la ha editado la empresa (`editada = False`), publica una versión
  nueva (las anteriores se quedan: hay ejecuciones que apuntan a ellas).

Nada fijo en código: añadir una plantilla es añadir un YAML.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any, Optional

import yaml
from sqlalchemy.orm import Session

from app.models.formularios import (
    EVIDENCIAS, TIPOS_DE_PREGUNTA, USOS, FrmBanco, FrmPlantilla, FrmPregunta, FrmSeccion, FrmVersion,
)
from app.models.formularios import _id as _id_nuevo
from app.services.formularios import esquema

logger = logging.getLogger("contecflow.formularios")

RAIZ = Path(__file__).resolve().parents[2] / "data" / "auditorias" / "plantillas"
IDIOMAS = ("es", "en", "zh")
_CLAVE = re.compile(r"^[a-z][a-z0-9_]{0,79}$")
_CACHE: dict[str, Any] = {"firma": None, "datos": None}


def _firma(raiz: Path) -> tuple:
    return tuple(sorted((str(p), p.stat().st_mtime_ns) for p in raiz.glob("*.yaml")))


def _textos_ok(t) -> bool:
    return isinstance(t, dict) and all(isinstance(t.get(i), str) and t[i].strip() for i in IDIOMAS)


def _validar_pregunta(p: dict, donde: str, errores: list) -> bool:
    ok = True
    if not _CLAVE.match(str(p.get("clave") or "")):
        errores.append(f"{donde}: clave de pregunta no válida")
        ok = False
    if p.get("tipo") not in TIPOS_DE_PREGUNTA:
        errores.append(f"{donde}.{p.get('clave')}: tipo «{p.get('tipo')}» no válido")
        ok = False
    if not _textos_ok(p.get("textos")):
        errores.append(f"{donde}.{p.get('clave')}: textos sin es/en/zh")
        ok = False
    if p.get("evidencia", "ninguna") not in EVIDENCIAS:
        errores.append(f"{donde}.{p.get('clave')}: evidencia no válida")
        ok = False
    return ok


def _validar_secciones(secciones: list, nombre: str, errores: list) -> None:
    """Secciones con clave única y títulos en es/en/zh; preguntas con clave única en toda la plantilla."""
    vistas_s, vistas_p = set(), set()
    for s in secciones:
        if s.get("clave") in vistas_s or not _CLAVE.match(str(s.get("clave") or "")):
            errores.append(f"{nombre}: sección repetida o sin clave ({s.get('clave')})")
        vistas_s.add(s.get("clave"))
        if not _textos_ok(s.get("titulos")):
            errores.append(f"{nombre}.{s.get('clave')}: títulos sin es/en/zh")
        for p in s.get("preguntas") or []:
            if p.get("clave") in vistas_p:
                errores.append(f"{nombre}: pregunta repetida {p.get('clave')}")
            vistas_p.add(p.get("clave"))
            _validar_pregunta(p, f"{nombre}.{s.get('clave')}", errores)


def _validar_bancos(bancos: list, nombre: str, errores: list) -> None:
    for b in bancos:
        if not _CLAVE.match(str(b.get("clave") or "")) or not _textos_ok(b.get("nombres")):
            errores.append(f"{nombre}: banco sin clave o sin nombres es/en/zh")
        for p in b.get("preguntas") or []:
            _validar_pregunta(p, f"{nombre}.banco.{b.get('clave')}", errores)


def validar(datos: dict, nombre: str) -> list[str]:
    errores: list[str] = []
    if not _CLAVE.match(str(datos.get("clave") or "")):
        errores.append(f"{nombre}: clave no válida")
    if datos.get("uso", "auditoria") not in USOS:
        errores.append(f"{nombre}: uso no válido")
    if not _textos_ok(datos.get("nombres")):
        errores.append(f"{nombre}: nombres sin es/en/zh")
    secciones = datos.get("secciones") or []
    if not secciones:
        errores.append(f"{nombre}: sin secciones")
    _validar_secciones(secciones, nombre, errores)
    _validar_bancos(datos.get("bancos") or [], nombre, errores)
    return errores


def cargar(raiz: Optional[Path] = None, *, forzar: bool = False) -> dict:
    """{"plantillas": {clave: datos}, "errores": [..]}."""
    raiz = raiz or RAIZ
    firma = _firma(raiz) if raiz.exists() else ()
    if not forzar and raiz == RAIZ and _CACHE["firma"] == firma and _CACHE["datos"] is not None:
        return _CACHE["datos"]
    plantillas: dict[str, dict] = {}
    errores: list[str] = []
    for ruta in sorted(raiz.glob("*.yaml")) if raiz.exists() else []:
        try:
            with ruta.open(encoding="utf8") as f:
                datos = yaml.safe_load(f) or {}
        except yaml.YAMLError as exc:
            errores.append(f"{ruta.name}: YAML no válido ({exc})")
            continue
        malos = validar(datos, ruta.name)
        if datos.get("clave") in plantillas:
            malos.append(f"{ruta.name}: clave repetida {datos.get('clave')}")
        if malos:
            errores.extend(malos)
            continue
        plantillas[datos["clave"]] = datos
    salida = {"plantillas": plantillas, "errores": errores}
    if raiz == RAIZ:
        _CACHE.update(firma=firma, datos=salida)
    for e in errores:
        logger.warning("Biblioteca de plantillas: %s", e)
    return salida


def huella_semilla(datos: dict) -> str:
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def _pregunta(org: str, p: dict, orden: int, **dest) -> FrmPregunta:
    return FrmPregunta(
        organization_id=org, clave=p["clave"], orden=orden, tipo=p["tipo"], textos=dict(p["textos"]),
        ayudas=p.get("ayudas"), opciones=p.get("opciones"), escala=p.get("escala"), unidad=p.get("unidad"),
        tolerancia_min=p.get("tolerancia_min"), tolerancia_max=p.get("tolerancia_max"),
        obligatoria=bool(p.get("obligatoria", p["tipo"] != "instruccion")), critica=bool(p.get("critica", False)),
        peso=float(p.get("peso", 1.0)), puntos_max=p.get("puntos_max"), permite_na=bool(p.get("permite_na", True)),
        evidencia=p.get("evidencia", "ninguna"), evidencia_solo_si_falla=bool(p.get("evidencia_solo_si_falla", True)),
        visible_si=p.get("visible_si"), obligatoria_si=p.get("obligatoria_si"),
        clasificacion_hallazgo=p.get("clasificacion"), control_clave_comun=p.get("control"),
        niveles_lpa=p.get("niveles_lpa"), etiquetas_riesgo=p.get("etiquetas_riesgo"), muestras=p.get("muestras"),
        **dest)


def _nuevas_versiones(db: Session, org: str, pendientes: list[tuple]) -> list[FrmVersion]:
    """Las versiones de semilla de `pendientes` [(plantilla, datos, número)], publicadas.

    10-12-2026: por capas y en lote (plantillas, versiones, secciones, preguntas: un volcado cada una) y publicadas
    juntas (`esquema.publicar_varias`). Antes un `flush` por plantilla, versión y sección y dos consultas por versión
    al publicar: 200 consultas en la primera visita a `GET /auditorias/catalogo`.
    """
    if not pendientes:
        return []
    db.flush()   # las plantillas nuevas, antes que sus versiones
    versiones = [FrmVersion(id=_id_nuevo(), organization_id=org, plantilla_id=p.id, numero=numero, estado="borrador",
                            idiomas=list(IDIOMAS), notas_cambio="semilla") for p, _datos, numero in pendientes]
    db.add_all(versiones)
    db.flush()
    preguntas = []
    for v, (_p, datos, _n) in zip(versiones, pendientes, strict=True):
        for i, s in enumerate(datos.get("secciones") or []):
            sec = FrmSeccion(id=_id_nuevo(), organization_id=org, version_id=v.id, clave=s["clave"], orden=i,
                             titulos=dict(s["titulos"]), descripciones=s.get("descripciones"),
                             peso=float(s.get("peso", 1.0)), visible_si=s.get("visible_si"))
            db.add(sec)
            preguntas += [_pregunta(org, p, j, version_id=v.id, seccion_id=sec.id)
                          for j, p in enumerate(s.get("preguntas") or [])]
    db.flush()
    db.add_all(preguntas)
    esquema.publicar_varias(db, versiones)
    return versiones


def _bancos(db: Session, org: str, datos: dict) -> int:
    nuevos = 0
    for b in datos.get("bancos") or []:
        banco = db.query(FrmBanco).filter(FrmBanco.organization_id == org, FrmBanco.clave == b["clave"]).first()
        if banco is None:
            banco = FrmBanco(organization_id=org, clave=b["clave"], nombres=dict(b["nombres"]),
                             descripciones=b.get("descripciones"))
            db.add(banco)
            db.flush()
            nuevos += 1
        hay = {c for (c,) in db.query(FrmPregunta.clave).filter(FrmPregunta.organization_id == org,
                                                               FrmPregunta.banco_id == banco.id)}
        for j, p in enumerate(b.get("preguntas") or []):
            if p["clave"] not in hay:
                db.add(_pregunta(org, p, j, banco_id=banco.id))
    return nuevos


def sembrar(db: Session, org: str, *, contenido: Optional[dict] = None) -> dict:
    """Siembra idempotente de la biblioteca en la empresa `org` (no confirma)."""
    contenido = contenido or cargar()
    informe = {"creadas": 0, "actualizadas": 0, "sin_cambios": 0, "editadas_respetadas": 0, "bancos": 0}
    hay = {p.clave: p for p in db.query(FrmPlantilla).filter(FrmPlantilla.organization_id == org,
                                                             FrmPlantilla.clave.in_(list(contenido["plantillas"])))}
    pendientes: list[tuple] = []   # (plantilla, datos, número de la versión nueva)
    for clave, datos in contenido["plantillas"].items():
        firma = huella_semilla(datos)
        p = hay.get(clave)
        if p is None:
            p = FrmPlantilla(id=_id_nuevo(), organization_id=org, clave=clave, nombres=dict(datos["nombres"]),
                             descripciones=datos.get("descripciones"), uso=datos.get("uso", "auditoria"),
                             familia=datos.get("familia"), estado="publicada", sembrada=True, editada=False,
                             huella_semilla=firma)
            db.add(p)
            pendientes.append((p, datos, 1))
            informe["creadas"] += 1
        elif p.huella_semilla == firma:
            informe["sin_cambios"] += 1
        elif p.editada or not p.sembrada:
            informe["editadas_respetadas"] += 1
        else:
            ultimo = max((n for (n,) in db.query(FrmVersion.numero).filter(
                FrmVersion.organization_id == org, FrmVersion.plantilla_id == p.id)), default=0)
            pendientes.append((p, datos, ultimo + 1))
            p.huella_semilla = firma
            p.nombres, p.descripciones = dict(datos["nombres"]), datos.get("descripciones")
            informe["actualizadas"] += 1
    for (p, _datos, _n), v in zip(pendientes, _nuevas_versiones(db, org, pendientes), strict=True):
        p.version_vigente = v.numero
    for datos in contenido["plantillas"].values():
        informe["bancos"] += _bancos(db, org, datos)
    db.flush()
    return informe


def version_vigente(db: Session, org: str, clave: str) -> Optional[FrmVersion]:
    p = db.query(FrmPlantilla).filter(FrmPlantilla.organization_id == org, FrmPlantilla.clave == clave).first()
    if p is None or p.version_vigente is None:
        return None
    return db.query(FrmVersion).filter(FrmVersion.organization_id == org, FrmVersion.plantilla_id == p.id,
                                       FrmVersion.numero == p.version_vigente).first()
