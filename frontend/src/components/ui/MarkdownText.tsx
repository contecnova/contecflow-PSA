/**
 * Markdown mínimo de las respuestas de IA y de los artículos: párrafos, saltos de
 * línea, títulos (`#` a `####`), viñetas (`* ` o `- `), **negrita** y *cursiva*. Sin HTML: cada trozo es texto de React.
 *
 * Revisión 2026-11: vivía dentro de NarrativeCard; el resultado de NexusAgent
 * enseñaba los asteriscos en crudo.
 *
 * 30-11-2026 (F4 del gestor documental): con `citas`, cada `[n]` del texto que sea una de ellas se
 * pulsa (`onCita(n)`): Nexus lleva a la cita n de sus fuentes. Sin `citas`, igual que siempre.
 * F5: con `kb`, también cada `[KB-0012]` que sea uno de los artículos citados (`onKb(numero)`; NexusAssist).
 */
import React from 'react'
import { Pulsable } from './Controles'
import './MarkdownText.css'

type OpcionesDeKb = { numeros: ReadonlySet<string>; onKb: (numero: string) => void; etiqueta: (numero: string) => string }
type OpcionesDeCita = {
  citas: ReadonlySet<number>
  onCita: (n: number) => void
  etiqueta: (n: number) => string
  /** Artículos de la KB citados como `[KB-n]` (el número tal cual: `KB-0012`). */
  kb?: OpcionesDeKb
}

const CITA = /(\[(?:KB-\d{1,8}|\d{1,3})\])/

function conCitas(texto: string, opciones: OpcionesDeCita | null, clave: string): React.ReactNode {
  if (!opciones || !CITA.test(texto)) return texto
  return texto.split(CITA).map((trozo, i) => {
    const n = /^\[(\d{1,3})\]$/.exec(trozo)?.[1]
    if (n && opciones.citas.has(Number(n))) {
      return <Pulsable key={`${clave}-${i}`} className="markdown-text-cita" aria-label={opciones.etiqueta(Number(n))} onClick={() => opciones.onCita(Number(n))}>{trozo}</Pulsable>
    }
    const kb = /^\[(KB-\d{1,8})\]$/.exec(trozo)?.[1]
    if (kb && opciones.kb?.numeros.has(kb)) {
      const o = opciones.kb
      return <Pulsable key={`${clave}-${i}`} className="markdown-text-cita" aria-label={o.etiqueta(kb)} onClick={() => o.onKb(kb)}>{trozo}</Pulsable>
    }
    return trozo
  })
}

const VINETA = /^\s*[*-]\s+/
const TITULO = /^\s*(#{1,4})\s+/

function enLinea(texto: string, citas: OpcionesDeCita | null = null) {
  return texto.split(/(\*\*[^*]+\*\*|\*[^*\s][^*]*\*)/).map((trozo, i) => {
    if (/^\*\*[^*]+\*\*$/.test(trozo)) return <strong key={i}>{conCitas(trozo.slice(2, -2), citas, String(i))}</strong>
    if (/^\*[^*\s][^*]*\*$/.test(trozo)) return <em key={i}>{conCitas(trozo.slice(1, -1), citas, String(i))}</em>
    return <React.Fragment key={i}>{conCitas(trozo, citas, String(i))}</React.Fragment>
  })
}

export default function MarkdownText({ text, className, style, citas }: {
  text: string
  className?: string
  style?: React.CSSProperties
  /** `[n]` pulsables: los números que existen, qué hacer y su nombre accesible. */
  citas?: OpcionesDeCita
}) {
  const c = citas && (citas.citas.size > 0 || (citas.kb?.numeros.size ?? 0) > 0) ? citas : null
  return (
    <div className={className} style={style}>
      {text.split(/\n\n+/).map((parrafo, pi) => (
        <p key={pi} className={`${pi > 0 ? 'markdown-text-parrafo-titulo' : 'markdown-text-parrafo-normal'}`}>
          {parrafo.split(/\n/).map((linea, li) => TITULO.test(linea) ? (
            <strong className={`uimarktext-negrita ${li ? 'markdown-text-negrita-con-aire' : 'markdown-text-negrita-compacta'}`} key={li} role="heading" aria-level={Math.min(6, (linea.match(TITULO)?.[1].length ?? 1) + 2)}>
              {enLinea(linea.replace(TITULO, ''), c)}
            </strong>
          ) : (
            <span key={li} className={VINETA.test(linea) ? 'markdown-text-vineta' : undefined}>
              {li > 0 && !VINETA.test(linea) && <br />}
              {VINETA.test(linea) ? <>{'•  '}{enLinea(linea.replace(VINETA, ''), c)}</> : enLinea(linea, c)}
            </span>
          ))}
        </p>
      ))}
    </div>
  )
}
