# Pruebas de extremo a extremo (`tests_e2e/`)

Playwright (Python, `pytest-playwright`) contra la aplicación levantada **como la levanta el usuario**:
`./setup.sh demo` (todo en Docker con datos demo). Última puesta al día: 09-12-2026 (PENDIENTE 48).

## Cómo se pasan

```bash
./setup.sh demo                                   # API, web, base, S3, Redis… en Docker, con datos demo
pip install pytest pytest-playwright playwright   # en un entorno aparte vale
playwright install chromium

export BASE_URL=http://localhost:8080             # la web del setup (WEB_PORT del .env)
export ADMIN_USER=admin
export ADMIN_PASS="$(grep '^SUPERADMIN_PASSWORD=' .env | cut -d= -f2-)"   # admin es el superadmin
export E2E_ORG=contecflow-demo                    # empresa que elige el superadmin (con motivo, queda en su auditoría)
python -m pytest -c tests_e2e/pytest.ini --rootdir tests_e2e tests_e2e
```

- `ADMIN_PASS` es `SUPERADMIN_PASSWORD`, no `DEFAULT_USER_PASSWORD` (esa es la del resto de usuarios demo). Si
  falta `ADMIN_PASS`, el conftest usa `SUPERADMIN_PASSWORD` del entorno; sin ninguna, la suite se salta.
- Hace falta **Node** (el mismo que construye el frontend): los textos se leen de los diccionarios del frontend.
- Los tests crean datos con un sufijo aleatorio (proyectos, flujos de aprobación, un documento, un usuario del portal) y
  borran lo que la pantalla deja borrar. Contra la demo, no contra producción.
- La API limita los intentos de login (429 con `Retry-After`): si se repite la suite seguida, el login de los tests
  espera lo que pide el servidor (hasta 65 s) y reintenta una vez (`conftest.enviar_login`).
- Van **sin service worker** (`service_workers="block"`; `E2E_SERVICE_WORKERS=allow` lo activa): el SW no debe
  ocultar respuestas al vigilante. Con él, tras recorrer las ~120 pantallas, la navegación siguiente se quedaba 30 s
  sin respuesta: `/chat` registraba `/collab-sw.js` con el mismo ámbito que `/sw.js` y la navegación esperaba a
  activar la versión nueva. Arreglado en el PENDIENTE 55 [A5] (un único SW;
  [docs/auditoria/55_SERVICE_WORKER.md](../docs/auditoria/55_SERVICE_WORKER.md)). `test_e2e_service_worker.py`
  repite ese escenario **con el SW activo** en su propio contexto (tope por navegación: `E2E_SW_LIMITE_S`, 15 s).
- Cambian y **restauran** preferencias del admin (idioma y tema): si un test se corta a medias, el admin puede quedarse
  en inglés o con tema claro; se arregla en el panel de perfil.

## Qué ofrece el `conftest.py`

| Pieza | Para qué |
|---|---|
| `page` / `logged_in_context` | Página con sesión de admin (una sola entrada por sesión) y empresa elegida |
| `anon_page` | Página sin sesión (login, portal) |
| `vigilante` (`Vigilante`) | Recoge en cada pantalla errores de consola, excepciones y respuestas **4xx/5xx** de la propia aplicación; `vigilante.comprobar()` falla con la lista. No cuentan extensiones, `favicon` ni «ResizeObserver loop» |
| `abrir(page, ruta, vigilante)` | Navega, espera a que pinte y etiqueta la pantalla en el vigilante |
| `api(page, método, ruta, cuerpo)` | Llama a `/api/v1` con la sesión del navegador (cookies + CSRF de doble envío). El login ya no devuelve `access_token`: nada de `Bearer` |
| `texto(clave, idioma)` / `texto_portal(clave, idioma)` | Textos de la interfaz (es/en/zh) y del portal (8 idiomas) desde los diccionarios: ningún texto copiado en los tests |
| `abrir_perfil`, `cambiar_idioma`, `cambiar_tema` | Panel de perfil: idioma (se guarda en el servidor) y tema (`html[data-theme]`) |

