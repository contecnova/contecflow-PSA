/**
 * Una pregunta del formulario para rellenar (docs/AUDITORIAS.md §10.1 y §11.2). La usan la vista previa del
 * constructor (simulada: no sube nada) y el ejecutor de auditorías (F2: evidencias de verdad en Documentos,
 * firma en pantalla, ubicación solo si el tipo la permite). La evaluación no está aquí: es la común
 * (`lib/formularios/evaluar.ts`, gemela de la del servidor).
 */
import { useRef, useState } from 'react'
import { Camera, MapPin, Paperclip, Trash2 } from 'lucide-react'
import {
  Aviso, Button, Checkbox, DateInput, FormField, GrupoDeOpciones, IconButton, Input, Segmentado, Select, Textarea,
} from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import type { PreguntaDef, Respuesta } from '../../lib/formularios/evaluar'
import { textoEn } from './comun'
import AnotarFoto from './AnotarFoto'

/** Evidencias reales (ejecutor). Sin esto, la pregunta se simula (vista previa). */
export interface EvidenciasDeCampo {
  lista: { id: string; tipo: string }[]
  subiendo?: boolean
  /** `anotada`: la foto se revisó en `AnotarFoto` y se difuminó o marcó algo (PENDIENTE 37). */
  onSubir: (fichero: File, tipo: 'foto' | 'video' | 'adjunto', opciones?: { anotada?: boolean }) => void
  onQuitar?: (id: string) => void
  urlDe: (id: string) => string
  /** F5: abrir la evidencia por el canal (enlace del externo o portal) cuando un `href` no lleva la sesión. */
  onAbrir?: (id: string) => void
  /** Para las preguntas de tipo firma: abre la firma en pantalla. */
  onFirmar?: () => void
  /** D8: la ubicación solo se pide si el tipo la exige y la empresa la permite. */
  ubicacionPermitida?: boolean
}

interface Props {
  p: PreguntaDef
  idioma: string
  valor: Respuesta | undefined
  obligatoria: boolean
  onChange: (c: Partial<Respuesta>) => void
  disabled?: boolean
  evidencias?: EvidenciasDeCampo
  /** URL de la imagen del estándar (cómo debe estar), si la pregunta la lleva. */
  urlImagen?: (documentId: string) => string
  /** F5 (docs/AUDITORIAS.md §14): traductor de fuera (portal de clientes, 8 idiomas); por defecto el del operador. */
  traducir?: (clave: string, params?: Record<string, string | number>) => string
}

