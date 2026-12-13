const LAYER_URL = "https://services6.arcgis.com/pOZWrNph6FwupJMC/arcgis/rest/services/Enduring_Parks_Nov/FeatureServer/0/query";
const LANDMARKS_URL = "data/landmarks.geojson";
const map = L.map("map", { scrollWheelZoom: true }).setView([23.6, -102.5], 5);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
}).addTo(map);

let boundaryLayer = null;
let landmarkLayer = null;
let landmarksPromise = null;
let mapIndexPromise = null;
const form = document.getElementById("search-form");
const input = document.getElementById("wdpaid");
const status = document.getElementById("status");

function setStatus(message) { status.textContent = message; }

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[char]);
}

async function queryBoundary(wdpaid) {
  // The correct field name is still subject to the live ArcGIS validation.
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

async function getMapIndex() {
  if (!mapIndexPromise) {
    mapIndexPromise = fetch("data/mymaps-index.json", { cache: "no-store" })
      .then(response => {
        if (!response.ok) throw new Error("Map index returned HTTP " + response.status);
        return response.json();
      });
  }
  return mapIndexPromise;
}

async function getLandmarks() {
  if (!landmarksPromise) {
    landmarksPromise = fetch(LANDMARKS_URL, { cache: "no-store" })
      .then(response => {
        if (!response.ok) throw new Error("Landmark dataset returned HTTP " + response.status);
        return response.json();
      });
  }
  return landmarksPromise;
}

async function loadLandmarks(wdpaid) {
  if (landmarkLayer) {
    map.removeLayer(landmarkLayer);
    landmarkLayer = null;
  }

  const [index, allLandmarks] = await Promise.all([getMapIndex(), getLandmarks()]);
  const entry = index[String(wdpaid)] || {};
  // Some regional KML polygons represent a combined protected-area record.
  // These explicit aliases allow the corresponding map-index entries to use
  // landmarks inherited from that combined regional folder until the workbook
  // and index are consolidated.
  const acceptedIds = new Set([
    String(wdpaid),
    ...(entry.regionalPolygonWdpaids || []).map(String)
  ]);
  const selected = (allLandmarks.features || []).filter(feature =>
    acceptedIds.has(String((feature.properties || {}).WDPAID))
  );

  if (!selected.length) return 0;

  landmarkLayer = L.geoJSON({
    type: "FeatureCollection",
    features: selected
  }, {
    pointToLayer: (_feature, latlng) => L.circleMarker(latlng, {
      radius: 6,
      color: "#ffffff",
      weight: 1.5,
      fillColor: "#c46b2d",
      fillOpacity: 0.95
    }),
    onEachFeature: (feature, layer) => {
      const properties = feature.properties || {};
      const title = properties.name || "Landmark";
      const description = properties.description || "";
      const popup = "<strong>" + escapeHtml(title) + "</strong>" +
        (description ? "<div class='popup-description'>" + escapeHtml(description) + "</div>" : "");
      layer.bindPopup(popup);
    }
  }).addTo(map);

  return selected.length;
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

    let landmarkCount = 0;
    let landmarkError = null;
    try {
      landmarkCount = await loadLandmarks(wdpaid);
    } catch (error) {
      console.error("Landmark dataset could not be loaded:", error);
      landmarkError = error;
    }

    const bounds = boundaryLayer.getBounds();
    if (landmarkLayer && bounds.isValid()) {
      const nearbyBounds = bounds.pad(0.5);
      landmarkLayer.eachLayer(featureLayer => {
        if (typeof featureLayer.getLatLng === "function") {
          const point = featureLayer.getLatLng();
          if (nearbyBounds.contains(point)) bounds.extend(point);
        }
      });
    }
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.12));

    const properties = geojson.features[0].properties || {};
    const name = properties.NAME || properties.name || properties.NAME_EN || properties.name_en || "";
    const landmarkText = landmarkError
      ? " · landmark data unavailable (" + landmarkError.message + ")"
      : landmarkCount
        ? " · " + landmarkCount + " landmark(s)"
        : " · no mapped landmarks";
    setStatus((name ? name + " · " : "") + "WDPAID " + wdpaid + " · " +
      geojson.features.length + " boundary feature(s)" + landmarkText + ".");

    if (updateUrl) {
      const url = new URL(window.location.href);
      url.searchParams.set("wdpaid", wdpaid);
      history.replaceState({}, "", url);
    }
  } catch (error) {
    console.error(error);
    setStatus("The boundary could not be loaded. Check the ArcGIS field configuration and browser access (including CORS). Details: " + error.message);
  }
}

form.addEventListener("submit", event => {
  event.preventDefault();
  showMap(input.value.trim());
});

const initialId = new URLSearchParams(window.location.search).get("wdpaid");
if (initialId) showMap(initialId, false);
