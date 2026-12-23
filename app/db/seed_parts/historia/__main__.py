"""`python -m app.db.seed_parts.historia [módulo ...] [--forzar]`: solo la siembra de historia."""
import sys

from app.db.seed_parts.historia import sembrar_historia

if __name__ == "__main__":
    for _flujo in (sys.stdout, sys.stderr):
        if hasattr(_flujo, "reconfigure"):
            _flujo.reconfigure(encoding="utf-8", errors="replace")
    from app.core.segundo_plano import ejecutar_sin_cola
    ejecutar_sin_cola()
    # PENDIENTE 160: los flujos del BPM, a la reconciliación (la API los sincroniza al arrancar y la historia
    # los completa): en línea se esperaban a sí mismos con el cerrojo de la cadena de auditoría.
    from app.db.flujos_en_bpm import diferir_a_la_reconciliacion
    diferir_a_la_reconciliacion()
    argumentos = [a for a in sys.argv[1:] if not a.startswith("--")]
    sembrar_historia(solo=argumentos or None, forzar="--forzar" in sys.argv)
