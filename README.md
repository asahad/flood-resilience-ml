# Geospatial Machine Learning for Flood Mapping and Hospital Accessibility

[Interactive demo](https://alhassansahad.com/assets/flood-resilience/index.html) · [Technical write-up](https://alhassansahad.com/2026/12/29/flood-resilience-ml.html) · [Research brief](results/Flood_Resilience_Research_Brief.pdf)

Goal: connect satellite-derived flood extent with river gauges and modeled road disruptions to quantify possible changes in access to hospitals in Washington.

The water segmentation model is trained on separately labeled Sen1Floods11 events; whole events are held out for validation and testing. It detects surface water, not just flooding. Event flood gain requires comparison with valid pre-event observations. The Washington December 2025 case uses real Sentinel-1 observations and NASA OPERA water-gain maps as an independent algorithmic comparison, not surveyed ground truth. Road disruptions are scenarios, not confirmed closures. Gauge levels are provisional and not an emergency alert system.

## Data sources
- [Sen1Floods11](https://github.com/cloudtostreet/Sen1Floods11), Bonafilia et al. (2020), official hand-labeled v1.1 dataset.
- [NASA OPERA December 2025 water maps](https://gis.earthdata.nasa.gov/portal/home/item.html?id=fc6acb96ce7d4d8a918cb7188f0be970).
- [USGS Water Data APIs](https://api.waterdata.usgs.gov/docs/ogcapi/).
- [Sentinel-1 RTC on Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/dataset/sentinel-1-rtc).

## Reproduction
Run `python src/download_benchmark.py` then `python src/train.py`. Results with source dates and limitations will be documented before publication.

## Results (completed December 28, 2026)

The benchmark uses all 446 hand-labelled chips, partitioned by event (332 train, 30 Spain validation, 69 USA and 15 Bolivia test). Random forest: 48 trees, depth 15, balanced subsampling; 391,200 uniformly sampled training pixels, 11 VV/VH and local texture features. Validation fixed the RF threshold at 0.85 and VH threshold at -24.5 dB. All valid test pixels were evaluated.

| Held-out event | RF IoU | VH baseline IoU | RF precision | RF recall |
|---|---:|---:|---:|---:|
| USA | 0.568 | 0.447 | 0.766 | 0.687 |
| Bolivia | 0.421 | 0.454 | 0.937 | 0.433 |

Washington transfer: matched Sentinel-1C relative orbit 137 (Nov 28 and Dec 10, 2025 at 02:01 UTC; locally Nov 27 and Dec 9 at 18:01 PST), 8.59 million valid 10 m pixels. Model flagged 29.75 km² of newly detected water; it intersected 39.94% of comparable NASA-positive 30 m map pixels. The NASA layer is labeled December 10 6 PM PST minus November 28 6 PM PST and may differ in local acquisition day from our UTC pair; temporal mismatch is an additional limitation. The rendered water-gain layer contains transparent background, not verified non-water labels, so this is a positive-map overlap only, not a precision/recall validation. The water products markedly disagree; the ML output is experimental. GRD/RTC differences, terrain, temporary water, radar layover and speckle are important transfer limitations. No test-event tuning was performed. This is not an operational flood forecast.

Network study: 159,898 2020 Census residents in 2,235 populated blocks within the Nooksack study rectangle, 382,209 road segments in buffered routing extent, seven acute hospital destinations. Current OSM roads (December 2026) are used for the historical scenario. Network edges intersecting positive gain pixels are treated as unavailable, except mapped bridges in default scenario; baseline and alternatives keep same origin snaps, same hospitals. Flood map coverage outside the study extent is unknown and is not modeled as closed. Exposed roads are not confirmed closed roads. Car travel times are based on documented/imputed speeds; neither turns, traffic, ferry, cross-border, hospital occupancy, nor emergency status are modeled. 2,231 baseline residents have unresolved routes and are excluded from newly unreachable totals.

| Road closure sensitivity | Newly unreachable residents | Additional ≥5 min (still connected) |
|---|---:|---:|
| NASA water gain, bridge retained | 64 | 307 |
| NASA water gain, bridges also closed | 64 | 340 |
| ML water gain, bridge retained | 562 | 307 |
| ML water gain, bridges also closed | 562 | 1,666 |

Individual OSM way restorations are tested for the 12 longest exposed candidates. Results are conditional, not infrastructure investment recommendations. OSM-derived data is subject to ODbL; attribution [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Census population counts are 2020 and are geographically assigned to block internal points, not actual building-level location. WA DOH hospital classification and points are dated data: validate actual receiving facilities before operational use.

## Run the local demo

From the project folder, `python3 -m http.server 8765 --directory app`, then go to `http://localhost:8765` in your browser. Choose NASA/experimental ML flood extent and bridge closure assumptions independently. The historical source snapshots, map layers and routing outcomes are already packaged. A live gauge refresh attempts to fetch the USGS API, with explicit cached fallback. OSM map tiles are optional; an offline road-network backdrop is included. No API keys are embedded.

For a full rerun, create a Python 3.12 environment with `pip install -r requirements.txt`, install GDAL Python bindings (e.g. system GDAL Python), then execute `bash run.sh` (set `GDAL_PYTHON` if GDAL is separate). The public road snapshot and current gauge endpoint change over time. The recorded checksums describe the acquired inputs for this build; only smaller outputs, fixed source manifests and model are bundled, not the multigigabyte benchmark/road/raw SAR imagery. Downloaded historical manifests are included without SAS credentials. The pipeline may require substantial download bandwidth and several minutes of CPU time. The road topology masks explicitly exclude ferries. Run `python -m unittest discover -s tests -v` for core checks; browser smoke test requires Playwright and Chromium with installation-specific executable configuration.

## For review by a state agency

Start with a historical pilot, then compare modeled roads with actual closures and surveyed high-water marks, identify missing coverage, validate travel time on the current emergency transport network, and confirm hospital ED capabilities. Evaluate across additional flood dates and watersheds. Do not rely on this for evacuation or individual emergency routing; it is a transparent scenario planning prototype.

## Monitoring upgrade (December 29, 2026 UTC)

- **New satellite observations:** `python src/refresh_satellite.py` queries the Sentinel-1 RTC catalog, selects full-coverage consecutive scenes from the same sensor and relative orbit, and skips work if the latest successfully processed acquisition is unchanged. It preserves the 2025 case. The tested first refresh used December 12 and 24, 2026 at 02:01 UTC (December 11 and 23 at 6:01 p.m. PST), with 100% valid comparable pixels and 0.2248 km² of experimental newly detected surface water. Changes may reflect tides, ordinary water variation, sensor artifacts or flooding; no confirmed flood closure inference is made. Running the updater again returned `UNCHANGED` without reprocessing.
- **Official NOAA forecasts:** `python src/refresh_hydrology.py` saves recent USGS water-level measurements and NWPS observed/forecast stage, time of issuance, and official thresholds at Ferndale and North Cedarville, plus explicitly observed-only Everson. In the browser, USGS refreshes every five minutes, NOAA every fifteen minutes, and a new processed satellite manifest every five minutes while the page is visible. Errors retain dated snapshots; measurements and forecasts can be provisional or stale. The official experimental NOAA inundation domain query returned no intersection with our study rectangle; the app deliberately does **not** translate river stage into a forecast inundation polygon or infer future road closures. Official stage forecasts are displayed as station-specific charts and compared to their own thresholds. A covered-area FIM response can be drawn but would still need a separately validated road scenario.
- **Scheduled processing:** `.github/workflows/refresh-and-deploy.yml` defines a six-hourly catalog check, official snapshot refresh, tests, commit of changed products and Pages artifact deployment. The scheduled workflow is configured in this public repository and commits fresh monitoring results. The public portfolio demo reads the latest satellite manifest and raster from this repository (with a local snapshot fallback). See the Actions tab for execution status. On the local preview run the two commands above manually; browser-side polling is active while the page is visible. No continuous live satellite stream or warning service is claimed.
- **Closure comparison:** `python src/validate_closures.py` extracts named intersections and approximate road corridors from the same OSM snapshot, matches these to dated county statements and local news reporting of county road conditions, and measures distance to the exposed road segments for both historical maps. This convenience sample combines actual closure reports with advisory and photo locations; explicitly distinguish them. The observations are later than the Sentinel-1 ML scene and may not coincide with the NASA label. Do not calculate accuracy, precision, or recall from positive-only asynchronous data. Download or inspect the actual county record via the linked source. A full timestamped official closure inventory, field survey, and open-road controls are still needed before state-agency operational use.

### Historical spot-check findings

14 cited locations/corridors were selected, eight located inside the study area. At 250 m, only one of these eight was near a NASA-exposed road and none near an ML-exposed road. These are descriptive proximity findings, not precision/recall. Independent USGS high-frequency observations reveal a substantial timing mismatch: Ferndale was **14.91 ft** at the ML acquisition (Dec 9 at 6 p.m. PST), below its official 18 ft minor flood stage; the observed crest in the Dec 8–14 UTC window was **22.42 ft**, approximately 52 hours later. Therefore the early imagery cannot represent the later closure footprint. NOAA current thresholds and forecasts cannot substitute for a validated flood-inundation map; do not attribute all mismatches to model error or all to timing. NOAA forecast inundation domain did not cover this study area at the time of checking. This is a pilot demonstrating the limitations and need for synchronized field observations.
