/**
 * «Formularios de auditoría» (`/auditorias/formularios`; Auditorías F1, docs/AUDITORIAS.md §10).
 *
 * Primera pantalla del módulo Auditorías (D1). En F1 se abre por ruta; el menú «Auditorías» llega
 * en F2 con la ejecución. Pestañas: biblioteca de plantillas (de la empresa y sembradas) y bancos
 * de preguntas. `?plantilla=<id>` abre la ficha con el constructor y `?version=<id>` la versión.
 * Leer: `auditorias.ver`; crear, editar, publicar, importar, generar desde norma y traducir:
 * `auditorias.plantillas` (el servidor lo exige igual).
 */
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ClipboardList, Library, Plus } from 'lucide-react'
import { Button, Page, Tabs } from '../../components/ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import Biblioteca from '../../components/formularios/Biblioteca'
import type { ModalDeBiblioteca } from '../../components/formularios/Biblioteca'
import Bancos from '../../components/formularios/Bancos'
import FichaDePlantilla from '../../components/formularios/FichaDePlantilla'

type Pestana = 'biblioteca' | 'bancos'

export default function FormulariosPage(): JSX.Element {
  const t = useAppT()
  const { puede } = useAuth()
  const editar = puede('auditorias.plantillas')
  const [params, setParams] = useSearchParams()
  const [modal, setModal] = useState<ModalDeBiblioteca>(null)
  const [bancoNuevo, setBancoNuevo] = useState(false)
  const tab: Pestana = params.get('tab') === 'bancos' ? 'bancos' : 'biblioteca'
  const plantilla = params.get('plantilla')
  const cambiar = (valores: Record<string, string | null>) => {
    const sig = new URLSearchParams(params)
    for (const [k, v] of Object.entries(valores)) {
      if (v) sig.set(k, v)
      else sig.delete(k)
    }
    setParams(sig, { replace: true })
  }
  const accion = !editar || plantilla ? undefined : tab === 'biblioteca'
    ? <Button icon={<Plus />} onClick={() => setModal('nueva')}>{t('frm.nueva')}</Button>
    : <Button icon={<Plus />} onClick={() => setBancoNuevo(true)}>{t('frm.banco_nuevo')}</Button>
  return (
    <Page icon={<ClipboardList size={18} />} title={t('frm.titulo')} subtitle={t('frm.subtitulo')} actions={accion}>
      {plantilla
        ? <FichaDePlantilla id={plantilla} versionId={params.get('version')} onVersion={v => cambiar({ version: v })}
            onVolver={() => cambiar({ plantilla: null, version: null })} onAbrir={id => cambiar({ plantilla: id, version: null })} />
        : (<>
            <Tabs ariaLabel={t('frm.titulo')} active={tab} onChange={id => cambiar({ tab: id === 'bancos' ? 'bancos' : null })}
              items={[{ id: 'biblioteca', label: t('frm.biblioteca'), icon: <ClipboardList size={14} /> },
                { id: 'bancos', label: t('frm.bancos'), icon: <Library size={14} /> }]} />
            {tab === 'biblioteca' && <Biblioteca puedeEditar={editar} modal={modal} onModal={setModal}
              onAbrir={id => cambiar({ plantilla: id, version: null })} />}
            {tab === 'bancos' && <Bancos puedeEditar={editar} nuevo={bancoNuevo} onNuevo={setBancoNuevo} />}
          </>)}
    </Page>
  )
}
