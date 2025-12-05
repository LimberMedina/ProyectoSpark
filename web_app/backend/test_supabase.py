"""
Script de prueba de conexión a Supabase
Verifica que las credenciales funcionen correctamente
"""
import requests
import sys
import os

# Agregar el directorio backend al path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import Config

def test_supabase_connection():
    """Prueba la conexión a Supabase"""
    config = Config()
    
    print("=" * 60)
    print("🔍 PRUEBA DE CONEXIÓN A SUPABASE")
    print("=" * 60)
    
    print(f"\n📡 URL: {config.SUPABASE_URL}")
    print(f"🔑 KEY: {config.SUPABASE_KEY[:20]}...")
    
    url = f"{config.SUPABASE_URL}/rest/v1/locations"
    headers = {
        'apikey': config.SUPABASE_KEY,
        'Authorization': f'Bearer {config.SUPABASE_KEY}',
        'Content-Type': 'application/json'
    }
    
    params = {
        'select': 'id,device_name,latitude,longitude,altitude,battery',
        'limit': 5
    }
    
    print(f"\n🌐 Consultando: {url}")
    print(f"📊 Límite: 5 registros de prueba")
    
    try:
        response = requests.get(url, headers=headers, params=params, timeout=10)
        
        print(f"\n📈 Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Conexión exitosa!")
            print(f"📦 Registros recibidos: {len(data)}")
            
            if data:
                print(f"\n🔍 Muestra del primer registro:")
                first = data[0]
                for key, value in first.items():
                    print(f"   • {key}: {value}")
                
                # Obtener conteo total
                content_range = response.headers.get('Content-Range', '0-0/0')
                total = content_range.split('/')[-1]
                print(f"\n🎯 Total de dispositivos en Supabase: {total}")
            else:
                print(f"⚠️  No hay datos en la tabla 'locations'")
        else:
            print(f"❌ Error en la conexión")
            print(f"   Respuesta: {response.text}")
            return False
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Error de conexión: {e}")
        return False
    
    print("\n" + "=" * 60)
    print("✅ PRUEBA COMPLETADA")
    print("=" * 60)
    return True

if __name__ == "__main__":
    success = test_supabase_connection()
    sys.exit(0 if success else 1)
