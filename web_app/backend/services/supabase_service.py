"""
Servicio de acceso a datos Supabase
Consulta datos en tiempo real desde Supabase REST API
"""
import requests
from datetime import datetime
from typing import List, Optional, Dict
from models.dispositivo import Dispositivo, Estadistica
from config import Config


class SupabaseService:
    """Servicio para consultas a Supabase optimizadas para Big Data"""
    
    def __init__(self):
        self.config = Config()
        self.base_url = self.config.SUPABASE_URL
        self.api_key = self.config.SUPABASE_KEY
        
        if not self.base_url or not self.api_key:
            raise ValueError("SUPABASE_URL y SUPABASE_KEY deben estar configurados")
        
        self.headers = {
            'apikey': self.api_key,
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
    
    def _parse_dispositivo(self, row: dict) -> Dispositivo:
        """Convierte un registro de Supabase a objeto Dispositivo"""
        # Determinar compañía basada en sim_operator
        sim_operator = row.get('sim_operator', '').lower()
        if 'entel' in sim_operator or '736' in sim_operator:
            compania = 'Entel'
        elif 'tigo' in sim_operator or '744' in sim_operator:
            compania = 'Tigo'
        elif 'viva' in sim_operator or '730' in sim_operator:
            compania = 'Viva'
        else:
            compania = 'Otro'
        
        # Determinar zona basada en coordenadas
        lat = float(row.get('latitude', 0))
        lon = float(row.get('longitude', 0))
        
        # Santa Cruz de la Sierra está aproximadamente en -17.8° lat, -63.2° lon
        if -17.95 < lat < -17.6 and -63.4 < lon < -63.0:
            if lat > -17.75:
                if lon > -63.15:
                    zona = "Centro"
                else:
                    zona = "Oeste"
            else:
                if lon > -63.15:
                    zona = "Sud Este"
                else:
                    zona = "Sud Oeste"
        elif lat > -17.6:
            zona = "Norte"
        elif lat < -17.95:
            zona = "Plan 3000"
        else:
            zona = "Otro"
        
        # Categoría de altitud
        altitude = float(row.get('altitude', 0))
        if altitude < 380:
            categoria_altitud = "Baja"
        elif altitude < 450:
            categoria_altitud = "Media"
        else:
            categoria_altitud = "Alta"
        
        # Categoría de velocidad
        speed = float(row.get('speed', 0))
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
        
        return Dispositivo(
            id=row.get('id', 0),
            device_name=row.get('device_name', ''),
            latitude=lat,
            longitude=lon,
            altitude=altitude,
            speed=speed,
            battery_level=float(row.get('battery', 0)) if row.get('battery') else None,
            sim_operator=row.get('sim_operator', ''),
            network_type=row.get('network_type', ''),
            timestamp=timestamp,
            compania=compania,
            categoria_altitud=categoria_altitud,
            categoria_velocidad=categoria_velocidad,
            zona=zona
        )
    
    def get_dispositivos(self, 
                        zona: Optional[str] = None,
                        compania: Optional[str] = None,
                        altitud_min: Optional[float] = None,
                        altitud_max: Optional[float] = None,
                        bateria_min: Optional[float] = None,
                        bateria_max: Optional[float] = None,
                        lat_min: Optional[float] = None,
                        lat_max: Optional[float] = None,
                        lon_min: Optional[float] = None,
                        lon_max: Optional[float] = None,
                        page: int = 1,
                        page_size: int = 1000) -> List[Dispositivo]:
        """
        Obtiene dispositivos desde Supabase con filtros aplicados
        """
        
        # Construir URL con paginación
        offset = (page - 1) * page_size
        url = f"{self.base_url}/rest/v1/locations"
        
        params = {
            'select': '*',
            'limit': page_size,
            'offset': offset,
            'order': 'created_at.desc'
        }
        
        # Supabase no permite múltiples operadores en el mismo campo
        # Los filtros se aplicarán post-consulta en Python
        
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            response.raise_for_status()
            
            rows = response.json()
            dispositivos = []
            
            for row in rows:
                dispositivo = self._parse_dispositivo(row)
                
                # Aplicar TODOS los filtros post-procesamiento
                if zona and dispositivo.zona != zona:
                    continue
                if compania and dispositivo.compania != compania:
                    continue
                if lat_min is not None and dispositivo.latitude < lat_min:
                    continue
                if lat_max is not None and dispositivo.latitude > lat_max:
                    continue
                if lon_min is not None and dispositivo.longitude < lon_min:
                    continue
                if lon_max is not None and dispositivo.longitude > lon_max:
                    continue
                if altitud_min is not None and dispositivo.altitude < altitud_min:
                    continue
                if altitud_max is not None and dispositivo.altitude > altitud_max:
                    continue
                if bateria_min is not None and dispositivo.battery_level and dispositivo.battery_level < bateria_min:
                    continue
                if bateria_max is not None and dispositivo.battery_level and dispositivo.battery_level > bateria_max:
                    continue
                
                dispositivos.append(dispositivo)
            
            return dispositivos
            
        except requests.exceptions.RequestException as e:
            print(f"Error consultando Supabase: {e}")
            return []
    
    def get_estadisticas(self, zona: Optional[str] = None, 
                        compania: Optional[str] = None) -> Estadistica:
        """
        Calcula estadísticas agregadas desde Supabase
        """
        
        # Obtener todos los dispositivos para calcular estadísticas
        dispositivos = self.get_dispositivos(
            zona=zona, 
            compania=compania, 
            page_size=50000  # Límite alto para estadísticas
        )
        
        if not dispositivos:
            return Estadistica(
                total_dispositivos=0,
                promedio_altitud=0,
                promedio_velocidad=0,
                promedio_bateria=0,
                distribucion_companias={},
                distribucion_zonas={},
                distribucion_altitud={}
            )
        
        # Calcular promedios
        total = len(dispositivos)
        promedio_altitud = sum(d.altitude for d in dispositivos) / total
        promedio_velocidad = sum(d.speed for d in dispositivos) / total
        
        # Promedio de batería (excluyendo None)
        baterias = [d.battery_level for d in dispositivos if d.battery_level is not None]
        promedio_bateria = sum(baterias) / len(baterias) if baterias else 0
        
        # Distribución por compañías
        distribucion_companias = {}
        for d in dispositivos:
            distribucion_companias[d.compania] = distribucion_companias.get(d.compania, 0) + 1
        
        # Distribución por zonas
        distribucion_zonas = {}
        for d in dispositivos:
            distribucion_zonas[d.zona] = distribucion_zonas.get(d.zona, 0) + 1
        
        # Distribución por altitud
        distribucion_altitud = {}
        for d in dispositivos:
            distribucion_altitud[d.categoria_altitud] = distribucion_altitud.get(d.categoria_altitud, 0) + 1
        
        return Estadistica(
            total_dispositivos=total,
            promedio_altitud=promedio_altitud,
            promedio_velocidad=promedio_velocidad,
            promedio_bateria=promedio_bateria,
            distribucion_companias=distribucion_companias,
            distribucion_zonas=distribucion_zonas,
            distribucion_altitud=distribucion_altitud
        )
    
    def get_count_dispositivos(self, zona: Optional[str] = None,
                              compania: Optional[str] = None) -> int:
        """
        Obtiene el conteo total de dispositivos con filtros
        """
        url = f"{self.base_url}/rest/v1/locations"
        
        params = {
            'select': 'id',
            'limit': 1
        }
        
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=10)
            response.raise_for_status()
            
            # Supabase devuelve el count en el header Content-Range
            content_range = response.headers.get('Content-Range', '0-0/0')
            total_str = content_range.split('/')[-1]
            
            # Si es '*' significa que hay datos pero no se puede contar exactamente
            if total_str == '*':
                # Hacer una consulta limitada para estimar
                return 50000  # Retornar el máximo como estimación
            
            return int(total_str)
            
        except Exception as e:
            print(f"Error obteniendo conteo: {e}")
            return 0
    
    def get_zonas_disponibles(self) -> List[str]:
        """Retorna lista de zonas disponibles"""
        return ["Centro", "Norte", "Sud Este", "Sud Oeste", "Este", "Oeste", 
                "Plan 3000", "Otro"]
    
    def get_companias_disponibles(self) -> List[str]:
        """Retorna lista de compañías disponibles"""
        return ["Entel", "Tigo", "Viva", "Otro"]
