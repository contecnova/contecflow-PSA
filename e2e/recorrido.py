"""Recorridos del manual (docs/MANUAL.md): siguen en la pantalla, botón a botón, los pasos que cuenta cada página.

- En la pasada normal (`python scripts/e2e.py`) comprueban en castellano que el manual no miente.
- Con `python scripts/e2e.py --capturas` hacen lo mismo en es, en y zh y guardan las capturas en
  `frontend/public/manual/<idioma>/`.

Los botones se buscan por su clave de la aplicación (la misma `{{modulo.clave}}` que escribe el manual).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

from playwright.sync_api import Page, expect

RAIZ = Path(__file__).resolve().parents[1]
CAPTURAS = os.environ.get("E2E_CAPTURAS") == "1"
IDIOMAS = ("es", "en", "zh")
ANCHO_MAXIMO = 1200
ALTO_DE_DIALOGO = 1400
CARGANDO = ".page-content .uiinde-rueda-carga, .page-content .ds-cargando, [role=dialog] .ds-cargando"   # el girador del kit
ESPERA_DE_CARGA_MS = 30_000
CONTENIDO = ".page-content, .chat-page"   # la pantalla sin el menú (el chat ocupa todo el alto, sin PageShell)

_textos: dict[str, dict] = {}


PORTAL = "portal:"   # `{{portal:clave}}`: el texto está en el diccionario del portal de clientes


def _diccionario(idioma: str, portal: bool = False) -> dict:
    nombre = f"portal/{idioma}.ts" if portal else f"langs/{idioma}.mjs"
    if nombre not in _textos:
        fichero = (RAIZ / "frontend" / "src" / "i18n" / nombre).as_uri()
        r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e",
                            f"import d from {json.dumps(fichero)}; process.stdout.write(JSON.stringify(d))"],
                           capture_output=True, encoding="utf-8", check=True)
        _textos[nombre] = json.loads(r.stdout)
    return _textos[nombre]


class Recorrido:
    """Las acciones de una persona siguiendo el manual en un idioma."""

    def __init__(self, idioma: str):
        self.idioma = idioma
        self._capturas: dict = {}

    def t(self, clave: str, **valores) -> str:
        if clave.startswith(PORTAL):
            return _diccionario(self.idioma, portal=True)[clave[len(PORTAL):]]
        valor = _diccionario(self.idioma)
        for parte in clave.split("."):
            valor = valor[parte]
        for k, v in valores.items():
            valor = valor.replace("{" + k + "}", str(v))
        return valor

    def boton(self, donde, clave: str, exacto: bool = True):
        return donde.get_by_role("button", name=self.t(clave), exact=exacto).first

    def campo(self, donde, clave: str):
        """El campo con esa etiqueta, obligatorio o no (la etiqueta lleva entonces un asterisco)."""
        return donde.get_by_label(re.compile(r"^\s*" + re.escape(self.t(clave)) + r"\s*\*?\s*$", re.IGNORECASE)) \
            .and_(donde.locator("input, select, textarea")).first

    @staticmethod
    def escribir_fecha(campo, dia) -> None:
        """Escribe la fecha con el orden que pide el campo en el idioma de la persona (lo dice su marcador)."""
        marcador = campo.get_attribute("placeholder") or "dd/mm/aaaa"
        valores = {"d": f"{dia:%d}", "m": f"{dia:%m}", "a": f"{dia:%Y}", "y": f"{dia:%Y}"}
        campo.fill(re.sub(r"([dmay])\1*", lambda m: valores[m.group(1)], marcador))
        campo.press("Tab")

    @staticmethod
    def elegir(desplegable, texto: str) -> None:
        """Elige la opción de nombre `texto` («PRJ-0007 — Portal de ventas», «Luis Vega (Desarrollo)»); espera a que la lista haya cargado."""
        opcion = desplegable.locator("option", has_text=re.compile(re.escape(texto) + r"\s*([(·—,-].*)?$")).first
        opcion.wait_for(state="attached")
        desplegable.select_option(value=opcion.get_attribute("value"))

    def captura(self, pagina: Page, nombre: str, zona=None) -> None:
        if not CAPTURAS:
            return
        from io import BytesIO

        from PIL import Image
        pagina.evaluate("document.documentElement.setAttribute('data-theme', 'light')")
        tamano = pagina.viewport_size
        if zona:   # un diálogo más alto que la ventana saldría cortado
            pagina.set_viewport_size({"width": tamano["width"], "height": ALTO_DE_DIALOGO})
        pagina.wait_for_load_state("networkidle")
        pagina.add_style_tag(content=".toast-context-contenedor { display: none !important }")
        expect(pagina.locator(CARGANDO)).to_have_count(0, timeout=ESPERA_DE_CARGA_MS)
        caja = None
        for _ in range(20):   # hasta que el diálogo deja de moverse o crecer
            pagina.wait_for_timeout(200)
            anterior, caja = caja, (zona or pagina.locator(CONTENIDO).first).bounding_box()
            if caja == anterior:
                break
        if zona:
            imagen = zona.screenshot(animations="disabled")
            pagina.set_viewport_size(tamano)
        else:   # sin zona: lo que se ve de la pantalla, sin el menú (a la anchura de lectura no se leería)
            alto = pagina.viewport_size["height"]
            imagen = pagina.screenshot(animations="disabled", clip={
                "x": caja["x"], "y": max(caja["y"], 0), "width": caja["width"],
                "height": min(caja["y"] + caja["height"], alto) - max(caja["y"], 0)})
        img = Image.open(BytesIO(imagen)).convert("RGB")
        if img.width > ANCHO_MAXIMO:
            img = img.resize((ANCHO_MAXIMO, round(img.height * ANCHO_MAXIMO / img.width)), Image.LANCZOS)
        self._capturas[nombre] = img

    def guardar_capturas(self) -> None:
        """Al acabar bien: ni capturas a medias ni recargas (Vite recarga la página si cambia la carpeta pública)."""
        destino = RAIZ / "frontend" / "public" / "manual" / self.idioma
        for nombre, img in self._capturas.items():
            destino.mkdir(parents=True, exist_ok=True)
            img.save(destino / f"{nombre}.webp", quality=82, method=6)
