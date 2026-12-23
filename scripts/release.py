#!/usr/bin/env python3
"""Proceso de versión del producto (manual): revisión independiente → SBOM → análisis → firma.

Certificar contecflow (docs/CERTIFICACIONES.md §14, decisión 3 (docs/DECISIONES.md §3)): revisión independiente
**por versión** antes de producción (no por commit), SBOM y análisis de dependencias por versión y
versiones etiquetadas y firmadas. En el día a día se sigue trabajando en `main` sin ramas.

Nada de esto corre solo: ni hooks ni CI. Lo lanza una persona:

    setup.bat release estado                       ./setup.sh release estado          make release-estado
    setup.bat release revisar v1.4.0 --resultado aprobada --notas "..."              make release-revisar VERSION=v1.4.0 RESULTADO=aprobada NOTAS="..."
    setup.bat release v1.4.0                       ./setup.sh release v1.4.0          make release VERSION=v1.4.0
    setup.bat release verificar v1.4.0             ./setup.sh release verificar v1.4.0

1. `revisar` lo ejecuta **quien revisa** (no puede ser autor, coautor ni quien confirmó ninguno de
   los commits de la versión: se mira con `git log`). Escribe `versiones/revisiones/<v>.json`
   (quién, cuándo, qué commits, resultado) y lo confirma como un commit propio, firmado si tiene
   clave. Ese commit es la aprobación registrada: autor + firma + contenido en el historial.
2. `publicar` (o `release <v>`) lo ejecuta quien publica: comprueba la revisión (aprobada, del
   mismo rango, sin cambios posteriores salvo la propia revisión, revisor ajeno a los commits y
   autor del commit de revisión), genera los SBOM CycloneDX JSON de backend (requirements.lock: también las indirectas) y
   frontend (package-lock.json), pasa pip-audit y npm audit (y ruff S como SAST informativo),
   empaqueta el código (`git archive`), escribe el manifiesto con los SHA-256 y crea la etiqueta
   (`git tag -s` si hay clave; si no, `git tag -a` y avisa). El mensaje de la etiqueta lleva la
   huella del manifiesto: la firma de la etiqueta cubre el manifiesto y, con él, cada artefacto.
3. `verificar` comprueba la firma de la etiqueta y los SHA-256 de los artefactos.

**Firmas (decisión 30-11-2026):** obligatorias en producción, opcionales en desarrollo. «Producción» es
todo `ENVIRONMENT` que no esté en `app.core.entornos_admitidos.ENTORNOS_SEGUROS` (se lee del entorno o de `.env`; sin valor,
producción, como `setup.sh`). En producción `revisar` y `publicar` se niegan si el commit de revisión o la etiqueta
no quedan firmados por un firmante real de `versiones/firmantes_permitidos` (`git verify-commit` / `git tag -v` con
`gpg.ssh.allowedSignersFile`); en desarrollo solo avisan.

Ver docs/seguridad/ciclo_de_desarrollo_seguro.md y docs/DESPLIEGUE.md («Versiones del producto»).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
VERSIONES = RAIZ / "versiones"
FIRMANTES = VERSIONES / "firmantes_permitidos"
REVISIONES = VERSIONES / "revisiones"
FRONTEND = RAIZ / "frontend"
PATRON_VERSION = re.compile(r"^v\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?$")
RESULTADOS = ("aprobada", "rechazada")
# Herramienta del SBOM de frontend: se lanza con npx a una versión fija (no entra en package.json
# para no tocar el package-lock que se describe). Se puede cambiar con CYCLONEDX_NPM_VERSION.
CYCLONEDX_NPM = "@cyclonedx/cyclonedx-npm@" + os.environ.get("CYCLONEDX_NPM_VERSION", "1.19.3")
FORMATO_VERSION_HERRAMIENTA = 1
# Confirmaciones hechas por la forja al fusionar desde la web: no son personas.
COMMITTERS_NEUTROS = {"noreply@github.com"}


# ── Utilidades ──────────────────────────────────────────────────────────────

def _salida_utf8() -> None:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")
        except Exception:  # noqa: S110 - consola que no se puede reconfigurar: se queda con su codificación
            pass


def info(msg: str) -> None:
    print(f"[release] {msg}")


def aviso(msg: str) -> None:
    print(f"[release] AVISO: {msg}")


def fallo(msg: str, codigo: int = 2) -> None:
    print(f"[release] ERROR: {msg}", file=sys.stderr)
    sys.exit(codigo)


def git(*args: str, comprobar: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8")
    if comprobar and r.returncode != 0:
        fallo(f"git {' '.join(args)}: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


def git_rc(*args: str) -> tuple[int, str, str]:
    r = subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def sha256_de(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def ahora_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def comprobar_version(v: str) -> str:
    if not PATRON_VERSION.match(v or ""):
        fallo(f"versión no válida: {v!r}. Formato: vMAYOR.MENOR.PARCHE (p. ej. v1.4.0 o v1.4.0-rc.1)")
    return v


def etiqueta_existe(v: str) -> bool:
    return git_rc("rev-parse", "-q", "--verify", f"refs/tags/{v}")[0] == 0


def arbol_limpio() -> bool:
    return git("status", "--porcelain", "--untracked-files=no") == ""


def identidad() -> dict:
    nombre = git("config", "user.name", comprobar=False)
    email = git("config", "user.email", comprobar=False)
    if not nombre or not email:
        fallo("configura tu identidad: git config user.name \"Nombre\" y git config user.email correo@empresa")
    return {"nombre": nombre, "email": email.lower()}


def hay_clave_de_firma() -> bool:
    """Hay clave si `user.signingkey` está configurada (SSH o GPG)."""
    return bool(git("config", "user.signingkey", comprobar=False))


def entorno_actual() -> str:
    """`ENVIRONMENT` del proceso o, si no está, el de `.env`; sin valor, «production» (como setup.sh)."""
    valor = (os.environ.get("ENVIRONMENT") or "").strip()
    if not valor:
        try:
            for linea in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
                if linea.startswith("ENVIRONMENT="):
                    valor = linea.split("=", 1)[1].strip().strip("\"'")
        except OSError:
            pass
    return valor.lower() or "production"


def es_produccion() -> bool:
    """Lo mismo que `exigir_entorno_no_productivo`: lo que no sea desarrollo o pruebas declarado, es producción."""
    from app.core.entornos_admitidos import ENTORNOS_SEGUROS
    return entorno_actual() not in ENTORNOS_SEGUROS


def firmas_obligatorias(exigir: bool = False) -> bool:
    """Obligatorias en producción o si se pide con `--exigir-firmas`."""
    return bool(exigir) or es_produccion()


def firmantes_reales() -> list[str]:
    """Líneas «correo tipo clave …» de `versiones/firmantes_permitidos` (sin comentarios ni vacías)."""
    try:
        lineas = FIRMANTES.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [ln.strip() for ln in lineas if ln.strip() and not ln.lstrip().startswith("#") and len(ln.split()) >= 3]


def _git_verificar(*args: str) -> tuple[int, str, str]:
    """`git verify-commit` / `git tag -v` contra `versiones/firmantes_permitidos` (firmas SSH)."""
    return git_rc("-c", "gpg.format=ssh", "-c", f"gpg.ssh.allowedSignersFile={FIRMANTES}", *args)


def firmar_manifiesto(ruta: Path, obligatorias: bool) -> bool:
    """Firma SSH de `MANIFIESTO.json` → `MANIFIESTO.json.sig` (PENDIENTE 53): lo que comprueba el sistema de
    actualizaciones (`app/services/actualizaciones/firma.py`) contra los firmantes permitidos de cada instalación.
    Con `ssh-keygen -Y sign -n contecflow-version` y la clave de `user.signingkey` (la que firma la etiqueta); sin
    `ssh-keygen`, con la clave privada ed25519 y `cryptography`. Se verifica al momento contra
    `versiones/firmantes_permitidos`. Obligatorias: si no se puede, se para; si no, avisa."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from app.services.actualizaciones import firma as fir

    destino = ruta.with_name(ruta.name + ".sig")
    clave = os.path.expanduser(git("config", "user.signingkey", comprobar=False) or "")
    formato = (git("config", "gpg.format", comprobar=False) or "").lower()
    motivo = ""
    if not clave:
        motivo = "no hay user.signingkey"
    elif formato != "ssh":
        motivo = "la firma del manifiesto es SSH (gpg.format=ssh); con GPG no se puede actualizar desde Configuración"
    else:
        privada = clave[:-4] if clave.endswith(".pub") and Path(clave[:-4]).is_file() else clave
        destino.unlink(missing_ok=True)
        ssh_keygen = shutil.which("ssh-keygen")
        if ssh_keygen:
            r = subprocess.run([ssh_keygen, "-Y", "sign", "-f", clave, "-n", fir.ESPACIO_DE_NOMBRES, str(ruta)],
                               capture_output=True, text=True)
            motivo = "" if r.returncode == 0 and destino.is_file() else (r.stderr.strip() or "ssh-keygen falló")
        elif Path(privada).is_file() and not privada.endswith(".pub"):
            try:
                destino.write_text(fir.firmar(ruta.read_bytes(), Path(privada).read_bytes()), encoding="utf-8")
            except Exception as e:  # noqa: BLE001 - clave cifrada, otro tipo o sin cryptography
                motivo = f"no se pudo firmar con la clave privada ({e})"
        else:
            motivo = "no hay ssh-keygen ni clave privada legible"
    if not motivo:
        try:
            firmante = fir.verificar(ruta.read_bytes(), destino.read_text(encoding="utf-8"),
                                     FIRMANTES.read_text(encoding="utf-8") if FIRMANTES.is_file() else "")
            info(f"MANIFIESTO.json firmado por {firmante} (verificado con versiones/firmantes_permitidos).")
            return True
        except fir.FirmaNoValida as e:
            motivo = f"la firma no se verifica con versiones/firmantes_permitidos: {e}"
            destino.unlink(missing_ok=True)
    if obligatorias:
        fallo(f"no se ha firmado MANIFIESTO.json ({motivo}); sin firma no se puede actualizar desde "
              "Configuración.\n" + explicar_firma(), 3)
    aviso(f"MANIFIESTO.json sin firma ({motivo}): esta versión no se podrá aplicar desde Configuración → Actualizaciones.")
    return False


