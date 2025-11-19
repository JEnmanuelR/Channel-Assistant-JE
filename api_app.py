from flask import Flask, render_template, jsonify, request
import sqlite3
from datetime import datetime, timedelta
from config import Config

app = Flask(__name__)
app.secret_key = Config.SECRET_KEY

def get_db_connection():
    conn = sqlite3.connect('contenidos.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    """Página principal del panel web"""
    conn = get_db_connection()
    
    # Estadísticas rápidas
    stats = {
        'total_contenidos': conn.execute('SELECT COUNT(*) as total FROM contenidos').fetchone()['total'],
        'contenidos_completos': conn.execute('SELECT COUNT(*) as total FROM contenidos WHERE file_id_contenido IS NOT NULL').fetchone()['total'],
        'total_usuarios': conn.execute('SELECT COUNT(*) as total FROM user_stats').fetchone()['total'],
        'entregas_hoy': conn.execute("SELECT COUNT(*) as total FROM content_delivery WHERE fecha > datetime('now', '-1 day')").fetchone()['total'],
        'usuarios_activos': conn.execute("SELECT COUNT(*) as total FROM user_stats WHERE last_seen > datetime('now', '-30 days')").fetchone()['total']
    }
    
    # Últimos contenidos
    ultimos_contenidos = conn.execute('''SELECT codigo, nombre, tipo, file_type_contenido, fecha_creacion
                                        FROM contenidos 
                                        ORDER BY fecha_creacion DESC 
                                        LIMIT 10''').fetchall()
    
    # Usuarios más activos
    usuarios_activos = conn.execute('''SELECT username, first_name, content_requests, last_seen
                                      FROM user_stats 
                                      ORDER BY content_requests DESC 
                                      LIMIT 10''').fetchall()
    
    conn.close()
    
    return render_template('index.html', 
                         stats=stats,
                         contenidos=ultimos_contenidos,
                         usuarios=usuarios_activos,
                         project_name=Config.PROJECT_NAME)

@app.route('/contenidos')
def contenidos():
    """Página de gestión de contenidos"""
    page = request.args.get('page', 1, type=int)
    limit = 20
    offset = (page - 1) * limit
    
    conn = get_db_connection()
    
    contenidos = conn.execute('''SELECT codigo, nombre, tipo, file_type_portada, 
                                        file_type_contenido, fecha_creacion
                                 FROM contenidos 
                                 ORDER BY fecha_creacion DESC 
                                 LIMIT ? OFFSET ?''', (limit, offset)).fetchall()
    
    total = conn.execute('SELECT COUNT(*) as total FROM contenidos').fetchone()['total']
    
    conn.close()
    
    return render_template('contenidos.html',
                         contenidos=contenidos,
                         pagination={
                             'page': page,
                             'limit': limit,
                             'total': total,
                             'pages': (total + limit - 1) // limit
                         })

@app.route('/usuarios')
def usuarios():
    """Página de gestión de usuarios"""
    page = request.args.get('page', 1, type=int)
    limit = 20
    offset = (page - 1) * limit
    
    conn = get_db_connection()
    
    usuarios = conn.execute('''SELECT user_id, username, first_name, last_name,
                                      content_requests, first_seen, last_seen
                               FROM user_stats 
                               ORDER BY content_requests DESC 
                               LIMIT ? OFFSET ?''', (limit, offset)).fetchall()
    
    total = conn.execute('SELECT COUNT(*) as total FROM user_stats').fetchone()['total']
    
    conn.close()
    
    return render_template('usuarios.html',
                         usuarios=usuarios,
                         pagination={
                             'page': page,
                             'limit': limit,
                             'total': total,
                             'pages': (total + limit - 1) // limit
                         })

@app.route('/estadisticas')
def estadisticas():
    """Página de estadísticas detalladas"""
    conn = get_db_connection()
    
    # Estadísticas generales
    stats = {
        'total_contenidos': conn.execute('SELECT COUNT(*) FROM contenidos').fetchone()[0],
        'completos': conn.execute('SELECT COUNT(*) FROM contenidos WHERE file_id_contenido IS NOT NULL').fetchone()[0],
        'total_usuarios': conn.execute('SELECT COUNT(*) FROM user_stats').fetchone()[0],
        'usuarios_activos': conn.execute("SELECT COUNT(*) FROM user_stats WHERE last_seen > datetime('now', '-30 days')").fetchone()[0],
        'total_entregas': conn.execute('SELECT COUNT(*) FROM content_delivery').fetchone()[0],
        'entregas_hoy': conn.execute("SELECT COUNT(*) FROM content_delivery WHERE fecha > datetime('now', '-1 day')").fetchone()[0]
    }
    
    # Contenido más popular
    popular = conn.execute('''SELECT codigo_contenido, COUNT(*) as entregas
                             FROM content_delivery 
                             GROUP BY codigo_contenido 
                             ORDER BY entregas DESC 
                             LIMIT 10''').fetchall()
    
    # Entregas por día (últimos 7 días)
    entregas_dia = conn.execute('''SELECT date(fecha) as dia, COUNT(*) as cantidad
                                   FROM content_delivery 
                                   WHERE fecha > datetime('now', '-7 days')
                                   GROUP BY dia 
                                   ORDER BY dia''').fetchall()
    
    conn.close()
    
    return render_template('estadisticas.html',
                         stats=stats,
                         popular=popular,
                         entregas_dia=entregas_dia)

@app.route('/api/contenido/<codigo>', methods=['DELETE'])
def eliminar_contenido(codigo):
    """API para eliminar contenido"""
    conn = get_db_connection()
    
    try:
        # Obtener nombre antes de eliminar
        contenido = conn.execute('SELECT nombre FROM contenidos WHERE codigo = ?', (codigo,)).fetchone()
        if not contenido:
            return jsonify({'success': False, 'message': 'Contenido no encontrado'})
        
        # Eliminar entregas relacionadas
        conn.execute('DELETE FROM content_delivery WHERE codigo_contenido = ?', (codigo,))
        
        # Eliminar contenido
        conn.execute('DELETE FROM contenidos WHERE codigo = ?', (codigo,))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True, 
            'message': f"Contenido '{contenido['nombre']}' eliminado exitosamente"
        })
        
    except Exception as e:
        conn.rollback()
        conn.close()
        return jsonify({'success': False, 'message': str(e)})

if __name__ == '__main__':
    app.run(host=Config.WEB_HOST, port=Config.WEB_PORT, debug=False)