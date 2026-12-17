/**
 * Obligaciones regulatorias NIS2 (§3.8): incidente notificable enlazado a un ticket del Service
 * Desk con los relojes de 24 h (alerta temprana), 72 h (notificación) y 1 mes (informe final),
 * plantillas de notificación a la autoridad y registro de comunicaciones.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Plus, Siren } from 'lucide-react'
import { Button, Modal, Tabla } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { fmtDateTime } from '../../utils/helpers'
import { CLAVES_CERT, certApi } from '../../services/api/certificaciones'
import type { Incidente } from '../../services/api/certificaciones'
import FichaDeIncidente, { CeldaReloj, FormularioDeIncidente } from './FichaDeIncidente'
import { useFichaEnUrl } from '../../hooks/useFichaEnUrl'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import type { PropsDePestana } from './comun'

export default function Nis2Cert({ programaId }: PropsDePestana) {
  const t = useAppT()
  const { puede } = useAuth()
  const gestionar = puede('certificaciones.gestionar')
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_CERT.incidentes, queryFn: certApi.incidentes })
  const [nuevo, setNuevo] = useState(false)
  const [abierto, abrir, cerrar] = useFichaEnUrl()
  return (
    <div className="u-stack-12">
      <p className="cert-apagado">{t('cert.nis2_ayuda')}</p>
      {gestionar && <div className="cert-acciones"><Button icon={<Plus />} onClick={() => setNuevo(true)}>{t('cert.incidente_nuevo')}</Button></div>}
      <Tabla<Incidente> etiqueta={t('cert.incidentes')} filas={data} cargando={isLoading} onFila={i => abrir(i.id)}
        vacio={{ icono: <Siren />, titulo: t('cert.sin_incidentes') }}
        columnas={[
          { key: 'codigo', label: t('cert.codigo'), cabeceraDeFila: true },
          { key: 'titulo', label: t('cert.titulo'), render: (_v, i) => (
            <div className="cert-celda"><span>{i.titulo}</span>{i.ticket && <EnlaceAFicha className="cert-apagado" tipo="ticket" id={i.ticket.id} nombre={i.ticket.number} />}</div>) },
          { key: 'detectado_en', label: t('cert.detectado'), render: (_v, i) => fmtDateTime(i.detectado_en) },
          { key: 'alerta', label: t('cert.reloj_alerta'), sortable: false, render: (_v, i) => <CeldaReloj reloj={i.relojes.alerta} /> },
          { key: 'notificacion', label: t('cert.reloj_notificacion'), sortable: false, render: (_v, i) => <CeldaReloj reloj={i.relojes.notificacion} /> },
          { key: 'informe_final', label: t('cert.reloj_informe_final'), sortable: false, render: (_v, i) => <CeldaReloj reloj={i.relojes.informe_final} /> },
          { key: 'estado', label: t('cert.estado'), render: (_v, i) => t(`cert.nis2_estado_${i.estado}`) },
        ]} />
      {nuevo && (
        <Modal open title={t('cert.incidente_nuevo')} subtitle={t('cert.incidente_ayuda')} onClose={() => setNuevo(false)} size="lg">
          <FormularioDeIncidente programaId={programaId} onHecho={() => setNuevo(false)} onCancelar={() => setNuevo(false)} />
        </Modal>)}
      {abierto && <FichaDeIncidente id={abierto} onClose={cerrar} />}
    </div>
  )
}
