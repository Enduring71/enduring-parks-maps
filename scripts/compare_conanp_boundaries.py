from pathlib import Path
import json
import xml.etree.ElementTree as ET

from pyproj import Geod, Transformer
from shapely.geometry import Polygon, shape
from shapely.ops import transform

ROOT = Path(".")
INSPECTION = ROOT / "data/source-archives/conanp/inspection"
TARGETS = json.loads((INSPECTION / "target-polygons.geojson").read_text(encoding="utf-8"))
TARGET_BY_NAME = {
    f["properties"]["attributes"]["NOMBRE"]: f
    for f in TARGETS["features"]
}

REFERENCES = {
    "Nevado de Toluca": ROOT / "data/protected-area-polygons/conanp/geojson/NevadoToluca2013.geojson",
    "Pico de Tancítaro": ROOT / "data/protected-area-polygons/conanp/geojson/PideTancitaro2009.geojson",
    "Islas Marías": ROOT / "data/protected-area-polygons/conanp/geojson/IMarias2000.geojson",
}
KML_PATH = ROOT / "data/regions/1BVtBnjWkGDfvKqm69qzchNyOhhKVi98.kml"
GEOD = Geod(ellps="GRS80")
TO_EQUAL_AREA = Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True).transform


def load_kml_polygon(path, wanted_name):
    root = ET.parse(path).getroot()
    for placemark in root.findall(".//{*}Placemark"):
        name = placemark.findtext("./{*}name", default="").strip()
        if name != wanted_name:
            continue
        coords_node = placemark.find(".//{*}coordinates")
        if coords_node is None or not coords_node.text:
            raise ValueError(f"No coordinates for KML placemark {wanted_name}")
        coords = []
        for token in coords_node.text.split():
            parts = token.split(",")
            coords.append((float(parts[0]), float(parts[1])))
        return Polygon(coords)
    raise ValueError(f"KML placemark not found: {wanted_name}")


def load_reference(name):
    if name == "El Triunfo":
        return load_kml_polygon(
            KML_PATH,
            "El Triunfo Biosphere Reserve and Terrestrial and Inland Waters Protected Area",
        ), str(KML_PATH)
    path = REFERENCES[name]
    collection = json.loads(path.read_text(encoding="utf-8"))
    return shape(collection["features"][0]["geometry"]), str(path)


def vertex_count(geom):
    if geom.geom_type == "Polygon":
        return len(geom.exterior.coords) + sum(len(r.coords) for r in geom.interiors)
    if geom.geom_type == "MultiPolygon":
        return sum(vertex_count(g) for g in geom.geoms)
    return 0


results = []
for name, feature in TARGET_BY_NAME.items():
    current = shape(feature["geometry"])
    reference, reference_path = load_reference(name)
    if not current.is_valid:
        raise ValueError(f"Current CONANP geometry invalid: {name}")
    if not reference.is_valid:
        raise ValueError(f"Reference geometry invalid: {name}")

    current_m = transform(TO_EQUAL_AREA, current)
    reference_m = transform(TO_EQUAL_AREA, reference)
    intersection = current_m.intersection(reference_m).area
    union = current_m.union(reference_m).area
    symdiff = current_m.symmetric_difference(reference_m).area
    attrs = feature["properties"]["attributes"]
    geodesic_area_m2, _ = GEOD.geometry_area_perimeter(current)

    results.append({
        "name": name,
        "current_conanp_id_anp": attrs["ID_ANP"],
        "current_conanp_id_dof": attrs["ID_DOF"],
        "declared_area_ha": float(attrs["SUPERFICIE"]),
        "geodesic_area_ha_grs80": abs(geodesic_area_m2) / 10000,
        "geometry_type": current.geom_type,
        "valid": current.is_valid,
        "parts": len(current.geoms) if current.geom_type == "MultiPolygon" else 1,
        "exterior_rings": 1 if current.geom_type == "Polygon" else len(current.geoms),
        "interior_rings": sum(len(p.interiors) for p in ([current] if current.geom_type == "Polygon" else current.geoms)),
        "vertices_including_closure": vertex_count(current),
        "reference_path": reference_path,
        "reference_geometry_type": reference.geom_type,
        "reference_valid": reference.is_valid,
        "reference_vertices_including_closure": vertex_count(reference),
        "reference_area_ha_equal_area": reference_m.area / 10000,
        "current_area_ha_equal_area": current_m.area / 10000,
        "intersection_over_union": intersection / union if union else None,
        "symmetric_difference_ha": symdiff / 10000,
        "symmetric_difference_pct_of_union": 100 * symdiff / union if union else None,
        "hausdorff_distance_m": current_m.hausdorff_distance(reference_m),
        "area_difference_from_declared_pct": 100 * (abs(geodesic_area_m2) / 10000 - float(attrs["SUPERFICIE"])) / float(attrs["SUPERFICIE"]),
    })