def exigir_requisitos_de_firma(obligatorias: bool, accion: str) -> bool:
    """Comprueba clave y firmantes. Obligatorias: se niega; si no, avisa. Devuelve si se podrá firmar."""
    problemas = []
    if not hay_clave_de_firma():
        problemas.append("no hay clave de firma (user.signingkey)")
    if not firmantes_reales():
        problemas.append("versiones/firmantes_permitidos no tiene ningún firmante real (solo comentarios)")
    if not problemas:
        return True
    if obligatorias:
        fallo(f"{accion} en producción (ENVIRONMENT={entorno_actual()}) exige firma SSH de un firmante de "
              "versiones/firmantes_permitidos y falta: " + "; ".join(problemas) + ".\n" + explicar_firma())
    aviso(f"desarrollo (ENVIRONMENT={entorno_actual()}): {'; '.join(problemas)}. Sigue sin firma; en producción sería un error.")
    return hay_clave_de_firma()


def explicar_firma() -> str:
    return ("Para firmar (obligatorio en producción y con --exigir-firmas; opcional en desarrollo):\n"
            "  SSH (lo más simple):  git config gpg.format ssh\n"
            "                        git config user.signingkey ~/.ssh/id_ed25519.pub\n"
            "                        y añade «correo clave-pública» a versiones/firmantes_permitidos;\n"
            "                        git config gpg.ssh.allowedSignersFile versiones/firmantes_permitidos\n"
            "  GPG:                  git config user.signingkey <ID de la clave>\n"
            "Ver docs/seguridad/ciclo_de_desarrollo_seguro.md §4.")


