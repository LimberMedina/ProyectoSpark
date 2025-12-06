// =================================
// CONFIGURACIÓN GLOBAL
// =================================

const CONFIG = {
  API_BASE_URL: window.location.origin + "/api",
  SOCKET_URL: window.location.origin,
  DEFAULT_CENTER: [-17.785, -63.182], // Santa Cruz centro
  DEFAULT_ZOOM: 12,
  MARKER_COLORS: {
    Entel: "#4ECDC4",
    Tigo: "#FF6B6B",
    Viva: "#FFD93D",
    "Otro/Sin señal": "#F38181",
  },
};

// =================================
// ESTADO GLOBAL
// =================================

const state = {
  map: null,
  socket: null,
  markersLayer: null,
  markersLayerNoClustering: null, // Capa sin clustering
  distritosLayer: null,
  municipiosLayer: null,
  useClustering: true, // Estado del clustering
  filters: {
    zona: null,
    compania: null,
    altitud_min: 0,
    altitud_max: 1000,
    bateria_min: 0,
    bateria_max: 100,
    signal_min: -120,
    signal_max: 0,
    lat_min: null,
    lat_max: null,
    lon_min: null,
    lon_max: null,
  },
  charts: {
    companias: null,
    zonas: null,
    distritos: null,
  },
  sidebarCollapsed: false,
  visualizationMetric: "compania", // Métrica actual para colorear marcadores
};

// =================================
// INICIALIZACIÓN
// =================================

document.addEventListener("DOMContentLoaded", () => {
  initMap();
  initSocket();
  loadFiltersOptions();
  loadDistritos();
  loadMunicipios();
  loadDispositivos();
  setupEventListeners();
  initCharts();
  updateVisualizationLegend("compania"); // Inicializar leyenda por defecto
});

// =================================
// MAPA LEAFLET
// =================================

function initMap() {
  state.map = L.map("map").setView(CONFIG.DEFAULT_CENTER, CONFIG.DEFAULT_ZOOM);

  // Capa base
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "© OpenStreetMap contributors",
    maxZoom: 19,
  }).addTo(state.map);

  // Inicializar cluster de marcadores
  state.markersLayer = L.markerClusterGroup({
    chunkedLoading: true,
    maxClusterRadius: 50,
    spiderfyOnMaxZoom: true,
    showCoverageOnHover: false,
    zoomToBoundsOnClick: true,
  });

  // Inicializar capa sin clustering
  state.markersLayerNoClustering = L.layerGroup();

  // Agregar la capa con clustering por defecto
  state.map.addLayer(state.markersLayer);

  console.log("✅ Mapa inicializado");
}

// =================================
// CARGAR DISTRITOS (POLÍGONOS)
// =================================

async function loadDistritos() {
  try {
    const response = await fetch(`${CONFIG.API_BASE_URL}/distritos`);
    const geojson = await response.json();

    // Colores para los distritos
    const colors = [
      "#FF6B6B",
      "#4ECDC4",
      "#45B7D1",
      "#FFA07A",
      "#98D8C8",
      "#F7DC6F",
      "#BB8FCE",
      "#85C1E2",
      "#F8B739",
      "#52B788",
      "#E74C3C",
      "#3498DB",
      "#9B59B6",
      "#1ABC9C",
      "#F39C12",
    ];

    state.distritosLayer = L.geoJSON(geojson, {
      style: (feature) => {
        const colorIndex =
          (feature.properties.id || feature.properties.dm_id || 0) %
          colors.length;
        return {
          fillColor: colors[colorIndex],
          weight: 2,
          opacity: 1,
          color: "white",
          fillOpacity: 0.3,
        };
      },
      onEachFeature: (feature, layer) => {
        const props = feature.properties;
        const distritId = props.dm_id || props.id || "N/A";
        const nombreDistrito =
          distritId !== "N/A" ? getDistritoNombre(distritId) : "Sin nombre";

        layer.bindPopup(`
                    <div class="popup-header">
                        <i class="fas fa-map-marker-alt"></i> ${nombreDistrito}
                    </div>
                    <div class="popup-item">
                        <span class="popup-label">Distrito Municipal:</span>
                        <span class="popup-value"><strong>${distritId}</strong></span>
                    </div>
                    <div class="popup-item">
                        <span class="popup-label">Nombre:</span>
                        <span class="popup-value"><strong>${nombreDistrito}</strong></span>
                    </div>
                `);

        layer.on("mouseover", function () {
          this.setStyle({
            fillOpacity: 0.6,
            weight: 3,
          });
        });

        layer.on("mouseout", function () {
          this.setStyle({
            fillOpacity: 0.3,
            weight: 2,
          });
        });
      },
    }).addTo(state.map);

    console.log("✅ Distritos cargados:", geojson.features.length);
  } catch (error) {
    console.error("❌ Error cargando distritos:", error);
  }
}

