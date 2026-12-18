/**
 * Sección «Incrustación de indicadores» de Configuración (`/settings/bi-incrustacion`, PENDIENTE 90, 18-12-2026).
 *
 * Quién puede incrustar la página de indicadores de `/bi/embed/view` (pestaña de Teams, SharePoint, intranet):
 * se suma a `BI_EMBED_FRAME_ANCESTORS` de la instalación. Orígenes del SDK y entrada con SSO externo (emisores
 * de confianza con su secreto compartido: nunca se devuelve; vacío = se conserva el guardado).
 *
 * Escritura: `PUT /bi/embed/config` (`bi.administrar`, validado y auditado sin secretos).
 */
import React, { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Trash2 } from 'lucide-react'
import { biEmbedApi } from '../../services/api'
import type { ConfigDeIncrustacionBi } from '../../services/api/tipos-bi'
import { useAppT } from '../../i18n/AppLangContext'
import { AccionesDeFila, Button, Cargando, Checkbox, EstadoDeError, IconButton, Input, Select, Switch, Textarea } from '../ui'
import { extractErr } from '../../utils/helpers'
import { useToast } from '../../context/ToastContext'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { ALGORITMOS_SSO_BI } from '../../constants/catalogos'

/** La propia aplicación en `csp_frame_ancestors`: se enseña como casilla, no como palabra técnica. */
const PROPIA = 'self'

type Emisor = { issuer: string; algorithm: string; secret: string; puesto: boolean }
type Form = { propia: boolean; sitios: string; origenes: string; sso: boolean; emisores: Emisor[] }

const lineas = (texto: string) => texto.split(/\s*\n\s*/).map(l => l.trim()).filter(Boolean)

const formDe = (c: ConfigDeIncrustacionBi): Form => ({
  propia: c.csp_frame_ancestors.includes(PROPIA),
  sitios: c.csp_frame_ancestors.filter(a => a !== PROPIA).join('\n'),
  origenes: c.allowed_origins.join('\n'),
  sso: c.sso_enabled,
  emisores: c.sso_trusted_issuers.map(e => ({ issuer: e.issuer, algorithm: e.algorithm || ALGORITMOS_SSO_BI[0], secret: '', puesto: Boolean(e.secret) })),
})

const cambioDe = (f: Form): Partial<ConfigDeIncrustacionBi> => ({
  csp_frame_ancestors: [...(f.propia ? [PROPIA] : []), ...lineas(f.sitios)],
  allowed_origins: lineas(f.origenes),
  sso_enabled: f.sso,
  sso_trusted_issuers: f.emisores.map(e => ({ issuer: e.issuer.trim(), algorithm: e.algorithm, secret: e.secret })),
})

export default function ConfigBiIncrustacion() {
  const idCampo = React.useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [form, setForm] = useState<Form | null>(null)

  const { data: config, isLoading, isError, error, refetch } = useQuery({ queryKey: ['bi-embed-config'], queryFn: () => biEmbedApi.getConfig().then(r => r.data) })
  useEffect(() => { if (config) setForm(formDe(config)) }, [config])

  const { mutate: guardar, isPending } = useMutation({
    mutationFn: (f: Form) => biEmbedApi.saveConfig(cambioDe(f)).then(r => r.data),
    onSuccess: () => {
      toast.success(t('dataplatform.incr_guardado'))
      qc.invalidateQueries({ queryKey: ['bi-embed-config'] })
    },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  if (isError) return <EstadoDeError error={error} onReintentar={() => refetch()} />
  if (isLoading || !form) return <Cargando compacto />
  const poner = (cambio: Partial<Form>) => setForm(f => (f ? { ...f, ...cambio } : f))
  const ponerEmisor = (i: number, cambio: Partial<Emisor>) => poner({ emisores: form.emisores.map((e, j) => (j === i ? { ...e, ...cambio } : e)) })
  // Un emisor nuevo necesita su secreto; uno guardado lo conserva si se deja vacío.
  const invalido = form.sso && form.emisores.some(e => !e.issuer.trim() || (!e.puesto && !e.secret))

  return (
    <div className="u-stack-14">
      <Checkbox checked={form.propia} onChange={v => poner({ propia: v })} label={t('dataplatform.incr_propia')} />
      <Textarea label={t('dataplatform.incr_sitios')} id={`${idCampo}-sitios`} rows={3} value={form.sitios}
        onChange={e => poner({ sitios: e.target.value })} hint={t('dataplatform.incr_sitios_ayuda')} />
      <Textarea label={t('dataplatform.incr_origenes')} id={`${idCampo}-origenes`} rows={3} value={form.origenes}
        onChange={e => poner({ origenes: e.target.value })} hint={t('dataplatform.incr_origenes_ayuda')} />
      <Switch checked={form.sso} onChange={v => poner({ sso: v })} label={t('dataplatform.incr_sso')} ayuda={t('dataplatform.incr_sso_ayuda')} />
      {form.sso && (
        <div className="u-stack-14">
          <div className="ds-eyebrow">{t('dataplatform.incr_emisores')}</div>
          {form.emisores.map((e, i) => (
            <div key={i} className="ds-card ds-card--inset">
              <AccionesDeFila>
                <IconButton variante="caja" tono="peligro" ariaLabel={t('dataplatform.incr_quitar_emisor', { nombre: e.issuer || String(i + 1) })}
                  onClick={() => poner({ emisores: form.emisores.filter((_, j) => j !== i) })}><Trash2 aria-hidden /></IconButton>
              </AccionesDeFila>
              <div className="ui-rejilla-campos">
                <Input label={t('dataplatform.incr_emisor')} value={e.issuer} onChange={ev => ponerEmisor(i, { issuer: ev.target.value })} required />
                <Select label={t('dataplatform.incr_firma')} placeholder={false} value={e.algorithm} onChange={ev => ponerEmisor(i, { algorithm: ev.target.value })}
                  options={ALGORITMOS_SSO_BI.map(a => ({ value: a, label: a }))} />
                <Input label={t('dataplatform.incr_secreto')} type="password" autoComplete="off" value={e.secret}
                  onChange={ev => ponerEmisor(i, { secret: ev.target.value })} required={!e.puesto}
                  placeholder={e.puesto ? t('dataplatform.incr_secreto_puesto') : ''} hint={t('dataplatform.incr_secreto_ayuda')} />
              </div>
            </div>
          ))}
          <div>
            <Button variant="secondary" icon={<Plus />} onClick={() => poner({ emisores: [...form.emisores, { issuer: '', algorithm: ALGORITMOS_SSO_BI[0], secret: '', puesto: false }] })}>
              {t('dataplatform.incr_anadir_emisor')}
            </Button>
          </div>
        </div>
      )}
      <div>
        <Button onClick={() => guardar(form)} loading={isPending} disabled={isPending || invalido}>{t('common.save')}</Button>
      </div>
    </div>
  )
}
