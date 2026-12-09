"""Pruebas de intrusión automáticas con OWASP ZAP y nuclei en Docker (PENDIENTE 54, 09-12-2026).

Sustituyen a la prueba anual de una empresa externa (decisión del usuario, docs/DECISIONES.md §8): se lanzan contra
una instalación (la propia, la de preproducción o la de producción en una ventana acordada) y dejan un informe con
los hallazgos por gravedad para tratarlos como CAPA en Certificaciones.

    python scripts/pruebas_intrusion.py <url> [--openapi <fichero>] [--sin-zap] [--sin-nuclei] [--minutos N]
    ./setup.sh pruebas-intrusion <url>            setup.bat pruebas-intrusion <url>

Qué ejecuta (cada herramienta en su contenedor, con `--network host`):
  1. nuclei con las plantillas del producto (`scripts/intrusion/nuclei/`: cabeceras, documentación y métricas
     expuestas, ficheros sensibles, CORS, JWT sin firma, credenciales de ejemplo, errores con traza, cookies) y,
     si se indican, las oficiales (`INTRUSION_PLANTILLAS_NUCLEI`, carpeta local de nuclei-templates);
  2. ZAP baseline (pasivo) sobre la URL;
  3. ZAP API scan (activo) sobre el OpenAPI de la aplicación. En producción la API no publica su OpenAPI: el script
     lo genera desde el código (`app.openapi()`) salvo que se pase `--openapi`. Tope: `INTRUSION_MINUTOS_ZAP`.

Informe en `<INTRUSION_DIR>/intrusion-<fecha>/` (por defecto `informes/intrusion/`, fuera de git): las salidas de
cada herramienta, `resumen.json` y `resumen.md` (recuento por gravedad, hallazgos y huella SHA-256). Sale con 1 si
hay algún hallazgo de gravedad `INTRUSION_FALLA_DESDE` (alta por defecto) o mayor, 2 si no hay Docker.
Ver docs/seguridad/pruebas_de_intrusion.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docker_stack import ENV, RAIZ, Env  # noqa: E402

PLANTILLAS = Path(__file__).resolve().parent / "intrusion" / "nuclei"
GRAVEDADES = ("info", "low", "medium", "high", "critical")
RIESGO_ZAP = {0: "info", 1: "low", 2: "medium", 3: "high"}
# Valores de partida (los mismos que `.env.example`); se cambian en el `.env` o el entorno.
AJUSTES = {
    "INTRUSION_IMAGEN_ZAP": "zaproxy/zap-stable:2.16.1",
    "INTRUSION_IMAGEN_NUCLEI": "projectdiscovery/nuclei:v3.4.10",
    "INTRUSION_MINUTOS_ZAP": "15",
    "INTRUSION_FALLA_DESDE": "high",
    "INTRUSION_DIR": "informes/intrusion",
    "INTRUSION_PLANTILLAS_NUCLEI": "",
    # Escaneo autenticado: operaciones que cierran o cambian la sesión de la propia persona de pruebas. Medido el
    # 09-12-2026: sin esto, `POST /auth/sessions/revoke-all` a los 2 s dejó el resto del escaneo en 401.
    "INTRUSION_EXCLUIR_AUTENTICADO": r"/auth/(logout|sessions|password|change-password|mfa|passkeys|select-organization|switch-organization|refresh)|/saml/.*logout|/portal/auth/logout|/users/me/confirmar-correo",
}


class ErrorDeIntrusion(Exception):
    """Fallo con mensaje para el operador."""


def ajuste(clave: str, env: Optional[Env] = None) -> str:
    env = env or Env(ENV)
    return os.environ.get(clave) or env.leer(clave) or AJUSTES[clave]


def docker_disponible() -> bool:
    try:
        return subprocess.run(["docker", "info"], capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


def _docker_run(imagen: str, volumenes: dict, *args: str, entorno: Optional[dict] = None) -> subprocess.CompletedProcess:
    orden = ["docker", "run", "--rm", "--network", "host"]
    for origen, destino in volumenes.items():
        orden += ["-v", f"{origen}:{destino}"]
    # Las variables se pasan por nombre (`-e NOMBRE`) y su valor por el entorno del proceso: el token no
    # aparece en la línea de órdenes ni en `ps`.
    for nombre in (entorno or {}):
        orden += ["-e", nombre]
    return subprocess.run(orden + [imagen, *args], capture_output=True, text=True,
                          env={**os.environ, **(entorno or {})} if entorno else None)


def quitar_operaciones_de_sesion(fichero: Path, patron: str) -> int:
    """Quita del OpenAPI las rutas que casan con `patron` (cerrarían la sesión del escaneo). Devuelve cuántas."""
    import re
    spec = json.loads(fichero.read_text(encoding="utf-8"))
    fuera = [ruta for ruta in spec.get("paths", {}) if re.search(patron, ruta)]
    for ruta in fuera:
        del spec["paths"][ruta]
    fichero.write_text(json.dumps(spec), encoding="utf-8")
    return len(fuera)


def entorno_de_autenticacion() -> dict:
    """PENDIENTE 55 [A2]: escaneo autenticado. Con `INTRUSION_TOKEN` (un token de acceso de una persona de
    pruebas, solo en el entorno, nunca en el `.env` versionado) ZAP manda `Authorization: Bearer <token>` en cada
    petición y llega detrás de las guardas. Sin él, el escaneo es anónimo como antes."""
    token = os.environ.get("INTRUSION_TOKEN", "").strip()
    if not token:
        return {}
    return {"ZAP_AUTH_HEADER": "Authorization", "ZAP_AUTH_HEADER_VALUE": f"Bearer {token}"}


# ── Lectura de resultados (sin Docker; probada con salidas reales guardadas) ──────────────────────────────

def hallazgos_nuclei(jsonl: str) -> list[dict]:
    hallazgos = []
    for linea in jsonl.splitlines():
        if not linea.strip():
            continue
        j = json.loads(linea)
        hallazgos.append({"herramienta": "nuclei", "regla": j.get("template-id"),
                          "nombre": j.get("info", {}).get("name"), "gravedad": j.get("info", {}).get("severity", "info"),
                          "donde": j.get("matched-at"), "detalle": j.get("matcher-name") or ""})
    return hallazgos


def hallazgos_zap(informe: dict, origen: str) -> list[dict]:
    hallazgos = []
    for sitio in informe.get("site", []):
        for alerta in sitio.get("alerts", []):
            instancias = alerta.get("instances", [])
            hallazgos.append({"herramienta": origen, "regla": f"zap-{alerta.get('pluginid')}",
                              "nombre": alerta.get("alert") or alerta.get("name"),
                              "gravedad": RIESGO_ZAP.get(int(alerta.get("riskcode", 0)), "info"),
                              "donde": instancias[0].get("uri") if instancias else sitio.get("@name"),
                              "detalle": f"{alerta.get('count', len(instancias))} instancias"})
    return hallazgos


def recuento(hallazgos: list[dict]) -> dict:
    return {g: sum(1 for h in hallazgos if h["gravedad"] == g) for g in GRAVEDADES}


def falla(hallazgos: list[dict], desde: str) -> bool:
    if desde not in GRAVEDADES:
        raise ErrorDeIntrusion(f"INTRUSION_FALLA_DESDE no válido: {desde!r} (uno de {', '.join(GRAVEDADES)})")
    umbral = GRAVEDADES.index(desde)
    return any(GRAVEDADES.index(h["gravedad"]) >= umbral for h in hallazgos if h["gravedad"] in GRAVEDADES)


def resumen_markdown(resumen: dict) -> str:
    r = resumen["recuento"]
    lineas = [
        f"# Pruebas de intrusión automáticas — {resumen['fecha']}", "",
        f"- Objetivo: {resumen['objetivo']}",
        f"- Herramientas: {', '.join(resumen['herramientas'])}",
        f"- **Resultado: {'NO SUPERADA' if resumen['falla'] else 'SUPERADA'}** (falla desde «{resumen['falla_desde']}»)",
        f"- Recuento: crítica {r['critical']} · alta {r['high']} · media {r['medium']} · baja {r['low']} · info {r['info']}",
        "", "## Hallazgos para CAPA (de baja en adelante)", "",
        "| Gravedad | Herramienta | Regla | Hallazgo | Dónde | Detalle |", "|---|---|---|---|---|---|",
    ]
    orden = sorted((h for h in resumen["hallazgos"] if h["gravedad"] != "info"),
                   key=lambda h: -GRAVEDADES.index(h["gravedad"]))
    lineas += [f"| {h['gravedad']} | {h['herramienta']} | {h['regla']} | {h['nombre']} | {h['donde']} | {h['detalle']} |"
               for h in orden] or ["| — | — | — | sin hallazgos | — | — |"]
    return "\n".join(lineas) + "\n"


# ── Ejecución ───────────────────────────────────────────────────────────────────────────────────────────

def ejecutar_nuclei(url: str, salida: Path, env: Env) -> list[dict]:
    volumenes = {str(PLANTILLAS): "/plantillas/contecflow:ro", str(salida): "/salida"}
    plantillas = ["-t", "/plantillas/contecflow"]
    oficiales = ajuste("INTRUSION_PLANTILLAS_NUCLEI", env)
    if oficiales:
        volumenes[str(Path(oficiales).resolve())] = "/plantillas/oficiales:ro"
        plantillas += ["-t", "/plantillas/oficiales"]
    r = _docker_run(ajuste("INTRUSION_IMAGEN_NUCLEI", env), volumenes, "-duc", "-ni", "-silent", "-stats=false",
                    *plantillas, "-u", url, "-jsonl", "-o", "/salida/nuclei.jsonl")
    fichero = salida / "nuclei.jsonl"
    if r.returncode != 0 and not fichero.exists():
        raise ErrorDeIntrusion(f"nuclei terminó con {r.returncode}: {r.stderr[-400:]}")
    return hallazgos_nuclei(fichero.read_text(encoding="utf-8") if fichero.exists() else "")


def ejecutar_zap(guion: str, objetivo: list, salida: Path, nombre: str, env: Env) -> list[dict]:
    minutos = ajuste("INTRUSION_MINUTOS_ZAP", env)
    opciones = (f"-config scanner.maxScanDurationInMins={minutos} -config scanner.maxRuleDurationInMins=1 "
                "-config scanner.threadPerHost=6")
    r = _docker_run(ajuste("INTRUSION_IMAGEN_ZAP", env), {str(salida): "/zap/wrk:rw"}, guion, *objetivo,
                    "-J", f"{nombre}.json", "-r", f"{nombre}.html", "-I", "-z", opciones,
                    entorno=entorno_de_autenticacion())
    (salida / f"{nombre}.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    informe = salida / f"{nombre}.json"
    if not informe.exists():
        raise ErrorDeIntrusion(f"ZAP ({guion}) no dejó informe; mira {nombre}.log")
    return hallazgos_zap(json.loads(informe.read_text(encoding="utf-8")), nombre)


def generar_openapi(url: str, destino: Path) -> Path:
    """OpenAPI desde el código (en producción la API no lo publica) con el servidor apuntando al objetivo."""
    codigo = ("import json,sys; sys.path.insert(0, sys.argv[2]); from app.main import app; s = app.openapi(); "
              "s['servers'] = [{'url': sys.argv[1]}]; json.dump(s, open(sys.argv[3], 'w'))")
    r = subprocess.run([sys.executable, "-c", codigo, url, str(RAIZ), str(destino)], cwd=RAIZ,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise ErrorDeIntrusion("no se pudo generar el OpenAPI desde el código (¿dependencias de la app? usa "
                               f"--openapi): {r.stderr[-300:]}")
    return destino


def _directorio(env: Env) -> Path:
    destino = Path(ajuste("INTRUSION_DIR", env))
    return destino if destino.is_absolute() else RAIZ / destino


def pruebas(url: str, openapi: Optional[str], con_zap: bool, con_nuclei: bool) -> tuple[dict, Path]:
    env = Env(ENV)
    salida = _directorio(env) / f"intrusion-{datetime.now():%Y%m%d-%H%M%S}"
    salida.mkdir(parents=True)
    # ZAP escribe como el usuario `zap` (uid 1000) del contenedor; la carpeta solo guarda informes sin secretos.
    os.chmod(salida, 0o777)  # noqa: S103
    hallazgos, herramientas = [], []
    if con_nuclei:
        hallazgos += ejecutar_nuclei(url, salida, env)
        herramientas.append("nuclei (plantillas del producto" + (" + oficiales)" if ajuste(
            "INTRUSION_PLANTILLAS_NUCLEI", env) else ")"))
    if con_zap:
        hallazgos += ejecutar_zap("zap-baseline.py", ["-t", url], salida, "zap-baseline", env)
        especificacion = Path(openapi) if openapi else generar_openapi(url, salida / "openapi.json")
        if especificacion.parent != salida:
            (salida / "openapi.json").write_bytes(especificacion.read_bytes())
        if entorno_de_autenticacion():
            quitar_operaciones_de_sesion(salida / "openapi.json", ajuste("INTRUSION_EXCLUIR_AUTENTICADO", env))
        hallazgos += ejecutar_zap("zap-api-scan.py", ["-t", "/zap/wrk/openapi.json", "-f", "openapi", "-O", url],
                                  salida, "zap-api", env)
        herramientas += ["ZAP baseline", "ZAP API scan" + (" (autenticado)" if entorno_de_autenticacion() else "")]
    desde = ajuste("INTRUSION_FALLA_DESDE", env)
    resumen = {"fecha": datetime.now().isoformat(timespec="seconds"), "objetivo": url, "herramientas": herramientas,
               "recuento": recuento(hallazgos), "falla_desde": desde, "falla": falla(hallazgos, desde),
               "hallazgos": hallazgos}
    cuerpo = json.dumps(resumen, ensure_ascii=False, indent=2, sort_keys=True)
    (salida / "resumen.json").write_text(cuerpo, encoding="utf-8")
    (salida / "resumen.md").write_text(resumen_markdown(resumen) +
                                       f"\nSHA-256 de resumen.json: `{hashlib.sha256(cuerpo.encode()).hexdigest()}`\n",
                                       encoding="utf-8")
    return resumen, salida


def main(argv: Optional[list] = None) -> int:
    p = argparse.ArgumentParser(description="Pruebas de intrusión automáticas (ZAP y nuclei en Docker)")
    p.add_argument("url", help="URL base de la instalación, p. ej. https://psa.empresa.com")
    p.add_argument("--openapi", help="fichero OpenAPI (por defecto se genera desde el código)")
    p.add_argument("--sin-zap", action="store_true")
    p.add_argument("--sin-nuclei", action="store_true")
    a = p.parse_args(argv)
    if not docker_disponible():
        print("[ERROR] Docker no responde: las pruebas necesitan Docker", file=sys.stderr)
        return 2
    try:
        resumen, salida = pruebas(a.url.rstrip("/"), a.openapi, not a.sin_zap, not a.sin_nuclei)
    except (ErrorDeIntrusion, OSError, ValueError) as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 1
    print(resumen_markdown(resumen))
    print(f"Informe: {salida}")
    return 1 if resumen["falla"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