// =================================
// CARGAR MUNICIPIOS (POLÍGONOS)
// =================================

async function loadMunicipios() {
  try {
    const response = await fetch(`${CONFIG.API_BASE_URL}/municipios`);
    const geojson = await response.json();

    // Colores para los municipios (tonos verdes)
    const colors = [
      "#90EE90",
      "#32CD32",
      "#228B22",
      "#006400",
      "#9ACD32",
      "#6B8E23",
      "#556B2F",
      "#66CDAA",
      "#8FBC8F",
      "#20B2AA",
      "#3CB371",
      "#2E8B57",
      "#00FA9A",
      "#00FF7F",
      "#7FFF00",
    ];

    state.municipiosLayer = L.geoJSON(geojson, {
      style: (feature) => {
        const colorIndex = Math.floor(Math.random() * colors.length);
        return {
          fillColor: colors[colorIndex],
          weight: 2,
          opacity: 1,
          color: "white",
          fillOpacity: 0.4,
        };
      },
      onEachFeature: (feature, layer) => {
        const props = feature.properties;
        const nombreMunicipio = props.NOM_MUN || "Sin nombre";
        const codigo = props.CODIGO || "N/A";
        const departamento = props.NOM_DEP || "N/A";
        const provincia = props.NOM_PROV || "N/A";
        const poblacion = props.pob2012 || "N/A";
        const area = props.area_km2 || "N/A";

        layer.bindPopup(`
          <div class="popup-header">
            <i class="fas fa-city"></i> ${nombreMunicipio}
          </div>
          <div class="popup-item">
            <span class="popup-label">Código:</span>
            <span class="popup-value"><strong>${codigo}</strong></span>
          </div>
          <div class="popup-item">
            <span class="popup-label">Departamento:</span>
            <span class="popup-value"><strong>${departamento}</strong></span>
          </div>
          <div class="popup-item">
            <span class="popup-label">Provincia:</span>
            <span class="popup-value"><strong>${provincia}</strong></span>
          </div>
          <div class="popup-item">
            <span class="popup-label">Población (2012):</span>
            <span class="popup-value"><strong>${poblacion}</strong></span>
          </div>
          <div class="popup-item">
            <span class="popup-label">Área:</span>
            <span class="popup-value"><strong>${area} km²</strong></span>
          </div>
        `);

        layer.on("mouseover", function () {
          this.setStyle({
            fillOpacity: 0.7,
            weight: 3,
          });
        });

        layer.on("mouseout", function () {
          this.setStyle({
            fillOpacity: 0.4,
            weight: 2,
          });
        });
      },
    });
    // NO agregar al mapa por defecto
    // .addTo(state.map);

    console.log("✅ Municipios cargados:", geojson.features.length);
  } catch (error) {
    console.error("❌ Error cargando municipios:", error);
  }
}

// =================================
// CARGAR DISPOSITIVOS
// =================================

async function loadDispositivos() {
  showLoading(true);

  try {
    const params = new URLSearchParams();

    // Aplicar filtros
    if (state.filters.zona) params.append("zona", state.filters.zona);
    if (state.filters.compania)
      params.append("compania", state.filters.compania);

    if (state.filters.altitud_min > 0)
      params.append("altitud_min", state.filters.altitud_min);
    if (state.filters.altitud_max < 1000)
      params.append("altitud_max", state.filters.altitud_max);

    if (state.filters.bateria_min > 0)
      params.append("bateria_min", state.filters.bateria_min);
    if (state.filters.bateria_max < 100)
      params.append("bateria_max", state.filters.bateria_max);

    if (state.filters.signal_min > -120)
      params.append("signal_min", state.filters.signal_min);
    if (state.filters.signal_max < 0)
      params.append("signal_max", state.filters.signal_max);

    if (state.filters.lat_min) params.append("lat_min", state.filters.lat_min);
    if (state.filters.lat_max) params.append("lat_max", state.filters.lat_max);
    if (state.filters.lon_min) params.append("lon_min", state.filters.lon_min);
    if (state.filters.lon_max) params.append("lon_max", state.filters.lon_max);

    params.append("page_size", "50000");

    const response = await fetch(
      `${CONFIG.API_BASE_URL}/dispositivos?${params}`
    );
    const data = await response.json();

    // Limpiar marcadores anteriores de ambas capas
    state.markersLayer.clearLayers();
    state.markersLayerNoClustering.clearLayers();

    // Agregar nuevos marcadores a ambas capas
    data.features.forEach((feature, index) => {
      const props = feature.properties;
      const coords = feature.geometry.coordinates;

      // Debug: Log detallado de los primeros 3 dispositivos
      if (index < 3) {
        console.log(`\n=== Dispositivo ${index + 1} ===`);
        console.log("ID:", props.id);
        console.log("Device Name:", props.device_name);
        console.log("Signal:", props.signal, "| Type:", typeof props.signal);
        console.log("Battery:", props.battery_level);
        console.log("Altitude:", props.altitude);
        console.log("Compañía:", props.compania);
        console.log("Props completas:", props);
      }

      // Obtener color según la métrica seleccionada
      const color = getMarkerColorByMetric(props, state.visualizationMetric);

      if (index === 0) {
        console.log("\n🎨 Métrica seleccionada:", state.visualizationMetric);
        console.log("🎨 Color calculado:", color);
      }

      const marker = L.circleMarker([coords[1], coords[0]], {
        radius: 6,
        fillColor: color,
        color: "#fff",
        weight: 2,
        opacity: 1,
        fillOpacity: 0.8,
      });

      marker.bindPopup(createPopupContent(props));

      // Agregar a ambas capas
      state.markersLayer.addLayer(marker);
      state.markersLayerNoClustering.addLayer(
        marker.clone
          ? marker.clone()
          : L.circleMarker([coords[1], coords[0]], {
              radius: 6,
              fillColor: color,
              color: "#fff",
              weight: 2,
              opacity: 1,
              fillOpacity: 0.8,
            }).bindPopup(createPopupContent(props))
      );
    });

    console.log("✅ Dispositivos cargados:", data.features.length);
    updateLastUpdate();
  } catch (error) {
    console.error("❌ Error cargando dispositivos:", error);
    showError("Error cargando dispositivos");
  } finally {
    showLoading(false);
  }
}

