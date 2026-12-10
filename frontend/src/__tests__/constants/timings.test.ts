// Pilot test for centralized timing constants — audit #47.
// Guards against accidental sign-flip, zeroing, or breaking the documented
// ordering invariants (stale tiers, WebSocket reconnect initial<max).
import { describe, it, expect } from 'vitest';
import * as T from '../../constants/timings';

describe('constants/timings', () => {
  it('stale tiers grow monotonically: 5min < 10min < 1h', () => {
    expect(T.STALE_5_MIN_MS).toBeLessThan(T.STALE_10_MIN_MS);
    expect(T.STALE_10_MIN_MS).toBeLessThan(T.STALE_1_HOUR_MS);
  });

  it('WebSocket backoff: initial delay < max delay', () => {
    expect(T.WS_RECONNECT_INITIAL_MS).toBeLessThan(T.WS_RECONNECT_MAX_MS);
  });

  it('all exported numeric constants are positive numbers', () => {
    // Catch-all: any accidental NaN / negative / zero slips here.
    for (const [name, value] of Object.entries(T)) {
      if (typeof value !== 'number') continue;
      if (name === 'STALE_ALWAYS') { expect(value).toBe(0); continue; }
      expect(Number.isFinite(value), `${name} must be finite`).toBe(true);
      expect(value, `${name} must be > 0`).toBeGreaterThan(0);
    }
  });
});
