/**
 * PortalAutoevaluaciones — autoevaluaciones que la empresa asigna a la empresa cliente (Auditorías F5,
 * docs/AUDITORIAS.md §14). Lista de las de SU empresa cliente y el ejecutor externo: la misma pantalla y la misma
 * evaluación que dentro, con los textos en los 8 idiomas del portal (claves `autoeval.*`; los textos del formulario,
 * en el idioma del portal si la versión lo trae). Solo lo suyo: el servidor acota a su empresa cliente.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ClipboardCheck } from 'lucide-react'
import { Button, StatusBadge, Tabla } from '../../components/ui'
import { fmtDate } from '../../utils/helpers'
import { CLIENT_API, useErrorDelPortal, useIdiomaDelPortal, useLang } from './portalClientContext'
import { PortalPageHeader } from './PortalUI'
import { canalDelCliente, listaDelCliente } from '../../services/api/auditoriasExternos'
import type { ResumenExterno } from '../../services/api/auditoriasExternos'
import EjecutorExterno from '../../components/auditorias/EjecutorExterno'
import { textoEn } from '../../components/auditorias/comun'

const CLAVE = ['portal-autoevaluaciones'] as const
const canal = canalDelCliente(CLIENT_API)

export function PortalAutoevaluaciones() {
  const tp = useLang()
  const idioma = useIdiomaDelPortal()
  const error = useErrorDelPortal()
  const [elegida, setElegida] = useState<string | null>(null)
  // El ejecutor usa las claves del operador (`frm.*`, `aud.*`); en el portal van con el prefijo `autoeval.`.
  const t = (clave: string, params?: Record<string, string | number>) => tp(`autoeval.${clave}`, params)
  const { data = [], isLoading } = useQuery({ queryKey: [...CLAVE, 'lista'], queryFn: () => listaDelCliente(CLIENT_API) })
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={tp('autoeval.titulo')} subtitle={tp('autoeval.subtitulo')} />
      {elegida
        ? <>
            <div><Button variant="secondary" icon={<ArrowLeft />} onClick={() => setElegida(null)}>{tp('autoeval.volver')}</Button></div>
            <EjecutorExterno canal={canal} auditoriaId={elegida} clave={CLAVE} t={t} idioma={idioma}
              mensajeDeError={e => error(e, tp('autoeval.error'))} />
          </>
        : <Tabla<ResumenExterno> etiqueta={tp('autoeval.titulo')} filas={data} cargando={isLoading} claveDeFila={a => a.id}
            onFila={a => setElegida(a.id)} vacio={{ icono: <ClipboardCheck />, titulo: tp('autoeval.vacio') }}
            columnas={[
              { key: 'codigo', label: tp('autoeval.codigo'), cabeceraDeFila: true, render: (_v, a) => `${a.codigo}${a.titulo ? ` · ${a.titulo}` : ''}` },
              { key: 'tipo_nombres', label: tp('autoeval.tipo'), render: (_v, a) => textoEn(a.tipo_nombres, idioma) },
              { key: 'ventana_hasta', label: tp('autoeval.fecha_limite'), render: (_v, a) => fmtDate(a.ventana_hasta ?? a.fecha_prevista) },
              { key: 'estado', label: tp('autoeval.estado'), render: (_v, a) => (
                <StatusBadge kind="neutral" caps={false}>{tp(`autoeval.aud.estado_${a.estado}`)}</StatusBadge>) },
            ]} />}
    </div>
  )
}
