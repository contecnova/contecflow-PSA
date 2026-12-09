/**
 * Revisar y anotar una foto ANTES de guardarla (PENDIENTE 37; docs/AUDITORIAS.md §17.2): difuminar caras y datos que
 * no hagan falta (pixelado por bloques, irreversible en la foto que se guarda: RGPD, minimización) y marcar a mano lo
 * importante. La usan los tres ejecutores (web, móvil sin conexión y de fuera) a través de `CampoDePregunta`. La
 * imagen se vuelve a dibujar en un lienzo, así que tampoco lleva metadatos EXIF. Devuelve la foto y si se anotó
 * (`anotada`, que queda en la evidencia y en la auditoría encadenada).
 */
import { useEffect, useRef, useState } from 'react'
import { Check, EyeOff, PenLine, Undo2 } from 'lucide-react'
import { Aviso, Button, Modal, PieDeModal, Segmentado } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { pixelar } from '../../lib/auditorias/fotos'

/** Lado mayor con el que se trabaja y se guarda (como `prepararFoto`). */
const LADO_MAXIMO = 1600
const PASOS_DE_DESHACER = 10

interface Props {
  fichero: File
  onClose: () => void
  onUsar: (foto: File, anotada: boolean) => void
  traducir?: (clave: string, params?: Record<string, string | number>) => string
}

type Herramienta = 'difuminar' | 'marcar'

export default function AnotarFoto({ fichero, onClose, onUsar, traducir }: Props) {
  const appT = useAppT()
  const t = traducir ?? appT
  const lienzo = useRef<HTMLCanvasElement>(null)
  const inicio = useRef<{ x: number; y: number } | null>(null)
  const historial = useRef<ImageData[]>([])
  const [herramienta, setHerramienta] = useState<Herramienta>('difuminar')
  const [anotada, setAnotada] = useState(false)
  const [lista, setLista] = useState(false)
  const [fallo, setFallo] = useState(false)

  useEffect(() => {
    let vivo = true
    const url = URL.createObjectURL(fichero)
    const img = new Image()
    img.onload = () => {
      const c = lienzo.current
      if (!vivo || !c) return
      const escala = Math.min(1, LADO_MAXIMO / Math.max(img.naturalWidth, img.naturalHeight))
      c.width = Math.round(img.naturalWidth * escala)
      c.height = Math.round(img.naturalHeight * escala)
      c.getContext('2d')?.drawImage(img, 0, 0, c.width, c.height)
      setLista(true)
      URL.revokeObjectURL(url)
    }
    img.onerror = () => { if (vivo) setFallo(true); URL.revokeObjectURL(url) }
    img.src = url
    return () => { vivo = false }
  }, [fichero])

  const punto = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const c = e.currentTarget
    const r = c.getBoundingClientRect()
    return { x: ((e.clientX - r.left) / r.width) * c.width, y: ((e.clientY - r.top) / r.height) * c.height }
  }
  const guardarPaso = (ctx: CanvasRenderingContext2D, c: HTMLCanvasElement) => {
    historial.current = [...historial.current.slice(-(PASOS_DE_DESHACER - 1)), ctx.getImageData(0, 0, c.width, c.height)]
  }
  const empezar = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const c = e.currentTarget
    const ctx = c.getContext('2d')
    if (!ctx || !lista) return
    c.setPointerCapture(e.pointerId)
    guardarPaso(ctx, c)
    inicio.current = punto(e)
    if (herramienta === 'marcar') {
      ctx.lineWidth = Math.max(3, Math.round(Math.max(c.width, c.height) / 250))
      ctx.lineCap = 'round'
      ctx.lineJoin = 'round'
      ctx.strokeStyle = getComputedStyle(c).getPropertyValue('--danger').trim() || getComputedStyle(c).color
      ctx.beginPath()
      ctx.moveTo(inicio.current.x, inicio.current.y)
    }
  }
  const mover = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!inicio.current || herramienta !== 'marcar') return
    const ctx = e.currentTarget.getContext('2d')
    if (!ctx) return
    const { x, y } = punto(e)
    ctx.lineTo(x, y)
    ctx.stroke()
    setAnotada(true)
  }
  const terminar = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const desde = inicio.current
    inicio.current = null
    if (!desde || herramienta !== 'difuminar') return
    const c = e.currentTarget
    const ctx = c.getContext('2d')
    if (!ctx) return
    const hasta = punto(e)
    // Un toque sin arrastrar difumina un cuadrado alrededor del punto (cara pequeña al fondo).
    const minimo = Math.round(Math.max(c.width, c.height) / 12)
    const ancho = Math.abs(hasta.x - desde.x) < 8 ? minimo : hasta.x - desde.x
    const alto = Math.abs(hasta.y - desde.y) < 8 ? minimo : hasta.y - desde.y
    const x = Math.abs(hasta.x - desde.x) < 8 ? desde.x - minimo / 2 : desde.x
    const y = Math.abs(hasta.y - desde.y) < 8 ? desde.y - minimo / 2 : desde.y
    const datos = ctx.getImageData(0, 0, c.width, c.height)
    if (pixelar(datos, x, y, ancho, alto) > 0) {
      ctx.putImageData(datos, 0, 0)
      setAnotada(true)
    }
  }
  const deshacer = () => {
    const c = lienzo.current
    const previo = historial.current.pop()
    if (c && previo) c.getContext('2d')?.putImageData(previo, 0, 0)
    if (historial.current.length === 0) setAnotada(false)
  }
  const usar = () => {
    if (!anotada) { onUsar(fichero, false); return }
    lienzo.current?.toBlob(b => {
      if (b) onUsar(new File([b], fichero.name.replace(/\.\w+$/, '') + '.jpg', { type: 'image/jpeg' }), true)
    }, 'image/jpeg', 0.9)
  }

  return (
    <Modal open title={t('aud.anotar_titulo')} onClose={onClose} size="lg" cambiosSinGuardar={anotada}>
      <div className="u-stack-12">
        <Aviso tono="info">{t('aud.anotar_ayuda')}</Aviso>
        {fallo ? <Aviso tono="aviso">{t('aud.anotar_no_se_puede')}</Aviso> : (
          <>
            <Segmentado aria-label={t('aud.anotar_herramienta')} valor={herramienta} onChange={x => setHerramienta(x as Herramienta)}
              opciones={[{ valor: 'difuminar', etiqueta: t('aud.anotar_difuminar') }, { valor: 'marcar', etiqueta: t('aud.anotar_marcar') }]} />
            <canvas ref={lienzo} className="frm-anotar" aria-label={t('aud.anotar_lienzo')} role="img"
              onPointerDown={empezar} onPointerMove={mover} onPointerUp={terminar} onPointerCancel={() => { inicio.current = null }} />
          </>)}
        <PieDeModal>
          <Button icon={<Check />} disabled={!lista && !fallo} onClick={usar}>{t('aud.anotar_usar')}</Button>
          <Button variant="secondary" icon={<Undo2 />} disabled={!anotada} onClick={deshacer}>{t('aud.anotar_deshacer')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
        <span className="frm-apagado">
          {herramienta === 'difuminar' ? <EyeOff size={14} aria-hidden="true" /> : <PenLine size={14} aria-hidden="true" />}{' '}
          {t(herramienta === 'difuminar' ? 'aud.anotar_ayuda_difuminar' : 'aud.anotar_ayuda_marcar')}
        </span>
      </div>
    </Modal>
  )
}
