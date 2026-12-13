from pathlib import Path
import csv, json, zipfile, re, unicodedata
import shapefile
from pyproj import CRS, Transformer
from shapely.geometry import shape, mapping
from shapely.ops import transform

ROOT = Path(".")
ZIP = ROOT / "data/source-archives/conanp/ANP_federales_CONANP_2026-06.zip"
WORK = Path("/tmp/conanp_unpacked")
WORK.mkdir(exist_ok=True)
with zipfile.ZipFile(ZIP) as z:
    z.extractall(WORK)

targets = ["nevado de toluca", "pico de tancitaro", "el triunfo", "islas marias",
           "6.7.01.003", "5.7.01.039", "5.1.03.142"]
inventory, matches, features = [], [], []
def norm(x):
    value = unicodedata.normalize("NFKD", str(x).lower())\n    value = "".join(ch for ch in value if not unicodedata.combining(ch))\n    return re.sub(r"[^a-z0-9]+", " ", value).strip()

for shp in WORK.rglob("*.shp"):
    try:
        r = shapefile.Reader(str(shp), encoding="utf-8")
        fields = [f[0] for f in r.fields[1:]]
        prj = shp.with_suffix(".prj")
        crs_text = prj.read_text(errors="replace") if prj.exists() else ""
        try:
            crs = CRS.from_wkt(crs_text) if crs_text else None
            crs_name = crs.to_string() if crs else "unknown"
        except Exception:
            crs, crs_name = None, "unparsed"
        inventory.append({
            "shapefile": str(shp.relative_to(WORK)),
            "feature_count": len(r),
            "shape_type": r.shapeTypeName,
            "fields": "|".join(fields),
            "crs": crs_name,
            "prj_present": bool(crs_text),
            "bbox_source_crs": list(r.bbox) if r.bbox else None
        })
        for i, sr in enumerate(r.iterShapeRecords()):
            attrs = dict(zip(fields, sr.record))
            text_blob = " | ".join(str(v) for v in attrs.values())
            normalized = norm(text_blob)
            hit = [t for t in targets if norm(t) in normalized]
            if hit:
                rec = {"shapefile": str(shp.relative_to(WORK)), "record_index": i,
                       "matched_terms": hit, "attributes": attrs,
                       "shape_type": sr.shape.shapeType, "bbox_source_crs": list(sr.shape.bbox) if sr.shape.bbox else None}
                matches.append(rec)
                if crs:
                    try:
                        geom = shape(sr.shape.__geo_interface__)
                        if crs.to_epsg() != 4326:
                            geom = transform(Transformer.from_crs(crs, 4326, always_xy=True).transform, geom)
                        if geom.is_valid:
                            features.append({"type":"Feature","geometry":mapping(geom),
                                "properties":{"shapefile":rec["shapefile"],"record_index":i,
                                              "matched_terms":hit,"attributes":attrs}})
                    except Exception as e:
                        rec["geojson_error"] = str(e)
    except Exception as e:
        inventory.append({"shapefile":str(shp.relative_to(WORK)),"error":str(e)})

out = Path("data/source-archives/conanp/inspection")
out.mkdir(parents=True, exist_ok=True)
with (out/"shapefile-inventory.csv").open("w", newline="", encoding="utf-8-sig") as f:
    if inventory:
        w=csv.DictWriter(f, fieldnames=sorted({k for x in inventory for k in x}))
        w.writeheader(); w.writerows(inventory)
(out/"target-records.json").write_text(json.dumps(matches,ensure_ascii=False,indent=2,default=str),encoding="utf-8")
(out/"target-polygons.geojson").write_text(json.dumps({"type":"FeatureCollection","features":features},ensure_ascii=False,default=str),encoding="utf-8")
print(f"Shapefiles: {len(inventory)}; matching records: {len(matches)}; valid transformed polygons: {len(features)}")
for m in matches:
    print(json.dumps(m,ensure_ascii=False,default=str))
