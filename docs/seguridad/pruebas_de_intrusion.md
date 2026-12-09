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

En ejecución el 09-12-2026 (escaneo activo de 3 349 URL con tope de 15 min); el resultado se añade aquí en cuanto termine.

## 4. Tests

- `tests/test_pruebas_intrusion_p54.py` (sin Docker): lectura de nuclei y ZAP con salidas de forma real, umbral,
  informe y plantillas bien formadas.
- `tests/docker/test_intrusion_docker.py`: `nuclei -validate` de las plantillas y control positivo contra un
  servidor vulnerable de pega (se salta sin Docker o sin la imagen).
