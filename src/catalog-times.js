const DAY_MS = 24 * 60 * 60 * 1000;

export function recentTimeCutoff(now = new Date(), pastDays = 5) {
  const cutoff = new Date(now);
  cutoff.setUTCHours(0, 0, 0, 0);
  cutoff.setUTCDate(cutoff.getUTCDate() - pastDays);
  return cutoff;
}

export function trimLayerTimes(layer, now = new Date(), pastDays = 5) {
  const cutoff = recentTimeCutoff(now, pastDays);
  const forecastLimit = new Date(now.valueOf() + 366 * DAY_MS);
  const times = layer.times.filter((time) => {
    const timestamp = new Date(time);
    if (Number.isNaN(timestamp.valueOf()) || timestamp > forecastLimit) {
      console.warn(`Ignoring invalid WFAS forecast timestamp for ${layer.id}: ${time}`);
      return false;
    }
    return timestamp >= cutoff;
  });
  const defaultTime = times.some((time) => new Date(time).valueOf() === new Date(layer.defaultTime).valueOf())
    ? layer.defaultTime
    : times[0] ?? null;
  return { ...layer, times, defaultTime, timeUnavailable: layer.times.length > 0 && times.length === 0 };
}

export function trimCatalogTimes(catalog, now = new Date(), pastDays = 5) {
  return { ...catalog, layers: catalog.layers.map((layer) => trimLayerTimes(layer, now, pastDays)) };
}
