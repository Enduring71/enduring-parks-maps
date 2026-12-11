# Enduring Parks Maps

A lightweight Leaflet web map for viewing protected-area boundaries from the Enduring Parks ArcGIS FeatureServer.

## Current functionality
- Enter a numeric WDPAID to request and display its polygon.
- Share a map using a URL such as `?wdpaid=123456`.
- Uses the public hosted FeatureServer as its boundary source; it does not copy the research workbook into this public repository.

## Data source
ArcGIS FeatureServer layer:
`https://services6.arcgis.com/pOZWrNph6FwupJMC/arcgis/rest/services/Enduring_Parks_Nov/FeatureServer/0`

The application tries the WDPAID field names `WDPAID`, `wdpaid_1`, and `wdpaid_12` in that order. The correct field-to-workbook match still needs to be validated against returned features.

## Technology
- Leaflet
- OpenStreetMap tiles (with attribution)
- ArcGIS REST query endpoint returning GeoJSON

## Publishing
In the repository's GitHub settings, enable GitHub Pages using the `main` branch and `/(root)` as the publishing source. The site should then be available at:
`https://enduring71.github.io/enduring-parks-maps/`

## Next development steps
1. Validate the WDPAID query against actual polygon features.
2. Add a public-facing protected-area directory once the fields approved for publication are confirmed.
3. Add the ecotourism business point layer separately, without exposing unpublished workbook data.