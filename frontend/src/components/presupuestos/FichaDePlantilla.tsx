/** Ficha de una plantilla de presupuesto: nombre, ámbito y partidas (concepto, tipo e importe), que se editan aquí mismo. */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Trash2 } from 'lucide-react'
import { presupuestosApi } from '../../services/api'
import type { Partida, PlantillaDePresupuesto } from '../../services/api'
import { Button, EmptyState, IconButton, Input, Modal, PieDeModal, Select, TablaSimple } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { modoDe } from './FormularioDePartida'
import { AMBITOS } from './FormularioDePresupuesto'

/** El número que se edita según cómo se calcula la partida; persona y vacante se valoran al usar la plantilla. */
const CAMPO_DEL_MODO = { importe: 'importe', conductor: 'precio_unitario', horas: 'horas', persona: null, vacante: null } as const

export default function FichaDePlantilla({ plantilla, onClose }: { plantilla: PlantillaDePresupuesto; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [f, setF] = useState({ nombre: plantilla.nombre, ambito: plantilla.ambito ?? '', tipo_proyecto: plantilla.tipo_proyecto ?? '' })
  const [partidas, setPartidas] = useState<Partial<Partida>[]>(plantilla.partidas)
  const cambiar = (i: number, cambio: Partial<Partida>) => setPartidas(v => v.map((x, j) => (j === i ? { ...x, ...cambio } : x)))
  const { mutate: guardar, isPending } = useMutation({
    mutationFn: () => presupuestosApi.guardarPlantilla({ nombre: f.nombre, ambito: f.ambito || null, tipo_proyecto: f.tipo_proyecto || null, partidas }, plantilla.id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['presupuestos', 'plantillas'] })
      toast.success(t('presup88.plantilla_guardada'))
      onClose()
    },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  return (
    <Modal open size="lg" onClose={onClose} title={plantilla.nombre}>
      <div className="u-stack-14">
        <div className="ui-rejilla-campos">
          <Input label={t('pres.plantilla_nombre')} value={f.nombre} onChange={e => setF(v => ({ ...v, nombre: e.target.value }))} />
          <Select label={t('pres.ambito')} placeholder={false} value={f.ambito} onChange={e => setF(v => ({ ...v, ambito: e.target.value as typeof f.ambito }))}>
            <option value="">{t('presup88.sin_ambito')}</option>
            {AMBITOS.map(a => <option key={a} value={a}>{t(`pres.ambito_${a}`)}</option>)}
          </Select>
          <Input label={t('pres.tipo_proyecto')} value={f.tipo_proyecto} onChange={e => setF(v => ({ ...v, tipo_proyecto: e.target.value }))} />
        </div>
        {partidas.length === 0 ? <EmptyState compacto title={t('pres.sin_partidas')} /> : (
          <TablaSimple claseTabla="responsive-stack u-table">
            <thead><tr>
              <th>{t('pres.descripcion')}</th><th>{t('pres.tipo')}</th><th>{t('presup88.valor')}</th>
              <th><span className="u-sr-only">{t('pres.acciones')}</span></th>
            </tr></thead>
            <tbody>{partidas.map((x, i) => {
              const modo = modoDe(x)
              const campo = CAMPO_DEL_MODO[modo]
              const etiqueta = modo === 'horas' ? t('presup88.horas') : modo === 'conductor' ? t('presup88.unidades_precio', { n: x.unidades ?? 0 }) : t('presup88.valor')
              return (
                <tr key={i}>
                  <td data-label={t('pres.descripcion')}>
                    <Input aria-label={t('pres.descripcion')} value={x.descripcion ?? ''} onChange={e => cambiar(i, { descripcion: e.target.value })} />
                  </td>
                  <td data-label={t('pres.tipo')}>{t(`pres.tipo_${x.tipo}`, x.tipo ?? '')}</td>
                  <td data-label={etiqueta}>{campo
                    ? <Input aria-label={etiqueta} type="number" min={0} step="any" value={String(x[campo] ?? '')} onChange={e => cambiar(i, { [campo]: e.target.value === '' ? null : Number(e.target.value) })}
                        hint={modo === 'importe' ? undefined : etiqueta} />
                    : <span className="u-text3-sm">{t('presup88.se_calcula')}</span>}</td>
                  <td><IconButton variante="caja" tono="peligro" ariaLabel={t('presup88.quitar_partida', { nombre: x.descripcion ?? '' })}
                    onClick={() => setPartidas(v => v.filter((_, j) => j !== i))}><Trash2 /></IconButton></td>
                </tr>
              )
            })}</tbody>
          </TablaSimple>
        )}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('pres.cancelar')}</Button>
          <Button loading={isPending} disabled={!f.nombre.trim() || partidas.some(x => !x.descripcion?.trim())} onClick={() => guardar()}>{t('pres.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
