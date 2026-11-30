/**
 * Vista previa del formulario (docs/AUDITORIAS.md §10.3): se rellena como lo haría el auditor y se
 * evalúa al momento con `lib/formularios/evaluar.ts` (la gemela de la evaluación del servidor):
 * visibilidad, obligatorias, nota por sección y total, semáforo, críticas y hallazgos propuestos.
 * «Comprobar en el servidor» manda las mismas respuestas a `/formularios/versiones/{id}/evaluar`
 * y avisa si algo no coincide (solo con el contenido guardado). No se guarda nada.
 */
import { useMemo, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, ClipboardCheck, Gauge, RotateCcw, ServerCog } from 'lucide-react'
import {
  Aviso, Button, Card, Checkbox, DateInput, EmptyState, FormField, GrupoDeOpciones, Input, KpiCard, Segmentado, Select,
  StatusBadge, Textarea,
} from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { evaluar } from '../../lib/formularios/evaluar'
import type { Definicion, PreguntaDef, Respuesta, Respuestas } from '../../lib/formularios/evaluar'
import { frmApi } from '../../services/api/formularios'
import type { CatalogoFrm } from '../../services/api/formularios'
import { textoEn } from './comun'

interface Props {
  definicion: Definicion
  idiomas: string[]
  idiomaInicial: string
  catalogo: CatalogoFrm | undefined
  /** Versión guardada (para comprobar en el servidor); sin ella, solo en el navegador. */
  versionId?: string
  /** Hay cambios sin guardar: el servidor evaluaría otra cosa. */
  sinGuardar?: boolean
}

