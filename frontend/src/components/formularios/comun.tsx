/**
 * Motor de formularios (Auditorías F1, docs/AUDITORIAS.md §10): piezas comunes del constructor, la
 * vista previa, la biblioteca y los bancos.
 */
import { useQuery } from '@tanstack/react-query'
import { StatusBadge } from '../ui'
import type { StatusBadgeKind } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { CLAVES_FRM, frmApi } from '../../services/api/formularios'
import type { PreguntaDef, Problema, SeccionDef, Textos } from '../../services/api/formularios'
import './Formularios.css'

export { descargarJson } from '../certificaciones/comun'

/** Idiomas obligatorios de la interfaz; una versión puede llevar estos (y más, en el portal, F5). */
export const IDIOMAS_FRM = ['es', 'en', 'zh'] as const

/** Texto en el idioma pedido; si no, en castellano; si no, el primero que haya. */
export function textoEn(textos: Textos | null | undefined, idioma: string): string {
  if (!textos) return ''
  return textos[idioma] || textos.es || Object.values(textos).find(Boolean) || ''
}

const TONO: Record<string, StatusBadgeKind> = { borrador: 'neutral', publicada: 'success', retirada: 'warning' }

export function EstadoFrm({ valor }: { valor: string }) {
  const t = useAppT()
  return <StatusBadge kind={TONO[valor] ?? 'neutral'} caps={false}>{t(`frm.estado_${valor}`)}</StatusBadge>
}

/** Clave nueva que no choca con las usadas (`pregunta_3`). */
export function claveNueva(base: string, usadas: Iterable<string>): string {
  const ya = new Set(usadas)
  let n = 1
  while (ya.has(`${base}_${n}`)) n += 1
  return `${base}_${n}`
}

export const CLAVE_VALIDA = /^[a-z][a-z0-9_]{0,79}$/

export function useCatalogoFrm() {
  return useQuery({ queryKey: CLAVES_FRM.catalogo, queryFn: frmApi.catalogo, staleTime: 5 * 60_000 })
}

/** Valores que puede tomar una pregunta (para las condiciones y la vista previa). */
export function valoresConocidos(p: PreguntaDef | undefined): string[] | null {
  if (!p) return null
  if (p.tipo === 'ok_nok_na') return ['ok', 'nok', 'na']
  if (p.tipo === 'si_no_na') return ['si', 'no', 'na']
  if (p.tipo === 'opcion_unica' || p.tipo === 'opcion_multiple') return (p.opciones ?? []).map(o => o.clave)
  return null
}

export function todasLasPreguntas(secciones: SeccionDef[]): PreguntaDef[] {
  return secciones.flatMap(s => s.preguntas ?? [])
}

/** Pregunta nueva con los valores por defecto del servidor. */
export function preguntaNueva(clave: string): PreguntaDef {
  return { clave, tipo: 'ok_nok_na', textos: {}, obligatoria: true, critica: false, peso: 1, permite_na: true,
    evidencia: 'ninguna', evidencia_solo_si_falla: true }
}

/** Ajusta los campos propios del tipo al cambiarlo (opciones, escala, muestras). */
export function conTipo(p: PreguntaDef, tipo: string): PreguntaDef {
  const sig: PreguntaDef = { ...p, tipo }
  if (tipo === 'opcion_unica' || tipo === 'opcion_multiple') {
    sig.opciones = p.opciones?.length ? p.opciones : [{ clave: 'opcion_1', textos: {}, puntos: 1 }, { clave: 'opcion_2', textos: {}, puntos: 0 }]
  } else {
    sig.opciones = null
  }
  sig.escala = tipo === 'escala' ? (p.escala ?? { min: 1, max: 5, paso: 1 }) : null
  sig.muestras = tipo === 'muestreo' ? (p.muestras ?? 5) : null
  if (tipo === 'instruccion') { sig.obligatoria = false; sig.critica = false }
  return sig
}

/** Texto de un problema de validación (`frm.val_<codigo>` con dónde está). */
export function useTextoProblema() {
  const t = useAppT()
  return (p: Problema) => {
    const donde = [p.seccion, p.pregunta].filter(Boolean).join(' › ')
    const detalle = t(`frm.val_${p.codigo}`, { idioma: p.idioma ?? '', referencia: p.referencia ?? '', opcion: p.opcion ?? '',
      campo: p.campo ? t(`frm.campo_${p.campo}`) : '' })
    return donde ? `${donde}: ${detalle}` : detalle
  }
}
