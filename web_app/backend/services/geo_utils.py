"""
Utilidades geográficas para determinar distrito y municipio
Módulo compartido entre db_init_service y realtime_service
"""
import json
import os
from shapely.geometry import Point, shape


class GeoUtils:
    """Clase para cálculos geográficos con caché de polígonos"""
    
    _instance = None
    _poligonos_distritos = None
    _poligonos_municipios = None
    _distrito_cache = {}  # Cache: distrito_id -> distrito_key
    _municipio_cache = {}  # Cache: municipio_id -> municipio_key
    
    def __new__(cls):
        """Singleton para evitar cargar polígonos múltiples veces"""
        if cls._instance is None:
            cls._instance = super(GeoUtils, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Inicializa y carga polígonos si no están cargados"""
        if GeoUtils._poligonos_distritos is None:
            GeoUtils._poligonos_distritos = self._cargar_poligonos_distritos()
            print(f"✅ {len(GeoUtils._poligonos_distritos)} polígonos de distritos cargados en memoria")
        
        if GeoUtils._poligonos_municipios is None:
            GeoUtils._poligonos_municipios = self._cargar_poligonos_municipios()
            print(f"✅ {len(GeoUtils._poligonos_municipios)} polígonos de municipios cargados en memoria")
    
    def _cargar_poligonos_distritos(self):
        """Carga los polígonos de distritos en memoria desde GeoJSON"""
        distritos_file = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            'data', 'distritos_santa_cruz.geojson'
        )
        
        distritos = []
        if os.path.exists(distritos_file):
            try:
                with open(distritos_file, 'r', encoding='utf-8') as f:
                    geojson = json.load(f)
                
                for feature in geojson['features']:
                    distrito_id = feature['properties']['dm_id']
                    poligono = shape(feature['geometry'])
                    distritos.append({
                        'id': distrito_id,
                        'poligono': poligono
                    })
            except Exception as e:
                print(f"⚠️  Error cargando polígonos de distritos: {e}")
        else:
            print(f"⚠️  No se encontró archivo de distritos en {distritos_file}")
        
        return distritos
    
    def _cargar_poligonos_municipios(self):
        """Carga los polígonos de municipios en memoria desde GeoJSON"""
        # Intentar múltiples ubicaciones posibles
        posibles_rutas = [
            'c:\\UAGRM\\SOPORTE\\santa_cruz_municipios.geojson',  # Ubicación principal
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                        'data', 'santa_cruz_municipios.geojson'),
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), 
                        'santa_cruz_municipios.geojson')
        ]
        
        municipios = []
        municipios_file = None
        
        for ruta in posibles_rutas:
            if os.path.exists(ruta):
                municipios_file = ruta
                break
        
        if municipios_file:
            try:
                with open(municipios_file, 'r', encoding='utf-8') as f:
                    geojson = json.load(f)
                
                for feature in geojson['features']:
                    props = feature['properties']
                    municipio_id = props.get('CODIGO') or props.get('mun_cod') or props.get('ID')
                    poligono = shape(feature['geometry'])
                    municipios.append({
                        'id': str(municipio_id),
                        'nombre': props.get('NOM_MUN', 'Sin nombre'),
                        'poligono': poligono
                    })
            except Exception as e:
                print(f"⚠️  Error cargando polígonos de municipios: {e}")
        else:
            print(f"⚠️  No se encontró archivo de municipios en ninguna ubicación conocida")
        
        return municipios
    
    def cargar_cache_db(self, conn):
        """Carga el cache de distrito_key y municipio_key desde la base de datos"""
        cursor = conn.cursor()
        
        # Cargar cache de distritos
        cursor.execute("SELECT distrito_id, distrito_key FROM dim_distrito")
        for distrito_id, distrito_key in cursor.fetchall():
            GeoUtils._distrito_cache[distrito_id] = distrito_key
        
        # Cargar cache de municipios
        cursor.execute("SELECT municipio_id, municipio_key FROM dim_municipio")
        for municipio_id, municipio_key in cursor.fetchall():
            GeoUtils._municipio_cache[str(municipio_id)] = municipio_key
        
        cursor.close()
        print(f"✅ Cache cargado: {len(GeoUtils._distrito_cache)} distritos, {len(GeoUtils._municipio_cache)} municipios")
    
    def determinar_distrito_municipio(self, lat, lon):
        """
        Determina el distrito_key y municipio_key basándose en coordenadas
        Usa point-in-polygon con polígonos cargados en memoria
        
        Args:
            lat: Latitud
            lon: Longitud
            
        Returns:
            tuple: (distrito_key, municipio_key) o (None, None) si no se encuentra
        """
        punto = Point(float(lon), float(lat))
        
        distrito_key = None
        municipio_key = None
        
        # Determinar distrito usando point-in-polygon
        for distrito in GeoUtils._poligonos_distritos:
            try:
                if distrito['poligono'].contains(punto):
                    # Buscar distrito_key en cache
                    distrito_id = distrito['id']
                    distrito_key = GeoUtils._distrito_cache.get(distrito_id)
                    break
            except Exception as e:
                continue
        
        # Determinar municipio usando point-in-polygon
        for municipio in GeoUtils._poligonos_municipios:
            try:
                if municipio['poligono'].contains(punto):
                    # Buscar municipio_key en cache
                    municipio_id = municipio['id']
                    municipio_key = GeoUtils._municipio_cache.get(str(municipio_id))
                    break
            except Exception as e:
                continue
        
        return distrito_key, municipio_key
    
    def get_distrito_nombre(self, distrito_id):
        """Obtiene el nombre de un distrito por su ID"""
        nombres = {
            1: "Pirai", 2: "Norte", 3: "Estacion", 4: "Pari",
            5: "Norte", 6: "Pampa de la Isla", 7: "Villa 1ro de Mayo",
            8: "Plan 3000", 9: "Palmasola", 10: "El Bajio",
            11: "Central", 12: "Nuevo Palmar", 13: "Viru Viru",
            14: "El Dorado", 15: "Guapilo", 16: "Palmar del Oratorio"
        }
        return nombres.get(distrito_id, f"Distrito {distrito_id}")