export default function VistaPrevia({ definicion, idiomas, idiomaInicial, catalogo, versionId, sinGuardar }: Props) {
  const t = useAppT()
  const toast = useToast()
  const [idioma, setIdioma] = useState(idiomas.includes(idiomaInicial) ? idiomaInicial : 'es')
  const [nivel, setNivel] = useState('')
  const [respuestas, setRespuestas] = useState<Respuestas>({})
  const opciones = nivel ? { nivel_lpa: Number(nivel) } : {}
  const r = useMemo(() => evaluar(definicion, respuestas, opciones), [definicion, respuestas, nivel])  // eslint-disable-line react-hooks/exhaustive-deps
  const responder = (clave: string, cambio: Partial<Respuesta>) =>
    setRespuestas(x => ({ ...x, [clave]: { ...((x[clave] as Respuesta) ?? {}), ...cambio } }))
  const servidor = useMutation({
    mutationFn: () => frmApi.evaluar(versionId as string, respuestas, opciones),
    onSuccess: s => {
      const iguales = s.nota === r.nota && s.semaforo === r.semaforo && s.errores === r.errores
        && s.hallazgos_propuestos.length === r.hallazgos_propuestos.length
      if (iguales) toast.success(t('frm.previa_coincide'))
      else toast.error(t('frm.previa_no_coincide'))
    },
    onError: e => toast.error(extractErr(e)),
  })
  const hayNiveles = definicion.secciones.some(s => s.preguntas.some(p => (p.niveles_lpa ?? []).length > 0))
  const secciones = definicion.secciones.filter(s => r.secciones[s.clave]?.visible)
  return (
    <div className="u-stack-16">
      <div className="frm-fila">
        <Segmentado aria-label={t('frm.idioma_previa')} valor={idioma} onChange={setIdioma}
          opciones={idiomas.map(i => ({ valor: i, etiqueta: i.toUpperCase() }))} />
        {hayNiveles && (
          <Select suelto aria-label={t('frm.nivel_lpa')} value={nivel} placeholder={t('frm.todos_los_niveles')}
            onChange={e => setNivel(e.target.value)}
            options={(catalogo?.niveles_lpa ?? []).map(n => ({ value: String(n.nivel), label: `${n.nivel} · ${textoEn(n.nombres, idioma)}` }))} />)}
        <Button variant="secondary" icon={<RotateCcw />} onClick={() => setRespuestas({})}>{t('frm.previa_vaciar')}</Button>
        {versionId && (
          <Button variant="secondary" icon={<ServerCog />} loading={servidor.isPending} disabled={sinGuardar}
            title={sinGuardar ? t('frm.previa_guarda_antes') : undefined} onClick={() => servidor.mutate()}>
            {t('frm.previa_servidor')}</Button>)}
      </div>
      <div className="ds-grid-stats">
        <KpiCard icon={<Gauge />} label={t('frm.nota')} value={r.nota === null ? '—' : `${r.nota}`}
          danger={r.semaforo === 'rojo'} warning={r.semaforo === 'ambar'} accent={r.semaforo === 'verde'} />
        <KpiCard icon={<ClipboardCheck />} label={t('frm.progreso')} value={`${r.progreso.respondidas}/${r.progreso.total}`} />
        <KpiCard icon={<AlertTriangle />} label={t('frm.errores')} value={r.errores} warning={r.errores > 0} />
        <KpiCard icon={<CheckCircle2 />} label={t('frm.semaforo')} value={r.semaforo ? t(`frm.semaforo_${r.semaforo}`) : '—'}
          sub={r.critica_fallada ? t('frm.critica_fallada') : undefined} danger={r.critica_fallada} />
      </div>
      {secciones.length === 0 && <EmptyState compacto icon={<ClipboardCheck />} title={t('frm.previa_vacia')} />}
      {secciones.map(s => {
        const estado = r.secciones[s.clave]
        return (
          <Card key={s.clave}>
            <div className="u-row-between">
              <strong>{textoEn(s.titulos, idioma) || s.clave}</strong>
              {estado?.nota !== null && estado?.nota !== undefined && (
                <StatusBadge kind="neutral" caps={false}>{t('frm.nota_seccion', { nota: estado.nota })}</StatusBadge>)}
            </div>
            {s.descripciones && <p className="frm-apagado">{textoEn(s.descripciones, idioma)}</p>}
            {s.preguntas.filter(p => r.preguntas[p.clave]?.visible).map(p => (
              <div key={p.clave} className="frm-previa__pregunta">
                <Pregunta p={p} idioma={idioma} valor={respuestas[p.clave] as Respuesta | undefined}
                  obligatoria={r.preguntas[p.clave].obligatoria} onChange={c => responder(p.clave, c)} />
                {r.preguntas[p.clave].errores.length > 0 && (
                  <span className="frm-previa__fallo">{r.preguntas[p.clave].errores.map(e => t(`frm.error_${e}`)).join(' · ')}</span>)}
              </div>
            ))}
          </Card>
        )
      })}
      {r.hallazgos_propuestos.length > 0 && (
        <Aviso tono="aviso" titulo={t('frm.hallazgos_propuestos', { n: r.hallazgos_propuestos.length })}>
          <ul className="frm-lista">
            {r.hallazgos_propuestos.map(h => (
              <li key={h.pregunta}>{h.pregunta} · {t(`frm.clasif_${h.clasificacion}`)}{h.critica ? ` · ${t('frm.critica')}` : ''}
                {h.muestras.length > 0 ? ` · ${t('frm.muestras_falladas', { n: h.muestras.map(m => m + 1).join(', ') })}` : ''}</li>))}
          </ul>
        </Aviso>)}
    </div>
  )
}

