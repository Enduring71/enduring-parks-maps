# ArcGIS polygon source validation

**Checked:** 2026-12-12  
**Purpose:** Record the public ArcGIS polygon source and its current coverage against the Enduring Parks protected-area inventory. This is a validation note, not a publication or edit to the source service.

## Primary layer

- Feature layer: `Enduring_Parks_Nov`, layer 0
- REST endpoint: https://services6.arcgis.com/pOZWrNph6FwupJMC/arcgis/rest/services/Enduring_Parks_Nov/FeatureServer/0
- Geometry type: `esriGeometryPolygon`
- Spatial reference: WKID 102100 / latest WKID 3857 (Web Mercator)
- Query access: anonymous/public query succeeded
- Geometry updates are enabled in the service metadata. **Do not edit this source layer as part of this workflow.** Treat it as a read-only upstream source; build and maintain any curated copy separately.

## Live query observations

A live attribute query for the following IDs returned four features:

| WDPAID | Returned name | Feature records | Observation |
|---:|---|---:|---|
| 20062 | Sian Ka'an | 1 | Polygon geometry returned in the geometry query |
| 61401 | Region de Calakmul | 1 | Polygon geometry returned in the geometry query |
| 71021 | Ria Celestun | 2 | Duplicate WDPAID records; geometry query returned separate polygon geometries |

The two Ría Celestún records must remain separately flagged for review. Do not dissolve, discard, or select one without comparing the geometry and source attributes.

## Inventory gaps

The following six inventory WDPAIDs were previously found absent from the primary FeatureServer and were also absent from the live targeted query on the date above:

- 3071 — Nevado de Toluca
- 5397 — Pico de Tancítaro
- 18062 — El Triunfo
- 101412 — Archipiélago de Revillagigedo
- 306809 — Islas Marías
- 107508 — Área de Protección del Águila Real de la Serranía de Juan Grande

Separate source handling already established for some of these:
- Nevado de Toluca, Pico de Tancítaro and Islas Marías: CONANP shapefile-derived GeoJSON files are maintained in `data/protected-area-polygons/conanp/geojson/`.
- Archipiélago de Revillagigedo: a separate public FeatureServer is available. Its source `SITE_ID` is 902308; this is not the same identifier as workbook WDPAID 101412. Maintain an explicit crosswalk and keep the identifiers distinct.
- El Triunfo: a candidate polygon exists in the regional KML source, but its boundary still needs confirmation before treating it as the final source.
- Águila Real de la Serranía de Juan Grande: no replacement boundary is confirmed in this note.

## Workflow decision

1. Use the primary FeatureServer for areas with a verified WDPAID match, but label these as **source match — geometry not yet individually verified** until each target boundary is reviewed.
2. Preserve duplicate feature records and record a review flag rather than making assumptions.
3. Use the separate CONANP, Revillagigedo and KML source paths for the relevant gaps, with provenance and identifier crosswalks.
4. Keep raw source files unchanged. Any normalized/curated dataset must be a separate managed layer or generated artifact.
5. Do not publish Web Maps or change the production site as part of this validation step.

## Reproducible query

Attribute-only check:

```
https://services6.arcgis.com/pOZWrNph6FwupJMC/arcgis/rest/services/Enduring_Parks_Nov/FeatureServer/0/query?where=WDPAID%20IN%20(20062%2C71021%2C61401%2C3071%2C5397%2C18062%2C101412%2C306809%2C107508)&outFields=WDPAID%2Cname&returnGeometry=false&f=pjson
```

Geometry spot-check query:

```
https://services6.arcgis.com/pOZWrNph6FwupJMC/arcgis/rest/services/Enduring_Parks_Nov/FeatureServer/0/query?where=WDPAID%20IN%20(20062%2C71021%2C61401)&outFields=*&returnGeometry=true&outSR=4326&f=geojson
```

**No edits were made to the ArcGIS service, source files, workbook, main branch, or production website.**
