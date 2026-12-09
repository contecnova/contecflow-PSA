# Pruebas de intrusión automáticas (ZAP y nuclei en Docker)

PENDIENTE 54 (09-12-2026). Carencia «pruebas de intrusión» del programa «contecflow como proveedor» (controles
`pruebas-intrusion` y `pruebas-seguridad`; ISO 27001 A.8.29, IEC 62443-4-1 SVV-3, TISAX 5.2.6). **Decisión del
usuario** ([DECISIONES.md §8](../DECISIONES.md)): en lugar de contratar a una empresa externa, pruebas
**automáticas** con OWASP ZAP y nuclei en Docker. La prueba manual por un tercero queda como mejora opcional.
Sin migración ni tablas: el informe es un fichero con huella y sus hallazgos se tratan como CAPA.

## 1. Uso

```
./setup.sh pruebas-intrusion <url> [--openapi <fichero>] [--sin-zap] [--sin-nuclei]
setup.bat pruebas-intrusion <url>
python scripts/pruebas_intrusion.py <url> ...
```

Contra la propia instalación, la de preproducción o la de producción en una ventana acordada (el escaneo activo
de ZAP envía miles de peticiones con cargas de ataque: **nunca contra un sistema ajeno ni sin permiso**).

| Paso | Herramienta | Qué busca |
|---|---|---|
| 1 | nuclei con las plantillas del producto (`scripts/intrusion/nuclei/`, 8) | cabeceras de seguridad, `/docs`/`openapi.json`/`/metrics` abiertos en producción, `.env`/`.git`/copias/subidas servidas, CORS que refleja un origen ajeno con credenciales, JWT con `alg: none` o firma falsa, credenciales de ejemplo o demo, errores con traza/SQL/rutas, cookies sin `HttpOnly`/`Secure`/`SameSite` |
| 1b | nuclei con las plantillas oficiales (opcional) | `INTRUSION_PLANTILLAS_NUCLEI` = carpeta local de nuclei-templates |
| 2 | ZAP baseline | escaneo pasivo de la URL |
| 3 | ZAP API scan | escaneo **activo** de todas las operaciones del OpenAPI. En producción la API no publica su OpenAPI: el script lo genera desde el código (`app.openapi()`) con el servidor apuntando a la URL; tope `INTRUSION_MINUTOS_ZAP` |

Ajustes (`.env`, comentados con su valor de partida en `.env.example`): `INTRUSION_IMAGEN_ZAP`,
`INTRUSION_IMAGEN_NUCLEI` (versiones fijas), `INTRUSION_MINUTOS_ZAP` (15), `INTRUSION_FALLA_DESDE` (`high`),
`INTRUSION_DIR` (`informes/intrusion`, fuera de git), `INTRUSION_PLANTILLAS_NUCLEI`.

## 2. Informe y CAPA

`<INTRUSION_DIR>/intrusion-<fecha>/`: salidas de cada herramienta (`nuclei.jsonl`, `zap-*.json/.html/.log`,
`openapi.json`), `resumen.json` y `resumen.md` (recuento por gravedad, tabla de hallazgos de baja en adelante y
SHA-256 del JSON). Sale con 1 si hay algún hallazgo de gravedad `INTRUSION_FALLA_DESDE` o mayor.

Cada hallazgo de media en adelante se abre como **CAPA** en Certificaciones › contecflow como proveedor (control
`pruebas-intrusion`), con el informe como evidencia; los de baja se revisan y se aceptan con motivo o se corrigen.
Frecuencia: antes de cada versión mayor y al menos una vez al año (proceso BPM `pentest_automatico`). El informe no
lleva datos personales: URLs y nombres de regla.

## 3. Medido (09-12-2026)

Objetivo: la API arrancada aquí en **modo producción** (`ENVIRONMENT=production`, SQLite, uvicorn), con la
configuración endurecida que exige el arranque. OpenAPI generado desde el código: 2 545 rutas, 3 205 operaciones.

| Herramienta | Resultado |
|---|---|
| nuclei, plantillas del producto (8) | **0 hallazgos** (superada) en ~2 s |
| nuclei, control positivo (servidor de pega con `.env` y sin cabeceras) | `ficheros-sensibles` alta + `cabeceras-de-seguridad` media ×8: las plantillas detectan |
| ZAP API scan (activo, tope 15 min) | ver §3.1 |

Comprobado a mano además: `/docs`, `/redoc`, `/openapi.json`, `/api/v1/openapi.json`, `/metrics`, `/.env`,
`/.git/config`, `/uploads/`, `/backups/` → 404; `/api/v1/auth/me` sin token → 401; CORS con origen ajeno → sin
`Access-Control-Allow-Origin`; JSON mal formado en el login → 422 con código `validacion`, sin traza.

Las plantillas oficiales de nuclei no se pudieron descargar en este entorno (GitHub bloqueado por la red); con
ellas se añade `INTRUSION_PLANTILLAS_NUCLEI`.

### 3.1 ZAP

ZAP 2.16.1 `zap-api-scan.py`, 3 349 URL importadas del OpenAPI, tope 15 min de escaneo activo (13:03–13:17),
sin autenticación: **0 críticas, 0 altas**, 3 medias, 2 bajas, 3 informativas; 105 reglas pasadas. Superada con el
umbral `high`.

