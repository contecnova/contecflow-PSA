/**
 * «Alertas del portal» (`/portal-alertas`, PENDIENTE 76 bloque 6; docs/portal/PORTAL_SERVICIO.md §2): el centro de
 * alertas a los clientes (amenazas, vulnerabilidades, phishing, mantenimientos, novedades y buenas prácticas).
 *
 * Pestañas: «Alertas» (todas, con filtros de estado y tipo) y «Pendientes de aprobar» (solo con
 * `portal.alertas.aprobar`). `?alerta=<código o id>` abre la ficha (enlace de la campana y de la ficha enlazable).
 * Nada llega al portal sin aprobar; el circuito y la segregación de funciones los aplica el servidor.
 */
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Bell, CheckCircle, Plus } from 'lucide-react'
import { BarraDeFiltros, Button, Page, Select, StatusBadge, Tabla, Tabs } from '../components/ui'
import { useAppT } from '../i18n/AppLangContext'
import { useAuth } from '../context/AuthContext'
import { fmtDateTime } from '../utils/helpers'
import { CLAVES_PS, ESTADOS_DE_ALERTA, TIPOS_DE_ALERTA, alertasApi } from '../services/api/portalServicio'
import type { AlertaFila } from '../services/api/portalServicio'
import { EstadoPS, textoPct, useEtiquetaPS, useOpcionesPS } from '../components/portal-servicio/comun'
import EditorDeAlerta from '../components/portal-servicio/EditorDeAlerta'
import FichaDeAlerta from '../components/portal-servicio/FichaDeAlerta'

function TablaDeAlertas({ filas, cargando, onAbrir, vacio }: {
  filas: AlertaFila[]; cargando: boolean; onAbrir: (codigo: string) => void; vacio: string
}) {
  const t = useAppT()
  const e = useEtiquetaPS()
  return (
    <Tabla<AlertaFila> etiqueta={t('nav.portal_alertas')} filas={filas} cargando={cargando} claveDeFila={a => a.codigo} ordenable
      onFila={a => onAbrir(a.codigo)} vacio={{ icono: <Bell size={28} />, titulo: vacio }}
      columnas={[
        { key: 'codigo', label: t('portalServicio.codigo'), cabeceraDeFila: true },
        { key: 'titulo', label: t('portalServicio.titulo'), render: (_, a) => (
          <span className="u-stack-8">
            <span>{a.titulo}</span>
            {a.automatica && <span><StatusBadge kind="info" caps={false}>{t('portalServicio.automatica', { fuente: e('fuente', a.fuente) })}</StatusBadge></span>}
          </span>) },
        { key: 'tipo', label: t('portalServicio.tipo'), render: (_, a) => e('tipo', a.tipo), valorOrden: a => e('tipo', a.tipo) },
        { key: 'gravedad', label: t('portalServicio.gravedad'), render: (_, a) => <EstadoPS catalogo="gravedad" valor={a.gravedad} /> },
        { key: 'estado', label: t('portalServicio.estado'), render: (_, a) => <EstadoPS catalogo="estado" valor={a.estado} /> },
        { key: 'destinatarios', label: t('portalServicio.avisados'), alinear: 'derecha', render: (_, a) => (a.destinatarios ? a.destinatarios : '—') },
        { key: 'pct_leidas', label: t('portalServicio.leidas'), alinear: 'derecha', render: (_, a) => textoPct(a.pct_leidas) },
        { key: 'pct_aplicadas', label: t('portalServicio.aplicadas'), alinear: 'derecha', render: (_, a) => textoPct(a.pct_aplicadas) },
        { key: 'publicada', label: t('portalServicio.publicada_el'), render: (_, a) => (a.publicada ? fmtDateTime(a.publicada) : '—') },
      ]} />
  )
}

export default function PortalAlertasPage(): JSX.Element {
  const t = useAppT()
  const op = useOpcionesPS()
  const aprueba = useAuth().puede('portal.alertas.aprobar')
  const [params, setParams] = useSearchParams()
  const [estado, setEstado] = useState('')
  const [tipo, setTipo] = useState('')
  const [nueva, setNueva] = useState(false)
  const pestana = params.get('pestana') === 'pendientes' && aprueba ? 'pendientes' : 'alertas'
  const abierta = params.get('alerta')
  const poner = (cambios: Record<string, string | null>) => {
    const sig = new URLSearchParams(params)
    for (const [k, v] of Object.entries(cambios)) {
      if (v) sig.set(k, v)
      else sig.delete(k)
    }
    setParams(sig, { replace: true })
  }
  const lista = useQuery({ queryKey: [...CLAVES_PS.alertas, 'lista', estado, tipo], queryFn: () => alertasApi.listar({ estado, tipo }), enabled: pestana === 'alertas' })
  const pendientes = useQuery({ queryKey: [...CLAVES_PS.alertas, 'pendientes'], queryFn: alertasApi.pendientes, enabled: aprueba })
  const abrir = (codigo: string) => poner({ alerta: codigo })
  const nPendientes = (pendientes.data ?? []).filter(a => a.puede_decidir).length

  return (
    <Page icon={<Bell size={18} />} title={t('nav.portal_alertas')} subtitle={t('portalServicio.alertas_subtitulo')} showListExport={false}
      actions={<Button icon={<Plus />} onClick={() => setNueva(true)}>{t('portalServicio.nueva_alerta')}</Button>}>
      {aprueba && (
        <Tabs ariaLabel={t('nav.portal_alertas')} active={pestana} onChange={id => poner({ pestana: id === 'alertas' ? null : id })}
          items={[
            { id: 'alertas', label: t('portalServicio.pestana_alertas'), icon: <Bell size={14} /> },
            { id: 'pendientes', label: nPendientes ? t('portalServicio.pestana_pendientes_n', { n: nPendientes }) : t('portalServicio.pestana_pendientes'), icon: <CheckCircle size={14} /> },
          ]} />
      )}
      <div role="tabpanel" className="u-stack-16" aria-label={t(pestana === 'pendientes' ? 'portalServicio.pestana_pendientes' : 'portalServicio.pestana_alertas')}>
        {pestana === 'alertas' && <>
          <BarraDeFiltros>
            <Select suelto aria-label={t('portalServicio.estado')} placeholder={t('portalServicio.todos_los_estados')} value={estado}
              options={op('estado', ESTADOS_DE_ALERTA)} onChange={ev => setEstado(ev.target.value)} />
            <Select suelto aria-label={t('portalServicio.tipo')} placeholder={t('portalServicio.todos_los_tipos')} value={tipo}
              options={op('tipo', TIPOS_DE_ALERTA)} onChange={ev => setTipo(ev.target.value)} />
          </BarraDeFiltros>
          <TablaDeAlertas filas={lista.data ?? []} cargando={lista.isLoading} onAbrir={abrir} vacio={t('portalServicio.sin_alertas')} />
        </>}
        {pestana === 'pendientes' && (
          <TablaDeAlertas filas={pendientes.data ?? []} cargando={pendientes.isLoading} onAbrir={abrir} vacio={t('portalServicio.sin_pendientes')} />
        )}
      </div>
      {nueva && <EditorDeAlerta alerta={null} onClose={() => setNueva(false)} onGuardada={codigo => { setNueva(false); abrir(codigo) }} />}
      {abierta && <FichaDeAlerta codigo={abierta} onClose={() => poner({ alerta: null })} />}
    </Page>
  )
}
