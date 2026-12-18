/**
 * PENDIENTE 90 (18-12-2026): «Aprovisionar» en la ficha del ticket. Ejecuta a mano los pasos de aprovisionamiento del
 * servicio del catálogo del que viene el ticket (`POST /sd/catalog/smart/services/{id}/provision`).
 *
 * Solo sale si la persona administra el service desk (`sd.administrar`, la misma capacidad que la ruta), el ticket viene
 * de un servicio y ese servicio tiene el aprovisionamiento activado con algún paso. La configuración se pide solo en ese
 * caso (una consulta por ficha abierta, compartida con la pantalla de Configuración › Catálogo). Antes de ejecutar se
 * confirma diciendo qué pasos se harán; al acabar, un aviso con cuántos salieron bien y cuántos con error.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Rocket } from 'lucide-react'
import { Button } from '../ui'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { sdCatalogApi } from '../../services/api'
import { extractErr } from '../../utils/helpers'

type TicketConServicio = { id: string; number: string; service_item_id?: string | null; service_item_name?: string | null }

export default function AprovisionarElTicket({ ticket, onHecho }: { ticket: TicketConServicio; onHecho?: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const puede = useAuth().puede('sd.administrar')
  const servicioId = ticket.service_item_id ?? ''
  const { data } = useQuery({
    queryKey: ['sd-aprovisionamiento', servicioId],
    queryFn: () => sdCatalogApi.provisioning(servicioId).then(r => r.data),
    enabled: puede && !!servicioId,
    staleTime: 60_000,
  })
  const pasos = data?.config.steps ?? []

  const ejecutar = useMutation({
    mutationFn: () => sdCatalogApi.provision(servicioId, ticket.id).then(r => r.data),
    onSuccess: res => {
      if (res.status === 'skipped') { toast.error(t('sd_cfg.aprov_no_activado')); return }
      const hechos = res.steps_executed ?? []
      const mal = hechos.filter(p => p.status !== 'ok').length
      const texto = t('sd_cfg.aprov_resultado', { ok: hechos.length - mal, mal })
      if (mal) toast.error(texto)
      else toast.success(texto)
      void qc.invalidateQueries({ queryKey: ['sd-ticket', ticket.id] })
      void qc.invalidateQueries({ queryKey: ['sd-tickets'] })
      onHecho?.()
    },
    onError: e => toast.error(extractErr(e, t('sd_cfg.aprov_error'))),
  })

  if (!puede || !servicioId || !data?.config.enabled || pasos.length === 0) return null

  const nombres = pasos.map(p => etiquetaCodigo(t, 'sd_cfg.aprov_paso', p.type)).join(', ')
  const confirmar = () => openConfirmGlobal({
    title: t('sd_cfg.aprov_confirmar_titulo', { numero: ticket.number }),
    message: t('sd_cfg.aprov_confirmar', { servicio: ticket.service_item_name ?? '', numero: ticket.number, pasos: nombres }),
    confirmLabel: t('sd_cfg.aprov_ejecutar'),
    onConfirm: () => ejecutar.mutate(),
  })

  return (
    <Button size="sm" variant="secondary" icon={<Rocket />} loading={ejecutar.isPending} disabled={ejecutar.isPending}
      onClick={confirmar}>{t('sd_cfg.aprov_ejecutar')}</Button>
  )
}
