export function normalizeTimestamp(value) {
  const timestamp = new Date(value);
  return Number.isNaN(timestamp.valueOf()) ? value : timestamp.toISOString();
}

export function buildSharedTimeline(layers) {
  return [...new Set(layers.flatMap((layer) => layer.times.map(normalizeTimestamp)))].sort((left, right) => new Date(left) - new Date(right));
}

export function resolveLayerTime(layer, timestamp) {
  const normalized = normalizeTimestamp(timestamp);
  const match = layer.times.find((time) => layer.timeGranularity === 'day'
    ? normalizeTimestamp(time).slice(0, 10) === normalized?.slice(0, 10)
    : normalizeTimestamp(time) === normalized);
  return match == null ? null : normalizeTimestamp(match);
}

export function layerHasTime(layer, timestamp) {
  return !layer.timeUnavailable && (layer.times.length === 0 || resolveLayerTime(layer, timestamp) !== null);
}

export function classifyTimestamp(timestamp, now = new Date()) {
  return new Date(timestamp) > now ? 'Forecast' : 'Past';
}

export function findNearestFutureIndex(times, now = new Date()) {
  return times.findIndex((timestamp) => new Date(timestamp) >= now);
}