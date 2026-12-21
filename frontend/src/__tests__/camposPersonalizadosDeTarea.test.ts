// PENDIENTE 94 D: los campos personalizados obligatorios se comprueban en el formulario de la tarea (alta y
// edición) antes de enviar; antes la tarea se guardaba y los valores daban 422 (`campo_obligatorio`).
import { describe, expect, it } from 'vitest'
import { claveDeCampo, erroresDeObligatorios, obligatoriosVacios, valoresParaGuardar } from '../pages/tareas/CamposPersonalizados'

const campos = [
  { id: 'a', field_type: 'text', is_required: true },
  { id: 'b', field_type: 'number', is_required: false },
  { id: 'c', field_type: 'boolean', is_required: true },
  { id: 'd', field_type: 'select', is_required: true },
]

describe('campos personalizados de la tarea', () => {
  it('marca los obligatorios vacíos o solo con espacios (un sí/no no falta nunca)', () => {
    expect(obligatoriosVacios(campos, {})).toEqual(['a', 'd'])
    expect(obligatoriosVacios(campos, { a: '   ', d: 'x' })).toEqual(['a'])
    expect(obligatoriosVacios(campos, { a: 'hola', d: 'x' })).toEqual([])
    expect(obligatoriosVacios(campos, { a: 0, d: 'x' })).toEqual([])
  })

  it('da el error de campo con la clave de cada campo', () => {
    expect(erroresDeObligatorios(campos, { a: 'x' }, 'Obligatorio')).toEqual({ [claveDeCampo('d')]: 'Obligatorio' })
    expect(erroresDeObligatorios(campos, { a: 'x', d: 'y' }, 'Obligatorio')).toEqual({})
  })

  it('un sí/no sin tocar se guarda como «false»; lo demás vacío como null', () => {
    expect(valoresParaGuardar(campos, { a: 'x' })).toEqual([
      { field_id: 'a', value: 'x' }, { field_id: 'b', value: null },
      { field_id: 'c', value: 'false' }, { field_id: 'd', value: null },
    ])
  })
})
