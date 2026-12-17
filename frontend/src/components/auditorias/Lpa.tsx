/**
 * Auditorías F3 · LPA (docs/AUDITORIAS.md §12.4): niveles de la empresa (rol, frecuencia RRULE, a qué nivel escala;
 * se editan con `auditorias.administrar`) y cobertura por capa (cumplimiento del plan, ámbitos cubiertos, % de NOK
 * y NOK repetidos). Los planes LPA se crean en Planificación (nivel + banco de preguntas por ejecución).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Layers, Plus, Trash2 } from 'lucide-react'
import {
  Aviso, BarraDeFiltros, Button, Input, KpiCard, Modal, PieDeModal, Select, StatusBadge, Switch, Tabla,
} from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr } from '../../utils/helpers'
import { CLAVES_AUD_PLAN, audPlanApi } from '../../services/api/auditoriasPlanificacion'
import type { CoberturaNivel, NivelLpa } from '../../services/api/auditoriasPlanificacion'
import SoloLectura from '../fichas/SoloLectura'
import { textoEn } from './comun'

const IDIOMAS = ['es', 'en', 'zh'] as const
/** Roles base que la pantalla sabe nombrar; otro rol se muestra tal cual. */
const ROLES = ['team_lead', 'pm', 'admin', 'employee', 'hr']

