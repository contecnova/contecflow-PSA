/**
 * DocumentoMarkdown — páginas largas con títulos, listas, tablas, avisos y capturas (16-12-2026, docs/MANUAL.md).
 * Para respuestas cortas de la IA o artículos sigue `MarkdownText`. Sin HTML: todo son elementos de React.
 *
 *   <DocumentoMarkdown texto={cuerpo} traducir={clave => t(clave)} captura={n => `/manual/es/${n}.webp`} enlace={…} />
 */
import { Fragment, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { aBloques, type Bloque, type TonoDeNota } from '../../manual/markdown'
import Aviso, { type TonoDeAviso } from './Aviso'
import './DocumentoMarkdown.css'

export interface DocumentoMarkdownProps {
  texto: string
  /** Texto real de una clave de la aplicación (`{{modulo.clave}}`). */
  traducir: (clave: string) => string
  /** Dirección de la imagen de una captura. */
  captura: (nombre: string) => string
  /** Ruta a la que lleva un enlace interno (`manual:…`, `app:…`), o undefined si no se puede abrir. */
  enlace: (destino: string) => { to: string; aparte?: boolean } | undefined
}

const TONO: Record<TonoDeNota, TonoDeAviso> = { consejo: 'info', importante: 'aviso', ojo: 'peligro' }
const EN_LINEA = /(\*\*[^*]+\*\*|`[^`]+`|\{\{[\w.:-]+\}\}|\[[^\]]+\]\([^)\s]+\))/

function enLinea(texto: string, p: DocumentoMarkdownProps): ReactNode {
  return texto.split(EN_LINEA).map((trozo, i) => {
    if (trozo.startsWith('**') && trozo.endsWith('**') && trozo.length > 4) return <strong key={i}>{enLinea(trozo.slice(2, -2), p)}</strong>
    if (trozo.startsWith('`') && trozo.length > 2) return <code key={i}>{trozo.slice(1, -1)}</code>
    if (trozo.startsWith('{{')) return <span key={i} className="doc-md__pantalla">{p.traducir(trozo.slice(2, -2)).replace(/\s*\*$/, '')}</span>
    const m = /^\[([^\]]+)\]\(([^)\s]+)\)$/.exec(trozo)
    if (!m) return <Fragment key={i}>{trozo}</Fragment>
    if (/^https:\/\//.test(m[2])) return <a key={i} href={m[2]} target="_blank" rel="noreferrer">{enLinea(m[1], p)}</a>
    const destino = p.enlace(m[2])
    if (!destino) return <Fragment key={i}>{enLinea(m[1], p)}</Fragment>
    return <Link key={i} to={destino.to} {...(destino.aparte ? { target: '_blank', rel: 'noreferrer' } : {})}>{enLinea(m[1], p)}</Link>
  })
}

function pintar(bloques: Bloque[], p: DocumentoMarkdownProps): ReactNode {
  return bloques.map((b, i) => {
    switch (b.tipo) {
      case 'titulo': return b.nivel === 2
        ? <h2 key={i} id={b.ancla}>{enLinea(b.texto, p)}</h2>
        : <h3 key={i} id={b.ancla}>{enLinea(b.texto, p)}</h3>
      case 'parrafo': return <p key={i}>{enLinea(b.texto, p)}</p>
      case 'lista': {
        const Lista = b.ordenada ? 'ol' : 'ul'
        return <Lista key={i}>{b.elementos.map((e, j) => <li key={j}>{enLinea(e.texto, p)}{pintar(e.hijos, p)}</li>)}</Lista>
      }
      case 'tabla': return (
        <div key={i} className="doc-md__tabla">
          <table>
            <thead><tr>{b.cabecera.map((c, j) => <th key={j} scope="col">{enLinea(c, p)}</th>)}</tr></thead>
            <tbody>{b.filas.map((f, j) => <tr key={j}>{f.map((c, k) => <td key={k}>{enLinea(c, p)}</td>)}</tr>)}</tbody>
          </table>
        </div>
      )
      case 'nota': return <Aviso key={i} tono={TONO[b.tono]}><span>{enLinea(b.texto, p)}</span></Aviso>
      case 'captura': return (
        <figure key={i}>
          <img src={p.captura(b.nombre)} alt={b.texto} loading="lazy" />
          <figcaption>{b.texto}</figcaption>
        </figure>
      )
    }
  })
}

export default function DocumentoMarkdown(props: DocumentoMarkdownProps) {
  return <div className="doc-md">{pintar(aBloques(props.texto), props)}</div>
}
