# Individual ArcGIS Web Map drafts

This folder contains a reproducible inventory and ArcGIS Web Map JSON payloads for the Enduring Parks protected-area maps.

## Current inventory

- 123 in-scope protected-area records in the inventory snapshot.
- 118 draft maps filtered to one WDPAID each from the public Enduring Parks Nov FeatureServer, layer 0.
- 1 draft map for Archipiélago de Revillagigedo using its separate public FeatureServer and `SITE_ID = 902308`. The workbook WDPAID 101412 and source SITE_ID 902308 are kept distinct.
- 4 records have validated managed supplemental polygons but still need integration into a hosted map layer: Nevado de Toluca, Pico de Tancítaro, El Triunfo, and Islas Marías.

The four boundaries are now maintained in `data/protected-area-polygons/managed/supplemental-protected-area-boundaries.geojson`, with CONANP source metadata and validation metrics. They are not yet published as an ArcGIS hosted layer.

## Files

- `webmap-drafts.json` — one ArcGIS Web Map JSON payload for each of the 119 areas with a usable FeatureServer source, plus a list of the four pending hosted-layer integrations.
- `map-readiness.csv` — concise per-area map readiness register.

The source inventory snapshot is `data/protected-area-polygons/protected-area-inventory.csv`. The current generated manifest has **119 of 119 live opening extents** and four pending hosted-layer integrations.

## Regeneration

The GitHub Actions workflow **Build individual ArcGIS Web Map drafts** runs when the inventory or builder changes. It queries each source for its individual area extent, creates the Web Map JSON payloads, validates the 123 / 119 / 4 totals, and commits the generated manifest and readiness register to this feature branch.

Manual local regeneration:

```bash
python scripts/build-arcgis-webmap-drafts.py
```

Use `--skip-extents` only when offline; that uses a Mexico-wide fallback extent.

## Important limitations

These are **draft JSON payloads only**. They are not ArcGIS Online item records, have not been published, and have not been individually opened or visually approved in ArcGIS Map Viewer. Creating the actual editable Web Map items still requires an authenticated ArcGIS Online session.

The upstream FeatureServers are treated as read-only sources. The two Ría Celestún records returned by the WDPAID filter are both retained in its draft for visual review; neither is dissolved or discarded.

No changes are made to the `main` branch or the production Enduring Parks website.


## Supplemental drafts for four additional areas

A legacy file, [`supplemental-webmap-drafts.json`](./supplemental-webmap-drafts.json), retains three historical draft payloads for Nevado de Toluca, Pico de Tancítaro, and Islas Marías. Those drafts point to earlier processed GeoJSON copies and should not be used as the current boundary source; use the validated managed dataset instead.

The legacy payloads are not ArcGIS Online items and have not been published. The current managed GeoJSON has four validated boundaries; hosting, editability, and ArcGIS Map Viewer integration remain future steps.

A companion [`supplemental-map-readiness.csv`](./supplemental-map-readiness.csv) tracks the four validated managed boundaries and their remaining hosted-layer integration step. No map has been saved or published as part of this boundary update.