// =================================
// CREAR CONTENIDO DEL POPUP
// =================================

function getDistritoNombre(distritoId) {
  const distritosNombres = {
    1: "Pirai",
    2: "Norte",
    3: "Estación",
    4: "Pari",
    5: "Norte",
    6: "Pampa de la Isla",
    7: "Villa 1ro de Mayo",
    8: "Plan 3000",
    9: "Palmasola",
    10: "El Bajío",
    11: "Central",
    12: "Nuevo Palmar",
    13: "Viru Viru",
    14: "El Dorado",
    15: "Guapilo",
    16: "Palmar del Oratorio",
  };
  return distritosNombres[distritoId] || `Distrito ${distritoId}`;
}

function createPopupContent(props) {
  const batteryIcon = getBatteryIcon(props.battery_level);
  const velocityIcon = getVelocityIcon(props.speed);
  const altitudeIcon = getAltitudeIcon(props.altitude);

  return `
        <div class="popup-header">
            <i class="fas fa-mobile-alt"></i> <strong>${
              props.device_name || "Dispositivo Desconocido"
            }</strong>
        </div>
        
        <div class="popup-section">
            <div class="popup-section-title">
                <i class="fas fa-sim-card"></i> Información de Red
            </div>
            <div class="popup-item">
                <span class="popup-label">ID Dispositivo:</span>
                <span class="popup-value"><strong>#${props.id}</strong></span>
            </div>
            <div class="popup-item">
                <span class="popup-label">Compañía:</span>
                <span class="popup-value"><span class="badge badge-${
                  props.compania?.toLowerCase() || "otro"
                }">${props.compania || "Desconocida"}</span></span>
            </div>
            <div class="popup-item">
                <span class="popup-label">Operador SIM:</span>
                <span class="popup-value">${props.sim_operator || "N/A"}</span>
            </div>
            <div class="popup-item">
                <span class="popup-label">Tipo de Red:</span>
                <span class="popup-value">${props.network_type || "N/A"}</span>
            </div>
        </div>

        <div class="popup-section">
            <div class="popup-section-title">
                <i class="fas fa-map-marked-alt"></i> Ubicación
            </div>
            <div class="popup-item">
                <span class="popup-label">Zona:</span>
                <span class="popup-value"><strong>${
                  props.zona || "Desconocida"
                }</strong></span>
            </div>
            <div class="popup-item">
                <span class="popup-label">Distrito:</span>
                <span class="popup-value"><strong>${
                  props.distrito_nombre || "Sin distrito"
                }</strong></span>
            </div>
            <div class="popup-item">
                <span class="popup-label">Municipio:</span>
                <span class="popup-value"><strong>${
                  props.municipio_nombre || "Sin municipio"
                }</strong></span>
            </div>
            <div class="popup-item">
                <span class="popup-label">Latitud:</span>
                <span class="popup-value">${
                  props.latitude ? props.latitude.toFixed(6) : "0.000000"
                }°</span>
            </div>
            <div class="popup-item">
                <span class="popup-label">Longitud:</span>
                <span class="popup-value">${
                  props.longitude ? props.longitude.toFixed(6) : "0.000000"
                }°</span>
            </div>
            <div class="popup-item">
                <span class="popup-label">Altitud:</span>
                <span class="popup-value">${altitudeIcon} ${
    props.altitude ? props.altitude.toFixed(2) : "0.00"
  } m <small>(${props.categoria_altitud || "N/A"})</small></span>
            </div>
        </div>

        <div class="popup-section">
            <div class="popup-section-title">
                <i class="fas fa-tachometer-alt"></i> Métricas
            </div>
            <div class="popup-item">
                <span class="popup-label">Velocidad:</span>
                <span class="popup-value">${velocityIcon} ${
    props.speed ? props.speed.toFixed(2) : "0.00"
  } km/h <small>(${props.categoria_velocidad || "N/A"})</small></span>
            </div>
            <div class="popup-item">
                <span class="popup-label">Batería:</span>
                <span class="popup-value">${batteryIcon} ${
    props.battery_level ? props.battery_level.toFixed(0) + "%" : "N/A"
  }</span>
            </div>
            <div class="popup-item">
                <span class="popup-label">Señal:</span>
                <span class="popup-value">${getSignalIcon(props.signal)} ${
    props.signal !== null && props.signal !== undefined
      ? props.signal + " dBm"
      : "N/A"
  }</span>
            </div>
        </div>

        <div class="popup-section">
            <div class="popup-section-title">
                <i class="fas fa-clock"></i> Timestamp
            </div>
            <div class="popup-item">
                <span class="popup-label">Fecha y Hora:</span>
                <span class="popup-value">${formatTimestamp(
                  props.timestamp
                )}</span>
            </div>
        </div>
    `;
}

