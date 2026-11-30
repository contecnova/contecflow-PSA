/**
 * Editor de una condición (`visible_si` / `obligatoria_si`) en el dialecto único del motor
 * (`{field, equals|not_equals|in|not_in|gt|gte|lt|lte|answered|contains}` combinadas con
 * `all`/`any`/`not`; docs/AUDITORIAS.md §10.2). El editor guiado cubre una lista de reglas
 * con «todas» o «alguna»; lo que no cabe ahí (anidadas, `not`) se edita como JSON. El servidor
 * valida la forma, las referencias y que no haya ciclos al publicar.
 */
import { useEffect, useState } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import { Button, IconButton, Input, Select, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { OPERADORES } from '../../lib/formularios/evaluar'
import type { Condicion, PreguntaDef } from '../../lib/formularios/evaluar'
import { valoresConocidos } from './comun'

type Regla = { field: string; op: string; valor: unknown }
type Modo = 'siempre' | 'all' | 'any' | 'avanzado'

const esObjeto = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)

function reglaDe(c: unknown): Regla | null {
  if (!esObjeto(c) || typeof c.field !== 'string') return null
  const ops = Object.keys(c).filter(k => k !== 'field')
  if (ops.length !== 1 || !(OPERADORES as readonly string[]).includes(ops[0])) return null
  return { field: c.field, op: ops[0], valor: c[ops[0]] }
}

/** La condición en el editor guiado, o null si hay que editarla como JSON. */
function analizar(c: Condicion): { modo: Modo; reglas: Regla[] } | null {
  if (!c || (esObjeto(c) && Object.keys(c).length === 0)) return { modo: 'siempre', reglas: [] }
  const sola = reglaDe(c)
  if (sola) return { modo: 'all', reglas: [sola] }
  for (const modo of ['all', 'any'] as const) {
    if (esObjeto(c) && Object.keys(c).length === 1 && Array.isArray(c[modo])) {
      const reglas = (c[modo] as unknown[]).map(reglaDe)
      if (reglas.every(Boolean)) return { modo, reglas: reglas as Regla[] }
    }
  }
  return null
}

function construir(modo: Modo, reglas: Regla[]): Condicion {
  if (modo === 'siempre' || reglas.length === 0) return null
  return { [modo]: reglas.map(r => ({ field: r.field, [r.op]: r.valor })) }
}

interface Props {
  etiqueta: string
  valor: Condicion
  onChange: (c: Condicion) => void
  /** Preguntas a las que puede apuntar (sin la propia). */
  campos: PreguntaDef[]
  idioma: string
  disabled?: boolean
}