## Ficheros

| Fichero | Cubre |
|---|---|
| `test_e2e_all_pages_regression.py` | Todas las rutas estáticas de `frontend/src/App.tsx` con el vigilante |
| `test_e2e_sidebar_menu_smoke.py` | Los enlaces que el menú lateral pinta para el admin |
| `test_e2e_accessibility_wcag.py` | Landmark, nombre accesible de controles, `alt`, etiquetas y foco con Tab en 10 pantallas |
| `test_e2e_auth.py` | Login bueno y malo, rutas protegidas, menú, cierre de sesión (en un contexto propio) |
| `test_e2e_user_profile.py` | Panel de perfil: pestañas, temas, idiomas, seguridad |
| `test_e2e_dashboard.py` | Los seis cuadros de mando y `/bi` → Panel ejecutivo |
| `test_e2e_dashboard_reporting_smoke.py` | Tareas e Informes: ocho plantillas del catálogo ejecutadas |
| `test_e2e_projects.py` | Lista, alta (y borrado) de proyecto |
| `test_e2e_approvals.py` | Bandeja de aprobaciones y CRUD de un flujo en Configuración |
| `test_e2e_okrs.py` | OKR: pantalla y alta de objetivo |
| `test_e2e_service_desk.py` | Service Desk: bandeja y alta de ticket (lo busca en «Todos») |
| `test_e2e_public_protected_regression.py` | Rutas públicas y protegidas sin sesión |
| `test_e2e_portal_bi_smoke.py` | Portal de clientes con dos proyectos (elegir y cambiar) |
| `test_e2e_modulos_nuevos.py` | Auditorías y formularios, Certificaciones, Gestor documental (sube un fichero), Preguntar a los datos, Actualizaciones (aviso sin 500), Almacenamiento por empresa, IA que propone en PIR (activar y restaurar), Del ticket al PR; recorrido en en/zh/es y con tema claro y oscuro |

## Resultado de la ronda del 09-12-2026 (PENDIENTE 48)

Ver la fila 48 de [`docs/auditoria/PENDIENTE.md`](../docs/auditoria/PENDIENTE.md) y el `CHANGELOG.md` («Pruebas de
extremo a extremo al día»): pasadas, fallos encontrados en la aplicación y en el setup, y lo que se arregló.

## Resultado del 11-12-2026 (PENDIENTE 62, parte 3)

Linux, Docker local, pila Docker del setup (web construida en :8080) y Keycloak con claims tipo Entra
(`scripts/e2e_sso_entra/levantar.sh`; cómo llega la API en contenedor al emulador: [docs/integraciones/SSO_ENTRA_ID.md](../docs/integraciones/SSO_ENTRA_ID.md)):
**63 pasan, 0 fallan, 0 saltados** (674 s; el 11-12 en Windows sin emulador: 58 y 5 saltados, los de SSO).

- `test_e2e_service_worker.py` necesita la **web construida** (`./setup.sh demo`): `main.tsx` solo registra el SW en
  producción. Contra `./setup.sh dev` falla en ~30 s diciendo la causa (antes se colgaba sin límite).
- `test_e2e_sso_entra_id.py` usa el navegador de la sesión (`browser`); `E2E_CHROMIUM` lo aplica el conftest a todos.
- Pasos lentos medidos: todas las pantallas 175 s, menú lateral 169 s, service worker 41 s.

## En un entorno sin acceso a Docker Hub

Si Docker Hub responde `429 Too Many Requests`, el setup lo dice (DESPLIEGUE §G): `docker login` o un espejo en el
daemon (`registry-mirrors`). Con `CON_MEDIOS=0`, `CON_OFIMATICA=0` y `CON_OCR=0` en el `.env` la imagen no necesita
los repositorios de Debian (sin ffmpeg, LibreOffice ni tesseract: esas funciones avisan de que no están).
