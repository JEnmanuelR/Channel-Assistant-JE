import sqlite3
import logging
from datetime import datetime
from config import Config

def get_db_connection():
    """Obtener conexión a la base de datos"""
    conn = sqlite3.connect('contenidos.db', check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    return conn

def init_database():
    """Inicializar base de datos con todas las tablas necesarias"""
    conn = get_db_connection()
    c = conn.cursor()
    
    # Tabla principal de contenidos
    c.execute('''CREATE TABLE IF NOT EXISTS contenidos
                 (codigo TEXT PRIMARY KEY, 
                  nombre TEXT,
                  descripcion TEXT,
                  tipo TEXT,
                  file_id_portada TEXT,
                  file_type_portada TEXT,
                  message_id_portada INTEGER,
                  file_id_contenido TEXT,
                  file_type_contenido TEXT,
                  message_id_contenido INTEGER,
                  descripcion_contenido TEXT,
                  temporada INTEGER,
                  capitulo INTEGER,
                  fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Tabla: Estadísticas de usuarios
    c.execute('''CREATE TABLE IF NOT EXISTS user_stats
                 (user_id INTEGER PRIMARY KEY,
                  username TEXT,
                  first_name TEXT,
                  last_name TEXT,
                  start_count INTEGER DEFAULT 0,
                  content_requests INTEGER DEFAULT 0,
                  first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Tabla: Registro de contenido enviado
    c.execute('''CREATE TABLE IF NOT EXISTS content_delivery
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  codigo_contenido TEXT,
                  fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY(codigo_contenido) REFERENCES contenidos(codigo))''')
    
    # Tabla: Registro de donaciones
    c.execute('''CREATE TABLE IF NOT EXISTS donations
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  username TEXT,
                  first_name TEXT,
                  amount REAL DEFAULT NULL,
                  currency TEXT DEFAULT NULL,
                  transaction_hash TEXT DEFAULT NULL,
                  status TEXT DEFAULT 'pending',
                  notification_sent BOOLEAN DEFAULT FALSE,
                  fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Índices para optimización
    c.execute('''CREATE INDEX IF NOT EXISTS idx_contenidos_codigo ON contenidos(codigo)''')
    c.execute('''CREATE INDEX IF NOT EXISTS idx_user_stats_user_id ON user_stats(user_id)''')
    c.execute('''CREATE INDEX IF NOT EXISTS idx_content_delivery_user_id ON content_delivery(user_id)''')
    c.execute('''CREATE INDEX IF NOT EXISTS idx_content_delivery_fecha ON content_delivery(fecha)''')
    c.execute('''CREATE INDEX IF NOT EXISTS idx_donations_user_id ON donations(user_id)''')
    c.execute('''CREATE INDEX IF NOT EXISTS idx_donations_fecha ON donations(fecha)''')
    
    conn.commit()
    conn.close()
    logging.info("✅ Base de datos inicializada con índices")

def eliminar_contenido(codigo):
    """Eliminar contenido por código"""
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        # Verificar si existe el contenido
        c.execute("SELECT nombre FROM contenidos WHERE codigo = ?", (codigo,))
        contenido = c.fetchone()
        
        if not contenido:
            return False, "Contenido no encontrado"
        
        # Eliminar entregas relacionadas
        c.execute("DELETE FROM content_delivery WHERE codigo_contenido = ?", (codigo,))
        
        # Eliminar el contenido
        c.execute("DELETE FROM contenidos WHERE codigo = ?", (codigo,))
        
        conn.commit()
        conn.close()
        
        return True, f"Contenido '{contenido['nombre']}' eliminado exitosamente"
        
    except Exception as e:
        conn.rollback()
        conn.close()
        return False, f"Error al eliminar contenido: {str(e)}"