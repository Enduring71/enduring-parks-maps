# Processed CONANP polygon GeoJSON

These GeoJSON files are derived working copies of the original CONANP shapefiles retained in the parent folder. Original ZIP archives and extracted shapefile components are not modified.

## Features

| Protected area | WDPAID | CONANP ID_ANP | Source | Original CRS |
|---|---:|---|---|---|
| Nevado de Toluca | 3071 | 6.7.01.003 | NevadoToluca2013.shp | ITRF2008 / UTM 14N |
| Pico de Tancítaro | 5397 | 5.7.01.039 | PideTancitaro2009.shp | ITRF2008 / UTM 13N |
| Islas Marías | 306809 | 5.1.03.142 | IMarias2000.shp | ITRF2008 / UTM 13N |

## Processing

- Source polygon coordinates transformed from the listed ITRF2008 UTM zones to WGS84 longitude/latitude.
- Geometry is stored as GeoJSON Polygon features.
- Original WDPAID and CONANP identifiers are retained separately; they are not interchangeable.
- Original source data remain unchanged in the parent folder.

These are processed inspection copies, not yet the final managed production boundary dataset. Boundary comparison and approval remain outstanding.
