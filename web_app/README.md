# 🚀 Aplicación Web de Dispositivos en Tiempo Real

## 📋 Descripción

Aplicación web interactiva de Big Data que muestra dispositivos móviles en tiempo real sobre un mapa de Santa Cruz de la Sierra, con filtros avanzados, polígonos de distritos coloreados y actualización automática vía WebSocket.

---

## ✨ Características Principales

### 🗺️ **Mapa Interactivo**

- **Leaflet.js** con clustering de marcadores para rendimiento óptimo
- **12 distritos** de Santa Cruz mostrados como polígonos coloreados
- Marcadores coloreados por compañía telefónica
- Popups con información completa del dispositivo

### 🎛️ **Filtros Avanzados**

- ✅ **Zona/Distrito**: Selección de distritos específicos
- ✅ **Compañía**: Entel, Tigo, Viva, Otro
- ✅ **Altitud**: Rango de altura en metros
- ✅ **Batería**: Nivel de batería del dispositivo
- ✅ **Coordenadas**: Filtro por latitud/longitud

### 📊 **Dashboard en Tiempo Real**

- Estadísticas actualizadas cada 5 segundos vía WebSocket
- Gráficos interactivos (Chart.js):
  - Distribución por compañía (pie chart)
  - Top 5 zonas (bar chart)
- Métricas en vivo: total dispositivos, promedios de altitud, velocidad, batería

### 🏗️ **Arquitectura Modular**

```
web_app/
├── backend/              # Servidor Flask + API REST
│   ├── api/             # Endpoints REST
│   ├── services/        # Servicios (Database, WebSocket)
│   ├── models/          # Modelos de datos
│   ├── config.py        # Configuración
│   └── app.py           # Servidor principal
├── frontend/            # Interfaz web
│   ├── static/
│   │   ├── css/        # Estilos CSS
│   │   └── js/         # JavaScript (Leaflet, Socket.IO)
│   └── templates/       # HTML
└── data/                # GeoJSON de distritos
```

### ⚡ **Optimización Big Data**

- Paginación en backend (hasta 5000 registros por request)
- Clustering de marcadores en frontend (Leaflet.markercluster)
- Índices en PostgreSQL para queries rápidas
- Actualización asíncrona vía WebSocket

---

## 🛠️ Instalación

### Prerrequisitos

1. **Python 3.11+** instalado
2. **PostgreSQL 12+** corriendo con datos cargados (ejecutar `analisis_con_postgres.py` primero)
3. **Entorno virtual** `env_spark` activado

### Paso 1: Navegar a la carpeta

```bash
cd c:\UAGRM\SOPORTE\ProyectoSpark\web_app
```

### Paso 2: Instalar dependencias

```bash
# Activar entorno virtual
..\env_spark\Scripts\activate

# Instalar dependencias de la app web
pip install -r requirements.txt
```

### Paso 3: Verificar configuración

Asegúrate de que `config_postgres.py` en la raíz del proyecto tenga las credenciales correctas:

```python
POSTGRES_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'sparkSoporte',
    'user': 'tu_usuario',
    'password': 'tu_password'
}
```

---

## 🚀 Ejecución

### Método 1: Script Batch (Recomendado)

```bash
.\ejecutar_app.bat
```

### Método 2: Manual

```bash
# Activar entorno
..\env_spark\Scripts\activate

# Navegar al backend
cd backend

# Ejecutar servidor
python app.py
```

### Salida Esperada

```
============================================================
🚀 SERVIDOR DE DISPOSITIVOS EN TIEMPO REAL
============================================================
📊 Interfaz web: http://localhost:5000
🔌 WebSocket: ws://localhost:5000/socket.io/
📡 API REST: http://localhost:5000/api/
============================================================

🔄 Servicio de actualización en tiempo real iniciado (cada 5s)
 * Running on all addresses (0.0.0.0)
 * Running on http://127.0.0.1:5000
 * Running on http://192.168.1.X:5000
```

---

## 🌐 Uso de la Aplicación

### Interfaz Principal

1. **Abrir navegador**: http://localhost:5000
2. **Sidebar izquierdo**: Filtros y estadísticas
3. **Mapa principal**: Dispositivos y distritos
4. **Panel de info**: Leyenda de colores

### Aplicar Filtros

1. Seleccionar **zona** del dropdown
2. Marcar **compañías** deseadas
3. Ajustar sliders de **altitud** y **batería**
4. (Opcional) Ingresar coordenadas específicas
5. Click en **"Aplicar Filtros"**

### Navegación del Mapa

