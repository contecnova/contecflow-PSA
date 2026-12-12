/**
 * Subir un documento al gestor (F3): fichero, título, carpeta, tipo con sus metadatos (formulario generado
 * desde el tipo), clasificación, etiquetas y aprobación. Desde una ficha (proyecto, cliente, ticket, tarea y,
 * desde F5, hito con su proyecto) se manda su identificador: el servidor lo deja en la carpeta de esa ficha
 * (docs/DOCUMENTOS.md §2) y lo enlaza (D13).
 */
import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Upload } from 'lucide-react'
import { Aviso, Button, Checkbox, Input, Modal, PieDeModal, Select, Textarea } from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { CLASIFICACIONES, CLAVES_DOCUMENTOS, documentosApi, type Carpeta } from '../../services/api/documentosGestor'
import { etiquetaClasificacion, nombreDeTipo, opcionesDeCarpeta, SelectorDeFichero, useTipos, type Traductor } from './comun'
import FormularioDeMetadatos, { faltanObligatorios, limpiarMetadatos, type ValoresDeMetadatos } from './FormularioDeMetadatos'

/** Ficha desde la que se sube. F5: el hito manda también su proyecto (`proyectoId`). */
export type FichaDeOrigen = { entidad: 'project' | 'client' | 'ticket' | 'task' | 'milestone'; id: string; proyectoId?: string | null }

const CAMPO_DE_FICHA: Record<FichaDeOrigen['entidad'], string> = {
  project: 'project_id', client: 'client_id', ticket: 'ticket_id', task: 'task_id', milestone: 'milestone_id',
}

/** Campos de formulario de la ficha de origen (`project_id`, …, `milestone_id` y su proyecto). */
export function camposDeFicha(ficha: FichaDeOrigen | null | undefined): [string, string][] {
  if (!ficha) return []
  const campos: [string, string][] = [[CAMPO_DE_FICHA[ficha.entidad], ficha.id]]
  if (ficha.entidad === 'milestone' && ficha.proyectoId) campos.push(['project_id', ficha.proyectoId])
  return campos
}