| Gravedad | Regla | Hallazgo | Análisis | CAPA |
|---|---|---|---|---|
| media | 10055 | CSP sin directiva con fallback (`form-action`) | la CSP global de `app/main.py` no fija `form-action` | **Hecho 09-12**: `form-action 'self'` en la CSP de la API (`app/main.py`) y de nginx |
| media | 10055 | CSP con comodín (`connect-src ws: wss:`) | los WebSocket se permiten a cualquier host | **Hecho 09-12**: `connect-src 'self'` más el origen de `BACKEND_URL` (http(s) y ws(s)) si la API va aparte (`_connect_src()`); en nginx solo `'self'` |
| media | 10055 | CSP `style-src 'unsafe-inline'` | lo exige el frontend (estilos en línea de React) | **Aceptado con motivo 09-12**: React y el kit aplican estilos en línea (`style={...}`) que un nonce no cubre; los scripts siguen sin `unsafe-inline` |
| baja | 100000 | 503 en `/invoices/stripe/webhook` | Stripe sin configurar responde 503 a propósito | aceptar con motivo |
| baja | 100001 | Content-Type inesperado | `/status/*.js` y `/widget/ticket.js` son JavaScript a propósito; el callback OAuth responde HTML | aceptar con motivo |

Las tres medias son la misma CSP de todas las respuestas (ZAP las vio en el callback OAuth porque es la única página
HTML de la API). Cerradas el 09-12: las dos primeras corregidas y la tercera aceptada con motivo (tabla de arriba;
tests `test_la_csp_de_la_spa_solo_conecta_consigo_misma`, `test_connect_src_sale_de_backend_url` y
`test_la_csp_de_nginx_permite_lo_que_la_spa_usa`). El escaneo **autenticado** está en §3.2; sin token, 10 000 respuestas fueron 401/403/404 como se espera.

### 3.2 ZAP autenticado (PENDIENTE 55 [A2], 09-12-2026)

`INTRUSION_TOKEN=<token> ./setup.sh pruebas-intrusion <url>`: ZAP manda `Authorization: Bearer <token>` en cada
petición (`ZAP_AUTH_HEADER*`, pasado al contenedor por nombre: el token no sale en la orden ni en `ps`) y quita del
OpenAPI las rutas que cerrarían su propia sesión (`INTRUSION_EXCLUIR_AUTENTICADO`). Persona de pruebas:
administrador de una empresa de pruebas, contraseña aleatoria en memoria, token de su login (cookie `HttpOnly`).

Objetivo: la API en desarrollo sobre SQLite y sin Redis (`uvicorn`, 127.0.0.1:8000). ZAP 2.16.1, OpenAPI del código
(2 526 rutas tras quitar las de sesión), 15 min de escaneo activo.

- **Primera pasada (medido)**: a los 2 s el escaneo llamó a `POST /auth/sessions/revoke-all` y el resto fue 401
  (41 981 de 99 128): la revocación funciona al instante, pero el escaneo no llegó a nada. De ahí la exclusión.
- **Segunda pasada**: 80 711 peticiones, **2 815 respuestas 200** detrás de las guardas, 217 401, 152 403,
  29 488 422, 2 945 429 (límite de tasa). ZAP: **0 críticas, 0 altas**, 2 medias, 4 bajas, 5 informativas
  (superada con `high`).

| Gravedad | Regla | Hallazgo | Análisis | CAPA |
|---|---|---|---|---|
| media | 10055 | CSP `style-src 'unsafe-inline'` | la misma de §3.1 | aceptado con motivo (09-12) |
| media | 10098 | `Access-Control-Allow-Origin: *` en `GET /sd/status-page` | página de estado pública a propósito (`cors_publico`), sin credenciales ni datos privados | **aceptado con motivo** |
| baja | 100000, 90022, 10023 | 132 respuestas 500 en 21 rutas (el cuerpo es solo «Internal Server Error», sin trazas) | 65 clave ajena inexistente (`IntegrityError`), 15 enum sin validar (presencia, categoría de competencia), 1 zona horaria de 300 caracteres (`OSError`), 48 Celery sin Redis (entorno de la prueba), 2 formulario multiparte con texto en vez de fichero (FastAPI) | **corregido**: `IntegrityError` → 409 `datos_relacionados_no_validos` sin texto de la base (`app/main.py`), enums en los esquemas, `OSError` en las 4 validaciones de zona; Celery/Redis y el multiparte aceptados (entorno y librería) |
| baja | 100001 | Content-Type inesperado | flujo SSE `/activity/events/stream`, callback OAuth en HTML | aceptado con motivo |

Además, una traza completa en `warning` por cada token mal formado (`decode_token`) inundaba el log: ahora `debug`
sin traza. Tests: `tests/test_errores_de_entrada_p55.py`, `tests/test_pruebas_intrusion_p54.py`.

## 4. Tests

- `tests/test_pruebas_intrusion_p54.py` (sin Docker): lectura de nuclei y ZAP con salidas de forma real, umbral,
  informe y plantillas bien formadas.
- `tests/docker/test_intrusion_docker.py`: `nuclei -validate` de las plantillas y control positivo contra un
  servidor vulnerable de pega (se salta sin Docker o sin la imagen).
