"""Certificaciones: biblioteca de marcos y controles (§3.1).

Fuente: `app/data/certificaciones/` (formato en docs/CERTIFICACIONES_CONTENIDO.md §2):
`marcos.yaml`, `controles.yaml`, `plantillas/<clave>.yaml` y `documentos/<clave>.md`.

- `cargar()` lee y VALIDA el contenido (se cachea por fecha de los ficheros):
  claves únicas, correspondencias a marcos y niveles que existen, plantillas con
  parámetros tipados, `aplica_si` válidas, dependencias y controles que existen,
  RACI con `R`/`A` de un solo rol. Los errores dejan fuera lo que está mal (y se
  ven en `GET /certificaciones/catalogo/validacion`); los avisos no.
- `sembrar(db, org)` siembra por empresa, idempotente: crea lo que falta y pone al
  día lo sembrado que nadie ha editado (`editado = False` y huella distinta). Si un
  marco cambia de versión, guarda la anterior y marca sus correspondencias nuevas o
  retiradas como `afectado_por_version` (lo que hay que revisar).
- `sincronizar_sembrado(db)` lo mismo para cada empresa que ya sembró (al arrancar),
  igual que `bpmn_process_service.sincronizar_catalogo_sembrado`.
- GRC: los marcos ISO 27001 y SOC 2 de `app/core/marcos_de_cumplimiento.py` entran
  en la biblioteca (`migrar_grc`) y cada `compliance_evidence` queda enlazada como
  evidencia de su control (`importar_evidencias_grc`), sin copiar ni borrar nada.
- `importar_texto_oficial`: el texto con licencia de una empresa (solo en su
  espacio), y la corrección de identificadores sin perder enlaces.
- Biblioteca editable (30-11-2026, docs/CERTIFICACIONES.md §3.1.1): `crear_marco`,
  `editar_marco`, `borrar_marco` (solo propios sin uso), `crear_control`, `editar_control`
  y `anadir_`/`editar_`/`quitar_correspondencia`, con la validación de `cargar()`. Un
  control editado (datos o correspondencias) ya no recibe correspondencias de la semilla.
"""
from __future__ import annotations

from app.db.buscar_texto import contiene
import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.certificaciones import CertControl, CertCorrespondencia, CertEvidencia, CertMarco
from app.models.certificaciones import _id as _id_nuevo
from app.services.certificaciones import expresiones
from app.services.certificaciones.comun import auditar, dump, json_de, org_de
from app.services.certificaciones.contecflow_proveedor_datos import datos as datos_de_contecflow_proveedor
from app.services.textos_de_salida import texto_para

logger = logging.getLogger("contecflow.certificaciones")

RAIZ = Path(__file__).resolve().parents[2] / "data" / "certificaciones"

#: Medidas que la plataforma sabe tomar sola (`medible_por_plataforma`); ver `programas.medir`.
MEDIDAS: tuple[str, ...] = (
    "copias_seguridad", "gestion_cambios_cab", "gestion_incidentes", "gestion_vulnerabilidades",
    "analitica_gobernada", "inventario_activos_cmdb", "mfa_cobertura", "politica_contrasenas", "recertificacion_accesos",
    "registro_auditoria_inmutable", "retencion_datos", "revision_proveedores", "sod_conflictos",
    # 30-11-2026 (migración 227, docs/BPM.md §12.6): procesos documentados en el BPM, con responsable y versiones.
    "procesos_documentados",
    # 30-11-2026 (Auditorías F6, docs/AUDITORIAS.md §15.3): las auditorías como evidencia automática.
    "programa_auditoria_interna", "acciones_correctivas_a_tiempo", "lpa_al_dia",
)
TIPOS_DE_PARAMETRO = ("entero", "booleano", "opcion")
TIPOS_DE_DOCUMENTO = ("politica", "procedimiento", "registro")
ROLES_RACI = ("direccion", "responsable_seguridad", "responsable_cumplimiento", "ti", "ot", "rrhh", "finanzas",
              "auditoria_interna", "propietario_proceso", "proveedor")
_CLAVE = re.compile(r"^[a-z0-9][a-z0-9_\-]*$")

_CACHE: dict[str, Any] = {"firma": None, "datos": None}


# ── Carga y validación ───────────────────────────────────────────────────────

def _firma(raiz: Path) -> tuple:
    return tuple(sorted((str(p), p.stat().st_mtime_ns) for p in raiz.rglob("*") if p.is_file()))


def _leer(ruta: Path):
    with ruta.open(encoding="utf8") as f:
        return yaml.safe_load(f)


