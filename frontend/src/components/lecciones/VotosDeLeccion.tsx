/**
 * «¿Te ha servido?»: los tres votos de una lección, iguales en su ficha y donde se recomienda. Marca el mío, se puede
 * cambiar y, con `usos`, cuenta los de todos.
 */
import { Check, ThumbsUp, X } from 'lucide-react'
import type { Leccion, ValorDeUso } from '../../services/api'
import { Button } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'

const VOTOS = [['util', ThumbsUp], ['aplicada', Check], ['no_aplica', X]] as const

export default function VotosDeLeccion({ mio, usos, votando, onVotar }: {
  mio?: ValorDeUso | null; usos?: Leccion['usos']; votando?: ValorDeUso | null; onVotar: (v: ValorDeUso) => void
}) {
  const t = useAppT()
  return (
    <>
      {VOTOS.map(([v, Icono]) => (
        <Button key={v} size="sm" variant={mio === v ? 'primary' : 'secondary'} icon={<Icono size={12} />} aria-pressed={mio === v}
          loading={votando === v} disabled={!!votando} onClick={() => onVotar(v)}>
          {t(`lec.uso_${v}`)}{usos ? ` · ${usos[v]}` : ''}
        </Button>
      ))}
    </>
  )
}
