/**
 * Lista de auditorías con filtros (docs/AUDITORIAS.md §11.5) y alta a mano (`auditorias.gestionar`; los planes
 * recurrentes son de F3). Sin `auditorias.gestionar`, el servidor devuelve solo aquellas en las que se participa.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ClipboardCheck } from 'lucide-react'
import { BarraDeFiltros, Buscador, Select, Tabla } from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { fmtDate } from '../../utils/helpers'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import type { ResumenAud } from '../../services/api/auditorias'
import FormularioDeAuditoria from './FormularioDeAuditoria'
import { EstadoAud, OrigenAud, SemaforoAud, rutaDeAuditoria, textoEn, useCatalogoAud } from './comun'

export default function ListaDeAuditorias({ nueva, onNueva }: { nueva: boolean; onNueva: (v: boolean) => void }) {
  const t = useAppT()
  const { lang } = useAppLang()
  const navegar = useNavigate()
  const { data: catalogo } = useCatalogoAud()
  // El panel llega aquí con el filtro de la cifra pulsada en la dirección.
  const [params] = useSearchParams()
  const [q, setQ] = useState('')
  const [tipo, setTipo] = useState('')
  const [estado, setEstado] = useState(params.get('estado') ?? '')
  const [origen, setOrigen] = useState(params.get('origen') ?? '')
  const [semaforo, setSemaforo] = useState(params.get('semaforo') ?? '')
  const filtros = { q: q || undefined, tipo: tipo || undefined, estado: estado || undefined, origen: origen || undefined,
    semaforo: semaforo || undefined }
  const { data: filas = [], isLoading } = useQuery({ queryKey: CLAVES_AUD.lista(filtros), queryFn: () => audApi.lista(filtros) })
  return (
    <div className="u-stack-16">
      <BarraDeFiltros>
        <Buscador value={q} onChange={setQ} retardo={300} placeholder={t('aud.buscar')} />
        <Select suelto aria-label={t('aud.tipo')} value={tipo} placeholder={t('aud.todos_los_tipos')} onChange={e => setTipo(e.target.value)}
          options={(catalogo?.tipos ?? []).map(x => ({ value: x.clave, label: textoEn(x.nombres, lang) || x.clave }))} />
        <Select suelto aria-label={t('aud.estado')} value={estado} placeholder={t('aud.todos_los_estados')} onChange={e => setEstado(e.target.value)}
          options={(catalogo?.estados ?? []).map(x => ({ value: x, label: t(`aud.estado_${x}`) }))} />
        <Select suelto aria-label={t('frm.semaforo')} value={semaforo} placeholder={t('aud.todos_los_semaforos')}
          onChange={e => setSemaforo(e.target.value)}
          options={['verde', 'ambar', 'rojo'].map(x => ({ value: x, label: t(`frm.semaforo_${x}`) }))} />
        <Select suelto aria-label={t('aud.origen')} value={origen} placeholder={t('aud.origen_todos')} onChange={e => setOrigen(e.target.value)}
          options={['auditorias', 'certificacion'].map(x => ({ value: x, label: t(`aud.origen_${x}`) }))} />
      </BarraDeFiltros>
      <Tabla<ResumenAud> etiqueta={t('aud.auditorias')} filas={filas} cargando={isLoading} ordenable claveDeFila={a => a.id}
        onFila={a => navegar(rutaDeAuditoria(a))}
        vacio={{ icono: <ClipboardCheck />, titulo: t('aud.sin_auditorias') }}
        columnas={[
          { key: 'codigo', label: t('aud.codigo'), cabeceraDeFila: true, render: (_v, a) => (
            <div className="u-stack-6"><span>{a.codigo}</span>{a.titulo && <span className="frm-apagado">{a.titulo}</span>}</div>) },
          { key: 'tipo', label: t('aud.tipo'), valorOrden: a => textoEn(a.tipo_nombres, lang),
            render: (_v, a) => textoEn(a.tipo_nombres, lang) || a.tipo },
          { key: 'ambito', label: t('aud.ambito'), render: (_v, a) => a.ambito || '—' },
          { key: 'auditor', label: t('aud.auditor'), render: (_v, a) => a.auditor || '—' },
          { key: 'fecha_prevista', label: t('aud.fecha_prevista'), render: (_v, a) => (
            <div className="frm-fila">{fmtDate(a.fecha_prevista)}{a.vencida && <EstadoAud valor="vencida" />}</div>) },
          { key: 'estado', label: t('aud.estado'), render: (_v, a) => <EstadoAud valor={a.estado} /> },
          { key: 'nota', label: t('frm.nota'), alinear: 'derecha', valorOrden: a => a.nota ?? -1,
            render: (_v, a) => <SemaforoAud valor={a.semaforo} nota={a.nota} /> },
          { key: 'origen', label: t('aud.origen'), render: (_v, a) => <OrigenAud valor={a.origen} /> },
        ]} />
      {nueva && <FormularioDeAuditoria onClose={() => onNueva(false)} onHecha={id => navegar(`/auditorias/${id}`)} />}
    </div>
  )
}
