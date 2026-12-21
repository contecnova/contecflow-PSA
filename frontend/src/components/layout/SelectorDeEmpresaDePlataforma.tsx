/**
 * Selector de empresa del superadmin (30-11-2026; docs/seguridad/multitenant.md §5.1).
 *
 * El superadmin solo ve o cambia datos de la empresa que elige aquí (motivo obligatorio y
 * caducidad; queda en la auditoría de la empresa y en la de la plataforma). Mientras tanto
 * su sesión está filtrada a esa empresa, con su propia identidad. Sin empresa, la API
 * responde 409 `empresa_requerida` en las rutas de datos y este selector se abre solo
 * (evento `contecflow:empresa-requerida` del cliente).
 *
 * - En la cabecera: el nombre de la empresa elegida (o «Elegir empresa»).
 * - Arriba, fijo, el aviso «Estás viendo la empresa X hasta las HH:MM», con la misma franja
 *   que «Entrar como» (diseño estándar), y «Salir de la empresa».
 * - Cambiar o salir vacía lo de la empresa anterior (`limpiarAlCambiarDeEmpresa`) y recarga
 *   en el inicio: nada de la empresa anterior queda en pantalla ni en caché.
 */
import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Building2 } from 'lucide-react'
import { accesoEmpresaApi, EVENTO_EMPRESA_REQUERIDA } from '../../services/api/plataforma'
import { limpiarAlCambiarDeEmpresa } from '../../utils/limpiezaDeSesion'
import { extractErr } from '../../utils/helpers'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { Aviso, Button, Input, Modal, Select, Textarea } from '../ui'

const CLAVE_ESTADO = ['plataforma-acceso-empresa']

function hora(iso: string | null | undefined): string {
  if (!iso) return ''
  try { return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) } catch { return '' }
}

async function irAlInicio(): Promise<void> {
  await limpiarAlCambiarDeEmpresa()
  window.location.assign('/')   // recarga completa a propósito: cambia la empresa de la sesión
}

/** Última empresa elegida en este navegador (solo para proponerla; no da acceso). */
const CLAVE_ULTIMA_EMPRESA = 'contecflow.superadmin.ultima_empresa'

