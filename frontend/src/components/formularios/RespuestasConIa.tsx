/**
 * Respuestas propuestas por la IA para un formulario del motor común (PENDIENTE 49). Solo lo usan la PIR y la
 * ejecución de auditorías (el servidor prohíbe desempeño, actas y formularios públicos; un vigilante lo comprueba).
 *
 * Nada se guarda aquí: «Aceptar» pone el valor en el formulario como si lo hubiera escrito la persona (que puede
 * editarlo después) y avisa al padre de qué preguntas se tomaron de la IA (`onTomadas`), que las manda con el token
 * al guardar por la ruta de siempre. «Descartar» la quita de la lista. Solo kit.
 */
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Check, Sparkles, X } from 'lucide-react'
import { Aviso, Button, Card, StatusBadge } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import type { Definicion, PreguntaDef, Respuesta } from '../../lib/formularios/evaluar'
import type { DecisionIa, PropuestaIa, RespuestaPropuesta } from '../../services/api/formulariosIa'
import { textoEn } from './comun'

interface Props {
  definicion: Definicion
  idioma: string
  disabled?: boolean
  /** Pide la propuesta al servidor (ruta del módulo). */
  pedir: () => Promise<PropuestaIa>
  /** Pone la respuesta aceptada en el formulario (sin guardar). */
  onAceptar: (clave: string, r: Partial<Respuesta>) => void
  /** Token y preguntas tomadas de la propuesta, para mandarlas al guardar. */
  onTomadas: (d: DecisionIa | null) => void
}

function preguntas(definicion: Definicion): Record<string, PreguntaDef> {
  const m: Record<string, PreguntaDef> = {}
  for (const s of definicion.secciones) for (const p of s.preguntas ?? []) m[p.clave] = p
  return m
}

export function valorLegible(p: PreguntaDef | undefined, v: unknown, idioma: string, t: (k: string) => string): string {
  if (v === null || v === undefined || v === '') return '—'
  if (p && (p.tipo === 'ok_nok_na' || p.tipo === 'si_no_na')) return t(`frm.resp_${String(v)}`)
  if (p && (p.tipo === 'opcion_unica' || p.tipo === 'opcion_multiple')) {
    const lista = Array.isArray(v) ? v : [v]
    return lista.map(x => textoEn(p.opciones?.find(o => o.clave === x)?.textos ?? null, idioma) || '—').join(', ')
  }
  if (p?.tipo === 'fecha') return fmtDate(String(v))
  return String(v)
}

export default function RespuestasConIa({ definicion, idioma, disabled, pedir, onAceptar, onTomadas }: Props) {
  const t = useAppT()
  const toast = useToast()
  const [pendientes, setPendientes] = useState<RespuestaPropuesta[]>([])
  const [tomadas, setTomadas] = useState<string[]>([])
  const [token, setToken] = useState<string | null>(null)
  const porClave = preguntas(definicion)
  const proponer = useMutation({
    mutationFn: pedir,
    onSuccess: r => { setPendientes(r.propuestas); setToken(r.token); setTomadas([]); onTomadas(null) },
    onError: e => toast.error(extractErr(e)),
  })
  const aceptar = (lista: RespuestaPropuesta[]) => {
    if (!token || lista.length === 0) return
    for (const x of lista) {
      onAceptar(x.pregunta, { valor: x.valor as Respuesta['valor'], ...(x.comentario ? { comentario: x.comentario } : {}) })
    }
    const claves = lista.map(x => x.pregunta)
    const nuevas = Array.from(new Set([...tomadas, ...claves]))
    setTomadas(nuevas)
    setPendientes(p => p.filter(x => !claves.includes(x.pregunta)))
    onTomadas({ token, preguntas: nuevas })
  }
  const descartar = (clave: string) => setPendientes(p => p.filter(x => x.pregunta !== clave))

  return (
    <Card>
      <div className="u-stack-12">
        <div className="frm-fila">
          <Button variant="secondary" icon={<Sparkles />} disabled={disabled} loading={proponer.isPending}
            onClick={() => proponer.mutate()}>{t('frm.ia_proponer_respuestas')}</Button>
          {tomadas.length > 0 && (
            <StatusBadge kind="warning" dot caps={false}>{t('frm.ia_tomadas', { n: tomadas.length })}</StatusBadge>)}
        </div>
        {proponer.data && (
          <Aviso tono="info" titulo={t('frm.ia_titulo')}>
            <p>{t('frm.ia_es_propuesta')}</p>
            <p>{t('frm.ia_rastro')}</p>
          </Aviso>)}
        {proponer.data && proponer.data.propuestas.length === 0 && <Aviso tono="aviso">{t('frm.ia_sin_propuestas')}</Aviso>}
        {proponer.data && proponer.data.descartadas > 0 && (
          <Aviso tono="aviso">{t('frm.ia_descartadas', { n: proponer.data.descartadas })}</Aviso>)}
        {pendientes.map(x => {
          const p = porClave[x.pregunta]
          return (
            <Aviso key={x.pregunta} tono="info" titulo={textoEn(p?.textos ?? null, idioma) || t('legible.sin_nombre')}
              accion={(
                <div className="frm-fila">
                  <Button size="sm" icon={<Check />} disabled={disabled} onClick={() => aceptar([x])}>{t('frm.ia_aceptar')}</Button>
                  <Button size="sm" variant="ghost" icon={<X />} onClick={() => descartar(x.pregunta)}>{t('frm.ia_descartar')}</Button>
                </div>)}>
              <p><strong>{valorLegible(p, x.valor, idioma, t)}</strong></p>
              {x.comentario && <p>{t('frm.ia_comentario', { comentario: x.comentario })}</p>}
              {x.motivo && <p>{t('frm.ia_motivo', { motivo: x.motivo })}</p>}
            </Aviso>)
        })}
        {pendientes.length > 1 && (
          <div><Button icon={<Check />} disabled={disabled} onClick={() => aceptar(pendientes)}>{t('frm.ia_aceptar_todas')}</Button></div>)}
      </div>
    </Card>
  )
}
