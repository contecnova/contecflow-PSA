/**
 * Bandeja única del auditor y del auditado (docs/AUDITORIAS.md §11.5): lo pendiente de la persona de las DOS
 * procedencias (módulo Auditorías y Certificaciones, que comparten las tablas `aud_*`): auditorías por hacer,
 * firmar o revisar, hallazgos por corregir o cerrar, acciones por hacer y verificaciones de eficacia.
 * PENDIENTE 37 (§17.1): «Leer QR» lee la etiqueta de un ámbito y abre lo que hay por hacer allí.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { Inbox, QrCode } from 'lucide-react'
import { BarraDeFiltros, Button, KpiCard, Segmentado, Tabla } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtDate } from '../../utils/helpers'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import type { ElementoBandeja } from '../../services/api/auditorias'
import { ClasificacionAud, EstadoAud, OrigenAud } from './comun'
import LectorQr, { hayLectorDeQr } from './LectorQr'
import { codigoDeQr } from '../../lib/auditorias/fotos'

const CLASES = ['ejecutar', 'firmar', 'revisar', 'corregir', 'cerrar_hallazgo', 'hacer', 'verificar']

export default function Bandeja() {
  const t = useAppT()
  const navegar = useNavigate()
  const [origen, setOrigen] = useState('')
  const [clase, setClase] = useState('')
  const [leyendo, setLeyendo] = useState(false)
  const { data, isLoading } = useQuery({ queryKey: CLAVES_AUD.bandeja(origen), queryFn: () => audApi.bandeja(origen || undefined) })
  const filas = (data?.elementos ?? []).filter(e => !clase || e.clase === clase)
  const totales = data?.totales ?? {}
  return (
    <div className="u-stack-16">
      <div className="ds-grid-stats">
        {CLASES.filter(c => totales[c]).map(c => (
          <KpiCard key={c} label={t(`aud.bandeja_${c}`)} value={totales[c]} accent={clase === c}
            onClick={() => setClase(clase === c ? '' : c)} />))}
      </div>
      <BarraDeFiltros>
        <Segmentado aria-label={t('aud.origen')} valor={origen} onChange={setOrigen} opciones={[
          { valor: '', etiqueta: t('aud.origen_todos') }, { valor: 'auditorias', etiqueta: t('aud.origen_auditorias') },
          { valor: 'certificacion', etiqueta: t('aud.origen_certificacion') }]} />
        {hayLectorDeQr() && <Button variant="secondary" icon={<QrCode />} onClick={() => setLeyendo(true)}>{t('aud.qr_leer')}</Button>}
      </BarraDeFiltros>
      {leyendo && <LectorQr onClose={() => setLeyendo(false)} onLeido={texto => {
        setLeyendo(false)
        const codigo = codigoDeQr(texto)
        if (codigo) navegar(`/auditorias/qr/${encodeURIComponent(codigo)}`)
      }} />}
      <Tabla<ElementoBandeja> etiqueta={t('aud.bandeja')} filas={filas} cargando={isLoading} ordenable
        claveDeFila={e => `${e.clase}:${e.id}`} onFila={e => navegar(e.url)}
        vacio={{ icono: <Inbox />, titulo: t('aud.bandeja_vacia') }}
        columnas={[
          { key: 'clase', label: t('aud.que_hacer'), cabeceraDeFila: true, render: (_v, e) => t(`aud.bandeja_${e.clase}`) },
          { key: 'codigo', label: t('aud.codigo'), render: (_v, e) => (
            <div className="u-stack-6"><span>{e.codigo}</span>{e.auditoria && e.auditoria !== e.codigo
              ? <span className="frm-apagado">{e.auditoria}</span> : null}</div>) },
          { key: 'titulo', label: t('aud.titulo_col'), render: (_v, e) => (
            <div className="frm-fila">{e.clasificacion && <ClasificacionAud valor={e.clasificacion} />}<span>{e.titulo || '—'}</span></div>) },
          { key: 'estado', label: t('aud.estado'), render: (_v, e) => <EstadoAud valor={e.estado} /> },
          { key: 'origen', label: t('aud.origen'), render: (_v, e) => <OrigenAud valor={e.origen} /> },
          { key: 'fecha', label: t('aud.fecha'), valorOrden: e => e.fecha ?? '', render: (_v, e) => (
            <div className="frm-fila">{fmtDate(e.fecha)}{e.vencido && <EstadoAud valor="vencida" />}</div>) },
        ]} />
    </div>
  )
}