export default function Lpa() {
  const t = useAppT()
  const { lang } = useAppLang()
  const { puede } = useAuth()
  const administra = puede('auditorias.administrar')
  const anioActual = new Date().getFullYear()
  const [anio, setAnio] = useState(String(anioActual))
  const [abierto, setAbierto] = useState<NivelLpa | 'nuevo' | null>(null)
  const { data: niveles = [], isLoading } = useQuery({ queryKey: CLAVES_AUD_PLAN.niveles, queryFn: audPlanApi.niveles })
  const f = { desde: `${anio}-01-01`, hasta: `${anio}-12-31` }
  const { data: cobertura } = useQuery({ queryKey: CLAVES_AUD_PLAN.cobertura(f), queryFn: () => audPlanApi.cobertura(f) })
  const capas = cobertura?.niveles ?? []
  const total = capas.reduce((a, c) => ({ total: a.total + c.total, a_tiempo: a.a_tiempo + c.a_tiempo,
    vencibles: a.vencibles + c.a_tiempo + c.tarde + c.vencida, nok: a.nok + c.nok, respuestas: a.respuestas + c.respuestas,
    repetidos: a.repetidos + c.nok_repetidos }), { total: 0, a_tiempo: 0, vencibles: 0, nok: 0, respuestas: 0, repetidos: 0 })
  const pct = (a: number, b: number) => (b ? `${Math.round((1000 * a) / b) / 10} %` : '—')
  return (
    <div className="u-stack-16">
      <div className="u-stack-12">
        <div className="frm-fila">
          <strong>{t('aud.lpa_niveles')}</strong>
          {administra && <Button icon={<Plus />} onClick={() => setAbierto('nuevo')}>{t('aud.lpa_nuevo_nivel')}</Button>}
        </div>
        <Tabla<NivelLpa> etiqueta={t('aud.lpa_niveles')} filas={niveles} cargando={isLoading} claveDeFila={n => n.id}
          onFila={setAbierto} vacio={{ icono: <Layers />, titulo: t('aud.lpa_sin_niveles') }}
          columnas={[
            { key: 'nivel', label: t('aud.lpa_nivel'), cabeceraDeFila: true },
            { key: 'nombres', label: t('aud.pl_nombre'), render: (_v, n) => textoEn(n.nombres, lang) },
            { key: 'rol', label: t('aud.lpa_rol'), render: (_v, n) => (!n.rol ? '—' : ROLES.includes(n.rol) ? t(`aud.lpa_rol_${n.rol}`) : n.rol) },
            { key: 'frecuencia', label: t('aud.pl_recurrencia'), render: (_v, n) => <code>{n.frecuencia ?? '—'}</code> },
            { key: 'escala_a_nivel', label: t('aud.lpa_escala_a'), render: (_v, n) => n.escala_a_nivel ?? '—' },
            { key: 'planes', label: t('aud.pl_planes'), alinear: 'derecha' },
            { key: 'activo', label: t('aud.estado'), render: (_v, n) => (
              <StatusBadge kind={n.activo ? 'success' : 'neutral'} caps={false}>{t(n.activo ? 'aud.pl_activo' : 'aud.pl_inactivo')}</StatusBadge>) },
          ]} />
      </div>
      <div className="u-stack-12">
        <BarraDeFiltros>
          <strong>{t('aud.lpa_cobertura')}</strong>
          <Select suelto aria-label={t('aud.pl_anio')} value={anio} placeholder={false} onChange={e => setAnio(e.target.value)}
            options={[anioActual - 2, anioActual - 1, anioActual].map(a => ({ value: String(a), label: String(a) }))} />
        </BarraDeFiltros>
        <div className="ds-grid-stats">
          <KpiCard icon={<Layers />} label={t('aud.pl_total')} value={total.total} />
          <KpiCard label={t('aud.pl_cumplimiento')} value={pct(total.a_tiempo, total.vencibles)} />
          <KpiCard label={t('aud.lpa_pct_nok')} value={pct(total.nok, total.respuestas)} warning={total.nok > 0} />
          <KpiCard label={t('aud.lpa_nok_repetidos')} value={total.repetidos} danger={total.repetidos > 0} />
        </div>
        <Tabla<CoberturaNivel> etiqueta={t('aud.lpa_cobertura')} filas={capas} claveDeFila={c => c.nivel}
          vacio={{ icono: <Layers />, titulo: t('aud.pl_sin_datos') }}
          columnas={[
            { key: 'nivel', label: t('aud.lpa_nivel'), cabeceraDeFila: true, render: (_v, c) => `${c.nivel} · ${textoEn(c.nombres, lang)}` },
            { key: 'total', label: t('aud.pl_total'), alinear: 'derecha' },
            { key: 'a_tiempo', label: t('aud.pl_a_tiempo'), alinear: 'derecha' },
            { key: 'tarde', label: t('aud.pl_tarde'), alinear: 'derecha' },
            { key: 'vencida', label: t('aud.pl_vencidas'), alinear: 'derecha' },
            { key: 'cumplimiento', label: t('aud.pl_cumplimiento'), alinear: 'derecha', render: (_v, c) => c.cumplimiento === null ? '—' : `${c.cumplimiento} %` },
            { key: 'ambitos_cubiertos', label: t('aud.lpa_ambitos_cubiertos'), alinear: 'derecha',
              render: (_v, c) => c.ambitos_previstos ? `${c.ambitos_cubiertos} / ${c.ambitos_previstos}` : String(c.ambitos_cubiertos) },
            { key: 'pct_nok', label: t('aud.lpa_pct_nok'), alinear: 'derecha', render: (_v, c) => c.pct_nok === null ? '—' : `${c.pct_nok} %` },
            { key: 'nok_repetidos', label: t('aud.lpa_nok_repetidos'), alinear: 'derecha' },
          ]} />
      </div>
      {abierto && <ModalNivel nivel={abierto === 'nuevo' ? null : abierto} niveles={niveles} onClose={() => setAbierto(null)} />}
    </div>
  )
}

