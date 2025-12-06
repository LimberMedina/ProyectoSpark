"""
Servicio de actualización en tiempo real con WebSocket
"""
import time
import threading
import requests
import psycopg2
from datetime import datetime
from flask_socketio import SocketIO, emit
from services.database_service import DatabaseService
from services.geo_utils import GeoUtils
from config import Config


class RealtimeService:
    """Servicio para enviar actualizaciones en tiempo real a clientes conectados"""
    
    def __init__(self, socketio: SocketIO, interval: int = 5, sync_interval: int = 30):
        self.socketio = socketio
        self.interval = interval
        self.sync_interval = sync_interval
        self.db_service = DatabaseService()
        self.config = Config()
        self.geo_utils = GeoUtils()  # Inicializar utilidades geográficas
        self.running = False
        self.thread = None
        self.sync_thread = None
        self.last_sync_timestamp = None
        self._cache_loaded = False
    
    def start(self):
        """Inicia el servicio de actualización en tiempo real y sincronización"""
        if not self.running:
            self.running = True
            
            # Thread para actualizar estadísticas
            self.thread = threading.Thread(target=self._update_loop, daemon=True)
            self.thread.start()
            print(f"🔄 Servicio de actualización en tiempo real iniciado (cada {self.interval}s)")
            
            # Thread para sincronización incremental Supabase → PostgreSQL
            self.sync_thread = threading.Thread(target=self._sync_loop, daemon=True)
            self.sync_thread.start()
            print(f"🔄 Sincronización automática Supabase → PostgreSQL iniciada (cada {self.sync_interval}s)")
    
    def stop(self):
        """Detiene el servicio de actualización y sincronización"""
        self.running = False
        if self.thread:
            self.thread.join()
        if self.sync_thread:
            self.sync_thread.join()
    
    def _update_loop(self):
        """Loop principal que envía actualizaciones periódicamente"""
        while self.running:
            try:
                # Obtener estadísticas actualizadas
                stats = self.db_service.get_estadisticas()
                
                # Emitir evento a todos los clientes conectados
                self.socketio.emit('stats_update', stats.to_dict(), namespace='/')
                
                # Esperar el intervalo configurado
                time.sleep(self.interval)
            
            except Exception as e:
                print(f"❌ Error en actualización en tiempo real: {e}")
                time.sleep(self.interval)
    
    def send_dispositivos_update(self, filters: dict = None):
        """
        Envía actualización de dispositivos con filtros aplicados
        Útil cuando el usuario cambia filtros
        """
        try:
            # Obtener dispositivos con filtros
            dispositivos = self.db_service.get_dispositivos(
                zona=filters.get('zona') if filters else None,
                compania=filters.get('compania') if filters else None,
                page=1,
                page_size=50000
            )
            
            # Convertir a GeoJSON
            features = [d.to_geojson_feature() for d in dispositivos]
            
            # Emitir evento
            self.socketio.emit('dispositivos_update', {
                'type': 'FeatureCollection',
                'features': features
            }, namespace='/')
        
        except Exception as e:
            print(f"❌ Error enviando actualización de dispositivos: {e}")
    
    def _sync_loop(self):
        """Loop principal de sincronización incremental Supabase → PostgreSQL"""
        print("🔄 Iniciando sincronización incremental...")
        
        while self.running:
            try:
                # Sincronizar nuevos datos
                nuevos = self._sync_incremental()
                
                if nuevos > 0:
                    print(f"✅ Sincronización: +{nuevos:,} dispositivos | Total en BD creciendo")
                    
                    # Emitir notificación de nuevos datos
                    self.socketio.emit('new_data_synced', {
                        'count': nuevos,
                        'timestamp': datetime.now().isoformat()
                    }, namespace='/')
                else:
                    print("ℹ️  Sincronización: Sin nuevos datos")
                
                # Esperar el intervalo de sincronización
                time.sleep(self.sync_interval)
            
            except Exception as e:
                error_msg = str(e)
                if 'timeout' in error_msg.lower():
                    print(f"⏱️  Timeout en sincronización - reintentando en {self.sync_interval}s")
                elif 'connection' in error_msg.lower():
                    print(f"🔌 Error de conexión - reintentando en {self.sync_interval}s")
                else:
                    print(f"❌ Error en sincronización: {error_msg[:100]}")
                time.sleep(self.sync_interval)
    
    def _sync_incremental(self):
        """Sincroniza solo registros nuevos de Supabase → PostgreSQL (esquema estrella)"""
        try:
            # Obtener último timestamp de PostgreSQL
            conn = psycopg2.connect(
                host=self.config.POSTGRES_HOST,
                port=self.config.POSTGRES_PORT,
                database=self.config.POSTGRES_DB,
                user=self.config.POSTGRES_USER,
                password=self.config.POSTGRES_PASSWORD
            )
            cursor = conn.cursor()
            
            # Obtener último timestamp
            cursor.execute("""
                SELECT COALESCE(MAX(timestamp_original), '1900-01-01'::timestamp) 
                FROM fact_mediciones
            """)
            ultimo_timestamp = cursor.fetchone()[0]
            
            # Consultar Supabase - obtener últimos registros ordenados por ID descendente
            url = f"{self.config.SUPABASE_URL}/rest/v1/locations"
            headers = {
                'apikey': self.config.SUPABASE_KEY,
                'Authorization': f'Bearer {self.config.SUPABASE_KEY}',
                'Content-Type': 'application/json'
            }
            
            params = {
                'select': '*',
                'order': 'id.desc',
                'limit': 2000  # Optimizado: 2000 registros cada 30s = crecimiento constante
            }
            
            # Intentar con timeout más largo y reintentos
            max_retries = 3
            for intento in range(max_retries):
                try:
                    response = requests.get(url, headers=headers, params=params, timeout=60)
                    response.raise_for_status()
                    todos_datos = response.json()
                    break
                except requests.exceptions.Timeout:
                    if intento < max_retries - 1:
                        print(f"⚠️  Timeout en intento {intento + 1}, reintentando...")
                        time.sleep(2)
                        continue
                    else:
                        print(f"❌ Error después de {max_retries} intentos")
                        raise
                except Exception as e:
                    if intento < max_retries - 1:
                        print(f"⚠️  Error en intento {intento + 1}: {str(e)[:50]}")
                        time.sleep(2)
                        continue
                    else:
                        raise
            
            # Filtrar solo los más nuevos que ultimo_timestamp
            nuevos_datos = []
            for row in todos_datos:
                try:
                    timestamp_str = row.get('timestamp') or row.get('created_at')
                    timestamp_row = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                    
                    if timestamp_row > ultimo_timestamp:
                        nuevos_datos.append(row)
                except:
                    continue
            
            if not nuevos_datos:
                return 0
            
            print(f"📥 Procesando {len(nuevos_datos)} nuevos registros...")
            
            # Insertar en esquema estrella
            count = self._insert_to_star_schema(nuevos_datos, cursor, conn)
            
            cursor.close()
            conn.close()
            
            return count
            
        except requests.exceptions.Timeout as e:
            print(f"⏱️  Timeout al obtener datos de Supabase (normal si hay mucha carga)")
            return 0
        except requests.exceptions.ConnectionError as e:
            print(f"🔌 Error de conexión con Supabase")
            return 0
        except psycopg2.Error as e:
            print(f"🗄️  Error de base de datos PostgreSQL: {str(e)[:80]}")
            return 0
        except Exception as e:
            print(f"❌ Error inesperado en sincronización: {str(e)[:100]}")
            return 0
    
    def _transformar_datos(self, datos):
        """Transforma datos de Supabase (mismo código que sync_supabase_to_postgres.py)"""
        transformados = []
        
        for row in datos:
            try:
                latitude = float(row.get('latitude', 0))
                longitude = float(row.get('longitude', 0))
                altitude = float(row.get('altitude', 0))
                speed = float(row.get('speed', 0))
                battery = row.get('battery')
                sim_operator = row.get('sim_operator', '')
                
                # Determinar compañía
                sim_lower = (sim_operator or '').lower()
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
                
                # Parsear timestamp
                timestamp_str = row.get('timestamp') or row.get('created_at')
                try:
                    timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                except:
                    timestamp = datetime.now()
                
                transformados.append({
                    'device_name': row.get('device_name', ''),
                    'latitude': latitude,
                    'longitude': longitude,
                    'altitude': altitude,
                    'speed': speed,
                    'battery': battery,
                    'signal': row.get('signal'),
                    'sim_operator': sim_operator,
                    'network_type': row.get('network_type', ''),
                    'compania': compania,
                    'categoria_altitud': categoria_altitud,
                    'categoria_velocidad': categoria_velocidad,
                    'zona': zona,
                    'timestamp_original': timestamp
                })
            except Exception as e:
                    continue
        
        return transformados
    
    def _insert_to_star_schema(self, datos, cursor, conn):
        """Inserta datos en el esquema estrella (dimensiones + hechos)"""
        inserted_count = 0
        
        for row in datos:
            try:
                # Extraer y transformar datos básicos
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
                
                # Cargar cache de base de datos en primera ejecución
                if not self._cache_loaded:
                    self.geo_utils.cargar_cache_db(conn)
                    self._cache_loaded = True
                
                # Determinar distrito y municipio usando point-in-polygon
                distrito_key, municipio_key = self.geo_utils.determinar_distrito_municipio(latitude, longitude)
                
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
                print(f"⚠️  Error procesando registro: {e}")
                continue
        
        conn.commit()
        return inserted_count