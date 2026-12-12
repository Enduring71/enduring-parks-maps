# Individual ArcGIS Web Map drafts

This folder contains a reproducible inventory and ArcGIS Web Map JSON payloads for the Enduring Parks protected-area maps.

## Current inventory

- 124 protected-area records in the inventory snapshot.
- 118 draft maps filtered to one WDPAID each from the public Enduring Parks Nov FeatureServer, layer 0.
- 1 draft map for Archipiélago de Revillagigedo using its separate public FeatureServer and `SITE_ID = 902308`. The workbook WDPAID 101412 and source SITE_ID 902308 are kept distinct.
- 5 records still need a usable managed map source: Nevado de Toluca, Pico de Tancítaro, El Triunfo, Islas Marías, and Área de Protección del Águila Real de la Serranía de Juan Grande.

The three CONANP GeoJSON working copies are not yet published as a managed ArcGIS hosted layer. El Triunfo's regional KML polygon is still a candidate pending boundary verification. No polygon source is yet identified for Águila Real.

## Files

- `webmap-drafts.json` — one ArcGIS Web Map JSON payload for each of the 119 areas with a usable FeatureServer source, plus a list of the five pending areas.
- `map-readiness.csv` — concise per-area map readiness register.

The source inventory snapshot is `data/protected-area-polygons/protected-area-inventory.csv`. The current generated manifest has **119 of 119 live opening extents** and five pending source records.

## Regeneration

The GitHub Actions workflow **Build individual ArcGIS Web Map drafts** runs when the inventory or builder changes. It queries each source for its individual area extent, creates the Web Map JSON payloads, validates the 124 / 119 / 5 totals, and commits the generated manifest and readiness register to this feature branch.

Manual local regeneration:

```bash
python scripts/build-arcgis-webmap-drafts.py
```

Use `--skip-extents` only when offline; that uses a Mexico-wide fallback extent.

## Important limitations

These are **draft JSON payloads only**. They are not ArcGIS Online item records, have not been published, and have not been individually opened or visually approved in ArcGIS Map Viewer. Creating the actual editable Web Map items still requires an authenticated ArcGIS Online session.

The upstream FeatureServers are treated as read-only sources. The two Ría Celestún records returned by the WDPAID filter are both retained in its draft for visual review; neither is dissolved or discarded.

No changes are made to the `main` branch or the production Enduring Parks website.
