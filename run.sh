#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHON=${PYTHON:-python3}
GDAL_PYTHON=${GDAL_PYTHON:-python3}
mkdir -p data results/nasa results/ml
$PYTHON src/download_benchmark.py
$PYTHON src/fetch_sources.py
$PYTHON src/train.py
$PYTHON src/fetch_event.py
$PYTHON src/nasa_reference.py
$PYTHON src/infer_event.py
$GDAL_PYTHON src/population.py
$PYTHON src/road_network.py
$PYTHON src/access.py data/nasa_gain.tif
cp results/{access_metrics.json,population.geojson,exposed_roads.geojson,hospitals.geojson} results/nasa/
$PYTHON src/access.py results/ml_gain.tif
cp results/{access_metrics.json,population.geojson,exposed_roads.geojson,hospitals.geojson} results/ml/
$PYTHON src/package_app.py
$PYTHON src/basemap.py
$PYTHON -m unittest discover -s tests -v
$PYTHON src/fetch_event_timing.py
$PYTHON src/validate_closures.py
$PYTHON src/refresh_hydrology.py
$PYTHON src/refresh_satellite.py
$PYTHON -m unittest discover -s tests -v
