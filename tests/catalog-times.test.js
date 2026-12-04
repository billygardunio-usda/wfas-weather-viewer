import { describe, expect, it, vi } from 'vitest';
import { recentTimeCutoff, trimLayerTimes } from '../src/catalog-times.js';

describe('catalog time retention', () => {
  const now = new Date('2026-11-03T20:00:00Z');

  it('starts the rolling window at midnight five days ago', () => {
    expect(recentTimeCutoff(now).toISOString()).toBe('2026-10-29T00:00:00.000Z');
  });

  it('removes older history while retaining forecasts and the advertised default', () => {
    const layer = trimLayerTimes({
      times: ['2026-09-22T00:00:00Z', '2026-10-29T00:00:00Z', '2026-11-03T00:00:00Z', '2026-11-09T00:00:00Z'],
      defaultTime: '2026-11-03T00:00:00Z',
    }, now);
    expect(layer.times).toEqual(['2026-10-29T00:00:00Z', '2026-11-03T00:00:00Z', '2026-11-09T00:00:00Z']);
    expect(layer.defaultTime).toBe('2026-11-03T00:00:00Z');
  });

  it('rejects malformed and implausible dates without removing seasonal forecasts', () => {
    const warning = vi.spyOn(console, 'warn').mockImplementation(() => {});
    try {
      const layer = trimLayerTimes({
        id: 'gmao:Wind_speed',
        times: ['invalid', '2026-11-04T00:00:00Z', '2027-05-01T00:00:00Z', '7026-12-09T17:00:00Z'],
        defaultTime: '7026-12-09T17:00:00Z',
      }, now);
      expect(layer.times).toEqual(['2026-11-04T00:00:00Z', '2027-05-01T00:00:00Z']);
      expect(layer.defaultTime).toBe('2026-11-04T00:00:00Z');
      expect(warning).toHaveBeenCalledTimes(2);
    } finally {
      warning.mockRestore();
    }
  });

  it('does not turn a time-enabled layer with no retained dates into a static layer', () => {
    expect(trimLayerTimes({ times: ['2020-01-01T00:00:00Z'] }, now).timeUnavailable).toBe(true);
    expect(trimLayerTimes({ times: [] }, now).timeUnavailable).toBe(false);
  });
});