export default function SubidaDeDocumento({ carpetas, carpetaInicial, ficha, onClose, onSubido }: {
  carpetas: Carpeta[]
  carpetaInicial?: string | null
  ficha?: FichaDeOrigen | null
  onClose: () => void
  onSubido?: (id: string) => void
}) {
  const { t, lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: tipos = [] } = useTipos()
  const [fichero, setFichero] = useState<File | null>(null)
  const [titulo, setTitulo] = useState('')
  const [descripcion, setDescripcion] = useState('')
  const [carpetaId, setCarpetaId] = useState(carpetaInicial ?? '')
  const [tipoId, setTipoId] = useState('')
  const [metadatos, setMetadatos] = useState<ValoresDeMetadatos>({})
  const [clasificacion, setClasificacion] = useState('')
  const [etiquetas, setEtiquetas] = useState('')
  const [aprobacion, setAprobacion] = useState(false)

  // El tipo por defecto de la carpeta elegida (si lo tiene).
  useEffect(() => {
    const c = carpetas.find(x => x.id === carpetaId)
    if (c?.tipo_por_defecto_id) setTipoId(c.tipo_por_defecto_id)
  }, [carpetaId, carpetas])
  const tipo = useMemo(() => tipos.find(x => x.id === tipoId) ?? null, [tipos, tipoId])
  const faltan = faltanObligatorios(metadatos, tipo)

  const subir = useMutation({
    mutationFn: () => {
      const fd = new FormData()
      fd.append('file', fichero as File)
      fd.append('title', titulo.trim() || (fichero as File).name)
      if (descripcion.trim()) fd.append('description', descripcion.trim())
      if (carpetaId) fd.append('carpeta_id', carpetaId)
      if (tipoId) fd.append('tipo_id', tipoId)
      const limpios = limpiarMetadatos(metadatos, tipo)
      if (Object.keys(limpios).length) fd.append('metadatos', JSON.stringify(limpios))
      if (clasificacion) fd.append('clasificacion', clasificacion)
      if (etiquetas.trim()) fd.append('tags', etiquetas)
      fd.append('requires_approval', String(aprobacion || !!tipo?.requiere_aprobacion))
      for (const [campo, valor] of camposDeFicha(ficha)) fd.append(campo, valor)
      return documentosApi.subir(fd)
    },
    onSuccess: d => {
      void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.todo })
      toast.success(t('documentos.subido'))
      onSubido?.(d.id)
      onClose()
    },
    onError: e => toast.error(extractErr(e)),
  })

  const cambiado = !!fichero || !!titulo.trim() || !!descripcion.trim()
  // Desde una ficha con carpeta propia el servidor ya sabe dónde va: la carpeta es opcional.
  const opciones = opcionesDeCarpeta(carpetas)

  return (
    <Modal open onClose={onClose} size="lg" cambiosSinGuardar={cambiado} title={t('documentos.subir_documento')}
      subtitle={t('documentos.subir_documento_ayuda')}>
      <div className="u-stack-12">
        <SelectorDeFichero fichero={fichero} etiqueta={t('documentos.elegir_fichero')}
          onFichero={f => { setFichero(f); if (f && !titulo) setTitulo(f.name.replace(/\.[^.]+$/, '')) }} />
        <div className="ui-rejilla-campos">
          <Input label={t('documentos.titulo')} required value={titulo} maxLength={255} onChange={e => setTitulo(e.target.value)} />
          <Select label={t('documentos.carpeta')} value={carpetaId} onChange={e => setCarpetaId(e.target.value)}
            placeholder={ficha ? t('documentos.carpeta_de_la_ficha') : t('documentos.carpeta_por_defecto')} options={opciones} />
          <Select label={t('documentos.tipo')} value={tipoId} onChange={e => { setTipoId(e.target.value); setMetadatos({}) }}
            placeholder={t('documentos.tipo_por_defecto_de_la_carpeta')}
            options={tipos.map(x => ({ value: x.id, label: nombreDeTipo(x, lang) }))} />
          <Select label={t('documentos.clasificacion')} value={clasificacion} onChange={e => setClasificacion(e.target.value)}
            placeholder={t('documentos.clasif_por_defecto')}
            options={CLASIFICACIONES.map(c => ({ value: c, label: etiquetaClasificacion(t as Traductor, c) }))} />
        </div>
        <Textarea label={t('documentos.descripcion')} rows={2} value={descripcion} onChange={e => setDescripcion(e.target.value)} />
        {tipo && tipo.campos.length > 0 && (
          <div className="u-stack-8">
            <h3 className="doc-subtitulo">{t('documentos.metadatos_de', { tipo: nombreDeTipo(tipo, lang) })}</h3>
            <FormularioDeMetadatos tipo={tipo} valores={metadatos} onCambiar={setMetadatos} />
          </div>
        )}
        <Input label={t('documentos.etiquetas')} hint={t('documentos.etiquetas_ayuda')} value={etiquetas} onChange={e => setEtiquetas(e.target.value)} />
        {tipo?.requiere_aprobacion
          ? <Aviso tono="info">{t('documentos.tipo_pide_aprobacion')}</Aviso>
          : <Checkbox checked={aprobacion} onChange={setAprobacion} label={t('documentos.requiere_aprobacion')} ayuda={t('documentos.requiere_aprobacion_ayuda')} />}
        {(clasificacion === 'confidencial' || clasificacion === 'restringido') && (
          <Aviso tono="aviso">{t('documentos.aviso_clasificacion_ia')}</Aviso>
        )}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('documentos.cancelar')}</Button>
          <Button icon={<Upload />} onClick={() => subir.mutate()} loading={subir.isPending} disabled={!fichero || faltan.length > 0}>
            {t('documentos.subir')}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
