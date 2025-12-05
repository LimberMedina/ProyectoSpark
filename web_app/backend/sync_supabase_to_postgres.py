"""
ETL: Sincroniza datos de Supabase → Transforma → PostgreSQL
Ejecuta este script para cargar/actualizar datos en PostgreSQL
"""
import sys
import os
import time
import requests
import psycopg2
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import Config

def obtener_datos_supabase(limit=10000):
    """Obtiene datos de Supabase en lotes"""
    config = Config()
    
    url = f"{config.SUPABASE_URL}/rest/v1/locations"
    headers = {
        'apikey': config.SUPABASE_KEY,
        'Authorization': f'Bearer {config.SUPABASE_KEY}',
        'Content-Type': 'application/json',
        'Prefer': 'count=exact'
    }
    
    # Primera consulta para saber el total
    params_count = {
        'select': 'id',
        'limit': 1
    }
    
    print(f"📡 Consultando Supabase...")
    print(f"   URL: {url}")
    
    try:
        # Obtener conteo total
        response = requests.get(url, headers=headers, params=params_count, timeout=10)
        content_range = response.headers.get('Content-Range', '0-0/0')
        total_str = content_range.split('/')[-1]
        
        if total_str == '*':
            total = limit  # Si no hay conteo exacto, usar el límite
            print(f"   Total estimado: ~{total} registros")
        else:
            total = min(int(total_str), limit)
            print(f"   Total disponible: {total} registros")
        
        # Obtener datos en lotes de 1000
        todos_los_datos = []
        batch_size = 1000
        
        for offset in range(0, total, batch_size):
            params = {
                'select': '*',
                'limit': batch_size,
                'offset': offset,
                'order': 'id.desc'
            }
            
            response = requests.get(url, headers=headers, params=params, timeout=30)
            response.raise_for_status()
            
            lote = response.json()
            todos_los_datos.extend(lote)
            
            print(f"   ✓ {len(todos_los_datos)} / {total} registros descargados...")
            
            if len(lote) < batch_size:
                break  # No hay más datos
        
        print(f"✅ {len(todos_los_datos)} registros obtenidos de Supabase")
        return todos_los_datos
        
    except Exception as e:
        print(f"❌ Error consultando Supabase: {e}")
        return []

def transformar_datos(datos):
    """Transforma los datos y los discretiza"""
    print(f"\n🔄 Transformando {len(datos)} registros...")
    
    transformados = []
    
    for idx, row in enumerate(datos):
        try:
            # Extraer datos básicos
            latitude = float(row.get('latitude', 0))
            longitude = float(row.get('longitude', 0))
            altitude = float(row.get('altitude', 0))
            speed = float(row.get('speed', 0))
            battery = row.get('battery')
            sim_operator = row.get('sim_operator', '')
            
            # TRANSFORMACIÓN 1: Determinar compañía
            sim_lower = (sim_operator or '').lower()
            if 'entel' in sim_lower or '736' in sim_lower:
                compania = 'Entel'
            elif 'tigo' in sim_lower or '744' in sim_lower:
                compania = 'Tigo'
            elif 'viva' in sim_lower or '730' in sim_lower:
                compania = 'Viva'
            else:
                compania = 'Otro'
            
            # TRANSFORMACIÓN 2: Determinar zona (Santa Cruz)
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
            
            # DISCRETIZACIÓN 1: Categoría de altitud
            if altitude < 380:
                categoria_altitud = "Baja"
            elif altitude < 450:
                categoria_altitud = "Media"
            else:
                categoria_altitud = "Alta"
            
            # DISCRETIZACIÓN 2: Categoría de velocidad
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
            
            if (idx + 1) % 5000 == 0:
                print(f"   ✓ {idx + 1} registros transformados...")
                
        except Exception as e:
            print(f"   ⚠️  Error en registro {idx}: {e}")
            continue
    
    print(f"✅ {len(transformados)} registros transformados correctamente")
    return transformados

