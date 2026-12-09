/**
 * Configuración → Seguridad → Cifrado en reposo (PENDIENTE 54, docs/seguridad/cifrado_en_reposo.md).
 *
 * - Clave de la empresa con su KMS (local con clave de .env, AWS KMS, Azure Key Vault o Google Cloud KMS):
 *   alta y rotación (nueva versión; la anterior queda retirada y sigue abriendo lo suyo).
 * - Comprobar cada versión con su KMS, recifrar los secretos con la activa e informe firmado (Ed25519) que se
 *   descarga y se verifica sin acceso al sistema.
 * Nunca se ve la clave de datos ni su sobre: versión, proveedor, referencia enmascarada y huella.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { KeyRound, ShieldCheck, FileDown, RefreshCw } from 'lucide-react'
import {
  Aviso, Button, EmptyState, Input, Section, Select, Spinner, StatusBadge, Tabla, type ColumnaTabla,
} from '../../components/ui'
import { confirmar } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { cifradoApi, type ClaveDeCifrado, type InformeDeCifrado } from '../../services/api/certificar'

const CLAVE = ['cifrado-claves']

function descargar(doc: InformeDeCifrado) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(doc, null, 2)], { type: 'application/json' }))
  const a = document.createElement('a')
  a.href = url
  a.download = `informe-cifrado-${doc.generated_at.slice(0, 10)}.json`
  a.click()
  URL.revokeObjectURL(url)
}

export default function CifradoSection() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: CLAVE, queryFn: () => cifradoApi.estado() })
  const [proveedor, setProveedor] = useState('')
  const [referencia, setReferencia] = useState('')
  const [informe, setInforme] = useState<InformeDeCifrado | null>(null)
  const err = (e: unknown) => toast.error(extractErr(e, t('cifrado.err')))
  const crear = useMutation({
    mutationFn: (p: string) => cifradoApi.crear(p, p === 'local' ? null : (referencia.trim() || null)),
    onSuccess: c => { toast.success(t('cifrado.creada', { version: c.version })); setReferencia(''); qc.invalidateQueries({ queryKey: CLAVE }) },
    onError: err,
  })
  const comprobar = useMutation({
    mutationFn: () => cifradoApi.comprobar(),
    onSuccess: r => {
      const malas = r.filter(c => !c.ok)
      if (malas.length) toast.error(t('cifrado.comprobacion_mal', { versiones: malas.map(c => c.version).join(', ') }))
      else toast.success(t('cifrado.comprobacion_ok', { n: r.length }))
      qc.invalidateQueries({ queryKey: CLAVE })
    },
    onError: err,
  })
  const recifrar = useMutation({
    mutationFn: () => cifradoApi.recifrar(),
    onSuccess: r => toast.success(t('cifrado.recifrados', { n: r.recifrados, version: r.version, ilegibles: r.ilegibles })),
    onError: err,
  })
  const generar = useMutation({ mutationFn: () => cifradoApi.informe(), onSuccess: setInforme, onError: err })

  if (q.isLoading) return <Spinner label={t('cifrado.cargando')} />
  const d = q.data
  if (!d) return <Aviso tono="peligro">{extractErr(q.error, t('cifrado.err'))}</Aviso>
  const activa = d.claves.find(c => c.estado === 'activa')
  const elegido = proveedor || d.proveedores[0] || ''

  const alta = async () => {
    if (activa && !await confirmar({ title: t('cifrado.rotar_titulo'), message: t('cifrado.rotar_d', { version: activa.version }),
      confirmLabel: t('cifrado.rotar') })) return
    crear.mutate(elegido)
  }

  const columnas: ColumnaTabla<ClaveDeCifrado>[] = [
    { key: 'version', label: t('cifrado.col_version'), render: (_: never, c) => `v${c.version}` },
    { key: 'proveedor', label: t('cifrado.col_proveedor'), render: (_: never, c) => t(`cifrado.proveedor_${c.proveedor}`, c.proveedor) },
    { key: 'referencia', label: t('cifrado.col_referencia'), render: (_: never, c) => c.referencia ?? '—' },
    { key: 'estado', label: t('cifrado.col_estado'), render: (_: never, c) =>
      <StatusBadge kind={c.estado === 'activa' ? 'success' : 'neutral'}>{t(`cifrado.estado_${c.estado}`)}</StatusBadge> },
    { key: 'huella', label: t('cifrado.col_huella'), render: (_: never, c) => <span className="u-mono">{c.huella}</span> },
    { key: 'fechas', label: t('cifrado.col_fechas'), render: (_: never, c) => (
      <span>{fmtDateTime(c.creada_el)}{c.comprobada_el && <><br /><span className="u-text2-sm">{t('cifrado.comprobada', { fecha: fmtDateTime(c.comprobada_el) })}</span></>}</span>) },
  ]

  return (
    <div className="u-stack-16">
      <Aviso tono="info">{t('cifrado.explicacion')}</Aviso>
      {!d.local_configurada && <Aviso tono="aviso">{t('cifrado.local_sin_clave')}</Aviso>}
      <Section title={activa ? t('cifrado.rotar_seccion', { version: activa.version }) : t('cifrado.alta_seccion')}
        subtitle={t('cifrado.alta_d')}>
        <div className="u-stack-10">
          <Select label={t('cifrado.col_proveedor')} value={elegido} onChange={e => setProveedor(e.target.value)}
            options={d.proveedores.map(p => ({ value: p, label: t(`cifrado.proveedor_${p}`, p) }))} />
          {elegido !== 'local' && (
            <Input label={t('cifrado.col_referencia')} value={referencia} required onChange={e => setReferencia(e.target.value)}
              hint={t(`cifrado.referencia_${elegido}`, t('cifrado.referencia_d'))} />
          )}
          <div>
            <Button icon={<KeyRound />} loading={crear.isPending} onClick={() => { void alta() }}>
              {activa ? t('cifrado.rotar') : t('cifrado.alta')}</Button>
          </div>
        </div>
      </Section>
      <Section title={t('cifrado.claves')}
        actions={<div className="u-row-6">
          <Button size="sm" variant="secondary" icon={<ShieldCheck />} disabled={!d.claves.length} loading={comprobar.isPending}
            onClick={() => comprobar.mutate()}>{t('cifrado.comprobar')}</Button>
          <Button size="sm" variant="secondary" icon={<RefreshCw />} disabled={!activa} loading={recifrar.isPending}
            onClick={() => recifrar.mutate()}>{t('cifrado.recifrar')}</Button>
        </div>}>
        {d.claves.length === 0
          ? <EmptyState compacto title={t('cifrado.sin_claves')} />
          : <Tabla etiqueta={t('cifrado.claves')} columnas={columnas} filas={d.claves} />}
      </Section>
      <Section title={t('cifrado.informe')} subtitle={t('cifrado.informe_d')}
        actions={<Button size="sm" icon={<FileDown />} loading={generar.isPending} onClick={() => generar.mutate()}>{t('cifrado.generar')}</Button>}>
        {informe && (
          <div className="u-stack-10">
            {informe.avisos.length === 0
              ? <Aviso tono="exito">{t('cifrado.sin_avisos')}</Aviso>
              : <Aviso tono="aviso" titulo={t('cifrado.avisos')}>
                  <ul>{informe.avisos.map(a => <li key={a}>{t(`cifrado.aviso_${a}`, a)}</li>)}</ul>
                </Aviso>}
            <p>{t('cifrado.resumen', {
              version: informe.version_activa ?? '—', sobres: informe.secretos.sobre ?? 0,
              otros: Object.entries(informe.secretos).filter(([k]) => k !== 'sobre').reduce((s, [, n]) => s + n, 0),
              cifrados: informe.ficheros.cifrados, comprobados: informe.ficheros.comprobados,
            })}</p>
            <div><Button size="sm" variant="secondary" icon={<FileDown />} onClick={() => descargar(informe)}>{t('cifrado.descargar')}</Button></div>
          </div>
        )}
      </Section>
    </div>
  )
}
