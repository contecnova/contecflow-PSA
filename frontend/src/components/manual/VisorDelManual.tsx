/**
 * VisorDelManual — índice, buscador y página del manual (16-12-2026, PENDIENTE 82; docs/MANUAL.md).
 *
 * Lo usan la aplicación (`/ayuda`) y el portal de clientes (`/portal/ayuda`): cambian las páginas que se ven, el idioma
 * y de dónde salen los textos de pantalla; lo demás es lo mismo.
 */
import { useEffect, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, BookOpen, Printer, Search } from 'lucide-react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import PageHeader from '../layout/PageHeader'
import PageShell from '../layout/PageShell'
import { Aviso, Buscador, Button, Cargando, EmptyState, EnlaceBoton, EstadoDeError } from '../ui'
import DocumentoMarkdown from '../ui/DocumentoMarkdown'
import { buscarEnElManual } from '../../manual/buscar'
import { cargarManual, type IdiomaDelManual } from '../../manual/contenido'
import { type SeccionDelManual } from '../../manual/indice'
import { aBloques } from '../../manual/markdown'
import './VisorDelManual.css'

export interface VisorDelManualProps {
  /** Las páginas que puede ver esta persona. */
  indice: SeccionDelManual[]
  /** La página de la dirección; sin ella, la primera. */
  pagina?: string
  /** Ruta de la que cuelgan las páginas (`/ayuda`). */
  base: string
  idioma: IdiomaDelManual
  /** Textos de la aplicación y, con `portal:clave`, los del portal. */
  t: (clave: string, variables?: Record<string, unknown>) => string
}

/** Enlaces del texto: otra página del manual, una pantalla de la aplicación o una sección del portal. */
function destinoDe(enlace: string, base: string, visibles: string[]): { to: string; aparte?: boolean } | undefined {
  const [tipo, resto] = [enlace.slice(0, enlace.indexOf(':')), enlace.slice(enlace.indexOf(':') + 1)]
  if (tipo === 'manual') return visibles.includes(resto.split('#')[0]) ? { to: `${base}/${resto}` } : undefined
  if (tipo === 'app') return { to: resto, aparte: true }
  return tipo === 'portal' ? { to: `/portal?seccion=${resto}`, aparte: true } : undefined
}

export default function VisorDelManual({ indice, pagina, base, idioma, t }: VisorDelManualProps) {
  const { hash } = useLocation()
  const [texto, setTexto] = useState('')
  const { data: paginas, isLoading, error, refetch } = useQuery({
    queryKey: ['manual', idioma], queryFn: () => cargarManual(idioma), staleTime: Infinity,
  })

  const orden = useMemo(() => indice.flatMap(s => s.paginas.map(p => p.id)), [indice])
  const id = pagina ?? orden[0]
  const actual = orden.includes(id) ? paginas?.[id] : undefined
  const secciones = useMemo(
    () => (actual ? aBloques(actual.cuerpo).flatMap(b => (b.tipo === 'titulo' && b.nivel === 2 ? [b] : [])) : []), [actual])
  const resultados = useMemo(
    () => (paginas && texto.trim().length > 1 ? buscarEnElManual(paginas, orden, texto, t) : null), [paginas, orden, texto, t])

  // Al cambiar de página, arriba; con ancla, a su apartado.
  const listo = !!actual
  useEffect(() => {
    if (!listo) return
    const destino = hash ? document.getElementById(hash.slice(1)) : document.getElementById('ayuda-inicio')
    destino?.scrollIntoView?.({ block: 'start' })
  }, [id, hash, listo])

  const titulo = (otra: string | undefined) => (otra ? paginas?.[otra]?.titulo : undefined)
  const posicion = orden.indexOf(id)
  const [anterior, siguiente] = [orden[posicion - 1], posicion >= 0 ? orden[posicion + 1] : undefined]

  if (isLoading) return <PageShell><Cargando /></PageShell>
  if (error || !paginas) return <PageShell><EstadoDeError error={error} titulo={t('ayuda.error')} onReintentar={() => refetch()} /></PageShell>

  return (
    <PageShell>
      <div id="ayuda-inicio" />
      <PageHeader icon={<BookOpen />} title={actual && !resultados ? actual.titulo : t('ayuda.titulo')} subtitle={actual && !resultados ? actual.resumen : t('ayuda.subtitulo')}
        showListExport={false}
        actions={<Button variant="secondary" icon={<Printer />} onClick={() => window.print()}>{t('ayuda.imprimir')}</Button>} />
      <div className="ayuda">
        <aside className="ayuda__lado">
          <Buscador value={texto} onChange={setTexto} placeholder={t('ayuda.buscar')} aria-label={t('ayuda.buscar')} />
          <nav aria-label={t('ayuda.indice')}>
            {indice.map(s => (
              <section key={s.id}>
                <h2>{t(`ayuda.seccion_${s.id}`)}</h2>
                <ul>{s.paginas.map(p => (
                  <li key={p.id}>
                    <NavLink to={`${base}/${p.id}`} onClick={() => setTexto('')}
                      className={`ayuda__enlace ${p.id === id ? 'ayuda__enlace--activa' : ''}`}>{titulo(p.id)}</NavLink>
                  </li>
                ))}</ul>
              </section>
            ))}
          </nav>
        </aside>

        {resultados ? (
          <section aria-live="polite">
            <p className="ayuda__resumen">{t('ayuda.n_resultados', { n: resultados.length })}</p>
            {resultados.length === 0
              ? <EmptyState icon={<Search />} title={t('ayuda.sin_resultados', { texto })} description={t('ayuda.sin_resultados_desc')} />
              : resultados.map(r => (
                <Link key={`${r.id}-${r.ancla}`} className="ayuda__resultado" to={`${base}/${r.id}${r.ancla ? `#${r.ancla}` : ''}`} onClick={() => setTexto('')}>
                  <strong>{r.titulo}{r.apartado ? ` › ${r.apartado}` : ''}</strong>
                  <p>{r.extracto}</p>
                </Link>
              ))}
          </section>
        ) : actual ? (
          <article lang={actual.idioma}>
            {actual.aviso && <Aviso className="ayuda__aviso" tono="aviso">{t(`ayuda.${actual.aviso}`)}</Aviso>}
            <DocumentoMarkdown texto={actual.cuerpo} traducir={t}
              captura={nombre => `/manual/${actual.idioma}/${nombre}.webp`}
              enlace={destino => destinoDe(destino, base, orden)} />
            <div className="ayuda__pie">
              {anterior ? <EnlaceBoton variant="secondary" to={`${base}/${anterior}`} icon={<ArrowLeft />}>{titulo(anterior)}</EnlaceBoton> : <span />}
              {siguiente && <EnlaceBoton variant="secondary" to={`${base}/${siguiente}`} icon={<ArrowRight />}>{titulo(siguiente)}</EnlaceBoton>}
            </div>
          </article>
        ) : <EmptyState icon={<BookOpen />} title={t('ayuda.no_existe')} description={t('ayuda.no_existe_desc')} />}

        {actual && !resultados && secciones.length > 1 && (
          <nav className="ayuda__lado ayuda__lado--secciones" aria-label={t('ayuda.en_esta_pagina')}>
            <div>
              <h2>{t('ayuda.en_esta_pagina')}</h2>
              <ul>{secciones.map(s => <li key={s.ancla}><Link className="ayuda__enlace ayuda__enlace--sub" to={`#${s.ancla}`}>{s.texto}</Link></li>)}</ul>
            </div>
          </nav>
        )}
      </div>
    </PageShell>
  )
}
