"""
Servicio de inicialización de base de datos
Crea esquema en estrella y carga datos automáticamente
"""
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import requests
from datetime import datetime
from config import Config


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
    
    def init_database(self):
        """Inicializa toda la base de datos: esquema, datos iniciales"""
        print("🗄️  Inicializando base de datos PostgreSQL...")
        
        try:
            # 1. Crear esquema en estrella
            self._create_star_schema()
            print("✅ Esquema en estrella creado")
            
            # 2. Cargar datos iniciales desde Supabase
            count = self._load_initial_data()
            print(f"✅ {count} registros iniciales cargados")
            
            print("🎉 Base de datos inicializada correctamente")
            return True
            
        except Exception as e:
            print(f"❌ Error inicializando base de datos: {e}")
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
            
            # ==================== DIMENSIÓN: UBICACIÓN ====================
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS dim_ubicacion (
                    ubicacion_key SERIAL PRIMARY KEY,
                    zona VARCHAR(50) NOT NULL,
                    categoria_altitud VARCHAR(20) NOT NULL,
                    UNIQUE(zona, categoria_altitud)
                );
                
                CREATE INDEX IF NOT EXISTS idx_dim_ubicacion_zona 
                ON dim_ubicacion(zona);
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
                    ubicacion_key INTEGER NOT NULL REFERENCES dim_ubicacion(ubicacion_key),
                    compania_key INTEGER NOT NULL REFERENCES dim_compania(compania_key),
                    red_key INTEGER NOT NULL REFERENCES dim_red(red_key),
                    
                    -- Métricas (hechos)
                    latitude DECIMAL(10, 7) NOT NULL,
                    longitude DECIMAL(10, 7) NOT NULL,
                    altitude DECIMAL(8, 2) NOT NULL,
                    speed DECIMAL(8, 2) NOT NULL,
                    battery DECIMAL(5, 2),
                    signal INTEGER,
                    
                    -- Categorías calculadas
                    categoria_velocidad VARCHAR(20) NOT NULL,
                    
                    -- Timestamp original para referencia
                    timestamp_original TIMESTAMP NOT NULL,
                    
                    -- Constraint para evitar duplicados
                    UNIQUE(dispositivo_key, timestamp_original)
                );
                
                -- Índices optimizados para consultas analíticas
                CREATE INDEX IF NOT EXISTS idx_fact_tiempo 
                ON fact_mediciones(tiempo_key);
                
                CREATE INDEX IF NOT EXISTS idx_fact_ubicacion 
                ON fact_mediciones(ubicacion_key);
                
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
            """)
            
            # ==================== CARGAR DATOS BASE EN DIMENSIONES ====================
            
            # Zonas predefinidas
            zonas = [
                "Centro", "Norte", "Sud Este", "Sud Oeste", 
                "Este", "Oeste", "Plan 3000", "Otro"
            ]
            categorias_altitud = ["Baja", "Media", "Alta"]
            
            for zona in zonas:
                for cat_alt in categorias_altitud:
                    cursor.execute("""
                        INSERT INTO dim_ubicacion (zona, categoria_altitud)
                        VALUES (%s, %s)
                        ON CONFLICT (zona, categoria_altitud) DO NOTHING
                    """, (zona, cat_alt))
            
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
            
            print("✅ Esquema en estrella creado con éxito")
            
        finally:
            cursor.close()
            conn.close()
    
    def _load_initial_data(self):
        """Carga datos iniciales desde Supabase"""
        print("📥 Descargando datos desde Supabase...")
        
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
                print("⚠️  No hay datos en Supabase")
                return 0
            
            print(f"📊 {len(datos):,} registros descargados, insertando en esquema estrella...")
            
            # Transformar e insertar
            count = self._insert_transformed_data(datos)
            
            return count
            
        except Exception as e:
            print(f"❌ Error cargando datos iniciales: {e}")
            return 0
    
    def _insert_transformed_data(self, datos):
        """Inserta datos transformados en el esquema estrella"""
        
        conn = psycopg2.connect(**self.connection_params)
        cursor = conn.cursor()
        
        try:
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
                    
                    # 3. dim_ubicacion
                    cursor.execute("""
                        SELECT ubicacion_key FROM dim_ubicacion 
                        WHERE zona = %s AND categoria_altitud = %s
                    """, (zona, categoria_altitud))
                    ubicacion_key = cursor.fetchone()[0]
                    
                    # 4. dim_compania
                    cursor.execute("""
                        SELECT compania_key FROM dim_compania WHERE compania = %s
                    """, (compania,))
                    compania_key = cursor.fetchone()[0]
                    
                    # 5. dim_red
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
                            dispositivo_key, tiempo_key, ubicacion_key, compania_key, red_key,
                            latitude, longitude, altitude, speed, battery, signal,
                            categoria_velocidad, timestamp_original
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (dispositivo_key, timestamp_original) DO NOTHING
                    """, (
                        dispositivo_key, tiempo_key, ubicacion_key, compania_key, red_key,
                        latitude, longitude, altitude, speed, battery, signal,
                        categoria_velocidad, timestamp
                    ))
                    
                    inserted_count += cursor.rowcount
                    
                except Exception as e:
                    print(f"⚠️  Error procesando registro: {e}")
                    continue
            
            conn.commit()
            print(f"✅ {inserted_count} registros insertados en esquema estrella")
            
            return inserted_count
            
        finally:
            cursor.close()
            conn.close()
    
    def check_database_ready(self):
        """Verifica si la base de datos está lista"""
        try:
            conn = psycopg2.connect(**self.connection_params)
            cursor = conn.cursor()
            
            # Verificar que existen las tablas principales
            cursor.execute("""
                SELECT COUNT(*) 
                FROM information_schema.tables 
                WHERE table_name IN (
                    'dim_dispositivo', 'dim_tiempo', 'dim_ubicacion', 
                    'dim_compania', 'dim_red', 'fact_mediciones'
                )
            """)
            
            count = cursor.fetchone()[0]
            
            cursor.close()
            conn.close()
            
            return count == 6  # Todas las tablas existen
            
        except Exception as e:
            print(f"❌ Error verificando base de datos: {e}")
            return False
