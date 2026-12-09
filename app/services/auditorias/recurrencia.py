"""Auditorías F3: recurrencia RRULE de planes y niveles LPA (docs/AUDITORIAS.md §12.2).

No había en el repositorio un intérprete de RRULE (las tareas recurrentes usan una tabla propia de
frecuencias `daily/weekly/monthly/custom`, sin RRULE); `aud_planes.rrule` y `aud_niveles_lpa.frecuencia` ya
guardaban RRULE desde la 225 (semilla `FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR`). Se usa `dateutil.rrule`, que ya es
dependencia (`python-dateutil` en requirements.txt): ninguna librería nueva y ningún intérprete propio.

Solo se admite un subconjunto (lo que la pantalla sabe editar y lo que necesita una planificación anual):
`FREQ` (DAILY, WEEKLY, MONTHLY, YEARLY), `INTERVAL`, `BYDAY`, `BYMONTHDAY`, `BYMONTH`, `BYSETPOS`, `COUNT` y
`UNTIL`. Lo demás (BYHOUR, BYSECOND…) se rechaza con 422 `aud_rrule_no_valida`: una auditoría se planifica por
días. El calendario usa fechas (sin hora) en la zona de la empresa (`timeutil.today`).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Optional

from app.core.codigos_de_error import error

CLAVES = ("FREQ", "INTERVAL", "BYDAY", "BYMONTHDAY", "BYMONTH", "BYSETPOS", "COUNT", "UNTIL")
FRECUENCIAS = ("DAILY", "WEEKLY", "MONTHLY", "YEARLY")
DIAS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
#: Tope de ocurrencias que se expanden de una vez (evita bucles con reglas diarias de años).
MAXIMO = 1000


def _mala(regla: str, motivo: str):
    return error(422, "aud_rrule_no_valida", regla=(regla or "")[:120], motivo=motivo)


def _partes(regla: Optional[str], texto: str) -> dict[str, str]:
    """`CLAVE=valor` separados por `;`, solo claves admitidas y sin repetir."""
    partes: dict[str, str] = {}
    for trozo in [t for t in texto.split(";") if t]:
        if "=" not in trozo:
            raise _mala(regla, "forma")
        k, v = trozo.split("=", 1)
        if k not in CLAVES:
            raise _mala(regla, k)
        if k in partes:
            raise _mala(regla, f"{k} repetida")
        partes[k] = v
    return partes


def _validar_valores(regla: Optional[str], partes: dict[str, str]) -> None:
    """INTERVAL y COUNT (1..1000); BYDAY (días con ordinal opcional); BYMONTHDAY, BYMONTH y BYSETPOS (rango, ≠ 0)."""
    for k in ("INTERVAL", "COUNT"):
        if k in partes and (not partes[k].isdigit() or not 1 <= int(partes[k]) <= 1000):
            raise _mala(regla, k)
    if "BYDAY" in partes:
        for d in partes["BYDAY"].split(","):
            base = d.lstrip("+-0123456789")
            if base not in DIAS:
                raise _mala(regla, "BYDAY")
    for k, (lo, hi) in (("BYMONTHDAY", (-31, 31)), ("BYMONTH", (1, 12)), ("BYSETPOS", (-366, 366))):
        if k in partes:
            _validar_lista(regla, k, partes[k], lo, hi)


def _validar_lista(regla: Optional[str], k: str, valor: str, lo: int, hi: int) -> None:
    for v in valor.split(","):
        try:
            n = int(v)
        except ValueError as exc:
            raise _mala(regla, k) from exc
        if n == 0 or not lo <= n <= hi:
            raise _mala(regla, k)


def normalizar(regla: Optional[str]) -> Optional[str]:
    """La regla limpia (mayúsculas, sin `RRULE:`, partes en orden) o None si viene vacía; 422 si no vale."""
    if regla is None or not str(regla).strip():
        return None
    texto = str(regla).strip().upper()
    if texto.startswith("RRULE:"):
        texto = texto[6:]
    partes = _partes(regla, texto)
    if partes.get("FREQ") not in FRECUENCIAS:
        raise _mala(regla, "FREQ")
    if "COUNT" in partes and "UNTIL" in partes:
        raise _mala(regla, "COUNT+UNTIL")
    _validar_valores(regla, partes)
    if "UNTIL" in partes:
        try:
            datetime.strptime(partes["UNTIL"][:8], "%Y%m%d")
        except ValueError as exc:
            raise _mala(regla, "UNTIL") from exc
        partes["UNTIL"] = partes["UNTIL"][:8]          # fecha sin hora ni zona (el calendario es por días)
    normal = ";".join(f"{k}={partes[k]}" for k in CLAVES if k in partes)
    ocurrencias(normal, date(2000, 1, 1), date(2000, 1, 2))   # que dateutil la entienda
    return normal


def ocurrencias(regla: str, inicio: date, hasta: date, *, desde: Optional[date] = None,
                maximo: int = MAXIMO) -> list[date]:
    """Las fechas de la regla con origen `inicio` (DTSTART) entre `desde` (o `inicio`) y `hasta`, incluidas."""
    from dateutil.rrule import rrulestr
    if not regla:
        return []
    try:
        r = rrulestr(regla, dtstart=datetime.combine(inicio, datetime.min.time()))
    except (ValueError, TypeError) as exc:
        raise _mala(regla, "dateutil") from exc
    desde = max(desde or inicio, inicio)
    if hasta < desde:
        return []
    fechas: list[date] = []
    for d in r.xafter(datetime.combine(desde, datetime.min.time()) - timedelta(seconds=1), inc=False):
        f = d.date()
        if f > hasta:
            break
        fechas.append(f)
        if len(fechas) >= maximo:
            break
    return fechas


def describir(regla: Optional[str]) -> dict:
    """Partes de la regla para la pantalla (la interfaz las traduce)."""
    regla = normalizar(regla) if regla else None
    if not regla:
        return {}
    return dict(p.split("=", 1) for p in regla.split(";"))