def cargar_a_postgres(datos_transformados):
    """Carga datos transformados en PostgreSQL"""
    config = Config()
    
    print(f"\n💾 Conectando a PostgreSQL...")
    print(f"   Host: {config.POSTGRES_HOST}")
    print(f"   DB: {config.POSTGRES_DB}")
    
    try:
        conn = psycopg2.connect(
            host=config.POSTGRES_HOST,
            port=config.POSTGRES_PORT,
            database=config.POSTGRES_DB,
            user=config.POSTGRES_USER,
            password=config.POSTGRES_PASSWORD
        )
        conn.autocommit = True
        cursor = conn.cursor()
        
        print(f"✅ Conectado a PostgreSQL")
        
        # Limpiar tabla anterior
        print(f"\n🗑️  Limpiando tabla dispositivos_transformados...")
        cursor.execute("TRUNCATE TABLE dispositivos_transformados RESTART IDENTITY CASCADE")
        print(f"✅ Tabla limpiada")
        
        # Insertar datos
        print(f"\n📥 Insertando {len(datos_transformados)} registros...")
        
        insert_query = """
            INSERT INTO dispositivos_transformados 
            (device_name, latitude, longitude, altitude, speed, battery, signal,
             sim_operator, network_type, compania, categoria_altitud, 
             categoria_velocidad, zona, timestamp_original)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        batch_size = 1000
        for i in range(0, len(datos_transformados), batch_size):
            batch = datos_transformados[i:i + batch_size]
            
            valores = [
                (
                    d['device_name'], d['latitude'], d['longitude'], 
                    d['altitude'], d['speed'], d['battery'], d['signal'],
                    d['sim_operator'], d['network_type'], d['compania'],
                    d['categoria_altitud'], d['categoria_velocidad'],
                    d['zona'], d['timestamp_original']
                )
                for d in batch
            ]
            
            cursor.executemany(insert_query, valores)
            print(f"   ✓ {min(i + batch_size, len(datos_transformados))} / {len(datos_transformados)} insertados...")
        
        # Obtener estadísticas
        cursor.execute("SELECT COUNT(*) FROM dispositivos_transformados")
        total = cursor.fetchone()[0]
        
        cursor.execute("""
            SELECT compania, COUNT(*) 
            FROM dispositivos_transformados 
            GROUP BY compania 
            ORDER BY COUNT(*) DESC
        """)
        companias = cursor.fetchall()
        
        cursor.execute("""
            SELECT zona, COUNT(*) 
            FROM dispositivos_transformados 
            GROUP BY zona 
            ORDER BY COUNT(*) DESC
            LIMIT 5
        """)
        zonas = cursor.fetchall()
        
        print(f"\n✅ {total} registros cargados en PostgreSQL")
        print(f"\n📊 Distribución por compañía:")
        for comp, count in companias:
            porcentaje = (count / total * 100) if total > 0 else 0
            print(f"   • {comp}: {count} ({porcentaje:.1f}%)")
        
        print(f"\n📍 Top 5 zonas:")
        for zona, count in zonas:
            porcentaje = (count / total * 100) if total > 0 else 0
            print(f"   • {zona}: {count} ({porcentaje:.1f}%)")
        
        cursor.close()
        conn.close()
        
        return True
        
    except Exception as e:
        print(f"❌ Error en PostgreSQL: {e}")
        return False

def main():
    """Ejecuta el proceso ETL completo"""
    print("=" * 70)
    print("🚀 ETL: SUPABASE → TRANSFORMACIÓN → POSTGRESQL")
    print("=" * 70)
    
    inicio = time.time()
    
    # PASO 1: EXTRACT - Obtener datos de Supabase
    print("\n[PASO 1/3] EXTRACT: Obteniendo datos de Supabase...")
    datos = obtener_datos_supabase(limit=50000)
    
    if not datos:
        print("\n❌ No se obtuvieron datos. Abortando.")
        return False
    
    # PASO 2: TRANSFORM - Transformar y discretizar
    print("\n[PASO 2/3] TRANSFORM: Transformando y discretizando datos...")
    datos_transformados = transformar_datos(datos)
    
    if not datos_transformados:
        print("\n❌ No se transformaron datos. Abortando.")
        return False
    
    # PASO 3: LOAD - Cargar en PostgreSQL
    print("\n[PASO 3/3] LOAD: Cargando datos en PostgreSQL...")
    exito = cargar_a_postgres(datos_transformados)
    
    if not exito:
        print("\n❌ Error al cargar datos.")
        return False
    
    # Resumen
    duracion = time.time() - inicio
    print("\n" + "=" * 70)
    print("✅ ETL COMPLETADO EXITOSAMENTE")
    print("=" * 70)
    print(f"⏱️  Tiempo total: {duracion:.2f} segundos")
    print(f"📊 Registros procesados: {len(datos_transformados)}")
    print(f"🎯 Datos listos para la aplicación web")
    print("\n💡 Ahora puedes ejecutar: python app.py")
    print("=" * 70)
    
    return True

if __name__ == "__main__":
    exito = main()
    sys.exit(0 if exito else 1)
