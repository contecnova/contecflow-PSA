/**
 * Destino de una alerta del portal en legible (PENDIENTE 76, bloque 6): modo, clientes (código · nombre), productos,
 * papeles y personas (nombre · correo). Lo da el servidor ya resuelto (`destino_legible`); aquí solo se pinta.
 * La propuesta de una alerta automática (CVE/CERT) llega con claves: se pinta su modo y cuántos elementos lleva.
 */
import { useCallback } from 'react'
import { useAppT } from '../../i18n/AppLangContext'
import type { Destino, DestinoLegible } from '../../services/api/portalServicio'
import { textoCliente, textoPersona, useEtiquetaPS } from './comun'

/** Papeles por defecto del portal con texto propio; uno configurado a mano se pinta tal cual lo escribió la empresa. */
const PAPELES_CONOCIDOS = ['administrador', 'usuario_clave', 'responsable_formacion']

export function useTextoPapel() {
  const t = useAppT()
  return useCallback((p: string) => (PAPELES_CONOCIDOS.includes(p) ? t(`portalServicio.papel_${p}`) : p.replace(/_/g, ' ')), [t])
}

export function DestinoDeAlerta({ destino }: { destino: DestinoLegible }) {
  const t = useAppT()
  const e = useEtiquetaPS()
  const papel = useTextoPapel()
  const partes: string[] = []
  if (destino.clientes.length) partes.push(`${t('portalServicio.clientes')}: ${destino.clientes.map(textoCliente).join(', ')}`)
  if (destino.productos.length) partes.push(`${t('portalServicio.productos')}: ${destino.productos.join(', ')}`)
  if (destino.despliegues) partes.push(t('portalServicio.con_despliegues'))
  if (destino.papeles.length) partes.push(`${t('portalServicio.papeles')}: ${destino.papeles.map(papel).join(', ')}`)
  if (destino.personas.length) partes.push(`${t('portalServicio.personas')}: ${destino.personas.map(textoPersona).join(', ')}`)
  return (
    <div className="u-stack-8">
      <strong>{e('modo', destino.modo)}</strong>
      {partes.length > 0 && <ul className="ps-lista">{partes.map(p => <li key={p}>{p}</li>)}</ul>}
    </div>
  )
}

/** Propuesta automática de destino: el modo y el número de productos afectados (sin claves). */
export function PropuestaDeDestino({ propuesta }: { propuesta: Destino }) {
  const t = useAppT()
  const e = useEtiquetaPS()
  const n = propuesta.productos?.length ?? 0
  return <span>{e('modo', propuesta.modo)}{n > 0 ? ` · ${t('portalServicio.n_productos', { n })}` : ''}</span>
}
