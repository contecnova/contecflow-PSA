"""Vigía del bucle de eventos de cada worker de la API (PENDIENTE 67, 10-12-2026).

Incidente medido (Docker local, 10-12-2026 04:18:01 y 04:20:15 UTC): uvicorn mató dos workers
(«Child process [N] died») porque no contestaron su latido en 5 s; nginx dio 502 a la petición en
curso. Uvicorn 0.54 contesta ese latido desde un HILO del worker, así que solo lo pierde un proceso
que retiene el GIL ≥ 5 s: una recolección completa del GC (1,5-2 s medidos en reposo sobre los
~4,5 millones de objetos de la aplicación), código C que no suelta el GIL… Un bucle bloqueado por
E/S (consulta síncrona, `time.sleep`) suelta el GIL: no mata al worker pero congela todas sus
peticiones y WebSockets. Este módulo deja rastro de los dos casos, con su causa:

1. **Latido asíncrono** (`_latido`): cada `intervalo_s` mide cuánto tarda el bucle en volver;
   si se retrasa más de `umbral_s`, registra `WARNING` con el retraso medido.
2. **Hilo vigía** (`_vigilar`): si el latido no vuelve en `umbral_s`, toma la pila del hilo del
   bucle MIENTRAS sigue bloqueado y la registra (quién lo bloquea). Necesita el GIL: sirve para los
   bloqueos por E/S.
3. **Volcado de `faulthandler`** (`volcado_s`): el latido re-arma `faulthandler.dump_traceback_later`;
   si el bucle no vuelve en `volcado_s`, el hilo C de faulthandler —que NO necesita el GIL— escribe
   en stderr la pila de todos los hilos. Cubre el caso que mata al worker (GIL retenido) y se dispara
   antes de que uvicorn lo mate (`volcado_s` < `--timeout-worker-healthcheck`).
4. **Pausas del GC** (`gc_umbral_s`): `gc.callbacks` mide cada recolección y avisa de las largas.

Y `congelar_montón()`: `gc.freeze()` tras el arranque. Lo cargado al importar (rutas, modelos,
esquemas) vive lo que el proceso; congelado, la recolección completa deja de recorrerlo (medido en
el Docker: 1,48 s → 0,000 s; con 600.000 objetos nuevos, 0,055 s).

Ajustes (`app/core/config_groups/proceso_config.py`, `.env.example`): `VIGIA_BUCLE_ACTIVO`,
`VIGIA_BUCLE_UMBRAL_S`, `VIGIA_BUCLE_INTERVALO_S`, `VIGIA_BUCLE_VOLCADO_S`, `VIGIA_GC_UMBRAL_S`,
`GC_CONGELAR_TRAS_ARRANQUE`. Solo biblioteca estándar: corre en cada worker.
"""
from __future__ import annotations

import asyncio
import faulthandler
import gc
import logging
import os
import sys
import threading
import time
import traceback
from typing import Optional

log = logging.getLogger(__name__)


def congelar_montón() -> dict:
    """Recoge la basura del arranque y congela lo que queda (`gc.freeze`). Devuelve lo medido."""
    t = time.perf_counter()
    gc.collect()
    gc.freeze()
    return {"congelados": gc.get_freeze_count(), "segundos": round(time.perf_counter() - t, 3)}


