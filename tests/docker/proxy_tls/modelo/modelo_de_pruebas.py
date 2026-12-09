"""Modelo de IA de pruebas, compatible con la API de OpenAI (PENDIENTE 44, docs/DECISIONES.md §8).

No hay credenciales de ningún proveedor real: este servidor hace de «API del modelo» detrás del borde TLS
(`api.modelo.prueba.test`). Responde de forma determinista:

- `GET /v1/models`: la lista con el modelo de pruebas (prueba de conexión).
- `POST /v1/chat/completions`: si el mensaje de sistema es del agente PLAN, un plan con «FICHEROS:»; si es del
  agente BUILD, un JSON con los ficheros a escribir. Exige `Authorization: Bearer <MODELO_CLAVE>`.

Solo biblioteca estándar. Cada petición queda en la salida estándar (`docker logs`).
"""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CLAVE = os.environ.get("MODELO_CLAVE", "")
MODELO = os.environ.get("MODELO_NOMBRE", "modelo-de-pruebas")
ARREGLO = os.environ.get("MODELO_ARREGLO", "def guardar(datos):\n    return bool(datos)\n")

PLAN = "Cambiar la función guardar de app.py para que devuelva si se ha guardado.\nFICHEROS:\napp.py"


class Manejador(BaseHTTPRequestHandler):
    def _responder(self, codigo: int, datos: dict) -> None:
        cuerpo = json.dumps(datos).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _autorizado(self) -> bool:
        return bool(CLAVE) and self.headers.get("Authorization", "") == f"Bearer {CLAVE}"

    def do_GET(self):  # noqa: N802
        if not self._autorizado():
            return self._responder(401, {"error": {"message": "clave no válida"}})
        if self.path.rstrip("/").endswith("/models"):
            return self._responder(200, {"object": "list", "data": [{"id": MODELO, "object": "model"}]})
        return self._responder(404, {"error": {"message": "no existe"}})

    def do_POST(self):  # noqa: N802
        if not self._autorizado():
            return self._responder(401, {"error": {"message": "clave no válida"}})
        largo = int(self.headers.get("Content-Length") or 0)
        peticion = json.loads(self.rfile.read(largo) or b"{}")
        sistema = " ".join(m.get("content", "") for m in peticion.get("messages", []) if m.get("role") == "system")
        if "agente: build" in sistema:
            contenido = json.dumps({"resumen": "He cambiado guardar() en app.py.", "ficheros": {"app.py": ARREGLO}})
        else:
            contenido = PLAN
        self._responder(200, {
            "id": "chatcmpl-pruebas", "object": "chat.completion", "model": peticion.get("model", MODELO),
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": contenido}}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 40, "total_tokens": 160},
        })

    def log_message(self, formato, *args):  # a la salida estándar, sin cabeceras (llevan la clave)
        print(f"modelo: {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}", flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("MODELO_PUERTO", "8000"))), Manejador).serve_forever()
