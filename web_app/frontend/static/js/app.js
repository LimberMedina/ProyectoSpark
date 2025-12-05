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
    Viva: "#95E1D3",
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
  distritosLayer: null,
  filters: {
    zona: null,
    compania: null,
    altitud_min: 0,
    altitud_max: 1000,
    bateria_min: 0,
    bateria_max: 100,
    lat_min: null,
    lat_max: null,
    lon_min: null,
    lon_max: null,
  },
  charts: {
    companias: null,
    zonas: null,
  },
  sidebarCollapsed: false,
};

// =================================
// INICIALIZACIÓN
// =================================

document.addEventListener("DOMContentLoaded", () => {
  initMap();
  initSocket();
  loadFiltersOptions();
  loadDistritos();
  loadDispositivos();
  setupEventListeners();
  initCharts();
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

        layer.bindPopup(`
                    <div class="popup-header">
                        <i class="fas fa-map-marker-alt"></i> Distrito Municipal ${distritId}
                    </div>
                    <div class="popup-item">
                        <span class="popup-label">ID:</span>
                        <span class="popup-value">${distritId}</span>
                    </div>
                    ${
                      props.dm_ext
                        ? `
                    <div class="popup-item">
                        <span class="popup-label">Nombre:</span>
                        <span class="popup-value">${props.dm_ext}</span>
                    </div>
                    `
                        : ""
                    }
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

    if (state.filters.lat_min) params.append("lat_min", state.filters.lat_min);
    if (state.filters.lat_max) params.append("lat_max", state.filters.lat_max);
    if (state.filters.lon_min) params.append("lon_min", state.filters.lon_min);
    if (state.filters.lon_max) params.append("lon_max", state.filters.lon_max);

    params.append("page_size", "50000");

    const response = await fetch(
      `${CONFIG.API_BASE_URL}/dispositivos?${params}`
    );
    const data = await response.json();

    // Limpiar marcadores anteriores
    state.markersLayer.clearLayers();

    // Agregar nuevos marcadores
    data.features.forEach((feature) => {
      const props = feature.properties;
      const coords = feature.geometry.coordinates;

      const color = CONFIG.MARKER_COLORS[props.compania] || "#999999";

      const marker = L.circleMarker([coords[1], coords[0]], {
        radius: 6,
        fillColor: color,
        color: "#fff",
        weight: 2,
        opacity: 1,
        fillOpacity: 0.8,
      });

      marker.bindPopup(createPopupContent(props));

      state.markersLayer.addLayer(marker);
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

function formatTimestamp(timestamp) {
  if (!timestamp) return "N/A";
  const date = new Date(timestamp);
  return date.toLocaleString("es-ES");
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
  document.getElementById("lat-min").value = "";
  document.getElementById("lat-max").value = "";
  document.getElementById("lon-min").value = "";
  document.getElementById("lon-max").value = "";

  document.getElementById("altitud-range-label").textContent = "0 - 1000";
  document.getElementById("bateria-range-label").textContent = "0 - 100";

  // Limpiar estado
  state.filters = {
    zona: null,
    compania: null,
    altitud_min: 0,
    altitud_max: 1000,
    bateria_min: 0,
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
