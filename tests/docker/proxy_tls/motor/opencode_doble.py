"""Doble de la CLI de OpenCode para la prueba del proxy con inspección TLS (PENDIENTE 44).

La imagen real del motor (`ghcr.io/anomalyco/opencode`) y un modelo real necesitan credenciales y red que aquí
no hay (docs/DECISIONES.md §8). Este doble acepta exactamente lo que contecflow le pasa al motor y contesta
como él, así que todo lo demás es el camino real (`MotorOpenCode`, `sandbox.ejecutar`, proxy de la lista
blanca, proxy corporativo, CA, diff, GitLab):

    run --agent plan|build --format json --model <proveedor>/<modelo> "<instrucción>"

- Lee `OPENCODE_CONFIG_CONTENT` (permisos y `provider.contecflow.options.baseURL`) y la clave de
  `CONTECFLOW_MODEL_API_KEY`.
- Llama al modelo por HTTPS **por el proxy del entorno** (`HTTPS_PROXY`) y con el almacén de confianza del
  sistema o el de `SSL_CERT_FILE` (como cualquier cliente OpenSSL).
- Escribe la salida en eventos JSON, uno por línea, con la forma de OpenCode (`text`, `tokens`, `cost`) y, si
  la llamada falla, un evento `{"type": "error"}` y sale con 0, igual que OpenCode 1.2.
- En BUILD escribe los ficheros que diga el modelo, solo si el permiso `edit` es `allow`.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path


def _evento(datos: dict) -> None:
    print(json.dumps(datos), flush=True)


def _ficheros(raiz: Path, maximo: int = 200) -> list[str]:
    salida = []
    for ruta in sorted(raiz.rglob("*")):
        if ruta.is_file():
            salida.append(str(ruta.relative_to(raiz)))
            if len(salida) >= maximo:
                break
    return salida


def main(argv: list[str]) -> int:
    if not argv or argv[0] != "run":
        print("uso: run --agent plan|build --format json --model p/m <instrucción>", file=sys.stderr)
        return 2
    agente = argv[argv.index("--agent") + 1]
    modelo = argv[argv.index("--model") + 1].split("/", 1)[-1]
    instruccion = argv[-1]
    config = json.loads(os.environ.get("OPENCODE_CONFIG_CONTENT") or "{}")
    opciones = ((config.get("provider") or {}).get("contecflow") or {}).get("options") or {}
    base = str(opciones.get("baseURL") or "").rstrip("/")
    clave = os.environ.get("CONTECFLOW_MODEL_API_KEY", "")
    espacio = Path.cwd()
    cuerpo = json.dumps({"model": modelo, "messages": [
        {"role": "system", "content": f"agente: {agente}"},
        {"role": "user", "content": instruccion + "\n\nFicheros:\n" + "\n".join(_ficheros(espacio))},
    ]}).encode()
    peticion = urllib.request.Request(f"{base}/chat/completions", data=cuerpo, method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {clave}"})
    try:
        with urllib.request.urlopen(peticion, timeout=60) as r:
            respuesta = json.loads(r.read())
    except Exception as exc:  # noqa: BLE001 — como OpenCode: evento de error y salida 0
        _evento({"type": "error", "error": {"name": type(exc).__name__, "data": {"message": str(exc)[:500]}}})
        return 0
    texto = respuesta["choices"][0]["message"]["content"]
    uso = respuesta.get("usage") or {}
    if agente == "build":
        permiso = (config.get("permission") or {}).get("edit")
        datos = json.loads(texto)
        if permiso == "allow":
            for ruta, contenido in (datos.get("ficheros") or {}).items():
                destino = (espacio / ruta).resolve()
                if espacio.resolve() in destino.parents:
                    destino.parent.mkdir(parents=True, exist_ok=True)
                    destino.write_text(contenido)
        texto = datos.get("resumen") or ""
    _evento({"type": "text", "part": {"type": "text", "text": texto}})
    _evento({"type": "step_finish", "part": {"tokens": {"input": int(uso.get("prompt_tokens") or 0),
                                                        "output": int(uso.get("completion_tokens") or 0)},
                                             "cost": 0.0004}})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
