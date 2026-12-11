"""Auditoria A11y automatizada (baseline WCAG) en rutas clave.

No pretende sustituir una auditoria manual completa, pero detecta debt comun:
- landmarks principales presentes
- controles interactivos con nombre accesible
- imagenes con alt
- campos de formulario etiquetados
- navegacion de foco por teclado (Tab)
"""

from __future__ import annotations

from conftest import BASE_URL


_JS_SIN_NOMBRE = """() => {
  const visible = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  const nombre = e => {
    const etiquetado = (e.getAttribute('aria-labelledby') || '').split(/\\s+/).filter(Boolean)
      .map(id => (document.getElementById(id) || {}).textContent || '').join(' ');
    const alt = [...e.querySelectorAll('img[alt], svg title')].map(x => x.getAttribute('alt') || x.textContent).join(' ');
    return [e.getAttribute('aria-label'), etiquetado, e.innerText, e.getAttribute('title'), alt]
      .some(t => (t || '').trim());
  };
  return [...document.querySelectorAll('button, a[href], [role=button], [role=tab], [role=link]')]
    .filter(e => visible(e) && !e.closest('[aria-hidden=true]') && !nombre(e))
    .map(e => e.outerHTML.slice(0, 120));
}"""

A11Y_ROUTES = [
    "/tasks",
    "/projects",
    "/reports",
    "/org-chart",
    # 09-12-2026 (PENDIENTE 48): módulos nuevos.
    "/auditorias",
    "/certificaciones",
    "/documents",
    "/preguntar",
    "/pir",
    "/settings/almacenamiento",
]


def _collect_critical_a11y_issues(page) -> list[str]:
    issues: list[str] = []

    # 1) Landmark principal
    if page.locator("main, [role='main']").count() == 0:
        issues.append("missing-main-landmark")

    # 2) Controles interactivos con nombre accesible. 09-12-2026 (PENDIENTE 48): la regla anterior
    #    (`:not(:has-text('*'))`) buscaba un asterisco literal y contaba cualquier botón con texto visible; ahora se
    #    calcula el nombre como lo hace el árbol de accesibilidad (aria-label/-labelledby, texto, title, alt).
    sin_nombre = page.evaluate(_JS_SIN_NOMBRE)
    if sin_nombre:
        issues.append(f"unlabeled-interactive:{len(sin_nombre)} {sin_nombre[:5]}")

    # 3) Images should provide alt attribute
    missing_alt = page.locator("img:not([alt])").count()
    if missing_alt > 0:
        issues.append(f"images-without-alt:{missing_alt}")

    # 4) Form controls require label/aria-label association
    unlabeled_fields = page.locator(
        "input:not([type='hidden']):not([aria-label]):not([aria-labelledby]):not([id]), "
        "select:not([aria-label]):not([aria-labelledby]):not([id]), "
        "textarea:not([aria-label]):not([aria-labelledby]):not([id])"
    ).count()
    if unlabeled_fields > 0:
        issues.append(f"unlabeled-form-controls:{unlabeled_fields}")

    return issues


def _keyboard_focus_changes_with_tab(page) -> bool:
    body = page.locator("body")
    body.click(position={"x": 10, "y": 10})

    active_before = page.evaluate("() => document.activeElement?.tagName || null")
    page.keyboard.press("Tab")
    page.wait_for_timeout(100)
    active_after = page.evaluate("() => document.activeElement?.tagName || null")

    return active_after is not None and active_after != active_before


def test_accessibility_wcag_baseline(page):
    failures: list[str] = []

    for route in A11Y_ROUTES:
        page.goto(f"{BASE_URL}{route}")
        page.wait_for_load_state("domcontentloaded")
        # 10-12-2026 (PENDIENTE 62): se espera a que la pantalla pinte su <main> (hasta 10 s) y no 1,2 s fijos: con
        # la máquina cargada `/tasks` tardaba 1,34 s y salía «missing-main-landmark» sin faltarle. Este test mide
        # accesibilidad; el tiempo de pintado se mide aparte (PENDIENTE 72).
        try:
            page.locator("main, [role='main']").first.wait_for(state="attached", timeout=10000)
        except Exception:  # noqa: BLE001 - si no llega, lo cuenta `_collect_critical_a11y_issues`
            pass
        page.wait_for_timeout(300)

        issues = _collect_critical_a11y_issues(page)
        if issues:
            failures.append(f"{route}: {' | '.join(issues)}")

        if not _keyboard_focus_changes_with_tab(page):
            failures.append(f"{route}: keyboard-focus-tab-no-change")

    assert not failures, "\n" + "\n".join(failures)
