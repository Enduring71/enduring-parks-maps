# Managed supplemental protected-area boundaries

This folder contains the curated, editable source dataset for four protected areas that are not present in the primary Enduring Parks ArcGIS FeatureServer layer.

## Dataset

- `supplemental-protected-area-boundaries.geojson` — four polygon features in WGS 84 longitude/latitude (OGC:CRS84).
- `managed-boundary-validation.json` — geometry QA and overlay-comparison metrics.
- Each feature preserves the workbook `WDPAID` separately from CONANP's `NUM_ANP`, `ID_ANP`, and `ID_DOF` identifiers, along with source dates, category, region, declared area, archive checksum, source record index, and validation metadata.

## Included areas

| WDPAID | Protected area | Current CONANP ID_ANP | Current CONANP ID_DOF |
|---:|---|---|---|
| 3071 | Nevado de Toluca | ANP00607003 | 6.7.01.003 |
| 5397 | Pico de Tancítaro | ANP00507040 | 5.7.01.040 |
| 18062 | El Triunfo | ANP00801102 | 8.1.03.102 |
| 306809 | Islas Marías | ANP00501147 | 5.1.03.147 |

Older identifiers found in prior project shapefiles are retained in the source crosswalk as historical identifiers, not substituted for the current national listing.

## Provenance and preservation

The source is `data/source-archives/conanp/ANP_federales_CONANP_2026-06.zip`, SHA-256:

`701685bdd44e17a2dbdd927f943743a511802b79d1664512ed684df1eee59e2c`

The original ZIP and its extracted source data are retained unchanged. The managed GeoJSON is a separate derived copy. The source coordinate reference is CONANP's `GCS_MEXICO_ITRF_2008` geographic CRS; geometries are transformed to WGS 84 longitude/latitude for interoperable GeoJSON storage.

## Validation

All four polygons passed validity checks and are single-part polygons without interior rings. Each was compared with the existing project reference boundary (three prior CONANP polygon copies and the El Triunfo regional KML). Intersection-over-union was at least 0.99969, and Hausdorff separation was no more than 1.02 m. Geodesic area differs from CONANP's declared area by less than 0.13%. Detailed measurements are in `managed-boundary-validation.json`.

The dataset is supplemental; it does not replace or copy the 118-area primary FeatureServer. No hosted service, published Web Map, production website, or main-branch asset was modified. Future edits should update this managed GeoJSON and its provenance/validation record, never the archived source ZIP.
