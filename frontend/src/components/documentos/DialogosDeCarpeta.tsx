/**
 * Diálogos de carpeta y de permisos del gestor documental (F3).
 *
 * - `ModalDeCarpeta`: crear o cambiar (nombre, tipo por defecto, clasificación, retención, herencia).
 * - `ModalMover`: elegir carpeta de destino (una carpeta con su rama o varios documentos).
 * - `ModalPermisosDeCarpeta`: concesiones de la carpeta con su excepción (denegar) y caducidad.
 * - `ListaDeConcesiones`: lista + alta, compartida por carpeta y documento (los mismos sujetos y niveles).
 *
 * Las comprobaciones las hace el servidor (403/409 con código); aquí solo se ofrece lo que tiene sentido.
 */
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Ban, ShieldCheck, Trash2 } from 'lucide-react'
import {
  AccionesDeFila, Aviso, Button, CampoFecha, Checkbox, Cargando, IconButton, Input, Modal, PieDeModal, Select, Segmentado,
  StatusBadge, Switch, Tabla, UserSelect,
} from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { useRolesReales } from '../../hooks/useRolesReales'
import {
  CLASIFICACIONES, CLAVES_DOCUMENTOS, documentosApi,
  type Carpeta, type CarpetaIn, type Clasificacion, type Concesion, type ConcesionIn, type NivelDeAcceso,
} from '../../services/api/documentosGestor'
import { etiquetaClasificacion, etiquetaNivel, nombreDeTipo, opcionesDeCarpeta, useTipos, type Traductor } from './comun'

const NIVELES: NivelDeAcceso[] = ['viewer', 'editor', 'admin']

// ── Crear / cambiar carpeta ──────────────────────────────────────────────────

