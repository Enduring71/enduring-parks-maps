const LAYER_URL = "https://services6.arcgis.com/pOZWrNph6FwupJMC/arcgis/rest/services/Enduring_Parks_Nov/FeatureServer/0/query";
const map = L.map("map", { scrollWheelZoom: true }).setView([23.6, -102.5], 5);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
}).addTo(map);

let boundaryLayer = null;
const form = document.getElementById("search-form");
const input = document.getElementById("wdpaid");
const status = document.getElementById("status");

function setStatus(message) { status.textContent = message; }

async function queryBoundary(wdpaid) {
  // The service schema contains multiple WDPAID-like fields. Try the main field first,
  // then the two alternate spellings previously identified in the hosted layer.
  const fields = ["WDPAID", "wdpaid_1", "wdpaid_12"];
  let lastError = null;
  for (const field of fields) {
    const params = new URLSearchParams({
      where: field + "=" + Number(wdpaid),
      outFields: "*",
      returnGeometry: "true",
      outSR: "4326",
      f: "geojson"
    });
    try {
      const response = await fetch(LAYER_URL + "?" + params.toString());
      if (!response.ok) throw new Error("Feature service returned HTTP " + response.status);
      const data = await response.json();
      if (data.error) throw new Error(data.error.message || "ArcGIS query error");
      if (Array.isArray(data.features) && data.features.length) return data;
    } catch (error) {
      lastError = error;
    }
  }
  if (lastError) throw lastError;
  return { type: "FeatureCollection", features: [] };
}

async function showMap(wdpaid, updateUrl = true) {
  if (!/^\d+$/.test(String(wdpaid)) || Number(wdpaid) <= 0) {
    setStatus("Please enter a valid numeric WDPAID.");
    return;
  }
  input.value = wdpaid;
  setStatus("Loading protected-area boundary for WDPAID " + wdpaid + "…");
  try {
    const geojson = await queryBoundary(wdpaid);
    if (!geojson.features.length) {
      setStatus("No polygon was returned for WDPAID " + wdpaid + ". Check the ID or the service's WDPAID field.");
      return;
    }
    if (boundaryLayer) map.removeLayer(boundaryLayer);
    boundaryLayer = L.geoJSON(geojson, {
      style: { color: "#245b43", weight: 2, opacity: 0.95, fillColor: "#6eaa7d", fillOpacity: 0.28 }
    }).addTo(map);
    const bounds = boundaryLayer.getBounds();
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.12));
    const properties = geojson.features[0].properties || {};
    const name = properties.NAME || properties.name || properties.NAME_EN || properties.name_en || "";
    setStatus((name ? name + " · " : "") + "WDPAID " + wdpaid + " · " + geojson.features.length + " feature(s) loaded.");
    if (updateUrl) {
      const url = new URL(window.location.href);
      url.searchParams.set("wdpaid", wdpaid);
      history.replaceState({}, "", url);
    }
  } catch (error) {
    console.error(error);
    setStatus("The boundary could not be loaded. The ArcGIS service may be unavailable or may block browser access (CORS). Details: " + error.message);
  }
}

form.addEventListener("submit", event => {
  event.preventDefault();
  showMap(input.value.trim());
});

const initialId = new URLSearchParams(window.location.search).get("wdpaid");
if (initialId) showMap(initialId, false);