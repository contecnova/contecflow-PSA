/**
 * Formulario de metadatos generado desde la definición del tipo documental (nada fijo en pantalla):
 * cada campo del tipo (`texto`, `texto_largo`, `numero`, `fecha`, `booleano`, `lista`, `persona`, `url`)
 * se pinta con su control del kit y su etiqueta en el idioma activo. Lo valida el servidor
 * (`documento_metadato_obligatorio`, `_no_valido`, `_desconocido`); aquí solo se marca lo obligatorio.
 */
import { CampoFecha, Checkbox, Input, Select, Textarea, UserSelect } from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import type { CampoDeTipo, TipoDocumental } from '../../services/api/documentosGestor'
import { textoEnIdioma } from './comun'

export type ValoresDeMetadatos = Record<string, unknown>

/** Quita lo vacío (el servidor trata la clave ausente como «sin valor»). */
export function limpiarMetadatos(valores: ValoresDeMetadatos, tipo: TipoDocumental | null | undefined): ValoresDeMetadatos {
  const salida: ValoresDeMetadatos = {}
  for (const campo of tipo?.campos ?? []) {
    const v = valores[campo.clave]
    if (v === undefined || v === null || v === '') continue
    salida[campo.clave] = campo.tipo === 'numero' ? Number(v) : v
  }
  return salida
}

/** Faltan obligatorios (para desactivar «Guardar» antes de ir al servidor). */
export function faltanObligatorios(valores: ValoresDeMetadatos, tipo: TipoDocumental | null | undefined): string[] {
  return (tipo?.campos ?? []).filter(c => c.obligatorio && c.tipo !== 'booleano' && (valores[c.clave] === undefined || valores[c.clave] === null || valores[c.clave] === ''))
    .map(c => c.clave)
}

export default function FormularioDeMetadatos({ tipo, valores, onCambiar, soloLectura }: {
  tipo: TipoDocumental | null | undefined
  valores: ValoresDeMetadatos
  onCambiar: (v: ValoresDeMetadatos) => void
  soloLectura?: boolean
}) {
  const { t, lang } = useAppLang()
  const campos = tipo?.campos ?? []
  if (!campos.length) return <p className="doc-ayuda">{t('documentos.tipo_sin_campos')}</p>
  const poner = (clave: string, v: unknown) => onCambiar({ ...valores, [clave]: v })
  return (
    <div className="ui-rejilla-campos">
      {campos.map(c => <Campo key={c.clave} campo={c} etiqueta={textoEnIdioma(c.etiquetas, lang, c.clave)}
        valor={valores[c.clave]} onCambiar={v => poner(c.clave, v)} soloLectura={soloLectura} />)}
    </div>
  )
}

function Campo({ campo, etiqueta, valor, onCambiar, soloLectura }: {
  campo: CampoDeTipo
  etiqueta: string
  valor: unknown
  onCambiar: (v: unknown) => void
  soloLectura?: boolean
}) {
  const { t } = useAppLang()
  const texto = valor === undefined || valor === null ? '' : String(valor)
  const requerido = !!campo.obligatorio
  switch (campo.tipo) {
    case 'texto_largo':
      return <Textarea label={etiqueta} required={requerido} value={texto} disabled={soloLectura} rows={3}
        onChange={e => onCambiar(e.target.value)} className="ui-rejilla-campos__ancho" />
    case 'numero':
      return <Input label={etiqueta} required={requerido} type="number" value={texto} disabled={soloLectura}
        onChange={e => onCambiar(e.target.value === '' ? '' : e.target.value)} />
    case 'fecha':
      return <CampoFecha label={etiqueta} required={requerido} value={texto} disabled={soloLectura}
        onChange={(v: string) => onCambiar(v)} />
    case 'booleano':
      return <Checkbox label={etiqueta} checked={valor === true} disabled={soloLectura} onChange={m => onCambiar(m)} />
    case 'lista':
      return (
        <Select label={etiqueta} required={requerido} value={texto} disabled={soloLectura} onChange={e => onCambiar(e.target.value)}
          options={[{ value: '', label: t('documentos.sin_valor') }, ...(campo.opciones ?? []).map(o => ({ value: o, label: o }))]} placeholder={false} />
      )
    case 'persona':
      return soloLectura
        ? <Input label={etiqueta} value={texto} disabled />
        : <UserSelect label={etiqueta} required={requerido} value={texto} onChange={id => onCambiar(id)} />
    case 'url':
      return <Input label={etiqueta} required={requerido} type="url" value={texto} disabled={soloLectura} onChange={e => onCambiar(e.target.value)} />
    default:
      return <Input label={etiqueta} required={requerido} value={texto} disabled={soloLectura} onChange={e => onCambiar(e.target.value)} />
  }
}