def huella(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def cargar(raiz: Optional[Path] = None, *, forzar: bool = False) -> dict:
    """Contenido validado: {marcos, controles, plantillas, documentos, errores, avisos}."""
    raiz = raiz or RAIZ
    firma = _firma(raiz) if raiz.exists() else ()
    if not forzar and raiz == RAIZ and _CACHE["firma"] == firma and _CACHE["datos"] is not None:
        return _CACHE["datos"]
    datos = validar(raiz)
    if raiz == RAIZ:
        _CACHE.update(firma=firma, datos=datos)
    if datos["errores"]:
        logger.warning("Certificaciones: %s errores en el contenido (%s…)", len(datos["errores"]), datos["errores"][0])
    return datos


def _leer_lista(ruta: Path, errores: list) -> list:
    """El YAML de `ruta` si es una lista; si no se puede leer, el error y una lista vacía."""
    try:
        crudos = _leer(ruta) or []
    except (OSError, yaml.YAMLError) as e:
        errores.append(f"{ruta.name}: {e}")
        return []
    return crudos if isinstance(crudos, list) else []


def _validar_marcos(crudos: list, errores: list) -> dict:
    marcos: dict[str, dict] = {}
    for i, m in enumerate(crudos):
        clave = (m or {}).get("clave")
        if not isinstance(clave, str) or not _CLAVE.match(clave) or not (m.get("nombre") or "").strip():
            errores.append(f"marcos[{i}]: falta clave o nombre")
            continue
        if clave in marcos:
            errores.append(f"marcos: clave repetida {clave}")
            continue
        niveles = m.get("niveles") or []
        if not isinstance(niveles, list) or not all(isinstance(n, str) for n in niveles):
            errores.append(f"marcos.{clave}: niveles no es una lista de textos")
            continue
        marcos[clave] = {"clave": clave, "nombre": m["nombre"], "version": str(m.get("version") or "") or None,
                         "publico": bool(m.get("publico")), "niveles": niveles,
                         "descripcion": m.get("descripcion"), "partes": m.get("partes") or []}
    return marcos


def _validar_correspondencias(clave: str, c: dict, marcos: dict, errores: list, avisos: list) -> list:
    corr, vistos = [], set()
    for j, r in enumerate(c.get("correspondencias") or []):
        marco, idc, nivel = (r or {}).get("marco"), (r or {}).get("id_control"), (r or {}).get("nivel")
        if marco not in marcos or idc in (None, ""):
            errores.append(f"controles.{clave}.correspondencias[{j}]: marco desconocido o sin id")
            continue
        if nivel is not None and marcos[marco]["niveles"] and str(nivel) not in marcos[marco]["niveles"]:
            errores.append(f"controles.{clave}.correspondencias[{j}]: nivel {nivel} no es de {marco}")
            continue
        if (marco, str(idc)) in vistos:
            avisos.append(f"controles.{clave}: correspondencia repetida {marco} {idc}")
            continue
        vistos.add((marco, str(idc)))
        corr.append({"marco": marco, "id_control": str(idc), "nivel": str(nivel) if nivel is not None else None})
    return corr


def _validar_controles(crudos: list, marcos: dict, errores: list, avisos: list) -> dict:
    controles: dict[str, dict] = {}
    for i, c in enumerate(crudos):
        clave = (c or {}).get("clave_comun")
        if not isinstance(clave, str) or not _CLAVE.match(clave) or not (c.get("titulo") or "").strip():
            errores.append(f"controles[{i}]: falta clave_comun o titulo")
            continue
        if clave in controles:
            errores.append(f"controles: clave repetida {clave}")
            continue
        medida = c.get("medible_por_plataforma")
        if medida and medida not in MEDIDAS:
            avisos.append(f"controles.{clave}: medida desconocida {medida} (no se medirá)")
        corr = _validar_correspondencias(clave, c, marcos, errores, avisos)
        sugerida = c.get("evidencia_sugerida") or []
        controles[clave] = {"clave_comun": clave, "titulo": c["titulo"], "descripcion": c.get("descripcion"),
                            "dominio": c.get("dominio"),
                            "evidencia_sugerida": [str(x) for x in sugerida] if isinstance(sugerida, list) else [],
                            "medible_por_plataforma": medida if medida in MEDIDAS else None,
                            "correspondencias": corr}
    return controles


def _ficheros(carpeta: Path, patron: str) -> list:
    return sorted(carpeta.glob(patron)) if carpeta.exists() else []


def _leer_documentos(raiz: Path, avisos: list) -> dict:
    documentos: dict[str, str] = {}
    for ruta in _ficheros(raiz / "documentos", "*.md"):
        try:
            documentos[ruta.stem] = ruta.read_text(encoding="utf8")
        except OSError as e:
            avisos.append(f"documentos/{ruta.name}: {e}")
    return documentos


def _leer_plantillas(raiz: Path, marcos: dict, controles: dict, documentos: dict, errores: list,
                     avisos: list) -> dict:
    plantillas: dict[str, dict] = {}
    for ruta in _ficheros(raiz / "plantillas", "*.yaml"):
        try:
            p = _leer(ruta) or {}
        except (OSError, yaml.YAMLError) as e:
            errores.append(f"plantillas/{ruta.name}: {e}")
            continue
        fallos = _validar_plantilla(p, marcos, controles, documentos, avisos)
        if fallos:
            errores.extend(f"plantillas/{ruta.name}: {f}" for f in fallos)
            continue
        plantillas[p["clave"]] = p
    return plantillas


def validar(raiz: Path) -> dict:
    errores: list[str] = []
    avisos: list[str] = []
    marcos = _validar_marcos(_leer_lista(raiz / "marcos.yaml", errores), errores)
    controles = _validar_controles(_leer_lista(raiz / "controles.yaml", errores), marcos, errores, avisos)
    documentos = _leer_documentos(raiz, avisos)
    plantillas = _leer_plantillas(raiz, marcos, controles, documentos, errores, avisos)
    return {"marcos": marcos, "controles": controles, "plantillas": plantillas, "documentos": documentos,
            "errores": errores, "avisos": avisos, "huella": huella([marcos, controles])}


def _fallos_de_parametros(p: dict, fallos: list) -> set:
    """Valida `parametros[]` y devuelve sus claves (las que puede usar `aplica_si`)."""
    nombres = set()
    for par in p.get("parametros") or []:
        if not isinstance(par, dict) or not par.get("clave") or par.get("tipo") not in TIPOS_DE_PARAMETRO:
            fallos.append(f"parámetro no válido {par}")
            continue
        if par["tipo"] == "opcion" and not par.get("opciones"):
            fallos.append(f"parámetro {par['clave']}: opción sin opciones")
        try:
            normalizar_parametro(par, par.get("por_defecto"))
        except ValueError:
            fallos.append(f"parámetro {par['clave']}: por_defecto no válido")
        nombres.add(par["clave"])
    return nombres


def _fallos_de_raci(tc: str, raci: dict, fallos: list) -> None:
    if not isinstance(raci.get("R"), str) or not isinstance(raci.get("A"), str):
        fallos.append(f"{tc}: RACI necesita R y A de un solo rol")
    for k in ("C", "I"):
        if raci.get(k) is not None and not isinstance(raci.get(k), list):
            fallos.append(f"{tc}: RACI {k} debe ser una lista")


def _fallos_de_tarea(t: dict, nombres: set, controles: dict, fallos: list) -> None:
    """RACI, controles, `aplica_si` y días de una tarea con clave y nombre."""
    tc = t["clave"]
    _fallos_de_raci(tc, t.get("raci") or {}, fallos)
    for c in t.get("controles") or []:
        if c not in controles:
            fallos.append(f"{tc}: control desconocido {c}")
    if t.get("aplica_si"):
        motivo = expresiones.validar(t["aplica_si"], nombres)
        if motivo:
            fallos.append(f"{tc}: aplica_si no válida ({motivo})")
    if t.get("dias") is not None and (not isinstance(t["dias"], int) or t["dias"] < 0):
        fallos.append(f"{tc}: días no válidos")


def _fallos_de_fase(f: dict, tareas: dict, nombres: set, controles: dict, fallos: list) -> None:
    """Las tareas de una fase (claves únicas en la plantilla, nombres únicos en la fase)."""
    titulos = set()
    for t in f.get("tareas") or []:
        tc = t.get("clave")
        if not tc or not t.get("nombre"):
            fallos.append(f"{f['clave']}: tarea sin clave o nombre")
            continue
        if tc in tareas:
            fallos.append(f"tarea repetida {tc}")
        if t["nombre"] in titulos:
            fallos.append(f"{f['clave']}: nombre de tarea repetido «{t['nombre']}»")
        titulos.add(t["nombre"])
        tareas[tc] = t
        _fallos_de_tarea(t, nombres, controles, fallos)


def _fallos_de_documentos(p: dict, clave: str, controles: dict, documentos: dict, avisos: list,
                          fallos: list) -> None:
    for d in p.get("documentos") or []:
        if not d.get("clave") or not d.get("nombre") or d.get("tipo") not in TIPOS_DE_DOCUMENTO:
            fallos.append(f"documento no válido {d.get('clave')}")
            continue
        if d["clave"] not in documentos:
            avisos.append(f"plantilla {clave}: documento sin plantilla documentos/{d['clave']}.md")
        for c in d.get("controles") or []:
            if c not in controles:
                fallos.append(f"documento {d['clave']}: control desconocido {c}")


def _validar_plantilla(p: dict, marcos: dict, controles: dict, documentos: dict, avisos: list) -> list[str]:
    clave = p.get("clave")
    if not isinstance(clave, str) or not _CLAVE.match(clave) or not (p.get("nombre") or "").strip():
        return ["falta clave o nombre"]
    fallos: list[str] = [f"marco desconocido {m}" for m in p.get("marcos") or [] if m not in marcos]
    nombres = _fallos_de_parametros(p, fallos)
    tareas: dict[str, dict] = {}
    for f in p.get("fases") or []:
        if not f.get("clave") or not f.get("nombre"):
            fallos.append("fase sin clave o nombre")
            continue
        _fallos_de_fase(f, tareas, nombres, controles, fallos)
    for tc, t in tareas.items():
        for d in t.get("depende_de") or []:
            if d not in tareas:
                fallos.append(f"{tc}: depende de una tarea desconocida {d}")
    _fallos_de_documentos(p, clave, controles, documentos, avisos, fallos)
    fallos += ["riesgo sin título" for r in p.get("riesgos") or [] if not r.get("titulo")]
    return fallos


class ParametroNoValido(ValueError):
    """Valor de parámetro de plantilla que no vale (24-11-2026). No llega a la pantalla: quien llama
    lo convierte en `error(422, "cert_parametro_no_valido")` (generación) o en un fallo de validación."""


def normalizar_parametro(par: dict, valor):
    """Convierte y comprueba el valor de un parámetro de plantilla (`ParametroNoValido` si no vale)."""
    tipo = par.get("tipo")
    if tipo == "entero":
        if isinstance(valor, bool):
            raise ParametroNoValido(par.get("clave"))
        v = int(valor)
        if v < 0:
            raise ParametroNoValido(par.get("clave"))
        return v
    if tipo == "booleano":
        if isinstance(valor, bool):
            return valor
        if str(valor).lower() in ("true", "1", "si", "sí"):
            return True
        if str(valor).lower() in ("false", "0", "no"):
            return False
        raise ParametroNoValido(par.get("clave"))
    if tipo == "opcion":
        if valor not in (par.get("opciones") or []):
            raise ParametroNoValido(par.get("clave"))
        return valor
    raise ParametroNoValido(par.get("clave"))


# ── Siembra por empresa ──────────────────────────────────────────────────────

def _campos_marco(m: dict) -> dict:
    return {"nombre": m["nombre"], "version": m["version"], "publico": m["publico"],
            "niveles": dump(m["niveles"]), "descripcion": m.get("descripcion")}


def _campos_control(c: dict) -> dict:
    return {"titulo": c["titulo"][:300], "descripcion": c.get("descripcion"), "dominio": c.get("dominio"),
            "evidencia_sugerida": dump(c.get("evidencia_sugerida") or []),
            "medible_por_plataforma": c.get("medible_por_plataforma")}


def sembrar_y_confirmar(db: Session, org: str, *, usuario=None) -> dict:
    """`sembrar` desde la API (`POST /certificaciones/catalogo/sembrar`): siembra y confirma (01-12-2026: la
    transacción, aquí y no en el endpoint)."""
    informe = sembrar(db, org, usuario=usuario)
    db.commit()
    return informe


def _sembrar_marcos(db: Session, org: str, datos: dict, informe: dict) -> tuple[dict, set]:
    """Crea o pone al día los marcos sembrados sin editar. (marcos por clave, claves con versión nueva)."""
    por_clave = {m.clave: m for m in db.query(CertMarco).filter(CertMarco.organization_id == org).all()}
    version_cambiada: set[str] = set()
    for clave, m in datos["marcos"].items():
        h = huella(m)
        fila = por_clave.get(clave)
        if fila is None:
            fila = CertMarco(organization_id=org, clave=clave, sembrado=True, huella_semilla=h, **_campos_marco(m))
            db.add(fila)
            por_clave[clave] = fila
            informe["marcos_creados"] += 1
        elif fila.sembrado and not fila.editado and fila.huella_semilla != h:
            if (fila.version or None) != m["version"]:
                fila.version_anterior = fila.version
                version_cambiada.add(clave)
            for k, v in _campos_marco(m).items():
                setattr(fila, k, v)
            fila.huella_semilla = h
            informe["marcos_actualizados"] += 1
    db.flush()
    return por_clave, version_cambiada


def _sembrar_control(db: Session, org: str, clave: str, c: dict, controles: dict, informe: dict) -> CertControl:
    h = huella(c)
    fila = controles.get(clave)
    if fila is None:
        # 10-12-2026: id puesto aquí y sin `flush` por control (antes un INSERT por fila: 448 consultas al abrir la
        # biblioteca por primera vez); `sembrar` vuelca todos los controles juntos antes de las correspondencias.
        fila = CertControl(id=_id_nuevo(), organization_id=org, clave_comun=clave, sembrado=True, huella_semilla=h,
                           **_campos_control(c))
        db.add(fila)
        controles[clave] = fila
        informe["controles_creados"] += 1
    elif fila.sembrado and not fila.editado and fila.huella_semilla != h:
        for k, v in _campos_control(c).items():
            setattr(fila, k, v)
        fila.huella_semilla = h
        informe["controles_actualizados"] += 1
    return fila


@dataclass
class _Siembra:
    """Lo que comparten los pasos de `sembrar` de una empresa."""
    db: Session
    org: str
    informe: dict
    por_clave: dict
    version_cambiada: set
    existentes: dict
    vistas: set = field(default_factory=set)


def _sembrar_correspondencias(s: _Siembra, fila: CertControl, c: dict) -> None:
    for r in c["correspondencias"]:
        marco = s.por_clave.get(r["marco"])
        if marco is None or not marco.sembrado:
            continue
        k = (marco.id, r["id_control"], fila.id)
        s.vistas.add(k)
        hay = s.existentes.get(k)
        if hay is None:
            nueva = CertCorrespondencia(organization_id=s.org, control_id=fila.id, marco_id=marco.id,
                                        id_control=r["id_control"], id_semilla=r["id_control"],
                                        nivel=r["nivel"], version_marco=marco.version, sembrado=True,
                                        afectado_por_version=r["marco"] in s.version_cambiada)
            s.db.add(nueva)
            s.existentes[k] = nueva
            s.informe["correspondencias_creadas"] += 1
            s.informe["afectadas_por_version"] += int(nueva.afectado_por_version)
        elif hay.sembrado and hay.nivel != r["nivel"]:
            hay.nivel = r["nivel"]


def _retirar_correspondencias(s: _Siembra, controles: dict) -> None:
    """Correspondencias sembradas que la semilla ya no trae: fuera si no tienen texto
    oficial; si lo tienen (o el marco cambió de versión), se marcan para revisar."""
    marcos_sembrados = {m.id for m in s.por_clave.values() if m.sembrado}
    controles_editados = {c.id for c in controles.values() if c.editado}
    for k, r in s.existentes.items():
        if k in s.vistas or not r.sembrado or r.marco_id not in marcos_sembrados:
            continue
        if r.control_id in controles_editados:
            continue
        if r.texto_oficial or any(m.id == r.marco_id and m.clave in s.version_cambiada
                                  for m in s.por_clave.values()):
            if not r.afectado_por_version:
                r.afectado_por_version = True
                s.informe["afectadas_por_version"] += 1
        else:
            s.db.delete(r)
            s.informe["correspondencias_retiradas"] += 1


def sembrar(db: Session, org: str, *, contenido: Optional[dict] = None, usuario=None) -> dict:
    """Siembra o pone al día la biblioteca de `org`. No confirma (lo hace quien llama)."""
    datos = contenido or cargar()
    informe = {"marcos_creados": 0, "marcos_actualizados": 0, "controles_creados": 0, "controles_actualizados": 0,
               "correspondencias_creadas": 0, "correspondencias_retiradas": 0, "afectadas_por_version": 0}
    por_clave, version_cambiada = _sembrar_marcos(db, org, datos, informe)

    controles = {c.clave_comun: c for c in db.query(CertControl).filter(CertControl.organization_id == org).all()}
    existentes = {}
    for r in db.query(CertCorrespondencia).filter(CertCorrespondencia.organization_id == org).all():
        existentes[(r.marco_id, r.id_semilla or r.id_control, r.control_id)] = r
    siembra = _Siembra(db, org, informe, por_clave, version_cambiada, existentes)
    filas = [(_sembrar_control(db, org, clave, c, controles, informe), c) for clave, c in datos["controles"].items()]
    db.flush()   # los controles nuevos, en lote, antes que sus correspondencias
    for fila, c in filas:
        # 30-11-2026 (Biblioteca editable): un control editado por la empresa (sus datos o sus
        # correspondencias) es suyo: la semilla no le añade, cambia ni recrea correspondencias.
        if not fila.editado:
            _sembrar_correspondencias(siembra, fila, c)
    _retirar_correspondencias(siembra, controles)
    db.flush()
    informe.update(migrar_grc(db, org))
    if any(v for k, v in informe.items() if k != "grc_controles_enlazados"):
        auditar(db, usuario, "SEED", "catalogo", org, meta={"informe": informe, "huella": datos.get("huella")})
    return informe


def sembrado(db: Session, org: str) -> bool:
    return db.query(CertMarco.id).filter(CertMarco.organization_id == org, CertMarco.sembrado.is_(True)).first() \
        is not None


def asegurar_sembrado(db: Session, org: str) -> None:
    """La primera vez que una empresa abre el módulo se siembra su biblioteca.

    24-11-2026: la pantalla lanza varias peticiones a la vez al abrirse y todas
    intentaban sembrar: la segunda chocaba con el único (organización, clave) y
    respondía 500. Si otra petición ya sembró, se deshace lo propio y se sigue.
    """
    if sembrado(db, org):
        return
    from sqlalchemy.exc import IntegrityError
    try:
        sembrar(db, org)
        db.commit()
    except IntegrityError:
        db.rollback()
        if not sembrado(db, org):
            raise


def sincronizar_sembrado(db: Session) -> int:
    """Al arrancar: pone al día la biblioteca sembrada de cada empresa que ya la tiene."""
    from app.db.contexto_de_tenant import con_empresa
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        orgs = [r[0] for r in db.query(CertMarco.organization_id).filter(CertMarco.sembrado.is_(True)).distinct()]
    total = 0
    for org in orgs:
        with con_empresa(db, org):
            inf = sembrar(db, org)
            db.commit()
            total += inf["marcos_actualizados"] + inf["controles_actualizados"] + inf["correspondencias_creadas"]
    return total


# ── GRC: ISO 27001 y SOC 2 de «Marcos y evidencias» ──────────────────────────

#: SOC 2 no está en el contenido común: entra desde el GRC. Cada criterio se cuelga
#: del control común que cubre el mismo requisito de ISO 27001 (Anexo A).
SOC2_A_ISO = {"SOC2-CC6.1": "A.8.5", "SOC2-CC6.2": "A.5.18", "SOC2-CC6.3": "A.5.15", "SOC2-CC7.2": "A.8.16"}
_MARCOS_GRC = {"ISO27001": "iso27001", "SOC2": "soc2"}


def _id_grc(legado: str) -> str:
    """«ISO27001-A.5.17» → «A.5.17»; «SOC2-CC6.1» → «CC6.1»."""
    return legado.split("-", 1)[1] if "-" in legado else legado


def _control_por_iso(db: Session, org: str, iso: Optional[CertMarco], id_iso: str) -> Optional[CertControl]:
    if iso is None:
        return None
    return (db.query(CertControl).join(CertCorrespondencia, CertCorrespondencia.control_id == CertControl.id)
            .filter(CertCorrespondencia.organization_id == org, CertCorrespondencia.marco_id == iso.id,
                    CertCorrespondencia.id_control == id_iso)
            .order_by(CertControl.clave_comun).first())


def control_de_grc(db: Session, org: str, framework: str, control_id: str) -> Optional[CertControl]:
    """El control común de un identificador del GRC (aplica los alias de `marcos_de_cumplimiento`)."""
    from app.core import marcos_de_cumplimiento as marcos
    legado = marcos.canonico(control_id)
    clave_marco = _MARCOS_GRC.get((framework or "").upper())
    if not clave_marco:
        return None
    marco = db.query(CertMarco).filter(CertMarco.organization_id == org, CertMarco.clave == clave_marco).first()
    if marco is None:
        return None
    r = db.query(CertCorrespondencia).filter(CertCorrespondencia.organization_id == org,
                                             CertCorrespondencia.marco_id == marco.id,
                                             CertCorrespondencia.id_control == _id_grc(legado)).first()
    return db.get(CertControl, r.control_id) if r else None


def migrar_grc(db: Session, org: str) -> dict:
    """Los marcos ISO 27001 y SOC 2 del GRC en la biblioteca (idempotente) y sus evidencias enlazadas."""
    from app.core import marcos_de_cumplimiento as marcos
    enlazados = 0
    filas = {m.clave: m for m in db.query(CertMarco).filter(CertMarco.organization_id == org,
                                                           CertMarco.clave.in_(_MARCOS_GRC.values())).all()}
    if "soc2" not in filas:
        filas["soc2"] = CertMarco(organization_id=org, clave="soc2", nombre="SOC 2 (Trust Services Criteria 2017)",
                                  version="2017", publico=False, niveles=dump([]), sembrado=True,
                                  descripcion=texto_para(db, "cert.migrado_marco", org_id=org))
        db.add(filas["soc2"])
    if "iso27001" not in filas:
        filas["iso27001"] = CertMarco(organization_id=org, clave="iso27001", nombre="ISO/IEC 27001:2022",
                                      version="2022", publico=False, niveles=dump(["clausulas", "anexo_a"]),
                                      sembrado=True, descripcion=texto_para(db, "cert.migrado_marco", org_id=org))
        db.add(filas["iso27001"])
    db.flush()
    iso = filas["iso27001"]
    for fw, ids in marcos.CONTROLES.items():
        marco = filas[_MARCOS_GRC[fw]]
        for legado in ids:
            idc = _id_grc(legado)
            hay = db.query(CertCorrespondencia.id).filter(CertCorrespondencia.organization_id == org,
                                                          CertCorrespondencia.marco_id == marco.id,
                                                          CertCorrespondencia.id_control == idc).first()
            if hay is not None:
                continue
            control = _control_por_iso(db, org, iso, SOC2_A_ISO.get(legado, idc)) if fw == "SOC2" else None
            if control is None:
                clave = "grc-" + re.sub(r"[^a-z0-9]+", "-", legado.lower()).strip("-")
                control = db.query(CertControl).filter(CertControl.organization_id == org,
                                                       CertControl.clave_comun == clave).first()
                if control is None:
                    control = CertControl(organization_id=org, clave_comun=clave, titulo=legado.replace("-", " ", 1),
                                          descripcion=texto_para(db, "cert.migrado_control", org_id=org),
                                          dominio="cumplimiento", sembrado=True)
                    db.add(control)
                    db.flush()
            db.add(CertCorrespondencia(organization_id=org, control_id=control.id, marco_id=marco.id,
                                       id_control=idc, id_semilla=idc, version_marco=marco.version, sembrado=True))
            enlazados += 1
    db.flush()
    return {"grc_controles_enlazados": enlazados, "grc_evidencias_enlazadas": importar_evidencias_grc(db, org)}


_TIPO_DE_GRC = {"policy": "documento", "report": "informe_sistema", "audit_log": "registro", "ticket": "registro",
                "screenshot": "registro", "other": "registro"}


def importar_evidencias_grc(db: Session, org: str) -> int:
    """Cada `compliance_evidence` de la empresa, enlazada (una vez) como evidencia de su control común."""
    from app.models.governance import ComplianceEvidence
    ya = {r[0] for r in db.query(CertEvidencia.compliance_evidence_id).filter(
        CertEvidencia.organization_id == org, CertEvidencia.compliance_evidence_id.isnot(None)).all()}
    n = 0
    for ev in db.query(ComplianceEvidence).filter(ComplianceEvidence.organization_id == org).all():
        if ev.id in ya:
            continue
        control = control_de_grc(db, org, ev.framework, ev.control_id)
        if control is None:
            continue
        sha = ev.artifact_hash if ev.artifact_hash and len(ev.artifact_hash) == 64 else None
        db.add(CertEvidencia(organization_id=org, control_id=control.id, titulo=(ev.title or ev.control_id)[:300],
                             tipo=_TIPO_DE_GRC.get(ev.evidence_type, "registro"), origen="grc",
                             compliance_evidence_id=ev.id, uri=ev.artifact_uri, sha256=sha,
                             valida_desde=ev.created_at.date() if ev.created_at else None,
                             creado_por=ev.created_by))
        n += 1
    if n:
        db.flush()
    return n


# ── Consultas ────────────────────────────────────────────────────────────────

def serializar_marco(m: CertMarco) -> dict:
    return {"id": m.id, "clave": m.clave, "nombre": m.nombre, "version": m.version,
            "version_anterior": m.version_anterior, "publico": m.publico, "niveles": json_de(m.niveles, []),
            "descripcion": m.descripcion, "sembrado": m.sembrado, "editado": m.editado, "activo": m.activo}


def marcos(db: Session, usuario) -> list[dict]:
    """Marcos de la empresa con cuántas correspondencias tienen (`controles`), cuántos controles
    ACTIVOS distintos las cubren (`controles_activos`) y si se usan (`en_uso`: programa, auditoría o
    certificado; un marco propio en uso no se puede borrar)."""
    org = org_de(usuario)
    asegurar_sembrado(db, org)
    filas = db.query(CertMarco).filter(CertMarco.organization_id == org).order_by(CertMarco.clave).all()
    from sqlalchemy import func
    cuentas = dict(db.query(CertCorrespondencia.marco_id, func.count(CertCorrespondencia.id))
                   .filter(CertCorrespondencia.organization_id == org).group_by(CertCorrespondencia.marco_id).all())
    activos = dict(db.query(CertCorrespondencia.marco_id, func.count(func.distinct(CertCorrespondencia.control_id)))
                   .join(CertControl, CertControl.id == CertCorrespondencia.control_id)
                   .filter(CertCorrespondencia.organization_id == org, CertControl.activo.is_(True))
                   .group_by(CertCorrespondencia.marco_id).all())
    usados = _marcos_en_uso(db, org)
    return [{**serializar_marco(m), "controles": cuentas.get(m.id, 0), "controles_activos": activos.get(m.id, 0),
             "en_uso": m.id in usados or m.clave in usados} for m in filas]


def serializar_control(c: CertControl, corr: list[CertCorrespondencia], marcos_por_id: dict) -> dict:
    return {"id": c.id, "clave_comun": c.clave_comun, "titulo": c.titulo, "descripcion": c.descripcion,
            "dominio": c.dominio, "evidencia_sugerida": json_de(c.evidencia_sugerida, []),
            "medible_por_plataforma": c.medible_por_plataforma, "sembrado": c.sembrado, "editado": c.editado,
            "activo": c.activo,
            "correspondencias": [{"id": r.id, "marco": marcos_por_id[r.marco_id].clave if r.marco_id in marcos_por_id
                                  else None, "id_control": r.id_control, "id_semilla": r.id_semilla,
                                  "nivel": r.nivel, "texto_oficial": r.texto_oficial,
                                  "afectado_por_version": r.afectado_por_version} for r in corr]}


def controles(db: Session, usuario, *, marco: Optional[str] = None, dominio: Optional[str] = None,
              q: Optional[str] = None, afectados: bool = False) -> list[dict]:
    org = org_de(usuario)
    asegurar_sembrado(db, org)
    marcos_por_id = {m.id: m for m in db.query(CertMarco).filter(CertMarco.organization_id == org).all()}
    corr: dict[str, list] = {}
    for r in db.query(CertCorrespondencia).filter(CertCorrespondencia.organization_id == org).all():
        corr.setdefault(r.control_id, []).append(r)
    query = db.query(CertControl).filter(CertControl.organization_id == org)
    if dominio:
        query = query.filter(CertControl.dominio == dominio)
    if q:
        query = query.filter(contiene(CertControl.titulo, q) | contiene(CertControl.clave_comun, q))
    salida = []
    for c in query.order_by(CertControl.clave_comun).all():
        propias = corr.get(c.id, [])
        if marco and not any(marcos_por_id.get(r.marco_id) and marcos_por_id[r.marco_id].clave == marco
                             for r in propias):
            continue
        if afectados and not any(r.afectado_por_version for r in propias):
            continue
        salida.append(serializar_control(c, propias, marcos_por_id))
    return salida


def revisar_version(db: Session, usuario, correspondencia_id: str) -> dict:
    """Quita la marca «afectada por cambio de versión» tras revisarla."""
    from app.services.certificaciones.comun import propio
    r = propio(db, CertCorrespondencia, correspondencia_id, usuario, "correspondencia")
    r.afectado_por_version = False
    m = db.get(CertMarco, r.marco_id)
    r.version_marco = m.version if m else r.version_marco
    auditar(db, usuario, "REVIEW", "correspondencia", r.id, r.id_control)
    db.commit()
    return {"ok": True}


def importar_texto_oficial(db: Session, usuario, filas: list[dict], licencia: Optional[dict] = None) -> dict:
    """Texto oficial con licencia de la empresa: [{marco, id_control, texto_oficial?, id_control_nuevo?}].

    Cruza por (marco, id_control) —o por el id de la semilla— y, con
    `id_control_nuevo`, corrige el identificador sin perder el enlace al control
    (la semilla lo sigue reconociendo por `id_semilla`). Los que no casan se informan.
    """
    org = org_de(usuario)
    asegurar_sembrado(db, org)
    por_clave = {m.clave: m for m in db.query(CertMarco).filter(CertMarco.organization_id == org).all()}
    actualizados, renombrados, sin_casar = 0, 0, []
    for i, f in enumerate(filas or []):
        marco = por_clave.get(str(f.get("marco") or ""))
        idc = str(f.get("id_control") or "").strip()
        if marco is None or not idc:
            sin_casar.append({"fila": i, "marco": f.get("marco"), "id_control": idc})
            continue
        rs = db.query(CertCorrespondencia).filter(
            CertCorrespondencia.organization_id == org, CertCorrespondencia.marco_id == marco.id,
            (CertCorrespondencia.id_control == idc) | (CertCorrespondencia.id_semilla == idc)).all()
        if not rs:
            sin_casar.append({"fila": i, "marco": marco.clave, "id_control": idc})
            continue
        for r in rs:
            if f.get("texto_oficial") is not None:
                r.texto_oficial = str(f["texto_oficial"])
                actualizados += 1
            nuevo = str(f.get("id_control_nuevo") or "").strip()
            if nuevo and nuevo != r.id_control:
                if r.id_semilla is None:
                    r.id_semilla = r.id_control
                r.id_control = nuevo[:60]
                renombrados += 1
    auditar(db, usuario, "IMPORT", "texto_oficial", org,
            meta={"actualizados": actualizados, "renombrados": renombrados, "sin_casar": len(sin_casar),
                  "licencia": licencia or {}})
    db.commit()
    return {"actualizados": actualizados, "renombrados": renombrados, "sin_casar": sin_casar}


# ── Gestión de la biblioteca (30-11-2026) ────────────────────────────────────
# La pestaña «Biblioteca» era de solo lectura: los marcos venían solo de `marcos.yaml`
# y los controles de la semilla. Ahora la empresa (con `certificaciones.administrar`):
# - crea, edita, desactiva y reactiva marcos PROPIOS (`sembrado = False`) y los borra si
#   nunca se usaron (programa, auditoría o certificado);
# - edita (nombre, versión, niveles, descripción, texto público) y desactiva los marcos
#   SEMBRADOS, que nunca se borran; lo editado queda `editado` y la semilla ya no lo pisa;
# - crea controles propios y añade, edita y quita correspondencias control ↔ marco/nivel
#   con la misma validación que `cargar()`; tocar las correspondencias de un control lo
#   marca `editado` (la semilla deja de tocar sus correspondencias, ver `sembrar`).
# Desactivar no borra nada: lo inactivo no sale en «generar desde norma» ni entra en las
# declaraciones nuevas (`programas.poblar_aplicabilidad`). Todo queda en la auditoría
# encadenada con antes/después.

_MAX_NIVELES = 50
_CAMPOS_DE_CONTENIDO_MARCO = ("nombre", "version", "niveles", "descripcion", "publico")
_CAMPOS_DE_CONTENIDO_CONTROL = ("titulo", "descripcion", "dominio", "evidencia_sugerida", "medible_por_plataforma")


def _texto(valor, campo: str, maximo: int, *, obligatorio: bool = False) -> Optional[str]:
    v = str(valor).strip() if valor is not None else ""
    if not v:
        if obligatorio:
            raise error(422, "cert_campo_no_valido", campo=campo)
        return None
    if len(v) > maximo:
        raise error(422, "cert_campo_no_valido", campo=campo)
    return v


def _clave_nueva(valor, campo: str, maximo: int) -> str:
    clave = str(valor or "").strip().lower()
    if not clave or len(clave) > maximo or not _CLAVE.match(clave):
        raise error(422, "cert_campo_no_valido", campo=campo)
    return clave


def claves_reservadas_de_marco() -> set[str]:
    """Claves que da la plataforma: las de `marcos.yaml`, las del GRC y la de SOC 1 (contecflow
    como proveedor). Un marco propio no puede usarlas: la siembra lo confundiría con el suyo."""
    reservadas = set(cargar()["marcos"]) | set(_MARCOS_GRC.values())
    try:
        reservadas.add(datos_de_contecflow_proveedor()["soc1"]["marco"]["clave"])
    except Exception:  # sin el fichero de SOC 1 no hay clave que reservar
        logger.debug("Certificaciones: sin datos de SOC 1 para reservar su clave", exc_info=True)
    return reservadas


def _clave_de_control_reservada(clave: str) -> bool:
    return clave in cargar()["controles"] or clave.startswith("grc-")


def _niveles(valor) -> list[str]:
    if not isinstance(valor, list) or len(valor) > _MAX_NIVELES:
        raise error(422, "cert_campo_no_valido", campo="niveles")
    salida: list[str] = []
    for n in valor:
        if not isinstance(n, str) or not n.strip() or len(n.strip()) > 30 or n.strip() in salida:
            raise error(422, "cert_campo_no_valido", campo="niveles")
        salida.append(n.strip())
    return salida


def _marcos_en_uso(db: Session, org: str) -> set[str]:
    """Ids y claves de los marcos que usa algo de la empresa: objetivos de un programa (por
    clave, en el JSON), una auditoría o un certificado (por id)."""
    from app.models.auditorias import AudAuditoria
    from app.models.certificaciones import CertCertificado, CertPrograma
    usados: set[str] = set()
    for (objetivos,) in db.query(CertPrograma.objetivos).filter(CertPrograma.organization_id == org).all():
        for o in json_de(objetivos, []) or []:
            if isinstance(o, dict) and o.get("marco"):
                usados.add(str(o["marco"]))
    for modelo in (AudAuditoria, CertCertificado):
        usados |= {r[0] for r in db.query(modelo.marco_id).filter(modelo.organization_id == org,
                                                                  modelo.marco_id.isnot(None)).distinct()}
    return usados


def _marco_con_cuentas(db: Session, m: CertMarco) -> dict:
    from sqlalchemy import func
    n = db.query(func.count(CertCorrespondencia.id)).filter(CertCorrespondencia.marco_id == m.id).scalar() or 0
    activos = (db.query(func.count(func.distinct(CertCorrespondencia.control_id)))
               .join(CertControl, CertControl.id == CertCorrespondencia.control_id)
               .filter(CertCorrespondencia.marco_id == m.id, CertControl.activo.is_(True)).scalar() or 0)
    usados = _marcos_en_uso(db, m.organization_id)
    return {**serializar_marco(m), "controles": n, "controles_activos": activos,
            "en_uso": m.id in usados or m.clave in usados}


def crear_marco(db: Session, usuario, datos: dict) -> dict:
    """Marco propio de la empresa (`sembrado = False`). La clave no se cambia después: la usan
    los objetivos de los programas."""
    org = org_de(usuario)
    asegurar_sembrado(db, org)
    clave = _clave_nueva(datos.get("clave"), "clave", 60)
    if clave in claves_reservadas_de_marco():
        raise error(409, "cert_marco_clave_reservada", clave=clave)
    if db.query(CertMarco.id).filter(CertMarco.organization_id == org, CertMarco.clave == clave).first():
        raise error(409, "cert_marco_repetido", clave=clave)
    m = CertMarco(organization_id=org, clave=clave,
                  nombre=_texto(datos.get("nombre"), "nombre", 200, obligatorio=True),
                  version=_texto(datos.get("version"), "version", 40),
                  publico=bool(datos.get("publico")), niveles=dump(_niveles(datos.get("niveles") or [])),
                  descripcion=_texto(datos.get("descripcion"), "descripcion", 20000),
                  sembrado=False, editado=False, activo=True)
    db.add(m)
    db.flush()
    auditar(db, usuario, "CREATE", "marco", m.id, m.clave, despues=serializar_marco(m))
    db.commit()
    return _marco_con_cuentas(db, m)


def _cambiar_version(m: CertMarco, nueva: Optional[str]) -> None:
    """Al cambiar la versión se guarda la anterior."""
    if (nueva or None) != (m.version or None):
        m.version_anterior = m.version
        m.version = nueva


def _niveles_libres_de_uso(db: Session, m: CertMarco, niveles: list) -> list:
    """Los niveles nuevos, o 422 si quitan alguno que usan las correspondencias del marco."""
    if niveles:
        en_uso = {r[0] for r in db.query(CertCorrespondencia.nivel).filter(
            CertCorrespondencia.marco_id == m.id, CertCorrespondencia.nivel.isnot(None)).distinct()}
        fuera = sorted(en_uso - set(niveles))
        if fuera:
            raise error(422, "cert_marco_nivel_en_uso", nivel=fuera[0])
    return niveles


def _accion_de_activo(antes: dict, despues: dict, m: CertMarco) -> str:
    """Sin cambio de contenido, desactivar o reactivar es su propia acción en la auditoría."""
    if antes["activo"] != despues["activo"]:
        return "REACTIVATE" if m.activo else "DEACTIVATE"
    return "UPDATE"


def editar_marco(db: Session, usuario, marco_id: str, datos: dict) -> dict:
    """Edita un marco (propio o sembrado) y lo desactiva o reactiva (`activo`).

    Un marco sembrado que cambia de contenido queda `editado`: la siembra ya no lo pone al día.
    Al cambiar la versión se guarda la anterior. Los niveles que usan sus correspondencias no
    se pueden quitar (422 `cert_marco_nivel_en_uso`)."""
    from app.services.certificaciones.comun import propio
    m = propio(db, CertMarco, marco_id, usuario, "marco")
    antes = serializar_marco(m)
    if "nombre" in datos and datos["nombre"] is not None:
        m.nombre = _texto(datos["nombre"], "nombre", 200, obligatorio=True)
    if "version" in datos:
        _cambiar_version(m, _texto(datos["version"], "version", 40))
    if "niveles" in datos and datos["niveles"] is not None:
        m.niveles = dump(_niveles_libres_de_uso(db, m, _niveles(datos["niveles"])))
    if "descripcion" in datos:
        m.descripcion = _texto(datos["descripcion"], "descripcion", 20000)
    if "publico" in datos and datos["publico"] is not None:
        m.publico = bool(datos["publico"])
    if "activo" in datos and datos["activo"] is not None:
        m.activo = bool(datos["activo"])
    despues = serializar_marco(m)
    cambio_de_contenido = any(antes.get(k) != despues.get(k) for k in _CAMPOS_DE_CONTENIDO_MARCO)
    if cambio_de_contenido and m.sembrado:
        m.editado = True
        despues["editado"] = True
    accion = "UPDATE" if cambio_de_contenido else _accion_de_activo(antes, despues, m)
    if antes != despues:
        auditar(db, usuario, accion, "marco", m.id, m.clave, antes=antes, despues=despues)
    db.commit()
    return _marco_con_cuentas(db, m)


def borrar_marco(db: Session, usuario, marco_id: str) -> dict:
    """Borra un marco PROPIO que nunca se usó (ni programa, ni auditoría, ni certificado), con
    sus correspondencias. Los sembrados nunca se borran (se desactivan)."""
    from sqlalchemy import func
    from app.services.certificaciones.comun import propio
    m = propio(db, CertMarco, marco_id, usuario, "marco")
    if m.sembrado:
        raise error(409, "cert_marco_sembrado_no_se_borra")
    usados = _marcos_en_uso(db, m.organization_id)
    if m.id in usados or m.clave in usados:
        raise error(409, "cert_marco_en_uso")
    n = db.query(func.count(CertCorrespondencia.id)).filter(CertCorrespondencia.marco_id == m.id).scalar() or 0
    auditar(db, usuario, "DELETE", "marco", m.id, m.clave, antes={**serializar_marco(m), "correspondencias": n})
    db.query(CertCorrespondencia).filter(CertCorrespondencia.marco_id == m.id).delete(synchronize_session=False)
    db.delete(m)
    db.commit()
    return {"ok": True, "correspondencias_borradas": n}


def _control_serializado(db: Session, c: CertControl) -> dict:
    marcos_por_id = {m.id: m for m in db.query(CertMarco).filter(CertMarco.organization_id == c.organization_id)}
    corr = (db.query(CertCorrespondencia).filter(CertCorrespondencia.control_id == c.id)
            .order_by(CertCorrespondencia.id_control).all())
    return serializar_control(c, corr, marcos_por_id)


def _medida(valor) -> Optional[str]:
    if valor in (None, ""):
        return None
    if valor not in MEDIDAS:
        raise error(422, "cert_campo_no_valido", campo="medible_por_plataforma")
    return valor


def _evidencia_sugerida(valor) -> Optional[str]:
    if not isinstance(valor, list):
        raise error(422, "cert_campo_no_valido", campo="evidencia_sugerida")
    return dump([str(x).strip()[:300] for x in valor if str(x).strip()])


def validar_correspondencia(db: Session, org: str, control: CertControl, marco_clave, id_control, nivel, *,
                            excluir_id: Optional[str] = None) -> tuple[CertMarco, str, Optional[str]]:
    """La misma validación que `cargar()` para una correspondencia de la pantalla: el marco existe
    en la empresa (y está activo), lleva identificador, el nivel es de los del marco (si el marco
    los tiene) y el control no tiene ya ese identificador en ese marco."""
    marco = db.query(CertMarco).filter(CertMarco.organization_id == org,
                                       CertMarco.clave == str(marco_clave or "")).first()
    if marco is None:
        raise error(422, "cert_correspondencia_marco_desconocido", marco=str(marco_clave or "")[:60])
    if not marco.activo:
        raise error(422, "cert_marco_inactivo", marco=marco.clave)
    idc = str(id_control or "").strip()
    if not idc or len(idc) > 60:
        raise error(422, "cert_correspondencia_sin_id")
    niv = str(nivel).strip() if nivel not in (None, "") else None
    niveles = json_de(marco.niveles, []) or []
    if niv is not None and (len(niv) > 30 or (niveles and niv not in niveles)):
        raise error(422, "cert_correspondencia_nivel_no_valido", nivel=niv[:30], marco=marco.clave)
    q = db.query(CertCorrespondencia.id).filter(CertCorrespondencia.organization_id == org,
                                                CertCorrespondencia.control_id == control.id,
                                                CertCorrespondencia.marco_id == marco.id,
                                                CertCorrespondencia.id_control == idc)
    if excluir_id:
        q = q.filter(CertCorrespondencia.id != excluir_id)
    if q.first() is not None:
        raise error(409, "cert_correspondencia_repetida", marco=marco.clave, id_control=idc)
    return marco, idc, niv


def _serializar_corr(r: CertCorrespondencia, marco: Optional[CertMarco]) -> dict:
    return {"id": r.id, "control_id": r.control_id, "marco": marco.clave if marco else None,
            "id_control": r.id_control, "id_semilla": r.id_semilla, "nivel": r.nivel, "sembrado": r.sembrado}


def crear_control(db: Session, usuario, datos: dict) -> dict:
    """Control propio de la empresa (`sembrado = False`), con sus correspondencias opcionales."""
    org = org_de(usuario)
    asegurar_sembrado(db, org)
    clave = _clave_nueva(datos.get("clave_comun"), "clave_comun", 80)
    if _clave_de_control_reservada(clave):
        raise error(409, "cert_control_clave_reservada", clave=clave)
    if db.query(CertControl.id).filter(CertControl.organization_id == org, CertControl.clave_comun == clave).first():
        raise error(409, "cert_control_repetido", clave=clave)
    c = CertControl(organization_id=org, clave_comun=clave,
                    titulo=_texto(datos.get("titulo"), "titulo", 300, obligatorio=True),
                    descripcion=_texto(datos.get("descripcion"), "descripcion", 20000),
                    dominio=_texto(datos.get("dominio"), "dominio", 80),
                    evidencia_sugerida=_evidencia_sugerida(datos.get("evidencia_sugerida") or []),
                    medible_por_plataforma=_medida(datos.get("medible_por_plataforma")),
                    sembrado=False, editado=False, activo=True)
    db.add(c)
    db.flush()
    creadas = []
    for r in datos.get("correspondencias") or []:
        r = r if isinstance(r, dict) else {}
        marco, idc, niv = validar_correspondencia(db, org, c, r.get("marco"), r.get("id_control"), r.get("nivel"))
        nueva = CertCorrespondencia(organization_id=org, control_id=c.id, marco_id=marco.id, id_control=idc,
                                    nivel=niv, version_marco=marco.version, sembrado=False)
        db.add(nueva)
        db.flush()
        creadas.append(_serializar_corr(nueva, marco))
    auditar(db, usuario, "CREATE", "control", c.id, c.clave_comun,
            despues={**{k: getattr(c, k) for k in ("titulo", "descripcion", "dominio", "evidencia_sugerida",
                                                    "medible_por_plataforma", "activo")},
                     "correspondencias": creadas})
    db.commit()
    return _control_serializado(db, c)


def editar_control(db: Session, usuario, control_id: str, datos: dict) -> dict:
    """Edita un control (propio o sembrado) y lo desactiva o reactiva (`activo`).

    Cambiar el contenido de un control lo marca `editado`: la siembra ya no lo pisa (ni sus
    correspondencias). Desactivar o reactivar solo no lo marca: la semilla no toca `activo`."""
    from app.services.certificaciones.comun import propio
    c = propio(db, CertControl, control_id, usuario, "control")
    campos = ("titulo", "descripcion", "dominio", "evidencia_sugerida", "medible_por_plataforma", "activo")
    antes = {k: getattr(c, k) for k in campos}
    if "titulo" in datos and datos["titulo"] is not None:
        c.titulo = _texto(datos["titulo"], "titulo", 300, obligatorio=True)
    if "descripcion" in datos:
        c.descripcion = _texto(datos["descripcion"], "descripcion", 20000)
    if "dominio" in datos:
        c.dominio = _texto(datos["dominio"], "dominio", 80)
    if "evidencia_sugerida" in datos and datos["evidencia_sugerida"] is not None:
        c.evidencia_sugerida = _evidencia_sugerida(datos["evidencia_sugerida"])
    if "medible_por_plataforma" in datos:
        c.medible_por_plataforma = _medida(datos["medible_por_plataforma"])
    if "activo" in datos and datos["activo"] is not None:
        c.activo = bool(datos["activo"])
    despues = {k: getattr(c, k) for k in campos}
    cambio_de_contenido = any(antes[k] != despues[k] for k in _CAMPOS_DE_CONTENIDO_CONTROL)
    if cambio_de_contenido:
        c.editado = True
    accion = "UPDATE"
    if not cambio_de_contenido and antes["activo"] != despues["activo"]:
        accion = "REACTIVATE" if c.activo else "DEACTIVATE"
    if antes != despues:
        auditar(db, usuario, accion, "control", c.id, c.clave_comun, antes=antes, despues=despues)
    db.commit()
    return _control_serializado(db, c)


def anadir_correspondencia(db: Session, usuario, control_id: str, datos: dict) -> dict:
    """Nueva correspondencia control ↔ marco/nivel (propia). El control queda `editado`."""
    from app.services.certificaciones.comun import propio
    c = propio(db, CertControl, control_id, usuario, "control")
    marco, idc, niv = validar_correspondencia(db, c.organization_id, c, datos.get("marco"), datos.get("id_control"),
                                              datos.get("nivel"))
    r = CertCorrespondencia(organization_id=c.organization_id, control_id=c.id, marco_id=marco.id, id_control=idc,
                            nivel=niv, version_marco=marco.version, sembrado=False)
    db.add(r)
    c.editado = True
    db.flush()
    auditar(db, usuario, "CREATE", "correspondencia", r.id, f"{c.clave_comun}→{marco.clave} {idc}",
            despues=_serializar_corr(r, marco))
    db.commit()
    return _control_serializado(db, c)


def editar_correspondencia(db: Session, usuario, correspondencia_id: str, datos: dict) -> dict:
    """Cambia el identificador o el nivel de una correspondencia (el marco no: se quita y se añade).
    Si es de la semilla y cambia el identificador, `id_semilla` guarda el de siempre."""
    from app.services.certificaciones.comun import propio
    r = propio(db, CertCorrespondencia, correspondencia_id, usuario, "correspondencia")
    c = db.get(CertControl, r.control_id)
    marco = db.get(CertMarco, r.marco_id)
    antes = _serializar_corr(r, marco)
    idc = datos["id_control"] if datos.get("id_control") is not None else r.id_control
    niv = datos["nivel"] if "nivel" in datos else r.nivel
    marco, idc, niv = validar_correspondencia(db, r.organization_id, c, marco.clave if marco else None, idc, niv,
                                              excluir_id=r.id)
    if idc != r.id_control and r.sembrado and r.id_semilla is None:
        r.id_semilla = r.id_control
    r.id_control, r.nivel = idc, niv
    despues = _serializar_corr(r, marco)
    if antes != despues:
        c.editado = True
        auditar(db, usuario, "UPDATE", "correspondencia", r.id, f"{c.clave_comun}→{marco.clave} {idc}",
                antes=antes, despues=despues)
    db.commit()
    return _control_serializado(db, c)


def quitar_correspondencia(db: Session, usuario, correspondencia_id: str) -> dict:
    """Quita una correspondencia. El control queda `editado` para que la semilla no la vuelva a
    crear. Las filas ya creadas de las declaraciones de aplicabilidad no se tocan."""
    from app.services.certificaciones.comun import propio
    r = propio(db, CertCorrespondencia, correspondencia_id, usuario, "correspondencia")
    c = db.get(CertControl, r.control_id)
    marco = db.get(CertMarco, r.marco_id)
    antes = {**_serializar_corr(r, marco), "texto_oficial": bool(r.texto_oficial)}
    auditar(db, usuario, "DELETE", "correspondencia", r.id,
            f"{c.clave_comun}→{marco.clave if marco else '?'} {r.id_control}", antes=antes)
    db.delete(r)
    c.editado = True
    db.commit()
    return _control_serializado(db, c)


def resumen_de_validacion() -> dict:
    d = cargar()
    return {"marcos": len(d["marcos"]), "controles": len(d["controles"]), "plantillas": len(d["plantillas"]),
            "documentos": len(d["documentos"]), "errores": d["errores"], "avisos": d["avisos"],
            "huella": d["huella"]}


def plantillas() -> list[dict]:
    d = cargar()
    salida = []
    for clave, p in sorted(d["plantillas"].items()):
        tareas = [t for f in p.get("fases") or [] for t in f.get("tareas") or []]
        salida.append({"clave": clave, "nombre": p["nombre"], "marcos": p.get("marcos") or [],
                       "parametros": p.get("parametros") or [], "fases": len(p.get("fases") or []),
                       "tareas": len(tareas), "condicionales": sum(1 for t in tareas if t.get("aplica_si")),
                       "riesgos": len(p.get("riesgos") or []), "documentos": len(p.get("documentos") or [])})
    return salida


def plantilla(clave: str) -> dict:
    p = cargar()["plantillas"].get(clave)
    if p is None:
        raise error(404, "no_encontrado", que="cert_plantilla")
    return p
