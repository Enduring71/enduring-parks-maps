#!/usr/bin/env python3
"""Generate individual ArcGIS Web Map JSON drafts from the current project inventory.

No ArcGIS source layer is edited. The script creates draft payloads only; it
does not publish ArcGIS Online items. Per-area extents are queried live.
"""
import argparse
import concurrent.futures
import csv
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "data/protected-area-polygons/protected-area-inventory.csv"
OUT = ROOT / "data/arcgis-webmaps"
MANIFEST = OUT / "webmap-drafts.json"
READINESS = OUT / "map-readiness.csv"
MAIN = "https://services6.arcgis.com/pOZWrNph6FwupJMC/arcgis/rest/services/Enduring_Parks_Nov/FeatureServer/0"
REV = "https://services6.arcgis.com/pOZWrNph6FwupJMC/arcgis/rest/services/Revillagigedo/FeatureServer/0"
FALLBACK_EXTENT = {"xmin": -12000000, "ymin": 1800000, "xmax": -9500000, "ymax": 4200000,
                   "spatialReference": {"wkid": 102100, "latestWkid": 3857}}
BASEMAP = {"title": "World Topographic Map", "baseMapLayers": [{
    "id": "World_Topo_Map", "layerType": "ArcGISTiledMapServiceLayer",
    "url": "https://services.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer"
}]}


def get_extent(url, field, value):
    query = urllib.parse.urlencode({
        "where": f"{field}={value}", "returnExtentOnly": "true",
        "outSR": "102100", "f": "json"
    })
    request_url = f"{url}/query?{query}"
    for attempt in range(3):
        try:
            request = urllib.request.Request(request_url, headers={"User-Agent": "EnduringParksMapBuilder/1.0"})
            with urllib.request.urlopen(request, timeout=35) as response:
                result = json.loads(response.read().decode("utf-8"))
            extent = result.get("extent")
            if extent and all(k in extent for k in ("xmin", "ymin", "xmax", "ymax")):
                return extent
            return None
        except Exception:
            if attempt == 2:
                return None
            time.sleep(2 * (attempt + 1))
    return None


