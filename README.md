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

- The public ArcGIS FeatureServer layer 0 is queryable anonymously and its polygon geometry type is confirmed.
- The correct inventory join field is `WDPAID`; 118 distinct non-null WDPAIDs match the 123-area in-scope inventory.
- A live extent query succeeded for each of the 118 matching WDPAIDs. The separate Revillagigedo source also returned its extent using `SITE_ID = 902308`, with the source identifier kept distinct from workbook WDPAID 101412.
- `data/arcgis-webmaps/webmap-drafts.json` contains 119 individual ArcGIS Web Map JSON drafts with area-specific opening extents: 118 from the primary FeatureServer and 1 from the separate Revillagigedo FeatureServer.
- Four areas have validated managed supplemental polygons but still require integration into a hosted boundary layer: Nevado de Toluca, Pico de Tancítaro, El Triunfo, and Islas Marías. Their editable GeoJSON copy, provenance, and geometry-comparison report are maintained under `data/protected-area-polygons/managed/`.
- The Ría Celestún WDPAID filter returns two features; both are retained in its draft for visual review.
- The project inventory excludes WDPAID 107508 by explicit project decision; it is not included in map drafts or managed boundary data.
- Per-area geometry correctness and browser CORS access from the eventual hosting origin still require validation. The JSON drafts are not ArcGIS Online items and have not been published.
- No changes have been made to the `main` branch or production website.

## Deferred work

The separate business-entry interface and database are intentionally out of scope for this implementation. The immediate priority is reliable ArcGIS boundary retrieval and protected-area-specific landmark display. The business-management interface can be revisited once these map functions are validated.
