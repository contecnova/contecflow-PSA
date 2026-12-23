"""Constantes de negocio del producto: un solo sitio.

Auditoria 2026-11 (barrido «nada en duro»). Valores que se repetian escritos a
mano en muchos ficheros. No son ajustes de operador (esos viven en
`app.core.config.Settings` y en el catalogo de ajustes en tiempo de ejecucion):
son reglas del producto que tienen que valer lo mismo en todas partes, y que si
cambian lo hacen en un unico sitio.

Un valor que un operador o una empresa quiera cambiar NO va aqui: va a
`Settings` (o a un ajuste por organizacion) y aqui, como mucho, su respaldo.
"""
from __future__ import annotations

from app.core.config import settings

#: Nombre comercial del producto en la salida que ve una persona (asuntos de
#: correo, pies de PDF, emisor TOTP, valores por defecto de marca). La marca de
#: cada empresa (`OrgBranding.app_name`) manda sobre esto cuando existe.
#: Los identificadores tecnicos (nombres de logger, prefijos de claves Redis,
#: nombres de metricas, cabeceras `X-Contecflow-*`) NO usan esta constante a
#: proposito: son contratos internos o con integraciones y no deben cambiar
#: con la marca.
#: Sale de `settings.PROJECT_NAME` (variable de entorno; tambien es el ajuste de
#: plataforma `PROJECT_NAME`, que se lee en vivo donde hay sesion). Barrido 2026-11.
NOMBRE_DEL_PRODUCTO = settings.PROJECT_NAME

#: Nombre completo, para los textos que nombran la plataforma entera.
NOMBRE_COMPLETO_DEL_PRODUCTO = f"{NOMBRE_DEL_PRODUCTO} PSA"

#: Tope de `page_size` / `limit` que acepta un listado paginado de la API. El
#: valor por defecto de cada listado lo decide cada endpoint; el tope es comun.
MAX_TAMANO_DE_PAGINA = 200
#: Tope propio de `/tasks` (PENDIENTE 78: el tablero y la lista piden UNA página de hasta 500 con el aviso de
#: «se muestran N de M»); antes era un 500 literal en el endpoint.
MAX_TAREAS_POR_PAGINA = 500
#: PENDIENTE 115 (22-12-2026): los demás topes de `limit`/`page_size`/`top_n` de la API, con nombre y en un sitio
#: (antes 64 números sueltos en 40 ficheros). El valor de cada uno es el que ya tenían sus rutas; los de 100 y 120
#: pasaron a `MAX_TAMANO_DE_PAGINA` y los de 20 y 30 a `MAX_SUGERENCIAS`. Vigilante: `tests/test_sin_hardcode.py`.
#: Sugerencias, búsquedas rápidas y «los N primeros» (autocompletar, catálogo inteligente, rankings).
MAX_SUGERENCIAS = 50
#: Historiales, registros y listas largas que se leen de una vez (registro de cambios, ejecuciones, alertas).
MAX_LISTA_LARGA = 500
#: Listas que una pantalla carga completas para filtrar en el navegador (personas, reservas, gobierno de BI).
MAX_LISTA_COMPLETA = 1000
#: Lo que no se pagina por naturaleza: grafo y topología de la CMDB, planificación de auditorías.
MAX_LISTA_SIN_PAGINAR = 2000
#: Exportaciones por API con token (BI): filas por petición.
MAX_EXPORTACION_POR_PETICION = 5000
#: Informes que recorren a todas las personas y cursos de una vez (informe de formación del portal): filas máximas.
MAX_INFORME_COMPLETO = 10000

# Las horas productivas al año y el sobrecoste de empresa por defecto vivian
# aqui; desde 2026-11 son ajustes (`DEFAULT_PRODUCTIVE_HOURS_YEAR`,
# `DEFAULT_EMPLOYER_COST_PCT`), cambiables por empresa.
