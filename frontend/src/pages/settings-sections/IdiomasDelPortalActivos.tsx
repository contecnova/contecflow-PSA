// PENDIENTE 97 (21-12-2026, docs/DECISIONES.md §14): idiomas que ofrece el portal de clientes de la empresa.
// Casillas con los 8 idiomas del portal y el de por defecto (uno de los activos). Se guardan los dos a la vez
// (`PUT /settings/portal-languages`): el servidor responde 422 con código si no queda ninguno activo o el de por
// defecto no está entre ellos. Los idiomas de operador (es/en/zh) no se tocan aquí.
import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Save } from 'lucide-react'
import { Aviso, Button, GrupoDeOpciones, Section, Select, Spinner } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { nombreDeIdioma } from '../../hooks/useTraduccion'
import { settingsApi } from '../../services/api'
import { extractErr } from '../../utils/helpers'

const CLAVE = ['settings-portal-languages']

export default function IdiomasDelPortalActivos() {
  const { t, lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: CLAVE,
    queryFn: () => settingsApi.idiomasDelPortal().then(r => r.data),
  })
  const [activos, setActivos] = useState<string[]>([])
  const [porDefecto, setPorDefecto] = useState('')
  useEffect(() => {
    if (!data) return
    setActivos(data.idiomas_activos)
    setPorDefecto(data.idioma_por_defecto)
  }, [data])

  const { mutate: guardar, isPending } = useMutation({
    mutationFn: () => settingsApi.guardarIdiomasDelPortal({ idiomas_activos: activos, idioma_por_defecto: porDefecto }).then(r => r.data),
    onSuccess: guardado => {
      qc.setQueryData(CLAVE, { ...data, ...guardado })
      toast.success(t('idiomas_del_portal.guardado'))
    },
    onError: (e: unknown) => toast.error(extractErr(e, t('idiomas_del_portal.al_menos_uno'))),
  })

  if (isLoading || !data) return <Section title={t('idiomas_del_portal.titulo')}><Spinner /></Section>

  // El orden de los 8 lo pone el servidor; el de por defecto solo entre los marcados.
  const todos = data.idiomas_del_portal
  const cambiarActivos = (marcados: string[]) => {
    const ordenados = todos.filter(c => marcados.includes(c))
    setActivos(ordenados)
    if (!ordenados.includes(porDefecto)) setPorDefecto(ordenados[0] ?? '')
  }
  const vacio = activos.length === 0

  return (
    <Section title={t('idiomas_del_portal.titulo')} subtitle={t('idiomas_del_portal.ayuda')}
      actions={<Button icon={<Save />} loading={isPending} disabled={vacio || !porDefecto} onClick={() => guardar()}>{t('idiomas_del_portal.guardar')}</Button>}>
      <div className="u-stack-12">
        <GrupoDeOpciones tipo="checkbox" forma="chips" leyenda={t('idiomas_del_portal.activos')}
          opciones={todos.map(c => ({ valor: c, titulo: nombreDeIdioma(c, lang) }))}
          valor={activos} onChange={cambiarActivos} />
        {vacio && <Aviso tono="aviso">{t('idiomas_del_portal.al_menos_uno')}</Aviso>}
        <Select label={t('idiomas_del_portal.por_defecto')} hint={t('idiomas_del_portal.ayuda_por_defecto')} placeholder={false}
          value={porDefecto} disabled={vacio} onChange={e => setPorDefecto(e.target.value)}
          options={activos.map(c => ({ value: c, label: nombreDeIdioma(c, lang) }))} />
      </div>
    </Section>
  )
}
