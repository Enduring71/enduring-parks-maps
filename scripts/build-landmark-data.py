#!/usr/bin/env python3
"""Build protected-area landmark GeoJSON from regional and individual KML exports.

This build is intentionally deterministic so repeated exports produce stable map data.

Regional KML points inherit the WDPAID from a polygon in their nearest containing
folder. Individual KMLs are used only for map-index entries without regionalKml.
Original KML files are never modified by this script.
"""
import html
import json
import math
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX_PATH = ROOT / "data/mymaps-index.json"
OUTPUT_PATH = ROOT / "data/landmarks.geojson"
REPORT_PATH = ROOT / "data/landmarks-build-report.json"


def local(tag):
    return tag.rsplit("}", 1)[-1].lower()


def text_of(node, wanted):
    for child in node.iter():
        if local(child.tag) == wanted.lower() and child.text:
            return child.text.strip()
    return ""


def placemark_name(pm):
    return text_of(pm, "name")


def placemark_description(pm):
    value = text_of(pm, "description")
    # My Maps appends a mostly empty WDPA attribute table after the useful
    # description. Remove that generated table before creating map popups.
    value = re.sub(r"<br\s*/?>\s*WDPAID\s*:.*$", "", value, flags=re.I | re.S)
    value = re.sub(r"^\s*description\s*:\s*", "", value, flags=re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", html.unescape(value)).strip()

def placemark_wdpaids(pm):
    found = []
    for node in pm.iter():
        tag = local(node.tag)
        if tag == "data" and node.attrib.get("name", "").lower() == "wdpaid":
            value = text_of(node, "value")
            if value:
                found.append(value)
        elif tag == "simpledata" and node.attrib.get("name", "").lower() == "wdpaid":
            if node.text:
                found.append(node.text.strip())
    # Some exports duplicate WDPAID in an HTML description.
    raw_description = text_of(pm, "description")
    found.extend(re.findall(r"WDPAID:\s*([0-9]+)", raw_description, flags=re.I))
    normalized = []
    for value in found:
        value = value.strip()
        try:
            number = str(int(float(value)))
        except (ValueError, OverflowError):
            continue
        if number not in normalized:
            normalized.append(number)
    return normalized


def point_coordinates(pm):
    for node in pm.iter():
        if local(node.tag) == "point":
            coords = text_of(node, "coordinates")
            if not coords:
                continue
            first = coords.replace("\n", " ").replace("\t", " ").split()[0]
            parts = first.split(",")
            if len(parts) < 2:
                continue
            lon, lat = float(parts[0]), float(parts[1])
            if not (math.isfinite(lon) and math.isfinite(lat)):
                continue
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                continue
            return [lon, lat]
    return None


def direct_children(node, tag_name):
    return [child for child in list(node) if local(child.tag) == tag_name]


def walk_folder(folder, inherited_wdpaid, folder_path, source_file, source_map_id,
                features, review, stats, forced_wdpaid=None):
    name = text_of(folder, "name") or "(unnamed folder)"
    current_path = folder_path + [name]
    direct_placemarks = direct_children(folder, "placemark")

    folder_ids = []
    for pm in direct_placemarks:
        if any(local(n.tag) in ("polygon", "multipolygon") for n in pm.iter()):
            folder_ids.extend(placemark_wdpaids(pm))
    folder_ids = sorted(set(folder_ids))
    if forced_wdpaid:
        wdpaid = str(forced_wdpaid)
    elif len(folder_ids) == 1:
        wdpaid = folder_ids[0]
    elif len(folder_ids) > 1:
        wdpaid = None
    else:
        wdpaid = inherited_wdpaid

    for pm in direct_placemarks:
        if not any(local(n.tag) == "point" for n in pm.iter()):
            continue
        stats["pointPlacemarksSeen"] += 1
        coords = point_coordinates(pm)
        title = placemark_name(pm)
        description = placemark_description(pm)
        if coords is None:
            review.append({
                "sourceFile": source_file, "sourceMapId": source_map_id,
                "folder": current_path, "name": title,
                "reason": "Point geometry is missing or has invalid coordinates"
            })
            continue
        if not wdpaid:
            review.append({
                "sourceFile": source_file, "sourceMapId": source_map_id,
                "folder": current_path, "name": title, "coordinates": coords,
                "reason": "No unambiguous WDPAID in this folder or its ancestors"
            })
            continue
        if not title:
            review.append({
                "sourceFile": source_file, "sourceMapId": source_map_id,
                "folder": current_path, "coordinates": coords,
                "reason": "Point has no name; not included in public map data"
            })
            continue

        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": coords},
            "properties": {
                "name": title,
                "description": description,
                "WDPAID": str(wdpaid),
                "sourceFile": source_file,
                "sourceMapId": source_map_id or "",
                "sourceFolder": " / ".join(current_path),
                "sourcePlacemark": title
            }
        })

    for child in list(folder):
        if local(child.tag) == "folder":
            walk_folder(child, wdpaid, current_path, source_file, source_map_id,
                        features, review, stats, forced_wdpaid=forced_wdpaid)


