/**
 * Constructor común, en lista, de los formularios de otros módulos (Auditorías F7, docs/AUDITORIAS.md §16): una
 * sola lista de preguntas (añadir, subir, bajar, quitar) y el panel de propiedades del motor (`EditorDePregunta`
 * en modo sencillo: sin lo propio de auditorías). Lo usan los formularios públicos (campos adicionales), las
 * plantillas de PIR (criterios y preguntas) y los cuestionarios de los ciclos de evaluación (cierre de F7, §16.8).
 * Solo kit.
 *
 * Cierre de F7: `nueva` da la pregunta que se añade con lo que fija el módulo (p. ej. un criterio de PIR con sus
 * opciones sí / parcial / no) y `restricciones` oculta lo que el módulo no guarda. El idioma de edición puede venir
 * de fuera (`idioma` + `onIdioma`) para que varias listas de la misma pantalla se editen en el mismo idioma.
 */
import { useState } from 'react'
import { ArrowDown, ArrowUp, Plus, Trash2 } from 'lucide-react'
import { Button, IconButton, Pulsable, Segmentado } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import type { PreguntaDef } from '../../lib/formularios/evaluar'
import type { CatalogoFrm } from '../../services/api/formularios'
import { EditorDePregunta, type RestriccionesDePregunta } from './EditorDePregunta'
import { IDIOMAS_FRM, claveNueva, conTipo, preguntaNueva, textoEn } from './comun'
import './Formularios.css'

interface Props {
  preguntas: PreguntaDef[]
  onChange: (preguntas: PreguntaDef[]) => void
  /** Tipos de pregunta que admite el módulo. */
  tipos: string[]
  /** Idioma en que se escriben los textos al empezar. */
  idiomaInicial?: string
  /** Idioma de edición controlado desde fuera (con `onIdioma`); sin él, la lista lleva el suyo. */
  idioma?: string
  onIdioma?: (idioma: string) => void
  /** Las condiciones (`visible_si`, `obligatoria_si`) entre preguntas de la lista. */
  conLogica?: boolean
  disabled?: boolean
  /** La pregunta que se añade (por defecto, una del primer tipo, opcional). */
  nueva?: (clavesUsadas: string[]) => PreguntaDef
  /** Lo que el módulo fija y no deja editar. */
  restricciones?: RestriccionesDePregunta
  /** Claves que ya usan otras listas de la misma definición (deben ser únicas en toda la versión). */
  clavesDeFuera?: string[]
  /** Nombre accesible de la lista. */
  etiqueta?: string
}

export default function EditorDeLista({ preguntas, onChange, tipos, idiomaInicial = 'es', idioma: idiomaFuera, onIdioma,
  conLogica, disabled, nueva, restricciones, clavesDeFuera = [], etiqueta }: Props) {
  const t = useAppT()
  const [sel, setSel] = useState<number | null>(preguntas.length ? 0 : null)
  const [idiomaPropio, setIdiomaPropio] = useState(idiomaInicial)
  const idioma = idiomaFuera ?? idiomaPropio
  const setIdioma = onIdioma ?? setIdiomaPropio
  const catalogo: CatalogoFrm = {
    tipos, puntuables: [], evidencias: ['ninguna'], usos: [], familias: [], clasificaciones: [], operadores: [],
    combinadores: [], idiomas: [...IDIOMAS_FRM], niveles_lpa: [],
  }
  const claves = preguntas.map(p => p.clave)
  const todas = [...claves, ...clavesDeFuera]
  const cambiar = (i: number, p: PreguntaDef) => onChange(preguntas.map((x, j) => (j === i ? p : x)))
  const mover = (i: number, d: number) => {
    const j = i + d
    if (j < 0 || j >= preguntas.length) return
    const sig = [...preguntas]
    ;[sig[i], sig[j]] = [sig[j], sig[i]]
    onChange(sig)
    setSel(j)
  }
  const anadir = () => {
    const pregunta = nueva
      ? nueva(todas)
      : conTipo({ ...preguntaNueva(claveNueva('campo', todas)), obligatoria: false, permite_na: false }, tipos[0] ?? 'texto_corto')
    onChange([...preguntas, pregunta])
    setSel(preguntas.length)
  }
  const quitar = (i: number) => {
    onChange(preguntas.filter((_x, j) => j !== i))
    setSel(null)
  }
  const actual = sel !== null ? preguntas[sel] : undefined
  return (
    <div className="u-stack-12">
      {!idiomaFuera && (
        <Segmentado aria-label={t('frm.idioma_edicion')} valor={idioma} onChange={setIdioma}
          opciones={IDIOMAS_FRM.map(x => ({ valor: x, etiqueta: x.toUpperCase() }))} />)}
      <div className="frm-constructor">
        <div className="frm-lista-editable" role="list" aria-label={etiqueta}>
          {preguntas.map((p, i) => (
            <div key={`${p.clave}-${i}`} className="frm-fila" role="listitem">
              <Pulsable className={`frm-nodo ${sel === i ? 'frm-nodo--activo' : ''}`} onClick={() => setSel(i)}>
                {textoEn(p.textos ?? null, idioma) || t('frm.sin_texto')}
              </Pulsable>
              {!disabled && (<>
                <IconButton variante="caja" ariaLabel={t('frm.subir')} disabled={i === 0} onClick={() => mover(i, -1)}><ArrowUp /></IconButton>
                <IconButton variante="caja" ariaLabel={t('frm.bajar')} disabled={i === preguntas.length - 1}
                  onClick={() => mover(i, 1)}><ArrowDown /></IconButton>
                <IconButton variante="caja" tono="peligro" ariaLabel={t('frm.quitar_pregunta')} onClick={() => quitar(i)}><Trash2 /></IconButton>
              </>)}
            </div>
          ))}
          {!disabled && <div><Button variant="secondary" icon={<Plus />} onClick={anadir}>{t('frm.anadir_pregunta')}</Button></div>}
        </div>
        <div>
          {actual && sel !== null && (
            <EditorDePregunta sencillo pregunta={actual} onChange={p => cambiar(sel, p)} idioma={idioma} catalogo={catalogo}
              campos={conLogica ? preguntas.filter((_x, j) => j !== sel) : undefined} clavesUsadas={todas} disabled={disabled}
              restricciones={restricciones} />)}
        </div>
      </div>
    </div>
  )
}
