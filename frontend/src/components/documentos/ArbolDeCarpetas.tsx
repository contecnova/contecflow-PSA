/**
 * Árbol de carpetas del explorador (izquierda). Solo enseña lo que el servidor devuelve
 * (`GET /documents/carpetas`: lo que puedo leer y los caminos hasta ello). «Todos los documentos»
 * quita el filtro de carpeta. Una carpeta con la herencia cortada lleva el candado (excepción).
 */
import { useEffect, useMemo, useState } from 'react'
import { ChevronDown, ChevronRight, Folder, FolderLock, FolderOpen, Library } from 'lucide-react'
import { Cargando, EmptyState, IconButton, Pulsable } from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import type { Carpeta } from '../../services/api/documentosGestor'
import { construirArbol, type NodoDeCarpeta } from './comun'

export default function ArbolDeCarpetas({ carpetas, cargando, seleccionada, onSeleccionar }: {
  carpetas: Carpeta[]
  cargando?: boolean
  seleccionada: string | null
  onSeleccionar: (id: string | null) => void
}) {
  const { t } = useAppLang()
  const arbol = useMemo(() => construirArbol(carpetas), [carpetas])
  // Abiertas: las raíces y el camino hasta la seleccionada.
  const [abiertas, setAbiertas] = useState<Set<string>>(new Set())
  useEffect(() => {
    setAbiertas(prev => {
      const n = new Set(prev)
      arbol.forEach(r => n.add(r.id))
      const sel = carpetas.find(c => c.id === seleccionada)
      sel?.ruta.split('/').filter(Boolean).forEach(id => n.add(id))
      return n
    })
  }, [arbol, carpetas, seleccionada])
  const alternar = (id: string) => setAbiertas(prev => {
    const n = new Set(prev)
    if (n.has(id)) n.delete(id)
    else n.add(id)
    return n
  })

  return (
    <nav className="doc-arbol" aria-label={t('documentos.carpetas')}>
      <Pulsable className={`doc-arbol__fila${seleccionada === null ? ' doc-arbol__fila--activa' : ''}`}
        aria-current={seleccionada === null ? 'true' : undefined} onClick={() => onSeleccionar(null)}>
        <Library size={16} aria-hidden="true" />
        <span className="doc-arbol__nombre">{t('documentos.todos_los_documentos')}</span>
      </Pulsable>
      {cargando && <Cargando compacto texto={t('documentos.cargando_carpetas')} />}
      {!cargando && !arbol.length && <EmptyState compacto icon={<Folder />} title={t('documentos.sin_carpetas')} />}
      <ul className="doc-arbol__lista" role="tree" aria-label={t('documentos.carpetas')}>
        {arbol.map(n => <Nodo key={n.id} nodo={n} abiertas={abiertas} alternar={alternar}
          seleccionada={seleccionada} onSeleccionar={onSeleccionar} />)}
      </ul>
    </nav>
  )
}

function Nodo({ nodo, abiertas, alternar, seleccionada, onSeleccionar }: {
  nodo: NodoDeCarpeta
  abiertas: Set<string>
  alternar: (id: string) => void
  seleccionada: string | null
  onSeleccionar: (id: string) => void
}) {
  const { t } = useAppLang()
  const abierta = abiertas.has(nodo.id)
  const activa = seleccionada === nodo.id
  const icono = !nodo.hereda_permisos ? <FolderLock size={16} aria-hidden="true" />
    : abierta && nodo.hijas.length ? <FolderOpen size={16} aria-hidden="true" /> : <Folder size={16} aria-hidden="true" />
  return (
    <li role="treeitem" aria-expanded={nodo.hijas.length ? abierta : undefined} aria-selected={activa}>
      <div className="doc-arbol__nodo">
        {nodo.hijas.length ? (
          <IconButton ariaLabel={t(abierta ? 'documentos.plegar' : 'documentos.desplegar', { nombre: nodo.nombre })}
            onClick={() => alternar(nodo.id)}>
            {abierta ? <ChevronDown /> : <ChevronRight />}
          </IconButton>
        ) : <span className="doc-arbol__hueco" aria-hidden="true" />}
        <Pulsable className={`doc-arbol__fila${activa ? ' doc-arbol__fila--activa' : ''}`}
          aria-current={activa ? 'true' : undefined}
          title={!nodo.hereda_permisos ? t('documentos.herencia_cortada') : undefined}
          onClick={() => { onSeleccionar(nodo.id); if (nodo.hijas.length && !abierta) alternar(nodo.id) }}>
          {icono}
          <span className="doc-arbol__nombre">{nodo.nombre}</span>
        </Pulsable>
      </div>
      {abierta && nodo.hijas.length > 0 && (
        <ul className="doc-arbol__lista doc-arbol__lista--hija" role="group">
          {nodo.hijas.map(h => <Nodo key={h.id} nodo={h} abiertas={abiertas} alternar={alternar}
            seleccionada={seleccionada} onSeleccionar={onSeleccionar} />)}
        </ul>
      )}
    </li>
  )
}
