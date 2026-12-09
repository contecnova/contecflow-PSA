/**
 * Leer el QR del ámbito con la cámara (PENDIENTE 37; docs/AUDITORIAS.md §17.1). Cámara trasera con `getUserMedia` y
 * el lector de códigos del propio navegador (`BarcodeDetector`, sin dependencias ni nada que salga del dispositivo).
 * Donde el navegador no lo trae (Safari de iOS, Firefox), se dice y se ofrece la otra vía: la cámara del sistema abre
 * la etiqueta (`/auditorias/qr/<código>`) y esa pantalla lleva a la auditoría con el sitio comprobado.
 *
 * `comprobarQr` decide si lo leído es el QR del ámbito comparando huellas: el dispositivo nunca conoce el código.
 */
import { useEffect, useRef, useState } from 'react'
import { Aviso, Button, Modal, PieDeModal } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { codigoDeQr, huellaDe } from '../../lib/auditorias/fotos'

interface DetectorDeCodigos { detect: (fuente: CanvasImageSource) => Promise<{ rawValue: string }[]> }
type ConstructorDeDetector = new (o?: { formats?: string[] }) => DetectorDeCodigos

/** ¿Hay lector de QR en este navegador? */
export function hayLectorDeQr(): boolean {
  return typeof window !== 'undefined' && 'BarcodeDetector' in window
    && typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia
}

/** Lo leído en el sitio: lo que se manda al servidor (que vuelve a comprobarlo) y si coincide para la pantalla. */
export interface LecturaQr { codigo: string; leido_en: string; coincide: boolean | null }

/** Compara lo leído con la huella del QR del ámbito (`null` si la auditoría no tiene ámbito con QR). */
export async function comprobarQr(leido: string, huellaDelAmbito: string | null | undefined): Promise<LecturaQr> {
  const codigo = codigoDeQr(leido)
  const coincide = huellaDelAmbito ? (!!codigo && (await huellaDe(codigo)) === huellaDelAmbito) : null
  return { codigo, leido_en: new Date().toISOString(), coincide }
}

interface Props {
  onLeido: (texto: string) => void
  onClose: () => void
  traducir?: (clave: string, params?: Record<string, string | number>) => string
}

const CADA_MS = 300

export default function LectorQr({ onLeido, onClose, traducir }: Props) {
  const appT = useAppT()
  const t = traducir ?? appT
  const video = useRef<HTMLVideoElement>(null)
  const [fallo, setFallo] = useState<string | null>(hayLectorDeQr() ? null : 'aud.qr_sin_lector')
  // Quien llama puede pasar una función nueva en cada pintado: no por eso se reinicia la cámara.
  const alLeer = useRef(onLeido)
  alLeer.current = onLeido

  useEffect(() => {
    if (fallo) return undefined
    let vivo = true
    let flujo: MediaStream | null = null
    let temporizador: number | null = null
    const Detector = (window as unknown as { BarcodeDetector: ConstructorDeDetector }).BarcodeDetector
    const detector = new Detector({ formats: ['qr_code'] })
    void (async () => {
      try {
        flujo = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false })
        if (!vivo || !video.current) { flujo.getTracks().forEach(p => p.stop()); return }
        video.current.srcObject = flujo
        await video.current.play()
        const mirar = async () => {
          if (!vivo || !video.current) return
          try {
            const hallados = await detector.detect(video.current)
            if (hallados[0]?.rawValue) { vivo = false; alLeer.current(hallados[0].rawValue); return }
          } catch { /* fotograma sin imagen todavía */ }
          temporizador = window.setTimeout(() => { void mirar() }, CADA_MS)
        }
        void mirar()
      } catch {
        if (vivo) setFallo('aud.qr_sin_camara')
      }
    })()
    return () => {
      vivo = false
      if (temporizador) window.clearTimeout(temporizador)
      flujo?.getTracks().forEach(p => p.stop())
    }
  }, [fallo])

  return (
    <Modal open title={t('aud.qr_titulo')} onClose={onClose} size="md">
      <div className="u-stack-12">
        {fallo ? <Aviso tono="aviso">{t(fallo)}</Aviso> : (
          <>
            <Aviso tono="info">{t('aud.qr_ayuda')}</Aviso>
            {/* Vista de la cámara (no se graba ni se guarda nada). */}
            <video ref={video} className="aud-qr-video" muted playsInline aria-label={t('aud.qr_titulo')} />
          </>)}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
