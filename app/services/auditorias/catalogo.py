"""Auditorías: catálogo por empresa sembrado desde `app/data/auditorias/` (D5).

- `tipos.yaml`: tipos de auditoría (familia, nombres es/en/zh, semáforo, clasificaciones,
  independencia D14, firma del auditado, ubicación D8 apagada por defecto, BPM, plantilla).
  Incluye los 7 de familia `certificacion` que Certificaciones tenía fijos (misma clave).
- `niveles_lpa.yaml`: niveles LPA por defecto.
- `plantillas/*.yaml`: biblioteca de plantillas (`formularios/biblioteca.py`).

`sembrar(db, org)` es idempotente: crea lo que falta y pone al día lo sembrado que nadie
ha editado (`editado = False` y huella distinta); lo editado por la empresa no se pisa.
`asegurar_tipos(db, org)` es la versión barata que llaman los servicios antes de crear una
auditoría (las auditorías apuntan a su tipo por (empresa, clave) con clave ajena).
"""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Optional

import yaml
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.auditorias import CLASIFICACIONES, FAMILIAS, AudNivelLpa, AudTipo

logger = logging.getLogger("contecflow.auditorias")

RAIZ = Path(__file__).resolve().parents[2] / "data" / "auditorias"
IDIOMAS = ("es", "en", "zh")
_CACHE: dict[str, Any] = {"firma": None, "datos": None}


def _firma(raiz: Path) -> tuple:
    return tuple(sorted((str(p), p.stat().st_mtime_ns) for p in raiz.glob("*.yaml")))


def _textos_ok(t) -> bool:
    return isinstance(t, dict) and all(isinstance(t.get(i), str) and t[i].strip() for i in IDIOMAS)


