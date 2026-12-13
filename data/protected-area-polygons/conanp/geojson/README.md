# Legacy processed CONANP polygon GeoJSON

These GeoJSON files are derived working copies of the earlier individual-area CONANP shapefiles retained in the parent folder. The original ZIP archives and shapefile components remain unchanged.

## Files and identifier crosswalk

| Protected area | WDPAID | Earlier source | Earlier CONANP ID_ANP | Earlier CONANP ID_DOF |
|---|---:|---|---|---|
| Nevado de Toluca | 3071 | NevadoToluca2013.shp | ANP00607003 | 6.7.01.003 |
| Pico de Tancítaro | 5397 | PideTancitaro2009.shp | ANP00507039 | 5.7.01.039 |
| Islas Marías | 306809 | IMarias2000.shp | ANP00501142 | 5.1.03.142 |

The identifiers in the older source files are retained as historical provenance. The current national CONANP listing and June 2026 federal shapefile use:
- Pico de Tancítaro: ID_ANP `ANP00507040`, ID_DOF `5.7.01.040`.
- Islas Marías: ID_ANP `ANP00501147`, ID_DOF `5.1.03.147`.
- Nevado de Toluca: ID_ANP `ANP00607003`, ID_DOF `6.7.01.003`.

## Status

These files are retained for comparison and historical source traceability. They are not the current managed boundary dataset. The validated, current four-area dataset is `data/protected-area-polygons/managed/supplemental-protected-area-boundaries.geojson`, derived from the archived June 2026 national CONANP shapefile.

The managed dataset stores WGS 84 longitude/latitude geometries and keeps workbook WDPAID, CONANP NUM_ANP, ID_ANP, and ID_DOF as separate fields. See the managed folder README and validation report for provenance and comparison measurements.
