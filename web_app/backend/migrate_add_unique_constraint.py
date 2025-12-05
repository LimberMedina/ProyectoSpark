"""
Script de migración: Agregar constraint UNIQUE para sincronización incremental
Ejecutar una sola vez antes de iniciar el servidor con sincronización automática
"""
import sys
import os
import psycopg2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import Config

def migrate():
    """Agrega constraint UNIQUE para evitar duplicados en sincronización incremental"""
    config = Config()
    
    print("=" * 70)
    print("🔧 MIGRACIÓN: Agregar UNIQUE constraint para sincronización incremental")
    print("=" * 70)
    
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
        
        print("\n📊 Verificando tabla dispositivos_transformados...")
        
        # Verificar si el constraint ya existe
        cursor.execute("""
            SELECT COUNT(*) 
            FROM pg_constraint 
            WHERE conname = 'dispositivos_transformados_device_timestamp_key'
        """)
        
        exists = cursor.fetchone()[0] > 0
        
        if exists:
            print("✅ El constraint UNIQUE ya existe. No se requiere migración.")
        else:
            print("\n🔧 Agregando constraint UNIQUE (device_name, timestamp_original)...")
            
            # Primero, eliminar duplicados si existen
            cursor.execute("""
                DELETE FROM dispositivos_transformados a
                USING dispositivos_transformados b
                WHERE a.id > b.id 
                AND a.device_name = b.device_name 
                AND a.timestamp_original = b.timestamp_original
            """)
            
            duplicados_eliminados = cursor.rowcount
            if duplicados_eliminados > 0:
                print(f"   ⚠️  {duplicados_eliminados} duplicados eliminados")
            
            # Agregar constraint UNIQUE
            cursor.execute("""
                ALTER TABLE dispositivos_transformados 
                ADD CONSTRAINT dispositivos_transformados_device_timestamp_key 
                UNIQUE (device_name, timestamp_original)
            """)
            
            print("✅ Constraint UNIQUE agregado exitosamente")
        
        # Mostrar estadísticas actuales
        cursor.execute("SELECT COUNT(*) FROM dispositivos_transformados")
        total = cursor.fetchone()[0]
        
        cursor.execute("""
            SELECT MAX(timestamp_original) 
            FROM dispositivos_transformados
        """)
        ultimo_timestamp = cursor.fetchone()[0]
        
        print(f"\n📊 Estadísticas actuales:")
        print(f"   • Total registros: {total:,}")
        print(f"   • Último timestamp: {ultimo_timestamp}")
        
        cursor.close()
        conn.close()
        
        print("\n" + "=" * 70)
        print("✅ MIGRACIÓN COMPLETADA")
        print("=" * 70)
        print("💡 Ahora puedes iniciar el servidor: python app.py")
        print("   La sincronización incremental se ejecutará automáticamente")
        print("=" * 70)
        
        return True
        
    except Exception as e:
        print(f"\n❌ Error en migración: {e}")
        return False

if __name__ == "__main__":
    exito = migrate()
    sys.exit(0 if exito else 1)