def ultima_version(antes_de: str = "HEAD") -> tuple[str | None, str | None]:
    rc, tag, _ = git_rc("describe", "--tags", "--abbrev=0", "--match", "v[0-9]*", antes_de)
    if rc != 0 or not tag:
        return None, None
    return tag, git("rev-list", "-n", "1", tag)


def commits_del_rango(desde: str | None, hasta: str) -> list[dict]:
    rango = f"{desde}..{hasta}" if desde else hasta
    sep, fin = "\x1f", "\x1e"
    salida = git("log", f"--format=%H{sep}%an{sep}%ae{sep}%cn{sep}%ce{sep}%s{sep}%b{fin}", rango)
    commits = []
    for bloque in salida.split(fin):
        bloque = bloque.strip("\n")
        if not bloque.strip():
            continue
        partes = bloque.split(sep)
        if len(partes) < 7:
            continue
        sha, an, ae, cn, ce, asunto, cuerpo = partes[:7]
        coautores = re.findall(r"^co-authored-by:\s*(.+?)\s*<([^>]+)>\s*$", cuerpo, flags=re.I | re.M)
        commits.append({"sha": sha.strip(), "autor": an, "email": ae.lower(), "confirmado_por": cn,
                        "email_confirmado": ce.lower(), "asunto": asunto[:200],
                        "coautores": [{"nombre": n, "email": e.lower()} for n, e in coautores]})
    return commits


def commits_de_codigo(desde: str | None, hasta: str) -> list[dict]:
    """Commits del rango menos los que solo tocan `versiones/revisiones/` (revisiones anteriores)."""
    salida = []
    for c in commits_del_rango(desde, hasta):
        ficheros = [f for f in git("show", "--name-only", "--format=", c["sha"]).splitlines() if f]
        if ficheros and all(f.startswith("versiones/revisiones/") for f in ficheros):
            continue
        salida.append(c)
    return salida


def personas_del_rango(commits: list[dict]) -> tuple[set[str], set[str]]:
    """(correos, nombres en minúsculas) de autores, coautores y quienes confirmaron."""
    correos, nombres = set(), set()
    for c in commits:
        correos.add(c["email"])
        nombres.add(c["autor"].casefold())
        if c["email_confirmado"] not in COMMITTERS_NEUTROS:
            correos.add(c["email_confirmado"])
            nombres.add(c["confirmado_por"].casefold())
        for co in c["coautores"]:
            correos.add(co["email"])
            nombres.add(co["nombre"].casefold())
    return correos, nombres


def es_parte(persona: dict, commits: list[dict]) -> bool:
    correos, nombres = personas_del_rango(commits)
    return persona["email"].lower() in correos or persona["nombre"].casefold() in nombres


def ruta_revision(v: str) -> Path:
    return REVISIONES / f"{v}.json"


# ── estado ──────────────────────────────────────────────────────────────────

def cmd_estado(_args) -> None:
    tag, sha = ultima_version()
    head = git("rev-parse", "HEAD")
    commits = commits_de_codigo(sha, head)
    info(f"última versión: {tag or '(ninguna)'}; HEAD {head[:12]}; commits sin publicar: {len(commits)}")
    correos, _ = personas_del_rango(commits)
    info(f"personas que han escrito o confirmado esos commits (no pueden revisar): {', '.join(sorted(correos)) or '-'}")
    info(f"árbol limpio: {'sí' if arbol_limpio() else 'NO (confirma o descarta antes de revisar)'}")
    info(f"clave de firma configurada: {'sí' if hay_clave_de_firma() else 'no'}")
    info(f"entorno: {entorno_actual()}; firmas SSH {'OBLIGATORIAS (producción)' if es_produccion() else 'opcionales (desarrollo)'}; "
         f"firmantes reales en versiones/firmantes_permitidos: {len(firmantes_reales())}")
    yo = identidad()
    info(f"tú ({yo['email']}) {'NO puedes' if es_parte(yo, commits) else 'puedes'} revisar esta versión")


# ── revisar ─────────────────────────────────────────────────────────────────

