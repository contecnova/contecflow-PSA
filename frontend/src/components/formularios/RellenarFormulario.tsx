/**
 * Ejecutor común de los formularios de otros módulos (Auditorías F7, docs/AUDITORIAS.md §16): PIR, evaluaciones
 * de desempeño, actas de ALM, formularios públicos y campos dinámicos del Service Desk. Pinta cada pregunta
 * visible con `CampoDePregunta` (solo kit) y calcula visibilidad, obligatoriedad, errores y progreso con la
 * evaluación común (`lib/formularios/evaluar.ts`, gemela de la del servidor). `contexto`: valores de fuera
 * del formulario a los que se refieren las condiciones (p. ej. el tipo y el impacto del ticket).
 */
import { useMemo } from 'react'
import { Aviso, Input } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { evaluar, type Definicion, type Evaluacion, type Respuesta, type Respuestas } from '../../lib/formularios/evaluar'
import CampoDePregunta from './CampoDePregunta'
import { textoEn } from './comun'
import './Formularios.css'

interface Props {
  definicion: Definicion
  respuestas: Respuestas
  onChange: (clave: string, cambio: Partial<Respuesta>) => void
  idioma: string
  contexto?: Record<string, unknown>
  disabled?: boolean
  /** Traductor de fuera (portal y formulario público, en sus idiomas); por defecto el del operador. */
  traducir?: (clave: string, params?: Record<string, string | number>) => string
  /** Muestra los títulos de sección (si hay más de una con preguntas). */
  conSecciones?: boolean
  /** Enseña los errores por pregunta (después de intentar enviar). */
  mostrarErrores?: boolean
  /** Solo estas secciones (por clave). */
  secciones?: string[]
  /** Un comentario libre por pregunta (p. ej. el de cada criterio de una PIR). */
  conComentario?: boolean
}

/** La evaluación común de unas respuestas (para que la pantalla decida si deja enviar). */
export function useEvaluacion(definicion: Definicion, respuestas: Respuestas, contexto?: Record<string, unknown>): Evaluacion {
  return useMemo(() => evaluar(definicion, respuestas, contexto ? { contexto } : null), [definicion, respuestas, contexto])
}

const comoRespuesta = (r: Respuesta | unknown): Respuesta | undefined =>
  r === undefined ? undefined : (typeof r === 'object' && r !== null && !Array.isArray(r) ? r as Respuesta : { valor: r })

export default function RellenarFormulario({ definicion, respuestas, onChange, idioma, contexto, disabled, traducir,
  conSecciones, mostrarErrores, secciones: soloSecciones, conComentario }: Props) {
  const appT = useAppT()
  const t = traducir ?? appT
  const ev = useEvaluacion(definicion, respuestas, contexto)
  const secciones = (definicion.secciones ?? []).filter(s => (!soloSecciones || soloSecciones.includes(s.clave))
    && (s.preguntas ?? []).some(p => ev.preguntas[p.clave]?.visible))
  if (secciones.length === 0) return null
  return (
    <div className="u-stack-12">
      {secciones.map(s => (
        <div key={s.clave} className="u-stack-8">
          {conSecciones && secciones.length > 1 && <h4 className="frm-titulo-seccion">{textoEn(s.titulos ?? null, idioma)}</h4>}
          {(s.preguntas ?? []).filter(p => ev.preguntas[p.clave]?.visible).map(p => {
            const estado = ev.preguntas[p.clave]
            const errores = mostrarErrores ? (estado?.errores ?? []) : []
            return (
              <div key={p.clave} className="u-stack-4">
                <CampoDePregunta p={p} idioma={idioma} valor={comoRespuesta(respuestas[p.clave])}
                  obligatoria={estado?.obligatoria ?? false} disabled={disabled} traducir={traducir}
                  onChange={c => onChange(p.clave, c)} />
                {conComentario && (
                  <Input label={t('frm.comentario')} disabled={disabled}
                    value={String(comoRespuesta(respuestas[p.clave])?.comentario ?? '')}
                    onChange={e => onChange(p.clave, { comentario: e.target.value })} />)}
                {errores.length > 0 && (
                  <Aviso tono="peligro">{errores.map(e => t(`frm.error_${e}`)).join(' · ')}</Aviso>)}
              </div>
            )
          })}
        </div>
      ))}
    </div>
  )
}
