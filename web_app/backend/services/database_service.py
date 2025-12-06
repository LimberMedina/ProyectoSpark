"""
Servicio de acceso a datos PostgreSQL
"""
import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import datetime
from typing import List, Optional, Dict
from models.dispositivo import Dispositivo, Estadistica
from config import Config


class DatabaseService:
    """Servicio para consultas a PostgreSQL optimizadas para Big Data"""
    
    def __init__(self):
        self.config = Config()
        self.connection_params = {
            'host': self.config.POSTGRES_HOST,
            'port': self.config.POSTGRES_PORT,
            'database': self.config.POSTGRES_DB,
            'user': self.config.POSTGRES_USER,
            'password': self.config.POSTGRES_PASSWORD
        }
    
    def _get_connection(self):
        """Obtiene una conexión a la base de datos"""
        return psycopg2.connect(**self.connection_params)
    
    def get_dispositivos(self, 
                        zona: Optional[str] = None,
                        compania: Optional[str] = None,
                        altitud_min: Optional[float] = None,
                        altitud_max: Optional[float] = None,
                        bateria_min: Optional[float] = None,
                        bateria_max: Optional[float] = None,
                        signal_min: Optional[float] = None,
                        signal_max: Optional[float] = None,
                        lat_min: Optional[float] = None,
                        lat_max: Optional[float] = None,
                        lon_min: Optional[float] = None,
                        lon_max: Optional[float] = None,
                        page: int = 1,
                        page_size: int = 1000) -> List[Dispositivo]:
        """
        Obtiene dispositivos con filtros aplicados
        Optimizado con esquema estrella y JOIN de tablas dimensionales
        """
        
        query = """
            SELECT 
                f.medicion_id as id,
                d.device_name,
                f.latitude,
                f.longitude,
                f.altitude,
                f.speed,
                f.battery,
                f.signal,
                c.sim_operator,
                r.network_type,
                f.timestamp_original as timestamp,
                c.compania,
                f.categoria_altitud,
                f.categoria_velocidad,
                f.zona,
                dist.distrito_id,
                dist.nombre as distrito_nombre,
                mun.municipio_id,
                mun.nombre as municipio_nombre
            FROM fact_mediciones f
            INNER JOIN dim_dispositivo d ON f.dispositivo_key = d.dispositivo_key
            INNER JOIN dim_compania c ON f.compania_key = c.compania_key
            INNER JOIN dim_red r ON f.red_key = r.red_key
            LEFT JOIN dim_distrito dist ON f.distrito_key = dist.distrito_key
            LEFT JOIN dim_municipio mun ON f.municipio_key = mun.municipio_key
            WHERE 1=1
        """
        
        params = []
        
        # Aplicar filtros
        if zona:
            query += " AND f.zona = %s"
            params.append(zona)
        
        if compania:
            query += " AND c.compania = %s"
            params.append(compania)
        
        if altitud_min is not None:
            query += " AND f.altitude >= %s"
            params.append(altitud_min)
        
        if altitud_max is not None:
            query += " AND f.altitude <= %s"
            params.append(altitud_max)
        
        if bateria_min is not None:
            query += " AND f.battery >= %s"
            params.append(bateria_min)
        
        if bateria_max is not None:
            query += " AND f.battery <= %s"
            params.append(bateria_max)
        
        if signal_min is not None:
            query += " AND f.signal >= %s"
            params.append(signal_min)
        
        if signal_max is not None:
            query += " AND f.signal <= %s"
            params.append(signal_max)
        
        if lat_min is not None:
            query += " AND f.latitude >= %s"
            params.append(lat_min)
        
        if lat_max is not None:
            query += " AND f.latitude <= %s"
            params.append(lat_max)
        
        if lon_min is not None:
            query += " AND f.longitude >= %s"
            params.append(lon_min)
        
        if lon_max is not None:
            query += " AND f.longitude <= %s"
            params.append(lon_max)
        
        # Paginación - limitar máximo a 50000 registros
        page_size = min(page_size, 50000)
        offset = (page - 1) * page_size
        query += " ORDER BY f.timestamp_original DESC LIMIT %s OFFSET %s"
        params.extend([page_size, offset])
        
        conn = self._get_connection()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, params)
                rows = cursor.fetchall()
                
                dispositivos = []
                for row in rows:
                    dispositivos.append(Dispositivo(
                        id=row['id'],
                        device_name=row['device_name'],
                        latitude=float(row['latitude']),
                        longitude=float(row['longitude']),
                        altitude=float(row['altitude']),
                        speed=float(row['speed']),
                        battery_level=float(row['battery']) if row['battery'] else None,
                        signal=int(row['signal']) if row['signal'] is not None else None,
                        sim_operator=row['sim_operator'],
                        network_type=row['network_type'],
                        timestamp=row['timestamp'],
                        compania=row['compania'],
                        categoria_altitud=row['categoria_altitud'],
                        categoria_velocidad=row['categoria_velocidad'],
                        zona=row['zona'],
                        distrito_id=row['distrito_id'],
                        distrito_nombre=row['distrito_nombre'],
                        municipio_id=row['municipio_id'],
                        municipio_nombre=row['municipio_nombre']
                    ))
                
                return dispositivos
        finally:
            conn.close()
    
    def get_estadisticas(self, 
                        zona: Optional[str] = None,
                        compania: Optional[str] = None) -> Estadistica:
        """Obtiene estadísticas agregadas con filtros opcionales usando esquema estrella"""
        
        base_filter = "WHERE 1=1"
        params = []
        
        if zona:
            base_filter += " AND u.zona = %s"
            params.append(zona)
        
        if compania:
            base_filter += " AND c.compania = %s"
            params.append(compania)
        
        query = f"""
            SELECT 
                COUNT(*) as total,
                AVG(f.altitude) as avg_altitude,
                AVG(f.speed) as avg_speed,
                AVG(f.battery) as avg_battery
            FROM fact_mediciones f
            INNER JOIN dim_compania c ON f.compania_key = c.compania_key
            {base_filter}
        """
        
        conn = self._get_connection()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                # Estadísticas generales
                cursor.execute(query, params)
                stats = cursor.fetchone()
                
                # Distribución por compañía
                cursor.execute(f"""
                    SELECT c.compania, COUNT(*) as cantidad
                    FROM fact_mediciones f
                    INNER JOIN dim_compania c ON f.compania_key = c.compania_key
                    {base_filter}
                    GROUP BY c.compania
                    ORDER BY cantidad DESC
                """, params)
                dist_companias = {row['compania']: row['cantidad'] for row in cursor.fetchall()}
                
                # Distribución por zona
                cursor.execute(f"""
                    SELECT f.zona, COUNT(*) as cantidad
                    FROM fact_mediciones f
                    INNER JOIN dim_compania c ON f.compania_key = c.compania_key
                    {base_filter}
                    GROUP BY f.zona
                    ORDER BY cantidad DESC
                """, params)
                dist_zonas = {row['zona']: row['cantidad'] for row in cursor.fetchall()}
                
                # Distribución por altitud
                cursor.execute(f"""
                    SELECT f.categoria_altitud, COUNT(*) as cantidad
                    FROM fact_mediciones f
                    INNER JOIN dim_compania c ON f.compania_key = c.compania_key
                    {base_filter}
                    GROUP BY f.categoria_altitud
                    ORDER BY cantidad DESC
                """, params)
                dist_altitud = {row['categoria_altitud']: row['cantidad'] for row in cursor.fetchall()}
                
                # Distribución por distrito
                cursor.execute(f"""
                    SELECT dist.distrito_id, dist.nombre, COUNT(*) as cantidad
                    FROM fact_mediciones f
                    LEFT JOIN dim_distrito dist ON f.distrito_key = dist.distrito_key
                    INNER JOIN dim_compania c ON f.compania_key = c.compania_key
                    {base_filter}
                    GROUP BY dist.distrito_id, dist.nombre
                    ORDER BY cantidad DESC
                """, params)
                dist_distritos = {
                    f"{row['distrito_id']} - {row['nombre']}" if row['distrito_id'] else "Sin distrito": row['cantidad'] 
                    for row in cursor.fetchall()
                }
                
                return Estadistica(
                    total_dispositivos=stats['total'],
                    promedio_altitud=float(stats['avg_altitude'] or 0),
                    promedio_velocidad=float(stats['avg_speed'] or 0),
                    promedio_bateria=float(stats['avg_battery'] or 0),
                    distribucion_companias=dist_companias,
                    distribucion_zonas=dist_zonas,
                    distribucion_altitud=dist_altitud,
                    distribucion_distritos=dist_distritos
                )
        finally:
            conn.close()
    
    def get_zonas_disponibles(self) -> List[str]:
        """Obtiene lista de zonas únicas desde fact_mediciones"""
        query = "SELECT DISTINCT zona FROM fact_mediciones ORDER BY zona"
        
        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(query)
                return [row[0] for row in cursor.fetchall()]
        finally:
            conn.close()
    
    def get_companias_disponibles(self) -> List[str]:
        """Obtiene lista de compañías únicas desde dimensión"""
        query = "SELECT DISTINCT compania FROM dim_compania ORDER BY compania"
        
        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(query)
                return [row[0] for row in cursor.fetchall()]
        finally:
            conn.close()
    
    def get_count_dispositivos(self, **filters) -> int:
        """Obtiene el conteo total de dispositivos con filtros usando esquema estrella"""
        query = """
            SELECT COUNT(*) 
            FROM fact_mediciones f
            INNER JOIN dim_compania c ON f.compania_key = c.compania_key
            WHERE 1=1
        """
        params = []
        
        if filters.get('zona'):
            query += " AND u.zona = %s"
            params.append(filters['zona'])
        
        if filters.get('compania'):
            query += " AND c.compania = %s"
            params.append(filters['compania'])
        
        conn = self._get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(query, params)
                return cursor.fetchone()[0]
        finally:
            conn.close()
