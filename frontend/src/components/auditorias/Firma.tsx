/**
 * Firma manuscrita en pantalla (docs/AUDITORIAS.md §11.3): se dibuja con el dedo o el ratón en un lienzo y se
 * manda como PNG. Es DATO PERSONAL: se guarda como documento clasificado (confidencial como mínimo) y entra en la
 * retención de evidencias y en la copia RGPD. Aviso en pantalla de para qué se usa.
 */
import { useEffect, useRef, useState } from 'react'
import { Eraser, PenLine } from 'lucide-react'
import { Aviso, Button, Modal, PieDeModal } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'

interface Props {
  titulo: string
  onClose: () => void
  onFirmar: (png: Blob) => void
  enviando?: boolean
  /** F5: traductor de fuera (portal de clientes, 8 idiomas); por defecto el del operador. */
  traducir?: (clave: string, params?: Record<string, string | number>) => string
}

export default function Firma({ titulo, onClose, onFirmar, enviando, traducir }: Props) {
  const appT = useAppT()
  const t = traducir ?? appT
  const lienzo = useRef<HTMLCanvasElement>(null)
  const dibujando = useRef(false)
  const [trazada, setTrazada] = useState(false)

  useEffect(() => {
    const c = lienzo.current
    if (!c) return
    const escala = window.devicePixelRatio || 1
    c.width = c.clientWidth * escala
    c.height = c.clientHeight * escala
    const ctx = c.getContext('2d')
    if (!ctx) return
    ctx.scale(escala, escala)
    ctx.lineWidth = 2
    ctx.lineCap = 'round'
    ctx.lineJoin = 'round'
    ctx.strokeStyle = getComputedStyle(c).getPropertyValue('--text-1').trim() || getComputedStyle(c).color
  }, [])

  const punto = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const r = e.currentTarget.getBoundingClientRect()
    return { x: e.clientX - r.left, y: e.clientY - r.top }
  }
  const empezar = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const ctx = e.currentTarget.getContext('2d')
    if (!ctx) return
    e.currentTarget.setPointerCapture(e.pointerId)
    dibujando.current = true
    const { x, y } = punto(e)
    ctx.beginPath()
    ctx.moveTo(x, y)
  }
  const mover = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!dibujando.current) return
    const ctx = e.currentTarget.getContext('2d')
    if (!ctx) return
    const { x, y } = punto(e)
    ctx.lineTo(x, y)
    ctx.stroke()
    setTrazada(true)
  }
  const terminar = () => { dibujando.current = false }
  const borrar = () => {
    const c = lienzo.current
    c?.getContext('2d')?.clearRect(0, 0, c.width, c.height)
    setTrazada(false)
  }
  const firmar = () => lienzo.current?.toBlob(b => { if (b) onFirmar(b) }, 'image/png')

  return (
    <Modal open title={titulo} onClose={onClose} size="md" cambiosSinGuardar={trazada}>
      <div className="u-stack-12">
        <Aviso tono="info">{t('aud.firma_rgpd')}</Aviso>
        <canvas ref={lienzo} className="aud-firma" aria-label={t('aud.firma_lienzo')} role="img"
          onPointerDown={empezar} onPointerMove={mover} onPointerUp={terminar} onPointerLeave={terminar} />
        <PieDeModal>
          <Button icon={<PenLine />} disabled={!trazada} loading={enviando} onClick={firmar}>{t('aud.firmar')}</Button>
          <Button variant="secondary" icon={<Eraser />} disabled={!trazada} onClick={borrar}>{t('aud.borrar_firma')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
