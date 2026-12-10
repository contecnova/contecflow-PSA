/**
 * Enlace del auditor externo (`/auditoria-externa/:token`, sin sesión; docs/AUDITORIAS.md §14).
 *
 * Si la empresa lo exige, primero un código de un solo uso que llega a su correo (intentos limitados; la sesión que
 * abre vive solo en esta pestaña). Después, SOLO su alcance (una auditoría o las de un plan) y el ejecutor externo,
 * que es la misma pantalla y la misma evaluación que dentro. Todo lo que consulta y hace queda registrado.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { ArrowLeft, KeyRound, Mail, ShieldCheck } from 'lucide-react'
import { Aviso, Button, Card, Cargando, EmptyState, Input, Page, StatusBadge, Tabla } from '../../components/ui'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDate, fmtDateTime } from '../../utils/helpers'
import { resolverIdioma } from '../../i18n/cadenaDeIdioma'
import { enlaceApi, fijarSesionExterna } from '../../services/api/auditoriasExternos'
import type { ResumenExterno } from '../../services/api/auditoriasExternos'
import EjecutorExterno from '../../components/auditorias/EjecutorExterno'
import { textoEn } from '../../components/auditorias/comun'

export default function AuditorExternoPage(): JSX.Element {
  const t = useAppT()
  const { token = '' } = useParams()
  const qc = useQueryClient()
  const enlace = enlaceApi(token)
  const clave = ['aud', 'enlace', token] as const
  const [elegida, setElegida] = useState<string | null>(null)
  const [codigo, setCodigo] = useState('')
  const [enviado, setEnviado] = useState<string | null>(null)
  const { data, isLoading, isError, error } = useQuery({ queryKey: [...clave, 'inicio'], queryFn: enlace.inicio, retry: false })
  const pedir = useMutation({ mutationFn: enlace.pedirCodigo, onSuccess: d => setEnviado(d.correo ?? '') })
  const verificar = useMutation({
    mutationFn: () => enlace.verificar(codigo.trim()),
    onSuccess: d => { fijarSesionExterna(d.sesion); setCodigo(''); qc.invalidateQueries({ queryKey: clave }) },
  })
  if (isLoading) return <Cargando />
  if (isError || !data) return <EmptyState icon={<ShieldCheck />} title={t('aud.ext_enlace_no_valido')}
    description={extractErr(error) || t('aud.ext_enlace_no_valido_desc')} />
  const subtitulo = t('aud.ext_subtitulo', { auditor: data.auditor ?? '', hasta: fmtDateTime(data.hasta) })
  if (data.requiere_codigo) {
    return (
      <Page icon={<ShieldCheck size={18} />} title={t('aud.ext_titulo')} subtitle={subtitulo}>
        <Card>
          <div className="u-stack-12">
            <p>{t('aud.ext_codigo_ayuda')}</p>
            <Button variant="secondary" icon={<Mail />} loading={pedir.isPending} onClick={() => pedir.mutate()}>
              {t('aud.ext_pedir_codigo')}</Button>
            {enviado !== null && <Aviso tono="info">{t('aud.ext_codigo_enviado', { correo: enviado || '—' })}</Aviso>}
            {pedir.isError && <Aviso tono="peligro">{extractErr(pedir.error)}</Aviso>}
            <Input label={t('aud.ext_codigo')} value={codigo} inputMode="numeric" autoComplete="one-time-code" maxLength={12}
              onChange={e => setCodigo(e.target.value)} />
            <Button icon={<KeyRound />} disabled={codigo.trim().length < 4} loading={verificar.isPending}
              onClick={() => verificar.mutate()}>{t('aud.ext_entrar')}</Button>
            {verificar.isError && <Aviso tono="peligro">{extractErr(verificar.error)}</Aviso>}
          </div>
        </Card>
      </Page>
    )
  }
  const lista = data.auditorias ?? []
  const actual = elegida ?? (lista.length === 1 ? lista[0].id : null)
  return (
    <Page icon={<ShieldCheck size={18} />} title={t('aud.ext_titulo')} subtitle={subtitulo}
      actions={actual && lista.length > 1
        ? <Button variant="secondary" icon={<ArrowLeft />} onClick={() => setElegida(null)}>{t('aud.ext_volver')}</Button> : undefined}>
      <Card><p className="frm-apagado">{t(data.modo === 'lectura' ? 'aud.ext_aviso_lectura' : 'aud.ext_aviso_registro')}</p></Card>
      {actual
        ? <EjecutorExterno canal={enlace.canal} auditoriaId={actual} clave={clave} t={t} mensajeDeError={e => extractErr(e)}
            idioma={data.idioma ?? undefined} />
        : lista.length === 0
          ? <EmptyState icon={<ShieldCheck />} title={t('aud.ext_sin_auditorias')} />
          : <Tabla<ResumenExterno> etiqueta={t('aud.ext_titulo')} filas={lista} onFila={f => setElegida(f.id)}
              columnas={[
                { key: 'codigo', label: t('aud.codigo'), cabeceraDeFila: true },
                { key: 'tipo_nombres', label: t('aud.tipo'), render: (_v, f) => textoEn(f.tipo_nombres, data.idioma ?? resolverIdioma()) },
                { key: 'fecha_prevista', label: t('aud.fecha_prevista'), render: (_v, f) => fmtDate(f.fecha_prevista) },
                { key: 'estado', label: t('aud.estado'), render: (_v, f) => <StatusBadge kind="neutral" caps={false}>{t(`aud.estado_${f.estado}`)}</StatusBadge> },
              ]} />}
    </Page>
  )
}
