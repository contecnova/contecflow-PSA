/** Tarifas por hora pactadas con el proveedor: alta y baja. No se editan (el coste de lo ya imputado sale de ellas): se da de alta otra. */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Coins, Plus, Trash2 } from 'lucide-react'
import { enterpriseSubsApi } from '../../services/api'
import type { SubTarifa, Subcontratista } from '../../services/api/tipos-alm'
import { Button, Card, EmptyState, IconButton, Input, Modal, PieDeModal, Select, Table, useErroresDeCampo } from '../../components/ui'
import DateInput from '../../components/ui/DateInput'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { useOrgSettings } from '../../hooks/useOrgSettings'
import { extractErr, fmtDate } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { numeroONull } from './logica'
import { usePermisosDeProveedores } from './comunes'

export default function TarifasDelTercero({ sub }: { sub: Subcontratista }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const fmtMoneda = useFormatoMoneda()
  const { gestionar } = usePermisosDeProveedores()
  const [creando, setCreando] = useState(false)
  const borrar = (r: SubTarifa) => openConfirmGlobal({
    message: t('prov88.confirmar_borrar_tarifa', { tarifa: r.description || '—' }), danger: true,
    onConfirm: async () => {
      try { await enterpriseSubsApi.deleteRate(sub.id, r.id); await qc.invalidateQueries({ queryKey: ['subcontractors'] }) }
      catch (e) { toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) }
    },
  })
  const tarifas = sub.rates || []
  return (
    <Card className="prv-bloque prv-mt">
      <div className="prv-cabecera-item">
        <div className="prv-bloque-titulo"><Coins size={16} aria-hidden />{t('prov88.tarifas_por_hora')}</div>
        {gestionar && <Button size="sm" icon={<Plus />} onClick={() => setCreando(true)}>{t('prov88.nueva_tarifa')}</Button>}
      </div>
      {tarifas.length === 0 ? <EmptyState compacto title={t('externos.sin_tarifas')} /> : (
        <Table data={tarifas} columns={[
          { key: 'description', label: t('subcontractors.descripcion'), render: (_v, r) => r.description || '—' },
          { key: 'cost_rate', label: t('prov88.coste_hora'), render: (_v, r) => (r.cost_rate != null ? fmtMoneda(r.cost_rate, { moneda: r.currency }) : '—') },
          { key: 'sell_rate', label: t('prov88.venta_hora'), render: (_v, r) => (r.sell_rate != null ? fmtMoneda(r.sell_rate, { moneda: r.currency }) : '—') },
          { key: 'valid_from', label: t('prov88.vigencia'), render: (_v, r) => (r.valid_from || r.valid_until ? `${fmtDate(r.valid_from)} – ${fmtDate(r.valid_until)}` : t('prov88.siempre')) },
          ...(gestionar ? [{ key: 'acciones', label: <span className="u-sr-only">{t('subcontractors.col_acciones')}</span>, render: (_v: unknown, r: SubTarifa) => (
            <IconButton variante="caja" tono="peligro" ariaLabel={t('prov88.borrar_tarifa', { tarifa: r.description || '—' })} onClick={() => borrar(r)}><Trash2 aria-hidden /></IconButton>) }] : []),
        ]} />
      )}
      {creando && <NuevaTarifa sub={sub} onClose={() => setCreando(false)} />}
    </Card>
  )
}

function NuevaTarifa({ sub, onClose }: { sub: Subcontratista; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const { currency, currencies } = useOrgSettings()
  const [f, setF] = useState({ description: '', cost_rate: '', sell_rate: '', currency: sub.currency || currency, valid_from: '', valid_until: '' })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => { campos.limpiar(k); setF(x => ({ ...x, [k]: e.target.value })) }
  const guardar = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: () => enterpriseSubsApi.createRate(sub.id, {
      description: f.description.trim(), cost_rate: numeroONull(f.cost_rate), sell_rate: numeroONull(f.sell_rate), currency: f.currency,
      valid_from: f.valid_from || null, valid_until: f.valid_until || null,
    }),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ['subcontractors'] }); onClose() },
    onError: e => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })
  return (
    <Modal open size="sm" title={t('prov88.nueva_tarifa')} onClose={onClose}>
      <div className="ui-rejilla-campos">
        <Input className="ui-rejilla-campos__ancho" label={t('subcontractors.descripcion')} required value={f.description} onChange={set('description')} error={campos.de('description')} />
        <Input label={t('prov88.coste_hora')} required type="number" min="0" step="0.01" value={f.cost_rate} onChange={set('cost_rate')} error={campos.de('cost_rate')} />
        <Input label={t('prov88.venta_hora')} type="number" min="0" step="0.01" value={f.sell_rate} onChange={set('sell_rate')} error={campos.de('sell_rate')} />
        <Select label={t('subcontractors.moneda')} placeholder={false} value={f.currency} onChange={set('currency')} options={currencies.map(c => ({ value: c, label: c }))} />
        <DateInput label={t('prov88.vigente_desde')} value={f.valid_from} onChange={set('valid_from')} />
        <DateInput label={t('prov88.vigente_hasta')} value={f.valid_until} onChange={set('valid_until')} />
      </div>
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button loading={guardar.isPending} disabled={!f.description.trim() || !f.cost_rate} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
      </PieDeModal>
    </Modal>
  )
}
