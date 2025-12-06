"""
Endpoints de la API REST
"""
from flask import Blueprint, jsonify, request
from services.database_service import DatabaseService

api_bp = Blueprint('api', __name__, url_prefix='/api')
db_service = DatabaseService()


@api_bp.route('/dispositivos', methods=['GET'])
def get_dispositivos():
    """
    GET /api/dispositivos
    
    Query params:
    - zona: filtro por zona
    - compania: filtro por compañía telefónica
    - altitud_min, altitud_max: rango de altitud
    - bateria_min, bateria_max: rango de batería
    - signal_min, signal_max: rango de intensidad de señal (dBm)
    - lat_min, lat_max: rango de latitud
    - lon_min, lon_max: rango de longitud
    - page: número de página (default 1)
    - page_size: tamaño de página (default 1000, max 50000)
    """
    try:
        # Obtener parámetros
        zona = request.args.get('zona')
        compania = request.args.get('compania')
        
        altitud_min = request.args.get('altitud_min', type=float)
        altitud_max = request.args.get('altitud_max', type=float)
        
        bateria_min = request.args.get('bateria_min', type=float)
        bateria_max = request.args.get('bateria_max', type=float)
        
        signal_min = request.args.get('signal_min', type=float)
        signal_max = request.args.get('signal_max', type=float)
        
        lat_min = request.args.get('lat_min', type=float)
        lat_max = request.args.get('lat_max', type=float)
        
        lon_min = request.args.get('lon_min', type=float)
        lon_max = request.args.get('lon_max', type=float)
        
        page = request.args.get('page', 1, type=int)
        page_size = min(request.args.get('page_size', 1000, type=int), 50000)
        
        # Consultar dispositivos
        dispositivos = db_service.get_dispositivos(
            zona=zona,
            compania=compania,
            altitud_min=altitud_min,
            altitud_max=altitud_max,
            bateria_min=bateria_min,
            bateria_max=bateria_max,
            signal_min=signal_min,
            signal_max=signal_max,
            lat_min=lat_min,
            lat_max=lat_max,
            lon_min=lon_min,
            lon_max=lon_max,
            page=page,
            page_size=page_size
        )
        
        # Convertir a GeoJSON
        features = [d.to_geojson_feature() for d in dispositivos]
        
        # Obtener conteo total
        total = db_service.get_count_dispositivos(
            zona=zona,
            compania=compania
        )
        
        return jsonify({
            'type': 'FeatureCollection',
            'features': features,
            'metadata': {
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size
            }
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/estadisticas', methods=['GET'])
def get_estadisticas():
    """
    GET /api/estadisticas
    
    Query params:
    - zona: filtro por zona
    - compania: filtro por compañía
    """
    try:
        zona = request.args.get('zona')
        compania = request.args.get('compania')
        
        stats = db_service.get_estadisticas(zona=zona, compania=compania)
        
        return jsonify(stats.to_dict())
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/zonas', methods=['GET'])
def get_zonas():
    """GET /api/zonas - Lista de zonas disponibles"""
    try:
        zonas = db_service.get_zonas_disponibles()
        return jsonify({'zonas': zonas})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/companias', methods=['GET'])
def get_companias():
    """GET /api/companias - Lista de compañías disponibles"""
    try:
        companias = db_service.get_companias_disponibles()
        return jsonify({'companias': companias})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/distritos', methods=['GET'])
def get_distritos():
    """GET /api/distritos - GeoJSON de distritos de Santa Cruz"""
    try:
        import json
        import os
        
        # Leer archivo GeoJSON
        geojson_path = os.path.join(
            os.path.dirname(__file__), 
            '..', 
            '..', 
            'data', 
            'distritos_santa_cruz.geojson'
        )
        
        with open(geojson_path, 'r', encoding='utf-8') as f:
            distritos_geojson = json.load(f)
        
        return jsonify(distritos_geojson)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/municipios', methods=['GET'])
def get_municipios():
    """GET /api/municipios - GeoJSON de municipios de Santa Cruz"""
    try:
        import json
        import os
        
        # Leer archivo GeoJSON - está en la raíz del proyecto
        geojson_path = r'c:\UAGRM\SOPORTE\santa_cruz_municipios.geojson'
        
        with open(geojson_path, 'r', encoding='utf-8') as f:
            municipios_geojson = json.load(f)
        
        return jsonify(municipios_geojson)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/health', methods=['GET'])
def health_check():
    """GET /api/health - Health check endpoint"""
    return jsonify({
        'status': 'ok',
        'service': 'Dispositivos API',
        'version': '1.0.0'
    })
