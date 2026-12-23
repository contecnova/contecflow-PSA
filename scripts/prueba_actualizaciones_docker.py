#!/usr/bin/env python3
"""Prueba de punta a punta de las actualizaciones desde Configuración, en Docker AISLADO (PENDIENTE 160).

No toca el stack de este equipo: todo corre en un Docker dentro de un contenedor (`docker:dind`) con su propio
demonio, volúmenes y red, así los nombres fijos de docker-compose.yml (contecflow-api, contecflow-postgres…) no
chocan. Pasos:

1. Dos versiones de prueba del código de ESTA carpeta (lo confirmado y lo que no): `v90.0.0` y `v90.0.1` (la
   segunda añade `versiones/PRUEBA_ACTUALIZACION.txt`). Empaquetadas como `scripts/release.py` y con el manifiesto
   firmado por una clave Ed25519 de prueba que se crea aquí (la instalación de prueba solo confía en esa).
2. Se instala la v90.0.0 como lo haría un cliente (paquete extraído, `./setup.sh start demo`) con un usuario del
   sistema SIN privilegios (`operador`), como en un servidor Linux real.
3. `setup superadmin nombrar` (segundo aprobador), `setup actualizar vigilar` (el ejecutor) y, por la API como la
   pantalla: estado sin versiones («no se puede comprobar»), avisos, proponer con una persona y aprobar con otra.
4. Espera a que el ejecutor aplique (parada, copia, instalación, migraciones, reconstrucción, salud) y comprueba
   la versión instalada, el fichero nuevo dentro de la API y el historial de la solicitud.

    python scripts/prueba_actualizaciones_docker.py            # todo (la primera construcción tarda: 20-40 min)
    python scripts/prueba_actualizaciones_docker.py limpiar    # borra el contenedor, su volumen y los paquetes

Necesita Docker (con contenedores privilegiados) y red para construir las imágenes. Deja el informe en
`.prueba_actualizaciones/informe.json`. Salida 0 si todo se cumple.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

TRABAJO = RAIZ / ".prueba_actualizaciones"
CONTENEDOR = "cf-prueba-actualizaciones"
VOLUMEN = "cf-prueba-actualizaciones-docker"
IMAGEN_DIND = os.environ.get("PRUEBA_DIND_IMAGEN", "docker:27-dind")
V1, V2 = "v90.0.0", "v90.0.1"
INST = "/srv/contecflow"
ORIGEN_REL = "backups/actualizaciones/origen"
FICHERO_NUEVO = "versiones/PRUEBA_ACTUALIZACION.txt"
CORREO_FIRMANTE = "pruebas-de-version@contecflow.local"
ESPERA_MAX_S = int(os.environ.get("PRUEBA_ESPERA_MAX_S", "5400"))


def info(msg: str) -> None:
    print(f"[prueba] {time.strftime('%H:%M:%S')} {msg}", flush=True)


def docker(*args: str, entrada: bytes | None = None, comprobar: bool = True, capturar: bool = True):
    r = subprocess.run(["docker", *args], input=entrada, capture_output=capturar)
    if comprobar and r.returncode != 0:
        salida = (r.stdout or b"").decode("utf-8", "replace") + (r.stderr or b"").decode("utf-8", "replace")
        raise SystemExit(f"[prueba] docker {' '.join(args[:3])}… falló ({r.returncode}): {salida[-2000:]}")
    return r


def dentro(orden: str, usuario: str = "root", comprobar: bool = True, capturar: bool = True) -> str:
    """Orden `sh` dentro del contenedor aislado (como `operador` o root)."""
    r = docker("exec", "-u", usuario, "-w", INST if usuario == "operador" else "/", CONTENEDOR, "sh", "-c", orden,
               comprobar=comprobar, capturar=capturar)
    return (r.stdout or b"").decode("utf-8", "replace") if capturar else ""


# ── 1. Versiones de prueba ───────────────────────────────────────────────────

def _ficheros_del_arbol() -> list[tuple[str, int]]:
    """(ruta, modo) de lo confirmado y lo nuevo no ignorado; el modo de git (100755 → ejecutable)."""
    modos = {}
    for linea in subprocess.run(["git", "ls-files", "-s", "-z"], cwd=RAIZ, capture_output=True,
                                check=True).stdout.decode("utf-8").split("\0"):
        if linea:
            meta, ruta = linea.split("\t", 1)
            modos[ruta] = 0o755 if meta.split()[0] == "100755" else 0o644
    otros = subprocess.run(["git", "ls-files", "-o", "--exclude-standard", "-z"], cwd=RAIZ, capture_output=True,
                           check=True).stdout.decode("utf-8").split("\0")
    rutas = sorted({*modos, *(o for o in otros if o)})
    return [(r, modos.get(r, 0o755 if r.endswith((".sh", ".py")) and r.startswith("scripts/") else 0o644))
            for r in rutas if (RAIZ / r).is_file() and not r.startswith(".prueba_actualizaciones/")]


def _paquete(version: str, firmantes: str, extra: dict[str, str]) -> Path:
    destino = TRABAJO / "origen" / version
    destino.mkdir(parents=True, exist_ok=True)
    paquete = destino / f"contecflow-{version}.tar.gz"
    prefijo = f"contecflow-{version}/"
    sustituidos = {"versiones/firmantes_permitidos": firmantes, **extra}
    with tarfile.open(paquete, "w:gz") as tar:
        for ruta, modo in _ficheros_del_arbol():
            if ruta in sustituidos:
                continue
            ti = tar.gettarinfo(str(RAIZ / ruta), arcname=prefijo + ruta)
            ti.mode, ti.uid, ti.gid, ti.uname, ti.gname = modo, 0, 0, "", ""
            with open(RAIZ / ruta, "rb") as f:
                tar.addfile(ti, f)
        for ruta, texto in sustituidos.items():
            datos = texto.encode("utf-8")
            ti = tarfile.TarInfo(prefijo + ruta)
            ti.size, ti.mode, ti.mtime = len(datos), 0o644, int(time.time())
            tar.addfile(ti, io.BytesIO(datos))
    return paquete


def preparar_versiones() -> dict:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from app.services.actualizaciones import firma as fir
    from app.services.actualizaciones import origen as ori

    clave = Ed25519PrivateKey.generate().private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH,
                                                       serialization.NoEncryption())
    firmantes = "# Solo para la prueba aislada de actualizaciones\n" + fir.linea_de_firmante(CORREO_FIRMANTE, clave) + "\n"
    resumen = {}
    for version, extra in ((V1, {}), (V2, {FICHERO_NUEVO: f"Instalada por la actualización a {V2}\n"})):
        paquete = _paquete(version, firmantes, extra)
        manifiesto = {"formato": 1, "producto": "contecflow", "version": version,
                      "fecha": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
                      "revision_independiente": {"omitida": True, "motivo": "prueba aislada de actualizaciones"},
                      "artefactos": [{"nombre": paquete.name, "sha256": hashlib.sha256(paquete.read_bytes()).hexdigest(),
                                      "bytes": paquete.stat().st_size}]}
        contenido = json.dumps(manifiesto, ensure_ascii=False, indent=2).encode("utf-8")
        (paquete.parent / ori.MANIFIESTO).write_bytes(contenido)
        (paquete.parent / ori.FIRMA).write_text(fir.firmar(contenido, clave), encoding="utf-8")
        (paquete.parent / ori.NOTAS).write_text(f"Versión de prueba {version}", encoding="utf-8")
        resumen[version] = {"bytes": paquete.stat().st_size}
    info(f"versiones de prueba firmadas: {resumen}")
    return resumen


# ── 2. Docker aislado e instalación ──────────────────────────────────────────

def arrancar_aislado() -> None:
    # El volumen del Docker aislado se conserva entre pasadas: su caché de imágenes ahorra la construcción entera.
    # `limpiar` lo borra todo.
    docker("rm", "-f", CONTENEDOR, comprobar=False)
    ca = RAIZ / "deploy" / "ca" / "equipo.pem"
    montajes = ["-v", f"{ca}:/ca/equipo.pem:ro"] if ca.is_file() else []
    # La CA del equipo (proxy corporativo) antes de arrancar dockerd: sin ella, las descargas de imágenes fallan.
    docker("run", "-d", "--privileged", "--name", CONTENEDOR, "-v", f"{VOLUMEN}:/var/lib/docker",
           "--memory", os.environ.get("PRUEBA_MEMORIA", "6g"),
           "-e", "DOCKER_TLS_CERTDIR=", *montajes, "--entrypoint", "sh", IMAGEN_DIND, "-c",
           "[ -f /ca/equipo.pem ] && cat /ca/equipo.pem >> /etc/ssl/certs/ca-certificates.crt; "
           "exec dockerd-entrypoint.sh dockerd")
    for _ in range(60):
        if docker("exec", CONTENEDOR, "docker", "info", comprobar=False).returncode == 0:
            break
        time.sleep(2)
    else:
        raise SystemExit("[prueba] el Docker aislado no arranca")
    # De una pasada anterior (volumen conservado) quedan contenedores que arrancan solos y crean carpetas donde la
    # instalación nueva monta ficheros: fuera contenedores y volúmenes de datos; las imágenes y su caché se quedan.
    dentro(f"docker rm -f $(docker ps -aq) >/dev/null 2>&1; docker volume prune -af >/dev/null 2>&1; rm -rf {INST}; true")
    dentro("apk add -q --no-cache python3 bash git coreutils findutils curl >/dev/null && "
           "adduser -D -u 1000 operador && chmod 666 /var/run/docker.sock && "
           f"mkdir -p {INST} /opt/prueba && chown operador {INST}")
    info("Docker aislado en marcha (usuario sin privilegios: operador)")


def instalar_v1() -> None:
    paquete = TRABAJO / "origen" / V1 / f"contecflow-{V1}.tar.gz"
    docker("cp", str(paquete), f"{CONTENEDOR}:/opt/prueba/v1.tar.gz")
    dentro(f"tar -xzf /opt/prueba/v1.tar.gz -C /opt/prueba && cp -a /opt/prueba/contecflow-{V1}/. {INST}/ && chown -R operador {INST}")
    ca = RAIZ / "deploy" / "ca" / "equipo.pem"
    if ca.is_file():  # deploy/ca/ no va en git ni en el paquete: es del equipo
        dentro(f"mkdir -p {INST}/deploy/ca")
        docker("cp", str(ca), f"{CONTENEDOR}:{INST}/deploy/ca/equipo.pem")
        dentro(f"chown operador {INST}/deploy/ca/equipo.pem")
    # La instalación sabe su versión por VERSION; el origen es una carpeta (mismo formato que GitHub Releases).
    dentro(f"printf 'ENVIRONMENT=development\\nVERSION={V1}\\nACTUALIZACIONES_ORIGEN={ORIGEN_REL}\\nACTUALIZACIONES_VIGILAR_CADA_S=15\\n"
           f"ACTUALIZACIONES_SALUD_ESPERA_S=10\\nACTUALIZACIONES_SALUD_INTENTOS=60\\n"
           # Ligera, para convivir con el stack de este equipo: un proceso por servicio y sin paquetes opcionales.
           "API_WORKERS=1\\nWORKER_CONCURRENCY=1\\nCON_MEDIOS=0\\nCON_OFIMATICA=0\\nCON_OCR=0\\nCON_EXTRAS_DOCUMENTOS=0\\n"
           f"' > {INST}/.env", "operador")
    info("instalando la v90.0.0 con ./setup.sh start demo (construye las imágenes)…")
    r = docker("exec", "-u", "operador", "-w", INST, CONTENEDOR, "./setup.sh", "start", "demo",
               comprobar=False, capturar=False)
    if r.returncode != 0:
        raise SystemExit("[prueba] ./setup.sh start demo falló (mensaje arriba)")


# ── 3 y 4. Pantalla (API), ejecutor y resultado ───────────────────────────────

CLIENTE = r'''
import http.cookiejar, json, sys, time, urllib.request
BASE = "http://127.0.0.1:8080"
env = dict(l.strip().split("=", 1) for l in open("/srv/contecflow/.env", encoding="utf-8") if "=" in l and not l.startswith("#"))
ORIGEN = (env.get("ALLOWED_ORIGINS") or "http://localhost:8080").strip('[]"').split(",")[0].strip('"')

def sesion(usuario, clave):
    tarro = http.cookiejar.CookieJar()
    abre = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(tarro))
    def pedir(metodo, ruta, cuerpo=None):
        csrf = next((c.value for c in tarro if c.name == "csrf_token"), "")
        p = urllib.request.Request(BASE + ruta, method=metodo, data=None if cuerpo is None else json.dumps(cuerpo).encode(),
                                   headers={"Content-Type": "application/json", "X-CSRF-Token": csrf, "Origin": ORIGEN})
        try:
            with abre.open(p, timeout=120) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")
    c, d = pedir("POST", "/api/v1/auth/login", {"username": usuario, "password": clave})
    if c != 200:
        raise SystemExit(f"login {usuario}: {c} {d}")
    if d.get("organization_selection_required"):
        org = (d.get("organizations") or [{}])[0]
        c, d = pedir("POST", "/api/v1/auth/select-organization", {"selection_token": d["selection_token"], "organization_id": org.get("id")})
    return pedir

orden, *args = sys.argv[1:]
yo = sesion(args[0], args[1])
if orden == "estado":
    print(json.dumps(yo("GET", "/api/v1/plataforma/actualizaciones?refrescar=true")[1]))
elif orden == "proponer":
    print(json.dumps(yo("POST", "/api/v1/plataforma/actualizaciones/solicitudes", {"version": args[2], "motivo": "Prueba aislada de punta a punta"})))
elif orden == "aprobar":
    print(json.dumps(yo("POST", f"/api/v1/plataforma/actualizaciones/solicitudes/{args[2]}/aprobar", {"comentario": "Aprobada en la prueba aislada"})))
'''


def _env(clave: str) -> str:
    return dentro(f"grep '^{clave}=' {INST}/.env | tail -1 | cut -d= -f2-").strip().strip('"')


def api(orden: str, usuario: str, clave: str, *extra: str) -> dict:
    salida = dentro(f"python3 /opt/prueba/cliente.py {orden} '{usuario}' '{clave}' {' '.join(extra)}", comprobar=False)
    try:
        return json.loads(salida.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"error": salida[-1500:]}


def _datos(respuesta: dict) -> dict:
    return respuesta.get("data", respuesta) if isinstance(respuesta, dict) else {}


def prueba() -> dict:
    informe: dict = {"comprobaciones": {}}
    ok = informe["comprobaciones"]
    docker("cp", "-", f"{CONTENEDOR}:/opt/prueba", entrada=_tar_de({"cliente.py": CLIENTE}))
    admin, clave_admin = _env("SUPERADMIN_EMAIL") or "admin@company.com", _env("SUPERADMIN_PASSWORD")
    clave_demo = _env("DEFAULT_USER_PASSWORD")
    # Permisos compartidos: la carpeta es de operador y del grupo de la app (10001), con escritura de grupo.
    informe["permisos_carpeta"] = dentro(f"stat -c '%U:%g %A' {INST}/backups/actualizaciones").strip()
    ok["carpeta_compartida"] = informe["permisos_carpeta"].startswith("operador:10001") and "rwxrws" in informe["permisos_carpeta"]
    ok["operador_escribe"] = "escribe" in dentro(f"touch {INST}/backups/actualizaciones/.p && rm {INST}/backups/actualizaciones/.p && echo escribe", "operador", comprobar=False)
    ok["api_escribe"] = "escribe" in dentro("docker exec contecflow-api sh -c 'touch /app/backups/actualizaciones/.q && rm /app/backups/actualizaciones/.q && echo escribe'", comprobar=False)

    dentro(f"mkdir -p {INST}/{ORIGEN_REL}", "operador")
    antes = _datos(api("estado", admin, clave_admin))
    informe["estado_sin_versiones"] = {k: antes.get(k) for k in ("instalada", "sin_publicadas", "avisos", "error_origen")}
    claves = {a.get("clave") for a in antes.get("avisos") or []}
    ok["dice_sin_publicadas"] = antes.get("sin_publicadas") is True
    ok["avisa_segundo_aprobador"] = "sin_segundo_aprobador" in claves
    ok["avisa_sin_ejecutor"] = "sin_ejecutor" in claves
    ok["firmantes_presentes"] = "sin_firmantes" not in claves

    segundo = dentro("docker exec contecflow-postgres sh -c 'psql -U \"$POSTGRES_USER\" -d \"$POSTGRES_DB\" -At -c "
                     "\"select email from users where is_active and not is_superadmin and email like '\\''%@%'\\'' "
                     "order by created_at limit 1\"'").strip()
    informe["segundo_superadmin"] = segundo
    informe["nombrar"] = dentro(f"./setup.sh superadmin nombrar '{segundo}' 2>&1", "operador", comprobar=False).strip()[-300:]
    dentro(f"nohup ./setup.sh actualizar vigilar > {INST}/vigilar.log 2>&1 &", "operador")
    docker("cp", str(TRABAJO / "origen" / V1), f"{CONTENEDOR}:{INST}/{ORIGEN_REL}/")
    docker("cp", str(TRABAJO / "origen" / V2), f"{CONTENEDOR}:{INST}/{ORIGEN_REL}/")
    dentro(f"chown -R operador {INST}/{ORIGEN_REL} && chmod -R a+rX {INST}/{ORIGEN_REL}")
    time.sleep(20)
    con = _datos(api("estado", admin, clave_admin))
    informe["estado_con_versiones"] = {k: con.get(k) for k in ("instalada", "sin_publicadas", "avisos", "plan")}
    ok["ve_las_versiones"] = (con.get("plan") or {}).get("recomendada") == V2 and not con.get("sin_publicadas")
    ok["sin_avisos"] = not con.get("avisos")

    propuesta = api("proponer", admin, clave_admin, V2)
    codigo = (_datos(propuesta[1]) if isinstance(propuesta, list) else {}).get("codigo")
    informe["propuesta"] = propuesta if not codigo else codigo
    ok["propuesta"] = bool(codigo)
    if codigo:
        sod = api("aprobar", admin, clave_admin, codigo)
        ok["sod_impide_aprobar_a_quien_propone"] = isinstance(sod, list) and sod[0] == 403
        aprobada = api("aprobar", segundo, clave_demo, codigo)
        ok["aprobada_por_otra_persona"] = isinstance(aprobada, list) and aprobada[0] == 200
        informe["aprobacion"] = aprobada[0] if isinstance(aprobada, list) else aprobada
        final = _esperar(admin, clave_admin, codigo)
        informe["solicitud"] = final
        ok["completada"] = (final or {}).get("estado") == "completada"
    despues = _datos(api("estado", admin, clave_admin))
    informe["instalada_despues"] = despues.get("instalada")
    ok["instalada_v2"] = despues.get("instalada") == V2
    ok["fichero_nuevo_en_la_api"] = "Instalada por la actualización" in dentro(
        f"docker exec contecflow-api cat /app/{FICHERO_NUEVO}", comprobar=False)
    ok["salud"] = '"status":"ok"' in dentro("curl -s -m 10 http://127.0.0.1:8080/health", comprobar=False)
    informe["actualizar_estado"] = dentro("./setup.sh actualizar estado 2>&1", "operador", comprobar=False).strip()[-600:]
    informe["vigilar_log"] = dentro(f"tail -40 {INST}/vigilar.log", comprobar=False)[-3000:]
    return informe


def _esperar(admin: str, clave: str, codigo: str) -> dict | None:
    fin, ultimo = time.time() + ESPERA_MAX_S, None
    while time.time() < fin:
        estado = _datos(api("estado", admin, clave))
        sol = next((s for s in estado.get("solicitudes") or [] if s.get("codigo") == codigo), None)
        if sol:
            pasos = [f"{p.get('paso')}:{p.get('estado')}" for p in sol.get("pasos") or []]
            if pasos != ultimo:
                info(f"{codigo} {sol.get('estado')}: {' '.join(pasos[-4:])}")
                ultimo = pasos
            if sol.get("estado") in ("completada", "revertida", "fallida", "fallida_sin_revertir", "rechazada"):
                return sol
        time.sleep(30)
    return None


def _tar_de(ficheros: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for nombre, texto in ficheros.items():
            datos = texto.encode("utf-8")
            ti = tarfile.TarInfo(nombre)
            ti.size, ti.mode = len(datos), 0o644
            tar.addfile(ti, io.BytesIO(datos))
    return buf.getvalue()


def limpiar(silencioso: bool = False) -> None:
    docker("rm", "-f", CONTENEDOR, comprobar=False)
    docker("volume", "rm", "-f", VOLUMEN, comprobar=False)
    if not silencioso:
        import shutil
        shutil.rmtree(TRABAJO, ignore_errors=True)
        info("contenedor, volumen y paquetes de prueba borrados")


def main(argv: list[str]) -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001, S110 - consola sin reconfigure
            pass
    if argv[:1] == ["limpiar"]:
        limpiar()
        return 0
    TRABAJO.mkdir(exist_ok=True)
    inicio = time.time()
    preparar_versiones()
    arrancar_aislado()
    instalar_v1()
    informe = prueba()
    informe["minutos"] = round((time.time() - inicio) / 60, 1)
    (TRABAJO / "informe.json").write_text(json.dumps(informe, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    fallidas = [k for k, v in informe["comprobaciones"].items() if not v]
    for k, v in informe["comprobaciones"].items():
        info(f"{'OK ' if v else 'MAL'} {k}")
    info(f"informe: {TRABAJO / 'informe.json'} ({informe['minutos']} min). Limpiar: {Path(__file__).name} limpiar")
    return 1 if fallidas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
