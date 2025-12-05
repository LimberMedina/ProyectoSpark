"""
Configuración centralizada de la aplicación
"""
import os
import sys

# Agregar el directorio raíz al path para importar config_postgres
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

try:
    from config_postgres import POSTGRES_CONFIG
except ImportError:
    # Configuración por defecto si no existe config_postgres.py
    POSTGRES_CONFIG = {
        'host': 'localhost',
        'port': 5432,
        'database': 'sparkSoporte',
        'user': 'postgres',
        'password': 'L1mb3r2001'
    }

# Configuración de Supabase (siempre disponible)
SUPABASE_URL = "https://lmqpbtuljodwklxdixjq.supabase.co"
SUPABASE_KEY = "sb_publishable_JeXh7gEgHiVx1LQBCcFidA_Ki0ARx4F"


class Config:
    """Configuración de la aplicación Flask"""
    
    # Flask
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    DEBUG = True
    
    # PostgreSQL
    POSTGRES_HOST = POSTGRES_CONFIG['host']
    POSTGRES_PORT = POSTGRES_CONFIG['port']
    POSTGRES_DB = POSTGRES_CONFIG['database']
    POSTGRES_USER = POSTGRES_CONFIG['user']
    POSTGRES_PASSWORD = POSTGRES_CONFIG['password']
    
    # SQLAlchemy
    SQLALCHEMY_DATABASE_URI = f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_POOL_SIZE = 10
    SQLALCHEMY_MAX_OVERFLOW = 20
    
    # Supabase (fuente de datos en tiempo real)
    SUPABASE_URL = SUPABASE_URL
    SUPABASE_KEY = SUPABASE_KEY
    
    # WebSocket
    SOCKETIO_ASYNC_MODE = 'threading'
    
    # Actualización en tiempo real (segundos)
    REALTIME_UPDATE_INTERVAL = 5
    
    # Sincronización automática Supabase → PostgreSQL (segundos)
    SYNC_INTERVAL = 30  # Sincronizar nuevos datos cada 30 segundos
    
    # Paginación
    DEFAULT_PAGE_SIZE = 1000
    MAX_PAGE_SIZE = 50000
    
    # Clustering de marcadores
    ENABLE_CLUSTERING = True
    CLUSTER_MAX_ZOOM = 15
    
    # CORS
    CORS_ORIGINS = ['*']


class ProductionConfig(Config):
    """Configuración para producción"""
    DEBUG = False
    SECRET_KEY = os.environ.get('SECRET_KEY')


class DevelopmentConfig(Config):
    """Configuración para desarrollo"""
    DEBUG = True


# Configuración por defecto
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
