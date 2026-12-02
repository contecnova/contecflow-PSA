"""Revisión de calidad de TODAS las traducciones con Gemini (02-12-2026).

Revisa los textos del operador (es → en, zh), del portal (es → en, fr, de, pt, it, pl, zh) y del servidor
(`app/services/textos_de_salida*.py`). El castellano manda: solo propone cambios cuando una traducción está mal,
sin traducir o suena poco natural. No escribe en ningún fichero: deja propuestas que se aplican aparte
(`frontend/scripts/i18n_corregir.mjs` y `scripts/i18n_corregir_servidor.py`) tras validarlas.

    node frontend/scripts/i18n_exportar.mjs <dir>/export.json
    python scripts/i18n_revisar_con_ia.py <dir> [--hilos 4] [--lote 60] [--solo operador|portal|servidor]

Salida en <dir>: `revision.jsonl` (un lote por línea; si se corta, se retoma sin repetir lotes),
`aplicar.json` (propuestas que pasan la validación automática) y `dudosas.json` (las que no: revisión humana).
Clave: GEMINI_API_KEY o AI_API_KEY del .env (proveedor GEMINI). Detrás de un proxy TLS, SSL_CERT_FILE con su CA.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
MODELO = os.environ.get("I18N_MODELO", "gemini-2.5-flash")
NOMBRES = {"en": "English (US)", "zh": "Simplified Chinese", "fr": "French", "de": "German", "pt": "Portuguese (Portugal)",
           "it": "Italian", "pl": "Polish"}
INSTRUCCIONES = """You are a senior software localization reviewer for Contecflow, a B2B Professional Services
Automation (PSA) / ITSM / project management web application used by consultancies. The SOURCE language is Spanish
(es) and it is always correct. For each entry you get the Spanish text and its current translations.