function getBatteryIcon(level) {
  if (!level) return '<i class="fas fa-battery-empty"></i>';
  if (level < 20) return '<i class="fas fa-battery-empty text-danger"></i>';
  if (level < 40) return '<i class="fas fa-battery-quarter text-warning"></i>';
  if (level < 60) return '<i class="fas fa-battery-half text-info"></i>';
  if (level < 80)
    return '<i class="fas fa-battery-three-quarters text-success"></i>';
  return '<i class="fas fa-battery-full text-success"></i>';
}

function getVelocityIcon(speed) {
  if (!speed || speed < 10)
    return '<i class="fas fa-stop-circle text-secondary"></i>';
  if (speed < 50) return '<i class="fas fa-walking text-info"></i>';
  if (speed < 100) return '<i class="fas fa-car text-primary"></i>';
  return '<i class="fas fa-rocket text-danger"></i>';
}

function getAltitudeIcon(altitude) {
  if (!altitude || altitude < 380)
    return '<i class="fas fa-arrow-down text-info"></i>';
  if (altitude < 450) return '<i class="fas fa-minus text-warning"></i>';
  return '<i class="fas fa-arrow-up text-danger"></i>';
}

function getSignalIcon(signal) {
  if (signal === null || signal === undefined)
    return '<i class="fas fa-signal text-secondary"></i>';
  // Señal en dBm: valores más altos (menos negativos) = mejor señal
  if (signal >= -70) return '<i class="fas fa-signal text-success"></i>'; // Excelente
  if (signal >= -85) return '<i class="fas fa-signal text-info"></i>'; // Buena
  if (signal >= -100) return '<i class="fas fa-signal text-warning"></i>'; // Regular
  return '<i class="fas fa-signal text-danger"></i>'; // Mala
}

function formatTimestamp(timestamp) {
  if (!timestamp) return "N/A";
  const date = new Date(timestamp);
  return date.toLocaleString("es-ES");
}

// =================================
// COLORACIÓN POR MÉTRICAS,MODAL DE FILTROS LEYENDA
// =================================

function getMarkerColorByMetric(props, metric) {
  switch (metric) {
    case "compania":
      return CONFIG.MARKER_COLORS[props.compania] || "#999999";

    case "signal":
      const signal = props.signal;
      console.log(
        `🔍 Signal metric - value: ${signal}, type: ${typeof signal}`
      );
      if (signal === null || signal === undefined) return "#999999";
      if (signal >= -70) return "#28a745"; // Verde - Excelente
      if (signal >= -85) return "#17a2b8"; // Azul - Buena
      if (signal >= -100) return "#ffc107"; // Amarillo - Regular
      return "#dc3545"; // Rojo - Mala

    case "altitude":
      const altitude = props.altitude;
      if (!altitude) return "#999999";
      if (altitude < 380) return "#17a2b8"; // Azul - Baja
      if (altitude < 450) return "#ffc107"; // Amarillo - Media
      return "#dc3545"; // Rojo - Alta

    case "battery":
      const battery = props.battery_level;
      if (battery === null || battery === undefined) return "#999999";
      if (battery >= 80) return "#28a745"; // Verde - Alta
      if (battery >= 50) return "#17a2b8"; // Azul - Media
      if (battery >= 20) return "#ffc107"; // Amarillo - Baja
      return "#dc3545"; // Rojo - Crítica

    case "speed":
      const speed = props.speed;
      if (!speed || speed < 10) return "#6c757d"; // Gris - Estático
      if (speed < 50) return "#17a2b8"; // Azul - Lento
      if (speed < 100) return "#ffc107"; // Amarillo - Medio
      return "#dc3545"; // Rojo - Rápido

    case "zona":
      const zonaColors = {
        Centro: "#4ECDC4",
        Norte: "#FF6B6B",
        Oeste: "#95E1D3",
        "Sud Este": "#F38181",
        "Sud Oeste": "#FFE66D",
        "Plan 3000": "#A8E6CF",
        Otro: "#999999",
      };
      return zonaColors[props.zona] || "#999999";

    default:
      return CONFIG.MARKER_COLORS[props.compania] || "#999999";
  }
}

