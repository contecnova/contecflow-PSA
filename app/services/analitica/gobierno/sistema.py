"""Identidad de sistema del motor analítico (24-11-2026, cierre de F5; docs/MOTOR_ANALITICO.md §15).

Los procesos que corren sin persona (evaluación de alertas, envíos programados de informes,
narrativa ejecutiva del PDF programado) ejecutan las métricas del catálogo por el MISMO camino
gobernado que una pantalla (`servicio.consultar_metrica`): compilación, política del SQL,
enrutado, auditoría y recibo. Para eso necesitan una identidad, y esta es la única:

- **Sin usuario humano**: `id = None`. La fila de `analitica_preguntas` queda con `user_id`
  NULL y el evento encadenado con `user_name = "Sistema · <proceso>"`; los metadatos llevan
  `identidad: "sistema"` y `proceso` (ver `auditoria.registrar`).
- **Alcance de la empresa**: `organization_id` fijo y comprobado (`empresa_valida`); con
  `analitica.ver` el alcance de filas es la empresa entera (`alcance.alcance_de`), nunca otra.
- **Capacidades mínimas y fijas** (`CAPACIDADES_DE_SISTEMA`): `analitica.metricas` y
  `analitica.ver`. Sin `analitica.catalogo`, solo ejecuta métricas **certificadas**; sin
  `costes.ver` ni `analitica.datos_personales`, nunca una métrica salarial o personal
  (`analitica_metrica_sin_capacidad`). No es superadmin ni tiene rol.

No se guarda en ninguna tabla ni inicia sesión: se crea al vuelo para un proceso y una empresa.
"""
from __future__ import annotations

from dataclasses import dataclass

#: Lo único que puede hacer la identidad de sistema (revisión de accesos: docs §15.4).
CAPACIDADES_DE_SISTEMA: frozenset[str] = frozenset({"analitica.metricas", "analitica.ver"})

#: Procesos que pueden pedir una identidad de sistema (y su canal en `analitica_preguntas`).
PROCESOS: dict[str, str] = {"alertas": "alertas", "informes": "informe", "narrativa": "informe"}


@dataclass(frozen=True)
class IdentidadDeSistema:
    organization_id: str
    proceso: str
    id: None = None
    is_superadmin: bool = False
    role: None = None
    es_sistema: bool = True

    @property
    def full_name(self) -> str:
        return f"Sistema · {self.proceso}"

    @property
    def email(self) -> None:
        return None

    @property
    def capacidades(self) -> frozenset[str]:
        return CAPACIDADES_DE_SISTEMA

    @property
    def canal(self) -> str:
        return PROCESOS[self.proceso]


def identidad_de_sistema(org_id, proceso: str) -> IdentidadDeSistema:
    """La identidad de sistema de `proceso` en la empresa `org_id` (comprobada)."""
    from app.services.analitica.ajustes import empresa_valida
    if proceso not in PROCESOS:
        from app.core.codigos_de_error import ErrorConCodigo
        raise ErrorConCodigo("valor_no_valido", detail=f"proceso de sistema desconocido: {proceso}", valor=proceso)
    return IdentidadDeSistema(organization_id=empresa_valida(org_id), proceso=proceso)


def es_sistema(usuario) -> bool:
    return bool(getattr(usuario, "es_sistema", False))
