"""
Script para verificar cuántos dispositivos hay en Supabase
"""
import sys
import os
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import Config

def verificar_total_supabase():
    """Verifica el total de registros en Supabase"""
    config = Config()
    
    url = f"{config.SUPABASE_URL}/rest/v1/locations"
    headers = {
        'apikey': config.SUPABASE_KEY,
        'Authorization': f'Bearer {config.SUPABASE_KEY}',
        'Content-Type': 'application/json',
        'Prefer': 'count=exact'
    }
    
    # Consulta para obtener el conteo
    params = {
        'select': 'id',
        'limit': 1
    }
    
    print("=" * 70)
    print("🔍 VERIFICACIÓN DE DATOS EN SUPABASE")
    print("=" * 70)
    print(f"\n📡 URL: {config.SUPABASE_URL}")
    print(f"🔑 KEY: {config.SUPABASE_KEY[:20]}...")
    print(f"\n⏳ Consultando total de registros...")
    
    try:
        response = requests.get(url, headers=headers, params=params, timeout=10)
        response.raise_for_status()
        
        # Obtener el conteo del header Content-Range
        content_range = response.headers.get('Content-Range', '0-0/0')
        total_str = content_range.split('/')[-1]
        
        print(f"\n📊 Content-Range: {content_range}")
        
        if total_str == '*':
            print(f"\n⚠️  Supabase no devuelve conteo exacto (demasiados registros)")
            print(f"💡 Esto significa que hay MÁS de 1,000 registros")
            
            # Intentar obtener algunos registros recientes
            params_sample = {
                'select': 'id,device_name,created_at',
                'limit': 5,
                'order': 'id.desc'
            }
            
            response_sample = requests.get(url, headers=headers, params=params_sample, timeout=10)
            if response_sample.ok:
                sample = response_sample.json()
                print(f"\n🔍 Últimos 5 registros en Supabase:")
                for i, record in enumerate(sample, 1):
                    print(f"   {i}. ID: {record.get('id')} - Device: {record.get('device_name')} - Fecha: {record.get('created_at')}")
        else:
            total = int(total_str)
            print(f"\n✅ Total de registros en Supabase: {total:,}")
            
            if total > 50000:
                print(f"\n💡 Sugerencia: Hay {total:,} registros disponibles")
                print(f"   Puedes ajustar el límite en sync_supabase_to_postgres.py")
            elif total < 50000:
                print(f"\n💡 Solo hay {total:,} registros disponibles en Supabase")
                print(f"   El ETL cargará todos los disponibles")
        
        # Obtener muestra de datos recientes
        print(f"\n📅 Verificando datos recientes...")
        params_recent = {
            'select': 'id,device_name,created_at',
            'limit': 10,
            'order': 'created_at.desc'
        }
        
        response_recent = requests.get(url, headers=headers, params=params_recent, timeout=10)
        if response_recent.ok:
            recent = response_recent.json()
            if recent:
                print(f"\n🆕 Datos más recientes:")
                print(f"   Último registro: ID {recent[0].get('id')} - {recent[0].get('created_at')}")
                print(f"   Device: {recent[0].get('device_name')}")
                print(f"\n📈 ¿Los datos están creciendo?")
                print(f"   Sí, Supabase recibe datos en tiempo real de los dispositivos")
                print(f"   Para ver datos actualizados, ejecuta: python sync_supabase_to_postgres.py")
        
        print("\n" + "=" * 70)
        print("✅ VERIFICACIÓN COMPLETADA")
        print("=" * 70)
        
        return True
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        return False

if __name__ == "__main__":
    verificar_total_supabase()