function updateVisualizationLegend(metric) {
  const legendContainer = document.getElementById("visualization-legend");
  let legendHTML = '<div class="legend-title">Leyenda</div>';

  switch (metric) {
    case "compania":
      legendHTML += `
        <div class="legend-item"><span class="legend-color" style="background: #4ECDC4"></span> Entel</div>
        <div class="legend-item"><span class="legend-color" style="background: #FF6B6B"></span> Tigo</div>
        <div class="legend-item"><span class="legend-color" style="background: #FFD93D"></span> Viva</div>
        <div class="legend-item"><span class="legend-color" style="background: #F38181"></span> Otro</div>
      `;
      break;

    case "signal":
      legendHTML += `
        <div class="legend-item"><span class="legend-color" style="background: #28a745"></span> Excelente (≥-70 dBm)</div>
        <div class="legend-item"><span class="legend-color" style="background: #17a2b8"></span> Buena (≥-85 dBm)</div>
        <div class="legend-item"><span class="legend-color" style="background: #ffc107"></span> Regular (≥-100 dBm)</div>
        <div class="legend-item"><span class="legend-color" style="background: #dc3545"></span> Mala (&lt;-100 dBm)</div>
      `;
      break;

    case "altitude":
      legendHTML += `
        <div class="legend-item"><span class="legend-color" style="background: #17a2b8"></span> Baja (&lt;380 m)</div>
        <div class="legend-item"><span class="legend-color" style="background: #ffc107"></span> Media (380-450 m)</div>
        <div class="legend-item"><span class="legend-color" style="background: #dc3545"></span> Alta (&gt;450 m)</div>
      `;
      break;

    case "battery":
      legendHTML += `
        <div class="legend-item"><span class="legend-color" style="background: #28a745"></span> Alta (≥80%)</div>
        <div class="legend-item"><span class="legend-color" style="background: #17a2b8"></span> Media (50-79%)</div>
        <div class="legend-item"><span class="legend-color" style="background: #ffc107"></span> Baja (20-49%)</div>
        <div class="legend-item"><span class="legend-color" style="background: #dc3545"></span> Crítica (&lt;20%)</div>
      `;
      break;

    case "speed":
      legendHTML += `
        <div class="legend-item"><span class="legend-color" style="background: #6c757d"></span> Estático (&lt;10 km/h)</div>
        <div class="legend-item"><span class="legend-color" style="background: #17a2b8"></span> Lento (10-50 km/h)</div>
        <div class="legend-item"><span class="legend-color" style="background: #ffc107"></span> Medio (50-100 km/h)</div>
        <div class="legend-item"><span class="legend-color" style="background: #dc3545"></span> Rápido (&gt;100 km/h)</div>
      `;
      break;

    case "zona":
      legendHTML += `
        <div class="legend-item"><span class="legend-color" style="background: #4ECDC4"></span> Centro</div>
        <div class="legend-item"><span class="legend-color" style="background: #FF6B6B"></span> Norte</div>
        <div class="legend-item"><span class="legend-color" style="background: #95E1D3"></span> Oeste</div>
        <div class="legend-item"><span class="legend-color" style="background: #F38181"></span> Sud Este</div>
        <div class="legend-item"><span class="legend-color" style="background: #FFE66D"></span> Sud Oeste</div>
        <div class="legend-item"><span class="legend-color" style="background: #A8E6CF"></span> Plan 3000</div>
      `;
      break;
  }

  legendContainer.innerHTML = legendHTML;
}

// =================================
// WEBSOCKET (TIEMPO REAL)
// =================================

function initSocket() {
  state.socket = io(CONFIG.SOCKET_URL);

  state.socket.on("connect", () => {
    console.log("✅ WebSocket conectado");
    updateConnectionStatus(true);
  });

  state.socket.on("disconnect", () => {
    console.log("⚠️ WebSocket desconectado");
    updateConnectionStatus(false);
  });

  state.socket.on("stats_update", (data) => {
    console.log("📊 Actualización de estadísticas recibida");
    updateStatsPanel(data);
    updateCharts(data);
    updateLastUpdate();
  });

  state.socket.on("dispositivos_update", (data) => {
    console.log("📍 Actualización de dispositivos recibida");
    // Opcional: recargar mapa automáticamente
    // loadDispositivos();
  });
}

