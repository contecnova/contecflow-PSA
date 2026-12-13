# PENDIENTE 78 — Riesgo de desvío, panel y horas imputadas con la demo de 10 años (13-12-2026)

Medido contra una copia de la demo de 10 años (366 proyectos, ~125.000 imputaciones, 42.705 tareas) en PostgreSQL
local, por la API (uvicorn, un proceso), 5 repeticiones por punto. Tiempos en ms; consultas = SQL de la petición
completa (incluye ~10 de autenticación y sesión).

## Causas encontradas

| Punto | Causa |
|---|---|
| `POST /predictions/overrun-risk` (164/h, máx. 21 s) | La lista carga todas las páginas (366 proyectos) y el servidor topa el lote en 100: el cliente pedía el resto **uno a uno** (~250/min, 429). Además recargaba al volver a la ventana. El «lote» calculaba proyecto a proyecto: ~27-42 consultas y ~210 ms por proyecto (tareas con imputaciones y comentarios cargados dos veces, imputaciones dos veces, modelo deserializado por proyecto, un `commit` por predicción). |
| `/dashboard/kpis`, `/dashboard/projects-health` | Calculaban el margen completo (ingresos por tarifas incluidos) aunque solo usan el coste, y convertían ~125.000 imputaciones en Python. Tipos de cambio cargados enteros; ALM con N+1. |
| `/analitica/metricas/horas_imputadas/consultar` | En caliente ya iba en 90-200 ms; el pico de 1,9 s era la primera llamada del proceso (lectura YAML del catálogo 0,8 s + import de sqlglot 0,45 s). |

## Cambios

- **Cliente** (`frontend/src/services/riesgoDeProyectoEnLote.ts`): respeta `lote_max` que devuelve el servidor y
  trocea en lotes en paralelo; solo cae a peticiones sueltas si un lote no avanza. `ProjectRiskBadge` sin recarga al
  volver a la ventana.
- **Servidor en bloque** (`app/services/ml_trainer.predict_projects`, `ml_features.features_en_bloque`,
  `carga_del_equipo_en_bloque`, `ai_modules/_base._costes_internos_sumados`): tareas en un `GROUP BY`, costes por
  proyecto y persona en SQL, carga del equipo en 3 consultas para todo el lote, un modelo y un `predict_proba`, el
  registro solo de predicciones que cambian y en un `commit`. `predict_project` usa el mismo camino.
- **Panel** (`dashboard_service`, `margen_de_proyectos.costes_en_bloque` / `costes_y_equipos_en_bloque`): solo
  coste, sumado en SQL; conversión de moneda solo para los pares que la necesitan; `TablaDeTipos` carga solo las
  monedas pedidas; `alm_costes.lineas` con `selectinload`.
- **Catálogo analítico** (`analitica/catalogo/vistas.py`): `CSafeLoader` si está (misma salida en los 6 YAML).
- **Índices** (`alembic/versions/360_indices_de_rendimiento_demo_10_anos.py`, declarados también en los modelos):
  `ix_imputaciones_proyecto_persona`, `ix_imputaciones_sin_importe` (parcial), `ix_imputaciones_persona_fecha`,
  `ix_tareas_proyecto_estado`, `ix_tipos_de_cambio_par_fecha`, `ix_ml_prediction_logs_proyecto_fecha`. Ida, vuelta y
  ida probadas en PostgreSQL.
- **Caché encima del cálculo** (`app/core/cache_compartida.py`, Redis si `REDIS_URL`, si no memoria del proceso):
  predicciones por proyecto (`PREDICCIONES_CACHE_TTL_S`, 120 s) y panel (`PANEL_CACHE_TTL_S`, 60 s). Clave con el
  tenant visible, la empresa del usuario, si es plataforma, el día y el filtro del panel. 0 apaga la caché.

## Cifras (ms; consultas entre paréntesis)

| Petición | Antes | Después sin caché | Después con caché (2.ª en adelante) |
|---|---|---|---|
| overrun-risk, lote de 50 | 21.956-37.882 | 208-305 (19-20) | 53-101 (9) |
| overrun-risk, lote de 100 | — (tope; el resto uno a uno) | 278-394 (19) | 49-61 (9) |
| overrun-risk, uno | 541-583 (41) | 82-122 (19) | 51-56 (9) |
| dashboard/kpis | 16.128 (46 en el servicio) | 411-861 (41) | 52-61 (13) |
| dashboard/projects-health | 13.377-14.302 (40 en el servicio) | 325-752 (39) | 48-61 (13) |
| horas_imputadas (mes / todo) | 186-296 (33); 1.ª 1.892 | 113-289 (30); 1.ª ~770 | sin caché propia |

Objetivo <300 ms y <30 consultas: cumplido en predicciones y en todo lo cacheado. Sin caché, kpis y salud quedan en
~0,3-0,9 s y ~40 consultas (de ellas ~10 de autenticación); horas imputadas cumple tiempo pero queda en 30 consultas
(la mayoría del motor analítico, sin tocar). JSON comparado campo a campo antes/después y con/sin caché: igual (en horas
solo cambian la marca de frescura y el ruido de coma flotante de PostgreSQL al sumar).

## GRC

- Multitenant: la caché lleva siempre el tenant y la empresa del usuario en la clave; las consultas nuevas van por
  `TenantSession` (ORM, sin SQL a mano).
- RGPD: no se guardan datos personales nuevos; la caché guarda agregados por proyecto con TTL corto (ajustes).
- Auditoría y privilegios: sin cambios de permisos ni de rutas; el registro de predicciones sigue igual (solo se escriben
  las predicciones que cambian, como antes, ahora en un único `commit`).