class VigiaDelBucle:
    """Un vigía por bucle de eventos (uno por worker). `arrancar()` dentro del bucle; `parar()` al cerrar."""

    def __init__(self, *, umbral_s: float, intervalo_s: float, volcado_s: float, gc_umbral_s: float):
        self.umbral_s = umbral_s
        self.intervalo_s = intervalo_s
        self.volcado_s = volcado_s
        self.gc_umbral_s = gc_umbral_s
        self.peor_retraso_s = 0.0
        self._ultimo_latido = time.monotonic()
        self._hilo_del_bucle: Optional[int] = None
        self._tarea: Optional[asyncio.Task] = None
        self._hilo: Optional[threading.Thread] = None
        self._parar = threading.Event()
        self._inicio_gc: Optional[float] = None
        self._volcado_armado = False

    @classmethod
    def desde_ajustes(cls) -> "VigiaDelBucle":
        from app.core.config import settings
        return cls(umbral_s=settings.VIGIA_BUCLE_UMBRAL_S, intervalo_s=settings.VIGIA_BUCLE_INTERVALO_S,
                   volcado_s=settings.VIGIA_BUCLE_VOLCADO_S, gc_umbral_s=settings.VIGIA_GC_UMBRAL_S)

    # ── ciclo de vida ────────────────────────────────────────────────────────────────────────────
    def arrancar(self) -> None:
        self._hilo_del_bucle = threading.get_ident()
        self._ultimo_latido = time.monotonic()
        self._parar.clear()
        self._tarea = asyncio.get_running_loop().create_task(self._latido(), name="vigia-del-bucle")
        self._hilo = threading.Thread(target=self._vigilar, name="vigia-del-bucle", daemon=True)
        self._hilo.start()
        if self.gc_umbral_s > 0:
            self._enganchar_gc()
        log.info("vigía del bucle activo (pid %s): aviso > %.2f s, volcado de pilas > %.2f s, GC > %.2f s",
                 os.getpid(), self.umbral_s, self.volcado_s, self.gc_umbral_s)

    def parar(self) -> None:
        self._parar.set()
        if self._tarea is not None:
            self._tarea.cancel()
            self._tarea = None
        if self._volcado_armado:
            faulthandler.cancel_dump_traceback_later()
            self._volcado_armado = False
        self._soltar_gc()

    # ── 1 y 3: latido en el bucle ────────────────────────────────────────────────────────────────
    async def _latido(self) -> None:
        bucle = asyncio.get_running_loop()
        while True:
            self._armar_volcado()
            antes = bucle.time()
            await asyncio.sleep(self.intervalo_s)
            retraso = bucle.time() - antes - self.intervalo_s
            self._ultimo_latido = time.monotonic()
            if retraso > self.peor_retraso_s:
                self.peor_retraso_s = retraso
            if retraso > self.umbral_s:
                log.warning("bucle de eventos recuperado tras %.2f s parado (pid %s, umbral %.2f s)",
                            retraso, os.getpid(), self.umbral_s)

    def _armar_volcado(self) -> None:
        if self.volcado_s <= 0:
            return
        try:
            # Re-armar cancela el anterior: solo salta si el bucle no vuelve en `volcado_s`.
            faulthandler.dump_traceback_later(self.volcado_s, repeat=False, file=sys.stderr, exit=False)
            self._volcado_armado = True
        except Exception:  # noqa: BLE001 - sin stderr real (p. ej. capturado): el resto del vigía sigue
            log.debug("vigía del bucle: no se pudo armar el volcado de faulthandler", exc_info=True)
            self.volcado_s = 0

    # ── 2: hilo que toma la pila del bucle mientras sigue bloqueado ──────────────────────────────
    def _vigilar(self) -> None:
        avisado_para = None
        despierto = time.monotonic()
        while not self._parar.wait(self.intervalo_s):
            ahora = time.monotonic()
            hambriento = ahora - despierto > self.intervalo_s + self.umbral_s
            despierto = ahora
            ultimo = self._ultimo_latido
            parado = ahora - ultimo
            if parado <= self.umbral_s + self.intervalo_s or avisado_para == ultimo:
                continue
            avisado_para = ultimo
            if hambriento:
                # Este hilo tampoco pudo correr: alguien retuvo el GIL. La pila de ahora ya no es la del
                # bloqueo; la dejó el volcado de faulthandler y la duración, «recuperado tras».
                continue
            marco = sys._current_frames().get(self._hilo_del_bucle)
            pila = "".join(traceback.format_stack(marco)) if marco is not None else "(sin pila)"
            if self._ultimo_latido != ultimo:
                # El bucle volvió mientras se tomaba la pila (tras retener el GIL este hilo no pudo
                # correr): esa pila ya no es la del bloqueo; lo cuentan el volcado y «recuperado».
                continue
            log.warning("bucle de eventos bloqueado %.2f s (pid %s, umbral %.2f s); lo bloquea:\n%s",
                        parado, os.getpid(), self.umbral_s, pila)

    # ── 4: pausas del recolector ─────────────────────────────────────────────────────────────────
    def _enganchar_gc(self) -> None:
        if self._medir_gc not in gc.callbacks:
            gc.callbacks.append(self._medir_gc)

    def _soltar_gc(self) -> None:
        if self._medir_gc in gc.callbacks:
            gc.callbacks.remove(self._medir_gc)

    def _medir_gc(self, fase: str, info: dict) -> None:
        if fase == "start":
            self._inicio_gc = time.perf_counter()
            return
        if self._inicio_gc is None:
            return
        pausa = time.perf_counter() - self._inicio_gc
        self._inicio_gc = None
        if pausa > self.gc_umbral_s:
            log.warning("pausa del recolector (GC) de %.2f s, generación %s, %s objetos recogidos (pid %s)",
                        pausa, info.get("generation"), info.get("collected"), os.getpid())