function Pregunta({ p, idioma, valor, obligatoria, onChange }: {
  p: PreguntaDef; idioma: string; valor: Respuesta | undefined; obligatoria: boolean; onChange: (c: Partial<Respuesta>) => void
}) {
  const t = useAppT()
  const texto = textoEn(p.textos, idioma) || p.clave
  const ayuda = textoEn(p.ayudas ?? null, idioma) || undefined
  const v = valor?.valor
  const etiqueta = `${texto}${p.critica ? ` · ${t('frm.critica')}` : ''}`
  const opcionesSiNo = (bueno: string, malo: string) => [
    { valor: bueno, etiqueta: t(`frm.resp_${bueno}`) }, { valor: malo, etiqueta: t(`frm.resp_${malo}`) },
    ...(p.permite_na !== false ? [{ valor: 'na', etiqueta: t('frm.resp_na') }] : [])]
  let control: JSX.Element
  switch (p.tipo) {
    case 'instruccion':
      return <Aviso tono="info" titulo={texto}>{ayuda}</Aviso>
    case 'ok_nok_na':
    case 'si_no_na': {
      const [bueno, malo] = p.tipo === 'ok_nok_na' ? ['ok', 'nok'] : ['si', 'no']
      control = <FormField label={etiqueta} required={obligatoria} hint={ayuda}>
        <Segmentado aria-label={texto} valor={String(v ?? '')} onChange={x => onChange({ valor: x })} opciones={opcionesSiNo(bueno, malo)} />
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
            <Segmentado aria-label={texto} valor={v === undefined || v === null ? '' : String(v)} onChange={x => onChange({ valor: Number(x) })}
              opciones={valores.map(x => ({ valor: String(x), etiqueta: String(x) }))} />
          </FormField>
        : <Input label={etiqueta} required={obligatoria} hint={ayuda} type="number" min={mn} max={mx} step={paso}
            value={typeof v === 'number' ? v : ''} onChange={e => onChange({ valor: e.target.value === '' ? null : Number(e.target.value) })} />
      break
    }
    case 'opcion_unica':
      control = <Select label={etiqueta} required={obligatoria} hint={ayuda} value={String(v ?? '')}
        onChange={e => onChange({ valor: e.target.value || null })}
        options={(p.opciones ?? []).map(o => ({ value: o.clave, label: textoEn(o.textos, idioma) || o.clave }))} />
      break
    case 'opcion_multiple':
      control = <GrupoDeOpciones tipo="checkbox" forma="fila" leyenda={etiqueta} valor={Array.isArray(v) ? (v as string[]) : []}
        onChange={x => onChange({ valor: x })}
        opciones={(p.opciones ?? []).map(o => ({ valor: o.clave, titulo: textoEn(o.textos, idioma) || o.clave }))} />
      break
    case 'numero':
      control = <Input label={etiqueta} required={obligatoria} hint={ayuda} type="number" iconoFinal={p.unidad || undefined}
        value={typeof v === 'number' ? v : ''} onChange={e => onChange({ valor: e.target.value === '' ? null : Number(e.target.value) })} />
      break
    case 'texto_largo':
      control = <Textarea label={etiqueta} required={obligatoria} hint={ayuda} rows={3} value={String(v ?? '')}
        onChange={e => onChange({ valor: e.target.value })} />
      break
    case 'fecha':
      control = <DateInput label={etiqueta} required={obligatoria} title={ayuda} value={String(v ?? '')}
        onChange={e => onChange({ valor: e.target.value || null })} />
      break
    case 'muestreo': {
      const n = p.muestras && p.muestras >= 1 ? p.muestras : 1
      const lista = Array.isArray(v) ? (v as string[]) : Array.from({ length: n }, () => '')
      control = <FormField label={etiqueta} required={obligatoria} hint={ayuda}>
        <div className="frm-fila">
          {lista.map((m, i) => (
            <Segmentado key={i} aria-label={t('frm.muestra_n', { n: i + 1 })} valor={m}
              onChange={x => { const sig = [...lista]; sig[i] = x; onChange({ valor: sig }) }}
              opciones={[{ valor: 'ok', etiqueta: `${i + 1} ${t('frm.resp_ok')}` }, { valor: 'nok', etiqueta: t('frm.resp_nok') },
                { valor: 'na', etiqueta: t('frm.resp_na') }]} />))}
        </div>
      </FormField>
      break
    }
    case 'foto':
    case 'adjunto':
    case 'firma':
    case 'ubicacion':
      control = <Checkbox label={etiqueta} ayuda={t('frm.previa_simulada')} checked={v !== undefined && v !== null}
        onChange={m => onChange({ valor: m ? (p.tipo === 'ubicacion' ? { lat: 0, lon: 0 } : 'vista_previa') : null })} />
      break
    default:
      control = <Input label={etiqueta} required={obligatoria} hint={ayuda} value={String(v ?? '')}
        onChange={e => onChange({ valor: e.target.value })} />
  }
  const evidencia = p.evidencia && p.evidencia !== 'ninguna'
  return (
    <>
      {control}
      {evidencia && p.evidencia === 'comentario' && (
        <Input label={t('frm.comentario')} value={valor?.comentario ?? ''} onChange={e => onChange({ comentario: e.target.value })} />)}
      {evidencia && p.evidencia !== 'comentario' && (
        <Checkbox label={t('frm.evidencia_aportada', { que: t(`frm.evidencia_${p.evidencia}`) })} checked={(valor?.evidencias ?? 0) > 0}
          ayuda={p.evidencia_solo_si_falla !== false ? t('frm.evidencia_si_falla') : undefined}
          onChange={m => onChange({ evidencias: m ? 1 : 0 })} />)}
    </>
  )
}
