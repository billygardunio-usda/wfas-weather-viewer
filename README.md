# WFAS Weather Viewer

A static OpenLayers viewer for observation and forecast layers from the
[WFAS GeoServer](https://wfas.firenet.gov/geoserver/web/) and
[NCEP NOMADS](https://nomads.ncep.noaa.gov/).
A separate **Hawaii Climate Explorer** is available at
<https://billygardunio-usda.github.io/wfas-weather-viewer/hawaii/>.
The original WFAS interface remains at the site root.

## Features

- Discovers URMA, RTMA, GFS, NDFD, NBM, GMAO, ICON, CFS, RAP, and curated
  WFAS fire-danger layers.
- Filters selectable layers to valid CONUS coverage.
- Displays multiple layers with visibility, opacity, ordering, and legends.
- Provides shaded wind speed, direction arrows, and isotachs in mph.
- Uses one shared timeline with Past/Forecast and Now indicators.
- Creates direct WFAS value links for every visible layer when the map is clicked.
- Selects between WFAS gridded products and reduced NOMADS GFS, HRRR, RAP 13 km,
  RAP North America 32 km, RRFS CONUS 3 km, and RTMA CONUS 2.5 km products,
  plus the legacy NAM CONUS Nest entry when available.
- Offers temperature, relative humidity, wind, gust, precipitation, cloud cover,
  and CAPE when advertised by each NOMADS model.
- Animates NOMADS 10 m U/V winds with browser-rendered particles.
- Offers WFAS BI, ERC, SFDI, and 1000-hour fuel-moisture percentile products
  when advertised by GeoServer.
- Derives five days of daily URMA maximum/minimum temperature and humidity,
  maximum wind speed, median wind direction, precipitation duration, and total
  precipitation from hourly WCS coverages.

## Hawaii Climate Data Portal

Open the separate **Hawaii Climate Explorer** at `/hawaii/`. It loads daily/monthly
rainfall and mean, maximum, or minimum temperature GeoTIFFs independently of
WFAS and NOMADS. Enter your own HCDP API token,
choose a variable, daily or monthly period, date, and statewide or county extent,
then select **Add HCDP map**. The map zooms to the downloaded coverage. Use
**Active layers** for visibility, opacity, ordering, and removal; click the map
for rainfall in millimeters or temperature in degrees Celsius.

Dates refer to Hawaii Standard Time (UTC-10). The initial date is the previous
completed Hawaii day/month, not a guarantee of upstream availability. Missing
maps produce an explicit message; try an earlier date. Daily contemporary
rainfall is experimental. Colors use fixed scales (rainfall 0–250 mm,
temperature -10–35 °C) and saturate outside those limits; inspected values are
not clipped. No-data cells remain transparent. A WebGL-capable browser is required.

Each added map is a snapshot for its selected period. Its timeline date is
the day or first of the month in HST, and it is hidden at other snapshots.
Add other dates to compare snapshots through the Hawaii-only timeline.
Daily/monthly map values are not instantaneous observations.

The browser sends the token only in the `Authorization: Bearer …` header to
`https://api.hcdp.ikewai.org/raster`. The token field is memory-only: it is not
stored in local/session storage, embedded in a URL, or included in the build.
**Clear token** clears the field and cancels any in-progress request; already
downloaded maps remain until removed or the page is reloaded. Do not commit
tokens, add them to `VITE_*` environment variables, or share them in issues.
Visitors to GitHub Pages supply their own tokens; there is no shared service key.

This integration follows the
[HCDP API specification](https://github.com/HCDP/hcdp_api_docs/blob/master/hcdp_api.yaml)
and uses its contemporary rainfall (`production=new`) and temperature
(`aggregation=mean|max|min`) filters. It relies on HCDP allowing cross-origin
requests with the Authorization header. Network, access, missing-data, and
rate-limit errors appear in the Hawaii interface. It does not load or depend on
the WFAS catalogs and makes no WFAS or NOMADS requests.
No token or backend deployment is needed to build the interface; authenticated
live access requires your valid HCDP token.

## Local Development

```powershell
npm install
npm run dev
```

Visit `http://localhost:5173/hawaii/` for the Hawaii interface, or `/` for WFAS.
Vite builds both HTML entry points; the Pages workflow deploys both together.

The committed NOMADS catalog is populated by the Pages workflow. To refresh it
locally, install the Python `eccodes` package and run:

```powershell
python -m pip install -r requirements-nomads.txt
npm run sync-nomads
```

Daily URMA summaries additionally require the refreshed WFAS catalog:

```powershell
npm run sync-catalog
npm run sync-urma-daily
```

Validate with:

```powershell
npm test
npm run build
npm run preview
```

## GitHub Pages

1. Open **Settings > Pages** and choose **GitHub Actions** as the source.
2. Push to `main` or run **Actions > Deploy GitHub Pages**.

The Pages workflow tests and builds the site on pushes to `main`. It also runs daily
to refresh GeoServer model availability, retained timestamps, and constrained
NOMADS datasets.

## Map Values

Clicking the map places a marker and creates an **Open WFAS value** link for each
visible layer. Each link opens GeoServer's public `GetFeatureInfo` result in a
separate tab, avoiding cross-origin response access without a proxy or cloud account.
WFAS displays sampled values in their native source units.

The **WFAS Fire Danger** model groups the confirmed public BI percentile, ERC
percentile, Severe Fire Danger Index, and 1000-hour fuel-moisture products. These
are percentile or classified products where indicated by WFAS; they should not be
interpreted as raw BI or ERC values unless the layer title explicitly says so.
Time-enabled fire-danger products open on the advertised default, which WFAS
currently publishes as Day 0 (today), followed by Days 1–6.
When available, the time-enabled **ERC Percentiles** and **BI Percentiles**
forecasts replace the static `7Band` and ERC Day 0 aliases in the variable menu.
“7 Band” describes a multiband raster, not an advertised WMS time dimension;
if only a static fallback is available, the menu explicitly labels it as static.

Add multiple variables to **Active layers** to step or play them together.
The shared timeline contains the union of their published timestamps. Daily
fire-danger products and daily URMA summaries remain available throughout their
valid UTC date; hourly products are visible only at their exact advertised times.
Each layer card and map-value result shows the product timestamp actually used.
The WMS request for a daily product uses its advertised timestamp, not an
unsupported hourly timestamp. Layers outside their time coverage are marked
**No data at this time**, not carried forward as if they were current. Open map
values refresh when the timeline changes, including after a static grid loads.

This deployment assumes the WFAS WMS and `GetFeatureInfo` endpoints remain publicly
accessible without credentials. GitHub Pages contains no backend, secrets, or access
control; if WFAS later restricts these endpoints, value lookup will require an
approved server-side service.

## NOMADS processing

The deployment workflow requests recent GFS, HRRR, RAP 13 km, RAP North America
32 km, RRFS CONUS 3 km, and RTMA CONUS 2.5 km cycles.
RRFS uses six-hour cycles; RAP and RTMA use hourly cycles. RTMA is labeled as an
observation and publishes the latest available analysis snapshot, not forecast
hours. URMA remains available through the WFAS source and daily summaries.
NAM CONUS Nest remains configured for compatibility but is
not advertised by the current NOMADS listing and may remain unavailable.
Alaska, Hawaii, Guam, and Puerto Rico regional grids are not included because
this viewer uses CONUS coverage. Downloads select surface
fire-weather attributes: 2 m temperature and relative humidity, 10 m U/V wind,
surface gust, accumulated precipitation, total cloud cover, and surface CAPE.
Only fields returned by a model are shown, and each variable advertises only the
forecast hours with nonempty data for that variable (for example, precipitation
may start after forecast hour zero). The build reduces these fields to a
one-degree browser grid and publishes static JSON assets. This keeps GitHub Pages
independent of runtime NOMADS CORS behavior and avoids shipping full GRIB2 files to
browsers.

Products with a working NOMADS GRIB filter are subset to CONUS by the server.
RRFS has no advertised GRIB filter, and the RTMA filter currently fails for the
published file names. The workflow uses their NOMADS `.idx` inventories and
HTTP byte ranges to fetch only selected surface fields from the
published GRIB files. These fields cover the source domain and are cropped to
CONUS during reduction. Servers that ignore byte ranges are rejected rather than
downloading a full forecast file.

The workflow caches the last successful dataset for each NOMADS model. If one
model's refresh is temporarily unavailable, its cached layers and assets are
retained even when other models refresh successfully. The model's time status
shows **Cached data**, and the original source timestamps remain visible through
the shared timeline. Configured models without either fresh or complete cached
data remain listed as disabled **not available** options; adding support does not
guarantee upstream availability. Rapid-refresh products retain all valid
forecast hours published at build time rather than failing the whole model when a
later forecast file is not yet available.

Animated particles show wind flow while the shaded layer shows speed. Particle
animation is an interpretive display; source values remain available through map
inspection. Forecasts are sampled at three-hour intervals with shorter ranges for
rapid-refresh regional models so scheduled builds and Pages storage remain bounded.

## Live layer audit

The **Deploy GitHub Pages** manual action has an optional **audit_layers** input.
It checks every published WFAS layer at its first/default/last advertised times
(all seven dates for daily fire-danger products) with real CONUS GetMap requests.
Wind-speed requests cover shaded speed, direction arrows, and isotachs using the
same styles as the viewer. Non-PNG responses and fully transparent maps are
reported as failures. It also
checks every published NOMADS and daily URMA layer/asset combination for matching
timestamps, grid dimensions, and nonempty fields. Results are retained in the
**layer-audit** Actions artifact. Upstream missing maps fail the audit explicitly;
this is an availability check, not a meteorological quality certification.

With refreshed local catalogs and grids, run the same check using:

```powershell
python scripts/audit_layers.py --output layer-audit.json
```

## Daily URMA summaries

The Pages workflow requests reduced CONUS GeoTIFF coverages from WFAS WCS for
hourly URMA temperature, relative humidity, wind speed, wind direction, and total
precipitation. It publishes only 120×53 JSON summary grids for the five most recent
completed UTC days having all 24 common hourly observations; source GeoTIFFs are
temporary and are not retained.

Temperature is converted from Kelvin to degrees Fahrenheit and precipitation from
millimeters to inches. Daily products use cell-wise maxima/minima, maximum wind
speed, circular median wind direction, hourly precipitation counts at or above
0.01 inch, and summed precipitation. These are derived products and are labeled
separately from native WFAS layers.

## Predictive Service Area indices

The NOMADS grid contract is also the starting point for PSA aggregation. A subsequent
build step can intersect grid-cell centers with an authoritative PSA boundary
GeoJSON, calculate configured statistics by valid time, and publish a small
`psa-indices.json` dataset plus a choropleth layer.

Index definitions should remain configuration-driven and versioned with provenance:
input source/model/level, formula, units, temporal window, missing-data threshold,
aggregation statistic, classification breaks, and effective date. Candidate first
products are maximum wind, minimum relative humidity, precipitation accumulation,
and a reviewed composite fire-weather index. Operational labels should not be added
until the authoritative PSA boundaries and index formulas are approved.

## Data Behavior

The app does not retain source WFAS weather rasters. It reads WMS capabilities during
each build and requests visible tiles directly from WFAS. NOMADS and derived URMA
grids are retained only as reduced static JSON. Layers must intersect CONUS
(`-125, 24, -66, 50`). Models and dates appear or disappear as upstream services
change. WFAS catalog history is limited to five prior UTC calendar days. Advertised
future times remain available up to 366 days ahead, accommodating seasonal
products while rejecting obvious upstream date errors such as year 7026.
Invalid dates are logged during catalog refresh. Layers with no retained valid
dates are marked unavailable rather than treated as timeless maps.