/**
 * Filtros de una consulta de métrica: columna (dimensión), condición y valor. Los usan la consulta de una métrica y
 * cada bloque del constructor de informes (PENDIENTE 88: allí los guardados solo se contaban).
 */
import { Plus, X } from 'lucide-react'
import { Button, IconButton, Input, Select } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { OPERADORES, etiquetaDeDimension } from '../../services/api/analitica'
import type { Metrica, Operador } from '../../services/api/analitica'
import { conLista } from './filtros'
import type { FilaDeFiltro } from './filtros'

export default function FiltrosDeMetrica({ metrica, filas, onCambiar }: {
  metrica: Pick<Metrica, 'dimensiones' | 'dimensiones_etiquetas'>; filas: FilaDeFiltro[]; onCambiar: (filas: FilaDeFiltro[]) => void
}) {
  const t = useAppT()
  const columnas = metrica.dimensiones
  const cambiar = (i: number, cambio: Partial<FilaDeFiltro>) => onCambiar(filas.map((f, j) => (j === i ? { ...f, ...cambio } : f)))
  return (
    <div className="u-stack-8">
      <div className="u-row-between">
        <span className="u-text2-sm">{t('analitica.filtros')}</span>
        <Button variant="ghost" icon={<Plus />} disabled={!columnas.length} onClick={() => onCambiar([...filas, { column: columnas[0] ?? '', op: 'eq', valor: '' }])}>
          {t('analitica.anadir_filtro')}
        </Button>
      </div>
      {filas.map((f, i) => (
        <div key={i} className="u-row-8">
          <Select label={t('analitica.filtro_columna')} value={f.column} onChange={e => cambiar(i, { column: e.target.value })}
            options={(columnas.includes(f.column) ? columnas : [f.column, ...columnas]).map(c => ({ value: c, label: etiquetaDeDimension(metrica, c) }))} />
          <Select label={t('analitica.filtro_operador')} value={f.op} onChange={e => cambiar(i, { op: e.target.value as Operador })}
            options={OPERADORES.map(o => ({ value: o, label: t(`analitica.op_${o}`) }))} />
          <Input label={t('analitica.filtro_valor')} value={f.valor} disabled={f.op === 'is_null'}
            hint={conLista(f.op) ? t('analitica.filtro_valor_lista') : undefined} onChange={e => cambiar(i, { valor: e.target.value })} />
          <IconButton variante="caja" ariaLabel={t('analitica.quitar_filtro')} onClick={() => onCambiar(filas.filter((_x, j) => j !== i))}><X /></IconButton>
        </div>
      ))}
    </div>
  )
}
