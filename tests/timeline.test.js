import { describe, expect, it } from 'vitest';
import { buildSharedTimeline, classifyTimestamp, findNearestFutureIndex, layerHasTime, normalizeTimestamp, resolveLayerTime } from '../src/timeline.js';
describe('shared timeline', () => {
  const observation={times:['2026-10-20T00:00:00Z','2026-10-20T01:00:00Z']}; const forecast={times:['2026-10-20T01:00:00.000Z','2026-10-20T03:00:00Z']};
  it('builds a sorted union',()=>expect(buildSharedTimeline([forecast,observation])).toEqual(['2026-10-20T00:00:00.000Z','2026-10-20T01:00:00.000Z','2026-10-20T03:00:00.000Z']));
  it('requires exact dimensional times',()=>{expect(layerHasTime(observation,normalizeTimestamp('2026-10-20T01:00:00Z'))).toBe(true);expect(layerHasTime(observation,normalizeTimestamp('2026-10-20T03:00:00Z'))).toBe(false);});
  it('normalizes both sides of hourly time comparisons',()=>{
    expect(layerHasTime(observation,'2026-10-20T01:00:00Z')).toBe(true);
    expect(resolveLayerTime(observation,'2026-10-20T01:00:00Z')).toBe('2026-10-20T01:00:00.000Z');
  });
  it('keeps timeless layers available',()=>expect(layerHasTime({times:[]},'x')).toBe(true));
  it('hides time-enabled layers whose catalog dates were all rejected',()=>expect(layerHasTime({times:[],timeUnavailable:true},'2026-12-04T00:00:00Z')).toBe(false));
  it('keeps daily summaries visible across hourly timestamps',()=>expect(layerHasTime({times:['2026-10-20T00:00:00Z'],timeGranularity:'day'},'2026-10-20T18:00:00Z')).toBe(true));
  it('classifies past and forecast',()=>{const now=new Date('2026-10-20T02:00:00Z');expect(classifyTimestamp('2026-10-20T01:00:00Z',now)).toBe('Past');expect(classifyTimestamp('2026-10-20T03:00:00Z',now)).toBe('Forecast');});
  it('finds nearest future',()=>expect(findNearestFutureIndex(buildSharedTimeline([observation,forecast]),new Date('2026-10-20T02:00:00Z'))).toBe(2));
  it('steps two fire forecasts together through all seven days alongside hourly weather',()=>{
    const times=Array.from({length:7},(_,day)=>`2026-12-${String(day+2).padStart(2,'0')}T00:00:00Z`);
    const erc={times,timeGranularity:'day'},bi={times:[...times],timeGranularity:'day'};
    const hourly={times:['2026-12-02T18:00:00Z','2026-12-03T03:00:00Z','2026-12-08T23:00:00Z','2026-12-09T00:00:00Z']};
    const shared=buildSharedTimeline([erc,bi,hourly]);
    expect(shared).toHaveLength(11);
    for(const time of shared.slice(0,-1)){
      const daily=`${time.slice(0,10)}T00:00:00.000Z`;
      expect(resolveLayerTime(erc,time)).toBe(daily);
      expect(resolveLayerTime(bi,time)).toBe(daily);
      expect(layerHasTime(erc,time)).toBe(true);
      expect(layerHasTime(bi,time)).toBe(true);
    }
    expect(layerHasTime(hourly,shared[0])).toBe(false);
    expect(layerHasTime(erc,shared.at(-1))).toBe(false);
    expect(layerHasTime(bi,shared.at(-1))).toBe(false);
    expect(resolveLayerTime(erc,shared.at(-1))).toBeNull();
  });
});