- **Zoom**: Scroll del mouse o botones +/-
- **Pan**: Arrastrar el mapa
- **Cluster**: Click en grupos de marcadores para expandir
- **Popup**: Click en marcador individual para ver detalles
- **Distrito**: Hover sobre polígono para info

### Tiempo Real

- Las **estadísticas** se actualizan automáticamente cada 5 segundos
- El **badge verde** indica conexión WebSocket activa
- La **hora** de última actualización se muestra en el navbar

---

## 📡 API REST

### Endpoints Disponibles

#### `GET /api/dispositivos`

Obtiene dispositivos con filtros.

**Query Params:**

- `zona`: string (opcional)
- `compania`: string (opcional)
- `altitud_min`, `altitud_max`: float (opcional)
- `bateria_min`, `bateria_max`: float (opcional)
- `lat_min`, `lat_max`, `lon_min`, `lon_max`: float (opcional)
- `page`: int (default 1)
- `page_size`: int (default 1000, max 5000)

**Response:**

```json
{
  "type": "FeatureCollection",
  "features": [...],
  "metadata": {
    "total": 10000,
    "page": 1,
    "page_size": 1000,
    "total_pages": 10
  }
}
```

#### `GET /api/estadisticas`

Estadísticas agregadas.

**Query Params:**

- `zona`: string (opcional)
- `compania`: string (opcional)

**Response:**

```json
{
  "total_dispositivos": 10000,
  "promedio_altitud": 425.67,
  "promedio_velocidad": 12.34,
  "promedio_bateria": 78.9,
  "distribucion_companias": {...},
  "distribucion_zonas": {...},
  "distribucion_altitud": {...}
}
```

#### `GET /api/zonas`

Lista de zonas disponibles.

**Response:**

```json
{
  "zonas": ["Centro-Este", "Centro-Oeste", ...]
}
```

#### `GET /api/companias`

Lista de compañías disponibles.

**Response:**

```json
{
  "companias": ["Entel", "Tigo", "Viva", "Otro/Sin señal"]
}
```

#### `GET /api/distritos`

GeoJSON con polígonos de distritos.

**Response:**

```json
{
  "type": "FeatureCollection",
  "features": [...]
}
```

#### `GET /api/health`

Health check.

**Response:**

```json
{
  "status": "ok",
  "service": "Dispositivos API",
  "version": "1.0.0"
}
```

---

## 🔌 WebSocket Events

### Eventos del Servidor → Cliente

#### `connect`

Cliente conectado exitosamente.

#### `disconnect`

Cliente desconectado.

#### `stats_update`

Actualización de estadísticas cada 5 segundos.

**Payload:**

```json
{
  "total_dispositivos": 10000,
  "promedio_altitud": 425.67,
  ...
}
```

#### `dispositivos_update`

Actualización de dispositivos (cuando cambian filtros).

**Payload:**

```json
{
  "type": "FeatureCollection",
  "features": [...]
}
```

### Eventos del Cliente → Servidor

#### `request_update`

Solicita actualización con filtros.

**Payload:**

```json
{
  "filters": {
    "zona": "Centro-Este",
    "compania": "Tigo"
  }
}
```

---

## 🎨 Personalización

### Colores de Compañías

Editar en `frontend/static/js/app.js`:

```javascript
const CONFIG = {
  MARKER_COLORS: {
    Entel: "#4ECDC4",
    Tigo: "#FF6B6B",
    Viva: "#95E1D3",
    "Otro/Sin señal": "#F38181",
  },
};
```

### Intervalo de Actualización

Editar en `backend/config.py`:

```python
REALTIME_UPDATE_INTERVAL = 5  # segundos
```

### Estilos CSS

Modificar `frontend/static/css/style.css` para cambiar diseño.

---

## 🐛 Solución de Problemas

### Error: "No module named 'flask_socketio'"

```bash
pip install Flask-SocketIO python-socketio eventlet
```

### Error: "could not connect to server" (PostgreSQL)

1. Verificar que PostgreSQL esté corriendo
2. Verificar credenciales en `config_postgres.py`
3. Ejecutar primero `analisis_con_postgres.py` para crear tablas

### Mapa no carga o muestra en blanco

1. Abrir consola del navegador (F12)
2. Verificar errores de red (tab Network)
3. Verificar que `/api/dispositivos` responda correctamente

### WebSocket no conecta

1. Verificar que el servidor Flask esté corriendo
2. Revisar firewall/antivirus (puerto 5000)
3. Probar en otro navegador

### Rendimiento lento con muchos marcadores