def parse_kml(path, source_map_id, features, review, stats, forced_wdpaid=None, source_label=None):
    tree = ET.parse(path)
    root = tree.getroot()
    if local(root.tag) != "kml":
        raise ValueError(f"{path}: root element is not KML")
    documents = [node for node in root.iter() if local(node.tag) == "document"]
    containers = documents or [root]
    for container in containers:
        for child in list(container):
            if local(child.tag) == "folder":
                walk_folder(child, None, [], source_label or str(path.relative_to(ROOT)),
                            source_map_id, features, review, stats,
                            forced_wdpaid=forced_wdpaid)
            elif local(child.tag) == "placemark" and forced_wdpaid:
                # Individual map placemarks may be directly under Document.
                pseudo = ET.Element("Folder")
                ET.SubElement(pseudo, "name").text = "Individual map"
                pseudo.append(child)
                walk_folder(pseudo, None, [], source_label or str(path.relative_to(ROOT)),
                            source_map_id, features, review, stats,
                            forced_wdpaid=forced_wdpaid)


def main():
    index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    features, review = [], []
    stats = defaultdict(int)
    regional_files = sorted({
        item["regionalKml"] for item in index.values()
        if item.get("regionalKml") and item.get("scope") != "regional"
    })
    # Also include the four explicitly registered regional map sources.
    regional_files = sorted(set(regional_files) | {
        item["kml"] for item in index.values()
        if item.get("scope") == "regional" and item.get("kml")
    })
    for relative in regional_files:
        source_path = ROOT / relative
        processed_path = ROOT / "data/processed/regions" / Path(relative).name
        path = processed_path if processed_path.exists() else source_path
        if not path.exists():
            raise FileNotFoundError(f"Missing regional KML: {relative}")
        parse_kml(path, "", features, review, stats, source_label=relative)

    individual_sources = {}
    for wdpaid, item in index.items():
        if item.get("scope") == "regional" or item.get("regionalKml"):
            continue
        relative = item.get("kml")
        if relative:
            individual_sources.setdefault(relative, {
                "wdpaid": str(wdpaid), "mapId": item.get("mapId", "")
            })
    for relative, info in sorted(individual_sources.items()):
        path = ROOT / relative
        if not path.exists():
            review.append({
                "sourceFile": relative, "reason": "Individual KML file is missing",
                "WDPAID": info["wdpaid"]
            })
            continue
        parse_kml(path, info["mapId"], features, review, stats,
                  forced_wdpaid=info["wdpaid"])

    # Detect repeated markers for the review report, but retain every source
    # placemark in the generated dataset. Cleanup of known source-map duplicates
    # is deliberately deferred; original KML content remains authoritative.
    seen = {}
    duplicates = []
    for feature in features:
        p = feature["properties"]
        lon, lat = feature["geometry"]["coordinates"]
        key = (p["WDPAID"], p["sourceFile"], p["name"].casefold(),
               round(lon, 4), round(lat, 4))
        if key in seen:
            duplicates.append({
                "WDPAID": p["WDPAID"], "name": p["name"],
                "sourceFile": p["sourceFile"],
                "duplicateFolder": p["sourceFolder"],
                "keptFolder": seen[key]["properties"]["sourceFolder"]
            })
        else:
            seen[key] = feature

    output = {
        "type": "FeatureCollection",
        "name": "Enduring Parks landmarks",
        "features": features
    }
    OUTPUT_PATH.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    report = {
        "source": "Regional KMLs plus individual KMLs only where no regional map exists",
        "regionalFiles": regional_files,
        "individualFiles": sorted(individual_sources),
        "pointPlacemarksSeen": stats["pointPlacemarksSeen"],
        "includedFeatures": len(features),
        "duplicateMarkersDetected": len(duplicates),
        "duplicateMarkersOmitted": 0,
        "reviewItems": review,
        "duplicates": duplicates
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(f"Built {len(features)} landmark features; {len(review)} review items; "
          f"{len(duplicates)} repeated markers detected and retained.")


if __name__ == "__main__":
    main()
