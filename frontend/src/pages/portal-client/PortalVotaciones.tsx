/**
 * Votación de peticiones (PENDIENTE 76, bloque 4; docs/portal/PORTAL_DE_VALOR.md §9): las peticiones de los proyectos
 * de la empresa del cliente, con sus votos. Cada usuario pone o quita su voto (uno por petición); los votos suben el
 * peso de la petición en las «necesidades de producto» del FDE y, cuando se entrega, avisan a quien votó.
 * Al pulsar una fila se abre su ficha (14-12-2026): explicación entera, justificación, área, prioridad, respuesta del
 * equipo y entrega estimada; horas y coste solo si la petición es tuya.
 */
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ThumbsUp, Vote } from 'lucide-react'
import { Buscador, Button, StatusBadge, Tabla } from '../../components/ui'
import type { StatusBadgeKind } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { fmtDate } from '../../utils/helpers'
import { useErrorDelPortal, useLang } from './portalClientContext'
import { PortalPageHeader } from './PortalUI'
import { FichaDePeticion } from './FichaDePeticion'
import { CLAVES_PV, portalValorApi } from './portalValorApi'
import type { Votacion } from './portalValorApi'

const TONO: Record<string, StatusBadgeKind> = { new: 'neutral', reviewing: 'info', estimated: 'info', approved: 'accent', in_development: 'warning', done: 'success' }

function useVotar() {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  return useMutation({
    mutationFn: (codigo: string) => portalValorApi.votar(codigo),
    onSuccess: r => {
      toast.success(t(r.mio ? 'pv.voto_puesto' : 'pv.voto_quitado'))
      qc.invalidateQueries({ queryKey: CLAVES_PV.votaciones })
    },
    onError: e => toast.error(error(e, t('pv.error'))),
  })
}

function BotonDeVoto({ v, votar }: { v: Pick<Votacion, 'codigo' | 'estado' | 'mio' | 'votos'>; votar: ReturnType<typeof useVotar> }) {
  const t = useLang()
  return (
    <Button variant={v.mio ? 'primary' : 'secondary'} icon={<ThumbsUp />} disabled={v.estado === 'done'} loading={votar.isPending && votar.variables === v.codigo}
      aria-label={t(v.mio ? 'pv.quitar_voto' : 'pv.votar', { codigo: v.codigo })} onClick={() => votar.mutate(v.codigo)}>{v.votos}</Button>
  )
}

function FichaDeVotacion({ codigo, onClose }: { codigo: string; onClose: () => void }) {
  const t = useLang()
  const votar = useVotar()
  const { data: d } = useQuery({ queryKey: [...CLAVES_PV.votaciones, codigo], queryFn: () => portalValorApi.votacion(codigo) })
  return (
    <FichaDePeticion codigo={codigo} onClose={onClose}
      datos={d && { ...d, proyecto: d.proyecto ? `${d.proyecto.codigo} · ${d.proyecto.nombre}` : null }}
      estado={d && <StatusBadge kind={TONO[d.estado] ?? 'neutral'} caps={false}>{t(`pv.peticion_${d.estado}`)}</StatusBadge>}
      pie={d && <BotonDeVoto v={d} votar={votar} />} />
  )
}

export function PortalVotaciones() {
  const t = useLang()
  const votar = useVotar()
  const [busca, setBusca] = useState('')
  const [abierta, setAbierta] = useState<string | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_PV.votaciones, queryFn: portalValorApi.votaciones })
  const filas = useMemo(() => {
    const q = busca.trim().toLowerCase()
    return q ? data.filter(v => `${v.codigo} ${v.titulo} ${v.descripcion}`.toLowerCase().includes(q)) : data
  }, [data, busca])
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={t('pv.votaciones_titulo')} subtitle={t('pv.votaciones_subtitulo')} icon={Vote} />
      <Buscador value={busca} onChange={setBusca} placeholder={t('pv.buscar_peticion')} aria-label={t('pv.buscar_peticion')} />
      <Tabla<Votacion> etiqueta={t('pv.votaciones_titulo')} filas={filas} cargando={isLoading} claveDeFila={v => v.codigo} ordenable
        onFila={v => setAbierta(v.codigo)} filaActiva={abierta}
        vacio={{ icono: <ThumbsUp />, titulo: t('pv.sin_peticiones') }}
        columnas={[
          { key: 'titulo', label: t('pv.peticion'), cabeceraDeFila: true, valorOrden: v => v.codigo, render: (_v, v) => (
            <span className="u-stack-6"><span>{v.codigo} · {v.titulo}</span>{v.descripcion && <span className="u-text3-xs">{v.descripcion}</span>}</span>) },
          { key: 'proyecto', label: t('pv.proyecto'), render: (_v, v) => (v.proyecto ? `${v.proyecto.codigo} · ${v.proyecto.nombre}` : '—') },
          { key: 'estado', label: t('pv.estado'), valorOrden: v => v.estado, render: (_v, v) => <StatusBadge kind={TONO[v.estado] ?? 'neutral'} caps={false}>{t(`pv.peticion_${v.estado}`)}</StatusBadge> },
          { key: 'creada', label: t('pv.creada'), valorOrden: v => v.creada ?? '', render: (_v, v) => fmtDate(v.creada) },
          { key: 'votos', label: t('pv.votos'), alinear: 'derecha', valorOrden: v => v.votos, render: (_v, v) => <BotonDeVoto v={v} votar={votar} /> },
        ]} />
      {abierta && <FichaDeVotacion codigo={abierta} onClose={() => setAbierta(null)} />}
    </div>
  )
}