def cmd_revisar(args) -> None:
    v = comprobar_version(args.version)
    if etiqueta_existe(v):
        fallo(f"la versión {v} ya está publicada (existe la etiqueta)")
    ruta = ruta_revision(v)
    if ruta.exists() and not args.rehacer:
        fallo(f"ya hay una revisión de {v} ({ruta.relative_to(RAIZ)}). Para sustituirla: --rehacer")
    if not arbol_limpio():
        fallo("hay cambios sin confirmar: se revisa lo confirmado. Confírmalos o descártalos antes.")
    resultado = args.resultado
    if resultado not in RESULTADOS:
        fallo(f"--resultado debe ser uno de {RESULTADOS}")
    if resultado == "rechazada" and not (args.notas or "").strip():
        fallo("una revisión rechazada necesita --notas con el motivo")
    obligatorias = firmas_obligatorias(args.exigir_firmas)
    exigir_requisitos_de_firma(obligatorias, "revisar")
    yo = identidad()
    tag, desde = ultima_version()
    hasta = git("rev-parse", "HEAD")
    commits = commits_de_codigo(desde, hasta)
    if not commits:
        fallo("no hay commits nuevos desde la última versión: no hay nada que revisar")
    if es_parte(yo, commits):
        fallo(f"revisión independiente: {yo['nombre']} <{yo['email']}> ha escrito, coescrito o confirmado "
              "commits de esta versión y no puede revisarla. Tiene que revisarla otra persona.", 3)
    correos, _ = personas_del_rango(commits)
    doc = {
        "formato": FORMATO_VERSION_HERRAMIENTA,
        "version": v,
        "resultado": resultado,
        "revisor": yo,
        "fecha": ahora_iso(),
        "desde": {"etiqueta": tag, "commit": desde},
        "hasta": hasta,
        "commits": [{"sha": c["sha"], "autor": c["autor"], "email": c["email"], "asunto": c["asunto"]}
                    for c in commits],
        "autores": sorted(correos),
        "alcance_declarado": [
            "He revisado los cambios de todos los commits listados (diff completo desde la versión anterior).",
            "He revisado que no introducen secretos, cambios de permisos o de seguridad sin justificar.",
            "Sé que publicar exige SBOM, análisis de dependencias y etiqueta con manifiesto (scripts/release.py).",
        ],
        "notas": (args.notas or "").strip(),
    }
    REVISIONES.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    rel = ruta.relative_to(RAIZ).as_posix()
    git("add", "--", rel)
    firmar = hay_clave_de_firma()
    mensaje = f"Revisión independiente de la versión {v}: {resultado}\n\nRevisor: {yo['nombre']} <{yo['email']}>\n" \
              f"Rango: {(desde or 'inicio')[:12]}..{hasta[:12]} ({len(commits)} commits)"
    git("commit", *(["-S"] if firmar else []), "-m", mensaje, "--", rel)
    info(f"revisión registrada en {rel} y confirmada ({'firmada' if firmar else 'SIN firma'}).")
    if obligatorias:
        rc, _, err = _git_verificar("verify-commit", "HEAD")
        if rc != 0:
            fallo("el commit de revisión no queda firmado por un firmante de versiones/firmantes_permitidos "
                  f"({err.splitlines()[-1] if err else 'verify-commit falló'}). Añade tu clave pública con tu correo a ese "
                  "fichero, configura gpg.format=ssh y user.signingkey, deshaz el commit (git reset --soft HEAD~1) "
                  "y repite.\n" + explicar_firma(), 3)
    if not firmar:
        aviso("el commit de revisión no está firmado: la identidad del revisor es solo la de git config.\n"
              + explicar_firma())
    info("Sube el commit (git push) y quien publique ejecuta: setup.bat release " + v)


# ── publicar ────────────────────────────────────────────────────────────────

def _verificar_revision(v: str, exigir_firmas: bool) -> dict:
    """`exigir_firmas`: firmas obligatorias (producción o --exigir-firmas)."""
    rel = ruta_revision(v).relative_to(RAIZ).as_posix()
    rc, contenido, _ = git_rc("show", f"HEAD:{rel}")
    if rc != 0:
        fallo(f"no hay revisión independiente confirmada para {v} ({rel}). "
              f"Tiene que ejecutarla otra persona: setup.bat release revisar {v} --resultado aprobada", 3)
    try:
        doc = json.loads(contenido)
    except ValueError:
        fallo(f"{rel} no es JSON válido", 3)
    if doc.get("version") != v:
        fallo(f"{rel} es de la versión {doc.get('version')!r}, no de {v}", 3)
    if doc.get("resultado") != "aprobada":
        fallo(f"la revisión de {v} está «{doc.get('resultado')}»: no se publica", 3)
    hasta = doc.get("hasta") or ""
    if git_rc("merge-base", "--is-ancestor", hasta, "HEAD")[0] != 0:
        fallo(f"el commit revisado ({hasta[:12]}) no está en la historia de HEAD", 3)
    tag, desde = ultima_version(hasta)
    if (doc.get("desde") or {}).get("commit") != desde:
        fallo("la revisión no parte de la última versión publicada: hay que revisar otra vez", 3)
    posteriores = [p for p in git("diff", "--name-only", hasta, "HEAD").splitlines() if p]
    ajenos = [p for p in posteriores if not p.startswith("versiones/revisiones/")]
    if ajenos:
        fallo("hay cambios posteriores a lo revisado (" + ", ".join(ajenos[:8]) +
              (" …" if len(ajenos) > 8 else "") + "): hay que revisar otra vez", 3)
    commits = commits_de_codigo(desde, hasta)
    revisor = doc.get("revisor") or {}
    if not revisor.get("email") or es_parte({"nombre": revisor.get("nombre", ""), "email": revisor["email"]}, commits):
        fallo(f"el revisor {revisor.get('email')} es autor, coautor o confirmó commits de la versión", 3)
    commit_rev = git("log", "-1", "--format=%H", "--", rel)
    autor_rev = git("log", "-1", "--format=%ae", commit_rev).lower()
    if autor_rev != revisor["email"].lower():
        fallo(f"el commit de la revisión lo hizo {autor_rev}, no el revisor {revisor['email']}", 3)
    partes_firma = git("log", "-1", "--format=%G?%x1f%GS", commit_rev).split("\x1f")
    estado_firma = partes_firma[0] or "N"
    firmante = partes_firma[1] if len(partes_firma) > 1 else ""
    firmada = estado_firma == "G"
    if exigir_firmas:
        rc, _, err = _git_verificar("verify-commit", commit_rev)
        if rc != 0:
            fallo(f"el commit de la revisión ({commit_rev[:12]}) no está firmado por un firmante de "
                  f"versiones/firmantes_permitidos ({err.splitlines()[-1] if err else 'verify-commit falló'}). "
                  "Quien revisa debe repetir la revisión (--rehacer) con su clave SSH dada de alta.\n"
                  + explicar_firma(), 3)
        firmada = True
    if firmada and firmante and revisor["email"].lower() not in firmante.lower() and \
            revisor.get("nombre", "").casefold() not in firmante.casefold():
        fallo(f"el commit de revisión está firmado por «{firmante}», que no es el revisor {revisor['email']}", 3)
    if not firmada:
        if exigir_firmas:
            fallo("el commit de la revisión no tiene una firma válida (firmas obligatorias).\n" + explicar_firma(), 3)
        aviso("el commit de la revisión no tiene firma válida: se registra en el manifiesto como «sin_firma».")
    return {"archivo": rel, "sha256": hashlib.sha256(contenido.encode("utf-8")).hexdigest(),
            "revisor": revisor, "resultado": doc["resultado"], "fecha": doc.get("fecha"),
            "commit_revision": commit_rev, "commit_revisado": hasta, "desde": {"etiqueta": tag, "commit": desde},
            "commits": len(commits), "firma": "valida" if firmada else ("no_valida" if estado_firma not in ("N", "") else "sin_firma"),
            "firmante": firmante or None}


