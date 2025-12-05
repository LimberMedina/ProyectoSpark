"""
Modelo de datos para dispositivos
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Dispositivo:
    """Modelo de dispositivo móvil"""
    
    id: int
    device_name: str
    latitude: float
    longitude: float
    altitude: float
    speed: float
    battery_level: Optional[float]
    sim_operator: str
    network_type: str
    timestamp: datetime
    
    # Datos transformados
    compania: str
    categoria_altitud: str
    categoria_velocidad: str
    zona: str
    
    def to_dict(self):
        """Convierte el objeto a diccionario"""
        return {
            'id': self.id,
            'device_name': self.device_name,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'altitude': self.altitude,
            'speed': self.speed,
            'battery_level': self.battery_level,
            'sim_operator': self.sim_operator,
            'network_type': self.network_type,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'compania': self.compania,
            'categoria_altitud': self.categoria_altitud,
            'categoria_velocidad': self.categoria_velocidad,
            'zona': self.zona
        }
    
    def to_geojson_feature(self):
        """Convierte el dispositivo a una Feature de GeoJSON"""
        return {
            'type': 'Feature',
            'geometry': {
                'type': 'Point',
                'coordinates': [self.longitude, self.latitude]
            },
            'properties': {
                'id': self.id,
                'device_name': self.device_name,
                'altitude': self.altitude,
                'speed': self.speed,
                'battery_level': self.battery_level,
                'sim_operator': self.sim_operator,
                'network_type': self.network_type,
                'timestamp': self.timestamp.isoformat() if self.timestamp else None,
                'compania': self.compania,
                'categoria_altitud': self.categoria_altitud,
                'categoria_velocidad': self.categoria_velocidad,
                'zona': self.zona
            }
        }


@dataclass
class Estadistica:
    """Estadísticas agregadas"""
    
    total_dispositivos: int
    promedio_altitud: float
    promedio_velocidad: float
    promedio_bateria: float
    distribucion_companias: dict
    distribucion_zonas: dict
    distribucion_altitud: dict
    
    def to_dict(self):
        return {
            'total_dispositivos': self.total_dispositivos,
            'promedio_altitud': round(self.promedio_altitud, 2),
            'promedio_velocidad': round(self.promedio_velocidad, 2),
            'promedio_bateria': round(self.promedio_bateria, 2),
            'distribucion_companias': self.distribucion_companias,
            'distribucion_zonas': self.distribucion_zonas,
            'distribucion_altitud': self.distribucion_altitud
        }
