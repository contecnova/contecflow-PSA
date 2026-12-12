// Vigilante (12-12-2026): `useToast()` devuelve siempre el mismo objeto. Si cambia
// al pintar un aviso, todo efecto que lo tenga en sus dependencias se repite:
// el cuaderno pedía una página borrada → 404 → aviso → efecto otra vez → 429.
import { describe, it, expect } from 'vitest';
import { useState } from 'react';
import { act, render } from '@testing-library/react';
import { ToastProvider, useToast } from '../context/ToastContext';

describe('ToastContext', () => {
  it('la identidad de toast no cambia al mostrar avisos', () => {
    const vistos: unknown[] = [];
    function Sonda() {
      const toast = useToast();
      const [, setN] = useState(0);
      vistos.push(toast);
      return <button onClick={() => { toast.error('fallo'); setN(n => n + 1) }}>x</button>;
    }
    const { getByText } = render(<ToastProvider><Sonda /></ToastProvider>);
    act(() => { getByText('x').click(); });
    act(() => { getByText('x').click(); });
    expect(vistos.length).toBeGreaterThan(1);
    expect(new Set(vistos).size).toBe(1);
  });
});
