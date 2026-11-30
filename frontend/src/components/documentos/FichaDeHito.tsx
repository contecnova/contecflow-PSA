/**
 * Ficha de un hito (F5 del gestor documental, docs/DOCUMENTOS.md §26.10): no había ficha de hito; el hito se veía
 * solo como tarjeta en «Facturación por hito» (`MilestoneBillingPage`, también pestaña Hitos del proyecto). Esta
 * ficha es un cajón con dos pestañas:
 * - Resumen: estado de facturación, fecha límite, importe o porcentaje, descripción.
 * - Documentos: el MISMO explorador de las fichas (`DocumentosDeFicha`) con `GET /documents/by-milestone/{id}`;
 *   lo que se sube desde aquí va con `milestone_id` y el proyecto del hito (`project_id`), y queda enlazado (D13).
 */
import { useState, type ReactNode } from 'react'
import { Files, Flag, Info, X } from 'lucide-react'
import { Drawer, IconButton, Section, Tabs } from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import { fmtDate } from '../../utils/helpers'
import type { HitoDeFacturacion } from '../../services/api/tipos-finanzas'
import { DocumentosDeFicha } from './ExploradorDeDocumentos'

export default function FichaDeHito({ hito, estado, importe, proyecto, pestanaInicial = 'resumen', onClose }: {
  hito: Pick<HitoDeFacturacion, 'id' | 'project_id' | 'name' | 'description' | 'due_date'>
  /** Pastilla del estado de facturación (la de la pantalla que la abre). */
  estado?: ReactNode
  /** Importe o porcentaje ya formateado. */
  importe?: string | null
  proyecto?: string | null
  pestanaInicial?: 'resumen' | 'documentos'
  onClose: () => void
}) {
  const { t } = useAppLang()
  const [pestana, setPestana] = useState<string>(pestanaInicial)
  const pestanas = [
    { id: 'resumen', label: t('documentos.hito_resumen'), icon: <Info /> },
    { id: 'documentos', label: t('documentos.hito_documentos'), icon: <Files /> },
  ]
  return (
    <Drawer onClose={onClose} size="lg" variant="borde" ariaLabel={t('documentos.ficha_de_hito', { nombre: hito.name })} avisarSinGuardar={false}>
      <div className="doc-ficha">
        <header className="doc-ficha__cabecera">
          <span className="doc-icono doc-icono--otro"><Flag aria-hidden="true" /></span>
          <div className="doc-ficha__titulos">
            <h2 className="doc-ficha__titulo">{hito.name}</h2>
            <p className="doc-ayuda">{[t('documentos.hito'), proyecto].filter(Boolean).join(' · ')}</p>
            {estado && <div className="u-wrap-6">{estado}</div>}
          </div>
          <IconButton ariaLabel={t('documentos.cerrar')} onClick={onClose} data-cierra-dialogo=""><X /></IconButton>
        </header>
        <Tabs items={pestanas} active={pestana} onChange={setPestana} ariaLabel={t('documentos.secciones_de_la_ficha')} />
        <div className="doc-ficha__cuerpo">
          {pestana === 'resumen' && (
            <Section title={t('documentos.hito_resumen')}>
              <div className="u-stack-8">
                <p>{t('documentos.hito_fecha_limite', { fecha: hito.due_date ? fmtDate(hito.due_date) : '—' })}</p>
                {importe && <p>{t('documentos.hito_importe', { importe })}</p>}
                {hito.description && <p className="doc-ayuda">{hito.description}</p>}
              </div>
            </Section>
          )}
          {pestana === 'documentos' && <DocumentosDeFicha entidad="milestone" id={hito.id} proyectoId={hito.project_id} />}
        </div>
      </div>
    </Drawer>
  )
}
