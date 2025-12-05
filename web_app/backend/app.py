"""
Servidor principal de la aplicación Flask
"""
import sys
import os

# Agregar el directorio backend al path para imports absolutos
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, render_template
from flask_socketio import SocketIO
from flask_cors import CORS
from config import Config
from api.routes import api_bp
from services.realtime_service import RealtimeService
from services.db_init_service import DatabaseInitService


def create_app(config_class=Config):
    """Factory para crear la aplicación Flask"""
    
    app = Flask(__name__,
                template_folder='../frontend/templates',
                static_folder='../frontend/static')
    
    app.config.from_object(config_class)
    
    # Habilitar CORS
    CORS(app, resources={r"/api/*": {"origins": "*"}})
    
    # Inicializar SocketIO
    socketio = SocketIO(app, 
                       cors_allowed_origins="*",
                       async_mode='threading',
                       logger=True,
                       engineio_logger=True)
    
    # Registrar blueprints
    app.register_blueprint(api_bp)
    
    # Ruta principal
    @app.route('/')
    def index():
        """Página principal"""
        return render_template('index.html')
    
    # WebSocket event handlers
    @socketio.on('connect')
    def handle_connect():
        print('🔌 Cliente conectado')
    
    @socketio.on('disconnect')
    def handle_disconnect():
        print('🔌 Cliente desconectado')
    
    @socketio.on('request_update')
    def handle_request_update(data):
        """Maneja solicitudes de actualización con filtros"""
        realtime_service = app.realtime_service
        realtime_service.send_dispositivos_update(data.get('filters', {}))
    
    # Inicializar servicio de tiempo real con sincronización automática
    realtime_service = RealtimeService(
        socketio, 
        interval=app.config['REALTIME_UPDATE_INTERVAL'],
        sync_interval=app.config.get('SYNC_INTERVAL', 30)
    )
    app.realtime_service = realtime_service
    
    # Iniciar servicio de tiempo real inmediatamente
    realtime_service.start()
    
    return app, socketio


def run_server():
    """Ejecuta el servidor"""
    
    print("\n" + "="*60)
    print("🚀 INICIALIZANDO APLICACIÓN DE DISPOSITIVOS")
    print("="*60)
    
    # ========== PASO 1: INICIALIZAR BASE DE DATOS ==========
    print("\n📦 PASO 1: Inicializando base de datos PostgreSQL...")
    db_init = DatabaseInitService()
    
    if not db_init.check_database_ready():
        print("⚙️  Base de datos no está lista, creando esquema en estrella...")
        if not db_init.init_database():
            print("❌ ERROR: No se pudo inicializar la base de datos")
            print("   Por favor verifica la conexión a PostgreSQL")
            return
    else:
        print("✅ Base de datos ya está lista")
    
    # ========== PASO 2: CREAR APLICACIÓN FLASK ==========
    print("\n📦 PASO 2: Creando aplicación Flask...")
    app, socketio = create_app()
    
    print("\n" + "="*60)
    print("🚀 SERVIDOR DE DISPOSITIVOS EN TIEMPO REAL")
    print("="*60)
    print("📊 Interfaz web: http://localhost:5000")
    print("🔌 WebSocket: ws://localhost:5000/socket.io/")
    print("📡 API REST: http://localhost:5000/api/")
    print("🗄️  Base de datos: PostgreSQL (Esquema Estrella)")
    print("🔄 Sincronización: Automática cada 30s")
    print("="*60 + "\n")
    
    socketio.run(app, 
                host='0.0.0.0', 
                port=5000, 
                debug=True,
                use_reloader=False)  # Desactivar reloader para evitar duplicar threads


if __name__ == '__main__':
    run_server()
