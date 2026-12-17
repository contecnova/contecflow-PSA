/**
 * Alta y edición de una auditoría con el mismo formulario (PENDIENTE 88). El tipo y el formulario se eligen al crearla
 * y ya no cambian; lo demás se corrige mientras se planifica (`permisos.editar`, que decide el servidor).
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Aviso, Button, DateInput, Input, Modal, PieDeModal, Select, SelectRico } from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import type { FichaAud } from '../../services/api/auditorias'
import { textoEn, useCatalogoAud, useOpcionesDePersonas } from './comun'

const EDITABLES = ['titulo', 'ambito_id', 'auditor_usuario_id', 'auditado_id', 'responsable_id', 'fecha_prevista', 'ventana_hasta'] as const

export default function FormularioDeAuditoria({ auditoria: a, onClose, onHecha }: {
  auditoria?: FichaAud; onClose: () => void; onHecha: (id: string) => void
}) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: catalogo } = useCatalogoAud()
  const personas = useOpcionesDePersonas(t('aud.sin_asignar'))
  const [d, setD] = useState(() => ({ tipo: a?.tipo ?? '', titulo: a?.titulo ?? '', plantilla_id: a?.plantilla?.id ?? '',
    ambito_id: a?.ambito_id ?? '', auditor_usuario_id: a?.auditor_usuario_id ?? '', auditado_id: a?.auditado_id ?? '',
    responsable_id: a?.responsable_id ?? '', fecha_prevista: a?.fecha_prevista ?? '', ventana_hasta: a?.ventana_hasta ?? '',
    idioma: a?.idioma ?? (lang === 'en' || lang === 'zh' ? lang : 'es') }))
  const [tocado, setTocado] = useState(false)
  const set = (k: keyof typeof d, v: string) => { setTocado(true); setD(x => ({ ...x, [k]: v })) }
  const tipoSel = catalogo?.tipos.find(x => x.clave === d.tipo)
  const independiente = !!tipoSel?.exige_independencia && !!d.auditor_usuario_id && d.auditor_usuario_id === d.auditado_id
  const guardar = useMutation({
    mutationFn: () => (a
      ? audApi.editar(a.id, { ...Object.fromEntries(EDITABLES.filter(k => d[k] !== (a[k] ?? '')).map(k => [k, d[k] || null])),
        ...(d.idioma !== a.idioma ? { idioma: d.idioma } : {}) })
      : audApi.crear(Object.fromEntries(Object.entries(d).filter(([, v]) => v !== '')))),
    onSuccess: r => {
      qc.invalidateQueries({ queryKey: CLAVES_AUD.todo })
      if (a) toast.success(t('aud.guardado'))
      onClose()
      onHecha(r.id)
    },
    onError: e => toast.error(extractErr(e)),
  })
  const idiomas = a?.version?.idiomas?.length ? a.version.idiomas : ['es', 'en', 'zh']
  return (
    <Modal open title={a ? t('aud.editar_auditoria') : t('aud.nueva')} subtitle={a?.codigo} onClose={onClose} size="lg" cambiosSinGuardar={tocado}>
      <div className="u-stack-12">
        {!a && (
          <div className="ui-rejilla-campos">
            <Select label={t('aud.tipo')} value={d.tipo} required placeholder={t('aud.elige_tipo')} onChange={e => set('tipo', e.target.value)}
              options={(catalogo?.tipos ?? []).map(x => ({ value: x.clave, label: textoEn(x.nombres, lang) || x.clave }))} />
            <Select label={t('aud.plantilla')} value={d.plantilla_id} placeholder={t('aud.plantilla_del_tipo')}
              onChange={e => set('plantilla_id', e.target.value)}
              options={(catalogo?.plantillas ?? []).map(p => ({ value: p.id, label: `${textoEn(p.nombres, lang) || p.clave} · v${p.version_vigente ?? '—'}` }))} />
          </div>)}
        <Input label={t('aud.titulo_col')} value={d.titulo} maxLength={300} onChange={e => set('titulo', e.target.value)} />
        <div className="ui-rejilla-campos">
          <SelectRico label={t('aud.ambito')} valor={d.ambito_id} onChange={v => set('ambito_id', v)} opciones={[
            { valor: '', etiqueta: t('aud.sin_ambito') },
            ...(catalogo?.ambitos ?? []).map(x => ({ valor: x.id, etiqueta: `${'· '.repeat(x.profundidad)}${x.nombre}` }))]} />
          {/* La que hace alguien de fuera no tiene auditor de dentro. */}
          {!a?.ejecutor_externo && (
            <SelectRico label={t('aud.auditor')} valor={d.auditor_usuario_id} onChange={v => set('auditor_usuario_id', v)} opciones={personas} />)}
          <SelectRico label={t('aud.auditado')} valor={d.auditado_id} onChange={v => set('auditado_id', v)} opciones={personas} />
          <SelectRico label={t('aud.responsable')} valor={d.responsable_id} onChange={v => set('responsable_id', v)} opciones={personas}
            hint={a ? undefined : t('aud.responsable_ayuda')} />
          <DateInput label={t('aud.fecha_prevista')} value={d.fecha_prevista} onChange={e => set('fecha_prevista', e.target.value)} />
          <DateInput label={t('aud.ventana_hasta')} value={d.ventana_hasta} onChange={e => set('ventana_hasta', e.target.value)} />
          <Select label={t('aud.idioma')} value={d.idioma} placeholder={false} onChange={e => set('idioma', e.target.value)}
            options={idiomas.map(i => ({ value: i, label: i.toUpperCase() }))} />
        </div>
        {tipoSel?.exige_independencia && <Aviso tono={independiente ? 'peligro' : 'info'}>{t('aud.independencia_ayuda')}</Aviso>}
        <PieDeModal>
          <Button disabled={!d.tipo || independiente || (!!a && !tocado)} loading={guardar.isPending} onClick={() => guardar.mutate()}>
            {t(a ? 'aud.guardar' : 'aud.crear')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