Return ONLY a JSON array with one object per entry that NEEDS a change: {"k": "<key>", "<lang>": "<corrected
text>", ..., "motivo": "<very short reason in Spanish>"}. Include only the languages that must change. If every
translation of an entry is correct, do not include it. An empty array [] is a valid answer.

Change a translation ONLY if it is: wrong or inaccurate; untranslated (still Spanish or another language); not
natural for a business UI; inconsistent with the glossary; or breaks formatting. Do NOT rephrase correct text for
style. Keep the meaning of the Spanish exactly.

STRICT RULES (a violation makes the whole answer useless):
- Preserve EXACTLY every placeholder and markup: {name}, {{name}}, {count, plural, ...}, %s, %d, <0>...</0>, HTML tags,
  markdown (**, `), line breaks (\\n), leading/trailing spaces and the ending punctuation style ("…", ":", "?").
- Never translate placeholder names, URLs, emails, file extensions, code identifiers, units like "h", "%".
- Keep brand and product names unchanged: Contecflow, Nexus, NexusAssist, Grafana, Prometheus, GitHub, GitLab,
  Jira, Slack, Teams, Microsoft 365, Google, OpenCode, Claude, Gemini, OpenAI, PostgreSQL, Docker, S3, MCP, ALM.
- Keep standard acronyms: SLA, CAB, CMDB, ITSM, OKR, KPI, RGPD→GDPR (en)/GDPR (others), NPS, CSAT, PIR, BPM, BI,
  ERP, CRM, SSO, MFA, API, CSV, PDF, IA→AI (en/fr IA/de KI/zh AI).
- Glossary: ticket=ticket (zh 工单); incidencia=incident (zh 事件); petición/solicitud de servicio=service request
  (zh 服务请求); cambio=change (zh 变更); problema=problem (zh 问题); proyecto=project (zh 项目); tarea=task (zh
  任务); imputación/imputar horas=time entry/log time (zh 工时记录/记录工时); empresa=organization in admin contexts,
  company otherwise (zh 企业); cliente=client (zh 客户); portal de clientes=client portal (zh 客户门户);
  auditoría=audit (zh 审计); hallazgo=finding (zh 发现项); panel=dashboard (zh 仪表板); ajustes/configuración=settings
  (zh 设置); flujo=workflow (zh 流程).
- English: US spelling, sentence case for UI labels and buttons (e.g. "Save changes"), concise.
- Chinese: Simplified Chinese only, full-width punctuation (，。：？！（）), no space between Chinese characters.
- Same register as the Spanish (informal "tú" in Spanish → neutral imperative in other languages).
"""

_lock = threading.Lock()


def _clave_api() -> str:
    for k in ("GEMINI_API_KEY",):
        if os.environ.get(k):
            return os.environ[k]
    env = RAIZ / ".env"
    valores = {}
    if env.exists():
        for linea in env.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.lstrip().startswith("#"):
                a, b = linea.split("=", 1)
                valores[a.strip()] = b.strip()
    if valores.get("GEMINI_API_KEY"):
        return valores["GEMINI_API_KEY"]
    if valores.get("AI_PROVIDER", "").upper() == "GEMINI" and valores.get("AI_API_KEY"):
        return valores["AI_API_KEY"]
    sys.exit("Falta la clave de Gemini (GEMINI_API_KEY, o AI_API_KEY con AI_PROVIDER=GEMINI en el .env)")


def _entradas(dir_: Path, solo: str | None) -> dict[str, list[dict]]:
    datos = json.loads((dir_ / "export.json").read_text(encoding="utf-8"))
    grupos: dict[str, list[dict]] = {}
    if solo in (None, "operador"):
        grupos["operador"] = [{"k": k, **v} for k, v in datos["operador"].items()]
    if solo in (None, "portal"):
        grupos["portal"] = [{"k": k, **v} for k, v in datos["portal"].items()]
    if solo in (None, "servidor"):
        sys.path.insert(0, str(RAIZ))
        from app.services.textos_de_salida import TEXTOS
        grupos["servidor"] = [{"k": k, **v} for k, v in TEXTOS.items() if v.get("es")]
    return grupos


def _llamar(clave: str, cliente: httpx.Client, grupo: str, lote: list[dict]) -> list[dict]:
    idiomas = [i for i in lote[0] if i not in ("k", "es")]
    cuerpo = INSTRUCCIONES + f"\nGroup: {grupo}. Target languages: " + ", ".join(f"{i}={NOMBRES.get(i, i)}" for i in idiomas)
    cuerpo += "\n\nENTRIES (JSON):\n" + json.dumps(lote, ensure_ascii=False)
    pedido = {"contents": [{"role": "user", "parts": [{"text": cuerpo}]}],
              "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:generateContent"
    espera = 5
    for intento in range(8):
        try:
            r = cliente.post(url, json=pedido, headers={"x-goog-api-key": clave}, timeout=180)
            if r.status_code == 200:
                partes = r.json()["candidates"][0]["content"]["parts"]
                texto = "".join(p.get("text", "") for p in partes)
                res = json.loads(texto)
                if isinstance(res, list):
                    return res
            elif r.status_code not in (429, 500, 502, 503, 504):
                raise RuntimeError(f"Gemini {r.status_code}: {r.text[:300]}")
        except (httpx.HTTPError, ValueError, KeyError, IndexError):
            pass
        time.sleep(espera)
        espera = min(espera * 2, 120)
    raise RuntimeError(f"lote de {grupo} sin respuesta válida tras 8 intentos")


_VAR = re.compile(r"\{\{?[^{}]+\}?\}|%[sd]|</?\d+>|</?[a-zA-Z][^>]*>|\*\*|`")
_CJK = re.compile(r"[一-鿿]")


def _valida(es: str, actual: str | None, nuevo: str, idioma: str) -> str | None:
    """None si la propuesta es aceptable; si no, el motivo para revisarla a mano."""
    if not isinstance(nuevo, str) or not nuevo.strip():
        return "vacía"
    if nuevo == actual:
        return "igual que la actual"
    if sorted(_VAR.findall(es)) != sorted(_VAR.findall(nuevo)):
        return "variables o marcas distintas del castellano"
    if idioma == "zh" and re.search(r"[A-Za-zÁÉÍÓÚáéíóúñ]{3,}", es) and not _CJK.search(nuevo):
        return "chino sin caracteres chinos"
    if es.strip() and not (0.25 <= len(nuevo) / max(1, len(es)) <= (4 if idioma == "zh" else 3)):
        return "longitud fuera de rango"
    if es.endswith(("…", ":", "?")) and not nuevo.rstrip().endswith(("…", ":", "?", "：", "？", "...")):
        return "puntuación final distinta"
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--hilos", type=int, default=4)
    ap.add_argument("--lote", type=int, default=60)
    ap.add_argument("--solo", choices=["operador", "portal", "servidor"])
    a = ap.parse_args()
    dir_ = Path(a.dir)
    clave = _clave_api()
    hechos: set[str] = set()
    diario = dir_ / "revision.jsonl"
    if diario.exists():
        for linea in diario.read_text(encoding="utf-8").splitlines():
            try:
                hechos.add(json.loads(linea)["lote"])
            except (ValueError, KeyError):
                continue
    grupos = _entradas(dir_, a.solo)
    trabajos = []
    for grupo, entradas in grupos.items():
        for i in range(0, len(entradas), a.lote):
            id_ = f"{grupo}:{i}"
            if id_ not in hechos:
                trabajos.append((id_, grupo, entradas[i:i + a.lote]))
    total = sum(1 for g in grupos.values() for _ in range(0, len(g), a.lote))
    print(f"lotes: {total} ({len(hechos)} ya hechos, {len(trabajos)} pendientes) · modelo {MODELO}", flush=True)
    fallos = 0
    with httpx.Client() as cliente, cf.ThreadPoolExecutor(a.hilos) as ex:
        futuros = {ex.submit(_llamar, clave, cliente, g, lote): (id_, g, lote) for id_, g, lote in trabajos}
        for n, f in enumerate(cf.as_completed(futuros), 1):
            id_, g, lote = futuros[f]
            try:
                res = f.result()
            except Exception as e:  # noqa: BLE001 — se apunta y el lote queda pendiente para la próxima vez
                fallos += 1
                print(f"  ✗ {id_}: {e}", flush=True)
                continue
            with _lock, diario.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"lote": id_, "grupo": g, "propuestas": res}, ensure_ascii=False) + "\n")
            if n % 25 == 0:
                print(f"  {n}/{len(trabajos)} lotes", flush=True)
    # Validación de todo lo recogido (también de ejecuciones anteriores).
    fuente = {g: {e["k"]: e for e in ents} for g, ents in grupos.items()}
    aplicar: dict = {}
    dudosas: list = []
    for linea in diario.read_text(encoding="utf-8").splitlines():
        reg = json.loads(linea)
        g = reg["grupo"]
        for p in reg.get("propuestas") or []:
            e = fuente.get(g, {}).get(p.get("k"))
            if not e:
                continue
            for idioma, nuevo in p.items():
                if idioma in ("k", "motivo", "es") or idioma not in e:
                    continue
                motivo = _valida(e["es"], e.get(idioma), nuevo, idioma)
                if motivo is None:
                    aplicar.setdefault(g, {}).setdefault(idioma, {})[e["k"]] = nuevo
                elif motivo != "igual que la actual":
                    dudosas.append({"grupo": g, "k": e["k"], "idioma": idioma, "es": e["es"], "actual": e.get(idioma),
                                    "propuesta": nuevo, "motivo_ia": p.get("motivo"), "rechazo": motivo})
    (dir_ / "aplicar.json").write_text(json.dumps(aplicar, ensure_ascii=False, indent=1), encoding="utf-8")
    (dir_ / "dudosas.json").write_text(json.dumps(dudosas, ensure_ascii=False, indent=1), encoding="utf-8")
    n_ap = sum(len(v) for g in aplicar.values() for v in g.values())
    print(f"propuestas válidas: {n_ap} · dudosas: {len(dudosas)} · lotes fallidos: {fallos}")
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
