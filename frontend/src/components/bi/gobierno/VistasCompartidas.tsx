/** Vistas compartidas del panel ejecutivo: guardar, abrir, renombrar y activar (PENDIENTE 88: antes se guardaban y no se podían abrir). */
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Eye, Pencil, Plus } from 'lucide-react'
import { Buscador, Button, Checkbox, EmptyState, IconButton, Input, Select } from '../../ui'
import { useAuth } from '../../../context/AuthContext'
import { useConfirm } from '../../../context/ConfirmContext'
import { useToast } from '../../../context/ToastContext'
import { useAppLang } from '../../../i18n/AppLangContext'
import { etiquetaCodigo } from '../../../i18n/etiquetaCodigo'
import { biCollaborationApi } from '../../../services/api'
import type { VistaCompartidaBi } from '../../../services/api/tipos-grc'
import { STALE_NEAR_LIVE_MS } from '../../../constants/timings'
import { extractErr, localeActivo } from '../../../utils/helpers'
import { BLOQUES_DEL_PANEL, bloqueDe, rutaDelPanel } from './bloques'

type Orden = 'date_desc' | 'date_asc' | 'author_asc' | 'name_asc'
const CLAVE = ['data-gov-shared-views']

export default function VistasCompartidas({ panel, dias, bloque }: { panel: string; dias: number; bloque: string }) {
  const { t, lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const navigate = useNavigate()
  const { puede } = useAuth()
  const { pedirTexto } = useConfirm()
  const edita = puede('bi.usar')
  const [nombre, setNombre] = useState('')
  const [busqueda, setBusqueda] = useState('')
  const [orden, setOrden] = useState<Orden>('date_desc')
  const [inactivas, setInactivas] = useState(false)
  const { data: vistas = [] } = useQuery<VistaCompartidaBi[]>({
    queryKey: [...CLAVE, inactivas],
    queryFn: () => biCollaborationApi.listSharedViews({ include_inactive: inactivas }).then(r => r.data),
    staleTime: STALE_NEAR_LIVE_MS,
  })
  const refrescar = () => {
    void qc.invalidateQueries({ queryKey: CLAVE })
    void qc.invalidateQueries({ queryKey: ['bi-collab-views'] })
  }
  const onError = (e: unknown) => toast.error(extractErr(e, t('datagovernance.error_guardar')))
  const crear = useMutation({
    mutationFn: () => biCollaborationApi.createSharedView({ name: nombre.trim(), dashboard_key: panel, filters: { days: dias, widget_id: bloque } }),
    onSuccess: () => { setNombre(''); refrescar() }, onError,
  })
  const cambiar = useMutation({
    mutationFn: ({ id, ...cambio }: { id: string; name?: string; active?: boolean }) => biCollaborationApi.patchSharedView(id, cambio),
    onSuccess: refrescar, onError,
  })
  const renombrar = async (v: VistaCompartidaBi) => {
    const name = await pedirTexto({ title: t('datagovernance.renombrar'), message: '', label: t('common.name'), required: true, defaultValue: v.name })
    if (name?.trim() && name.trim() !== v.name) cambiar.mutate({ id: v.id, name: name.trim() })
  }

  const locale = localeActivo(String(lang))
  const texto = (a: string | null | undefined, b: string | null | undefined) => String(a ?? '').localeCompare(String(b ?? ''), locale, { sensitivity: 'base' })
  const fecha = (v: VistaCompartidaBi) => Date.parse(v.created_at || '') || 0
  const filas = vistas
    .filter(v => v.name.toLowerCase().includes(busqueda.trim().toLowerCase()))
    .sort((a, b) => {
      if (orden === 'name_asc') return texto(a.name, b.name)
      if (orden === 'author_asc') return texto(a.created_by_name, b.created_by_name)
      return orden === 'date_asc' ? fecha(a) - fecha(b) : fecha(b) - fecha(a)
    })
  const activas = vistas.filter(v => v.active !== false).length

  return (
    <div className="ds-card ds-card--plano dg-card">
      <div className="dg-card__head"><h3 className="dg-card__title">{t('datagovernance.vistas_compartidas')}</h3></div>
      <div className="dg-card__body dg-card__body--gap10">
        {edita && (
          <div className="u-row-8">
            <Input aria-label={t('datagovernance.nombre_de_la_vista')} value={nombre} onChange={e => setNombre(e.target.value)} maxLength={120}
              placeholder={t('datagovernance.nombre_de_la_vista')} className="dg-input--fill" inputClassName="dg-input" />
            <Button size="sm" icon={<Plus />} loading={crear.isPending} disabled={nombre.trim().length < 2} onClick={() => crear.mutate()}>{t('datagovernance.guardar_vista')}</Button>
          </div>
        )}
        <div className="u-wrap-center-8">
          <Buscador aria-label={t('datagovernance.buscar_vista')} value={busqueda} onChange={setBusqueda} placeholder={t('datagovernance.buscar_vista')}
            className="dg-input--search" inputClassName="dg-input" />
          <Select suelto placeholder={false} aria-label={t('datagovernance.ordenar_vistas')} value={orden} onChange={e => setOrden(e.target.value as Orden)} className="dg-input dg-input--auto">
            <option value="date_desc">{t('datagovernance.mas_recientes')}</option>
            <option value="date_asc">{t('datagovernance.mas_antiguas')}</option>
            <option value="author_asc">{t('datagovernance.autor_az')}</option>
            <option value="name_asc">{t('datagovernance.nombre_az')}</option>
          </Select>
        </div>
        <label className="dg-check">
          <Checkbox aria-label={t('datagovernance.mostrar_inactivas')} checked={inactivas} onChange={setInactivas} />
          {inactivas
            ? t('datagovernance.mostrar_inactivas_con_ambas', { activas, inactivas: vistas.length - activas })
            : t('datagovernance.mostrar_inactivas_con_activas', { activas })}
        </label>
        <div className="dg-views">
          {filas.length === 0
            ? <EmptyState icon={<Eye />} title={t(vistas.length === 0 ? 'datagovernance.sin_vistas_compartidas' : 'datagovernance.sin_coincidencias')} />
            : filas.map(v => {
              const b = bloqueDe(v.filters)
              const inactiva = v.active === false
              return (
                <div key={v.id} className="dg-view">
                  <div className="u-min0">
                    <div className="u-text1-sm-600">{v.name}</div>
                    <div className="u-text3-2xs">
                      {etiquetaCodigo(t, 'datagovernance.panel', v.dashboard_key)}{b && ` · ${t(BLOQUES_DEL_PANEL[b])}`} · {v.created_by_name || '—'} · {t(inactiva ? 'datagovernance.inactiva' : 'datagovernance.activa')}
                    </div>
                  </div>
                  <div className="u-row-6">
                    <Button size="sm" variant="secondary" icon={<Eye />} onClick={() => navigate(rutaDelPanel(b))}>{t('common.open')}</Button>
                    {edita && <IconButton variante="caja" ariaLabel={t('settings_sections.editar_x', { nombre: v.name })} onClick={() => void renombrar(v)}><Pencil /></IconButton>}
                    {edita && (
                      <Button size="sm" variant="ghost" onClick={() => cambiar.mutate({ id: v.id, active: inactiva })}>
                        {t(inactiva ? 'datagovernance.activar' : 'datagovernance.desactivar')}
                      </Button>
                    )}
                  </div>
                </div>
              )
            })}
        </div>
      </div>
    </div>
  )
}