1. Reducir `page_size` en las requests
2. Habilitar clustering (ya está activado por defecto)
3. Aplicar filtros para reducir datos mostrados

---

## 📊 Optimizaciones Implementadas

### Backend

- ✅ Paginación con LIMIT/OFFSET
- ✅ Índices en PostgreSQL (zona, compania, timestamp)
- ✅ Connection pooling con SQLAlchemy
- ✅ Queries optimizadas con filtros combinados

### Frontend

- ✅ Leaflet.markercluster para agrupar marcadores
- ✅ Lazy loading de datos
- ✅ Actualización selectiva (solo estadísticas en tiempo real)
- ✅ Debouncing en sliders

### WebSocket

- ✅ Actualización solo de estadísticas (no de todos los marcadores)
- ✅ Threading para no bloquear el servidor
- ✅ Reconexión automática

---

## 🔐 Seguridad

### Producción

Para desplegar en producción:

1. **Cambiar SECRET_KEY**:

   ```python
   SECRET_KEY = os.environ.get('SECRET_KEY')
   ```

2. **Desactivar DEBUG**:

   ```python
   DEBUG = False
   ```

3. **Configurar CORS**:

   ```python
   CORS_ORIGINS = ['https://tu-dominio.com']
   ```

4. **Usar HTTPS** y **wss://** para WebSocket

5. **Variables de entorno** para credenciales:
   ```bash
   export DB_PASSWORD=tu_password
   ```

---

## 📈 Próximas Mejoras

- [ ] Autenticación de usuarios (JWT)
- [ ] Exportar datos filtrados (CSV, Excel)
- [ ] Heatmap de densidad
- [ ] Rutas/trayectorias de dispositivos
- [ ] Alertas personalizadas (batería baja, zonas específicas)
- [ ] Dashboard administrativo
- [ ] Modo oscuro
- [ ] PWA (Progressive Web App)
- [ ] Caché de datos con Redis

---

## 📄 Estructura de Archivos

```
web_app/
├── backend/
│   ├── __init__.py
│   ├── app.py                    # Servidor Flask principal
│   ├── config.py                 # Configuración
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py             # Endpoints REST
│   ├── models/
│   │   ├── __init__.py
│   │   └── dispositivo.py        # Modelos de datos
│   └── services/
│       ├── __init__.py
│       ├── database_service.py   # Servicio PostgreSQL
│       └── realtime_service.py   # Servicio WebSocket
├── frontend/
│   ├── static/
│   │   ├── css/
│   │   │   └── style.css         # Estilos personalizados
│   │   └── js/
│   │       └── app.js            # Lógica frontend
│   └── templates/
│       └── index.html            # Página principal
├── data/
│   └── distritos_santa_cruz.geojson  # Polígonos de distritos
├── ejecutar_app.bat              # Script de ejecución
├── requirements.txt              # Dependencias
└── README.md                     # Este archivo
```

---

## 👨‍💻 Desarrollo

### Agregar Nuevo Filtro

1. **Backend** (`backend/services/database_service.py`):

   ```python
   def get_dispositivos(self, nuevo_filtro=None):
       if nuevo_filtro:
           query += " AND campo = %s"
           params.append(nuevo_filtro)
   ```

2. **API** (`backend/api/routes.py`):

   ```python
   nuevo_filtro = request.args.get('nuevo_filtro')
   ```

3. **Frontend HTML** (`frontend/templates/index.html`):

   ```html
   <input type="text" id="nuevo-filtro" />
   ```

4. **Frontend JS** (`frontend/static/js/app.js`):
   ```javascript
   state.filters.nuevo_filtro = document.getElementById("nuevo-filtro").value;
   ```

---

## 📚 Tecnologías Utilizadas

- **Backend**: Python 3.11, Flask, Flask-SocketIO, SQLAlchemy, psycopg2
- **Frontend**: HTML5, CSS3, JavaScript (ES6+), Bootstrap 5
- **Mapas**: Leaflet.js, Leaflet.markercluster
- **Gráficos**: Chart.js
- **Tiempo Real**: Socket.IO, WebSocket
- **Base de Datos**: PostgreSQL
- **Formato de Datos**: GeoJSON

---

## 🎉 ¡Listo para Producción!

Esta aplicación está optimizada para manejar **Big Data** de forma eficiente con:

- ✅ Arquitectura modular y escalable
- ✅ Filtros avanzados y en tiempo real
- ✅ Interfaz moderna y responsive
- ✅ Rendimiento optimizado para 10K+ registros
- ✅ Documentación completa

**Disfruta tu aplicación de dispositivos en tiempo real! 🚀**
