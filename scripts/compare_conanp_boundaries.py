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
