/**
 * Botón «Importar» de la lista de cada ficha (PENDIENTE 98): abre el asistente de importación desde Excel.
 * Quien lo pinta decide si se ve (la misma capacidad que dar de alta esa ficha a mano).
 */
import { lazy, Suspense, useState } from 'react'
import { FileSpreadsheet } from 'lucide-react'
import { Button } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import type { ResultadoDeImportacion, TipoDeImportacion } from '../../services/api/importar'

const AsistenteDeImportacion = lazy(() => import('./AsistenteDeImportacion'))

export default function BotonImportar({ tipo, onImportado }: {
  tipo: TipoDeImportacion
  onImportado?: (resultado: ResultadoDeImportacion) => void
}) {
  const t = useAppT()
  const [abierto, setAbierto] = useState(false)
  return (
    <>
      <Button variant="secondary" icon={<FileSpreadsheet />} title={t('importar.boton_ayuda')} onClick={() => setAbierto(true)}>
        {t('importar.boton')}
      </Button>
      {abierto && (
        <Suspense fallback={null}>
          <AsistenteDeImportacion tipo={tipo} onClose={() => setAbierto(false)} onImportado={onImportado} />
        </Suspense>
      )}
    </>
  )
}
