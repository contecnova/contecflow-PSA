/**
 * VoiceCommandModal — Item I25 (UI de comandos de voz).
 *
 * Flujo:
 *   1. Usuario abre modal → estado "idle"
 *   2. Click "🎙 Grabar" → MediaRecorder captura audio del micrófono
 *   3. Click "■ Detener" → POST audio a /voice/transcribe (dry-run forzado)
 *   4. Backend devuelve { whisper_transcript, intent, entities, action,
 *      pending_action? }
 *   5. Modal muestra transcript + acción interpretada
 *   6. Si pending_action existe: botones "✓ Confirmar" → POST /voice/command
 *      con confirm=true (ejecuta) / "✗ Cancelar" (cierra sin acción)
 *   7. Si NO hay pending_action (query/get_summary/unknown): solo botón Cerrar
 *
 * Permisos del navegador: getUserMedia({audio:true}) requiere HTTPS o
 * localhost. Si el user deniega → error claro.
 */
import { useState, useRef, useEffect } from 'react'
import { useMutation } from '@tanstack/react-query'
import { voiceApi } from '../../services/api'
import type { AccionDeVozPendiente, ComandoDeVozTranscrito } from '../../services/api/tipos-analitica'
import { useToast } from '../../context/ToastContext'
import { Mic, Square } from 'lucide-react'
import { useAppLang } from '../../i18n/AppLangContext'
import { Modal, Button, Aviso, PieDeModal } from '../ui'
import { etiquetaDeCodigo } from '../../lib/legible'
import { extractErr } from '../../utils/helpers'
import './VoiceCommandModal.css'


function _formatPendingAction(pa: AccionDeVozPendiente | undefined | null, traducir: (clave: string, vars?: Record<string, unknown>) => string): string | null {
  if (!pa) return null
  switch (pa.type) {
    case 'log_hours':
      return traducir('voicecommand.pend_imputar', { horas: pa.hours, proyecto: pa.project_name })
    case 'create_ticket':
      return traducir('voicecommand.pend_crear_ticket', { titulo: pa.title, prioridad: pa.priority || 'medium' })
    case 'create_task':
      return pa.project_name
        ? traducir('voicecommand.pend_crear_tarea_en', { titulo: pa.title, proyecto: pa.project_name })
        : traducir('voicecommand.pend_crear_tarea', { titulo: pa.title })
    default:
      return JSON.stringify(pa)
  }
}


interface VoiceCommandModalProps {
  open: boolean
  onClose: () => void
}

