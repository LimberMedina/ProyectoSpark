"""
Servicio de inicialización de base de datos
Crea esquema en estrella y carga datos automáticamente
"""
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import requests
from datetime import datetime
from config import Config
import json
import os
from shapely.geometry import Point, shape
from services.geo_utils import GeoUtils


class DatabaseInitService:
    """Servicio para inicializar el esquema en estrella"""
    
    def __init__(self):
        self.config = Config()
        self.connection_params = {
            'host': self.config.POSTGRES_HOST,
            'port': self.config.POSTGRES_PORT,
            'database': self.config.POSTGRES_DB,
            'user': self.config.POSTGRES_USER,
            'password': self.config.POSTGRES_PASSWORD
        }
        self.geo_utils = GeoUtils()  # Inicializar utilidades geográficas
    
    def init_database(self):
        """Inicializa toda la base de datos: esquema, datos iniciales"""
        print("Inicializando base de datos PostgreSQL...")
        
        try:
            # 1. Crear esquema en estrella
            self._create_star_schema()
            print("Esquema en estrella creado")
            
            # 2. Cargar dimensiones geograficas (distritos y municipios)
            self._load_geographic_dimensions()
            print("Dimensiones geograficas cargadas")
            
            # 3. Cargar datos iniciales desde Supabase
            count = self._load_initial_data()
            print(f"{count} registros iniciales cargados")
            
            print("Base de datos inicializada correctamente")
            return True
            
        except Exception as e:
            print(f"Error inicializando base de datos: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _create_star_schema(self):
        """Crea el esquema en estrella optimizado"""
        
        conn = psycopg2.connect(**self.connection_params)
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        try:
            # ==================== DIMENSIÓN: DISPOSITIVO ====================
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS dim_dispositivo (
                    dispositivo_key SERIAL PRIMARY KEY,
                    device_name VARCHAR(100) UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE INDEX IF NOT EXISTS idx_dim_dispositivo_name 
                ON dim_dispositivo(device_name);
            """)
            
            # ==================== DIMENSIÓN: TIEMPO ====================
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS dim_tiempo (
                    tiempo_key SERIAL PRIMARY KEY,
                    fecha DATE NOT NULL,
                    anio SMALLINT NOT NULL,
                    mes SMALLINT NOT NULL,
                    dia SMALLINT NOT NULL,
                    hora SMALLINT NOT NULL,
                    minuto SMALLINT NOT NULL,
                    dia_semana SMALLINT NOT NULL,
                    trimestre SMALLINT NOT NULL,
                    UNIQUE(fecha, hora, minuto)
                );
                
                CREATE INDEX IF NOT EXISTS idx_dim_tiempo_fecha 
                ON dim_tiempo(fecha);
                
                CREATE INDEX IF NOT EXISTS idx_dim_tiempo_anio_mes 
                ON dim_tiempo(anio, mes);
            """)
            
            # ==================== DIMENSIÓN: DISTRITO ====================
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS dim_distrito (
                    distrito_key SERIAL PRIMARY KEY,
                    distrito_id INTEGER UNIQUE NOT NULL,
                    nombre VARCHAR(100) NOT NULL,
                    descripcion TEXT
                );
                
                CREATE INDEX IF NOT EXISTS idx_dim_distrito_id 
                ON dim_distrito(distrito_id);
            """)
            
            # ==================== DIMENSIÓN: MUNICIPIO ====================
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS dim_municipio (
                    municipio_key SERIAL PRIMARY KEY,
                    municipio_id VARCHAR(50) UNIQUE NOT NULL,
                    nombre VARCHAR(200) NOT NULL,
                    codigo VARCHAR(50),
                    departamento VARCHAR(100),
                    provincia VARCHAR(100)
                );
                
                CREATE INDEX IF NOT EXISTS idx_dim_municipio_id 
                ON dim_municipio(municipio_id);
            """)
            
            # ==================== DIMENSIÓN: COMPAÑÍA ====================
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS dim_compania (
                    compania_key SERIAL PRIMARY KEY,
                    compania VARCHAR(50) UNIQUE NOT NULL,
                    sim_operator VARCHAR(100)
                );
                
                CREATE INDEX IF NOT EXISTS idx_dim_compania_nombre 
                ON dim_compania(compania);
            """)
            
            # ==================== DIMENSIÓN: RED ====================
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS dim_red (
                    red_key SERIAL PRIMARY KEY,
                    network_type VARCHAR(20) UNIQUE NOT NULL
                );
                
                CREATE INDEX IF NOT EXISTS idx_dim_red_type 
                ON dim_red(network_type);
            """)
            
            # ==================== TABLA DE HECHOS: MEDICIONES ====================
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS fact_mediciones (
                    medicion_id BIGSERIAL PRIMARY KEY,
                    dispositivo_key INTEGER NOT NULL REFERENCES dim_dispositivo(dispositivo_key),
                    tiempo_key INTEGER NOT NULL REFERENCES dim_tiempo(tiempo_key),
                    compania_key INTEGER NOT NULL REFERENCES dim_compania(compania_key),
                    red_key INTEGER NOT NULL REFERENCES dim_red(red_key),
                    distrito_key INTEGER REFERENCES dim_distrito(distrito_key),
                    municipio_key INTEGER REFERENCES dim_municipio(municipio_key),
                    
                    -- Métricas (hechos)
                    latitude DECIMAL(10, 7) NOT NULL,
                    longitude DECIMAL(10, 7) NOT NULL,
                    altitude DECIMAL(8, 2) NOT NULL,
                    speed DECIMAL(8, 2) NOT NULL,
                    battery DECIMAL(5, 2),
                    signal INTEGER,
                    
                    -- Categorías calculadas
                    zona VARCHAR(50) NOT NULL,
                    categoria_altitud VARCHAR(20) NOT NULL,
                    categoria_velocidad VARCHAR(20) NOT NULL,
                    
                    -- Timestamp original para referencia
                    timestamp_original TIMESTAMP NOT NULL,
                    
                    -- Constraint para evitar duplicados
                    UNIQUE(dispositivo_key, timestamp_original)
                );
                
                -- Índices optimizados para consultas analíticas
                CREATE INDEX IF NOT EXISTS idx_fact_tiempo 
                ON fact_mediciones(tiempo_key);
                
                CREATE INDEX IF NOT EXISTS idx_fact_distrito 
                ON fact_mediciones(distrito_key);
                
                CREATE INDEX IF NOT EXISTS idx_fact_municipio 
                ON fact_mediciones(municipio_key);
                
                CREATE INDEX IF NOT EXISTS idx_fact_compania 
                ON fact_mediciones(compania_key);
                
                CREATE INDEX IF NOT EXISTS idx_fact_dispositivo 
                ON fact_mediciones(dispositivo_key);
                
                CREATE INDEX IF NOT EXISTS idx_fact_timestamp 
                ON fact_mediciones(timestamp_original DESC);
                
                -- Índice compuesto para consultas geoespaciales
                CREATE INDEX IF NOT EXISTS idx_fact_geo 
                ON fact_mediciones(latitude, longitude);
                
                -- Índice para consultas por rango de altitud
                CREATE INDEX IF NOT EXISTS idx_fact_altitude 
                ON fact_mediciones(altitude);
                
                -- Índice para consultas por batería
                CREATE INDEX IF NOT EXISTS idx_fact_battery 
                ON fact_mediciones(battery);
                
                -- Índice para zona
                CREATE INDEX IF NOT EXISTS idx_fact_zona 
                ON fact_mediciones(zona);
            """)
            
            # ==================== CARGAR DATOS BASE EN DIMENSIONES ====================
            
            # Compañías predefinidas
            companias = [
                ("Entel", "ENTEL - 736"),
                ("Tigo", "TIGO - 744"),
                ("Viva", "VIVA - 730"),
                ("Otro", "Desconocido")
            ]
            
            for compania, sim_op in companias:
                cursor.execute("""
                    INSERT INTO dim_compania (compania, sim_operator)
                    VALUES (%s, %s)
                    ON CONFLICT (compania) DO NOTHING
                """, (compania, sim_op))
            
            # Tipos de red predefinidos
            network_types = ["4G", "5G", "3G", "2G", "LTE", "WiFi", "Desconocido"]
            
            for net_type in network_types:
                cursor.execute("""
                    INSERT INTO dim_red (network_type)
                    VALUES (%s)
                    ON CONFLICT (network_type) DO NOTHING
                """, (net_type,))
            
            print("Esquema en estrella creado con exito")
            
        finally:
            cursor.close()
            conn.close()
    
    def _load_geographic_dimensions(self):
        """Carga las dimensiones geograficas: 16 distritos y 56 municipios, y carga los poligonos"""
        conn = psycopg2.connect(**self.connection_params)
        cursor = conn.cursor()
        
        try:
            print("Cargando dimension de distritos...")
            
            # Cargar 16 distritos de Santa Cruz de la Sierra
            distritos = [
                (1, "Pirai", "Distrito Municipal 1"),
                (2, "Norte", "Distrito Municipal 2"),
                (3, "Estacion", "Distrito Municipal 3"),
                (4, "Pari", "Distrito Municipal 4"),
                (5, "Norte", "Distrito Municipal 5"),
                (6, "Pampa de la Isla", "Distrito Municipal 6"),
                (7, "Villa 1ro de Mayo", "Distrito Municipal 7"),
                (8, "Plan 3000", "Distrito Municipal 8"),
                (9, "Palmasola", "Distrito Municipal 9"),
                (10, "El Bajio", "Distrito Municipal 10"),
                (11, "Central", "Distrito Municipal 11"),
                (12, "Nuevo Palmar", "Distrito Municipal 12"),
                (13, "Viru Viru", "Distrito Municipal 13"),
                (14, "El Dorado", "Distrito Municipal 14"),
                (15, "Guapilo", "Distrito Municipal 15"),
                (16, "Palmar del Oratorio", "Distrito Municipal 16")
            ]
            
            for distrito_id, nombre, descripcion in distritos:
                cursor.execute("""
                    INSERT INTO dim_distrito (distrito_id, nombre, descripcion)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (distrito_id) DO UPDATE 
                    SET nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion
                """, (distrito_id, nombre, descripcion))
            
            conn.commit()
            print(f"16 distritos cargados en dim_distrito")
            
            # Cargar municipios desde GeoJSON si existe
            print("Cargando dimension de municipios...")
            
            # Intentar múltiples ubicaciones del archivo GeoJSON
            posibles_rutas = [
                'c:\\UAGRM\\SOPORTE\\santa_cruz_municipios.geojson',
                os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                            'data', 'santa_cruz_municipios.geojson'),
                os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                            '..', 'santa_cruz_municipios.geojson')
            ]
            
            municipios_file = None
            for ruta in posibles_rutas:
                if os.path.exists(ruta):
                    municipios_file = ruta
                    break
            
            municipios_count = 0
            if municipios_file:
                print(f"Cargando desde: {municipios_file}")
                with open(municipios_file, 'r', encoding='utf-8') as f:
                    geojson = json.load(f)
                
                # Usar CODIGO como municipio_id (formato 070101)
                for feature in geojson['features']:
                    props = feature['properties']
                    codigo_completo = props.get('CODIGO', '')
                    nombre = props.get('NOM_MUN', 'Sin nombre')
                    departamento = props.get('NOM_DEP', 'Santa Cruz')
                    provincia = props.get('NOM_PROV', '')
                    
                    if codigo_completo:
                        cursor.execute("""
                            INSERT INTO dim_municipio (municipio_id, nombre, codigo, departamento, provincia)
                            VALUES (%s, %s, %s, %s, %s)
                            ON CONFLICT (municipio_id) DO UPDATE 
                            SET nombre = EXCLUDED.nombre, 
                                codigo = EXCLUDED.codigo,
                                departamento = EXCLUDED.departamento,
                                provincia = EXCLUDED.provincia
                        """, (codigo_completo, nombre, codigo_completo, departamento, provincia))
                        
                        municipios_count += 1
                
                conn.commit()
                print(f"{municipios_count} municipios cargados en dim_municipio")
            else:
                print(f"Advertencia: No se encontro archivo de municipios en {municipios_file}")
                print("Cargando 56 municipios de Santa Cruz...")
                
                # Cargar los 56 municipios del departamento de Santa Cruz
                municipios_santa_cruz = [
                    ("01", "Santa Cruz de la Sierra", "01", "Santa Cruz", "Andres Ibanez"),
                    ("02", "Cotoca", "02", "Santa Cruz", "Andres Ibanez"),
                    ("03", "Porongo", "03", "Santa Cruz", "Andres Ibanez"),
                    ("04", "La Guardia", "04", "Santa Cruz", "Andres Ibanez"),
                    ("05", "El Torno", "05", "Santa Cruz", "Andres Ibanez"),
                    ("06", "Warnes", "06", "Santa Cruz", "Warnes"),
                    ("07", "Montero", "07", "Santa Cruz", "Obispo Santiestevan"),
                    ("08", "General Saavedra", "08", "Santa Cruz", "Obispo Santiestevan"),
                    ("09", "Mineros", "09", "Santa Cruz", "Obispo Santiestevan"),
                    ("10", "Fernandez Alonso", "10", "Santa Cruz", "Obispo Santiestevan"),
                    ("11", "San Pedro", "11", "Santa Cruz", "Obispo Santiestevan"),
                    ("12", "Portachuelo", "12", "Santa Cruz", "Sara"),
                    ("13", "Santa Rosa del Sara", "13", "Santa Cruz", "Sara"),
                    ("14", "Colpa Belgica", "14", "Santa Cruz", "Sara"),
                    ("15", "Ayacucho", "15", "Santa Cruz", "Sara"),
                    ("16", "Buena Vista", "16", "Santa Cruz", "Ichilo"),
                    ("17", "San Carlos", "17", "Santa Cruz", "Ichilo"),
                    ("18", "Yapacani", "18", "Santa Cruz", "Ichilo"),
                    ("19", "San Julian", "19", "Santa Cruz", "Sara"),
                    ("20", "Cuatro Canadas", "20", "Santa Cruz", "Sara"),
                    ("21", "Pailon", "21", "Santa Cruz", "Chiquitos"),
                    ("22", "Robore", "22", "Santa Cruz", "Chiquitos"),
                    ("23", "San Jose de Chiquitos", "23", "Santa Cruz", "Chiquitos"),
                    ("24", "Puerto Suarez", "24", "Santa Cruz", "German Busch"),
                    ("25", "Puerto Quijarro", "25", "Santa Cruz", "German Busch"),
                    ("26", "El Carmen Rivero Torrez", "26", "Santa Cruz", "German Busch"),
                    ("27", "Charagua", "27", "Santa Cruz", "Cordillera"),
                    ("28", "Cabezas", "28", "Santa Cruz", "Cordillera"),
                    ("29", "Cuevo", "29", "Santa Cruz", "Cordillera"),
                    ("30", "Gutierrez", "30", "Santa Cruz", "Cordillera"),
                    ("31", "Lagunillas", "31", "Santa Cruz", "Cordillera"),
                    ("32", "Camiri", "32", "Santa Cruz", "Cordillera"),
                    ("33", "Boyuibe", "33", "Santa Cruz", "Cordillera"),
                    ("34", "Vallegrande", "34", "Santa Cruz", "Vallegrande"),
                    ("35", "Trigal", "35", "Santa Cruz", "Vallegrande"),
                    ("36", "Moro Moro", "36", "Santa Cruz", "Vallegrande"),
                    ("37", "Postrer Valle", "37", "Santa Cruz", "Vallegrande"),
                    ("38", "Pucara", "38", "Santa Cruz", "Vallegrande"),
                    ("39", "Samaipata", "39", "Santa Cruz", "Florida"),
                    ("40", "Pampa Grande", "40", "Santa Cruz", "Florida"),
                    ("41", "Mairana", "41", "Santa Cruz", "Florida"),
                    ("42", "Quirusillas", "42", "Santa Cruz", "Florida"),
                    ("43", "El Puente", "43", "Santa Cruz", "Florida"),
                    ("44", "Comarapa", "44", "Santa Cruz", "Manuel Maria Caballero"),
                    ("45", "Saipina", "45", "Santa Cruz", "Florida"),
                    ("46", "Concepcion", "46", "Santa Cruz", "Nuflo de Chavez"),
                    ("47", "San Javier", "47", "Santa Cruz", "Nuflo de Chavez"),
                    ("48", "San Ramon", "48", "Santa Cruz", "Nuflo de Chavez"),
                    ("49", "San Ignacio de Velasco", "49", "Santa Cruz", "Velasco"),
                    ("50", "San Miguel de Velasco", "50", "Santa Cruz", "Velasco"),
                    ("51", "San Rafael", "51", "Santa Cruz", "Velasco"),
                    ("52", "San Antonio del Lomerio", "52", "Santa Cruz", "Velasco"),
                    ("53", "Ascension de Guarayos", "53", "Santa Cruz", "Guarayos"),
                    ("54", "Urubicha", "54", "Santa Cruz", "Guarayos"),
                    ("55", "San Matias", "55", "Santa Cruz", "Angel Sandoval"),
                    ("56", "Okinawa Uno", "56", "Santa Cruz", "Warnes"),
                ]
                
                for municipio_id, nombre, codigo, departamento, provincia in municipios_santa_cruz:
                    cursor.execute("""
                        INSERT INTO dim_municipio (municipio_id, nombre, codigo, departamento, provincia)
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (municipio_id) DO NOTHING
                    """, (municipio_id, nombre, codigo, departamento, provincia))
                
                conn.commit()
                municipios_count = 56
                print(f"{municipios_count} municipios de Santa Cruz cargados")
            
            # Cargar polígonos en memoria para determinar distrito/municipio
            print("Polígonos geográficos ya cargados en GeoUtils")
            
        except Exception as e:
            conn.rollback()
            print(f"Error cargando dimensiones geograficas: {e}")
            import traceback
            traceback.print_exc()
            raise
        finally:
            cursor.close()
            conn.close()
    
    def _determinar_distrito_municipio(self, lat, lon, conn):
        """Determina el distrito y municipio basándose en coordenadas usando GeoUtils"""
        # Usar GeoUtils que ya tiene los polígonos cargados
        return self.geo_utils.determinar_distrito_municipio(lat, lon)
    
    def _load_initial_data(self):
        """Carga datos iniciales desde Supabase"""
        print("Descargando datos desde Supabase...")
        
        try:
            # Consultar Supabase
            url = f"{self.config.SUPABASE_URL}/rest/v1/locations"
            headers = {
                'apikey': self.config.SUPABASE_KEY,
                'Authorization': f'Bearer {self.config.SUPABASE_KEY}',
                'Content-Type': 'application/json'
            }
            
            params = {
                'select': '*',
                'order': 'id.desc',
                'limit': 50000  # Cargar primeros 50K registros
            }
            
            response = requests.get(url, headers=headers, params=params, timeout=60)
            response.raise_for_status()
            datos = response.json()
            
            if not datos:
                print("No hay datos en Supabase")
                return 0
            
            print(f"{len(datos):,} registros descargados, insertando en esquema estrella...")
            
            # Transformar e insertar
            count = self._insert_transformed_data(datos)
            
            return count
            
        except Exception as e:
            print(f"Error cargando datos iniciales: {e}")
            return 0
    
    def _insert_transformed_data(self, datos):
        """Inserta datos transformados en el esquema estrella"""
        
        conn = psycopg2.connect(**self.connection_params)
        cursor = conn.cursor()
        
        try:
            # Cargar cache de distritos y municipios
            self.geo_utils.cargar_cache_db(conn)
            
            inserted_count = 0
            
            for row in datos:
                try:
                    # Extraer y transformar datos
                    device_name = row.get('device_name', '')
                    latitude = float(row.get('latitude', 0))
                    longitude = float(row.get('longitude', 0))
                    altitude = float(row.get('altitude', 0))
                    speed = float(row.get('speed', 0))
                    battery = row.get('battery')
                    signal = row.get('signal')
                    sim_operator = row.get('sim_operator', '')
                    network_type = row.get('network_type', 'Desconocido')
                    
                    # Parsear timestamp
                    timestamp_str = row.get('timestamp') or row.get('created_at')
                    try:
                        timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                    except:
                        timestamp = datetime.now()
                    
                    # ========== TRANSFORMACIONES ==========
                    
                    # Determinar compañía
                    sim_lower = sim_operator.lower()
                    if 'entel' in sim_lower or '736' in sim_lower:
                        compania = 'Entel'
                    elif 'tigo' in sim_lower or '744' in sim_lower:
                        compania = 'Tigo'
                    elif 'viva' in sim_lower or '730' in sim_lower:
                        compania = 'Viva'
                    else:
                        compania = 'Otro'
                    
                    # Determinar zona
                    if -17.95 < latitude < -17.6 and -63.4 < longitude < -63.0:
                        if latitude > -17.75:
                            zona = "Centro" if longitude > -63.15 else "Oeste"
                        else:
                            zona = "Sud Este" if longitude > -63.15 else "Sud Oeste"
                    elif latitude > -17.6:
                        zona = "Norte"
                    elif latitude < -17.95:
                        zona = "Plan 3000"
                    else:
                        zona = "Otro"
                    
                    # Categoría de altitud
                    if altitude < 380:
                        categoria_altitud = "Baja"
                    elif altitude < 450:
                        categoria_altitud = "Media"
                    else:
                        categoria_altitud = "Alta"
                    
                    # Categoría de velocidad
                    if speed < 10:
                        categoria_velocidad = "Estático"
                    elif speed < 50:
                        categoria_velocidad = "Lento"
                    elif speed < 100:
                        categoria_velocidad = "Medio"
                    else:
                        categoria_velocidad = "Rápido"
                    
                    # Determinar distrito y municipio
                    distrito_key, municipio_key = self._determinar_distrito_municipio(latitude, longitude, conn)
                    
                    # ========== INSERTAR EN DIMENSIONES ==========
                    
                    # 1. dim_dispositivo
                    cursor.execute("""
                        INSERT INTO dim_dispositivo (device_name)
                        VALUES (%s)
                        ON CONFLICT (device_name) DO NOTHING
                        RETURNING dispositivo_key
                    """, (device_name,))
                    
                    result = cursor.fetchone()
                    if result:
                        dispositivo_key = result[0]
                    else:
                        cursor.execute(
                            "SELECT dispositivo_key FROM dim_dispositivo WHERE device_name = %s",
                            (device_name,)
                        )
                        dispositivo_key = cursor.fetchone()[0]
                    
                    # 2. dim_tiempo
                    cursor.execute("""
                        INSERT INTO dim_tiempo (fecha, anio, mes, dia, hora, minuto, dia_semana, trimestre)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (fecha, hora, minuto) DO NOTHING
                        RETURNING tiempo_key
                    """, (
                        timestamp.date(),
                        timestamp.year,
                        timestamp.month,
                        timestamp.day,
                        timestamp.hour,
                        timestamp.minute,
                        timestamp.weekday(),
                        (timestamp.month - 1) // 3 + 1
                    ))
                    
                    result = cursor.fetchone()
                    if result:
                        tiempo_key = result[0]
                    else:
                        cursor.execute("""
                            SELECT tiempo_key FROM dim_tiempo 
                            WHERE fecha = %s AND hora = %s AND minuto = %s
                        """, (timestamp.date(), timestamp.hour, timestamp.minute))
                        tiempo_key = cursor.fetchone()[0]
                    
                    # 3. dim_compania
                    cursor.execute("""
                        SELECT compania_key FROM dim_compania WHERE compania = %s
                    """, (compania,))
                    compania_key = cursor.fetchone()[0]
                    
                    # 4. dim_red
                    cursor.execute("""
                        INSERT INTO dim_red (network_type)
                        VALUES (%s)
                        ON CONFLICT (network_type) DO NOTHING
                        RETURNING red_key
                    """, (network_type,))
                    
                    result = cursor.fetchone()
                    if result:
                        red_key = result[0]
                    else:
                        cursor.execute(
                            "SELECT red_key FROM dim_red WHERE network_type = %s",
                            (network_type,)
                        )
                        red_key = cursor.fetchone()[0]
                    
                    # ========== INSERTAR EN TABLA DE HECHOS ==========
                    cursor.execute("""
                        INSERT INTO fact_mediciones (
                            dispositivo_key, tiempo_key, compania_key, red_key,
                            distrito_key, municipio_key,
                            latitude, longitude, altitude, speed, battery, signal,
                            zona, categoria_altitud, categoria_velocidad, timestamp_original
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (dispositivo_key, timestamp_original) DO NOTHING
                    """, (
                        dispositivo_key, tiempo_key, compania_key, red_key,
                        distrito_key, municipio_key,
                        latitude, longitude, altitude, speed, battery, signal,
                        zona, categoria_altitud, categoria_velocidad, timestamp
                    ))
                    
                    inserted_count += cursor.rowcount
                    
                except Exception as e:
                    print(f"Error procesando registro: {e}")
                    continue
            
            conn.commit()
            print(f"{inserted_count} registros insertados en esquema estrella")
            
            return inserted_count
            
        finally:
            cursor.close()
            conn.close()
    
    def check_database_ready(self):
        """Verifica si la base de datos está lista"""
        try:
            conn = psycopg2.connect(**self.connection_params)
            cursor = conn.cursor()
            
            # Verificar que existen las tablas principales (sin dim_ubicacion)
            cursor.execute("""
                SELECT COUNT(*) 
                FROM information_schema.tables 
                WHERE table_name IN (
                    'dim_dispositivo', 'dim_tiempo', 'dim_compania', 
                    'dim_red', 'fact_mediciones', 'dim_distrito', 'dim_municipio'
                )
            """)
            
            count = cursor.fetchone()[0]
            
            # Verificar que hay distritos y municipios cargados
            if count >= 7:
                cursor.execute("SELECT COUNT(*) FROM dim_distrito")
                distrito_count = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM dim_municipio")
                municipio_count = cursor.fetchone()[0]
                
                if distrito_count < 16:
                    print(f"Advertencia: Solo hay {distrito_count} distritos, se esperan 16")
                    cursor.close()
                    conn.close()
                    return False
                
                if municipio_count < 56:
                    print(f"Advertencia: Solo hay {municipio_count} municipios, se esperan 56")
                    cursor.close()
                    conn.close()
                    return False
            
            cursor.close()
            conn.close()
            
            return count >= 7  # Todas las tablas existen incluyendo dimensiones geograficas
            
        except Exception as e:
            print(f"Error verificando base de datos: {e}")
            return False
