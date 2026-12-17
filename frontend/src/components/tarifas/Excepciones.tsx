/**
 * Excepciones de una tabla de tarifas (PENDIENTE 88): el precio pactado con un cliente o para un proyecto. Mandan sobre
 * la tabla al facturar. No se editan: se quita la que no vale y se añade la nueva, que es lo que admite el servidor.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Handshake, Plus, Trash2 } from 'lucide-react'
import { Button, Card, ClientSelect, DateInput, IconButton, Input, Modal, PieDeModal, ProjectSelect, Segmentado, Tabla } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { extractErr, fmtDate } from '../../utils/helpers'
import { rateCardsApi } from '../../services/api'
import type { TarifaExcepcion } from '../../services/api/tipos-finanzas'

function NuevaExcepcion({ tablaId, onClose }: { tablaId: string; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const moneda = useFormatoMoneda()
  const [para, setPara] = useState<'cliente' | 'proyecto'>('cliente')
  const [d, setD] = useState({ id: '', role_label: '', billing_rate: '', valid_from: '', valid_to: '', notes: '' })
  const set = (c: Partial<typeof d>) => setD(x => ({ ...x, ...c }))
  const crear = useMutation({
    mutationFn: () => rateCardsApi.addOverride(tablaId, { [para === 'cliente' ? 'client_id' : 'project_id']: d.id, role_label: d.role_label.trim(),
      billing_rate: Number(d.billing_rate), valid_from: d.valid_from || null, valid_to: d.valid_to || null, notes: d.notes || null }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['rate-card'] }); toast.success(t('tarifas_ui.excepcion_anadida')); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  const fechasMal = !!d.valid_from && !!d.valid_to && d.valid_to < d.valid_from
  return (
    <Modal open title={t('tarifas_ui.nueva_excepcion')} subtitle={t('tarifas_ui.excepciones_ayuda')} onClose={onClose}>
      <div className="u-stack-14">
        <Segmentado aria-label={t('tarifas_ui.excepcion_para')} valor={para} onChange={v => { setPara(v as typeof para); set({ id: '' }) }} opciones={[
          { valor: 'cliente', etiqueta: t('tarifas_ui.un_cliente') }, { valor: 'proyecto', etiqueta: t('tarifas_ui.un_proyecto') }]} />
        {para === 'cliente'
          ? <ClientSelect label={t('tarifas_ui.un_cliente')} value={d.id} onChange={id => set({ id })} required />
          : <ProjectSelect label={t('tarifas_ui.un_proyecto')} value={d.id} onChange={id => set({ id })} required />}
        <div className="ui-rejilla-campos">
          <Input label={t('tarifas_ui.rol_perfil_req')} value={d.role_label} maxLength={120} onChange={e => set({ role_label: e.target.value })} />
          <Input label={t('tarifas_ui.facturacion_moneda', { moneda: moneda.simbolo })} type="number" min={0} value={d.billing_rate}
            onChange={e => set({ billing_rate: e.target.value })} />
          <DateInput label={t('ratecards.valido_desde')} value={d.valid_from} onChange={e => set({ valid_from: e.target.value })} />
          <DateInput label={t('ratecards.valido_hasta')} value={d.valid_to} error={fechasMal ? t('tarifas_ui.fin_posterior') : undefined}
            onChange={e => set({ valid_to: e.target.value })} />
          <Input className="ui-rejilla-campos__ancho" label={t('tarifas_ui.notas')} value={d.notes} onChange={e => set({ notes: e.target.value })} />
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button icon={<Plus />} loading={crear.isPending} onClick={() => crear.mutate()}
            disabled={!d.id || !d.role_label.trim() || d.billing_rate === '' || Number(d.billing_rate) < 0 || fechasMal}>{t('tarifas_ui.anadir')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export default function Excepciones({ tablaId, filas }: { tablaId: string; filas: TarifaExcepcion[] }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const moneda = useFormatoMoneda()
  const [nueva, setNueva] = useState(false)
  const quitar = useMutation({
    mutationFn: (id: string) => rateCardsApi.deleteOverride(tablaId, id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['rate-card'] }); toast.success(t('tarifas_ui.excepcion_quitada')) },
    onError: e => toast.error(extractErr(e)),
  })
  const pedirQuitar = async (x: TarifaExcepcion) => {
    if (await confirmar({ message: t('tarifas_ui.quitar_excepcion_confirm', { rol: x.role_label, para: x.project_name ?? x.client_name ?? '' }), danger: true })) quitar.mutate(x.id)
  }
  return (
    <Card>
      <div className="u-stack-12">
        <div className="u-row-between">
          <div><strong>{t('tarifas_ui.excepciones')}</strong><p className="u-text2-sm">{t('tarifas_ui.excepciones_ayuda')}</p></div>
          <Button size="sm" variant="secondary" icon={<Plus />} onClick={() => setNueva(true)}>{t('tarifas_ui.nueva_excepcion')}</Button>
        </div>
        <Tabla<TarifaExcepcion> etiqueta={t('tarifas_ui.excepciones')} filas={filas} densidad="compacta"
          vacio={{ icono: <Handshake />, titulo: t('tarifas_ui.sin_excepciones') }}
          columnas={[
            { key: 'para', label: t('tarifas_ui.excepcion_para'), cabeceraDeFila: true, render: (_v, x) => (x.project_id
              ? <EnlaceAFicha tipo="proyecto" id={x.project_id} nombre={x.project_name} />
              : <EnlaceAFicha tipo="cliente" id={x.client_id} nombre={x.client_name} />) },
            { key: 'role_label', label: t('tarifas_ui.rol_perfil') },
            { key: 'billing_rate', label: t('tarifas_ui.col_facturacion'), alinear: 'derecha', render: (_v, x) => `${moneda(x.billing_rate)}/h` },
            { key: 'vigencia', label: t('tarifas_ui.col_vigencia'), render: (_v, x) => (x.valid_from || x.valid_to
              ? `${x.valid_from ? fmtDate(x.valid_from) : t('tarifas_ui.sin_inicio')} – ${x.valid_to ? fmtDate(x.valid_to) : t('tarifas_ui.sin_fin')}` : '—') },
            { key: 'notes', label: t('tarifas_ui.notas'), render: (_v, x) => x.notes || '—' },
            { key: 'quitar', label: <span className="u-sr-only">{t('common.delete')}</span>, sortable: false, render: (_v, x) => (
              <IconButton variante="caja" tono="peligro" ariaLabel={t('tarifas_ui.quitar_excepcion')} onClick={() => { void pedirQuitar(x) }}><Trash2 /></IconButton>) },
          ]} />
      </div>
      {nueva && <NuevaExcepcion tablaId={tablaId} onClose={() => setNueva(false)} />}
    </Card>
  )
}