export default function SelectorDeEmpresaDePlataforma() {
  const t = useAppT()
  const [abierto, setAbierto] = useState(false)
  const [empresa, setEmpresa] = useState('')
  const [motivo, setMotivo] = useState('')
  const [minutos, setMinutos] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const abrirEleccionRef = useRef<(() => void) | null>(null)
  // 30-11-2026: mientras la ventana está abierta, los 409 de las pantallas de fondo NO la vuelven a
  // inicializar (antes cada sondeo reiniciaba empresa, motivo y duración y se perdía lo escrito).
  const abiertoRef = useRef(false)
  useEffect(() => { abiertoRef.current = abierto }, [abierto])

  const { data: estado, refetch } = useQuery({
    queryKey: CLAVE_ESTADO,
    queryFn: () => accesoEmpresaApi.estado().then(r => r.data),
    refetchInterval: 60_000,   // la caducidad se ve sin recargar
  })
  const { data: empresas = [] } = useQuery({
    queryKey: ['plataforma-empresas-para-elegir'],
    queryFn: () => accesoEmpresaApi.empresas().then(r => r.data),
    enabled: abierto,
  })

  // 409 `empresa_requerida` en cualquier pantalla: se abre la elección (una vez a la vez).
  useEffect(() => {
    // 30-11-2026: peticiones que ya estaban en marcha al elegir llegan con 409 después: si ya hay
    // empresa elegida no se reabre la ventana (antes se reabría y era fácil pulsar «Salir»).
    const abrir = () => {
      if (abiertoRef.current) return
      void refetch().then(r => {
        if (r.data?.acceso || abiertoRef.current) return
        abiertoRef.current = true
        abrirEleccionRef.current?.()
      })
    }
    window.addEventListener(EVENTO_EMPRESA_REQUERIDA, abrir)
    return () => window.removeEventListener(EVENTO_EMPRESA_REQUERIDA, abrir)
  }, [refetch])

  const acceso = estado?.acceso ?? null
  const maximo = estado?.minutos_maximo ?? 480

  function abrirEleccion() {
    // Empresa propuesta: la elegida, la última elegida en este navegador o la única que hay.
    let ultima = ''
    try { ultima = localStorage.getItem(CLAVE_ULTIMA_EMPRESA) ?? '' } catch { /* accesorio */ }
    setEmpresa(acceso?.organization_id ?? ultima)
    setMotivo('')
    setMinutos(String(estado?.minutos_por_defecto ?? 60))
    setError(null)
    setAbierto(true)
  }

  abrirEleccionRef.current = abrirEleccion

  const nombreDeEmpresa = acceso ? (acceso.organization_name ?? acceso.organization_slug ?? '') : ''
  const textoViendo = acceso
    ? t('empresa_elegida.viendo', { empresa: nombreDeEmpresa, hora: hora(acceso.expira), motivo: acceso.motivo })
    : ''

  // Aviso discreto 5 minutos antes de caducar (una vez por acceso).
  const toast = useToast()
  useEffect(() => {
    if (!acceso?.expira) return
    const falta = new Date(acceso.expira).getTime() - Date.now() - 5 * 60_000
    const avisar = () => toast.warning(t('empresa_elegida.caduca_pronto', { empresa: nombreDeEmpresa, hora: hora(acceso.expira) }))
    if (falta <= 0) return
    const id = window.setTimeout(avisar, falta)
    return () => window.clearTimeout(id)
  }, [acceso?.id, acceso?.expira]) // eslint-disable-line react-hooks/exhaustive-deps -- el aviso se programa por acceso; `toast`, `t` y el nombre no deben reprogramarlo

  // Con una sola empresa para elegir, ya viene puesta.
  useEffect(() => {
    if (abierto && !empresa && empresas.length === 1) setEmpresa(empresas[0].id)
  }, [abierto, empresa, empresas])

  async function entrar() {
    if (!empresa || motivo.trim().length < 3) return
    setEnviando(true)
    setError(null)
    try {
      const n = parseInt(minutos, 10)
      await accesoEmpresaApi.elegir({ organization_id: empresa, motivo: motivo.trim(), ...(n > 0 ? { minutos: n } : {}) })
      try { localStorage.setItem(CLAVE_ULTIMA_EMPRESA, empresa) } catch { /* accesorio */ }
      await irAlInicio()
    } catch (e) {
      setError(extractErr(e, t('empresa_elegida.error')))
      setEnviando(false)
    }
  }

  async function salir() {
    setEnviando(true)
    try {
      await accesoEmpresaApi.salir()
    } finally {
      await irAlInicio()
    }
  }

  // 30-11-2026: sin franja fija (tapaba la barra superior). La empresa, la hora y el motivo van
  // en el propio botón de la cabecera; cambiar y salir, en su ventana.

  return (
    <>
      <Button icon={<Building2 aria-hidden />} onClick={abrirEleccion}
        variant={acceso ? 'secondary' : 'ghost'}
        title={acceso ? textoViendo : t('empresa_elegida.elegir_aria')} aria-label={acceso ? textoViendo : t('empresa_elegida.elegir_aria')}>
        {acceso ? t('empresa_elegida.boton_empresa', { empresa: nombreDeEmpresa, hora: hora(acceso.expira) }) : t('empresa_elegida.elegir')}
      </Button>
      <Modal open={abierto} onClose={() => setAbierto(false)} size="md" title={t('empresa_elegida.titulo')}
        subtitle={t('empresa_elegida.subtitulo')}
        footer={<>
          {acceso && <Button variant="danger" onClick={() => { void salir() }} disabled={enviando}>{t('empresa_elegida.salir')}</Button>}
          <Button variant="secondary" onClick={() => setAbierto(false)} disabled={enviando}>{t('empresa_elegida.cancelar')}</Button>
          <Button onClick={() => { void entrar() }} loading={enviando}
            disabled={enviando || !empresa || motivo.trim().length < 3 || estado?.con_sesion === false}>
            {t('empresa_elegida.entrar')}
          </Button>
        </>}>
        {!acceso && <Aviso tono="aviso">{t('empresa_elegida.requerida')}</Aviso>}
        {acceso && <Aviso tono="info">{textoViendo}</Aviso>}
        {estado?.con_sesion === false && <Aviso tono="peligro">{t('empresa_elegida.sin_sesion')}</Aviso>}
        {error && <Aviso tono="peligro">{error}</Aviso>}
        <Select label={t('empresa_elegida.empresa')} value={empresa} required placeholder={t('empresa_elegida.elige_una')}
          onChange={e => setEmpresa(e.target.value)}>
          {empresas.map(o => <option key={o.id} value={o.id}>{o.name}</option>)}
        </Select>
        <Textarea label={t('empresa_elegida.motivo')} value={motivo} required maxLength={500} rows={3}
          hint={t('empresa_elegida.motivo_ayuda')} onChange={e => setMotivo(e.target.value)} />
        <Input label={t('empresa_elegida.minutos')} type="number" min={5} max={maximo} value={minutos}
          hint={t('empresa_elegida.minutos_ayuda', { max: maximo })} onChange={e => setMinutos(e.target.value)} />
      </Modal>
    </>
  )
}
