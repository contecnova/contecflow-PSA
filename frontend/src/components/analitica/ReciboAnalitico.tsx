/**
 * Recibo verificable de una respuesta del motor (F3, 29-11-2026; docs/MOTOR_ANALITICO.md §7 y §12).
 *
 * Un documento firmado (Ed25519, una clave por despliegue con `kid`, D8) que acredita CÓMO se obtuvo el
 * número: origen (métrica y versión o SQL), motor y frescura, alcance aplicado y huella de los datos.
 * Aquí se ve, se verifica contra la clave del despliegue y se descarga en JSON para verificarlo fuera.
 * Lo ve quien preguntó o quien tiene `analitica.auditar` (el servidor responde 404 al resto).
 */
import { nombreDeFichero } from '../../lib/legible'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Download, ShieldCheck } from 'lucide-react'
import { Aviso, Button, Cargando, Card, Modal, PieDeModal, StatusBadge } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { downloadBlob, extractErr } from '../../utils/helpers'
import { CLAVES_ANALITICA, analiticaApi } from '../../services/api/analitica'
import type { Recibo } from '../../services/api/analitica'
import { formatearCelda } from './comun'

function descargar(nombre: string, datos: unknown) {
  downloadBlob(new Blob([JSON.stringify(datos, null, 2)], { type: 'application/json' }), nombre)
}

/** Las entradas de primer nivel del recibo, legibles (los objetos, en JSON compacto). */
function filasDelRecibo(r: Recibo): Array<[string, string]> {
  return Object.entries(r.recibo ?? {}).map(([k, v]) => [k, v && typeof v === 'object' ? JSON.stringify(v) : formatearCelda(v)])
}

export default function ReciboAnalitico({ id, onClose }: { id: string; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const { data: recibo, isLoading, error } = useQuery({ queryKey: CLAVES_ANALITICA.recibo(id), queryFn: () => analiticaApi.recibo(id) })
  const verificar = useMutation({
    mutationFn: () => analiticaApi.verificarRecibo(id),
    onError: e => toast.error(extractErr(e)),
  })
  const verificacion = verificar.data?.verificacion
  return (
    <Modal open title={t('analitica.recibo_titulo')} subtitle={t('analitica.recibo_ayuda')} onClose={onClose} size="lg">
      <div className="u-stack-12">
        {isLoading && <Cargando compacto texto={t('analitica.cargando_recibo')} />}
        {error && <Aviso tono="peligro">{extractErr(error)}</Aviso>}
        {recibo && (
          <>
            <div className="u-wrap-8">
              <StatusBadge kind={recibo.firma ? 'success' : 'warning'} caps={false}>
                {recibo.firma ? t('analitica.recibo_firmado') : t('analitica.recibo_sin_firma')}
              </StatusBadge>
              {recibo.kid && <StatusBadge kind="neutral" caps={false}>{t('analitica.recibo_kid', { kid: recibo.kid })}</StatusBadge>}
            </div>
            {verificacion && (
              <Aviso tono={verificacion.valido ? 'exito' : 'peligro'}>
                {verificacion.valido ? t('analitica.recibo_valido', { kid: verificacion.kid ?? '—' })
                  : t('analitica.recibo_no_valido', { motivo: verificacion.motivo ?? '—' })}
              </Aviso>
            )}
            <Card inset tamano="compacto">
              <div className="u-stack-8">
                {filasDelRecibo(recibo).map(([k, v]) => (
                  <div key={k} className="u-stack-6">
                    <span className="u-text3-xs">{k}</span>
                    <span className="u-text2-mono-xs u-scroll-x">{v}</span>
                  </div>
                ))}
              </div>
            </Card>
            <Aviso tono="info">{t('analitica.recibo_aviso')}</Aviso>
          </>
        )}
        <PieDeModal>
          <Button icon={<ShieldCheck />} disabled={!recibo} loading={verificar.isPending} onClick={() => verificar.mutate()}>
            {t('analitica.recibo_verificar')}
          </Button>
          <Button variant="secondary" icon={<Download />} disabled={!recibo}
            onClick={() => recibo && descargar(`${nombreDeFichero('recibo', new Date().toISOString().slice(0, 10))}.json`, { recibo: recibo.recibo, firma: recibo.firma, kid: recibo.kid, formato: recibo.formato })}>
            {t('analitica.recibo_descargar')}
          </Button>
          <Button variant="secondary" onClick={onClose}>{t('analitica.cerrar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