export default function EditorDeCondicion({ etiqueta, valor, onChange, campos, idioma, disabled }: Props) {
  const t = useAppT()
  const guiada = analizar(valor)
  const [json, setJson] = useState(() => JSON.stringify(valor ?? null, null, 2))
  const [errorJson, setErrorJson] = useState(false)
  const [forzarJson, setForzarJson] = useState(false)
  useEffect(() => { setJson(JSON.stringify(valor ?? null, null, 2)); setErrorJson(false) }, [valor])
  const modo: Modo = forzarJson || !guiada ? 'avanzado' : guiada.modo
  const reglas = guiada?.reglas ?? []
  const etiquetaDe = (p: PreguntaDef) => `${p.clave} · ${p.textos?.[idioma] || p.textos?.es || ''}`
  const cambiarModo = (m: string) => {
    if (m === 'avanzado') { setForzarJson(true); return }
    setForzarJson(false)
    const base = reglas.length ? reglas : campos[0] ? [{ field: campos[0].clave, op: 'equals', valor: '' }] : []
    onChange(construir(m as Modo, base))
  }
  const cambiarRegla = (i: number, r: Partial<Regla>) =>
    onChange(construir(modo, reglas.map((x, j) => (j === i ? { ...x, ...r } : x))))
  return (
    <div className="u-stack-8">
      <Select label={etiqueta} value={modo} disabled={disabled} placeholder={false} onChange={e => cambiarModo(e.target.value)}
        options={(['siempre', 'all', 'any', 'avanzado'] as const).map(m => ({ value: m, label: t(`frm.cond_modo_${m}`) }))} />
      {(modo === 'all' || modo === 'any') && reglas.map((r, i) => {
        const campo = campos.find(c => c.clave === r.field)
        return (
          <div key={i} className="frm-regla">
            <Select label={t('frm.cond_pregunta')} value={r.field} disabled={disabled} placeholder={false}
              onChange={e => cambiarRegla(i, { field: e.target.value, valor: '' })}
              options={campos.map(c => ({ value: c.clave, label: etiquetaDe(c) }))} />
            <Select label={t('frm.cond_operador')} value={r.op} disabled={disabled} placeholder={false}
              onChange={e => cambiarRegla(i, { op: e.target.value, valor: e.target.value === 'answered' ? true : r.valor })}
              options={OPERADORES.map(o => ({ value: o, label: t(`frm.op_${o}`) }))} />
            <ValorDeRegla regla={r} campo={campo} disabled={disabled} onChange={v => cambiarRegla(i, { valor: v })} />
            <IconButton variante="caja" tono="peligro" ariaLabel={t('frm.cond_quitar')} disabled={disabled}
              onClick={() => onChange(construir(modo, reglas.filter((_x, j) => j !== i)))}><Trash2 /></IconButton>
          </div>
        )
      })}
      {(modo === 'all' || modo === 'any') && !disabled && campos.length > 0 && (
        <div><Button variant="secondary" size="sm" icon={<Plus />}
          onClick={() => onChange(construir(modo, [...reglas, { field: campos[0].clave, op: 'equals', valor: '' }]))}>
          {t('frm.cond_anadir')}</Button></div>)}
      {modo === 'avanzado' && (
        <Textarea label={t('frm.cond_json')} value={json} rows={5} disabled={disabled} hint={t('frm.cond_json_ayuda')}
          error={errorJson ? t('frm.cond_json_mal') : undefined}
          onChange={e => setJson(e.target.value)}
          onBlur={() => {
            try {
              const c = JSON.parse(json || 'null')
              setErrorJson(false)
              onChange(c)
            } catch {
              setErrorJson(true)
            }
          }} />)}
    </div>
  )
}

function ValorDeRegla({ regla, campo, disabled, onChange }: {
  regla: Regla; campo: PreguntaDef | undefined; disabled?: boolean; onChange: (v: unknown) => void
}) {
  const t = useAppT()
  const etiqueta = t('frm.cond_valor')
  if (regla.op === 'answered') {
    return <Select label={etiqueta} value={String(regla.valor === true)} disabled={disabled} placeholder={false}
      onChange={e => onChange(e.target.value === 'true')}
      options={[{ value: 'true', label: t('frm.si') }, { value: 'false', label: t('frm.no') }]} />
  }
  if (['gt', 'gte', 'lt', 'lte'].includes(regla.op)) {
    return <Input label={etiqueta} type="number" value={typeof regla.valor === 'number' ? regla.valor : ''} disabled={disabled}
      onChange={e => onChange(e.target.value === '' ? '' : Number(e.target.value))} />
  }
  if (regla.op === 'in' || regla.op === 'not_in') {
    const lista = Array.isArray(regla.valor) ? regla.valor.map(String).join(', ') : ''
    return <Input label={etiqueta} value={lista} disabled={disabled} hint={t('frm.cond_lista_ayuda')}
      onChange={e => onChange(e.target.value.split(',').map(x => x.trim()).filter(Boolean))} />
  }
  const conocidos = valoresConocidos(campo)
  if (conocidos) {
    return <Select label={etiqueta} value={String(regla.valor ?? '')} disabled={disabled}
      onChange={e => onChange(e.target.value)}
      options={conocidos.map(v => ({ value: v, label: ['ok', 'nok', 'na', 'si', 'no'].includes(v) ? t(`frm.resp_${v}`) : v }))} />
  }
  const numerico = campo?.tipo === 'numero' || campo?.tipo === 'escala'
  return <Input label={etiqueta} type={numerico ? 'number' : 'text'} value={String(regla.valor ?? '')} disabled={disabled}
    onChange={e => onChange(numerico && e.target.value !== '' ? Number(e.target.value) : e.target.value)} />
}
