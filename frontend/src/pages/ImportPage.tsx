/**
 * Ajustes › Importar datos (PENDIENTE 99, docs/IMPORTAR_DESDE_EXCEL.md): lanzador de la importación desde Excel.
 *
 * Una sola importación en el producto: la de cada ficha (clientes y contactos, personas, proyectos y tareas, activos
 * de la CMDB, imputaciones y gastos), con el mismo asistente que el botón «Importar» de cada lista. Se ve cada tipo
 * que la persona puede dar de alta a mano (`components/importar/permisos.ts`). Debajo, el historial de
 * importaciones (quien tiene `integraciones.importar`). Sustituye a la importación CSV antigua (retirada).
 */
import { lazy, Suspense, useState } from 'react'
import { FileSpreadsheet, Upload } from 'lucide-react'
import { Button, Page, Section, Tabla, type ColumnaTabla } from '../components/ui'
import { useAppT } from '../i18n/AppLangContext'
import { useAuth } from '../context/AuthContext'
import HistorialDeImportaciones from '../components/importacion/HistorialDeImportaciones'
import { tiposQuePuedeImportar } from '../components/importar/permisos'
import type { TipoDeImportacion } from '../services/api/importar'

const AsistenteDeImportacion = lazy(() => import('../components/importar/AsistenteDeImportacion'))

interface FilaDeTipo { tipo: TipoDeImportacion }

export default function ImportPage(): JSX.Element {
  const t = useAppT()
  const { puede } = useAuth()
  const [abierto, setAbierto] = useState<TipoDeImportacion | null>(null)
  const filas: FilaDeTipo[] = tiposQuePuedeImportar(puede).map(tipo => ({ tipo }))

  const columnas: ColumnaTabla<FilaDeTipo>[] = [
    { key: 'que', label: t('importar.col_que'), cabeceraDeFila: true, render: (_v, f) => t(`importar.titulo_${f.tipo}`) },
    { key: 'detalle', label: t('importar.col_descripcion'), render: (_v, f) => t(`importar.descripcion_${f.tipo}`) },
    {
      key: 'accion', label: t('importar.col_accion'), alinear: 'derecha', sinSalto: true,
      render: (_v, f) => (
        <Button size="sm" variant="secondary" icon={<FileSpreadsheet />} onClick={() => setAbierto(f.tipo)}
          aria-label={t(`importar.titulo_${f.tipo}`)}>
          {t('importar.boton')}
        </Button>
      ),
    },
  ]

  return (
    <Page icon={<Upload size={18} />} title={t('nav.import')} subtitle={t('importar.lanzador_subtitulo')}>
      <div className="u-stack-16">
        <Section title={t('importar.lanzador_titulo')} subtitle={t('importar.todo_o_nada')}>
          <Tabla etiqueta={t('importar.lanzador_titulo')} columnas={columnas} filas={filas} claveDeFila={f => f.tipo}
            vacio={{ icono: <Upload />, titulo: t('importar.lanzador_vacio') }} />
        </Section>
        {puede('integraciones.importar') && <HistorialDeImportaciones />}
      </div>
      {abierto && (
        <Suspense fallback={null}>
          <AsistenteDeImportacion tipo={abierto} onClose={() => setAbierto(null)} />
        </Suspense>
      )}
    </Page>
  )
}