function ModalNivel({ nivel, niveles, onClose }: { nivel: NivelLpa | null; niveles: NivelLpa[]; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { confirmar } = useConfirm()
  const editable = useAuth().puede('auditorias.administrar')
  const [d, setD] = useState({
    nivel: String(nivel?.nivel ?? (Math.max(0, ...niveles.map(n => n.nivel)) + 1)),
    es: nivel?.nombres.es ?? '', en: nivel?.nombres.en ?? '', zh: nivel?.nombres.zh ?? '', rol: nivel?.rol ?? '',
    equipo: nivel?.equipo ?? '', frecuencia: nivel?.frecuencia ?? '', escala_a_nivel: nivel?.escala_a_nivel ? String(nivel.escala_a_nivel) : '',
    activo: nivel?.activo ?? true,
  })
  const set = (k: keyof typeof d, v: string | boolean) => setD(x => ({ ...x, [k]: v }))
  const datos = () => ({
    ...(nivel ? {} : { nivel: Number(d.nivel) }), nombres: { es: d.es, en: d.en, zh: d.zh }, rol: d.rol || null,
    equipo: d.equipo || null, frecuencia: d.frecuencia || null, escala_a_nivel: d.escala_a_nivel ? Number(d.escala_a_nivel) : null,
    activo: d.activo,
  })
  const hecho = () => { qc.invalidateQueries({ queryKey: CLAVES_AUD_PLAN.todo }); onClose() }
  const guardar = useMutation({
    mutationFn: () => nivel ? audPlanApi.editarNivel(nivel.id, datos()) : audPlanApi.crearNivel(datos()),
    onSuccess: hecho, onError: e => toast.error(extractErr(e)),
  })
  const borrar = useMutation({ mutationFn: () => audPlanApi.borrarNivel(nivel!.id), onSuccess: hecho, onError: e => toast.error(extractErr(e)) })
  const completo = IDIOMAS.every(i => d[i].trim())
  return (
    <Modal open title={nivel ? `${t('aud.lpa_nivel')} ${nivel.nivel}` : t('aud.lpa_nuevo_nivel')} onClose={onClose} size="lg" cambiosSinGuardar={editable && completo}>
      <div className="u-stack-12">
        <SoloLectura si={!editable} className="u-stack-12">
        <div className="ui-rejilla-campos">
          <Input label={t('aud.lpa_nivel')} type="number" min={1} max={20} value={d.nivel} disabled={!!nivel} onChange={e => set('nivel', e.target.value)} />
          {IDIOMAS.map(i => <Input key={i} label={`${t('aud.pl_nombre')} (${i.toUpperCase()})`} value={d[i]} required maxLength={200} onChange={e => set(i, e.target.value)} />)}
          <Select label={t('aud.lpa_rol')} value={d.rol} placeholder={t('aud.lpa_sin_rol')} onChange={e => set('rol', e.target.value)}
            options={ROLES.map(r => ({ value: r, label: t(`aud.lpa_rol_${r}`) }))} />
          <Input label={t('aud.lpa_equipo')} value={d.equipo} maxLength={100} onChange={e => set('equipo', e.target.value)} />
          <Select label={t('aud.lpa_escala_a')} value={d.escala_a_nivel} placeholder={t('aud.lpa_sin_escalado')} onChange={e => set('escala_a_nivel', e.target.value)}
            options={niveles.filter(n => n.nivel !== nivel?.nivel).map(n => ({ value: String(n.nivel), label: String(n.nivel) }))} />
        </div>
        <Input label={t('aud.pl_recurrencia')} value={d.frecuencia} maxLength={300} hint={t('aud.pl_regla_ayuda')}
          onChange={e => set('frecuencia', e.target.value.toUpperCase())} />
        <Switch label={t('aud.pl_activo')} checked={!!d.activo} onChange={v => set('activo', v)} />
        </SoloLectura>
        {nivel && nivel.planes > 0 && <Aviso tono="info">{t('aud.lpa_nivel_con_planes', { n: nivel.planes })}</Aviso>}
        <PieDeModal>
          {editable && <Button disabled={!completo} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('aud.pl_guardar')}</Button>}
          {editable && nivel && <Button variant="danger" icon={<Trash2 />} loading={borrar.isPending} onClick={async () => {
            if (await confirmar({ title: t('aud.lpa_borrar_nivel'), message: t('aud.lpa_borrar_nivel_ayuda'), danger: true, confirmLabel: t('aud.pl_borrar') })) borrar.mutate()
          }}>{t('aud.pl_borrar')}</Button>}
          <Button variant="secondary" onClick={onClose}>{t(editable ? 'aud.cancelar' : 'common.close')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

