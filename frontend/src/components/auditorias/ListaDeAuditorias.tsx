/**
 * Lista de auditorías con filtros (docs/AUDITORIAS.md §11.5) y alta a mano (`auditorias.gestionar`; los planes
 * recurrentes son de F3). Sin `auditorias.gestionar`, el servidor devuelve solo aquellas en las que se participa.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { ClipboardCheck } from 'lucide-react'
import {
  Aviso, BarraDeFiltros, Buscador, Button, DateInput, Input, Modal, PieDeModal, Select, SelectRico, Tabla,
} from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import type { ResumenAud } from '../../services/api/auditorias'
import { EstadoAud, OrigenAud, SemaforoAud, textoEn, useCatalogoAud, useOpcionesDePersonas } from './comun'

export default function ListaDeAuditorias({ nueva, onNueva }: { nueva: boolean; onNueva: (v: boolean) => void }) {
  const t = useAppT()
  const { lang } = useAppLang()
  const navegar = useNavigate()
  const { data: catalogo } = useCatalogoAud()
  const [q, setQ] = useState('')
  const [tipo, setTipo] = useState('')
  const [estado, setEstado] = useState('')
  const [origen, setOrigen] = useState('')
  const [semaforo, setSemaforo] = useState('')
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
        onFila={a => navegar(a.origen === 'auditorias' ? `/auditorias/${a.id}` : '/certificaciones?tab=auditorias')}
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
      {nueva && <NuevaAuditoria onClose={() => onNueva(false)} onHecha={id => navegar(`/auditorias/${id}`)} />}
    </div>
  )
}

function NuevaAuditoria({ onClose, onHecha }: { onClose: () => void; onHecha: (id: string) => void }) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: catalogo } = useCatalogoAud()
  const personas = useOpcionesDePersonas(t('aud.sin_asignar'))
  const [d, setD] = useState({ tipo: '', titulo: '', plantilla_id: '', ambito_id: '', auditor_usuario_id: '', auditado_id: '',
    fecha_prevista: '', ventana_hasta: '', idioma: lang === 'en' || lang === 'zh' ? lang : 'es' })
  const set = (k: keyof typeof d, v: string) => setD(x => ({ ...x, [k]: v }))
  const tipoSel = catalogo?.tipos.find(x => x.clave === d.tipo)
  const independiente = !!tipoSel?.exige_independencia && !!d.auditor_usuario_id && d.auditor_usuario_id === d.auditado_id
  const crear = useMutation({
    mutationFn: () => audApi.crear(Object.fromEntries(Object.entries(d).filter(([, v]) => v !== ''))),
    onSuccess: a => { qc.invalidateQueries({ queryKey: CLAVES_AUD.todo }); onClose(); onHecha(a.id) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('aud.nueva')} onClose={onClose} size="lg" cambiosSinGuardar={!!d.tipo}>
      <div className="u-stack-12">
        <div className="ui-rejilla-campos">
          <Select label={t('aud.tipo')} value={d.tipo} required placeholder={t('aud.elige_tipo')} onChange={e => set('tipo', e.target.value)}
            options={(catalogo?.tipos ?? []).map(x => ({ value: x.clave, label: textoEn(x.nombres, lang) || x.clave }))} />
          <Select label={t('aud.plantilla')} value={d.plantilla_id} placeholder={t('aud.plantilla_del_tipo')}
            onChange={e => set('plantilla_id', e.target.value)}
            options={(catalogo?.plantillas ?? []).map(p => ({ value: p.id, label: `${textoEn(p.nombres, lang) || p.clave} · v${p.version_vigente ?? '—'}` }))} />
        </div>
        <Input label={t('aud.titulo_col')} value={d.titulo} maxLength={300} onChange={e => set('titulo', e.target.value)} />
        <div className="ui-rejilla-campos">
          <SelectRico label={t('aud.ambito')} valor={d.ambito_id} onChange={v => set('ambito_id', v)} opciones={[
            { valor: '', etiqueta: t('aud.sin_ambito') },
            ...(catalogo?.ambitos ?? []).map(a => ({ valor: a.id, etiqueta: `${'· '.repeat(a.profundidad)}${a.nombre}` }))]} />
          <SelectRico label={t('aud.auditor')} valor={d.auditor_usuario_id} onChange={v => set('auditor_usuario_id', v)} opciones={personas} />
          <SelectRico label={t('aud.auditado')} valor={d.auditado_id} onChange={v => set('auditado_id', v)} opciones={personas} />
          <DateInput label={t('aud.fecha_prevista')} value={d.fecha_prevista} onChange={e => set('fecha_prevista', e.target.value)} />
          <DateInput label={t('aud.ventana_hasta')} value={d.ventana_hasta} onChange={e => set('ventana_hasta', e.target.value)} />
          <Select label={t('aud.idioma')} value={d.idioma} placeholder={false} onChange={e => set('idioma', e.target.value)}
            options={['es', 'en', 'zh'].map(i => ({ value: i, label: i.toUpperCase() }))} />
        </div>
        {tipoSel?.exige_independencia && <Aviso tono={independiente ? 'peligro' : 'info'}>{t('aud.independencia_ayuda')}</Aviso>}
        <PieDeModal>
          <Button disabled={!d.tipo || independiente} loading={crear.isPending} onClick={() => crear.mutate()}>{t('aud.crear')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
