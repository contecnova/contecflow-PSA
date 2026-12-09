"""Doble HTTP de los conectores del marketplace (PENDIENTE 42): sin red ni credenciales reales.

`Doble` es el cliente común con `_enviar` sustituido: cada petición busca la primera ruta que
case (método + expresión sobre la URL) y devuelve su respuesta (o la siguiente de una lista). Guarda
cada llamada (método, URL y argumentos) para comprobar autenticación, paginación y cuerpos.
"""
from __future__ import annotations

import json as _json
import re

from app.services.conectores_marketplace.http import ClienteConReintentos


class Resp:
    def __init__(self, status_code: int = 200, cuerpo=None, headers: dict | None = None):
        self.status_code = status_code
        self._cuerpo = cuerpo
        self.headers = headers or {}
        self.text = "" if cuerpo is None else _json.dumps(cuerpo)
        self.content = self.text.encode()

    def json(self):
        if self._cuerpo is None:
            raise ValueError("sin cuerpo")
        return self._cuerpo


class Doble(ClienteConReintentos):
    def __init__(self, rutas: list, **kw):
        super().__init__(timeout=5, metrica="test", reintentos=kw.pop("reintentos", 2),
                         espera_maxima=kw.pop("espera_maxima", 30), dormir=self._dormir, **kw)
        self.rutas = [(m, re.compile(p), r) for m, p, r in rutas]
        self.hechas: list = []
        self.esperas: list = []

    def _dormir(self, s):
        self.esperas.append(s)

    def _enviar(self, metodo, url, **kw):
        self.hechas.append((metodo, url, kw))
        for m, patron, r in self.rutas:
            if m == metodo and patron.search(url):
                if callable(r):
                    return r(metodo, url, kw)
                if isinstance(r, list):
                    return r.pop(0) if len(r) > 1 else r[0]
                return r
        return Resp(404, {"error": {"message": f"sin ruta {metodo} {url}"}})

    def llamadas_a(self, patron: str) -> list:
        return [h for h in self.hechas if re.search(patron, h[1])]