def _ejecutar(cmd: list[str], cwd: Path, salida: Path | None = None) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return 127, f"no se encuentra {cmd[0]}"
    if salida is not None and r.stdout and not salida.exists():
        salida.write_text(r.stdout, encoding="utf-8")
    return r.returncode, (r.stderr or "").strip()[-2000:]


def _sbom_backend(destino: Path) -> None:
    rc, err = _ejecutar([sys.executable, "-m", "cyclonedx_py", "requirements", "requirements.lock",
                         "--output-format", "JSON", "--output-reproducible", "--output-file", str(destino)], RAIZ)
    if rc != 0 or not destino.exists():
        fallo("no se pudo generar el SBOM del backend (cyclonedx-py). Instala las herramientas de versión:\n"
              "  .venv\\Scripts\\pip install --require-hashes -r requirements-release.lock   (Windows)\n"
              "  .venv/bin/pip install --require-hashes -r requirements-release.lock        (Linux/macOS)\n" + err)


def _npx() -> str | None:
    return shutil.which("npx.cmd") or shutil.which("npx")


def _npm() -> str | None:
    return shutil.which("npm.cmd") or shutil.which("npm")


def _sbom_frontend(destino: Path) -> None:
    npx = _npx()
    if not npx or not (FRONTEND / "package-lock.json").exists():
        fallo("no se puede generar el SBOM del frontend: hace falta Node (npx) y frontend/package-lock.json")
    rc, err = _ejecutar([npx, "--yes", CYCLONEDX_NPM, "--package-lock-only", "--output-format", "JSON",
                         "--output-reproducible", "--output-file", str(destino)], FRONTEND)
    if rc != 0 or not destino.exists():
        fallo(f"no se pudo generar el SBOM del frontend ({CYCLONEDX_NPM}):\n{err}")


def _auditoria_pip(destino: Path) -> dict:
    rc, err = _ejecutar([sys.executable, "-m", "pip_audit", "--require-hashes", "--disable-pip", "-r", "requirements.lock", "--format", "json",
                         "--progress-spinner", "off", "--output", str(destino)], RAIZ)
    if not destino.exists():
        return {"ejecutado": False, "error": err[-500:] or f"código {rc}"}
    try:
        datos = json.loads(destino.read_text(encoding="utf-8"))
    except ValueError:
        return {"ejecutado": False, "error": "salida no JSON"}
    deps = datos.get("dependencies", []) if isinstance(datos, dict) else datos
    vulns = [{"paquete": d.get("name"), "version": d.get("version"), "id": x.get("id"),
              "corregida_en": x.get("fix_versions")} for d in deps for x in (d.get("vulns") or [])]
    # PENDIENTE 103: las aceptadas con motivo y sin caducar (docs/seguridad/vulnerabilidades_aceptadas.json) quedan
    # en el informe pero no bloquean.
    from scripts.vulnerabilidades_aceptadas import ids_vigentes
    aceptadas_ids = ids_vigentes()
    bloquean = [v for v in vulns if v["id"] not in aceptadas_ids]
    aceptadas = [v for v in vulns if v["id"] in aceptadas_ids]
    return {"ejecutado": True, "vulnerabilidades": len(bloquean), "detalle": bloquean[:50],
            "aceptadas": len(aceptadas), "detalle_aceptadas": aceptadas[:50]}


