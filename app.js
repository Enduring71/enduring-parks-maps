const LAYER_URL = "https://services6.arcgis.com/pOZWrNph6FwupJMC/arcgis/rest/services/Enduring_Parks_Nov/FeatureServer/0/query";
const map = L.map("map", { scrollWheelZoom: true }).setView([23.6, -102.5], 5);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
}).addTo(map);

let boundaryLayer = null;
let landmarkLayer = null;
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

let mapIndexPromise = null;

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

async function loadLandmarks(wdpaid) {
  if (landmarkLayer) {
    map.removeLayer(landmarkLayer);
    landmarkLayer = null;
  }
  if (typeof omnivore === "undefined") return 0;

  let source = null;
  try {
    const index = await getMapIndex();
    const mapEntry = index[String(wdpaid)];
    source = mapEntry && (mapEntry.regionalKml || mapEntry.kml);
  } catch (error) {
    console.error("Google My Maps index could not be loaded:", error);
    return 0;
  }
  if (!source) return 0;

  return new Promise(resolve => {
    const layer = omnivore.kml(source);
    landmarkLayer = layer;
    layer.on("ready", () => {
      let count = 0;
      layer.eachLayer(featureLayer => {
        const feature = featureLayer.feature;
        if (!feature || !feature.geometry) {
          layer.removeLayer(featureLayer);
          return;
        }
        const geometryType = feature.geometry.type;
        const properties = feature.properties || {};
        const featureWdpaid = properties.WDPAID || properties.wdpaid;
        // KML exports can contain boundaries for several protected areas.
        // Keep only non-point geometries explicitly tagged for this map's WDPAID.
        if (geometryType !== "Point" && featureWdpaid !== undefined &&
            String(featureWdpaid).trim() !== "" && Number(featureWdpaid) !== Number(wdpaid) &&
            !(Array.isArray((index[String(wdpaid)] || {}).regionalPolygonWdpaids) &&
              (index[String(wdpaid)] || {}).regionalPolygonWdpaids.map(Number).includes(Number(featureWdpaid)))) {
          layer.removeLayer(featureLayer);
          return;
        }
        count += 1;
        // Google My Maps exports can specify a blank marker image. Replace it
        // with a visible Leaflet marker so imported point landmarks can be seen.
        if (geometryType === "Point" && typeof featureLayer.setIcon === "function") {
          featureLayer.setIcon(L.divIcon({
            className: "landmark-marker-icon",
            html: "",
            iconSize: [16, 16],
            iconAnchor: [8, 8]
          }));
        }
        // Use a subtle overlay style so the ArcGIS protected-area boundary remains distinct.
        if (geometryType !== "Point" && typeof featureLayer.setStyle === "function") {
          featureLayer.setStyle({
            color: "#b66a1d",
            weight: 2,
            opacity: 0.9,
            fillColor: "#f3c67a",
            fillOpacity: 0.18
          });
        }
        const title = properties.name || properties.Name || "Google My Maps feature";
        const description = properties.description || "";
        const popup = "<strong>" + escapeHtml(title) + "</strong>" +
          (description ? "<div class='popup-description'>" + escapeHtml(description) + "</div>" : "");
        featureLayer.bindPopup(popup);
      });
      resolve(count);
    });
    layer.on("error", error => {
      console.error("Google My Maps KML could not be loaded:", error);
      resolve(0);
    });
    layer.addTo(map);
  });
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
    const landmarkCount = await loadLandmarks(wdpaid);
    const bounds = boundaryLayer.getBounds();
    // Keep the initial view focused on the selected protected area. Include
    // nearby point landmarks, but do not zoom out to unrelated distant features
    // that may be present in a regional Google My Maps export.
    if (landmarkLayer && bounds.isValid()) {
      const nearbyBounds = bounds.pad(0.5);
      landmarkLayer.eachLayer(featureLayer => {
        const feature = featureLayer.feature;
        if (feature && feature.geometry && feature.geometry.type === "Point" &&
            typeof featureLayer.getLatLng === "function") {
          const point = featureLayer.getLatLng();
          if (nearbyBounds.contains(point)) bounds.extend(point);
        }
      });
    }
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.12));

    const properties = geojson.features[0].properties || {};
    const name = properties.NAME || properties.name || properties.NAME_EN || properties.name_en || "";
    const landmarkText = landmarkCount
      ? " · " + landmarkCount + " Google My Maps feature(s)"
      : "";
    setStatus((name ? name + " · " : "") + "WDPAID " + wdpaid + " · " +
      geojson.features.length + " boundary feature(s)" + landmarkText + ".");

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