# PENDIENTE 55 — Auditoría completa final (09-12-2026): índice

La auditoría del punto 55 se repartió entre cuatro agentes, más uno para el service worker que salió de los e2e. Cada
informe trae sus medidas (antes y después, con el comando), lo corregido, lo aceptado con motivo y los fallos ajenos
que vio. Commits `PENDIENTE 55 [Ax]: …` en `main`. La prueba general de la suite entera (con PostgreSQL y Docker) es el
punto 62.

| Parte | Informe | Lo principal medido |
|---|---|---|
| A1 — Rendimiento a fondo | [`55_RENDIMIENTO.md`](55_RENDIMIENTO.md) | En PostgreSQL de Docker con volumen: consultas de todas las rutas GET 11.198 → 9.005; arranque 26,9 → 21,9 s y 1.061 → 827 MB por proceso (`RouterAgregado`, misma OpenAPI); castellano bajo demanda (chunk de entrada 1.927 → 645 kB); conexiones y zona horaria fuera del bucle de eventos; migración 304 |
| A2 — Seguridad y arquitectura | [`55_SEGURIDAD_Y_ARQUITECTURA.md`](55_SEGURIDAD_Y_ARQUITECTURA.md) | `ilike` sin escapar (68 sitios) a `buscar_texto`; 62 GET con `commit` clasificados (efectos de negocio a POST); cambio de correo con enlace; URLs validadas; SMTP de la empresa; estado del ticket solo por la máquina de estados; ZAP autenticado en Docker |
| A3 — Calidad, código muerto, valores fijos y deuda menor | [`55_CALIDAD_Y_DEUDA.md`](55_CALIDAD_Y_DEUDA.md) | `TODO #56` 19 → 0, «TODO type» 27 → 0; correo `simulated`; métricas que distinguían error de vacío; `rules_json` retirado (migración 306); CSV regional; i18n sin uso 482×3 y 209×8 → 0; ruff 151 → 78 |
| A4 — Testing y usabilidad/diseño | [`55_TESTING_Y_USABILIDAD.md`](55_TESTING_Y_USABILIDAD.md) | pytest 8.919 → 8.377 tests, CPU 8.281 → 2.857 s, reloj 57 → 26 min, tests de 10 s o más 192 → 14, sin perder cobertura de lo tocado; vitest 154 ficheros y 1.373 tests; 189 pantallas recorridas con Playwright (0 UUID, 0 claves sin resolver, 0 errores de consola o 5xx); etiquetas y cabeceras del kit; cobertura backend 78 %, frontend 16,1 % |
| A5 — Service worker | [`55_SERVICE_WORKER.md`](55_SERVICE_WORKER.md) | Un solo SW (el del chat colgaba 30 s la navegación), sin 503 falsos «Sin conexión», `sw.js` sin caché de un año |

## Lo que queda abierto, con medida (actualizado 10-12-2026)

Lo que la auditoría dejó abierto o «aceptado» se resuelve entero (orden del usuario, 10-12-2026: nada a medias):

| Hallazgo | Origen | Dónde se resuelve |
|---|---|---|
| Decisiones de idioma por defecto y umbral de cobertura | A3, A4 | **Decididas** el 10-12 ([`../DECISIONES.md`](../DECISIONES.md) §9 y §10); PENDIENTE 64 (idioma) y 65 (cobertura, hecho) |
| 24 endpoints `async` con base síncrona (bloquean el bucle de eventos) | A1 §3 | PENDIENTE 67 (junto al parón de 5 s de uvicorn) |
| Esquemas sin `max_length` (1.149) | A3 §4 | PENDIENTE 68 |
| Dinero en `float` (80 campos, 89 columnas) | A3 §4 | PENDIENTE 69 |
| 65 importes sin moneda, ruff 78, 105 TODO, 34 exports sin uso, `unread-count`/`alerts` dobles | A4 §4.3, A3 §1, A1 §3 | PENDIENTE 70 |
| Informe de cumplimiento que verifica la cadena entera | A1 §3 | **Decidido** el 10-12 (DECISIONES §11): PENDIENTE 71 |
| Fallos ajenos vistos (61 en la suite por lotes) | A4 §7 | PENDIENTE 62: corregidos el 10-12 (rutas y privilegios, arquitectura y calidad, funcional) |
| Migas recortadas en la barra superior; memoria de 827 MB por proceso | A4 §4.3, A1 §3 | Aceptados con motivo (diseño decidido en el 48; la memoria es la declaración de 3.241 rutas) |