def make_webmap(area, title, url, expression, source_label, extent, popup_fields):
    map_extent = extent or FALLBACK_EXTENT
    cx = (map_extent["xmin"] + map_extent["xmax"]) / 2
    cy = (map_extent["ymin"] + map_extent["ymax"]) / 2
    hx = (map_extent["xmax"] - map_extent["xmin"]) * 0.54
    hy = (map_extent["ymax"] - map_extent["ymin"]) * 0.54
    target_geometry = {
        "xmin": cx - hx, "ymin": cy - hy,
        "xmax": cx + hx, "ymax": cy + hy,
        "spatialReference": map_extent["spatialReference"]
    }
    return {
        "operationalLayers": [{
            "id": "protected-area-boundary", "title": f"{area} boundary",
            "url": url, "layerType": "ArcGISFeatureLayer",
            "visibility": True, "opacity": 0.72,
            "layerDefinition": {"definitionExpression": expression},
            "popupInfo": {
                "title": title,
                "fieldInfos": [{"fieldName": field, "label": field, "visible": True} for field in popup_fields],
                "description": f"Boundary source: {source_label}"
            }
        }],
        "baseMap": BASEMAP,
        "spatialReference": {"wkid": 102100, "latestWkid": 3857},
        "version": "2.30", "authoringApp": "ArcGISMapViewer",
        "authoringAppVersion": "2026.1",
        "mapOptions": {"extent": map_extent},
        "initialState": {"viewpoint": {"targetGeometry": target_geometry}}
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-extents", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with INVENTORY.open(encoding="utf-8-sig", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if int(row["WDPAID"]) != 107508]

    specs, pending = [], []
    for row in rows:
        wdpaid, area = int(row["WDPAID"]), row["Protected area"].strip()
        if row["Main ArcGIS FeatureServer WDPAID match"].startswith("Yes"):
            specs.append({
                "wdpaid": wdpaid, "area": area, "url": MAIN, "field": "WDPAID",
                "value": wdpaid, "expression": f"WDPAID = {wdpaid}",
                "sourceType": "ArcGIS FeatureServer",
                "sourceLabel": "Enduring Parks Nov FeatureServer/0", "popupFields": ["WDPAID"]
            })
        elif wdpaid == 101412:
            specs.append({
                "wdpaid": wdpaid, "area": area, "url": REV, "field": "SITE_ID",
                "value": 902308, "expression": "SITE_ID = 902308",
                "sourceType": "Separate ArcGIS FeatureServer",
                "sourceLabel": "Revillagigedo FeatureServer/0; SITE_ID 902308 is distinct from WDPAID 101412",
                "popupFields": ["SITE_ID", "SITE_PID", "NAME"],
                "sourceCrosswalk": {"workbookWDPAID": 101412, "sourceSITE_ID": 902308, "sourceSITE_PID": 902308}
            })
        else:
            pending.append({
                "wdpaid": wdpaid, "protectedArea": area,
                "status": "pending_source_or_hosting",
                "sourceType": row.get("Best known polygon source", ""),
                "sourceIdentifier": row.get("Source identifier(s)", ""),
                "reason": row.get("Next action", ""),
                "existingMapSource": row.get("Existing map source", ""),
                "websitePage": row.get("Website page", "")
            })

    extents = {}
    if not args.skip_extents:
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            futures = {s["wdpaid"]: pool.submit(get_extent, s["url"], s["field"], s["value"]) for s in specs}
            for wdpaid, future in futures.items():
                extents[wdpaid] = future.result()

    ready = []
    for spec in specs:
        extent = extents.get(spec["wdpaid"])
        title = f'{spec["area"]} — Enduring Parks'
        ready.append({
            "wdpaid": spec["wdpaid"], "protectedArea": spec["area"], "title": title,
            "status": "draft_ready" if spec["sourceType"] == "ArcGIS FeatureServer" else "draft_ready_external_source",
            "sourceType": spec["sourceType"], "sourceUrl": spec["url"],
            "sourceIdentifier": {"field": spec["field"], "value": spec["value"], **({"crosswalk": spec["sourceCrosswalk"]} if spec.get("sourceCrosswalk") else {})},
            "extentStatus": "live_extent_loaded" if extent else "national_overview_fallback",
            "webMapData": make_webmap(spec["area"], title, spec["url"], spec["expression"],
                                      spec["sourceLabel"], extent, spec["popupFields"])
        })

    manifest = {
        "title": "Enduring Parks — Individual ArcGIS Web Map Drafts",
        "generatedFrom": "data/protected-area-polygons/protected-area-inventory.csv",
        "status": "DRAFTS ONLY — JSON payloads, not ArcGIS Online items; not published",
        "counts": {
            "inventoryAreas": len(rows), "draftReady": len(ready), "pending": len(pending),
            "mainFeatureServerDrafts": sum(s["sourceType"] == "ArcGIS FeatureServer" for s in specs),
            "separateFeatureServerDrafts": sum(s["sourceType"] == "Separate ArcGIS FeatureServer" for s in specs),
            "liveExtentsLoaded": sum(x["extentStatus"] == "live_extent_loaded" for x in ready)
        },
        "readyToCreate": ready, "pending": pending
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    with READINESS.open("w", encoding="utf-8-sig", newline="") as handle:
        fields = ["WDPAID", "Protected area", "Map status", "Source type", "Source URL",
                  "Filter expression", "Extent status", "Next action"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for item in ready:
            layer = item["webMapData"]["operationalLayers"][0]
            writer.writerow({
                "WDPAID": item["wdpaid"], "Protected area": item["protectedArea"],
                "Map status": item["status"], "Source type": item["sourceType"],
                "Source URL": item["sourceUrl"],
                "Filter expression": layer["layerDefinition"]["definitionExpression"],
                "Extent status": item["extentStatus"],
                "Next action": "Create ArcGIS Online Web Map item after review; verify boundary display."
            })
        for item in pending:
            writer.writerow({
                "WDPAID": item["wdpaid"], "Protected area": item["protectedArea"],
                "Map status": "pending", "Source type": item["sourceType"],
                "Source URL": "", "Filter expression": "", "Extent status": "not applicable",
                "Next action": item["reason"]
            })

    print(json.dumps(manifest["counts"], indent=2))
    if len(rows) != 123 or len(ready) != 123 or len(pending) != 0:
        raise SystemExit("Expected project inventory totals 123 / 123 / 0 after excluding WDPAID 107508.")


if __name__ == "__main__":
    main()