def _auditoria_npm(destino: Path) -> dict:
    npm = _npm()
    if not npm:
        return {"ejecutado": False, "error": "no se encuentra npm"}
    rc, err = _ejecutar([npm, "audit", "--json", "--package-lock-only"], FRONTEND, destino)
    if not destino.exists():
        return {"ejecutado": False, "error": err[-500:] or f"código {rc}"}
    try:
        datos = json.loads(destino.read_text(encoding="utf-8"))
    except ValueError:
        return {"ejecutado": False, "error": "salida no JSON"}
    if "error" in datos and "metadata" not in datos:
        return {"ejecutado": False, "error": str(datos.get("error"))[:500]}
    cuenta = (datos.get("metadata") or {}).get("vulnerabilities") or {}
    return {"ejecutado": True, **{k: int(cuenta.get(k, 0)) for k in ("info", "low", "moderate", "high", "critical", "total")}}


def _sast(destino: Path) -> dict:
    ruff = shutil.which("ruff") or shutil.which("ruff.exe")
    if not ruff:
        return {"ejecutado": False, "error": "ruff no instalado (informativo)"}
    _ejecutar([ruff, "check", "app", "--select", "S", "--output-format", "json", "--exit-zero"], RAIZ, destino)
    try:
        hallazgos = json.loads(destino.read_text(encoding="utf-8"))
    except Exception:
        return {"ejecutado": False, "error": "salida no JSON"}
    por_regla: dict[str, int] = {}
    for h in hallazgos:
        por_regla[h.get("code") or "?"] = por_regla.get(h.get("code") or "?", 0) + 1
    return {"ejecutado": True, "hallazgos": len(hallazgos), "por_regla": dict(sorted(por_regla.items()))}


def cmd_publicar(args) -> None:
    v = comprobar_version(args.version)
    if etiqueta_existe(v):
        fallo(f"la versión {v} ya existe (etiqueta)")
    if not arbol_limpio():
        fallo("hay cambios sin confirmar: se publica exactamente lo confirmado y revisado.")
    obligatorias = firmas_obligatorias(args.exigir_firmas)
    firmar = exigir_requisitos_de_firma(obligatorias, "publicar")
    yo = identidad()
    head = git("rev-parse", "HEAD")
    info(f"publicando {v} desde {head[:12]} (publica {yo['email']})")

    sin_revision = (args.sin_revision or "").strip()
    rel_revision = ruta_revision(v).relative_to(RAIZ).as_posix()
    if sin_revision and git_rc("show", f"HEAD:{rel_revision}")[0] != 0:
        # 23-12-2026 (PENDIENTE 160): publicar sin revisión independiente es una aceptación de riesgo explícita, igual
        # que --aceptar-riesgo: vale en cualquier entorno, pero queda con motivo, quién y cuándo en el manifiesto y en
        # la etiqueta, y la pantalla de Actualizaciones lo enseña en esa versión. Si hay revisión, se usa.
        revision = {"omitida": True, "motivo": sin_revision, "por": yo, "fecha": ahora_iso(), "firma": "sin_revision"}
        aviso(f"se publica SIN revisión independiente: {sin_revision}")
    else:
        revision = _verificar_revision(v, obligatorias)
        info(f"revisión independiente correcta: {revision['revisor']['email']} ({revision['firma']}).")

    destino = VERSIONES / v
    if destino.exists() and any(destino.iterdir()):
        fallo(f"{destino.relative_to(RAIZ)} ya tiene ficheros de un intento anterior: bórralos y repite")
    destino.mkdir(parents=True, exist_ok=True)

    info("SBOM del backend (CycloneDX JSON)…")
    _sbom_backend(destino / "sbom-backend.cdx.json")
    info("SBOM del frontend (CycloneDX JSON)…")
    _sbom_frontend(destino / "sbom-frontend.cdx.json")
    info("análisis de dependencias (pip-audit, npm audit) y SAST informativo (ruff S)…")
    pip = _auditoria_pip(destino / "auditoria-pip.json")
    npm = _auditoria_npm(destino / "auditoria-npm.json")
    sast = _sast(destino / "sast-ruff.json")
    problemas = []
    if not pip.get("ejecutado"):
        problemas.append(f"pip-audit no se ejecutó ({pip.get('error')})")
    elif pip["vulnerabilidades"]:
        problemas.append(f"pip-audit: {pip['vulnerabilidades']} vulnerabilidades")
    if not npm.get("ejecutado"):
        problemas.append(f"npm audit no se ejecutó ({npm.get('error')})")
    elif npm["critical"] or npm["high"]:
        problemas.append(f"npm audit: {npm['critical']} críticas y {npm['high']} altas")
    aceptacion = None
    if problemas:
        if not (args.aceptar_riesgo or "").strip():
            fallo("el análisis de dependencias no está limpio: " + "; ".join(problemas) +
                  f".\nCorrige y repite, o acepta el riesgo con motivo: --aceptar-riesgo \"...\" "
                  f"(queda en el manifiesto y en la etiqueta). Informes en {destino.relative_to(RAIZ)}.", 4)
        aceptacion = {"motivo": args.aceptar_riesgo.strip(), "por": yo, "problemas": problemas, "fecha": ahora_iso()}
        aviso("se publica con riesgo aceptado: " + "; ".join(problemas))

    paquete = destino / f"contecflow-{v}.tar.gz"
    git("archive", "--format=tar.gz", f"--prefix=contecflow-{v}/", "-o", str(paquete), "HEAD")

    artefactos = []
    for f in sorted(destino.iterdir()):
        if f.is_file():
            artefactos.append({"nombre": f.name, "sha256": sha256_de(f), "bytes": f.stat().st_size})
    manifiesto = {
        "formato": FORMATO_VERSION_HERRAMIENTA,
        "producto": "contecflow",
        "version": v,
        "commit": head,
        "fecha": ahora_iso(),
        "publicado_por": yo,
        "alcance": ["saas", "instalado_en_cliente"],
        "revision_independiente": revision,
        "analisis": {"pip_audit": pip, "npm_audit": npm, "sast_ruff": sast},
        "riesgo_aceptado": aceptacion,
        "etiqueta_firmada": firmar,
        "firmas_obligatorias": obligatorias,
        "entorno": entorno_actual(),
        "herramientas": {"sbom_backend": "cyclonedx-py (cyclonedx-bom)", "sbom_frontend": CYCLONEDX_NPM,
                         "dependencias": ["pip-audit", "npm audit"], "sast": "ruff --select S (informativo)"},
        "artefactos": artefactos,
    }
    ruta_m = destino / "MANIFIESTO.json"
    ruta_m.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    huella_m = sha256_de(ruta_m)
    sumas = "".join(f"{a['sha256']}  {a['nombre']}\n" for a in artefactos) + f"{huella_m}  MANIFIESTO.json\n"
    (destino / "SHA256SUMS").write_text(sumas, encoding="utf-8")
    firmar_manifiesto(ruta_m, obligatorias)

    linea_revision = (f"Revisión independiente: OMITIDA ({revision['motivo']})\n" if revision.get("omitida") else
                      f"Revisión independiente: {revision['revisor']['nombre']} <{revision['revisor']['email']}>, "
                      f"{revision['resultado']}, commit {revision['commit_revision'][:12]} ({revision['firma']})\n")
    mensaje = (f"contecflow {v}\n\n"
               + linea_revision +
               f"Publicado por: {yo['nombre']} <{yo['email']}>\n"
               f"Manifiesto SHA-256: {huella_m}\n"
               + (f"Riesgo aceptado: {aceptacion['motivo']}\n" if aceptacion else "")
               + "\n" + sumas)
    ruta_msg = destino / ".mensaje-etiqueta.txt"
    ruta_msg.write_text(mensaje, encoding="utf-8")
    try:
        git("tag", "-s" if firmar else "-a", v, "-F", str(ruta_msg), head)
    finally:
        ruta_msg.unlink(missing_ok=True)
    if obligatorias:
        rc, _, err = _git_verificar("tag", "-v", v)
        if rc != 0:
            git_rc("tag", "-d", v)
            fallo(f"la etiqueta {v} no queda firmada por un firmante de versiones/firmantes_permitidos "
                  f"({err.splitlines()[-1] if err else 'tag -v falló'}); se ha borrado. Revisa que tu clave pública "
                  "esté en ese fichero con tu correo, y repite (borra antes versiones/" + v + ").\n" + explicar_firma(), 3)
    info(f"etiqueta {v} creada ({'firmada' if firmar else 'anotada SIN firma'}).")
    if not firmar:
        aviso("la etiqueta no está firmada.\n" + explicar_firma())
    info("Hecho. Siguientes pasos (a mano):")
    info(f"  1. git push origin {v}")
    info(f"  2. git add versiones/{v} && git commit -m \"Evidencias de la versión {v}\" && git push "
         "(el .tar.gz no se sube: está en .gitignore)")
    info("  3. Sube MANIFIESTO.json y los SBOM como evidencia del control «sbom-y-versiones-firmadas» del programa "
         "«contecflow como proveedor» (Certificaciones).")
    info("  4. Despliega la etiqueta según docs/DESPLIEGUE.md («Versiones del producto»).")
    info(f"  5. setup release subir {v}: la publica en GitHub Releases con MANIFIESTO.json, MANIFIESTO.json.sig y "
         f"contecflow-{v}.tar.gz como activos (lo que ofrece Configuración → Actualizaciones, DESPLIEGUE «I»).")