function updateConnectionStatus(connected) {
  const badge = document.getElementById("connection-status");
  if (connected) {
    badge.innerHTML = '<i class="fas fa-circle pulse"></i> Conectado';
    badge.className = "badge bg-success me-2";
  } else {
    badge.innerHTML = '<i class="fas fa-circle"></i> Desconectado';
    badge.className = "badge bg-danger me-2";
  }
}

function updateLastUpdate() {
  const now = new Date();
  const timeStr = now.toLocaleTimeString("es-ES");
  document.getElementById(
    "last-update"
  ).textContent = `Última actualización: ${timeStr}`;
}

// =================================
// ESTADÍSTICAS
// =================================

async function loadStats() {
  try {
    const params = new URLSearchParams();
    if (state.filters.zona) params.append("zona", state.filters.zona);
    if (state.filters.compania)
      params.append("compania", state.filters.compania);

    const response = await fetch(
      `${CONFIG.API_BASE_URL}/estadisticas?${params}`
    );
    const data = await response.json();

    updateStatsPanel(data);
    updateCharts(data);
  } catch (error) {
    console.error("❌ Error cargando estadísticas:", error);
  }
}

function updateStatsPanel(data) {
  document.getElementById("stat-total").textContent = (
    data.total_dispositivos || 0
  ).toLocaleString();
  document.getElementById("stat-altitude").textContent =
    (data.promedio_altitud || 0).toFixed(2) + " m";
  document.getElementById("stat-speed").textContent =
    (data.promedio_velocidad || 0).toFixed(2) + " km/h";
  document.getElementById("stat-battery").textContent =
    (data.promedio_bateria || 0).toFixed(1) + "%";
}

// =================================
// GRÁFICOS
// =================================

