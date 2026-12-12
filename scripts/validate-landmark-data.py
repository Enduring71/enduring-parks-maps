#!/usr/bin/env python3
"""Validate generated landmark GeoJSON against the protected-area map index."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
index = json.loads((ROOT / "data/mymaps-index.json").read_text(encoding="utf-8"))
data = json.loads((ROOT / "data/landmarks.geojson").read_text(encoding="utf-8"))
report_path = ROOT / "data/landmarks-build-report.json"
report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}

valid_ids = set(index)
for item in index.values():
    valid_ids.update(str(value) for value in item.get("regionalPolygonWdpaids", []))

errors = []
seen = set()
duplicate_count = 0
for number, feature in enumerate(data.get("features", []), start=1):
    if feature.get("type") != "Feature" or feature.get("geometry", {}).get("type") != "Point":
        errors.append(f"Feature {number}: expected a Point feature")
        continue
    props = feature.get("properties") or {}
    wdpaid = str(props.get("WDPAID", "")).strip()
    if wdpaid not in valid_ids:
        errors.append(f"Feature {number} ({props.get('name', '')}): WDPAID {wdpaid!r} is not in map index or a configured regional polygon alias")
    if not str(props.get("name", "")).strip():
        errors.append(f"Feature {number}: missing name")
    coords = feature["geometry"].get("coordinates", [])
    if len(coords) < 2:
        errors.append(f"Feature {number}: missing coordinates")
    else:
        lon, lat = coords[:2]
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (lon, lat)):
            errors.append(f"Feature {number}: non-numeric coordinates")
        elif not (-180 <= lon <= 180 and -90 <= lat <= 90):
            errors.append(f"Feature {number}: coordinates outside longitude/latitude bounds")
    key = (wdpaid, str(props.get("name", "")).casefold(),
           tuple(round(v, 4) for v in coords[:2]) if len(coords) >= 2 else ())
    if key in seen:
        duplicate_count += 1
    seen.add(key)

if errors:
    print("\n".join("ERROR: " + item for item in errors))
    raise SystemExit(f"Landmark validation failed with {len(errors)} error(s).")

print(f"Validated {len(data.get('features', []))} point features.")
print(f"Build report: {report.get('includedFeatures', 0)} included, "
      f"{len(report.get('reviewItems', []))} review item(s), "
      f"{report.get('duplicateMarkersDetected', 0)} repeated marker(s) detected; "
      "duplicates are retained pending later source cleanup.")
if report.get("reviewItems"):
    print("Review items are retained in data/landmarks-build-report.json and are not published as map markers.")