output = {
    "method": {
        "overlay_crs": "EPSG:6933 WGS 84 / NSIDC EASE-Grid 2.0 Global (equal-area)",
        "area_method": "Shapely polygon overlay in EPSG:6933; geodesic source area on GRS80 ellipsoid",
        "metrics": ["intersection_over_union", "symmetric_difference_ha", "symmetric_difference_pct_of_union", "hausdorff_distance_m"],
        "note": "No geometry repair or simplification is performed. Any invalid geometry stops the script."
    },
    "results": results,
}
(INSPECTION / "boundary-overlay-metrics.json").write_text(
    json.dumps(output, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
for row in results:
    print(json.dumps(row, ensure_ascii=False))

# Build a separate, curated supplemental dataset only after all geometry and
# reference checks above have succeeded. The source archive remains untouched.
WDPAIDS = {
    "Nevado de Toluca": 3071,
    "Pico de Tancítaro": 5397,
    "El Triunfo": 18062,
    "Islas Marías": 306809,
}
METRICS_BY_NAME = {row["name"]: row for row in results}
EXPECTED_NAMES = set(WDPAIDS)
if set(TARGET_BY_NAME) != EXPECTED_NAMES or set(METRICS_BY_NAME) != EXPECTED_NAMES:
    raise ValueError("Managed dataset requires exactly the four approved target areas.")

managed_features = []
for name in sorted(EXPECTED_NAMES, key=lambda n: WDPAIDS[n]):
    feature = TARGET_BY_NAME[name]
    attrs = feature["properties"]["attributes"]
    metrics = METRICS_BY_NAME[name]
    if not metrics["valid"] or not metrics["reference_valid"]:
        raise ValueError(f"Geometry validation failed for {name}")
    if metrics["intersection_over_union"] < 0.999:
        raise ValueError(f"Boundary overlap below acceptance threshold for {name}")
    if metrics["hausdorff_distance_m"] > 2:
        raise ValueError(f"Boundary separation exceeds 2 m for {name}")
    if abs(metrics["area_difference_from_declared_pct"]) > 0.2:
        raise ValueError(f"Geodesic area differs from CONANP stated area by >0.2% for {name}")

    properties = {
        "WDPAID": WDPAIDS[name],
        "name": name,
        "category": attrs["CAT_MANEJO"],
        "state": attrs["ESTADOS"],
        "conanp_region": attrs["REGION"],
        "conanp_num_anp": attrs["NUM_ANP"],
        "conanp_id_anp": attrs["ID_ANP"],
        "conanp_id_dof": attrs["ID_DOF"],
        "decree_date_first": attrs["PRIM_DEC"],
        "latest_dof_date": attrs["ULT_DOF"],
        "management_plan_date": attrs["PM"],
        "area_ha_total_conanp": attrs["SUPERFICIE"],
        "area_ha_terrestrial_conanp": attrs["S_TERRES"],
        "area_ha_marine_conanp": attrs["S_MARINA"],
        "area_ha_geodesic_grs80": metrics["geodesic_area_ha_grs80"],
        "source_authority": "Comisión Nacional de Áreas Naturales Protegidas (CONANP)",
        "source_dataset": "232-ANP_ITRF08_19162026.shp",
        "source_archive": "data/source-archives/conanp/ANP_federales_CONANP_2026-06.zip",
        "source_archive_sha256": "701685bdd44e17a2dbdd927f943743a511802b79d1664512ed684df1eee59e2c",
        "source_record_index_zero_based": feature["properties"]["record_index"],
        "source_crs": "GCS_MEXICO_ITRF_2008 (source .prj; geographic ITRF 2008)",
        "stored_crs": "OGC:CRS84 / WGS 84 longitude-latitude (GeoJSON)",
        "geometry_validation": "Valid Polygon; one part; no interior rings; transformed to WGS 84",
        "reference_source": metrics["reference_path"],
        "reference_intersection_over_union": metrics["intersection_over_union"],
        "reference_symmetric_difference_ha": metrics["symmetric_difference_ha"],
        "reference_symmetric_difference_pct_of_union": metrics["symmetric_difference_pct_of_union"],
        "reference_hausdorff_distance_m": metrics["hausdorff_distance_m"],
        "area_difference_from_conanp_declared_pct": metrics["area_difference_from_declared_pct"],
        "validation_report": "managed-boundary-validation.json",
    }
    managed_features.append({
        "type": "Feature",
        "id": WDPAIDS[name],
        "geometry": feature["geometry"],
        "properties": properties,
    })

managed = {
    "type": "FeatureCollection",
    "name": "Enduring Parks managed supplemental protected-area boundaries",
    "description": "Four validated federal protected-area polygons supplementing the separate primary ArcGIS FeatureServer. This is a curated copy; source archive and upstream services are not modified.",
    "source": "CONANP national federal protected-area shapefile archive, June 2026",
    "source_archive_sha256": "701685bdd44e17a2dbdd927f943743a511802b79d1664512ed684df1eee59e2c",
    "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
    "features": managed_features,
}
MANAGED = ROOT / "data/protected-area-polygons/managed"
MANAGED.mkdir(parents=True, exist_ok=True)
(MANAGED / "supplemental-protected-area-boundaries.geojson").write_text(
    json.dumps(managed, ensure_ascii=False, separators=(",", ":")) + "\n",
    encoding="utf-8",
)
(MANAGED / "managed-boundary-validation.json").write_text(
    json.dumps(output, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
print(f"Managed supplemental dataset written: {len(managed_features)} features")
