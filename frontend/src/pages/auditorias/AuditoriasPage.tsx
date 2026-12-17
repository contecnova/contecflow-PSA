/**
 * «Auditorías» (`/auditorias`; módulo propio del menú principal, D1; docs/AUDITORIAS.md §11).
 *
 * Pestañas: bandeja única (lo pendiente de la persona, del módulo y de Certificaciones), auditorías (lista con
 * filtros y alta a mano), hallazgos y acciones (de los dos orígenes) y panel (`auditorias.gestionar`). Los
 * formularios están en `/auditorias/formularios`. Cada auditoría se abre en `/auditorias/:id`.
 * F3 (docs/AUDITORIAS.md §12): Planificación (programas, planes, calendario y cumplimiento), LPA (niveles y
 * cobertura por capa) y Escalado (reglas, registro e interruptores; `auditorias.gestionar`).
 * F4 (docs/AUDITORIAS.md §13): Sin conexión (`auditorias.ejecutar`): instalar la PWA, descargar auditorías para el
 * móvil, lo que queda por subir, copias en conflicto y la política de la copia local.
 * F5 (docs/AUDITORIAS.md §14): Externos y portales (`auditorias.gestionar` o `auditorias.administrar`):
 * autoevaluaciones de proveedores y clientes, enlaces de auditores externos y su configuración.
 * En campo (PENDIENTE 37, §17): Ámbitos (el árbol de lo auditado con su QR; alta y cambios con `auditorias.administrar`).
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import {
  BarChart3, BellRing, CalendarClock, ClipboardCheck, ClipboardList, CloudOff, FileStack, Inbox, Layers, MapPinned, Plus, Users,
} from 'lucide-react'
import { BarraDeFiltros, Button, EnlaceBoton, Page, Segmentado, Select, Tabs } from '../../components/ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import Bandeja from '../../components/auditorias/Bandeja'
import ListaDeAuditorias from '../../components/auditorias/ListaDeAuditorias'
import PanelDeAuditorias from '../../components/auditorias/PanelDeAuditorias'
import HallazgosYAcciones from '../../components/auditorias/HallazgosYAcciones'
import Planificacion from '../../components/auditorias/Planificacion'
import Lpa from '../../components/auditorias/Lpa'
import Escalado from '../../components/auditorias/Escalado'
import SinConexion from '../../components/auditorias/SinConexion'
import Externos from '../../components/auditorias/Externos'
import Ambitos from '../../components/auditorias/Ambitos'
import { useCatalogoAud } from '../../components/auditorias/comun'

type Pestana = 'bandeja' | 'lista' | 'hallazgos' | 'planificacion' | 'lpa' | 'ambitos' | 'sin_conexion' | 'externos' | 'escalado' | 'panel'

export default function AuditoriasPage(): JSX.Element {
  const t = useAppT()
  const { puede } = useAuth()
  const gestiona = puede('auditorias.gestionar')
  const ejecuta = puede('auditorias.ejecutar')
  const externos = gestiona || puede('auditorias.administrar')
  const [params, setParams] = useSearchParams()
  const [nueva, setNueva] = useState(false)
  const pedida = params.get('tab') as Pestana | null
  const tab: Pestana = pedida && ['bandeja', 'lista', 'hallazgos', 'planificacion', 'lpa', 'ambitos', 'sin_conexion', 'externos', 'escalado', 'panel'].includes(pedida)
    && (!['panel', 'escalado'].includes(pedida) || gestiona) && (pedida !== 'sin_conexion' || ejecuta)
    && (pedida !== 'externos' || externos) ? pedida : 'bandeja'
  const cambiar = (id: string) => {
    const sig = new URLSearchParams(params)
    if (id === 'bandeja') sig.delete('tab')
    else sig.set('tab', id)
    // Al cambiar de pestaña a mano, los filtros con los que se llegó desde el panel ya no mandan.
    for (const k of ['estado', 'semaforo', 'origen', 'clasificacion']) sig.delete(k)
    setParams(sig, { replace: true })
  }
  const acciones = (
    <div className="frm-fila">
      <EnlaceBoton to="/auditorias/formularios" variant="secondary" icon={<FileStack />}>{t('aud.formularios')}</EnlaceBoton>
      {gestiona && <Button icon={<Plus />} onClick={() => { cambiar('lista'); setNueva(true) }}>{t('aud.nueva')}</Button>}
    </div>)
  return (
    <Page icon={<ClipboardCheck size={18} />} title={t('aud.titulo')} subtitle={t('aud.subtitulo')} actions={acciones}>
      <Tabs ariaLabel={t('aud.titulo')} active={tab} onChange={cambiar} items={[
        { id: 'bandeja', label: t('aud.bandeja'), icon: <Inbox size={14} /> },
        { id: 'lista', label: t('aud.auditorias'), icon: <ClipboardCheck size={14} /> },
        { id: 'hallazgos', label: t('aud.hallazgos_y_acciones'), icon: <ClipboardList size={14} /> },
        { id: 'planificacion', label: t('aud.planificacion'), icon: <CalendarClock size={14} /> },
        { id: 'lpa', label: t('aud.lpa'), icon: <Layers size={14} /> },
        { id: 'ambitos', label: t('aud.amb_titulo'), icon: <MapPinned size={14} /> },
        ...(ejecuta ? [{ id: 'sin_conexion', label: t('aud.sc_titulo'), icon: <CloudOff size={14} /> }] : []),
        ...(externos ? [{ id: 'externos', label: t('aud.ext_pestana'), icon: <Users size={14} /> }] : []),
        ...(gestiona ? [{ id: 'escalado', label: t('aud.escalado'), icon: <BellRing size={14} /> }] : []),
        ...(gestiona ? [{ id: 'panel', label: t('aud.panel'), icon: <BarChart3 size={14} /> }] : []),
      ]} />
      {tab === 'bandeja' && <Bandeja />}
      {tab === 'lista' && <ListaDeAuditorias nueva={nueva} onNueva={setNueva} />}
      {tab === 'hallazgos' && <PestanaDeHallazgos />}
      {tab === 'planificacion' && <Planificacion />}
      {tab === 'lpa' && <Lpa />}
      {tab === 'ambitos' && <Ambitos />}
      {tab === 'sin_conexion' && ejecuta && <SinConexion />}
      {tab === 'externos' && externos && <Externos />}
      {tab === 'escalado' && gestiona && <Escalado />}
      {tab === 'panel' && gestiona && <PanelDeAuditorias />}
    </Page>
  )
}

function PestanaDeHallazgos() {
  const t = useAppT()
  const [abiertos, setAbiertos] = useState('si')
  const [params] = useSearchParams()
  const [origen, setOrigen] = useState(params.get('origen') ?? '')
  const [clasificacion, setClasificacion] = useState(params.get('clasificacion') ?? '')
  const { data: catalogo } = useCatalogoAud()
  const filtros = { solo_abiertos: abiertos === 'si' || undefined, origen: origen || undefined }
  const { data = [] } = useQuery({ queryKey: CLAVES_AUD.hallazgos(filtros), queryFn: () => audApi.hallazgos(filtros) })
  return (
    <div className="u-stack-16">
      <BarraDeFiltros>
        <Segmentado aria-label={t('aud.estado')} valor={abiertos} onChange={setAbiertos} opciones={[
          { valor: 'si', etiqueta: t('aud.solo_abiertos') }, { valor: 'no', etiqueta: t('aud.todos') }]} />
        <Segmentado aria-label={t('aud.origen')} valor={origen} onChange={setOrigen} opciones={[
          { valor: '', etiqueta: t('aud.origen_todos') }, { valor: 'auditorias', etiqueta: t('aud.origen_auditorias') },
          { valor: 'certificacion', etiqueta: t('aud.origen_certificacion') }]} />
        <Select suelto aria-label={t('aud.clasificacion')} value={clasificacion} placeholder={t('aud.todas_las_clasificaciones')}
          onChange={e => setClasificacion(e.target.value)}
          options={(catalogo?.clasificaciones ?? []).map(c => ({ value: c, label: t(`frm.clasif_${c}`) }))} />
      </BarraDeFiltros>
      <HallazgosYAcciones hallazgos={clasificacion ? data.filter(h => h.tipo === clasificacion) : data} conAuditoria />
    </div>
  )
}
