/**
 * Lo que abre la etiqueta QR de un ámbito (`/auditorias/qr/:codigo`; PENDIENTE 37, docs/AUDITORIAS.md §17.1): al leerla
 * con la cámara del sistema (o desde «Leer QR» de la bandeja) se ve el ámbito y las auditorías suyas que esta persona
 * tiene por hacer. Abrir una lleva el código leído (`?qr=`) a la ficha o al ejecutor móvil, que lo mandan al empezar o
 * enviar: así queda comprobado el sitio también donde el navegador no lee QR (Safari de iOS, Firefox). Código y
 * nombre, nunca ids.
 */
import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { CloudOff, MapPinned, QrCode } from 'lucide-react'
import { Card, Cargando, EmptyState, EnlaceBoton, Page, Tabla } from '../../components/ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import type { ResumenAud } from '../../services/api/auditorias'
import { EstadoAud, textoEn } from '../../components/auditorias/comun'

export default function QrDelAmbitoPage(): JSX.Element {
  const t = useAppT()
  const { lang } = useAppLang()
  const { codigo = '' } = useParams()
  const { data, isLoading, error } = useQuery({ queryKey: CLAVES_AUD.qr(codigo), queryFn: () => audApi.porQr(codigo),
    enabled: !!codigo, retry: false })
  const q = `?qr=${encodeURIComponent(codigo)}`
  const titulo = data ? `${data.ambito.codigo ? `${data.ambito.codigo} · ` : ''}${data.ambito.nombre}` : t('aud.qr_pantalla')
  return (
    <Page icon={<QrCode size={18} />} title={titulo} subtitle={data ? t(`aud.nivel_${data.ambito.nivel}`) : undefined}>
      {isLoading && <Cargando />}
      {error && <EmptyState icon={<QrCode />} title={t('aud.qr_desconocido')} description={extractErr(error)} />}
      {data && (
        <Card>
          <Tabla<ResumenAud> etiqueta={t('aud.qr_por_hacer')} filas={data.auditorias} claveDeFila={a => a.id}
            vacio={{ icono: <MapPinned />, titulo: t('aud.qr_nada_por_hacer') }}
            columnas={[
              { key: 'codigo', label: t('aud.codigo'), cabeceraDeFila: true, render: (_v, a) => `${a.codigo}${a.titulo ? ` · ${a.titulo}` : ''}` },
              { key: 'tipo_nombres', label: t('aud.tipo'), render: (_v, a) => textoEn(a.tipo_nombres, lang) || a.tipo },
              { key: 'fecha_prevista', label: t('aud.fecha_prevista'), render: (_v, a) => fmtDate(a.fecha_prevista) },
              { key: 'estado', label: t('aud.estado'), render: (_v, a) => <EstadoAud valor={a.estado} /> },
              { key: 'id', label: t('aud.qr_abrir'), render: (_v, a) => (
                <span className="frm-fila">
                  <EnlaceBoton to={`/auditorias/${a.id}${q}`} variant="secondary" size="sm">{t('aud.qr_abrir')}</EnlaceBoton>
                  <EnlaceBoton to={`/auditorias/${a.id}/movil${q}`} variant="secondary" size="sm" icon={<CloudOff />}>{t('aud.sc_movil')}</EnlaceBoton>
                </span>) },
            ]} />
        </Card>)}
    </Page>
  )
}
