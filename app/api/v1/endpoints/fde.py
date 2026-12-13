"""Contecflow para FDE — `/api/v1/fde/*` (PENDIENTE 75, docs/FDE.md).

`fde.trabajo` (internos): escritorio, despliegues, valor, peticiones de campo, activos, incorporación de datos,
estancias y carrera de las cuentas asignadas (el servicio acota a las asignaciones vigentes: 403
`fde_sin_acceso_cuenta`). `fde.gestionar` (dirección y PM): asignaciones, todas las cuentas, necesidades de
producto y preparar el perfil FDE. Fichas por su código (`DSP-0001`, `VAL-0001`…), nunca por id en pantalla. Cada
cambio se audita en el servicio (`app/services/fde/`).
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import requiere_capacidad
from app.core.responses import APIResponse
from app.db.session import get_db
from app.models.user import User
from app.schemas import fde as s
from app.services.fde import (activos, campo, carrera, cuentas, despliegues, estancias, incorporacion, salud,
                              valor)

router = APIRouter()


def _datos(payload) -> dict:
    return payload.model_dump(exclude_unset=True)


# ── Escritorio y asignaciones ─────────────────────────────────────────────────

@router.get("/cuentas", summary="Mis cuentas (o todas con gestión): salud, valor, despliegues, UAT, incidencias…")
def mis_cuentas(todas: bool = False, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=cuentas.mis_cuentas(db, current_user, todas))


@router.get("/cuentas/{client_id}/salud", summary="Salud de la cuenta con sus componentes y tendencia mensual")
def salud_de_cuenta(client_id: str, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    from app.services.fde import comun
    comun.exigir_cuenta(db, current_user, client_id)
    org = current_user.organization_id
    return APIResponse.ok(data={**salud.calcular(db, org, client_id), "tendencia": salud.tendencia(db, org, client_id)})


@router.get("/asignaciones", summary="Asignaciones FDE ↔ cliente (gestión)")
def listar_asignaciones(client_id: Optional[str] = Query(None, max_length=36), vigentes: bool = False,
                        db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("fde.gestionar"))):
    return APIResponse.ok(data=cuentas.listar_asignaciones(db, current_user, client_id, vigentes))


@router.post("/asignaciones", summary="Asignar un FDE a un cliente")
def asignar(payload: s.AsignacionIn, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("fde.gestionar"))):
    return APIResponse.ok(data=cuentas.asignar(db, current_user, _datos(payload)))


@router.post("/asignaciones/{asignacion_id}/terminar", summary="Terminar una asignación (hoy o la fecha dada)")
def terminar_asignacion(asignacion_id: str, payload: s.TerminarAsignacionIn, db: Session = Depends(get_db),
                        current_user: User = Depends(requiere_capacidad("fde.gestionar"))):
    return APIResponse.ok(data=cuentas.terminar(db, current_user, asignacion_id, payload.hasta))


# ── Despliegues ───────────────────────────────────────────────────────────────

@router.get("/despliegues", summary="Despliegues de mis cuentas (o de un cliente)")
def listar_despliegues(client_id: Optional[str] = Query(None, max_length=36), retirados: bool = False,
                       db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=despliegues.listar(db, current_user, client_id, retirados))


@router.post("/despliegues", summary="Alta de un despliegue en un cliente")
def crear_despliegue(payload: s.DespliegueIn, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=despliegues.guardar(db, current_user, _datos(payload)))


@router.get("/despliegues/{codigo}", summary="Ficha del despliegue con integraciones, runbook e historial")
def ficha_despliegue(codigo: str, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=despliegues.ficha(db, current_user, codigo))


@router.patch("/despliegues/{codigo}", summary="Cambiar un despliegue (un cambio de versión queda en la cadena)")
def cambiar_despliegue(codigo: str, payload: s.DespliegueIn, db: Session = Depends(get_db),
                       current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=despliegues.guardar(db, current_user, _datos(payload), codigo))


# ── Valor entregado ───────────────────────────────────────────────────────────

@router.get("/valor", summary="Resultados de valor de un cliente con sus mediciones e indicadores")
def listar_valor(client_id: str = Query(..., max_length=36), db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data={"resultados": valor.listar(db, current_user, client_id),
                                "indicadores": valor.indicadores_cuenta(db, current_user.organization_id, client_id)})


@router.post("/valor", summary="Comprometer un resultado de valor")
def crear_resultado(payload: s.ResultadoIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=valor.guardar(db, current_user, _datos(payload)))


@router.patch("/valor/{codigo}", summary="Cambiar un resultado de valor (estado, objetivo, publicar en el portal…)")
def cambiar_resultado(codigo: str, payload: s.ResultadoIn, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=valor.guardar(db, current_user, _datos(payload), codigo))


@router.post("/valor/{codigo}/mediciones", summary="Registrar una medición del indicador")
def medir(codigo: str, payload: s.MedicionIn, db: Session = Depends(get_db),
          current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=valor.medir(db, current_user, codigo, _datos(payload)))


# ── Del campo al producto ─────────────────────────────────────────────────────

@router.get("/peticiones", summary="Peticiones (portal y campo) de mis cuentas")
def listar_peticiones(client_id: Optional[str] = Query(None, max_length=36),
                      origen: Optional[str] = Query(None, max_length=10), sin_necesidad: bool = False,
                      db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=campo.peticiones(db, current_user, client_id, origen, sin_necesidad))


@router.post("/peticiones", summary="Registrar una petición de campo (FeatureRequest con origen campo)")
def crear_peticion(payload: s.PeticionDeCampoIn, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=campo.crear_peticion(db, current_user, _datos(payload)))


@router.get("/necesidades", summary="Necesidades de producto con su peso (de mayor a menor)")
def listar_necesidades(estado: Optional[str] = Query(None, max_length=12), db: Session = Depends(get_db),
                       current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=campo.necesidades(db, current_user, estado))


@router.post("/necesidades", summary="Crear una necesidad agrupando peticiones (gestión)")
def crear_necesidad(payload: s.NecesidadIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("fde.gestionar"))):
    return APIResponse.ok(data=campo.guardar_necesidad(db, current_user, _datos(payload)))


@router.patch("/necesidades/{codigo}", summary="Cambiar una necesidad o añadirle peticiones (gestión)")
def cambiar_necesidad(codigo: str, payload: s.NecesidadIn, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("fde.gestionar"))):
    return APIResponse.ok(data=campo.guardar_necesidad(db, current_user, _datos(payload), codigo))


@router.delete("/necesidades/{codigo}/peticiones/{peticion}", summary="Quitar una petición de la necesidad (gestión)")
def quitar_peticion(codigo: str, peticion: str, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("fde.gestionar"))):
    return APIResponse.ok(data=campo.quitar_peticion(db, current_user, codigo, peticion))


@router.post("/necesidades/{codigo}/decision", summary="Aceptar (con épica), descartar o dar por entregada (gestión)")
def decidir_necesidad(codigo: str, payload: s.DecisionNecesidadIn, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("fde.gestionar"))):
    return APIResponse.ok(data=campo.decidir(db, current_user, codigo, _datos(payload)))


@router.get("/cuentas/{client_id}/parches", summary="Tareas y PR hechos solo para este cliente (deuda de fork)")
def parches(client_id: str, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=campo.parches(db, current_user, client_id))


@router.put("/parches/tareas/{codigo}", summary="Marcar o desmarcar una tarea como «solo para este cliente»")
def marcar_tarea(codigo: str, payload: s.ParcheIn, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=campo.marcar_tarea(db, current_user, codigo, payload.solo_para_cliente))


@router.put("/parches/prs/{pr_id}", summary="Marcar o desmarcar un PR como «solo para este cliente»")
def marcar_pr(pr_id: str, payload: s.ParcheIn, db: Session = Depends(get_db),
              current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=campo.marcar_pr(db, current_user, pr_id, payload.solo_para_cliente))


# ── Activos reutilizables ─────────────────────────────────────────────────────

@router.get("/activos", summary="Catálogo de activos reutilizables con sus usos por cliente")
def listar_activos(q: Optional[str] = Query(None, max_length=100), tipo: Optional[str] = Query(None, max_length=25),
                   estado: Optional[str] = Query(None, max_length=10), db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=activos.listar(db, current_user, q, tipo, estado))


@router.post("/activos", summary="Proponer un activo reutilizable (borrador)")
def crear_activo(payload: s.ActivoIn, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=activos.guardar(db, current_user, _datos(payload)))


@router.patch("/activos/{codigo}", summary="Cambiar un activo (validar u obsoleto: gestión)")
def cambiar_activo(codigo: str, payload: s.ActivoIn, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=activos.guardar(db, current_user, _datos(payload), codigo))


@router.post("/activos/{codigo}/usos", summary="Anotar el uso de un activo en un cliente")
def anotar_uso(codigo: str, payload: s.UsoIn, db: Session = Depends(get_db),
               current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=activos.anotar_uso(db, current_user, codigo, _datos(payload)))


@router.delete("/activos/{codigo}/usos/{uso_id}", summary="Quitar un uso de un activo")
def quitar_uso(codigo: str, uso_id: str, db: Session = Depends(get_db),
               current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=activos.quitar_uso(db, current_user, codigo, uso_id))


# ── Incorporación de datos ────────────────────────────────────────────────────

@router.get("/incorporacion", summary="Fuentes de datos del cliente con sus fases y avance")
def listar_fuentes(client_id: str = Query(..., max_length=36), db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=incorporacion.listar(db, current_user, client_id))


@router.post("/incorporacion", summary="Alta de una fuente de datos del cliente")
def crear_fuente(payload: s.FuenteIn, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=incorporacion.guardar(db, current_user, _datos(payload)))


@router.patch("/incorporacion/{codigo}", summary="Cambiar una fuente de datos")
def cambiar_fuente(codigo: str, payload: s.FuenteIn, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=incorporacion.guardar(db, current_user, _datos(payload), codigo))


@router.post("/incorporacion/{codigo}/fases", summary="Marcar (o deshacer) una fase de la incorporación")
def marcar_fase(codigo: str, payload: s.FaseIn, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=incorporacion.marcar_fase(db, current_user, codigo, _datos(payload)))


# ── Agenda de campo ───────────────────────────────────────────────────────────

@router.get("/estancias", summary="Estancias en cliente (calendario y agenda de campo)")
def listar_estancias(desde: Optional[date] = None, hasta: Optional[date] = None,
                     client_id: Optional[str] = Query(None, max_length=36),
                     user_id: Optional[str] = Query(None, max_length=36), db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=estancias.listar(db, current_user, desde, hasta, client_id, user_id))


@router.post("/estancias", summary="Registrar una estancia en cliente")
def crear_estancia(payload: s.EstanciaIn, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=estancias.guardar(db, current_user, _datos(payload)))


@router.get("/estancias/{codigo}", summary="Ficha de la estancia con sus gastos y ausencias")
def ficha_estancia(codigo: str, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=estancias.ficha(db, current_user, codigo))


@router.patch("/estancias/{codigo}", summary="Cambiar una estancia")
def cambiar_estancia(codigo: str, payload: s.EstanciaIn, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=estancias.guardar(db, current_user, _datos(payload), codigo))


@router.delete("/estancias/{codigo}", summary="Borrar una estancia (respeta el bloqueo legal)")
def borrar_estancia(codigo: str, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    estancias.borrar(db, current_user, codigo)
    return APIResponse.ok(data={"ok": True})


# ── Carrera y perfil ──────────────────────────────────────────────────────────

@router.get("/carrera", summary="Mis competencias FDE, mi ruta formativa y la evaluación FDE")
def mi_carrera(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("fde.trabajo"))):
    return APIResponse.ok(data=carrera.carrera(db, current_user))


@router.post("/perfil/preparar", summary="Preparar el perfil FDE: competencias, cursos, evaluación y rol con menú")
def preparar_perfil(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("fde.gestionar"))):
    return APIResponse.ok(data=carrera.preparar(db, current_user))
