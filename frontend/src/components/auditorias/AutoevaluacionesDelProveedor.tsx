/**
 * Pestaña «Autoevaluaciones» del portal del proveedor (`/supplier-portal?seccion=autoevaluaciones`, docs/AUDITORIAS.md
 * §14): lo que la empresa le ha asignado a SU proveedor y el ejecutor externo (misma pantalla y misma evaluación que
 * dentro). Textos del operador (es/en/zh), que es la interfaz del portal del proveedor. Solo kit.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ClipboardCheck } from 'lucide-react'
import { Button, StatusBadge, Tabla } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { canalDelProveedor, listaDelProveedor } from '../../services/api/auditoriasExternos'
import type { ResumenExterno } from '../../services/api/auditoriasExternos'
import EjecutorExterno from './EjecutorExterno'
import { textoEn } from './comun'

const CLAVE = ['supplier-portal', 'autoevaluaciones'] as const

export default function AutoevaluacionesDelProveedor() {
  const t = useAppT()
  const [elegida, setElegida] = useState<string | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: [...CLAVE, 'lista'], queryFn: listaDelProveedor })
  if (elegida) {
    return (
      <div className="u-stack-12">
        <div><Button variant="secondary" icon={<ArrowLeft />} onClick={() => setElegida(null)}>{t('aud.ext_volver')}</Button></div>
        <EjecutorExterno canal={canalDelProveedor} auditoriaId={elegida} clave={CLAVE} t={t} mensajeDeError={e => extractErr(e)} />
      </div>
    )
  }
  return (
    <Tabla<ResumenExterno> etiqueta={t('aud.ext_autoevaluaciones')} filas={data} cargando={isLoading} claveDeFila={a => a.id}
      onFila={a => setElegida(a.id)} vacio={{ icono: <ClipboardCheck />, titulo: t('aud.ext_portal_vacio') }}
      columnas={[
        { key: 'codigo', label: t('aud.codigo'), cabeceraDeFila: true, render: (_v, a) => `${a.codigo}${a.titulo ? ` · ${a.titulo}` : ''}` },
        { key: 'tipo_nombres', label: t('aud.tipo'), render: (_v, a) => textoEn(a.tipo_nombres, a.idioma) },
        { key: 'ventana_hasta', label: t('aud.ext_fecha_limite'), render: (_v, a) => fmtDate(a.ventana_hasta ?? a.fecha_prevista) },
        { key: 'estado', label: t('aud.estado'), render: (_v, a) => <StatusBadge kind="neutral" caps={false}>{t(`aud.estado_${a.estado}`)}</StatusBadge> },
      ]} />
  )
}