export default function CampoDePregunta({ p, idioma, valor, obligatoria, onChange, disabled, evidencias, urlImagen, traducir }: Props) {
  const appT = useAppT()
  const t = traducir ?? appT
  const foto = useRef<HTMLInputElement>(null)
  const adjunto = useRef<HTMLInputElement>(null)
  // PENDIENTE 37: toda foto se revisa antes de guardarla (difuminar caras y datos de más; marcar lo importante).
  const [porAnotar, setPorAnotar] = useState<File | null>(null)
  const texto = textoEn(p.textos, idioma) || p.clave
  const ayuda = textoEn(p.ayudas ?? null, idioma) || undefined
  const v = valor?.valor
  const etiqueta = `${texto}${p.critica ? ` · ${t('frm.critica')}` : ''}`
  const opcionesSiNo = (bueno: string, malo: string) => [
    { valor: bueno, etiqueta: t(`frm.resp_${bueno}`) }, { valor: malo, etiqueta: t(`frm.resp_${malo}`) },
    ...(p.permite_na !== false ? [{ valor: 'na', etiqueta: t('frm.resp_na') }] : [])]
  const imagen = typeof p.imagen_document_id === 'string' && p.imagen_document_id && urlImagen
    ? <img className="frm-imagen-estandar" src={urlImagen(p.imagen_document_id)} alt={t('frm.imagen_estandar')} loading="lazy" />
    : null
  const elegir = (tipo: 'foto' | 'adjunto') => (tipo === 'foto' ? foto : adjunto).current?.click()
  const alElegir = (tipo: 'foto' | 'adjunto') => (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]
    e.target.value = ''
    if (!f || !evidencias) return
    if (tipo === 'foto' && f.type.startsWith('image/')) { setPorAnotar(f); return }
    evidencias.onSubir(f, tipo === 'foto' && f.type.startsWith('video/') ? 'video' : tipo)
  }
  const entradas = evidencias ? (
    <>
      <input ref={foto} type="file" hidden accept="image/*,video/*" capture="environment" aria-hidden="true" tabIndex={-1}
        onChange={alElegir('foto')} />
      <input ref={adjunto} type="file" hidden aria-hidden="true" tabIndex={-1} onChange={alElegir('adjunto')} />
      {porAnotar && (
        <AnotarFoto fichero={porAnotar} traducir={t} onClose={() => setPorAnotar(null)}
          onUsar={(foto, anotada) => { setPorAnotar(null); evidencias.onSubir(foto, 'foto', { anotada }) }} />)}
    </>) : null
  const listaDeEvidencias = evidencias && evidencias.lista.length > 0 ? (
    <ul className="frm-lista">
      {evidencias.lista.map(e => (
        <li key={e.id} className="frm-fila">
          <a href={evidencias.urlDe(e.id)} target="_blank" rel="noreferrer"
            onClick={evidencias.onAbrir ? (ev) => { ev.preventDefault(); evidencias.onAbrir?.(e.id) } : undefined}>
            {t(`frm.evidencia_${e.tipo}`)}</a>
          {evidencias.onQuitar && !disabled && (
            <IconButton variante="caja" tono="peligro" ariaLabel={t('aud.quitar_evidencia')}
              onClick={() => evidencias.onQuitar?.(e.id)}><Trash2 /></IconButton>)}
        </li>))}
    </ul>) : null
  let control: JSX.Element
  switch (p.tipo) {
    case 'instruccion':
      return <Aviso tono="info" titulo={texto}>{ayuda}{imagen}</Aviso>
    case 'ok_nok_na':
    case 'si_no_na': {
      const [bueno, malo] = p.tipo === 'ok_nok_na' ? ['ok', 'nok'] : ['si', 'no']
      control = <FormField label={etiqueta} required={obligatoria} hint={ayuda}>
        <Segmentado aria-label={texto} valor={String(v ?? '')} onChange={x => !disabled && onChange({ valor: x })}
          opciones={opcionesSiNo(bueno, malo)} />
      </FormField>
      break
    }
    case 'escala': {
      const mn = p.escala?.min ?? 1
      const mx = p.escala?.max ?? 5
      const paso = p.escala?.paso && p.escala.paso > 0 ? p.escala.paso : 1
      const valores: number[] = []
      for (let x = mn; x <= mx && valores.length <= 11; x += paso) valores.push(x)
      control = valores.length <= 11
        ? <FormField label={etiqueta} required={obligatoria} hint={ayuda}>
            <Segmentado aria-label={texto} valor={v === undefined || v === null ? '' : String(v)}
              onChange={x => !disabled && onChange({ valor: Number(x) })}
              opciones={valores.map(x => ({ valor: String(x), etiqueta: String(x) }))} />
          </FormField>
        : <Input label={etiqueta} required={obligatoria} hint={ayuda} type="number" min={mn} max={mx} step={paso} disabled={disabled}
            value={typeof v === 'number' ? v : ''} onChange={e => onChange({ valor: e.target.value === '' ? null : Number(e.target.value) })} />
      break
    }
    case 'opcion_unica':
      control = <Select label={etiqueta} required={obligatoria} hint={ayuda} value={String(v ?? '')} disabled={disabled}
        onChange={e => onChange({ valor: e.target.value || null })}
        options={(p.opciones ?? []).map(o => ({ value: o.clave, label: textoEn(o.textos, idioma) || o.clave }))} />
      break
    case 'opcion_multiple':
      control = <GrupoDeOpciones tipo="checkbox" forma="fila" leyenda={etiqueta} valor={Array.isArray(v) ? (v as string[]) : []}
        disabled={disabled} onChange={x => onChange({ valor: x })}
        opciones={(p.opciones ?? []).map(o => ({ valor: o.clave, titulo: textoEn(o.textos, idioma) || o.clave }))} />
      break
    case 'numero':
      control = <Input label={etiqueta} required={obligatoria} hint={ayuda} type="number" iconoFinal={p.unidad || undefined}
        disabled={disabled} value={typeof v === 'number' ? v : ''}
        onChange={e => onChange({ valor: e.target.value === '' ? null : Number(e.target.value) })} />
      break
    case 'texto_largo':
      control = <Textarea label={etiqueta} required={obligatoria} hint={ayuda} rows={3} value={String(v ?? '')} disabled={disabled}
        onChange={e => onChange({ valor: e.target.value })} />
      break
    case 'fecha':
      control = <DateInput label={etiqueta} required={obligatoria} title={ayuda} value={String(v ?? '')} disabled={disabled}
        onChange={e => onChange({ valor: e.target.value || null })} />
      break
    case 'muestreo': {
      const n = p.muestras && p.muestras >= 1 ? p.muestras : 1
      const lista = Array.isArray(v) ? (v as string[]) : Array.from({ length: n }, () => '')
      control = <FormField label={etiqueta} required={obligatoria} hint={ayuda}>
        <div className="frm-fila">
          {lista.map((m, i) => (
            <Segmentado key={i} aria-label={t('frm.muestra_n', { n: i + 1 })} valor={m}
              onChange={x => { if (disabled) return; const sig = [...lista]; sig[i] = x; onChange({ valor: sig }) }}
              opciones={[{ valor: 'ok', etiqueta: `${i + 1} ${t('frm.resp_ok')}` }, { valor: 'nok', etiqueta: t('frm.resp_nok') },
                { valor: 'na', etiqueta: t('frm.resp_na') }]} />))}
        </div>
      </FormField>
      break
    }
    case 'foto':
    case 'adjunto':
    case 'firma':
      if (evidencias) {
        // El valor es la lista de evidencias de la pregunta (las sube el ejecutor; la firma, como PNG).
        control = <FormField label={etiqueta} required={obligatoria} hint={ayuda}>
          <div className="frm-fila">
            {p.tipo === 'firma'
              ? <Button variant="secondary" disabled={disabled} onClick={() => evidencias.onFirmar?.()}>{t('aud.firmar')}</Button>
              : <Button variant="secondary" icon={p.tipo === 'foto' ? <Camera /> : <Paperclip />} disabled={disabled}
                  loading={evidencias.subiendo} onClick={() => elegir(p.tipo === 'foto' ? 'foto' : 'adjunto')}>
                  {t(p.tipo === 'foto' ? 'aud.hacer_foto' : 'aud.adjuntar')}</Button>}
          </div>
        </FormField>
        break
      }
      control = <Checkbox label={etiqueta} ayuda={t('frm.previa_simulada')} checked={v !== undefined && v !== null}
        onChange={m => onChange({ valor: m ? 'vista_previa' : null })} />
      break
    case 'ubicacion':
      if (evidencias) {
        const fijada = v && typeof v === 'object' && 'lat' in (v as Record<string, unknown>)
        control = <FormField label={etiqueta} required={obligatoria} hint={evidencias.ubicacionPermitida ? ayuda : t('aud.ubicacion_no_permitida')}>
          <div className="frm-fila">
            <Button variant="secondary" icon={<MapPin />} disabled={disabled || !evidencias.ubicacionPermitida}
              onClick={() => navigator.geolocation?.getCurrentPosition(
                pos => onChange({ valor: { lat: pos.coords.latitude, lon: pos.coords.longitude, precision: pos.coords.accuracy } }),
                () => onChange({ valor: null }))}>
              {fijada ? t('aud.ubicacion_registrada') : t('aud.registrar_ubicacion')}</Button>
          </div>
        </FormField>
        break
      }
      control = <Checkbox label={etiqueta} ayuda={t('frm.previa_simulada')} checked={v !== undefined && v !== null}
        onChange={m => onChange({ valor: m ? { lat: 0, lon: 0 } : null })} />
      break
    default:
      control = <Input label={etiqueta} required={obligatoria} hint={ayuda} value={String(v ?? '')} disabled={disabled}
        onChange={e => onChange({ valor: e.target.value })} />
  }
  const evidencia = p.evidencia && p.evidencia !== 'ninguna'
  return (
    <>
      {imagen}
      {control}
      {entradas}
      {(evidencia && p.evidencia === 'comentario') || (evidencias && p.tipo !== 'instruccion') ? (
        <Input label={t('frm.comentario')} value={valor?.comentario ?? ''} disabled={disabled}
          onChange={e => onChange({ comentario: e.target.value })} />) : null}
      {evidencia && p.evidencia !== 'comentario' && !evidencias && (
        <Checkbox label={t('frm.evidencia_aportada', { que: t(`frm.evidencia_${p.evidencia}`) })} checked={(valor?.evidencias ?? 0) > 0}
          ayuda={p.evidencia_solo_si_falla !== false ? t('frm.evidencia_si_falla') : undefined}
          onChange={m => onChange({ evidencias: m ? 1 : 0 })} />)}
      {evidencias && p.tipo !== 'foto' && p.tipo !== 'adjunto' && p.tipo !== 'firma' && (
        <div className="frm-fila">
          <Button variant="secondary" icon={<Camera />} disabled={disabled} loading={evidencias.subiendo}
            onClick={() => elegir('foto')}>{t('aud.hacer_foto')}</Button>
          <Button variant="secondary" icon={<Paperclip />} disabled={disabled} onClick={() => elegir('adjunto')}>
            {t('aud.adjuntar')}</Button>
          {evidencia && p.evidencia !== 'comentario' && (
            <span className="frm-apagado">{t(p.evidencia_solo_si_falla !== false ? 'aud.evidencia_si_falla' : 'aud.evidencia_exigida',
              { que: t(`frm.evidencia_${p.evidencia}`) })}</span>)}
        </div>)}
      {listaDeEvidencias}
    </>
  )
}
