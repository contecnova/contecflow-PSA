"""Flujos de los editores en el BPM, con instancias, al final de la siembra (PENDIENTE 74, 13-12-2026).

Cada definición de flujo (aprobaciones, reglas y flujos de automatización, demanda, diseños del service desk…)
tiene su proceso en el BPM (`app/services/bpm/flujos/registro.py`, clave `flujo_<tipo>_<id>`). La siembra inserta
las definiciones en bloque (sin el enganche del ORM), así que esos procesos aparecían DESPUÉS: al arrancar la API
o con la reconciliación diaria del trabajador, y salían en la demo sin ninguna instancia (p. ej. los diseños
«Cambio con aprobación del CAB» de `p61`). Aquí se hace lo mismo que la reconciliación (`sincronizar_empresa`,
idempotente por huella) y se dan instancias a todo proceso activo que no tenga (las de `p61`).

Lo llama `zz_relleno` al acabar (es el último: después ya nadie crea definiciones en la siembra).
"""
from __future__ import annotations
from app.db.seed_parts.historia._util_b import M, Recuento, plantilla
from app.db.seed_parts.historia.p61_cobertura import _procesos_sin_instancias
from sqlalchemy import func, select


def completar_flujos_en_bpm(db, ctx) -> dict[str, int]:


    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.bpm.flujos.registro import sincronizar_empresa
    P = M("bpmn_processes")
    antes = db.execute(select(func.count()).select_from(P).where(P.organization_id == ctx.org_id)).scalar() or 0
    resumen = sincronizar_empresa(db, ctx.org_id)          # confirma por origen (como la reconciliación)
    despues = db.execute(select(func.count()).select_from(P).where(P.organization_id == ctx.org_id)).scalar() or 0
    if resumen.get("error"):
        print(f"    flujos en BPM: {resumen['error']} orígenes no se pudieron sincronizar")
    r = Recuento(db, ctx)
    _procesos_sin_instancias(db, ctx, r, [p for p in plantilla(db, ctx) if p.baja is None])
    return {"bpmn_processes": despues - antes, **r.filas}