def huella(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def _leer(raiz: Path, nombre: str) -> list:
    ruta = raiz / nombre
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf8") as f:
        return yaml.safe_load(f) or []


def _problemas_tipo(t: dict, clave: str, vistas: set) -> list[str]:
    malos = []
    if not clave or clave in vistas:
        malos.append(f"tipo sin clave o repetido ({clave})")
    if t.get("familia") not in FAMILIAS:
        malos.append(f"{clave}: familia «{t.get('familia')}» no válida")
    if not _textos_ok(t.get("nombres")):
        malos.append(f"{clave}: nombres sin es/en/zh")
    if t.get("clasificaciones") and not set(t["clasificaciones"]) <= set(CLASIFICACIONES):
        malos.append(f"{clave}: clasificaciones no válidas")
    return malos


def _tipos_validos(lista: list, errores: list[str]) -> list:
    """Los tipos válidos de la semilla; los problemas de los demás van a `errores`."""
    tipos, vistas = [], set()
    for t in lista:
        clave = str(t.get("clave") or "")
        malos = _problemas_tipo(t, clave, vistas)
        if malos:
            errores.extend(malos)
            continue
        vistas.add(clave)
        tipos.append(t)
    return tipos


def _niveles_validos(lista: list, errores: list[str]) -> list:
    niveles = []
    for n in lista:
        if not isinstance(n.get("nivel"), int) or not _textos_ok(n.get("nombres")):
            errores.append(f"nivel LPA no válido ({n.get('nivel')})")
            continue
        niveles.append(n)
    return niveles


def cargar(raiz: Optional[Path] = None, *, forzar: bool = False) -> dict:
    """{"tipos": [..], "niveles": [..], "errores": [..]} validado."""
    raiz = raiz or RAIZ
    firma = _firma(raiz) if raiz.exists() else ()
    if not forzar and raiz == RAIZ and _CACHE["firma"] == firma and _CACHE["datos"] is not None:
        return _CACHE["datos"]
    errores: list[str] = []
    tipos = _tipos_validos(_leer(raiz, "tipos.yaml"), errores)
    niveles = _niveles_validos(_leer(raiz, "niveles_lpa.yaml"), errores)
    datos = {"tipos": tipos, "niveles": niveles, "errores": errores}
    if raiz == RAIZ:
        _CACHE.update(firma=firma, datos=datos)
    for e in errores:
        logger.warning("Catálogo de auditorías: %s", e)
    return datos


def _valores_tipo(t: dict, orden: int) -> dict:
    """Columnas de `aud_tipos` a partir de la semilla (los valores por defecto, en el modelo)."""
    familia = t["familia"]
    return {
        "familia": familia, "nombres": dict(t["nombres"]), "descripciones": t.get("descripciones"),
        "escala_max": float(t.get("escala_max", 100)), "umbral_verde": float(t.get("umbral_verde", 85)),
        "umbral_ambar": float(t.get("umbral_ambar", 70)),
        "clasificaciones": list(t.get("clasificaciones") or ["nc_mayor", "nc_menor", "observacion", "oportunidad"]),
        # D14: por tipo; activada por defecto (la semilla la apaga en LPA, Gemba, 5S y autoevaluación).
        "exige_independencia": bool(t.get("independencia", True)),
        "exige_firma_auditado": bool(t.get("firma_auditado", False)),
        "exige_ubicacion": bool(t.get("ubicacion", False)),            # D8: apagada por defecto
        "proceso_bpm": t.get("proceso_bpm"), "tipo_retencion": t.get("tipo_retencion"),
        "plantilla_clave": t.get("plantilla"), "color": t.get("color"), "icono": t.get("icono"), "orden": orden,
    }


def sembrar_tipos(db: Session, org: str, *, contenido: Optional[dict] = None) -> dict:
    contenido = contenido or cargar()
    informe = {"creados": 0, "actualizados": 0, "respetados": 0}
    hay = {t.clave: t for t in db.query(AudTipo).filter(AudTipo.organization_id == org).all()}
    nuevos = []
    for orden, t in enumerate(contenido["tipos"]):
        valores = _valores_tipo(t, orden)
        firma = huella(valores)
        fila = hay.get(t["clave"])
        if fila is None:
            nuevos.append(dict(organization_id=org, clave=t["clave"], sembrado=True, editado=False,
                               huella_semilla=firma, activo=True, **valores))
        elif fila.sembrado and not fila.editado and fila.huella_semilla != firma:
            for k, v in valores.items():
                setattr(fila, k, v)
            fila.huella_semilla = firma
            informe["actualizados"] += 1
        elif fila.editado:
            informe["respetados"] += 1
    informe["creados"] += _crear_tipos(db, org, nuevos)
    db.flush()
    return informe


def _crear_tipos(db: Session, org: str, nuevos: list[dict]) -> int:
    """Los tipos que faltan, en lote (10-12-2026: antes un INSERT con su SAVEPOINT por tipo, 23 de 200 consultas
    de la primera visita a `GET /auditorias/catalogo`). Si otra petición sembró a la vez, uno a uno como antes."""
    if not nuevos:
        return 0
    try:
        with db.begin_nested():
            db.add_all([AudTipo(**v) for v in nuevos])
        return len(nuevos)
    except IntegrityError:
        logger.info("Tipos de auditoría sembrados a la vez por otra petición (%s): uno a uno", org)
    creados = 0
    for v in nuevos:
        try:
            with db.begin_nested():
                db.add(AudTipo(**v))
            creados += 1
        except IntegrityError:
            logger.info("Tipo de auditoría %s ya sembrado por otra petición (%s)", v["clave"], org)
    return creados


def sembrar_niveles(db: Session, org: str, *, contenido: Optional[dict] = None) -> int:
    contenido = contenido or cargar()
    hay = {n for (n,) in db.query(AudNivelLpa.nivel).filter(AudNivelLpa.organization_id == org)}
    nuevos = 0
    for n in contenido["niveles"]:
        if n["nivel"] in hay:
            continue
        db.add(AudNivelLpa(organization_id=org, nivel=n["nivel"], nombres=dict(n["nombres"]), rol=n.get("rol"),
                           equipo=n.get("equipo"), frecuencia=n.get("frecuencia"),
                           escala_a_nivel=n.get("escala_a_nivel")))
        nuevos += 1
    db.flush()
    return nuevos


def asegurar_tipos(db: Session, org: str) -> None:
    """Siembra los tipos si a la empresa le falta alguno de la semilla (barato si ya están)."""
    claves = {t["clave"] for t in cargar()["tipos"]}
    hay = {c for (c,) in db.query(AudTipo.clave).filter(AudTipo.organization_id == org)}
    if not claves <= hay:
        sembrar_tipos(db, org)


def sembrar(db: Session, org: str) -> dict:
    """Todo el catálogo de la empresa: tipos, niveles LPA, biblioteca de plantillas y (F3) reglas de escalado por
    defecto (no confirma)."""
    from app.services.auditorias.escalado import sembrar_reglas
    from app.services.formularios import biblioteca
    return {"tipos": sembrar_tipos(db, org), "niveles_lpa": sembrar_niveles(db, org),
            "plantillas": biblioteca.sembrar(db, org), "reglas_escalado": sembrar_reglas(db, org)}


def tipo(db: Session, org: str, clave: str) -> Optional[AudTipo]:
    return db.query(AudTipo).filter(AudTipo.organization_id == org, AudTipo.clave == clave).first()


def a_dict(t: AudTipo) -> dict:
    return {"id": t.id, "clave": t.clave, "familia": t.familia, "nombres": t.nombres or {},
            "descripciones": t.descripciones or {}, "escala_max": t.escala_max, "umbral_verde": t.umbral_verde,
            "umbral_ambar": t.umbral_ambar, "clasificaciones": t.clasificaciones or [],
            "exige_independencia": bool(t.exige_independencia), "exige_firma_auditado": bool(t.exige_firma_auditado),
            "exige_ubicacion": bool(t.exige_ubicacion), "proceso_bpm": t.proceso_bpm,
            "tipo_retencion": t.tipo_retencion, "plantilla_clave": t.plantilla_clave, "color": t.color,
            "icono": t.icono, "orden": t.orden, "activo": bool(t.activo), "sembrado": bool(t.sembrado),
            "editado": bool(t.editado)}


def sincronizar_todas(db: Session) -> int:
    """Al arrancar: siembra o pone al día el catálogo de auditorías de cada empresa (D5: semilla completa).

    Idempotente y barato cuando no hay cambios; respeta lo editado. Devuelve las empresas tocadas.
    """
    from app.db.contexto_de_tenant import con_empresa
    from app.db.session import sin_filtro_de_tenant
    from app.models.mfa import Organization
    with sin_filtro_de_tenant(db):
        orgs = [o for (o,) in db.query(Organization.id).all()]
    tocadas = 0
    for org in orgs:
        try:
            with con_empresa(db, org):
                inf = sembrar(db, org)
                db.commit()
            if inf["tipos"]["creados"] or inf["tipos"]["actualizados"] or inf["niveles_lpa"] \
                    or inf["plantillas"]["creadas"] or inf["plantillas"]["actualizadas"]:
                tocadas += 1
        except Exception:
            db.rollback()
            logger.warning("Auditorías: no se pudo sembrar el catálogo de %s", org, exc_info=True)
    return tocadas
