import { describe, expect, it } from 'vitest';
import { parseCapabilities } from '../src/capabilities.js';
describe('parseCapabilities',()=>{
it('extracts supported metadata',()=>{const catalog=parseCapabilities({WMS_Capabilities:{Service:{Title:'Test'},Capability:{Layer:{Layer:[{Name:'urma:Temperature',Title:'Temperature',CRS:['CRS:84'],Dimension:{name:'time','#text':'2026-10-20T00:00:00Z'},EX_GeographicBoundingBox:{westBoundLongitude:'-125',southBoundLatitude:'24',eastBoundLongitude:'-66',northBoundLatitude:'50'},Style:{Name:'wfas:TempK',LegendURL:{OnlineResource:{href:'https://example.test/legend.png'}}}}]}}}});expect(catalog.layers[0].id).toBe('urma:Temperature');expect(catalog.models.find((x)=>x.id==='urma').available).toBe(true);});
it('discovers curated nested fire-danger layers with inherited coverage',()=>{const catalog=parseCapabilities({WMS_Capabilities:{Capability:{Layer:{EX_GeographicBoundingBox:{westBoundLongitude:'-125',southBoundLatitude:'24',eastBoundLongitude:'-66',northBoundLatitude:'50'},CRS:['EPSG:4326'],Layer:[{Title:'Fire danger',Layer:[{Name:'wfas:BI_Percentile_7Band',Title:'BI Percentile 7-Band',Style:{Name:'wfas:bi'}},{Name:'wfas:Unrelated_Internal_Raster',Title:'Internal'}]}]}}}});expect(catalog.layers.map((layer)=>layer.id)).toEqual(['wfas:BI_Percentile_7Band']);expect(catalog.layers[0].model).toBe('wfas-fire');expect(catalog.models.find((model)=>model.id==='wfas-fire').available).toBe(true);});
it('prefers seven daily BI/ERC forecasts over static band rasters and Day 0 aliases',()=>{
  const times=Array.from({length:7},(_,day)=>`2026-12-${String(day+2).padStart(2,'0')}T00:00:00.000Z`);
  const catalog=parseCapabilities({WMS_Capabilities:{Capability:{Layer:{
    EX_GeographicBoundingBox:{westBoundLongitude:'-125',southBoundLatitude:'24',eastBoundLongitude:'-66',northBoundLatitude:'50'},
    Layer:[
      {Name:'wfas:ERC_Percentile_7Band',Title:'ERC Percentile 7 Band'},
      {Name:'wfas:erc0percnew',Title:'ERC Day 0'},
      {Name:'wfas:BI_Percentile_7Band',Title:'BI Percentile 7 Band'},
      ...['ERC_Percentiles','BI_Percentiles','Severe_Fire_Danger_Index','1000-hour Fuel Moisture'].map((name)=>({
        Name:`wfas:${name}`,Title:name,Dimension:{name:'time',default:times[0],'#text':times.join(',')},
      })),
    ],
  }}}});
  expect(catalog.layers).toHaveLength(4);
  for(const layer of catalog.layers){
    expect(layer.times).toEqual(times);
    expect(layer.timeGranularity).toBe('day');
    expect(layer.defaultTime).toBe(times[0]);
    expect(layer.title).toContain('7-day forecast');
  }
  expect(catalog.layers[0].id).toBe('wfas:ERC_Percentiles');
});
it('labels static fallback rasters honestly when a forecast is not advertised',()=>{
  const catalog=parseCapabilities({WMS_Capabilities:{Capability:{Layer:{
    EX_GeographicBoundingBox:{westBoundLongitude:'-125',southBoundLatitude:'24',eastBoundLongitude:'-66',northBoundLatitude:'50'},
    Layer:{Name:'wfas:ERC_Percentile_7Band',Title:'ERC Percentile 7 Band'},
  }}}});
  expect(catalog.layers[0].title).toContain('static; no time steps');
  expect(catalog.layers[0].times).toEqual([]);
});
it('rejects empty capabilities',()=>expect(()=>parseCapabilities({WMS_Capabilities:{Capability:{Layer:{}}}})).toThrow());});