/**
 * Ficha de una alerta del portal (PENDIENTE 76, bloque 6; docs/portal/PORTAL_SERVICIO.md §2): contenido, destino,
 * circuito de aprobación, traducciones a los 8 idiomas del portal y seguimiento de acuses por cliente y persona.
 *
 * Acciones según el estado (el servidor las valida todas):
 * borrador → editar, traducir, corregir una traducción, enviar a revisión;
 * revisión → aprobar o rechazar con nota (solo con `portal.alertas.aprobar` y si no la redactó ni envió: SoD);
 * aprobada → publicar; publicada → reenviar a quien no la ha leído (todos o un cliente); cualquiera viva → retirar.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Ban, Check, Languages, Pencil, Repeat, Send, Upload, X } from 'lucide-react'
import { Aviso, Button, Cargando, Input, Modal, PieDeModal, Section, StatusBadge, Tabla, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { fmtDateTime } from '../../utils/helpers'
import { CLAVES_PS, IDIOMAS_DEL_PORTAL, alertasApi } from '../../services/api/portalServicio'
import type { AlertaFicha, SeguimientoCliente, SeguimientoPersona, Traduccion } from '../../services/api/portalServicio'
import { EstadoPS, textoCliente, textoPct, useAvisoDeErrorPS, useEtiquetaPS } from './comun'
import { DestinoDeAlerta, PropuestaDeDestino } from './destino'
import EditorDeAlerta from './EditorDeAlerta'

const VIVAS = ['borrador', 'revision', 'aprobada', 'publicada']

/** Pedir un texto (nota de la decisión, motivo de la retirada) antes de una acción. */
function PedirTexto({ titulo, etiqueta, boton, peligro, onClose, onAceptar, cargando }: {
  titulo: string; etiqueta: string; boton: string; peligro?: boolean; onClose: () => void
  onAceptar: (texto: string | null) => void; cargando: boolean
}) {
  const t = useAppT()
  const [texto, setTexto] = useState('')
  return (
    <Modal open onClose={onClose} size="sm" title={titulo}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Textarea label={etiqueta} rows={3} maxLength={1000} value={texto} onChange={e => setTexto(e.target.value)} />
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button variant={peligro ? 'danger' : 'primary'} loading={cargando} onClick={() => onAceptar(texto.trim() || null)}>{boton}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

/** Leer una traducción que ya no se corrige (PENDIENTE 88). */
function VerTraduccion({ alerta, idioma, onClose }: { alerta: AlertaFicha; idioma: string; onClose: () => void }) {
  const t = useAppT()
  const e = useEtiquetaPS()
  const tr = alerta.traducciones[idioma]
  return (
    <Modal open onClose={onClose} size="lg" title={`${tr?.titulo ?? ''} · ${e('idioma', idioma)}`}>
      <div className="u-stack-16">
        <Section title={t('portalServicio.cuerpo')}><p className="u-prewrap">{tr?.cuerpo || '—'}</p></Section>
        {tr?.pasos && <Section title={t('portalServicio.pasos')}><p className="u-prewrap">{tr.pasos}</p></Section>}
      </div>
    </Modal>
  )
}

function CorregirTraduccion({ alerta, idioma, onClose }: { alerta: AlertaFicha; idioma: string; onClose: () => void }) {
  const t = useAppT()
  const e = useEtiquetaPS()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const previa = alerta.traducciones[idioma]
  const [f, setF] = useState<Traduccion>({ titulo: previa?.titulo ?? '', cuerpo: previa?.cuerpo ?? '', pasos: previa?.pasos ?? '' })
  const guardar = useMutation({
    mutationFn: () => alertasApi.guardarTraduccion(alerta.codigo, idioma, f),
    onSuccess: d => { qc.setQueryData(CLAVES_PS.alerta(alerta.codigo), d); toast.success(t('portalServicio.traduccion_guardada')); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="lg" title={t('portalServicio.corregir_traduccion', { idioma: e('idioma', idioma) })}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Input label={t('portalServicio.titulo')} required maxLength={300} value={f.titulo} onChange={ev => setF(x => ({ ...x, titulo: ev.target.value }))} />
          <Textarea label={t('portalServicio.cuerpo')} rows={6} maxLength={20000} value={f.cuerpo} onChange={ev => setF(x => ({ ...x, cuerpo: ev.target.value }))} />
          <Textarea label={t('portalServicio.pasos')} rows={4} maxLength={10000} value={f.pasos} onChange={ev => setF(x => ({ ...x, pasos: ev.target.value }))} />
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={!f.titulo.trim()} onClick={() => guardar.mutate()}>{t('portalServicio.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function Seguimiento({ alerta }: { alerta: AlertaFicha }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PS.seguimiento(alerta.codigo), queryFn: () => alertasApi.seguimiento(alerta.codigo) })
  const reenviar = useMutation({
    mutationFn: (clientId: string | null) => alertasApi.reenviar(alerta.codigo, clientId),
    onSuccess: r => { toast.success(t('portalServicio.reenviadas', { n: r.reenviados })); qc.invalidateQueries({ queryKey: CLAVES_PS.seguimiento(alerta.codigo) }) },
    onError: aviso,
  })
  const publicada = alerta.estado === 'publicada'
  const fecha = (v: string | null) => (v ? fmtDateTime(v) : '—')
  return (
    <Section title={t('portalServicio.seguimiento')} subtitle={t('portalServicio.seguimiento_ayuda')}
      actions={publicada ? <Button size="sm" variant="secondary" icon={<Repeat />} loading={reenviar.isPending && reenviar.variables === null}
        onClick={() => reenviar.mutate(null)}>{t('portalServicio.reenviar_sin_leer')}</Button> : undefined}>
      <div className="u-stack-16">
        <Tabla<SeguimientoCliente> etiqueta={t('portalServicio.por_cliente')} filas={data?.clientes ?? []} cargando={isLoading}
          claveDeFila={c => c.clave} ordenable vacio={{ titulo: t('portalServicio.sin_acuses') }}
          columnas={[
            { key: 'cliente', label: t('portalServicio.cliente'), cabeceraDeFila: true, render: (_, c) => textoCliente(c.cliente), valorOrden: c => c.cliente?.nombre },
            { key: 'destinatarios', label: t('portalServicio.avisados'), alinear: 'derecha' },
            { key: 'leidas', label: t('portalServicio.leidas'), alinear: 'derecha', render: (_, c) => textoPct(c.pct_leidas, c.leidas, c.destinatarios) },
            ...(data?.pide_medida ? [{ key: 'aplicadas', label: t('portalServicio.aplicadas'), alinear: 'derecha' as const,
              render: (_: never, c: SeguimientoCliente) => textoPct(c.pct_aplicadas, c.aplicadas, c.destinatarios) }] : []),
            { key: 'acciones', sortable: false, label: <span className="u-sr-only">{t('portalServicio.acciones')}</span>, render: (_, c) => (publicada && c.leidas < c.destinatarios
              ? <Button size="sm" variant="secondary" loading={reenviar.isPending && reenviar.variables === c.clave} onClick={() => reenviar.mutate(c.clave)}>{t('portalServicio.reenviar')}</Button>
              : null) },
          ]} />
        <Tabla<SeguimientoPersona> etiqueta={t('portalServicio.por_persona')} filas={data?.personas ?? []} cargando={isLoading}
          claveDeFila={(p, i) => `${p.correo ?? ''}-${i}`} ordenable vacio={{ titulo: t('portalServicio.sin_acuses') }}
          columnas={[
            { key: 'nombre', label: t('portalServicio.persona'), cabeceraDeFila: true, render: (_, p) => [p.nombre, p.correo].filter(Boolean).join(' · ') || '—' },
            { key: 'cliente', label: t('portalServicio.cliente'), render: (_, p) => textoCliente(p.cliente), valorOrden: p => p.cliente?.nombre },
            { key: 'avisada', label: t('portalServicio.avisada'), render: (_, p) => fecha(p.avisada) },
            { key: 'leida', label: t('portalServicio.leida'), render: (_, p) => fecha(p.leida) },
            ...(data?.pide_medida ? [{ key: 'aplicada', label: t('portalServicio.aplicada'), render: (_: never, p: SeguimientoPersona) => fecha(p.aplicada) }] : []),
            { key: 'reenvios', label: t('portalServicio.reenvios'), alinear: 'derecha' },
            { key: 'nota', label: t('portalServicio.nota'), render: (_, p) => p.nota ?? '—' },
          ]} />
      </div>
    </Section>
  )
}

export default function FichaDeAlerta({ codigo, onClose }: { codigo: string; onClose: () => void }) {
  const t = useAppT()
  const e = useEtiquetaPS()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const aprueba = useAuth().puede('portal.alertas.aprobar')
  const [editar, setEditar] = useState(false)
  const [ver, setVer] = useState<string | null>(null)
  const [corregir, setCorregir] = useState<string | null>(null)
  const [pedir, setPedir] = useState<'aprobar' | 'rechazar' | 'retirar' | null>(null)
  const { data: a, isLoading, error } = useQuery({ queryKey: CLAVES_PS.alerta(codigo), queryFn: () => alertasApi.ver(codigo) })

  const accion = useMutation({
    mutationFn: ({ hacer }: { hacer: () => Promise<AlertaFicha>; ok: string }) => hacer(),
    onSuccess: (d, { ok }) => {
      qc.setQueryData(CLAVES_PS.alerta(d.codigo), d)
      qc.invalidateQueries({ queryKey: CLAVES_PS.alertas })
      toast.success(ok)
      setPedir(null)
    },
    onError: aviso,
  })

  if (isLoading || !a) {
    return (
      <Modal open onClose={onClose} size="lg" title={codigo}>
        {error ? <Aviso tono="peligro">{t('portalServicio.error')}</Aviso> : <Cargando />}
      </Modal>
    )
  }
  const hacer = (h: () => Promise<AlertaFicha>, ok: string) => accion.mutate({ hacer: h, ok })
  const borrador = a.estado === 'borrador'
  const conAcuses = ['publicada', 'caducada', 'retirada'].includes(a.estado)

  const acciones = (
    <div className="u-wrap-8">
      {borrador && <Button size="sm" variant="secondary" icon={<Pencil />} onClick={() => setEditar(true)}>{t('portalServicio.editar')}</Button>}
      {borrador && <Button size="sm" variant="secondary" icon={<Languages />} loading={accion.isPending}
        onClick={() => hacer(() => alertasApi.traducir(a.codigo), t('portalServicio.traducida'))}>{t('portalServicio.traducir')}</Button>}
      {borrador && <Button size="sm" icon={<Send />} loading={accion.isPending}
        onClick={() => hacer(() => alertasApi.enviar(a.codigo), t('portalServicio.enviada'))}>{t('portalServicio.enviar_revision')}</Button>}
      {a.estado === 'revision' && aprueba && a.puede_decidir && <>
        <Button size="sm" icon={<Check />} onClick={() => setPedir('aprobar')}>{t('portalServicio.aprobar')}</Button>
        <Button size="sm" variant="danger" icon={<X />} onClick={() => setPedir('rechazar')}>{t('portalServicio.rechazar')}</Button>
      </>}
      {a.estado === 'aprobada' && <Button size="sm" icon={<Upload />} loading={accion.isPending}
        onClick={() => hacer(() => alertasApi.publicar(a.codigo), t('portalServicio.publicada_ok'))}>{t('portalServicio.publicar')}</Button>}
      {VIVAS.includes(a.estado) && <Button size="sm" variant="ghost" icon={<Ban />} onClick={() => setPedir('retirar')}>{t('portalServicio.retirar')}</Button>}
    </div>
  )

  return (
    <Modal open onClose={onClose} size="lg" title={`${a.codigo} · ${a.titulo}`}
      subtitle={`${e('tipo', a.tipo)} · ${e('gravedad', a.gravedad)}`}>
      <div className="u-stack-16">
        <div className="u-wrap-center-8">
          <EstadoPS catalogo="estado" valor={a.estado} />
          <EstadoPS catalogo="gravedad" valor={a.gravedad} />
          {a.automatica && <StatusBadge kind="info" caps={false}>{t('portalServicio.automatica', { fuente: e('fuente', a.fuente) })}</StatusBadge>}
          {a.estado === 'revision' && a.en_bandeja && <StatusBadge kind="neutral" caps={false}>{t('portalServicio.en_bandeja')}</StatusBadge>}
        </div>
        {acciones}
        {a.estado === 'revision' && aprueba && !a.puede_decidir && !a.en_bandeja && <Aviso tono="info">{t('portalServicio.sod_aviso')}</Aviso>}
        {a.estado === 'revision' && a.en_bandeja && <Aviso tono="info">{t('portalServicio.en_bandeja_ayuda')}</Aviso>}

        <Section title={t('portalServicio.datos')}>
          <dl className="ps-datos">
            <dt>{t('portalServicio.idioma')}</dt><dd>{e('idioma', a.idioma)}</dd>
            <dt>{t('portalServicio.vigencia')}</dt><dd>{`${a.vigente_desde ? fmtDateTime(a.vigente_desde) : '—'} → ${a.vigente_hasta ? fmtDateTime(a.vigente_hasta) : '—'}`}</dd>
            <dt>{t('portalServicio.pide_medida')}</dt><dd>{a.pide_medida ? t('common.yes') : t('common.no')}</dd>
            <dt>{t('portalServicio.curso_vinculado')}</dt><dd>{a.curso ? `${a.curso.codigo} · ${a.curso.titulo}` : '—'}</dd>
            {a.automatica && <>
              <dt>{t('portalServicio.fuente')}</dt>
              {/* La referencia externa (CVE, aviso del CERT) es la que la persona necesita tal cual. */}
              <dd>{e('fuente', a.fuente)}{a.fuente_ref ? ` · ${a.fuente_ref}` : ''}{a.fuente_url && <> · <a href={a.fuente_url} target="_blank" rel="noreferrer noopener">{t('portalServicio.ver_fuente')}</a></>}</dd>
            </>}
            {a.nota_aprobacion && <><dt>{t('portalServicio.nota_aprobacion')}</dt><dd>{a.nota_aprobacion}</dd></>}
            {a.motivo_retirada && <><dt>{t('portalServicio.motivo_retirada')}</dt><dd>{a.motivo_retirada}</dd></>}
          </dl>
        </Section>

        <Section title={t('portalServicio.contenido')}>
          <div className="u-stack-12">
            {a.cuerpo ? <p className="ps-texto">{a.cuerpo}</p> : <p className="u-hint">{t('portalServicio.sin_cuerpo')}</p>}
            {a.pasos && <><strong>{t('portalServicio.pasos')}</strong><p className="ps-texto">{a.pasos}</p></>}
            {a.enlaces.length > 0 && (
              <ul className="ps-lista">
                {a.enlaces.map(l => <li key={l.url}><a href={l.url} target="_blank" rel="noreferrer noopener">{l.texto}</a></li>)}
              </ul>
            )}
          </div>
        </Section>

        <Section title={t('portalServicio.destino')}>
          <div className="u-stack-12">
            <DestinoDeAlerta destino={a.destino_legible} />
            {a.automatica && a.propuesta && (
              <p className="u-hint">{t('portalServicio.propuesta')}: <PropuestaDeDestino propuesta={a.propuesta} /></p>
            )}
          </div>
        </Section>

        <Section title={t('portalServicio.circuito')}>
          <ol className="ps-lista">
            {a.circuito.filter(p => p.paso !== 'retirada' || p.cuando).map(p => (
              <li key={p.paso} className={p.cuando ? 'ps-paso ps-paso--hecho' : 'ps-paso'}>
                {e('estado', p.paso)}{p.cuando ? ` · ${fmtDateTime(p.cuando)}` : ''}{p.quien ? ` · ${p.quien}` : ''}
              </li>
            ))}
          </ol>
        </Section>

        <Section title={t('portalServicio.traducciones')} subtitle={t('portalServicio.traducciones_ayuda')}>
          <Tabla<{ idioma: string }> etiqueta={t('portalServicio.traducciones')} claveDeFila={f => f.idioma}
            filas={IDIOMAS_DEL_PORTAL.filter(i => i !== a.idioma).map(idioma => ({ idioma }))}
            columnas={[
              { key: 'idioma', label: t('portalServicio.idioma'), cabeceraDeFila: true, render: (_, f) => e('idioma', f.idioma) },
              { key: 'titulo', label: t('portalServicio.titulo'), render: (_, f) => a.traducciones[f.idioma]?.titulo ?? <span className="u-text3">{t('portalServicio.sin_traducir')}</span> },
              { key: 'acciones', label: <span className="u-sr-only">{t('portalServicio.acciones')}</span>, render: (_, f) => (borrador
                ? <Button size="sm" variant="secondary" onClick={() => setCorregir(f.idioma)}>{t('portalServicio.corregir')}</Button>
                : a.traducciones[f.idioma] ? <Button size="sm" variant="secondary" onClick={() => setVer(f.idioma)}>{t('alm88.ver')}</Button> : null) },
            ]} />
        </Section>

        {conAcuses && <Seguimiento alerta={a} />}
      </div>

      {editar && <EditorDeAlerta alerta={a} onClose={() => setEditar(false)}
        onGuardada={() => { setEditar(false); qc.invalidateQueries({ queryKey: CLAVES_PS.alerta(a.codigo) }) }} />}
      {ver && <VerTraduccion alerta={a} idioma={ver} onClose={() => setVer(null)} />}
      {corregir && <CorregirTraduccion alerta={a} idioma={corregir} onClose={() => setCorregir(null)} />}
      {pedir === 'aprobar' && <PedirTexto titulo={t('portalServicio.aprobar_titulo', { codigo: a.codigo })} etiqueta={t('portalServicio.nota_opcional')}
        boton={t('portalServicio.aprobar')} cargando={accion.isPending} onClose={() => setPedir(null)}
        onAceptar={nota => hacer(() => alertasApi.decidir(a.codigo, true, nota), t('portalServicio.aprobada_ok'))} />}
      {pedir === 'rechazar' && <PedirTexto titulo={t('portalServicio.rechazar_titulo', { codigo: a.codigo })} etiqueta={t('portalServicio.nota_opcional')}
        boton={t('portalServicio.rechazar')} peligro cargando={accion.isPending} onClose={() => setPedir(null)}
        onAceptar={nota => hacer(() => alertasApi.decidir(a.codigo, false, nota), t('portalServicio.rechazada_ok'))} />}
      {pedir === 'retirar' && <PedirTexto titulo={t('portalServicio.retirar_titulo', { codigo: a.codigo })} etiqueta={t('portalServicio.motivo')}
        boton={t('portalServicio.retirar')} peligro cargando={accion.isPending} onClose={() => setPedir(null)}
        onAceptar={motivo => hacer(() => alertasApi.retirar(a.codigo, motivo), t('portalServicio.retirada_ok'))} />}
    </Modal>
  )
}
