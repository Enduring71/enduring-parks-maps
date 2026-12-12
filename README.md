# Enduring Parks Maps

A lightweight Leaflet web map for viewing protected-area boundaries from the Enduring Parks ArcGIS FeatureServer and ecotourism landmarks imported from Google My Maps.

## Current functionality

- Enter a numeric WDPAID to request and display its protected-area polygon.
- Share a map using a URL such as \`?wdpaid=123456\`.
- Display only landmark points assigned to the selected protected area.
- Keep protected-area boundaries sourced from the hosted ArcGIS FeatureServer.

## Data sources and processing

### Protected-area boundaries

ArcGIS FeatureServer layer:

\`https://services6.arcgis.com/pOZWrNph6FwupJMC/arcgis/rest/services/Enduring_Parks_Nov/FeatureServer/0\`

The application currently tries the WDPAID field names \`WDPAID\`, \`wdpaid_1\`, and \`wdpaid_12\`. The correct field-to-workbook match and live polygon retrieval still require validation.

### Ecotourism landmarks

- The four regional KML exports are the source for protected areas represented in those regional maps.
- Individual KML exports are imported only for protected areas without regional coverage.
- Original regional KML exports are preserved unchanged under `data/regions/`; WDPAID-reconciled working copies are written under `data/processed/regions/`.
- \`scripts/build-landmark-data.py\` extracts point features and assigns regional points using the WDPAID attached to a polygon in the point's containing folder (inherited from the nearest ancestor folder when necessary).
- \`scripts/validate-landmark-data.py\` checks point geometry, coordinates, names, and WDPAID references against the map index.
- The generated \`data/landmarks.geojson\` contains point features only. The build report records points that need review and duplicate markers omitted from the public dataset.
- The browser loads this GeoJSON and filters it by the selected WDPAID; it no longer parses regional KMLs directly.

The build runs automatically when source KMLs, the map index, or the processing scripts change. It can also be run manually from GitHub Actions using **Build protected-area landmark data**.

## Publishing

In the repository's GitHub settings, enable GitHub Pages using the \`main\` branch and \`/(root)\` as the publishing source. The site should then be available at:

\`https://enduring71.github.io/enduring-parks-maps/\`

## Current validation status

- The public ArcGIS query endpoint has returned a feature count of 133 in a browser test.
- The exact WDPAID field, representative polygon retrieval, geometry, and browser CORS access still need confirmation.
- The regional landmark pipeline is designed to report ambiguous point assignments instead of silently assigning them to an incorrect protected area.

## Deferred work

The separate business-entry interface and database are intentionally out of scope for this implementation. The immediate priority is reliable ArcGIS boundary retrieval and protected-area-specific landmark display. The business-management interface can be revisited once these map functions are validated.
