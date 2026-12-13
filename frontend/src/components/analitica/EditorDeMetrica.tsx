/**
 * Crear o editar una métrica (F3, 29-11-2026; docs/MOTOR_ANALITICO.md §4). Capacidad `analitica.catalogo`.
 *
 * Declarativa: expresión de agregado sobre columnas de la entidad base (`SUM(horas)`), dimensiones
 * propias o de una entidad alcanzable n:1, grano y gráfico por defecto (lista blanca). Calculada: el id del
 * registro de métricas Python (`handler`). Se guarda en borrador; si cambia la definición de una
 * certificada, vuelve a borrador (lo decide el servidor) y hay que ensayarla y certificarla otra vez.
 */
import { useMemo, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Button, Checkbox, Input, Modal, PieDeModal, Segmentado, Select, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { CLAVES_ANALITICA, GRAFICOS, GRANOS, analiticaApi } from '../../services/api/analitica'
import type { I18n, Metrica, TipoMetrica } from '../../services/api/analitica'

const IDIOMAS = ['es', 'en', 'zh'] as const

export default function EditorDeMetrica({ metrica, onClose, onGuardada }: {
  metrica?: Metrica | null; onClose: () => void; onGuardada: (m: Metrica) => void
}) {
  const t = useAppT()
  const toast = useToast()
  const nueva = !metrica
  const [clave, setClave] = useState(metrica?.clave ?? '')
  const [tipo, setTipo] = useState<TipoMetrica>(metrica?.tipo ?? 'declarativa')
  const [etiqueta, setEtiqueta] = useState<I18n>(metrica?.etiqueta_i18n ?? {})
  const [descripcion, setDescripcion] = useState<I18n>(metrica?.descripcion_i18n ?? {})
  const [categoria, setCategoria] = useState(metrica?.categoria ?? '')
  const [entidad, setEntidad] = useState(metrica?.entidad_base ?? '')
  const [expresion, setExpresion] = useState(metrica?.expresion ?? '')
  const [dimensiones, setDimensiones] = useState<string[]>(metrica?.dimensiones ?? [])
  const [grano, setGrano] = useState(metrica?.grano ?? '')
  const [grafico, setGrafico] = useState(metrica?.grafico_defecto ?? '')
  const [handler, setHandler] = useState(metrica?.handler ?? '')
  const [tocado, setTocado] = useState(false)
  const { data: entidades = [] } = useQuery({ queryKey: CLAVES_ANALITICA.entidades, queryFn: analiticaApi.entidades })
  const { data: relaciones = [] } = useQuery({ queryKey: CLAVES_ANALITICA.relaciones, queryFn: analiticaApi.relaciones })

  // Dimensiones posibles: columnas visibles de la entidad base y, a un salto n:1, las de su destino.
  const posibles = useMemo(() => {
    const base = entidades.find(e => e.clave === entidad)
    if (!base) return []
    const propias = (base.columnas ?? []).filter(c => c.visible).map(c => c.columna)
    const alcanzables = relaciones.filter(r => r.activa && r.origen === entidad && r.destino).flatMap(r => {
      const destino = entidades.find(e => e.clave === r.destino)
      return (destino?.columnas ?? []).filter(c => c.visible).map(c => `${r.destino}.${c.columna}`)
    })
    return [...new Set([...propias, ...alcanzables, ...dimensiones])]
  }, [entidades, relaciones, entidad, dimensiones])

  const cambia = <T,>(set: (v: T) => void) => (v: T) => { set(v); setTocado(true) }
  const guardar = useMutation({
    mutationFn: () => {
      const datos: Record<string, unknown> = {
        tipo, etiqueta_i18n: etiqueta, descripcion_i18n: descripcion, categoria: categoria || null,
        grano: grano || null, grafico_defecto: grafico || null,
        ...(tipo === 'declarativa'
          ? { entidad_base: entidad || null, expresion, dimensiones }
          : { handler: handler || null, dimensiones }),
      }
      return nueva ? analiticaApi.crearMetrica({ clave, ...datos }) : analiticaApi.editarMetrica(metrica?.clave ?? '', datos)
    },
    onSuccess: m => { toast.success(t(nueva ? 'analitica.metrica_creada' : 'analitica.metrica_guardada')); onGuardada(m) },
    onError: e => toast.error(extractErr(e)),
  })
  const valida = (!nueva || clave.trim()) && etiqueta.es?.trim()
    && (tipo === 'calculada' ? handler.trim() : entidad && expresion.trim())

  return (
    <Modal open size="lg" title={nueva ? t('analitica.metrica_nueva') : t('analitica.metrica_editar', { clave: metrica?.clave ?? '' })}
      subtitle={t('analitica.metrica_editor_ayuda')} onClose={onClose} cambiosSinGuardar={tocado}>
      <div className="u-stack-12">
        <div className="ui-rejilla-campos">
          <Input label={t('analitica.clave')} value={clave} disabled={!nueva} required inputClassName="u-mono"
            hint={t('analitica.clave_ayuda')} onChange={e => cambia(setClave)(e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, '_'))} />
          <Input label={t('analitica.categoria')} value={categoria} onChange={e => cambia(setCategoria)(e.target.value)} />
        </div>
        <Segmentado aria-label={t('analitica.tipo')} valor={tipo} onChange={v => cambia(setTipo)(v as TipoMetrica)}
          opciones={(['declarativa', 'calculada'] as const).map(v => ({ valor: v, etiqueta: t(`analitica.tipo_${v}`) }))} />
        <div className="ui-rejilla-campos">
          {IDIOMAS.map(l => (
            <Input key={l} label={t(`analitica.etiqueta_${l}`)} value={etiqueta[l] ?? ''} required={l === 'es'}
              onChange={e => cambia(setEtiqueta)({ ...etiqueta, [l]: e.target.value })} />
          ))}
        </div>
        {IDIOMAS.map(l => (
          <Textarea key={l} label={t(`analitica.descripcion_${l}`)} rows={2} value={descripcion[l] ?? ''}
            onChange={e => cambia(setDescripcion)({ ...descripcion, [l]: e.target.value })} />
        ))}
        {tipo === 'declarativa' ? (
          <>
            <Select label={t('analitica.entidad_base')} value={entidad} required
              onChange={e => { cambia(setEntidad)(e.target.value); setDimensiones([]) }}
              options={[{ value: '', label: t('analitica.elige_entidad') }, ...entidades.map(e => ({ value: e.clave, label: e.etiqueta || e.clave }))]} />
            <Textarea label={t('analitica.expresion')} rows={2} value={expresion} required inputClassName="u-mono"
              hint={t('analitica.expresion_ayuda')} onChange={e => cambia(setExpresion)(e.target.value)} />
          </>
        ) : (
          <Input label={t('analitica.handler')} value={handler} required inputClassName="u-mono" hint={t('analitica.handler_ayuda')}
            onChange={e => cambia(setHandler)(e.target.value)} />
        )}
        {posibles.length > 0 && (
          <fieldset className="ds-grupo-opciones u-stack-6">
            <legend>{t('analitica.dimensiones')}</legend>
            <div className="u-wrap-10">
              {posibles.map(d => (
                <Checkbox key={d} label={d} checked={dimensiones.includes(d)}
                  onChange={v => cambia(setDimensiones)(v ? [...dimensiones, d] : dimensiones.filter(x => x !== d))} />
              ))}
            </div>
          </fieldset>
        )}
        <div className="ui-rejilla-campos">
          <Select label={t('analitica.grano')} value={grano} onChange={e => cambia(setGrano)(e.target.value)}
            options={[{ value: '', label: t('analitica.sin_grano') }, ...GRANOS.map(g => ({ value: g, label: t(`analitica.grano_${g}`) }))]} />
          <Select label={t('analitica.grafico_defecto')} value={grafico} onChange={e => cambia(setGrafico)(e.target.value)}
            options={[{ value: '', label: t('analitica.grafico_auto') }, ...GRAFICOS.map(g => ({ value: g, label: t(`analitica.grafico_${g}`) }))]} />
        </div>
        <PieDeModal>
          <Button disabled={!valida} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('analitica.guardar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('analitica.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