# ── subir ───────────────────────────────────────────────────────────────────

ACTIVOS_DE_ACTUALIZACION = ("MANIFIESTO.json", "MANIFIESTO.json.sig")


def notas_de(v: str) -> str:
    """Notas de la publicación: `versiones/<v>/NOTAS.md` si existe; si no, la sección de esa versión del CHANGELOG
    (si la hay) o una línea con la versión."""
    propia = VERSIONES / v / "NOTAS.md"
    texto = propia.read_text(encoding="utf-8") if propia.is_file() else f"contecflow {v}. Cambios en CHANGELOG.md."
    try:
        revision = json.loads((VERSIONES / v / "MANIFIESTO.json").read_text(encoding="utf-8")).get("revision_independiente") or {}
    except (OSError, ValueError):
        revision = {}
    if revision.get("omitida"):
        # Lo ve quien decide en Configuración → Actualizaciones (las notas de la versión).
        texto = f"> **Publicada sin revisión independiente**: {revision.get('motivo')}\n\n" + texto
    return texto


def cmd_subir(args) -> None:
    """23-12-2026 (PENDIENTE 160): publica en GitHub Releases lo que dejó `publicar` (con `gh`, sesión de quien
    publica: `gh auth login`). Antes se hacía a mano y la pantalla de Actualizaciones no veía ninguna versión."""
    v = comprobar_version(args.version)
    destino = VERSIONES / v
    activos = [destino / n for n in (*ACTIVOS_DE_ACTUALIZACION, f"contecflow-{v}.tar.gz")]
    faltan = [a.name for a in activos if not a.is_file()]
    if faltan:
        fallo(f"faltan en {destino.relative_to(RAIZ)}: {', '.join(faltan)} (primero: setup release publicar {v})")
    if not etiqueta_existe(v):
        fallo(f"no existe la etiqueta {v}")
    gh = shutil.which("gh")
    if not gh:
        fallo("hace falta GitHub CLI (gh): https://cli.github.com y luego gh auth login")
    if subprocess.run([gh, "auth", "status"], capture_output=True).returncode != 0:
        fallo("gh no tiene sesión: ejecuta gh auth login (una vez) y repite")
    rc, _, err = git_rc("push", "origin", f"refs/tags/{v}")
    if rc != 0:
        fallo(f"no se pudo subir la etiqueta {v}: {err.strip()[-500:]}")
    notas = destino / ".notas-publicacion.md"
    notas.write_text(notas_de(v), encoding="utf-8")
    try:
        orden = [gh, "release", "create", v, "--verify-tag", "--title", f"contecflow {v}", "--notes-file", str(notas),
                 *(["--prerelease"] if "-" in v else []), *(str(a) for a in activos)]
        r = subprocess.run(orden, cwd=RAIZ, capture_output=True, text=True)
    finally:
        notas.unlink(missing_ok=True)
    if r.returncode != 0:
        fallo(f"gh release create falló: {(r.stderr or r.stdout).strip()[-800:]}")
    info(f"{v} publicada en GitHub Releases: {r.stdout.strip()}")


