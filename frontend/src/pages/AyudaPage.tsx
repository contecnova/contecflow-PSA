/**
 * AyudaPage — el manual de contecflow dentro de la aplicación (16-12-2026, PENDIENTE 82; docs/MANUAL.md).
 *
 * `/ayuda` abre la primera página que la persona puede ver; `/ayuda/:pagina`, esa. El índice filtra por la misma
 * matriz de permisos que las pantallas: cada cual ve la ayuda de lo que puede usar.
 */
import { useEffect, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, BookOpen, Printer, Search } from 'lucide-react'
import { Link, NavLink, useLocation, useParams } from 'react-router-dom'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { Aviso, Buscador, Button, Cargando, EmptyState, EnlaceBoton, EstadoDeError } from '../components/ui'
import DocumentoMarkdown from '../components/ui/DocumentoMarkdown'
import { useAuth } from '../context/AuthContext'
import { useAppLang } from '../i18n/AppLangContext'
import { buscarEnElManual } from '../manual/buscar'
import { cargarManual, idiomaDelManual } from '../manual/contenido'
import { indiceVisible, type PaginaDelManual } from '../manual/indice'
import { aBloques } from '../manual/markdown'
import './AyudaPage.css'

export default function AyudaPage() {
  const { pagina } = useParams()
  const { hash } = useLocation()
  const { puede } = useAuth()
  const { t, lang } = useAppLang()
  const idioma = idiomaDelManual(lang)
  const [texto, setTexto] = useState('')
  const { data: paginas, isLoading, error, refetch } = useQuery({
    queryKey: ['manual', idioma], queryFn: () => cargarManual(idioma), staleTime: Infinity,
  })

  const indice = useMemo(() => indiceVisible((p: PaginaDelManual) => !p.capacidad || puede(p.capacidad)), [puede])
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
                    <NavLink to={`/ayuda/${p.id}`} onClick={() => setTexto('')}
                      className={`ayuda__enlace ${p.id === id ? 'ayuda__enlace--activa' : ''}`}>{titulo(p.id) ?? p.id}</NavLink>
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
                <Link key={`${r.id}-${r.ancla}`} className="ayuda__resultado" to={`/ayuda/${r.id}${r.ancla ? `#${r.ancla}` : ''}`} onClick={() => setTexto('')}>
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
              enlace={destino => {
                const [tipo, resto] = [destino.slice(0, destino.indexOf(':')), destino.slice(destino.indexOf(':') + 1)]
                if (tipo === 'manual') return orden.includes(resto.split('#')[0]) ? { to: `/ayuda/${resto}` } : undefined
                return tipo === 'app' ? { to: resto, aparte: true } : undefined
              }} />
            <div className="ayuda__pie">
              {anterior ? <EnlaceBoton variant="secondary" to={`/ayuda/${anterior}`} icon={<ArrowLeft />}>{titulo(anterior)}</EnlaceBoton> : <span />}
              {siguiente && <EnlaceBoton variant="secondary" to={`/ayuda/${siguiente}`} icon={<ArrowRight />}>{titulo(siguiente)}</EnlaceBoton>}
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
