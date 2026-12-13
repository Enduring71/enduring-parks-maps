#!/usr/bin/env python3
"""Create one private ArcGIS Online Web Map from an Enduring Parks JSON draft.

Uses ArcGIS OAuth 2.0 authorization-code flow with PKCE. The client ID is
public; no client secret is required or stored. Access tokens remain in
process memory and are never written to disk or printed.

Run only after registering OAuth 2.0 *user authentication* credentials in
ArcGIS Online with redirect URI http://127.0.0.1:8765/callback.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PORTAL = "https://www.arcgis.com/sharing/rest"
DEFAULT_DRAFTS = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "arcgis-webmaps"
    / "webmap-drafts.json"
)
REDIRECT_PATH = "/callback"


def request_json(url: str, params: dict[str, str], *, post: bool = False) -> dict:
    encoded = urllib.parse.urlencode(params).encode("utf-8")
    request_url = url if post else f"{url}?{encoded.decode('utf-8')}"
    req = urllib.request.Request(
        request_url,
        data=encoded if post else None,
        headers={"Content-Type": "application/x-www-form-urlencoded"}
        if post
        else {},
        method="POST" if post else "GET",
    )
    status_code = None
    content_type = "unknown"
    final_url = url
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            status_code = response.status
            content_type = response.headers.get("Content-Type", "unknown")
            final_url = response.geturl()
            payload = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"ArcGIS request failed (HTTP {exc.code}): {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not reach ArcGIS Online: {exc}") from exc

    try:
        result = json.loads(payload)
    except json.JSONDecodeError as exc:
        # Return limited diagnostics without dumping a full response that could
        # contain authorization material or other account-specific information.
        preview = " ".join(payload[:240].split())
        for marker in ("access_token", "refresh_token", "authorization_code", "client_secret"):
            preview = preview.replace(marker, "[redacted]")
        raise RuntimeError(
            "ArcGIS returned a non-JSON response "
            f"(HTTP {status_code}; Content-Type: {content_type}; "
            f"final response URL: {final_url}). "
            f"Response preview (first 240 characters): {preview!r}. "
            "Do not share any URL or text containing an authorization code or token."
        ) from exc

    if isinstance(result, dict) and result.get("error"):
        err = result["error"]
        raise RuntimeError(
            f"ArcGIS error {err.get('code', '')}: "
            f"{err.get('message', 'Unknown error')} "
            f"{err.get('details', [])}"
        )
    return result


def load_draft(path: Path, wdpaid: int) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        catalog = json.load(handle)
    for draft in catalog.get("readyToCreate", []):
        if int(draft.get("wdpaid", -1)) == wdpaid:
            if draft.get("status") != "draft_ready":
                raise RuntimeError(f"WDPAID {wdpaid} is not marked draft_ready.")
            if not isinstance(draft.get("webMapData"), dict):
                raise RuntimeError(f"WDPAID {wdpaid} has no webMapData payload.")
            return draft
    raise RuntimeError(f"WDPAID {wdpaid} was not found in readyToCreate.")


def get_authorization_code(client_id: str, redirect_uri: str, port: int) -> tuple[str, str]:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(48)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).rstrip(b"=").decode()
    state = secrets.token_urlsafe(24)

    class CallbackHandler(BaseHTTPRequestHandler):
        callback_code: str | None = None
        callback_error: str | None = None
        callback_state: str | None = None

        def do_GET(self):
            parsed = urllib.parse.urlsplit(self.path)
            values = urllib.parse.parse_qs(parsed.query)
            type(self).callback_state = values.get("state", [None])[0]
            type(self).callback_code = values.get("code", [None])[0]
            type(self).callback_error = values.get("error", [None])[0]
            if parsed.path != REDIRECT_PATH:
                self.send_response(404)
                body = b"Not found."
            else:
                self.send_response(200)
                body = (
                    b"ArcGIS authorization response received. "
                    b"You may close this browser tab and return to the publisher."
                )
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _format, *_args):
            return

    server = HTTPServer(("127.0.0.1", port), CallbackHandler)
    server.timeout = 300

    query = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "state": state,
        }
    )
    auth_url = f"{PORTAL}/oauth2/authorize?{query}"

    print("\nA browser window will open for ArcGIS Online sign-in and consent.")
    print("Sign in directly on the official ArcGIS page; this script never sees your password.")
    print("Waiting up to five minutes for the local OAuth callback...")
    opened = webbrowser.open(auth_url)
    if not opened:
        print(f"If the browser did not open, visit this URL:\n{auth_url}")

    try:
        server.handle_request()
    finally:
        server.server_close()

    if CallbackHandler.callback_state != state:
        raise RuntimeError("OAuth state check failed or no callback was received.")
    if CallbackHandler.callback_error:
        raise RuntimeError(f"ArcGIS authorization was not completed: {CallbackHandler.callback_error}")
    if not CallbackHandler.callback_code:
        raise RuntimeError("No authorization code was received within five minutes.")
    return CallbackHandler.callback_code, verifier


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create one private ArcGIS Web Map from an Enduring Parks draft."
    )
    parser.add_argument("--client-id", required=True, help="Public ArcGIS OAuth client ID.")
    parser.add_argument("--wdpaid", type=int, default=20062, help="Protected-area WDPAID (default: 20062, Sian Ka'an).")
    parser.add_argument("--drafts", type=Path, default=DEFAULT_DRAFTS, help="Path to webmap-drafts.json.")
    parser.add_argument("--port", type=int, default=8765, help="Local OAuth callback port (default: 8765).")
    parser.add_argument("--update-item-id", help="Update the initial viewpoint of an existing Web Map item.")
    parser.add_argument("--confirm-update", action="store_true", help="Required to update the specified existing Web Map.")
    parser.add_argument("--batch-create", action="store_true", help="Create all 122 remaining ready drafts, excluding the Sian Ka'an pilot.")
    parser.add_argument("--confirm-batch-create", action="store_true", help="Required with --batch-create.")
    parser.add_argument(
        "--confirm-create",
        action="store_true",
        help="Required to create the single private Web Map item.",
    )
    args = parser.parse_args()

    draft = load_draft(args.drafts, args.wdpaid)
    title = draft["title"]
    web_map_data = draft["webMapData"]
    layer = (web_map_data.get("operationalLayers") or [{}])[0]
    expected_url = draft.get("sourceUrl")
    expected_filter = (
        f"{draft.get('sourceIdentifier', {}).get('field')} = "
        f"{draft.get('sourceIdentifier', {}).get('value')}"
        if isinstance(draft.get("sourceIdentifier"), dict)
        else None
    )

    print(f"Protected area: {draft.get('protectedArea')}")
    print(f"WDPAID: {args.wdpaid}")
    print(f"ArcGIS item title: {title}")
    print(f"Source layer: {expected_url}")
    print(f"Layer filter: {expected_filter or layer.get('layerDefinition', {}).get('definitionExpression')}")
    print("Sharing: private (ArcGIS addItem default; no share operation will be called).")

    if args.batch_create != args.confirm_batch_create:
        raise RuntimeError("Use --batch-create and --confirm-batch-create together.")
    if args.batch_create and (args.update_item_id or args.confirm_update or args.confirm_create):
        raise RuntimeError("Batch creation cannot be combined with single-item create or update options.")
    if args.update_item_id and args.confirm_create:
        raise RuntimeError("Use either --confirm-create or --confirm-update, not both.")
    if args.update_item_id and not args.confirm_update:
        raise RuntimeError("--confirm-update is required when --update-item-id is supplied.")
    if args.confirm_update and not args.update_item_id:
        raise RuntimeError("--update-item-id is required when --confirm-update is supplied.")
    if not args.batch_create and not args.confirm_create and not (args.update_item_id and args.confirm_update):
        print("\\nPreview only. Re-run with --confirm-create to create, --batch-create --confirm-batch-create for the approved remaining batch, or --update-item-id ITEM_ID --confirm-update to update an existing item.")
        return 0

    if not args.client_id.strip():
        raise RuntimeError("A non-empty ArcGIS OAuth client ID is required.")

    redirect_uri = f"http://127.0.0.1:{args.port}{REDIRECT_PATH}"
    code, verifier = get_authorization_code(args.client_id.strip(), redirect_uri, args.port)

    token = request_json(
        f"{PORTAL}/oauth2/token/",
        {
            "client_id": args.client_id.strip(),
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "code_verifier": verifier,
            "f": "json",
        },
        post=True,
    )
    access_token = token.get("access_token")
    username = token.get("username")
    if not access_token or not username:
        raise RuntimeError("ArcGIS did not return the expected authenticated user session.")

    if args.batch_create:
        with args.drafts.open("r", encoding="utf-8") as handle:
            catalog = json.load(handle)
        ready = catalog.get("readyToCreate", [])
        batch = [d for d in ready if int(d.get("wdpaid", -1)) != 20062]
        if len(batch) != 122:
            raise RuntimeError(
                f"Expected 122 remaining drafts after excluding Sian Ka'an (WDPAID 20062); found {len(batch)}. No items were created."
            )
        seen_ids, seen_titles = set(), set()
        for item_draft in batch:
            wid = int(item_draft.get("wdpaid", -1))
            if wid in seen_ids or item_draft.get("title") in seen_titles:
                raise RuntimeError("The batch contains duplicate WDPAIDs or titles. No items were created.")
            seen_ids.add(wid)
            seen_titles.add(item_draft.get("title"))
            wm = item_draft.get("webMapData")
            status = item_draft.get("status")
            is_revillagigedo_external = (
                wid == 101412
                and status == "draft_ready_external_source"
                and isinstance(item_draft.get("sourceIdentifier"), dict)
                and item_draft["sourceIdentifier"].get("field") == "SITE_ID"
                and item_draft["sourceIdentifier"].get("value") == 902308
                and item_draft.get("sourceUrl") == "https://services6.arcgis.com/pOZWrNph6FwupJMC/arcgis/rest/services/Revillagigedo/FeatureServer/0"
            )
            if not isinstance(wm, dict) or not (status == "draft_ready" or is_revillagigedo_external):
                raise RuntimeError(f"WDPAID {wid} is not a complete approved draft entry. No items were created.")
            layer_for_validation = (wm.get("operationalLayers") or [{}])[0]
            if is_revillagigedo_external and (
                layer_for_validation.get("url") != item_draft.get("sourceUrl")
                or layer_for_validation.get("layerDefinition", {}).get("definitionExpression") != "SITE_ID = 902308"
            ):
                raise RuntimeError("Revillagigedo must use its approved external FeatureServer and SITE_ID = 902308 filter. No items were created.")
            extent = wm.get("mapOptions", {}).get("extent")
            target = wm.get("initialState", {}).get("viewpoint", {}).get("targetGeometry")
            if not extent or not target:
                raise RuntimeError(f"WDPAID {wid} is missing its opening extent or initial viewpoint. No items were created.")
            cx, cy = (extent["xmin"] + extent["xmax"]) / 2, (extent["ymin"] + extent["ymax"]) / 2
            hx, hy = (extent["xmax"] - extent["xmin"]) * 0.54, (extent["ymax"] - extent["ymin"]) * 0.54
            expected_target = {"xmin": cx-hx, "ymin": cy-hy, "xmax": cx+hx, "ymax": cy+hy, "spatialReference": extent["spatialReference"]}
            if target != expected_target:
                raise RuntimeError(f"WDPAID {wid} viewpoint does not match the approved 8% margin calculation. No items were created.")

        print(f"Batch preflight: {len(batch)} drafts passed structure and viewpoint checks.")
        already_verified = []
        to_create = []
        for item_draft in batch:
            wid = int(item_draft["wdpaid"])
            wm = item_draft["webMapData"]
            layer = (wm.get("operationalLayers") or [{}])[0]
            expected_url = item_draft.get("sourceUrl")
            search = request_json(f"{PORTAL}/search", {
                "q": f'owner:{username} AND title:"{item_draft["title"]}"',
                "num": "100", "f": "json", "token": access_token,
            })
            duplicates = [x for x in search.get("results", []) if x.get("owner") == username and x.get("title") == item_draft["title"]]
            if len(duplicates) > 1:
                raise RuntimeError(f"Multiple exact-title items already exist for WDPAID {wid}. No items were created.")
            if not duplicates:
                to_create.append(item_draft)
                continue
            existing = duplicates[0]
            if existing.get("type") != "Web Map" or existing.get("owner") != username or existing.get("access") != "private":
                raise RuntimeError(f"Existing exact-title item for WDPAID {wid} is not a private Web Map owned by this account. No items were created.")
            saved = request_json(f"{PORTAL}/content/items/{urllib.parse.quote(existing['id'], safe='')}/data", {"f": "json", "token": access_token})
            saved_layer = (saved.get("operationalLayers") or [{}])[0]
            expected_filter_saved = layer.get("layerDefinition", {}).get("definitionExpression")
            if (saved_layer.get("url") != expected_url or
                saved_layer.get("layerDefinition", {}).get("definitionExpression") != expected_filter_saved or
                saved.get("initialState", {}).get("viewpoint", {}).get("targetGeometry") != wm["initialState"]["viewpoint"]["targetGeometry"]):
                raise RuntimeError(f"Existing exact-title item for WDPAID {wid} does not match the approved draft. No items were created.")
            already_verified.append((wid, existing["id"]))

        print(f"Batch duplicate check: {len(already_verified)} matching existing maps will be left unchanged; {len(to_create)} remain to create.")
        created = []
        for index, item_draft in enumerate(to_create, start=1):
            wid = int(item_draft["wdpaid"])
            wm = item_draft["webMapData"]
            layer = (wm.get("operationalLayers") or [{}])[0]
            expected_url = item_draft.get("sourceUrl")
            expected_filter = layer.get("layerDefinition", {}).get("definitionExpression")
            print(f"\n[{index}/{len(to_create)}] Creating {item_draft.get('protectedArea')} (WDPAID {wid})...")
            item_result = request_json(f"{PORTAL}/content/users/{urllib.parse.quote(username, safe='')}/addItem", {
                "title": item_draft["title"], "type": "Web Map",
                "typeKeywords": "ArcGIS Online,Map,Web Map",
                "tags": f"Enduring Parks, protected areas, Mexico, WDPAID {wid}",
                "snippet": f"Enduring Parks boundary map for {item_draft.get('protectedArea')}.",
                "description": f"Individual protected-area boundary map for {item_draft.get('protectedArea')} (WDPAID {wid}). Source: {expected_url}. Created from the reviewed Enduring Parks Web Map draft. The source FeatureServer is referenced, not edited.",
                "text": json.dumps(wm, ensure_ascii=False, separators=(",", ":")),
                "f": "json", "token": access_token,
            }, post=True)
            item_id = item_result.get("id")
            if not item_result.get("success") or not item_id:
                raise RuntimeError(f"ArcGIS did not confirm creation for WDPAID {wid}. Completed item IDs: {created}")
            item = request_json(f"{PORTAL}/content/items/{urllib.parse.quote(item_id, safe='')}", {"f": "json", "token": access_token})
            saved = request_json(f"{PORTAL}/content/items/{urllib.parse.quote(item_id, safe='')}/data", {"f": "json", "token": access_token})
            saved_layer = (saved.get("operationalLayers") or [{}])[0]
            checks = {
                "item_type_is_web_map": item.get("type") == "Web Map",
                "owner_matches_signed_in_user": item.get("owner") == username,
                "item_is_private": item.get("access") == "private",
                "source_layer_matches": saved_layer.get("url") == expected_url,
                "filter_matches": saved_layer.get("layerDefinition", {}).get("definitionExpression") == expected_filter,
                "initial_viewpoint_matches": saved.get("initialState", {}).get("viewpoint", {}).get("targetGeometry") == wm["initialState"]["viewpoint"]["targetGeometry"],
                "opening_extent_present": bool(saved.get("mapOptions", {}).get("extent")),
                "basemap_present": bool(saved.get("baseMap", {}).get("baseMapLayers")),
            }
            print(f"Item ID: {item_id}")
            for name, passed in checks.items():
                print(f"  {'PASS' if passed else 'CHECK'} — {name}")
            if not all(checks.values()):
                raise RuntimeError(f"WDPAID {wid} was created but failed verification. Stop here; completed item IDs: {created + [(wid, item_id)]}")
            created.append((wid, item_id))
        print(f"\nBATCH SUCCESS: {len(created)} new private Web Maps created and verified; {len(already_verified)} matching existing maps left unchanged.")
        print("Created item IDs:")
        for wid, item_id in created:
            print(f"  WDPAID {wid}: {item_id} — https://enduringparks.maps.arcgis.com/home/item.html?id={item_id}")
        print("The source FeatureServer layers were only referenced; no source data was edited.")
        print("The access token was not saved to disk or printed.")
        return 0

    if args.update_item_id:
        if not args.confirm_update:
            raise RuntimeError("--confirm-update is required when --update-item-id is supplied.")
        if args.confirm_create:
            raise RuntimeError("Use either --confirm-create or --confirm-update, not both.")
        existing = request_json(f"{PORTAL}/content/items/{urllib.parse.quote(args.update_item_id, safe='')}", {"f": "json", "token": access_token})
        if existing.get("type") != "Web Map" or existing.get("owner") != username or existing.get("access") != "private":
            raise RuntimeError("The specified item must be a private Web Map owned by the signed-in user. No update was made.")
        extent = web_map_data.get("mapOptions", {}).get("extent")
        if not extent:
            raise RuntimeError("The draft has no mapOptions extent; no update was made.")
        cx, cy = (extent["xmin"] + extent["xmax"]) / 2, (extent["ymin"] + extent["ymax"]) / 2
        hx, hy = (extent["xmax"] - extent["xmin"]) * 0.54, (extent["ymax"] - extent["ymin"]) * 0.54
        target_geometry = {"xmin": cx-hx, "ymin": cy-hy, "xmax": cx+hx, "ymax": cy+hy, "spatialReference": extent["spatialReference"]}
        web_map_data["initialState"] = {"viewpoint": {"targetGeometry": target_geometry}}
        result = request_json(f"{PORTAL}/content/users/{urllib.parse.quote(username, safe='')}/items/{urllib.parse.quote(args.update_item_id, safe='')}/update", {"text": json.dumps(web_map_data, ensure_ascii=False, separators=(",", ":")), "f": "json", "token": access_token}, post=True)
        if not result.get("success"):
            raise RuntimeError(f"ArcGIS did not confirm the Web Map update: {result}")
        saved = request_json(f"{PORTAL}/content/items/{urllib.parse.quote(args.update_item_id, safe='')}/data", {"f": "json", "token": access_token})
        target = saved.get("initialState", {}).get("viewpoint", {}).get("targetGeometry", {})
        layer_saved = (saved.get("operationalLayers") or [{}])[0]
        checks = {
            "item_is_still_private": existing.get("access") == "private",
            "initial_viewpoint_saved": bool(target),
            "opening_extent_matches_draft": target == target_geometry,
            "source_layer_matches": layer_saved.get("url") == expected_url,
            "filter_matches": layer_saved.get("layerDefinition", {}).get("definitionExpression") == layer.get("layerDefinition", {}).get("definitionExpression"),
        }
        print(f"\\nArcGIS Web Map update response received.\\nItem ID: {args.update_item_id}\\nItem page: https://enduringparks.maps.arcgis.com/home/item.html?id={args.update_item_id}\\nVerification:")
        for name, passed in checks.items():
            print(f"  {'PASS' if passed else 'CHECK'} — {name}")
        if not all(checks.values()):
            raise RuntimeError("The item was updated, but one or more verification checks did not pass.")
        print("\\nSUCCESS: existing private Web Map updated with an initialState viewpoint.")
        return 0

    # Stop rather than create a duplicate map with the same title for this owner.
    search = request_json(
        f"{PORTAL}/search",
        {
            "q": f'owner:{username} AND title:"{title}"',
            "num": "100",
            "f": "json",
            "token": access_token,
        },
    )
    duplicates = [
        item for item in search.get("results", [])
        if item.get("owner") == username and item.get("title") == title
    ]
    if duplicates:
        ids = ", ".join(item.get("id", "") for item in duplicates)
        raise RuntimeError(
            f"A map with this exact title already exists for {username} (item ID: {ids}). "
            "No new item was created."
        )

    item_result = request_json(
        f"{PORTAL}/content/users/{urllib.parse.quote(username, safe='')}/addItem",
        {
            "title": title,
            "type": "Web Map",
            "typeKeywords": "ArcGIS Online,Map,Web Map",
            "tags": f"Enduring Parks, protected areas, Mexico, WDPAID {args.wdpaid}",
            "snippet": f"Enduring Parks boundary map for {draft.get('protectedArea')}.",
            "description": (
                f"Individual protected-area boundary map for {draft.get('protectedArea')} "
                f"(WDPAID {args.wdpaid}). Source: {expected_url}. "
                "Created from the reviewed Enduring Parks Web Map draft. "
                "The source FeatureServer is referenced, not edited."
            ),
            "text": json.dumps(web_map_data, ensure_ascii=False, separators=(",", ":")),
            "f": "json",
            "token": access_token,
        },
        post=True,
    )
    item_id = item_result.get("id")
    if not item_result.get("success") or not item_id:
        raise RuntimeError(f"ArcGIS did not confirm item creation: {item_result}")

    item = request_json(
        f"{PORTAL}/content/items/{item_id}",
        {"f": "json", "token": access_token},
    )
    saved_data = request_json(
        f"{PORTAL}/content/items/{item_id}/data",
        {"f": "json", "token": access_token},
    )

    saved_layers = saved_data.get("operationalLayers") or []
    saved_layer = saved_layers[0] if saved_layers else {}
    saved_filter = saved_layer.get("layerDefinition", {}).get("definitionExpression")
    checks = {
        "item_type_is_web_map": item.get("type") == "Web Map",
        "owner_matches_signed_in_user": item.get("owner") == username,
        "item_is_private": item.get("access") == "private",
        "source_layer_matches": saved_layer.get("url") == expected_url,
        "filter_matches": saved_filter == layer.get("layerDefinition", {}).get("definitionExpression"),
        "basemap_present": bool(saved_data.get("baseMap", {}).get("baseMapLayers")),
        "opening_extent_present": bool(saved_data.get("mapOptions", {}).get("extent")),
    }

    print("\nArcGIS item creation response received.")
    print(f"Item ID: {item_id}")
    print(f"Item page: https://enduringparks.maps.arcgis.com/home/item.html?id={item_id}")
    print(f"Owner: {item.get('owner')}")
    print(f"Sharing access: {item.get('access')}")
    print("Verification:")
    for name, passed in checks.items():
        print(f"  {'PASS' if passed else 'CHECK'} — {name}")

    if not all(checks.values()):
        print(
            "\nThe item exists, but one or more verification checks did not pass. "
            "Do not share it; inspect the item in ArcGIS Online."
        )
        return 2

    print("\nSUCCESS: one Web Map was created and verified as private.")
    print("The source FeatureServer was only referenced; no source data was edited.")
    print("The access token was not saved to disk or printed.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelled by user. No further action was taken.", file=sys.stderr)
        raise SystemExit(130)
    except Exception as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