export function ModalDeCarpeta({ carpeta, padreId, onClose, onHecho }: {
  /** Con carpeta: cambiarla; sin ella: crear una dentro de `padreId`. */
  carpeta?: Carpeta | null
  padreId?: string | null
  onClose: () => void
  onHecho?: (id: string) => void
}) {
  const { t, lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: tipos = [] } = useTipos()
  const [f, setF] = useState<CarpetaIn & { nombre: string }>(() => ({
    nombre: carpeta?.nombre ?? '',
    tipo_por_defecto_id: carpeta?.tipo_por_defecto_id ?? null,
    clasificacion: carpeta?.clasificacion ?? null,
    retencion_dias: carpeta?.retencion_dias ?? null,
    hereda_permisos: carpeta?.hereda_permisos ?? true,
  }))
  const [cambiado, setCambiado] = useState(false)
  const poner = <K extends keyof typeof f>(k: K, v: (typeof f)[K]) => { setF(x => ({ ...x, [k]: v })); setCambiado(true) }
  const guardar = useMutation({
    mutationFn: () => carpeta
      ? documentosApi.cambiarCarpeta(carpeta.id, carpeta.padre_id ? f : { ...f, hereda_permisos: undefined })
      : documentosApi.crearCarpeta({ ...f, padre_id: padreId ?? null }),
    onSuccess: c => {
      void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.carpetas })
      void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.carpeta(c.id) })
      toast.success(t(carpeta ? 'documentos.carpeta_guardada' : 'documentos.carpeta_creada'))
      onHecho?.(c.id)
      onClose()
    },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open onClose={onClose} size="md" cambiosSinGuardar={cambiado}
      title={carpeta ? t('documentos.ajustes_de_carpeta', { nombre: carpeta.nombre }) : t('documentos.nueva_carpeta')}>
      <div className="u-stack-12">
        <Input label={t('documentos.nombre')} required value={f.nombre} maxLength={255} autoFocus
          onChange={e => poner('nombre', e.target.value)} />
        {carpeta?.protegida && <Aviso tono="info">{t('documentos.carpeta_protegida_ayuda')}</Aviso>}
        <div className="ui-rejilla-campos">
          <Select label={t('documentos.tipo_por_defecto')} value={f.tipo_por_defecto_id ?? ''} placeholder={false}
            onChange={e => poner('tipo_por_defecto_id', e.target.value || null)}
            options={[{ value: '', label: t('documentos.el_de_la_categoria') }, ...tipos.map(x => ({ value: x.id, label: nombreDeTipo(x, lang) }))]} />
          <Select label={t('documentos.clasificacion')} value={f.clasificacion ?? ''} placeholder={false}
            hint={t('documentos.clasificacion_carpeta_ayuda')}
            onChange={e => poner('clasificacion', (e.target.value || null) as Clasificacion | null)}
            options={[{ value: '', label: t('documentos.clasif_heredada') }, ...CLASIFICACIONES.map(c => ({ value: c, label: etiquetaClasificacion(t as Traductor, c) }))]} />
          <Input label={t('documentos.retencion_dias')} type="number" min={1} value={f.retencion_dias ?? ''}
            hint={t('documentos.retencion_carpeta_ayuda')}
            onChange={e => poner('retencion_dias', e.target.value === '' ? null : Math.max(1, Number(e.target.value) || 1))} />
        </div>
        {(!carpeta || carpeta.padre_id) && (
          <Switch checked={f.hereda_permisos ?? true} onChange={v => poner('hereda_permisos', v)}
            label={t('documentos.hereda_permisos')} ayuda={t('documentos.hereda_permisos_ayuda')} />
        )}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('documentos.cancelar')}</Button>
          <Button onClick={() => guardar.mutate()} loading={guardar.isPending} disabled={!f.nombre.trim()}>{t('documentos.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

// ── Mover ────────────────────────────────────────────────────────────────────

export function ModalMover({ titulo, carpetas, excluirRamaDe, actual, onClose, onMover, ocupado }: {
  titulo: string
  carpetas: Carpeta[]
  /** Al mover una carpeta, ni ella ni su rama pueden ser destino. */
  excluirRamaDe?: string | null
  actual?: string | null
  onClose: () => void
  onMover: (destino: string) => void
  ocupado?: boolean
}) {
  const { t } = useAppLang()
  const opciones = useMemo(() => opcionesDeCarpeta(carpetas, excluirRamaDe), [carpetas, excluirRamaDe])
  const [destino, setDestino] = useState('')
  return (
    <Modal open onClose={onClose} size="sm" title={titulo} avisarSinGuardar={false}>
      <div className="u-stack-12">
        <Select label={t('documentos.carpeta_destino')} value={destino} onChange={e => setDestino(e.target.value)}
          placeholder={t('documentos.elige_carpeta')}
          options={opciones.filter(o => o.value !== actual)} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('documentos.cancelar')}</Button>
          <Button onClick={() => onMover(destino)} disabled={!destino} loading={ocupado}>{t('documentos.mover')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

// ── Concesiones (carpeta o documento) ────────────────────────────────────────

type TipoDeSujeto = 'user_id' | 'role' | 'department' | 'team'

export function nombreDeSujeto(t: Traductor, c: Concesion) {
  if (c.user_id) return c.user_name || c.user_id
  if (c.role) return t('documentos.sujeto_rol', { valor: etiquetaCodigo(t as never, 'rol_usuario', c.role) })
  if (c.department) return t('documentos.sujeto_departamento', { valor: c.department })
  if (c.team) return t('documentos.sujeto_equipo', { valor: c.team })
  return '—'
}

/** Lista de concesiones con alta y baja. La usan la carpeta y el documento. */
export function ListaDeConcesiones({ concesiones, cargando, onConceder, onQuitar, puedeEditar, concediendo, ayuda }: {
  concesiones: Concesion[]
  cargando?: boolean
  onConceder: (c: ConcesionIn) => Promise<unknown>
  onQuitar: (c: Concesion) => void
  puedeEditar: boolean
  concediendo?: boolean
  ayuda?: string
}) {
  const { t } = useAppLang()
  const toast = useToast()
  const roles = useRolesReales()
  const [tipo, setTipo] = useState<TipoDeSujeto>('user_id')
  const [valor, setValor] = useState('')
  const [nivel, setNivel] = useState<NivelDeAcceso>('viewer')
  const [denegar, setDenegar] = useState(false)
  const [caduca, setCaduca] = useState('')
  const conceder = async () => {
    const v = valor.trim()
    if (!v) { toast.error(t('documentos.falta_sujeto')); return }
    await onConceder({ [tipo]: v, access_level: nivel, denegar, expires_at: caduca ? new Date(caduca).toISOString() : null })
    setValor(''); setCaduca(''); setDenegar(false)
  }
  return (
    <div className="u-stack-12">
      {ayuda && <p className="doc-ayuda">{ayuda}</p>}
      <Tabla<Concesion>
        etiqueta={t('documentos.concesiones')}
        filas={concesiones}
        cargando={cargando}
        densidad="compacta"
        vacio={{ icono: <ShieldCheck />, titulo: t('documentos.sin_concesiones') }}
        columnas={[
          { key: 'sujeto', label: t('documentos.sujeto'), cabeceraDeFila: true, render: (_v, c) => nombreDeSujeto(t as Traductor, c) },
          { key: 'access_level', label: t('documentos.nivel'), render: (_v, c) => c.denegar
            ? <StatusBadge kind="danger" caps={false}>{t('documentos.denegado')}</StatusBadge>
            : etiquetaNivel(t as Traductor, c.access_level) },
          { key: 'expires_at', label: t('documentos.caduca'), render: (_v, c) => (c.expires_at ? fmtDate(c.expires_at) : '—') },
          ...(puedeEditar ? [{
            key: 'acciones', label: <span className="u-sr-only">{t('documentos.acciones')}</span>, sortable: false,
            render: (_v: never, c: Concesion) => (
              <AccionesDeFila>
                <IconButton variante="caja" tono="peligro" ariaLabel={t('documentos.quitar_concesion', { sujeto: nombreDeSujeto(t as Traductor, c) })}
                  onClick={() => onQuitar(c)}><Trash2 /></IconButton>
              </AccionesDeFila>
            ),
          }] : []),
        ]}
      />
      {puedeEditar && (
        <div className="u-stack-12">
          <Segmentado aria-label={t('documentos.tipo_de_sujeto')} valor={tipo} onChange={v => { setTipo(v as TipoDeSujeto); setValor('') }}
            opciones={(['user_id', 'role', 'department', 'team'] as TipoDeSujeto[]).map(s => ({ valor: s, etiqueta: t(`documentos.sujeto_${s}`) }))} />
          <div className="ui-rejilla-campos">
            {tipo === 'user_id' && <UserSelect label={t('documentos.persona')} value={valor} onChange={id => setValor(id)} />}
            {tipo === 'role' && (
              <Select label={t('documentos.rol')} value={valor} onChange={e => setValor(e.target.value)} placeholder={t('documentos.elige_rol')}
                options={roles.map(r => ({ value: r.id, label: r.etiqueta }))} />
            )}
            {(tipo === 'department' || tipo === 'team') && (
              <Input label={t(tipo === 'team' ? 'documentos.equipo' : 'documentos.departamento')} value={valor} maxLength={100}
                onChange={e => setValor(e.target.value)} />
            )}
            <Select label={t('documentos.nivel')} value={nivel} placeholder={false} onChange={e => setNivel(e.target.value as NivelDeAcceso)}
              disabled={denegar} options={NIVELES.map(n => ({ value: n, label: etiquetaNivel(t as Traductor, n) }))} />
            <CampoFecha label={t('documentos.caducidad_opcional')} value={caduca} onChange={setCaduca} />
          </div>
          <Checkbox checked={denegar} onChange={setDenegar} label={t('documentos.denegar')} ayuda={t('documentos.denegar_ayuda')} />
          <div>
            <Button icon={denegar ? <Ban /> : <ShieldCheck />} variant={denegar ? 'danger' : 'primary'} loading={concediendo} onClick={() => void conceder()}>
              {t(denegar ? 'documentos.denegar_acceso' : 'documentos.conceder_acceso')}
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}

export function ModalPermisosDeCarpeta({ carpeta, onClose }: { carpeta: Carpeta; onClose: () => void }) {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { data = [], isLoading, isError, error } = useQuery({
    queryKey: CLAVES_DOCUMENTOS.permisosCarpeta(carpeta.id),
    queryFn: () => documentosApi.permisosDeCarpeta(carpeta.id),
  })
  const refrescar = () => {
    void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.permisosCarpeta(carpeta.id) })
    void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.carpetas })
    void qc.invalidateQueries({ queryKey: ['documentos', 'acceso'] })
  }
  const conceder = useMutation({
    mutationFn: (c: ConcesionIn) => documentosApi.concederEnCarpeta(carpeta.id, c),
    onSuccess: () => { refrescar(); toast.success(t('documentos.concesion_guardada')) },
    onError: e => toast.error(extractErr(e)),
  })
  const quitar = useMutation({
    mutationFn: (c: Concesion) => documentosApi.quitarEnCarpeta(carpeta.id, c.id),
    onSuccess: () => { refrescar(); toast.success(t('documentos.concesion_quitada')) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open onClose={onClose} size="lg" avisarSinGuardar={false} title={t('documentos.permisos_de', { nombre: carpeta.nombre })}
      subtitle={carpeta.hereda_permisos ? t('documentos.hereda_si') : t('documentos.hereda_no')}>
      {isLoading ? <Cargando compacto texto={t('documentos.cargando')} />
        : isError ? <Aviso tono="peligro">{extractErr(error)}</Aviso>
          : (
            <ListaDeConcesiones concesiones={data} puedeEditar concediendo={conceder.isPending}
              ayuda={t('documentos.permisos_carpeta_ayuda')}
              onConceder={c => conceder.mutateAsync(c)}
              onQuitar={async c => {
                if (await confirmar({ message: t('documentos.quitar_concesion_confirmar', { sujeto: nombreDeSujeto(t as Traductor, c) }), danger: true })) quitar.mutate(c)
              }} />
          )}
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{t('documentos.cerrar')}</Button>
      </PieDeModal>
    </Modal>
  )
}
