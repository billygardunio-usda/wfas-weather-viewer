import { afterEach, describe, expect, it, vi } from 'vitest';
import { assetForTime, formatNomadsValue, renderGridImage, sampleGrid } from '../src/nomads-grid.js';
import { particleDelta } from '../src/wind-particles.js';

const grid = {
  bounds: [-1, 0, 1, 2],
  width: 3,
  height: 3,
  resolution: 1,
  fields: {
    u: { values: [1, 1, 1, 1, 1, 1, 1, 1, 1] },
    v: { values: [0, 0, 0, 0, 0, 0, 0, 0, 0] },
    temperature: { values: [273.15, 274.15, 275.15, 276.15, 277.15, 278.15, 279.15, 280.15, 281.15] },
    precipitation: { values: [25.4, 25.4, 25.4, 25.4, 25.4, 25.4, 25.4, 25.4, 25.4] },
  },
};

describe('NOMADS grids', () => {
  afterEach(() => vi.unstubAllGlobals());
  it('bilinearly samples a regular north-to-south grid', () => {
    expect(sampleGrid(grid, -0.5, 1.5, 'temperature')).toBeCloseTo(275.15);
  });

  it('uses independent cell spacing for rectangular daily grids', () => {
    const dailyGrid = { ...grid, bounds: [-1, 0, 1, 1] };
    expect(sampleGrid(dailyGrid, 0, 0.5, 'temperature')).toBe(277.15);
    expect(sampleGrid(dailyGrid, 1, 0, 'temperature')).toBe(281.15);
  });

  it('formats browser-visible units', () => {
    expect(formatNomadsValue({ visualization: 'wind-particles' }, grid, 0, 1)).toBe('2.2 mph · 270°');
    expect(formatNomadsValue({ visualization: 'precipitation' }, grid, 0, 1)).toBe('1.00 in');
  });

  it('matches normalized timeline timestamps to published assets', () => {
    const metadata = { assets: { '2026-11-03T12:00:00Z': './nomads/gfs.json' } };
    expect(assetForTime(metadata, '2026-11-03T12:00:00.000Z')).toBe('./nomads/gfs.json');
  });

  it('matches daily assets to hourly timestamps on the same UTC date', () => {
    const metadata = { assets: { '2026-11-03T00:00:00.000Z': './urma-daily/day.json' }, timeGranularity: 'day' };
    expect(assetForTime(metadata, '2026-11-03T18:00:00.000Z')).toBe('./urma-daily/day.json');
  });

  it.each([
    ['maxTemperature', 'max_temperature', 70, '70.0 °F'],
    ['minTemperature', 'min_temperature', 30, '30.0 °F'],
    ['maxHumidity', 'max_relative_humidity', 80, '80%'],
    ['minHumidity', 'min_relative_humidity', 20, '20%'],
    ['maxWindSpeed', 'max_wind_speed', 10, '10.0 mph'],
    ['medianWindDirection', 'median_wind_direction', 180, '180°'],
    ['precipitationDuration', 'precipitation_duration', 5, '5 hours'],
    ['totalPrecipitation', 'total_precipitation', 0.5, '0.50 in'],
  ])('renders and inspects daily field %s independently of its color-ramp name', (field, visualization, value, expected) => {
    const dailyGrid = { ...grid, fields: { [field]: { values: Array(9).fill(value) } } };
    const pixels = { data: new Uint8ClampedArray(36) };
    const context = { createImageData: () => pixels, putImageData: vi.fn() };
    vi.stubGlobal('document', { createElement: () => ({ getContext: () => context, toDataURL: () => 'rendered' }) });
    renderGridImage(dailyGrid, visualization, field);
    expect(context.putImageData).toHaveBeenCalledWith(pixels, 0, 0);
    expect([...pixels.data].filter((_, index) => index % 4 === 3).every((alpha) => alpha > 0)).toBe(true);
    expect(formatNomadsValue({ visualization, field }, dailyGrid, 0, 1)).toBe(expected);
  });

  it('advects particles in screen coordinates', () => {
    expect(particleDelta(10, 5, 0)).toEqual([3.2, -1.6]);
    expect(particleDelta(10, 0, 60)[0]).toBeCloseTo(6.4);
  });
});
