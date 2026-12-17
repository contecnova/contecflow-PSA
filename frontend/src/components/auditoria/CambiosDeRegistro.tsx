/** Qué cambió en un registro de auditoría: campo, antes y después, sin identificadores internos. Sirve para el registro general y el de GRC. */
import { TablaSimple } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { humanizar } from '../../lib/legible'

type Valores = Record<string, unknown> | null | undefined
const ES_IDENTIFICADOR = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

export default function CambiosDeRegistro({ antes, despues }: { antes?: Valores; despues?: Valores }) {
  const t = useAppT()
  const campos = [...new Set([...Object.keys(antes ?? {}), ...Object.keys(despues ?? {})])]
    .filter(c => !ES_IDENTIFICADOR.test(String(despues?.[c] ?? antes?.[c] ?? '')))
  const valor = (v: unknown): string => {
    if (v == null || v === '') return '—'
    if (typeof v === 'boolean') return t(v ? 'common.yes' : 'common.no')
    if (typeof v === 'object') return JSON.stringify(v)
    if (typeof v === 'string' && ES_IDENTIFICADOR.test(v)) return '—'
    return String(v)
  }
  if (!campos.length) return <p className="u-text2-sm">{t('grc.registro_sin_detalle')}</p>
  return (
    <TablaSimple claseTabla="u-table-sm">
      <thead>
        <tr>
          <th scope="col">{t('grc.registro_campo')}</th>
          {antes && <th scope="col">{t('grc.registro_antes')}</th>}
          {despues && <th scope="col">{t(antes ? 'grc.registro_despues' : 'grc.registro_valor')}</th>}
        </tr>
      </thead>
      <tbody>
        {campos.map(c => (
          <tr key={c}>
            <th scope="row">{humanizar(c)}</th>
            {antes && <td className="u-prewrap">{valor(antes[c])}</td>}
            {despues && <td className="u-prewrap">{valor(despues[c])}</td>}
          </tr>
        ))}
      </tbody>
    </TablaSimple>
  )
}