function initCharts() {
  // Gráfico de compañías (pie)
  const ctxCompanias = document
    .getElementById("chart-companias")
    .getContext("2d");
  state.charts.companias = new Chart(ctxCompanias, {
    type: "doughnut",
    data: {
      labels: [],
      datasets: [
        {
          data: [],
          backgroundColor: [
            CONFIG.MARKER_COLORS["Entel"],
            CONFIG.MARKER_COLORS["Tigo"],
            CONFIG.MARKER_COLORS["Viva"],
            CONFIG.MARKER_COLORS["Otro/Sin señal"],
          ],
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      plugins: {
        legend: {
          position: "bottom",
        },
      },
    },
  });

  // Gráfico de zonas (bar)
  const ctxZonas = document.getElementById("chart-zonas").getContext("2d");
  state.charts.zonas = new Chart(ctxZonas, {
    type: "bar",
    data: {
      labels: [],
      datasets: [
        {
          label: "Dispositivos",
          data: [],
          backgroundColor: "rgba(13, 110, 253, 0.7)",
          borderColor: "rgba(13, 110, 253, 1)",
          borderWidth: 1,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      plugins: {
        legend: {
          display: false,
        },
      },
      scales: {
        y: {
          beginAtZero: true,
        },
      },
    },
  });

  // Gráfico de Distritos
  const ctxDistritos = document
    .getElementById("chart-distritos")
    .getContext("2d");
  state.charts.distritos = new Chart(ctxDistritos, {
    type: "bar",
    data: {
      labels: [],
      datasets: [
        {
          label: "Dispositivos",
          data: [],
          backgroundColor: "rgba(25, 135, 84, 0.7)",
          borderColor: "rgba(25, 135, 84, 1)",
          borderWidth: 1,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      plugins: {
        legend: {
          display: false,
        },
      },
      scales: {
        y: {
          beginAtZero: true,
        },
      },
    },
  });

  loadStats();
}

function updateCharts(data) {
  // Actualizar gráfico de compañías
  const companias = data.distribucion_companias;
  state.charts.companias.data.labels = Object.keys(companias);
  state.charts.companias.data.datasets[0].data = Object.values(companias);
  state.charts.companias.update();

  // Actualizar gráfico de zonas (top 5)
  const zonas = data.distribucion_zonas;
  const zonasArray = Object.entries(zonas)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5);

  state.charts.zonas.data.labels = zonasArray.map((z) => z[0]);
  state.charts.zonas.data.datasets[0].data = zonasArray.map((z) => z[1]);
  state.charts.zonas.update();

  // Actualizar gráfico de distritos (top 5)
  if (data.distribucion_distritos) {
    const distritos = data.distribucion_distritos;
    const distritosArray = Object.entries(distritos)
      .filter((d) => d[0] !== null && d[0] !== "null" && d[0] !== "None")
      .sort((a, b) => b[1] - a[1])
      .slice(0, 5);

    state.charts.distritos.data.labels = distritosArray.map((d) => d[0]); // Ya viene con formato "ID - Nombre"
    state.charts.distritos.data.datasets[0].data = distritosArray.map(
      (d) => d[1]
    );
    state.charts.distritos.update();
  }
}

// =================================
// FILTROS
// =================================

async function loadFiltersOptions() {
  try {
    // Cargar zonas
    const zonasResponse = await fetch(`${CONFIG.API_BASE_URL}/zonas`);
    const zonasData = await zonasResponse.json();

    const zonaSelect = document.getElementById("filter-zona");
    zonasData.zonas.forEach((zona) => {
      const option = document.createElement("option");
      option.value = zona;
      option.textContent = zona;
      zonaSelect.appendChild(option);
    });

    // Cargar compañías
    const companiasResponse = await fetch(`${CONFIG.API_BASE_URL}/companias`);
    const companiasData = await companiasResponse.json();

    const companiasContainer = document.getElementById("filter-companias");
    companiasData.companias.forEach((compania) => {
      const div = document.createElement("div");
      div.className = "form-check";
      div.innerHTML = `
                <input class="form-check-input compania-checkbox" type="checkbox" value="${compania}" id="compania-${compania}">
                <label class="form-check-label" for="compania-${compania}">
                    ${compania}
                </label>
            `;
      companiasContainer.appendChild(div);
    });

    console.log("✅ Opciones de filtros cargadas");
  } catch (error) {
    console.error("❌ Error cargando opciones de filtros:", error);
  }
}

// =================================
// EVENT LISTENERS
// =================================

function setupEventListeners() {
  // Aplicar filtros
  document
    .getElementById("apply-filters")
    .addEventListener("click", applyFilters);

  // Limpiar filtros
  document
    .getElementById("reset-filters")
    .addEventListener("click", resetFilters);

  // Toggle sidebar
  document
    .getElementById("toggle-sidebar")
    .addEventListener("click", toggleSidebar);

  // Sliders de altitud
  const altitudMin = document.getElementById("altitud-min");
  const altitudMax = document.getElementById("altitud-max");
  const altitudLabel = document.getElementById("altitud-range-label");

  altitudMin.addEventListener("input", () => {
    altitudLabel.textContent = `${altitudMin.value} - ${altitudMax.value}`;
  });

  altitudMax.addEventListener("input", () => {
    altitudLabel.textContent = `${altitudMin.value} - ${altitudMax.value}`;
  });

  // Sliders de batería
  const bateriaMin = document.getElementById("bateria-min");
  const bateriaMax = document.getElementById("bateria-max");
  const bateriaLabel = document.getElementById("bateria-range-label");

  bateriaMin.addEventListener("input", () => {
    bateriaLabel.textContent = `${bateriaMin.value} - ${bateriaMax.value}`;
  });

  bateriaMax.addEventListener("input", () => {
    bateriaLabel.textContent = `${bateriaMin.value} - ${bateriaMax.value}`;
  });

  // Sliders de señal
  const signalMin = document.getElementById("signal-min");
  const signalMax = document.getElementById("signal-max");
  const signalLabel = document.getElementById("signal-range-label");

  signalMin.addEventListener("input", () => {
    signalLabel.textContent = `${signalMin.value} - ${signalMax.value}`;
  });

  signalMax.addEventListener("input", () => {
    signalLabel.textContent = `${signalMin.value} - ${signalMax.value}`;
  });

  // Controles de capas
  document
    .getElementById("toggle-distritos")
    .addEventListener("change", toggleDistritosLayer);

  document
    .getElementById("toggle-municipios")
    .addEventListener("change", toggleMunicipiosLayer);

  document
    .getElementById("toggle-clustering")
    .addEventListener("change", toggleClusteringLayer);

  // Selector de métrica de visualización
  document
    .getElementById("visualization-metric")
    .addEventListener("change", onVisualizationMetricChange);
}

function onVisualizationMetricChange(e) {
  state.visualizationMetric = e.target.value;
  updateVisualizationLegend(state.visualizationMetric);
  loadDispositivos(); // Recargar dispositivos con nueva coloración
  console.log(
    "📊 Métrica de visualización cambiada a:",
    state.visualizationMetric
  );
}

function toggleDistritosLayer(e) {
  if (e.target.checked) {
    if (state.distritosLayer && !state.map.hasLayer(state.distritosLayer)) {
      state.distritosLayer.addTo(state.map);
    }
  } else {
    if (state.distritosLayer && state.map.hasLayer(state.distritosLayer)) {
      state.map.removeLayer(state.distritosLayer);
    }
  }
}

function toggleMunicipiosLayer(e) {
  if (e.target.checked) {
    if (state.municipiosLayer && !state.map.hasLayer(state.municipiosLayer)) {
      state.municipiosLayer.addTo(state.map);
    }
  } else {
    if (state.municipiosLayer && state.map.hasLayer(state.municipiosLayer)) {
      state.map.removeLayer(state.municipiosLayer);
    }
  }
}

function toggleClusteringLayer(e) {
  state.useClustering = e.target.checked;

  if (e.target.checked) {
    // Activar clustering: remover capa sin clustering y agregar capa con clustering
    if (state.map.hasLayer(state.markersLayerNoClustering)) {
      state.map.removeLayer(state.markersLayerNoClustering);
    }
    if (!state.map.hasLayer(state.markersLayer)) {
      state.map.addLayer(state.markersLayer);
    }
    console.log("✅ Clustering activado");
  } else {
    // Desactivar clustering: remover capa con clustering y agregar capa sin clustering
    if (state.map.hasLayer(state.markersLayer)) {
      state.map.removeLayer(state.markersLayer);
    }
    if (!state.map.hasLayer(state.markersLayerNoClustering)) {
      state.map.addLayer(state.markersLayerNoClustering);
    }
    console.log("✅ Clustering desactivado - Mostrando todos los puntos");
  }
}

function applyFilters() {
  // Zona
  state.filters.zona = document.getElementById("filter-zona").value || null;

  // Compañía (solo una seleccionada por simplicidad, puedes extender para múltiples)
  const companiaCheckboxes = document.querySelectorAll(
    ".compania-checkbox:checked"
  );
  state.filters.compania =
    companiaCheckboxes.length > 0 ? companiaCheckboxes[0].value : null;

  // Altitud
  state.filters.altitud_min = parseInt(
    document.getElementById("altitud-min").value
  );
  state.filters.altitud_max = parseInt(
    document.getElementById("altitud-max").value
  );

  // Batería
  state.filters.bateria_min = parseInt(
    document.getElementById("bateria-min").value
  );
  state.filters.bateria_max = parseInt(
    document.getElementById("bateria-max").value
  );

  // Señal
  state.filters.signal_min = parseInt(
    document.getElementById("signal-min").value
  );
  state.filters.signal_max = parseInt(
    document.getElementById("signal-max").value
  );

  // Coordenadas
  state.filters.lat_min =
    parseFloat(document.getElementById("lat-min").value) || null;
  state.filters.lat_max =
    parseFloat(document.getElementById("lat-max").value) || null;
  state.filters.lon_min =
    parseFloat(document.getElementById("lon-min").value) || null;
  state.filters.lon_max =
    parseFloat(document.getElementById("lon-max").value) || null;

  console.log("🔍 Filtros aplicados:", state.filters);

  loadDispositivos();
  loadStats();
}

function resetFilters() {
  // Limpiar UI
  document.getElementById("filter-zona").value = "";
  document
    .querySelectorAll(".compania-checkbox")
    .forEach((cb) => (cb.checked = false));
  document.getElementById("altitud-min").value = 0;
  document.getElementById("altitud-max").value = 1000;
  document.getElementById("bateria-min").value = 0;
  document.getElementById("bateria-max").value = 100;
  document.getElementById("signal-min").value = -120;
  document.getElementById("signal-max").value = 0;
  document.getElementById("lat-min").value = "";
  document.getElementById("lat-max").value = "";
  document.getElementById("lon-min").value = "";
  document.getElementById("lon-max").value = "";

  document.getElementById("altitud-range-label").textContent = "0 - 1000";
  document.getElementById("bateria-range-label").textContent = "0 - 100";
  document.getElementById("signal-range-label").textContent = "-120 - 0";

  // Limpiar estado
  state.filters = {
    zona: null,
    compania: null,
    altitud_min: 0,
    altitud_max: 1000,
    bateria_min: 0,
    bateria_max: 100,
    signal_min: -120,
    signal_max: 0,
    bateria_max: 100,
    lat_min: null,
    lat_max: null,
    lon_min: null,
    lon_max: null,
  };

  console.log("🔄 Filtros limpiados");

  loadDispositivos();
  loadStats();
}

function toggleSidebar() {
  const sidebar = document.getElementById("sidebar");
  const mapContainer = document.getElementById("map-container");
  const toggleBtn = document.getElementById("toggle-sidebar");

  state.sidebarCollapsed = !state.sidebarCollapsed;

  if (state.sidebarCollapsed) {
    sidebar.classList.add("collapsed");
    mapContainer.classList.add("expanded");
    toggleBtn.innerHTML = '<i class="fas fa-chevron-right"></i>';
  } else {
    sidebar.classList.remove("collapsed");
    mapContainer.classList.remove("expanded");
    toggleBtn.innerHTML = '<i class="fas fa-chevron-left"></i>';
  }

  // Invalidar tamaño del mapa después de la animación
  setTimeout(() => {
    state.map.invalidateSize();
  }, 300);
}

// =================================
// UTILIDADES
// =================================

function showLoading(show) {
  const overlay = document.getElementById("loading-overlay");
  if (show) {
    overlay.classList.add("active");
  } else {
    overlay.classList.remove("active");
  }
}

function showError(message) {
  // Puedes implementar un sistema de notificaciones más sofisticado
  console.error(message);
  alert(message);
}

// =================================
// EXPORTAR FUNCIONES (SI ES NECESARIO)
// =================================

window.appState = state;
window.reloadData = loadDispositivos;