# ── verificar ───────────────────────────────────────────────────────────────

def cmd_verificar(args) -> None:
    v = comprobar_version(args.version)
    if not etiqueta_existe(v):
        fallo(f"no existe la etiqueta {v}")
    obligatorias = firmas_obligatorias(args.exigir_firmas)
    rc, _, err = _git_verificar("tag", "-v", v) if obligatorias else git_rc("tag", "-v", v)
    firma = "valida" if rc == 0 else "sin_firma_o_no_valida"
    detalle = f" ({err.splitlines()[-1]})" if rc != 0 and err else ""
    info(f"firma de la etiqueta: {firma}{detalle}")
    mensaje = git("tag", "-l", "--format=%(contents)", v)
    m = re.search(r"Manifiesto SHA-256: ([0-9a-f]{64})", mensaje)
    destino = VERSIONES / v
    ok = True
    if not m:
        aviso("la etiqueta no lleva huella de manifiesto (no la creó scripts/release.py)")
        ok = False
    elif not (destino / "MANIFIESTO.json").exists():
        aviso(f"no está {destino.relative_to(RAIZ)}/MANIFIESTO.json en esta copia: solo se ha comprobado la firma")
    else:
        if sha256_de(destino / "MANIFIESTO.json") != m.group(1):
            aviso("MANIFIESTO.json NO coincide con la huella de la etiqueta")
            ok = False
        manifiesto = json.loads((destino / "MANIFIESTO.json").read_text(encoding="utf-8"))
        for a in manifiesto.get("artefactos", []):
            f = destino / a["nombre"]
            if not f.exists():
                aviso(f"falta {a['nombre']} (los .tar.gz no se suben al repositorio)")
            elif sha256_de(f) != a["sha256"]:
                aviso(f"{a['nombre']}: SHA-256 distinto")
                ok = False
    if rc != 0 and obligatorias:
        aviso("firma de la etiqueta no válida y las firmas son obligatorias (producción o --exigir-firmas)")
        ok = False
    info("verificación " + ("correcta" if ok else "CON PROBLEMAS"))
    sys.exit(0 if ok else 5)


# ── Entrada ─────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> None:
    _salida_utf8()
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and PATRON_VERSION.match(argv[0]):
        argv.insert(0, "publicar")
    p = argparse.ArgumentParser(prog="release", description="Proceso de versión manual de contecflow")
    sub = p.add_subparsers(dest="accion", required=True)
    sub.add_parser("estado", help="última versión, commits pendientes y quién puede revisar")
    r = sub.add_parser("revisar", help="registra la revisión independiente (la ejecuta quien revisa)")
    r.add_argument("version")
    r.add_argument("--resultado", required=True, choices=RESULTADOS)
    r.add_argument("--notas", default="")
    r.add_argument("--rehacer", action="store_true", help="sustituye una revisión anterior de la misma versión")
    r.add_argument("--exigir-firmas", action="store_true")
    pb = sub.add_parser("publicar", help="SBOM, análisis, manifiesto y etiqueta (la ejecuta quien publica)")
    pb.add_argument("version")
    pb.add_argument("--aceptar-riesgo", default="", help="motivo para publicar con vulnerabilidades o sin análisis")
    pb.add_argument("--exigir-firmas", action="store_true", help="firmas obligatorias también en desarrollo (en producción ya lo son)")
    pb.add_argument("--sin-revision", default="", metavar="MOTIVO",
                    help="publica sin revisión independiente (riesgo aceptado: queda con motivo en manifiesto y etiqueta)")
    sb = sub.add_parser("subir", help="publica en GitHub Releases la versión ya preparada (gh)")
    sb.add_argument("version")
    vf = sub.add_parser("verificar", help="comprueba la firma de la etiqueta y los SHA-256")
    vf.add_argument("version")
    vf.add_argument("--exigir-firmas", action="store_true")
    args = p.parse_args(argv)
    if git_rc("rev-parse", "--is-inside-work-tree")[0] != 0:
        fallo("no es un repositorio git")
    {"estado": cmd_estado, "revisar": cmd_revisar, "publicar": cmd_publicar, "subir": cmd_subir,
     "verificar": cmd_verificar}[args.accion](args)


if __name__ == "__main__":
    main()