export default function VoiceCommandModal({ open, onClose }: VoiceCommandModalProps) {
  const { t: traducir } = useAppLang()
  const toast = useToast()
  const [recording, setRecording] = useState<boolean>(false)
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null)
  const [transcribeResult, setTranscribeResult] = useState<ComandoDeVozTranscrito | null>(null)
  const [error, setError] = useState<string | null>(null)
  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const streamRef = useRef<MediaStream | null>(null)

  // Declarada ANTES del efecto que la usa (auditoría 2026-08, P1-6). Estaba
  // debajo: funcionaba por hoisting, pero leer una función del cuerpo del
  // componente antes de declararla es el patrón que marca react-hooks.
  // Sólo toca refs, así que es estable entre renders.
  function _stopMediaTracks() {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach(t => t.stop())
      streamRef.current = null
    }
    mediaRecorderRef.current = null
  }

  // Cleanup al cerrar
  useEffect(() => {
    if (!open) {
      _stopMediaTracks()
      setRecording(false)
      setAudioBlob(null)
      setTranscribeResult(null)
      setError(null)
      chunksRef.current = []
    }
    return () => _stopMediaTracks()
     
  }, [open])

  // ── 1. Start recording ─────────────────────────────────────────────────────
  async function handleStart() {
    setError(null)
    setAudioBlob(null)
    setTranscribeResult(null)
    chunksRef.current = []

    if (!navigator.mediaDevices?.getUserMedia) {
      setError(traducir('voicecommand.sin_audio_navegador'))
      return
    }

    if (typeof MediaRecorder === 'undefined') {
      setError(traducir('voicecommand.sin_mediarecorder'))
      return
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream

      // Preferimos un formato pequeño y ampliamente compatible; si el navegador
      // no acepta el primero, probamos alternativas antes de caer al default.
      const preferredMimeTypes = [
        'audio/webm;codecs=opus',
        'audio/webm',
        'audio/ogg;codecs=opus',
        'audio/ogg',
        'audio/mp4',
      ]
      const mime = preferredMimeTypes.find(type => MediaRecorder.isTypeSupported(type)) || ''

      const rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream)
      mediaRecorderRef.current = rec
      rec.onstart = () => setRecording(true)
      rec.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) chunksRef.current.push(e.data)
      }
      rec.onerror = (e: Event) => {
        // El evento de error de MediaRecorder lleva el fallo en `error` (no está en lib.dom).
        const err = (e as Event & { error?: DOMException }).error
        setError(err?.message || traducir('voicecommand.error_grabar'))
        setRecording(false)
        _stopMediaTracks()
      }
      rec.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: mime || 'audio/webm' })
        setAudioBlob(blob)
        _stopMediaTracks()
      }
      rec.start(1000)
    } catch (err: unknown) {
      const e = err as { name?: string; message?: string } | undefined
      const msg = e?.name === 'NotAllowedError'
        ? traducir('voicecommand.permiso_microfono')
        : traducir('voicecommand.error_microfono', { mensaje: e?.message || String(err) })
      setError(msg)
    }
  }

  // ── 2. Stop recording — triggers MediaRecorder.onstop → setAudioBlob ──────
  function handleStop() {
    setRecording(false)
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      try {
        mediaRecorderRef.current.requestData?.()
      } catch { /* noop */ }
      mediaRecorderRef.current.stop()
    }
  }

  // ── 3. Send audio for transcription (dry-run) ─────────────────────────────
  const { mutate: transcribe, isPending: isTranscribing } = useMutation({
    mutationFn: () => {
      if (!audioBlob) throw new Error(traducir('voicecommand.sin_audio'))
      const fd = new FormData()
      const ext = audioBlob.type.includes('ogg') ? 'ogg' : 'webm'
      fd.append('audio', audioBlob, `voice.${ext}`)
      return voiceApi.transcribe(fd).then(r => r.data)
    },
    onSuccess: (data) => {
      setTranscribeResult(data)
    },
    onError: (e: unknown) => {
      const msg = extractErr(e, traducir('voicecommand.error_transcripcion'))
      setError(msg)
    },
  })

  // ── 4. Confirm execution of pending_action ────────────────────────────────
  const { mutate: confirm, isPending: isConfirming } = useMutation({
    mutationFn: () =>
      voiceApi.command({
        transcript: transcribeResult?.whisper_transcript || '',
        confirm: true,
        // Auditoría 22-11-2026 (A6): se confirma la propuesta firmada que se enseñó.
        accion_firmada: transcribeResult?.pending_action?.token,
      }).then(r => r.data),
    onSuccess: (data) => {
      toast.success(data?.action || traducir('voicecommand.accion_ejecutada'))
      onClose()
    },
    onError: (e: unknown) => {
      const msg = extractErr(e, traducir('voicecommand.error_ejecutar'))
      toast.error(msg)
    },
  })
  if (!open) return null

  const pendingAction = transcribeResult?.pending_action
  const pendingLabel = _formatPendingAction(pendingAction, traducir)

  return (
    // D-36 (duplicados, 30-11-2026): `Modal` del kit; antes un `role="dialog"` propio.
    // Comando de voz: no es un formulario (no pregunta por cambios sin guardar).
    <Modal open={open} onClose={onClose} size="sm" title={traducir('voicecommandmodal.comando_de_voz')}
      avisarSinGuardar={false}>

        {/* Error banner */}
        {error && (
          <div className="voice-command-modal-aviso-error">
            ⚠ {error}
          </div>
        )}

        {/* Recording state */}
        {!audioBlob && !transcribeResult && (
          <div className="vocomo-envoltorio">
            <div className={`vocomo-indicador-microfono voice-command-modal-microfono${recording ? ' voice-command-modal-microfono--grabando' : ''}`}>
              <Mic size={40} color={recording ? 'var(--danger)' : 'var(--accent)'} />
            </div>
            <div className="vocomo-descripcion">
              {recording
                ? traducir('voicecommand.grabando')
                : traducir('voicecommand.ejemplos')}
            </div>
            {!recording ? (
              <Button icon={<Mic />} onClick={handleStart}>
                {traducir('call.record')}
              </Button>
            ) : (
              <Button variant="danger" icon={<Square />} onClick={handleStop}>
                {traducir('voicecommand.detener')}
              </Button>
            )}
          </div>
        )}

        {/* Audio ready → upload */}
        {audioBlob && !transcribeResult && (
          <div className="vocomo-zona-estado">
            <div className="vocomo-mensaje-exito">
              {traducir('voicecommand.audio_grabado_kb', { kb: Math.round(audioBlob.size / 1024) })}
            </div>
            <audio src={URL.createObjectURL(audioBlob)} controls aria-label={traducir('voicecommand.audio_grabado_2')}
              className="vocomo-campo-ancho" />
            <div className="vocomo-fila-botones">
              <Button variant="secondary" onClick={() => { setAudioBlob(null); chunksRef.current = [] }} disabled={isTranscribing}>
                {traducir('voicecommand.re_grabar')}
              </Button>
              <Button onClick={() => transcribe()} loading={isTranscribing}>
                {isTranscribing ? traducir('voicecommand.transcribiendo') : traducir('voicecommand.transcribir_interpretar')}
              </Button>
            </div>
          </div>
        )}

        {/* Transcription result */}
        {transcribeResult && (
          <div>
            <div className="u-mb-14">
              <div className="vocomo-rotulo-pequeno">
                {traducir('voicecommand.tu_comando')}
              </div>
              <div className="ds-card ds-card--inset vocomo-caja-transcripcion">
                "{transcribeResult.whisper_transcript}"
              </div>
            </div>

            <div className="u-mb-14">
              <div className="vocomo-rotulo-pequeno">
                {traducir('voicecommandmodal.interpretacion')}
              </div>
              <div className="ds-card ds-card--compacto vocomo-texto-resultado">
                <div><strong>{traducir('voicecommand.intencion')}</strong> {transcribeResult.intent && transcribeResult.intent !== 'unknown' ? etiquetaDeCodigo(traducir, 'voicecommand.intencion_tipo', transcribeResult.intent) : traducir('voicecommand.intencion_desconocida')}</div>
                <div className="vocomo-detalle-accion">{transcribeResult.action}{/* sin-enum-ok: frase ya traducida por el servidor */}</div>
              </div>
            </div>

            {pendingAction ? (
              <>
                <Aviso tono="aviso" titulo={traducir('voicecommandmodal.confirmacion_requerida')}>
                  <div className="vocomo-detalle-accion">{pendingLabel}</div>
                </Aviso>
                <PieDeModal enLinea>
                  <Button variant="secondary" onClick={onClose} disabled={isConfirming}>
                    {traducir('voicecommand.cancelar')}
                  </Button>
                  <Button onClick={() => confirm()} loading={isConfirming}>
                    {isConfirming ? traducir('voicecommand.ejecutando') : traducir('voicecommand.confirmar_ejecutar')}
                  </Button>
                </PieDeModal>
              </>
            ) : (
              <PieDeModal enLinea>
                <Button variant="secondary" onClick={onClose}>
                  {traducir('common.close')}
                </Button>
              </PieDeModal>
            )}
          </div>
        )}

      <style>{`
        @keyframes voicePulse {
          0%, 100% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--danger) 50%, transparent); }
          50%      { box-shadow: 0 0 0 14px color-mix(in srgb, var(--danger) 0%, transparent); }
        }
      `}</style>
    </Modal>
  )
}
