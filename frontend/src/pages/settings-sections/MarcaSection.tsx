/**
 * Marca de la empresa en los documentos (revisión 2026-11).
 *
 * `org_brandings` tenía API (`/orgs/{id}/branding`) y ninguna pantalla. Lo que
 * la lee, medido: los PDF (facturas, informes) con el nombre y tres colores
 * (`app/services/_pdf_marca.py`). Por eso aquí sólo están esos cuatro campos:
 * los demás de la API no los usa nada y editarlos no cambiaría nada.
 *
 * 16-11-2026: botones del kit (Guardar / Restablecer) y campos con .ds-input.
 * Los colores fijos de la vista previa son los de los PDF por defecto (dato
 * de marca, no colores de la interfaz).
 *
 * PENDIENTE 96 (21-12-2026): el logotipo de la empresa. Se sube con
 * `BotonFichero` (PNG, JPEG o WebP; el servidor valida tipo real y tamaño, el
 * máximo lo dice `logotipo_max_mb`) y sale en la cabecera de la aplicación, en
 * los PDF y en el portal de clientes. Se puede quitar; sin él, todo como antes.
 */
import { type CSSProperties, useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useAuth } from '../../context/AuthContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { settingsApi } from '../../services/api'
import { extractErr } from '../../utils/helpers'
import { BotonFichero, Button, Input } from '../../components/ui'
import { RotateCcw, Save, Trash2, Upload } from 'lucide-react'
import { MARCA_POR_DEFECTO } from '../../constants/theme'
import { srcDeLaApi } from '../../services/api/urls'
import { confirmar } from '../../context/ConfirmContext'
import './MarcaSection.css'

type Marca = {
  app_name?: string; primary_color?: string | null; accent_color?: string | null; text_color?: string | null; is_default?: boolean
  tiene_logotipo?: boolean; logotipo_url?: string | null; logotipo_max_mb?: number; logotipo_tipos?: string
}
const CAMPOS = ['app_name', 'primary_color', 'accent_color', 'text_color'] as const

export default function MarcaSection() {
  const { t } = useAppLang()
  const { user } = useAuth()
  const toast = useToast()
  const qc = useQueryClient()
  const org = user?.organization_id as string | undefined
  const { data } = useQuery<Marca>({
    queryKey: ['branding', org], enabled: !!org,
    queryFn: () => settingsApi.branding(org as string).then(r => r.data as Marca),
  })
  const [form, setForm] = useState<Record<string, string>>({})
  useEffect(() => {
    if (data) setForm(Object.fromEntries(CAMPOS.map(c => [c, (data[c] as string) || ''])))
  }, [data])
  const guardar = async () => {
    try {
      const limpio = Object.fromEntries(Object.entries(form).filter(([, v]) => v.trim() !== ''))
      await settingsApi.saveBranding(org as string, limpio)
      toast.success(t('marca.guardada')); qc.invalidateQueries({ queryKey: ['branding', org] })
    } catch (e) { toast.error(extractErr(e, 'Error')) }
  }
  const [subiendo, setSubiendo] = useState(false)
  const subirLogotipo = async (fichero: File) => {
    setSubiendo(true)
    try {
      await settingsApi.subirLogotipo(org as string, fichero)
      toast.success(t('marca.logotipo_guardado')); qc.invalidateQueries({ queryKey: ['branding', org] })
    } catch (e) { toast.error(extractErr(e, 'Error')) }
    finally { setSubiendo(false) }
  }
  const quitarLogotipo = async () => {
    if (!(await confirmar({ title: t('marca.logotipo_quitar'), message: t('marca.logotipo_quitar_confirmar'), danger: true }))) return
    try {
      await settingsApi.quitarLogotipo(org as string)
      toast.success(t('marca.logotipo_quitado')); qc.invalidateQueries({ queryKey: ['branding', org] })
    } catch (e) { toast.error(extractErr(e, 'Error')) }
  }
  const restablecer = async () => {
    try { await settingsApi.resetBranding(org as string); qc.invalidateQueries({ queryKey: ['branding', org] }) }
    catch (e) { toast.error(extractErr(e, 'Error')) }
  }
  if (!org || !data) return null
  return (
    <div className="marcsect-envoltorio">
      <p className="marcsect-introduccion">{t('marca.intro')}</p>
      <section className="marcsect-logotipo" aria-label={t('marca.logotipo')}>
        <div className="marcsect-logotipo-marco">
          {data.logotipo_url
            ? <img src={srcDeLaApi(data.logotipo_url)} alt={t('marca.logotipo')} className="marcsect-logotipo-img" />
            : <span className="marcsect-introduccion">{t('marca.logotipo_sin')}</span>}
        </div>
        <div className="marcsect-logotipo-acciones">
          <div className="u-row-8">
            <BotonFichero accept={data.logotipo_tipos || 'image/png,image/jpeg,image/webp'} icon={<Upload />} loading={subiendo}
              onFichero={subirLogotipo}>{t(data.tiene_logotipo ? 'marca.logotipo_cambiar' : 'marca.logotipo_subir')}</BotonFichero>
            {data.tiene_logotipo && (
              <Button variant="secondary" size="sm" icon={<Trash2 />} onClick={quitarLogotipo}>{t('marca.logotipo_quitar')}</Button>
            )}
          </div>
          <p className="marcsect-introduccion">{t('marca.logotipo_ayuda', { mb: data.logotipo_max_mb ?? 1 })}</p>
        </div>
      </section>
      <Input label={t('marca.nombre')} aria-label={t('marca.nombre')} value={form.app_name || ''} onChange={e => setForm(f => ({ ...f, app_name: e.target.value }))} />
      {(['primary_color', 'accent_color', 'text_color'] as const).map(c => (
        <label key={c} className="marcsect-fila-color">
          <input type="color" aria-label={t(`marca.${c}`)} value={/^#[0-9a-f]{6}$/i.test(form[c] || '') ? form[c] : MARCA_POR_DEFECTO.selector}
            onChange={e => setForm(f => ({ ...f, [c]: e.target.value }))} className="marcsect-selector-color" />
          <Input aria-label={t(`marca.${c}`)} value={form[c] || ''} placeholder="#RRGGBB" onChange={e => setForm(f => ({ ...f, [c]: e.target.value }))} className="marcsect-campo2" />
          {t(`marca.${c}`)}
        </label>
      ))}
      <div aria-hidden className="marcsect-vista-previa">
        <div className="marcsect-cabecera-vista-previa marca-section-factura-dinamica" style={{ '--marca-section-background': form.primary_color || MARCA_POR_DEFECTO.fondo, '--marca-section-color': form.text_color || MARCA_POR_DEFECTO.texto } as CSSProperties}>
          {form.app_name || data.app_name} · {t('marca.ejemplo_factura')}
        </div>
        <div className="marcsect-franja-color marca-section-fondo-dinamico" style={{ '--marca-section-background': form.accent_color || 'var(--accent)' } as CSSProperties} />
      </div>
      <div className="u-row-8">
        <Button icon={<Save />} onClick={guardar}>{t('marca.guardar')}</Button>
        {!data.is_default && (
          <Button variant="secondary" icon={<RotateCcw />} onClick={restablecer}>{t('marca.restablecer')}</Button>
        )}
      </div>
    </div>
  )
}
