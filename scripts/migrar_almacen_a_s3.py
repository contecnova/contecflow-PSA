"""Migra el respaldo local de ficheros (`uploads/`) al S3/MinIO de la plataforma (PENDIENTE 76, docs/ALMACENAMIENTO.md).

Uso (o `setup.sh migrar-almacen-s3` / `setup.bat migrar-almacen-s3`, que pasan los argumentos):

    python scripts/migrar_almacen_a_s3.py [--simular] [--sin-borrar] [--limite N] [--prefijos documents,portal_servicio]

Con el stack Docker arrancado (`contecflow-api` en marcha) se ejecuta DENTRO de ese contenedor, que es donde está el
volumen `uploads_data` y la configuración de S3; `--local` lo fuerza en este equipo (modo programador).

Antes hay que configurar S3/MinIO en el `.env` (`AWS_*` / `S3_*`, docs/ALMACENAMIENTO.md); sin él, sale con código 2.

Cada fichero de `uploads/` (salvo `collaboration/`, que tiene su almacenamiento propio, y las carpetas con punto):

1. Se lee y se descifra (el respaldo local guarda en sobre, PENDIENTE 54) y se calcula su SHA-256.
2. Si en S3 ya está con la misma huella, no se vuelve a subir (idempotente). Si no, se sube con la MISMA clave
   (`documents/<empresa>/...`, `portal_valor/...`): las referencias de la base no cambian.
3. Se relee de S3 y se compara la huella. Solo si coincide se marca `verificado`.
4. Se actualizan las referencias: `document_versions.s3_url` / `s3_url_expires_at` de esa clave a NULL (la URL
   firmada local guardada ya no sirve; la próxima se firma en S3).
5. Solo entonces, y salvo `--sin-borrar`, se borra la copia local (`borrado`).

Reanudable: el estado de cada clave va a `uploads/.migracion_s3/estado.json` tras cada fichero; repetirlo sigue donde
lo dejó y no duplica. Al acabar deja un informe JSON en la misma carpeta y una línea en la cadena de auditoría de cada
empresa con ficheros movidos. Un fichero con bloqueo legal no se pierde: se copia y se verifica antes de borrar lo
local (el dato sigue existiendo, ahora en S3). Código de salida: 0 todo bien; 1 algún fallo; 2 sin S3.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

#: Carpetas de `uploads/` que no son del almacén común (`collaboration/` tiene el suyo).
EXCLUIDAS = ("collaboration",)


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha(contenido: bytes) -> str:
    return hashlib.sha256(contenido).hexdigest()


def claves_locales(raiz: Path, prefijos: list[str]) -> list[str]:
    """Las claves de `uploads/` a migrar, en orden estable."""
    salida = []
    for ruta in sorted(raiz.rglob("*")):
        if not ruta.is_file():
            continue
        partes = ruta.relative_to(raiz).parts
        if partes[0] in EXCLUIDAS or any(p.startswith(".") for p in partes):
            continue
        clave = "/".join(partes)
        if prefijos and not any(clave.startswith(p.rstrip("/") + "/") or clave == p for p in prefijos):
            continue
        salida.append(clave)
    return salida


class Estado:
    """`uploads/.migracion_s3/estado.json`: {clave: {"sha256", "estado", "en"}}; se guarda tras cada fichero."""

    def __init__(self, carpeta: Path, simular: bool):
        self.carpeta = carpeta
        self.ruta = carpeta / "estado.json"
        self.simular = simular
        self.datos: dict = json.loads(self.ruta.read_text(encoding="utf-8")) if self.ruta.exists() else {}

    def get(self, clave: str) -> dict:
        return self.datos.get(clave) or {}

    def poner(self, clave: str, **valores) -> None:
        self.datos[clave] = {**self.get(clave), **valores, "en": _ahora()}
        if not self.simular:
            self.carpeta.mkdir(parents=True, exist_ok=True)
            tmp = self.ruta.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.datos, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.ruta)


def actualizar_referencias(claves: list[str]) -> int:
    """Olvida la URL firmada local guardada de las versiones de documento de esas claves."""
    if not claves:
        return 0
    from app.db.contexto_de_tenant import contexto_de_sistema
    from app.db.session import SessionLocal
    from app.models.documents import DocumentVersion
    db = SessionLocal()
    try:
        with contexto_de_sistema(db, "migración del almacén local a S3"):
            n = 0
            for i in range(0, len(claves), 500):
                n += int(db.query(DocumentVersion).filter(DocumentVersion.file_key.in_(claves[i:i + 500])).update(
                    {DocumentVersion.s3_url: None, DocumentVersion.s3_url_expires_at: None},
                    synchronize_session=False) or 0)
            db.commit()
            return n
    finally:
        db.close()


def auditar(movidos_por_empresa: dict[str, int], informe: str) -> None:
    """Una línea por empresa en la cadena de auditoría (`almacen_local` → `s3`)."""
    if not movidos_por_empresa:
        return
    from app.db.contexto_de_tenant import contexto_de_sistema
    from app.db.session import SessionLocal
    from app.services.audit import audit_log
    db = SessionLocal()
    try:
        with contexto_de_sistema(db, "migración del almacén local a S3: auditoría"):
            for org, n in movidos_por_empresa.items():
                audit_log(db, None, "migrate", "almacen_local", org, "uploads → S3",
                          new_values={"ficheros": n, "informe": informe}, organization_id=org,
                          user_name="scripts/migrar_almacen_a_s3.py")
            db.commit()
    finally:
        db.close()


def _empresa(clave: str) -> str | None:
    from app.services.s3_service import empresa_de_la_clave
    org = empresa_de_la_clave(clave)
    if org:
        return org
    partes = clave.split("/")
    return partes[1] if len(partes) > 2 and len(partes[1]) == 36 else None


def migrar(local, s3, raiz: Path, *, simular: bool, sin_borrar: bool, limite: int, prefijos: list[str],
           salida=print) -> dict:
    estado = Estado(raiz / ".migracion_s3", simular)
    resumen = {"subidos": 0, "ya_estaban": 0, "borrados": 0, "fallidos": 0, "pendientes": 0, "errores": []}
    verificados: list[str] = []
    por_empresa: dict[str, int] = {}
    claves = claves_locales(raiz, prefijos)
    hechos = 0
    for clave in claves:
        if limite and hechos >= limite:
            resumen["pendientes"] += 1
            continue
        if estado.get(clave).get("estado") == "borrado":
            continue
        hechos += 1
        try:
            contenido = local.get_file_bytes(clave)
            huella = _sha(contenido)
            if simular:
                salida(f"[simular] {clave} ({len(contenido)} B)")
                continue
            try:
                ya = _sha(s3.get_file_bytes(clave)) == huella
            except Exception:  # noqa: BLE001 - no está (o no se puede leer): se sube
                ya = False
            if ya:
                resumen["ya_estaban"] += 1
            else:
                tipo = mimetypes.guess_type(clave)[0] or "application/octet-stream"
                s3.put_bytes(clave, contenido, tipo)
                if _sha(s3.get_file_bytes(clave)) != huella:
                    raise ValueError("la huella SHA-256 releída de S3 no coincide")
                resumen["subidos"] += 1
            estado.poner(clave, sha256=huella, estado="verificado")
            verificados.append(clave)
            org = _empresa(clave)
            if org:
                por_empresa[org] = por_empresa.get(org, 0) + 1
        except Exception as e:  # noqa: BLE001 - se anota y sigue; lo local no se toca
            resumen["fallidos"] += 1
            resumen["errores"].append({"clave": clave, "error": str(e)[:300]})
            estado.poner(clave, estado="fallido", error=str(e)[:300])
            salida(f"FALLO {clave}: {e}")
    if simular:
        resumen["a_migrar"] = hechos
        return resumen
    resumen["referencias"] = actualizar_referencias(verificados)
    if not sin_borrar:
        for clave in verificados:
            if local.delete_file(clave):
                resumen["borrados"] += 1
            estado.poner(clave, estado="borrado")
    carpeta = raiz / ".migracion_s3"
    carpeta.mkdir(parents=True, exist_ok=True)
    informe = carpeta / f"informe-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.json"
    informe.write_text(json.dumps({**resumen, "fecha": _ahora(), "sin_borrar": sin_borrar, "prefijos": prefijos},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
    resumen["informe"] = str(informe)
    try:
        auditar(por_empresa, informe.name)
    except Exception as e:  # noqa: BLE001 - sin base no se audita, pero la copia está hecha y verificada
        salida(f"AVISO: sin auditoría ({e})")
    return resumen


CONTENEDOR = "contecflow-api"


def _en_el_contenedor(argv: list[str]) -> int | None:
    """Si el stack Docker está arrancado y no estamos dentro, se ejecuta en `contecflow-api` (su `uploads/`)."""
    import shutil
    import subprocess  # noqa: S404 - órdenes fijas de docker, sin shell
    if Path("/.dockerenv").exists() or not shutil.which("docker"):
        return None
    try:
        r = subprocess.run(["docker", "ps", "--filter", f"name=^{CONTENEDOR}$", "--format", "{{.Names}}"],  # noqa: S603,S607
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if CONTENEDOR not in (r.stdout or "").split():
        return None
    print(f"Stack Docker arrancado: se migra dentro de {CONTENEDOR}.")
    return subprocess.run(["docker", "exec", CONTENEDOR, "python", "scripts/migrar_almacen_a_s3.py", "--local",  # noqa: S603,S607
                           *argv]).returncode


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Migra uploads/ (respaldo local) al S3/MinIO de la plataforma.")
    p.add_argument("--simular", action="store_true", help="solo lista lo que migraría")
    p.add_argument("--sin-borrar", action="store_true", help="copia y verifica, pero conserva lo local")
    p.add_argument("--limite", type=int, default=0, help="como mucho N ficheros en esta pasada (0 = todos)")
    p.add_argument("--prefijos", default="", help="solo estas carpetas, separadas por comas (p. ej. documents)")
    p.add_argument("--local", action="store_true", help="en este equipo aunque el stack Docker esté arrancado")
    argv = list(sys.argv[1:] if argv is None else argv)
    a = p.parse_args(argv)
    if not a.local:
        rc = _en_el_contenedor(argv)
        if rc is not None:
            return rc
    from app.services.s3_service import _LOCAL_UPLOAD_ROOT, LocalFileStorage, S3Service
    s3 = S3Service()
    if not s3.is_available():
        print("S3/MinIO no está configurado en el .env (docs/ALMACENAMIENTO.md): nada que migrar.")
        return 2
    if not _LOCAL_UPLOAD_ROOT.exists():
        print("No hay uploads/: nada que migrar.")
        return 0
    resumen = migrar(LocalFileStorage(), s3, _LOCAL_UPLOAD_ROOT, simular=a.simular, sin_borrar=a.sin_borrar,
                     limite=a.limite, prefijos=[x.strip() for x in a.prefijos.split(",") if x.strip()])
    print(json.dumps({k: v for k, v in resumen.items() if k != "errores"}, ensure_ascii=False))
    for e in resumen["errores"][:20]:
        print(f"  {e['clave']}: {e['error']}")
    return 1 if resumen["fallidos"] else 0


if __name__ == "__main__":
    sys.exit(main())
