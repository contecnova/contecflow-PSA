/** Varios elegidos por su nombre: el selector añade y cada uno se quita con su aspa (nunca se pegan identificadores). */
import type { ReactNode } from 'react'
import { Chip, UserSelect } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { conUnoMas, type Elegido } from './comun'

export function Elegidos({ valor, onChange, children }: { valor: Elegido[]; onChange: (v: Elegido[]) => void; children: ReactNode }) {
  const t = useAppT()
  return (
    <div className="u-stack-6">
      {children}
      {valor.length > 0 && (
        <div className="u-wrap-8">
          {valor.map(x => <Chip key={x.id} onQuitar={() => onChange(valor.filter(y => y.id !== x.id))} etiquetaQuitar={t('chat_admin.quitar_de_la_lista', { nombre: x.nombre })}>{x.nombre}</Chip>)}
        </div>
      )}
    </div>
  )
}

export function VariasPersonas({ label, valor, onChange }: { label: string; valor: Elegido[]; onChange: (v: Elegido[]) => void }) {
  const t = useAppT()
  return (
    <Elegidos valor={valor} onChange={onChange}>
      <UserSelect label={label} value="" placeholder={t('chat_admin.anadir_persona')} onChange={(id, u) => onChange(conUnoMas(valor, id, u?.full_name ?? ''))} />
    </Elegidos>
  )
}
