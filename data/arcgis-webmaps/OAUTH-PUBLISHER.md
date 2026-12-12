# ArcGIS OAuth publisher (test utility)

This utility creates **one** private ArcGIS Online Web Map from an existing
Enduring Parks JSON draft. It is intended for the first pilot (Sian Ka'an,
WDPAID 20062), then can be used one map at a time after the pilot is reviewed.

## Security and scope

- Uses ArcGIS OAuth 2.0 **user authentication** with Authorization Code + PKCE.
- Does not use the app-authentication option that impersonates the item owner.
- Requires only the public OAuth client ID; no client secret is used.
- The ArcGIS sign-in happens in the user's browser on the official ArcGIS site.
- The authorization code and access token remain in local process memory. The
  script does not write tokens or credentials to disk or print them.
- Creates one item per run, defaults to private, and does not call any sharing
  operation.
- Checks for an existing item with the same title before creating a new one.
- Verifies the saved item type, owner, private access, source layer, WDPAID
  filter, basemap, and opening extent.
- Does not edit the source FeatureServer or any production website.

## One-time ArcGIS setup

In ArcGIS Online, open **Content → My content → New item → Developer credentials**.
Create OAuth 2.0 credentials for **user authentication** (not app
authentication, and not “impersonates item owner”).

Register this exact redirect URL:

`http://127.0.0.1:8765/callback`

If the form asks for an application URL, use the GitHub project branch URL:

`https://github.com/Enduring71/enduring-parks-maps/tree/feature/regional-landmark-pipeline`

Use a descriptive title such as **Enduring Parks — Web Map Publisher (Test)**.
Save the credential and copy its **Client ID** only. Do not share a password,
access token, refresh token, or client secret.

The ArcGIS account must have permission to create and manage content. Esri's
user-authentication workflow requires a Creator-level account or higher and
the content-creation privilege.

## Run the Sian Ka'an pilot

From the root of a local checkout of this repository:

```powershell
py scripts/arcgis-oauth-webmap-publisher.py --client-id YOUR_PUBLIC_CLIENT_ID --wdpaid 20062
```

That first command previews the selected draft and makes no ArcGIS changes.
After reviewing the preview, run:

```powershell
py scripts/arcgis-oauth-webmap-publisher.py --client-id YOUR_PUBLIC_CLIENT_ID --wdpaid 20062 --confirm-create
```

A browser opens to ArcGIS Online. Sign in and approve the app. The browser
returns to the local callback, and the script exchanges the authorization code
using PKCE before creating the Web Map. Keep the script running until it
reports the item ID and verification results.

The script requires Python 3.10 or newer and uses only the Python standard
library. The local callback listens only on 127.0.0.1 and closes after one
response or a five-minute timeout.

## Scaling

Do not batch-create the other maps yet. First open the Sian Ka'an item in
ArcGIS Online and visually verify it. After approval, run the same command
one WDPAID at a time or extend the process to a controlled batch with duplicate
checks and a creation log.
