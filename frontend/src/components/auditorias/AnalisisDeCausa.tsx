/**
 * El análisis de causa de una acción (D10: simple, 5 porqués, Ishikawa, 8D): se rellena al crearla, se vuelve a leer en
 * su ficha y se corrige con los mismos campos (PENDIENTE 88: antes se escribía y no se volvía a ver).
 */
import { Input, Textarea } from '../ui'
import { DatosDeFicha } from '../ui/FichaLateral'
import type { DatoDeFicha } from '../ui/FichaLateral'
import { useAppT } from '../../i18n/AppLangContext'

export type CamposDeAnalisis = Record<string, string>

const PORQUES = [1, 2, 3, 4, 5]
const RAMAS = ['metodo', 'maquina', 'material', 'mano_de_obra', 'medicion', 'medio_ambiente']
const DISCIPLINAS = ['d1_equipo', 'd2_problema', 'd3_contencion', 'd4_causa_raiz', 'd5_acciones', 'd6_implantacion',
  'd7_prevencion', 'd8_reconocimiento']

const texto = (v: unknown) => (typeof v === 'string' ? v : '')

/** De los campos de la pantalla al análisis que guarda el servidor. */
export function analisisDe(metodo: string, a: CamposDeAnalisis): Record<string, unknown> | null {
  if (metodo === 'simple') return a.causa?.trim() ? { causa: a.causa } : null
  if (metodo === 'cinco_porques') {
    return { porques: PORQUES.map(i => a[`porque_${i}`] ?? '').filter(x => x.trim()), causa_raiz: a.causa_raiz ?? '' }
  }
  if (metodo === 'ishikawa') {
    const ramas: Record<string, string[]> = {}
    for (const r of RAMAS) {
      const lineas = (a[r] ?? '').split('\n').map(x => x.trim()).filter(Boolean)
      if (lineas.length) ramas[r] = lineas
    }
    return { ramas, causa_raiz: a.causa_raiz ?? '' }
  }
  return Object.fromEntries(DISCIPLINAS.filter(d => (a[d] ?? '').trim()).map(d => [d, a[d]]))
}

/** Del análisis guardado a los campos de la pantalla. */
export function camposDeAnalisis(metodo: string, analisis: Record<string, unknown> | null, causa: string | null): CamposDeAnalisis {
  const a = analisis ?? {}
  if (metodo === 'simple') return { causa: texto(a.causa) || causa || '' }
  if (metodo === 'cinco_porques') {
    const porques = Array.isArray(a.porques) ? a.porques : []
    return { ...Object.fromEntries(porques.map((p, i) => [`porque_${i + 1}`, texto(p)])), causa_raiz: texto(a.causa_raiz) }
  }
  if (metodo === 'ishikawa') {
    const ramas = (a.ramas ?? {}) as Record<string, unknown>
    return { ...Object.fromEntries(RAMAS.map(r => [r, Array.isArray(ramas[r]) ? (ramas[r] as string[]).join('\n') : ''])),
      causa_raiz: texto(a.causa_raiz) }
  }
  return Object.fromEntries(DISCIPLINAS.map(d => [d, texto(a[d])]))
}

export function CamposDeCausa({ metodo, valores, onCambio }: {
  metodo: string; valores: CamposDeAnalisis; onCambio: (clave: string, valor: string) => void
}) {
  const t = useAppT()
  const causaRaiz = (
    <Textarea label={t('aud.causa_raiz')} rows={2} required value={valores.causa_raiz ?? ''}
      onChange={e => onCambio('causa_raiz', e.target.value)} />)
  if (metodo === 'cinco_porques') return (<>
    {PORQUES.map(i => (
      <Input key={i} label={t('aud.porque_n', { n: i })} value={valores[`porque_${i}`] ?? ''}
        onChange={e => onCambio(`porque_${i}`, e.target.value)} />))}
    {causaRaiz}
  </>)
  if (metodo === 'ishikawa') return (<>
    <div className="ui-rejilla-campos">
      {RAMAS.map(r => (
        <Textarea key={r} label={t(`aud.rama_${r}`)} rows={2} hint={t('aud.una_por_linea')} value={valores[r] ?? ''}
          onChange={e => onCambio(r, e.target.value)} />))}
    </div>
    {causaRaiz}
  </>)
  if (metodo === 'ocho_d') return (<>
    {DISCIPLINAS.map(d => (
      <Textarea key={d} label={t(`aud.${d}`)} rows={2} required={d === 'd2_problema' || d === 'd4_causa_raiz'}
        value={valores[d] ?? ''} onChange={e => onCambio(d, e.target.value)} />))}
  </>)
  return <Textarea label={t('aud.analisis_causa')} rows={3} value={valores.causa ?? ''} onChange={e => onCambio('causa', e.target.value)} />
}

/** El análisis completo, para leerlo. */
export function VistaDeCausa({ metodo, valores }: { metodo: string; valores: CamposDeAnalisis }) {
  const t = useAppT()
  const fila = (clave: string, etiqueta: string): DatoDeFicha[] =>
    (valores[clave]?.trim() ? [{ clave, etiqueta, valor: <span className="aud-texto">{valores[clave]}</span> }] : [])
  const raiz = () => fila('causa_raiz', t('aud.causa_raiz'))
  const datos = metodo === 'cinco_porques' ? [...PORQUES.flatMap(i => fila(`porque_${i}`, t('aud.porque_n', { n: i }))), ...raiz()]
    : metodo === 'ishikawa' ? [...RAMAS.flatMap(r => fila(r, t(`aud.rama_${r}`))), ...raiz()]
      : metodo === 'ocho_d' ? DISCIPLINAS.flatMap(d => fila(d, t(`aud.${d}`)))
        : fila('causa', t('aud.analisis_causa'))
  if (!datos.length) return <p className="frm-apagado">{t('aud.sin_analisis')}</p>
  return <DatosDeFicha datos={datos} />
}
