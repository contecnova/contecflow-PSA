"""
Seed script – populates the DB with complete realistic data for ALL modules.
Run: python -m app.db.seed
All field names verified against actual SQLAlchemy models.

NOTE: este módulo actúa como *barrel*: el contenido real vive en el
subpaquete ``app.db.seed_parts`` (troceado por dominios). Aquí se re-exporta
la API pública EXACTA para no romper ningún import existente.
"""
import sys
import os
import random  # noqa: F401  re-export (API pública histórica)
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from datetime import date, timedelta, datetime, timezone  # noqa: F401  re-export
import bcrypt  # noqa: F401  re-export

from app.db.session import engine  # noqa: F401  re-export
from app.db.base import Base  # noqa: F401  re-export
from app.core.config import settings  # noqa: F401  re-export

# ── API pública re-exportada desde los submódulos ───────────────────────────
from app.db.seed_parts.core import seed, get_password_hash, _risk_score  # noqa: F401
from app.db.seed_parts.service_desk import seed_service_desk
from app.db.seed_parts.v10 import seed_v10
from app.db.seed_parts.enterprise import seed_enterprise
from app.db.seed_parts.v12 import seed_v12
from app.db.seed_parts.v13 import seed_v13
from app.db.seed_parts.config_versions import seed_v14, seed_v15, seed_v16
from app.db.seed_parts.itsm import seed_itsm_v2
from app.db.seed_parts.alm import seed_alm
from app.db.seed_parts.demanda import seed_demanda  # rev. 195: flujo de demanda
from app.db.seed_parts.chats_demo import seed_chats_demo  # 24-11-2026: chats de ejemplo

if __name__ == "__main__":
    from app.core.entorno import exigir_entorno_no_productivo
    exigir_entorno_no_productivo("Sembrar los datos de demostración")
    # La siembra no encola: con el Redis caído cada `encolar` esperaba los reintentos.
    from app.core.segundo_plano import ejecutar_sin_cola
    ejecutar_sin_cola()
    # PENDIENTE 160: los flujos del BPM, a la reconciliación (la API los sincroniza al arrancar y la historia
    # los completa): en línea se esperaban a sí mismos con el cerrojo de la cadena de auditoría.
    from app.db.flujos_en_bpm import diferir_a_la_reconciliacion
    diferir_a_la_reconciliacion()
    # ── La consola de Windows no habla UTF-8, y el sembrado sí ───────────────
    #
    # Auditoría 2026-09. `python -m app.db.seed` reventaba en Windows con
    # `UnicodeEncodeError: 'charmap' codec can't encode character '⚠'`: la
    # consola arranca en la página de códigos 850 —o 1252—, y el sembrado tiene
    # **81 `print` con caracteres fuera de ASCII** repartidos en 14 ficheros
    # (los «✓» de cada paso, el «⚠️» de la contraseña).
    #
    # No es un adorno que se rompe: el proceso muere a medias y la transacción
    # se deshace, así que la base se queda **con cero usuarios** y sin forma de
    # entrar en la aplicación. Era el camino de instalación documentado.
    #
    # El arreglo va en la SALIDA y no en los 81 `print`: el problema no es el
    # texto, es el descriptor. `setup.bat` fija además `PYTHONUTF8=1` para todo
    # lo que lanza; esto cubre a quien ejecute el módulo a mano.
    #
    # `errors="replace"` a propósito: si algún día aparece un carácter que la
    # consola no pueda pintar, se ve un interrogante — nunca se pierde el
    # sembrado por un símbolo.
    for _flujo in (sys.stdout, sys.stderr):
        if hasattr(_flujo, "reconfigure"):
            _flujo.reconfigure(encoding="utf-8", errors="replace")

    # 23-12-2026 (PENDIENTE 160): la siembra es un trabajo por lotes, no una petición: tiempos de PostgreSQL de
    # «tareas» (PENDIENTE 100). Con los de la API (30 s por sentencia, 5 min de inactividad en una transacción),
    # `setup start demo` en un Docker nuevo moría en la historia (ficheros de documentos: 204 s en una transacción;
    # «terminating connection due to idle-in-transaction timeout»). Lo destapó la prueba aislada de actualizaciones.
    from app.db import tiempos_limite
    tiempos_limite.fijar_perfil(tiempos_limite.TAREAS)

    seed()
    seed_service_desk()
    seed_v10()
    seed_itsm_v2()
    seed_alm()
    seed_enterprise()
    seed_v12()
    seed_v13()
    # 24-11-2026 (migración 208): con la empresa de la demo publicada; antes las
    # plantillas de correo, Slack, el presupuesto y la gobernanza de IA nacían
    # sin empresa y `organization_id` ya es obligatorio.
    from app.db.seed_parts._sesion import sesion_de_siembra
    db_main = sesion_de_siembra()
    seed_v14(db_main)
    seed_v15(db_main)
    seed_v16(db_main)
    db_main.close()
    seed_demanda()
    # 24-11-2026: conversaciones de ejemplo en el chat interno y los tres chats del
    # portal (idempotente; docs/portal/CHAT_DEL_PORTAL.md §12).
    seed_chats_demo()
    # 13-12-2026: la demo «con 10 años de uso» (app/db/seed_parts/historia/LEEME.md):
    # volumen por dominios y relleno hasta 10 filas en cada tabla. Idempotente por
    # módulo. `--sin-historia` la omite (solo la siembra base, p. ej. para depurarla).
    if "--sin-historia" not in sys.argv:
        print("\n── Historia de la demo (10 años) ──")
        from app.db.seed_parts.historia import sembrar_historia
        sembrar_historia()
    # PENDIENTE 78 (13-12-2026): estadísticas del planificador al día tras la carga (app/db/estadisticas.py);
    # sin esto, la mitad de las tablas se quedaba sin estadísticas hasta que el autovacuum llegara a ellas.
    from app.db.estadisticas import analizar_todo
    _segundos = analizar_todo()
    print(f"\n── Estadísticas (ANALYZE): {'%.1f s' % _segundos if _segundos is not None else 'no se pudo, ver el log'}")
