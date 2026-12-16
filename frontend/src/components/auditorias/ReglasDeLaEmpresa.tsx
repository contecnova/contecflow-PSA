/**
 * Reglas de auditoría de la empresa (`PATCH /auditorias/configuracion/planificacion`, `auditorias.administrar`):
 * espera hasta verificar la eficacia, firma, independencia, segregación de formularios y proyecto de las acciones.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, Card, Input, SelectRico, Switch } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useListaDeProyectos } from '../../hooks/useListas'
import { extractErr } from '../../utils/helpers'
import { CLAVES_AUD_PLAN, audPlanApi } from '../../services/api/auditoriasPlanificacion'
import type { ConfigPlanificacion } from '../../services/api/auditoriasPlanificacion'

const REGLAS = [
  ['firma_exigida', 'cfg_firma_exigida'],
  ['independencia_por_defecto', 'cfg_independencia'],
  ['disenador_no_publica', 'cfg_disenador_no_publica'],
] as const

export function ReglasDeLaEmpresa({ config }: { config: ConfigPlanificacion }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: proyectos = [] } = useListaDeProyectos()
  const [cambios, setCambios] = useState<Partial<ConfigPlanificacion>>({})
  const actual = { ...config, ...cambios }
  const set = (d: Partial<ConfigPlanificacion>) => setCambios(x => ({ ...x, ...d }))
  const guardar = useMutation({
    mutationFn: () => audPlanApi.guardarConfiguracion(cambios),
    onSuccess: nueva => { qc.setQueryData(CLAVES_AUD_PLAN.configuracion, nueva); setCambios({}); toast.success(t('aud.guardado')) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Card>
      <div className="u-stack-12">
        <strong>{t('aud.reglas_empresa')}</strong>
        <div className="ui-rejilla-campos">
          <Input label={t('aud.cfg_dias_verificacion')} hint={t('aud.cfg_dias_verificacion_ayuda')} type="number" min={0} max={365}
            value={actual.dias_verificacion_eficacia} onChange={e => set({ dias_verificacion_eficacia: Number(e.target.value || 0) })} />
          <SelectRico label={t('aud.cfg_proyecto_acciones')} hint={t('aud.cfg_proyecto_acciones_ayuda')}
            valor={actual.proyecto_acciones_id ?? ''} onChange={v => set({ proyecto_acciones_id: v || null })}
            opciones={[{ valor: '', etiqueta: t('aud.cfg_sin_proyecto') }, ...proyectos.map(p => ({ valor: p.id, etiqueta: `${p.code} · ${p.name}` }))]} />
        </div>
        {REGLAS.map(([campo, texto]) => (
          <Switch key={campo} label={t(`aud.${texto}`)} ayuda={t(`aud.${texto}_ayuda`)} checked={actual[campo]}
            onChange={v => set({ [campo]: v })} />))}
        <div className="frm-fila">
          <Button disabled={!Object.keys(cambios).length} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('aud.pl_guardar')}</Button>
        </div>
      </div>
    </Card>
  )
}
