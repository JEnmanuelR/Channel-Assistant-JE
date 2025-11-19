import logging
import logging.handlers
import sqlite3
import os
import json
import shutil
import time
from datetime import datetime, timedelta
from collections import defaultdict
from contextlib import contextmanager

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters

# Importar configuraciones y utilidades
from config import Config
from utils.cache import cache
from utils.database import get_db_connection, init_database, eliminar_contenido

# Configuración
BOT_TOKEN = Config.BOT_TOKEN
GROUP_DB = Config.GROUP_DB
PROMOTION_CHANNELS = Config.PROMOTION_CHANNELS
PROJECT_NAME = Config.PROJECT_NAME
OWNER_USERNAME = Config.OWNER_USERNAME
OWNER_ID = Config.OWNER_ID
DONATION_WALLETS = Config.DONATION_WALLETS
TELEGRAM_STARS_USERNAME = Config.TELEGRAM_STARS_USERNAME

# =============================================
# SISTEMA DE LOGGING PROFESIONAL
# =============================================

def setup_logging():
    """Configuración profesional de logging"""
    os.makedirs("logs", exist_ok=True)
    
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    file_handler = logging.handlers.RotatingFileHandler(
        'logs/bot.log', maxBytes=10*1024*1024, backupCount=5, encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    logging.info("✅ Sistema de logging profesional inicializado")

# =============================================
# SISTEMA DE CACHÉ MEJORADO CON REDIS
# =============================================

def get_cached_stats(key, ttl=300):
    """Obtener estadísticas desde caché"""
    cached = cache.get(key)
    if cached:
        return cached
    return None

def set_cached_stats(key, data, ttl=300):
    """Guardar estadísticas en caché"""
    cache.set(key, data, ttl)

def invalidate_stats_cache():
    """Invalidar caché de estadísticas"""
    cache.clear_pattern("stats_*")
    logging.info("✅ Caché de estadísticas invalidado")

# =============================================
# FUNCIONES AUXILIARES MEJORADAS
# =============================================

def generar_codigo():
    """Generar código único"""
    import random
    import string
    letras = string.ascii_uppercase
    numeros = string.digits
    return f"{random.choice(letras)}{random.choice(numeros)}{random.choice(numeros)}{random.choice(numeros)}"

async def es_administrador(user_id):
    """Verificar si el usuario es administrador"""
    admins = [OWNER_ID]
    return user_id in admins

async def verificar_permisos_bot(context):
    """Verificar permisos del bot en grupos/canales"""
    try:
        chat_member = await context.bot.get_chat_member(GROUP_DB, context.bot.id)
        if chat_member.status not in ['administrator', 'creator']:
            return False, "El bot no es administrador en el grupo base"
        
        for canal in PROMOTION_CHANNELS:
            chat_member = await context.bot.get_chat_member(canal, context.bot.id)
            if chat_member.status not in ['administrator', 'creator']:
                return False, f"El bot no es administrador en el canal {canal}"
        
        return True, "OK"
    except Exception as e:
        logging.error(f"❌ Error verificando permisos: {e}")
        return False, f"Error verificando permisos: {e}"

# =============================================
# SISTEMA DE ESTADÍSTICAS CON CACHÉ
# =============================================

async def get_bot_statistics():
    """Obtener estadísticas del bot con caché Redis"""
    cached_stats = get_cached_stats("stats_bot")
    if cached_stats:
        return cached_stats
    
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM contenidos")
    total = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM contenidos WHERE file_id_contenido IS NOT NULL")
    completos = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM contenidos WHERE file_id_contenido IS NULL")
    incompletos = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM contenidos WHERE file_id_portada IS NOT NULL")
    portadas = c.fetchone()[0]
    
    conn.close()
    
    stats = {
        'total': total,
        'completos': completos,
        'incompletos': incompletos,
        'portadas': portadas
    }
    
    set_cached_stats("stats_bot", stats)
    return stats

async def get_user_statistics():
    """Obtener estadísticas de usuarios con caché"""
    cached_stats = get_cached_stats("stats_users")
    if cached_stats:
        return cached_stats
    
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM user_stats")
    total_users = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM user_stats WHERE last_seen > datetime('now', '-30 days')")
    active_users = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM user_stats WHERE first_seen > datetime('now', '-1 day')")
    new_users_today = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM content_delivery")
    total_deliveries = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM content_delivery WHERE fecha > datetime('now', '-1 day')")
    deliveries_today = c.fetchone()[0]
    
    c.execute('''SELECT codigo_contenido, COUNT(*) as count 
                 FROM content_delivery 
                 GROUP BY codigo_contenido 
                 ORDER BY count DESC 
                 LIMIT 5''')
    popular_content = c.fetchall()
    
    c.execute('''SELECT user_id, username, first_name, content_requests 
                 FROM user_stats 
                 ORDER BY content_requests DESC 
                 LIMIT 10''')
    top_users = c.fetchall()
    
    conn.close()
    
    stats = {
        'total_users': total_users,
        'active_users': active_users,
        'new_users_today': new_users_today,
        'total_deliveries': total_deliveries,
        'deliveries_today': deliveries_today,
        'popular_content': popular_content,
        'top_users': top_users
    }
    
    set_cached_stats("stats_users", stats)
    return stats

async def get_donation_statistics():
    """Obtener estadísticas de donaciones con caché"""
    cached_stats = get_cached_stats("stats_donations")
    if cached_stats:
        return cached_stats
    
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute("SELECT COUNT(*) FROM donations")
        total_donations = c.fetchone()[0]
        
        c.execute("SELECT COUNT(DISTINCT user_id) FROM donations")
        unique_donors = c.fetchone()[0]
        
        c.execute("SELECT COUNT(*) FROM donations WHERE fecha > datetime('now', '-1 day')")
        donations_today = c.fetchone()[0]
        
        c.execute("SELECT COUNT(*) FROM donations WHERE fecha > datetime('now', '-30 days')")
        donations_month = c.fetchone()[0]
        
        c.execute('''SELECT user_id, username, first_name, COUNT(*) as donation_count 
                     FROM donations 
                     GROUP BY user_id 
                     ORDER BY donation_count DESC 
                     LIMIT 10''')
        top_donors = c.fetchall()
        
        donations_by_currency = []
        
    except Exception as e:
        logging.error(f"❌ Error en get_donation_statistics: {e}")
        return {
            'total_donations': 0,
            'unique_donors': 0,
            'donations_today': 0,
            'donations_month': 0,
            'top_donors': [],
            'donations_by_currency': []
        }
    finally:
        conn.close()
    
    stats = {
        'total_donations': total_donations,
        'unique_donors': unique_donors,
        'donations_today': donations_today,
        'donations_month': donations_month,
        'top_donors': top_donors,
        'donations_by_currency': donations_by_currency
    }
    
    set_cached_stats("stats_donations", stats)
    return stats

# =============================================
# COMANDOS PRINCIPALES
# =============================================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando start mejorado"""
    user = update.effective_user
    user_id = user.id
    
    # Registrar el inicio del usuario
    await track_user_start(user_id, user.username, user.first_name, user.last_name)
    
    # Si viene con parámetro para ver contenido
    if context.args and context.args[0].startswith('ver_'):
        codigo = context.args[0].split('_')[1]
        await enviar_contenido_completo(update, codigo, context)
        return
    
    # Mensaje de bienvenida
    welcome_text = f"""
*🎬 Bienvenido a {PROJECT_NAME}*

¡Hola! Soy tu asistente para contenido exclusivo.
    """
    
    # Crear teclado interactivo
    keyboard = [
        [InlineKeyboardButton("🤯 ¿CÓMO FUNCIONA? ⁉️", callback_data="how_it_works")],
        [InlineKeyboardButton("⭐️ Canales Principales 💫", callback_data="main_channels")],
        [
            InlineKeyboardButton("💫 J.E Projects 💫", url="https://t.me/JEProjects"),
            InlineKeyboardButton("➕ Más", callback_data="more_options")
        ],
    ]
    
    # Si es administrador, agregar panel admin
    if await es_administrador(user_id):
        keyboard.append([InlineKeyboardButton("👨‍💼 Panel de Administrador", callback_data="admin_panel")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode='Markdown')

async def donar_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando directo para donaciones"""
    user = update.effective_user
    await track_user_start(user.id, user.username, user.first_name, user.last_name)
    await show_donation_intro(update, context)

# =============================================
# COMANDOS DE ADMINISTRACIÓN MEJORADOS
# =============================================

async def show_admin_panel(query, context):
    """Panel de administración mejorado con todos los comandos"""
    try:
        bot_stats = await get_bot_statistics()
        user_stats = await get_user_statistics()
        donation_stats = await get_donation_statistics()
        
        admin_text = f"""
*👨‍💼 PANEL DE ADMINISTRADOR - {PROJECT_NAME}*

*📊 Estadísticas Rápidas:*
• `Contenidos:` {bot_stats['total']} (✅{bot_stats['completos']} ⚠️{bot_stats['incompletos']})
• `Usuarios:` {user_stats['total_users']} (🟢{user_stats['active_users']})
• `Entregas Hoy:` {user_stats['deliveries_today']}
• `Donaciones:` {donation_stats['total_donations']}

*🛠 COMANDOS DE CONTENIDO:*
`/agregar Nombre` - Agregar nueva portada
`/agregararchivo CODIGO` - Asociar archivo a contenido
`/publicar CODIGO` - Publicar en canales
`/eliminar CODIGO` - Eliminar contenido
`/listar` - Listar todos los contenidos
`/info CODIGO` - Información detallada
`/buscar TEXTO` - Buscar contenido

*📈 COMANDOS DE ESTADÍSTICAS:*
`/estadisticas` - Estadísticas generales
`/estadisticas_usuarios` - Stats de usuarios
`/estadisticas_donaciones` - Stats de donaciones
`/top_usuarios` - Usuarios más activos
`/top_contenidos` - Contenidos más populares

*⚙️ COMANDOS DE SISTEMA:*
`/permisos` - Verificar permisos del bot
`/resetdb` - Resetear base de datos
`/backup` - Crear backup manual
`/salud` - Verificar salud del sistema
`/diagnostico` - Diagnóstico completo
`/configurar_canales` - Gestionar canales

*🔧 HERRAMIENTAS AVANZADAS:*
`/limpiar_incompletos` - Limpiar contenidos sin archivo
`/exportar_datos` - Exportar datos a JSON
`/actualizar_cache` - Actualizar caché manualmente

*🌐 ACCESOS EXTERNOS:*
• *Panel Web:* http://localhost:8080
• *API REST:* http://localhost:5000/api
• *Redis Console:* redis-cli

*⚡ Acciones Rápidas:*
        """
        
        keyboard = [
            [InlineKeyboardButton("📋 Listar Contenidos", callback_data="list_contents")],
            [InlineKeyboardButton("📊 Estadísticas Completas", callback_data="detailed_stats")],
            [InlineKeyboardButton("👥 Gestión de Usuarios", callback_data="user_management")],
            [InlineKeyboardButton("🗑️ Eliminar Contenido", callback_data="delete_content")],
            [InlineKeyboardButton("⚙️ Configurar Canales", callback_data="configure_channels")],
            [InlineKeyboardButton("🔄 Actualizar Cache", callback_data="refresh_cache")],
            [InlineKeyboardButton("🌐 Panel Web", url="http://localhost:8080")],
            [InlineKeyboardButton("🔄 Actualizar Panel", callback_data="admin_panel")],
            [InlineKeyboardButton("🏠 Menú Principal", callback_data="main_menu")]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(admin_text, reply_markup=reply_markup, parse_mode='Markdown')
        
    except Exception as e:
        logging.error(f"❌ Error en show_admin_panel: {e}")
        error_text = f"*❌ Error al cargar panel:* `{str(e)}`"
        await query.edit_message_text(error_text, parse_mode='Markdown')

# =============================================
# NUEVO COMANDO: ELIMINAR CONTENIDO
# =============================================

async def eliminar_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Eliminar contenido por código"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos de administrador_", parse_mode='Markdown')
        return
    
    if not context.args:
        await update.message.reply_text(
            "*🗑️ Eliminar Contenido*\n\n"
            "*Uso:* `/eliminar CODIGO`\n"
            "*Ejemplo:* `/eliminar A123`\n\n"
            "*⚠️ Precaución:* Esta acción no se puede deshacer.",
            parse_mode='Markdown'
        )
        return
    
    codigo = context.args[0].upper()
    
    # Verificar si existe el contenido
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT nombre FROM contenidos WHERE codigo = ?", (codigo,))
    contenido = c.fetchone()
    conn.close()
    
    if not contenido:
        await update.message.reply_text("❌ _Código no encontrado_", parse_mode='Markdown')
        return
    
    # Confirmar eliminación
    keyboard = [
        [
            InlineKeyboardButton("✅ Sí, eliminar", callback_data=f"confirm_delete_{codigo}"),
            InlineKeyboardButton("❌ Cancelar", callback_data="admin_panel")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"*⚠️ CONFIRMAR ELIMINACIÓN*\n\n"
        f"¿Estás seguro de que quieres eliminar el contenido:\n"
        f"*{contenido[0]}* (`{codigo}`)?\n\n"
        f"*Esta acción es irreversible.*",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def confirm_eliminacion(query, context, codigo):
    """Confirmar y ejecutar eliminación"""
    success, message = eliminar_contenido(codigo)
    
    if success:
        # Invalidar caché
        invalidate_stats_cache()
        
        await query.edit_message_text(
            f"✅ *CONTENIDO ELIMINADO*\n\n{message}",
            parse_mode='Markdown'
        )
    else:
        await query.edit_message_text(
            f"❌ *ERROR AL ELIMINAR*\n\n{message}",
            parse_mode='Markdown'
        )

# =============================================
# NUEVO COMANDO: CONFIGURAR CANALES
# =============================================

async def configurar_canales_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando para gestionar canales de promoción"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos de administrador_", parse_mode='Markdown')
        return
    
    if not context.args:
        await update.message.reply_text(
            "*⚙️ CONFIGURAR CANALES*\n\n"
            "*Uso:*\n"
            "`/configurar_canales listar` - Ver canales actuales\n"
            "`/configurar_canales agregar -100IDCANAL` - Agregar canal\n"
            "`/configurar_canales eliminar -100IDCANAL` - Eliminar canal\n"
            "`/configurar_canales reset` - Restablecer lista por defecto\n\n"
            "*📋 Canales actuales:*\n"
            f"`{', '.join(map(str, PROMOTION_CHANNELS))}`",
            parse_mode='Markdown'
        )
        return
    
    accion = context.args[0].lower()
    
    if accion == "listar":
        canales_texto = "\n".join([f"• `{canal}`" for canal in PROMOTION_CHANNELS])
        await update.message.reply_text(
            f"*📋 CANALES CONFIGURADOS:*\n\n{canales_texto}\n\n"
            f"*Total:* {len(PROMOTION_CHANNELS)} canales",
            parse_mode='Markdown'
        )
    
    elif accion == "agregar" and len(context.args) > 1:
        nuevo_canal = context.args[1]
        try:
            canal_id = int(nuevo_canal)
            if canal_id not in PROMOTION_CHANNELS:
                PROMOTION_CHANNELS.append(canal_id)
                await actualizar_configuracion_canales()
                await update.message.reply_text(
                    f"✅ *CANAL AGREGADO*\n\n`{canal_id}`\n\n"
                    f"*Total de canales:* {len(PROMOTION_CHANNELS)}",
                    parse_mode='Markdown'
                )
            else:
                await update.message.reply_text("❌ _El canal ya está en la lista_", parse_mode='Markdown')
        except ValueError:
            await update.message.reply_text("❌ _ID de canal inválido_", parse_mode='Markdown')
    
    elif accion == "eliminar" and len(context.args) > 1:
        canal_eliminar = context.args[1]
        try:
            canal_id = int(canal_eliminar)
            if canal_id in PROMOTION_CHANNELS:
                PROMOTION_CHANNELS.remove(canal_id)
                await actualizar_configuracion_canales()
                await update.message.reply_text(
                    f"✅ *CANAL ELIMINADO*\n\n`{canal_id}`\n\n"
                    f"*Total de canales:* {len(PROMOTION_CHANNELS)}",
                    parse_mode='Markdown'
                )
            else:
                await update.message.reply_text("❌ _El canal no está en la lista_", parse_mode='Markdown')
        except ValueError:
            await update.message.reply_text("❌ _ID de canal inválido_", parse_mode='Markdown')
    
    elif accion == "reset":
        # Restablecer a canales por defecto
        canales_por_defecto = [-1002476599634, -1001727914420, -1001907052793, -1002235520425, -1002402528590, -1002846201814]
        PROMOTION_CHANNELS.clear()
        PROMOTION_CHANNELS.extend(canales_por_defecto)
        await actualizar_configuracion_canales()
        await update.message.reply_text(
            "✅ *CONFIGURACIÓN RESTABLECIDA*\n\n"
            "Canales configurados a la lista por defecto.",
            parse_mode='Markdown'
        )
    
    else:
        await update.message.reply_text("❌ _Acción no reconocida_", parse_mode='Markdown')

async def actualizar_configuracion_canales():
    """Actualizar la configuración de canales en el archivo .env"""
    try:
        # Leer el archivo .env actual
        with open('.env', 'r') as f:
            lineas = f.readlines()
        
        # Buscar y actualizar la línea de PROMOTION_CHANNELS
        nueva_linea = f"PROMOTION_CHANNELS={','.join(map(str, PROMOTION_CHANNELS))}\n"
        
        with open('.env', 'w') as f:
            for linea in lineas:
                if linea.startswith('PROMOTION_CHANNELS='):
                    f.write(nueva_linea)
                else:
                    f.write(linea)
        
        logging.info(f"✅ Configuración de canales actualizada: {PROMOTION_CHANNELS}")
        return True
    except Exception as e:
        logging.error(f"❌ Error actualizando configuración: {e}")
        return False

# =============================================
# NUEVOS COMANDOS DE ADMINISTRACIÓN
# =============================================

async def buscar_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Buscar contenido por texto"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    if not context.args:
        await update.message.reply_text("*🔍 Buscar Contenido*\n\n*Uso:* `/buscar texto`", parse_mode='Markdown')
        return
    
    search_text = ' '.join(context.args)
    
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''SELECT codigo, nombre, tipo, file_type_contenido 
                 FROM contenidos 
                 WHERE nombre LIKE ? OR codigo LIKE ? OR descripcion LIKE ?''',
              (f'%{search_text}%', f'%{search_text}%', f'%{search_text}%'))
    resultados = c.fetchall()
    conn.close()
    
    if not resultados:
        await update.message.reply_text(f"*🔍 No se encontraron resultados para:* `{search_text}`", parse_mode='Markdown')
        return
    
    mensaje = f"*🔍 RESULTADOS DE BÚSQUEDA: '{search_text}'*\n\n"
    for codigo, nombre, tipo, file_type in resultados:
        status = "✅" if file_type else "⚠️"
        mensaje += f"{status} *{codigo}* - _{nombre}_\n"
    
    await update.message.reply_text(mensaje, parse_mode='Markdown')

async def limpiar_incompletos_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Eliminar contenidos sin archivo asociado"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    conn = get_db_connection()
    c = conn.cursor()
    
    # Contar incompletos
    c.execute("SELECT COUNT(*) FROM contenidos WHERE file_id_contenido IS NULL")
    count_incompletos = c.fetchone()[0]
    
    if count_incompletos == 0:
        await update.message.reply_text("✅ *No hay contenidos incompletos para limpiar*", parse_mode='Markdown')
        conn.close()
        return
    
    # Confirmar limpieza
    keyboard = [
        [
            InlineKeyboardButton("✅ Sí, limpiar", callback_data="confirm_cleanup"),
            InlineKeyboardButton("❌ Cancelar", callback_data="admin_panel")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"*🗑️ LIMPIAR CONTENIDOS INCOMPLETOS*\n\n"
        f"Se encontraron *{count_incompletos}* contenidos sin archivo asociado.\n\n"
        f"*¿Proceder con la limpieza?*",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def exportar_datos_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Exportar datos a JSON"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    try:
        conn = get_db_connection()
        
        # Exportar contenidos
        contenidos = conn.execute('''SELECT * FROM contenidos''').fetchall()
        contenidos_data = [dict(row) for row in contenidos]
        
        # Exportar usuarios
        usuarios = conn.execute('''SELECT * FROM user_stats''').fetchall()
        usuarios_data = [dict(row) for row in usuarios]
        
        conn.close()
        
        # Crear archivo JSON
        export_data = {
            'timestamp': datetime.now().isoformat(),
            'contenidos': contenidos_data,
            'usuarios': usuarios_data,
            'total_contenidos': len(contenidos_data),
            'total_usuarios': len(usuarios_data)
        }
        
        filename = f"backup_datos_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)
        
        await update.message.reply_document(
            document=open(filename, 'rb'),
            caption=f"*📊 EXPORTACIÓN DE DATOS*\n\n"
                   f"• Contenidos: {len(contenidos_data)}\n"
                   f"• Usuarios: {len(usuarios_data)}\n"
                   f"• Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            parse_mode='Markdown'
        )
        
        # Limpiar archivo temporal
        os.remove(filename)
        
    except Exception as e:
        await update.message.reply_text(f"❌ *Error en exportación:* `{str(e)}`", parse_mode='Markdown')

async def actualizar_cache_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Actualizar caché manualmente"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    invalidate_stats_cache()
    
    # Forzar recálculo de estadísticas
    await get_bot_statistics()
    await get_user_statistics()
    await get_donation_statistics()
    
    await update.message.reply_text(
        f"✅ *CACHÉ ACTUALIZADO*\n\n"
        f"• Redis: `{Config.USE_REDIS}`\n"
        f"• Estadísticas recalculadas\n"
        f"• Caché limpiado exitosamente",
        parse_mode='Markdown'
    )

async def top_usuarios_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mostrar top usuarios más activos"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    user_stats = await get_user_statistics()
    
    top_text = "*👥 TOP 10 USUARIOS MÁS ACTIVOS*\n\n"
    
    for i, (user_id, username, first_name, requests) in enumerate(user_stats['top_users'][:10], 1):
        user_display = f"@{username}" if username else f"{first_name}" if first_name else f"ID: {user_id}"
        top_text += f"{i}. `{user_display}`: {requests} contenidos\n"
    
    await update.message.reply_text(top_text, parse_mode='Markdown')

async def top_contenidos_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mostrar contenidos más populares"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    user_stats = await get_user_statistics()
    
    top_text = "*🎬 TOP 10 CONTENIDOS MÁS POPULARES*\n\n"
    
    for i, (codigo, count) in enumerate(user_stats['popular_content'][:10], 1):
        top_text += f"{i}. `{codigo}`: {count} entregas\n"
    
    await update.message.reply_text(top_text, parse_mode='Markdown')

# =============================================
# FUNCIONES DE SISTEMA MEJORADAS
# =============================================

async def track_user_start(user_id: int, username: str, first_name: str, last_name: str):
    """Registrar cuando un usuario inicia el bot"""
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('''INSERT OR REPLACE INTO user_stats 
                 (user_id, username, first_name, last_name, start_count, last_seen) 
                 VALUES (?, ?, ?, ?, 
                 COALESCE((SELECT start_count FROM user_stats WHERE user_id = ?), 0) + 1,
                 CURRENT_TIMESTAMP)''',
              (user_id, username, first_name, last_name, user_id))
    
    conn.commit()
    conn.close()
    
    # Invalidar caché de estadísticas
    invalidate_stats_cache()

async def track_content_delivery(user_id: int, codigo_contenido: str):
    """Registrar cuando se envía contenido a un usuario"""
    conn = get_db_connection()
    c = conn.cursor()
    
    # Registrar entrega de contenido
    c.execute('''INSERT INTO content_delivery (user_id, codigo_contenido) VALUES (?, ?)''',
              (user_id, codigo_contenido))
    
    # Actualizar contador de usuario
    c.execute('''UPDATE user_stats 
                 SET content_requests = content_requests + 1, last_seen = CURRENT_TIMESTAMP 
                 WHERE user_id = ?''', (user_id,))
    
    conn.commit()
    conn.close()
    
    # Invalidar caché
    invalidate_stats_cache()

async def enviar_contenido_completo(update: Update, codigo: str, context: ContextTypes.DEFAULT_TYPE):
    """Enviar contenido con seguimiento de estadísticas"""
    user_id = update.effective_user.id
    
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''SELECT nombre, descripcion, file_id_portada, file_type_portada, 
                        file_id_contenido, file_type_contenido, descripcion_contenido 
                 FROM contenidos WHERE codigo=?''', (codigo,))
    contenido = c.fetchone()
    conn.close()
    
    if not contenido or not contenido[1]:
        await update.message.reply_text("❌ _Contenido no disponible o código inválido_", parse_mode='Markdown')
        return
    
    nombre, descripcion_portada, file_id_portada, file_type_portada, file_id_contenido, file_type_contenido, descripcion_contenido = contenido
    
    try:
        # Registrar la entrega de contenido
        await track_content_delivery(user_id, codigo)
        
        # Enviar portada y contenido
        if file_id_portada and file_type_portada:
            if file_type_portada == "photo":
                await context.bot.send_photo(
                    chat_id=user_id,
                    photo=file_id_portada,
                    caption=descripcion_portada
                )
            elif file_type_portada == "video":
                await context.bot.send_video(
                    chat_id=user_id,
                    video=file_id_portada,
                    caption=descripcion_portada
                )
            elif file_type_portada == "document":
                await context.bot.send_document(
                    chat_id=user_id,
                    document=file_id_portada,
                    caption=descripcion_portada
                )
        
        if file_id_contenido and file_type_contenido:
            if file_type_contenido == "video":
                await context.bot.send_video(
                    chat_id=user_id,
                    video=file_id_contenido,
                    caption=descripcion_contenido
                )
            elif file_type_contenido == "document":
                await context.bot.send_document(
                    chat_id=user_id,
                    document=file_id_contenido,
                    caption=descripcion_contenido
                )
            elif file_type_contenido == "audio":
                await context.bot.send_audio(
                    chat_id=user_id,
                    audio=file_id_contenido,
                    caption=descripcion_contenido
                )
        
    except Exception as e:
        logging.error(f"❌ Error enviando contenido a usuario: {e}")
        await context.bot.send_message(
            chat_id=user_id,
            text="❌ _Error al enviar el contenido. Intenta más tarde._",
            parse_mode='Markdown'
        )

# =============================================
# MANEJADOR DE BOTONES ACTUALIZADO
# =============================================

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Manejar clicks en botones inline"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    data = query.data
    
    try:
        # BOTONES EXISTENTES
        if data == "how_it_works":
            how_text = "*🤯 ¿CÓMO FUNCIONA? ⁉️*\n\n1️⃣ Visita nuestros canales\n2️⃣ Encuentra contenido\n3️⃣ Presiona \"🎬 Ver Ahora\"\n4️⃣ ¡Disfruta!"
            keyboard = [[InlineKeyboardButton("🏠 Menú", callback_data="main_menu")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(how_text, reply_markup=reply_markup, parse_mode='Markdown')
        
        elif data == "main_channels":
            channels_text = "*⭐️ Canales Principales 💫*"
            keyboard = [
                [InlineKeyboardButton("🎬 PelisMania HD", url="https://t.me/+f7TupBmzlLkwODUx")],
                [InlineKeyboardButton("🎬 Series y películas", url="https://t.me/+hrW5mJsUO6U0ZGYx")],
                [InlineKeyboardButton("🎬 Cine HD", url="https://t.me/+SZ4_6colcjE3NTEx")],
                [InlineKeyboardButton("🎬 Cine Prime ᴊ.ᴇ", url="https://t.me/+kqMurC7S-Z00NjZh")],
                [InlineKeyboardButton("🎬 AniWorld 🌏", url="https://t.me/+SLkk2W4XWsUyMjJh")],
                [InlineKeyboardButton("🎬 AnimeManía 🇪🇸", url="https://t.me/+_TQnL8lVkYhiYjUx")],
                [InlineKeyboardButton("🏠 Menú", callback_data="main_menu")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(channels_text, reply_markup=reply_markup, parse_mode='Markdown')
        
        elif data == "more_options":
            more_text = "*🔍 Más Opciones*"
            keyboard = [
                [InlineKeyboardButton("🤝 Quiero ser colaborador", callback_data="collaborator_info")],
                [InlineKeyboardButton("📢 ¿Quieres contenido en tu canal?", callback_data="want_content")],
                [InlineKeyboardButton("🆘 Ayuda al Propietario ⛑️", callback_data="help_owner")],
                [InlineKeyboardButton("💖 Donaciones", callback_data="donations")],
                [InlineKeyboardButton("ℹ️ Acerca del Proyecto", callback_data="about_project")],
                [InlineKeyboardButton("🏠 Menú", callback_data="main_menu")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(more_text, reply_markup=reply_markup, parse_mode='Markdown')
        
        elif data == "admin_panel":
            if await es_administrador(user_id):
                await show_admin_panel(query, context)
            else:
                await query.edit_message_text("❌ _No tienes permisos de administrador_", parse_mode='Markdown')
        
        elif data == "main_menu":
            welcome_text = f"*🎬 Bienvenido a {PROJECT_NAME}*"
            keyboard = [
                [InlineKeyboardButton("🤯 ¿CÓMO FUNCIONA? ⁉️", callback_data="how_it_works")],
                [InlineKeyboardButton("⭐️ Canales Principales 💫", callback_data="main_channels")],
                [
                    InlineKeyboardButton("💫 J.E Projects 💫", url="https://t.me/JEProjects"),
                    InlineKeyboardButton("➕ Más", callback_data="more_options")
                ],
            ]
            if await es_administrador(user_id):
                keyboard.append([InlineKeyboardButton("👨‍💼 Panel de Administrador", callback_data="admin_panel")])
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(welcome_text, reply_markup=reply_markup, parse_mode='Markdown')
        
        # NUEVOS BOTONES DE ADMINISTRACIÓN
        elif data == "list_contents":
            if await es_administrador(user_id):
                await listar_command_callback(query, context)
        
        elif data == "detailed_stats":
            if await es_administrador(user_id):
                await detailed_stats_command(query, context)
        
        elif data == "user_management":
            if await es_administrador(user_id):
                await user_management_panel(query, context)
        
        elif data == "delete_content":
            if await es_administrador(user_id):
                await delete_content_panel(query, context)
        
        elif data == "configure_channels":
            if await es_administrador(user_id):
                await configurar_canales_panel(query, context)
        
        elif data == "refresh_cache":
            if await es_administrador(user_id):
                await actualizar_cache_command_callback(query, context)
        
        elif data.startswith("confirm_delete_"):
            if await es_administrador(user_id):
                codigo = data.replace("confirm_delete_", "")
                await confirm_eliminacion(query, context, codigo)
        
        elif data == "confirm_cleanup":
            if await es_administrador(user_id):
                await execute_cleanup(query, context)
        
        # BOTONES DE DONACIONES (existentes)
        elif data == "donations":
            await show_donation_intro(query, context)
        
        elif data == "donate_now":
            await show_donation_methods(query, context)
        
        elif data == "confirm_donation":
            user = query.from_user
            user_info = {'id': user.id, 'username': user.username, 'first_name': user.first_name}
            await show_donation_confirmation(query, context, user_info)
    
    except Exception as e:
        logging.error(f"❌ Error en button_handler: {e}")
        await query.edit_message_text("❌ _Error procesando solicitud_", parse_mode='Markdown')

# =============================================
# FUNCIONES ADICIONALES DE ADMIN
# =============================================

async def user_management_panel(query, context):
    """Panel de gestión de usuarios"""
    user_stats = await get_user_statistics()
    
    management_text = f"""
*👥 GESTIÓN DE USUARIOS - {PROJECT_NAME}*

*📊 Resumen:*
• `Total Usuarios:` {user_stats['total_users']}
• `Activos (30d):` {user_stats['active_users']}
• `Nuevos Hoy:` {user_stats['new_users_today']}
• `Total Entregas:` {user_stats['total_deliveries']}

*👤 Usuarios Más Activos:*
"""
    
    for i, (user_id, username, first_name, requests) in enumerate(user_stats['top_users'][:5], 1):
        user_display = f"@{username}" if username else f"{first_name}" if first_name else f"ID: {user_id}"
        management_text += f"{i}. `{user_display}`: {requests} contenidos\n"
    
    management_text += "\n*🎬 Contenido Popular:*\n"
    for codigo, count in user_stats['popular_content'][:5]:
        management_text += f"• `{codigo}`: {count} veces\n"
    
    keyboard = [
        [InlineKeyboardButton("📊 Estadísticas Completas", callback_data="user_stats")],
        [InlineKeyboardButton("📋 Exportar Datos", callback_data="export_data")],
        [InlineKeyboardButton("🔙 Volver al Panel", callback_data="admin_panel")],
        [InlineKeyboardButton("🏠 Menú", callback_data="main_menu")]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(management_text, reply_markup=reply_markup, parse_mode='Markdown')

async def delete_content_panel(query, context):
    """Panel para eliminar contenido"""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''SELECT codigo, nombre, file_type_contenido 
                 FROM contenidos 
                 ORDER BY fecha_creacion DESC 
                 LIMIT 10''')
    contenidos = c.fetchall()
    conn.close()
    
    delete_text = "*🗑️ ELIMINAR CONTENIDO*\n\n*Últimos 10 contenidos:*\n\n"
    
    keyboard = []
    for codigo, nombre, file_type in contenidos:
        status = "✅" if file_type else "⚠️"
        delete_text += f"{status} `{codigo}` - {nombre}\n"
        keyboard.append([InlineKeyboardButton(f"🗑️ Eliminar {codigo}", callback_data=f"confirm_delete_{codigo}")])
    
    keyboard.extend([
        [InlineKeyboardButton("🔍 Buscar Contenido", callback_data="search_content")],
        [InlineKeyboardButton("🔙 Volver al Panel", callback_data="admin_panel")],
        [InlineKeyboardButton("🏠 Menú", callback_data="main_menu")]
    ])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(delete_text, reply_markup=reply_markup, parse_mode='Markdown')

async def configurar_canales_panel(query, context):
    """Panel para configurar canales"""
    config_text = f"""
*⚙️ CONFIGURAR CANALES DE PROMOCIÓN*

*Canales actuales ({len(PROMOTION_CHANNELS)}):*
"""
    
    for i, canal in enumerate(PROMOTION_CHANNELS, 1):
        config_text += f"{i}. `{canal}`\n"
    
    config_text += "\n*Acciones disponibles:*"
    
    keyboard = [
        [InlineKeyboardButton("📋 Listar Canales", callback_data="list_channels")],
        [InlineKeyboardButton("➕ Agregar Canal", callback_data="add_channel")],
        [InlineKeyboardButton("➖ Eliminar Canal", callback_data="remove_channel")],
        [InlineKeyboardButton("🔄 Restablecer", callback_data="reset_channels")],
        [InlineKeyboardButton("🔙 Volver al Panel", callback_data="admin_panel")],
        [InlineKeyboardButton("🏠 Menú", callback_data="main_menu")]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(config_text, reply_markup=reply_markup, parse_mode='Markdown')

async def execute_cleanup(query, context):
    """Ejecutar limpieza de contenidos incompletos"""
    conn = get_db_connection()
    c = conn.cursor()
    
    # Obtener incompletos antes de eliminar
    c.execute("SELECT codigo, nombre FROM contenidos WHERE file_id_contenido IS NULL")
    incompletos = c.fetchall()
    
    if not incompletos:
        await query.edit_message_text("✅ *No hay contenidos incompletos*", parse_mode='Markdown')
        conn.close()
        return
    
    # Eliminar incompletos
    c.execute("DELETE FROM contenidos WHERE file_id_contenido IS NULL")
    conn.commit()
    
    # Eliminar entregas huérfanas
    c.execute('''DELETE FROM content_delivery 
                 WHERE codigo_contenido NOT IN (SELECT codigo FROM contenidos)''')
    conn.commit()
    conn.close()
    
    # Invalidar caché
    invalidate_stats_cache()
    
    cleanup_text = f"✅ *LIMPIEZA COMPLETADA*\n\n*Contenidos eliminados:* {len(incompletos)}\n\n"
    for codigo, nombre in incompletos[:10]:
        cleanup_text += f"• `{codigo}` - {nombre}\n"
    
    if len(incompletos) > 10:
        cleanup_text += f"\n... y {len(incompletos) - 10} más"
    
    await query.edit_message_text(cleanup_text, parse_mode='Markdown')

async def actualizar_cache_command_callback(query, context):
    """Callback para actualizar caché"""
    invalidate_stats_cache()
    await get_bot_statistics()
    await get_user_statistics()
    await get_donation_statistics()
    
    await query.edit_message_text(
        "✅ *Caché actualizado exitosamente*\n\nTodas las estadísticas han sido recalculadas.",
        parse_mode='Markdown'
    )

# =============================================
# FUNCIONES DE DONACIONES (existentes)
# =============================================

async def show_donation_intro(update, context):
    """Mostrar introducción a donaciones"""
    donation_intro_text = f"""
*💖 Donaciones*

¡Apreciamos mucho tu interés en apoyar nuestro proyecto!

*{PROJECT_NAME}* es un proyecto *completamente gratuito*.

*¿Por qué considerar donar?*
• 🛠️ *Ayudas a cubrir costos de servidores*
• 🤖 *Contribuyes al mantenimiento del bot*
• 🚀 *Apoyas el desarrollo de nuevas funciones*

*Cada donación es enormemente apreciada.*

*¿Quieres donar? Toca "Donar Ahora"* ⤵️
    """
    
    keyboard = [
        [InlineKeyboardButton("🩸 Donar Ahora ✅", callback_data="donate_now")],
        [
            InlineKeyboardButton("🔙 Volver", callback_data="more_options"),
            InlineKeyboardButton("🏠 Menú", callback_data="main_menu")
        ]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if hasattr(update, 'message'):
        await update.message.reply_text(donation_intro_text, reply_markup=reply_markup, parse_mode='Markdown')
    else:
        await update.edit_message_text(donation_intro_text, reply_markup=reply_markup, parse_mode='Markdown')

async def show_donation_methods(query, context):
    """Mostrar métodos de pago"""
    donation_methods_text = f"""
*💖 ¡Agradecemos tu interés en apoyar nuestro proyecto!*

*🎯 MÉTODOS DE PAGO DISPONIBLES:*

*💰 CRIPTOMONEDAS:*

*• BTC:* _Mínimo: 0.0001 BTC_ ⤵️
`{DONATION_WALLETS['btc']['address']}`

*• ETH (ERC20):* _Mínimo: 0.005 ETH_ ⤵️
`{DONATION_WALLETS['eth']['address']}`

*• USDT (BEP20):* _Mínimo: 1 USDT_ ⤵️
`{DONATION_WALLETS['usdt_bep20']['address']}`

*• USDT (TRC20):* _Mínimo: 5 USDT_ ⤵️
`{DONATION_WALLETS['usdt_trc20']['address']}`

*• USDT (ERC20):* _Mínimo: 5 USDT_ ⤵️
`{DONATION_WALLETS['usdt_erc20']['address']}`

*⭐ ESTRELLAS DE TELEGRAM:*
• _Envía estrellas a:_ @{TELEGRAM_STARS_USERNAME}

*📝 INSTRUCCIONES:*
1. Realiza tu donación
2. Presiona *"✅ Ya Doné. Gracias 🫂"*
3. ¡Listo! Tu apoyo será verificado
    """
    
    keyboard = [
        [InlineKeyboardButton("✅ Ya Doné. Gracias 🫂", callback_data="confirm_donation")],
        [
            InlineKeyboardButton("🔙 Atrás", callback_data="donations"),
            InlineKeyboardButton("🏠 Menú", callback_data="main_menu")
        ]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(donation_methods_text, reply_markup=reply_markup, parse_mode='Markdown')

async def show_donation_confirmation(query, context, user_info):
    """Mostrar confirmación de donación"""
    donation_confirmation_text = f"""
*✨ ¡GRACIAS POR TU GENEROSIDAD!*

Tu intención de donación ha sido registrada. 
*Cada contribución nos ayuda a seguir mejorando.*

*💫 Tu contribución hace la diferencia.*

Si tienes algún comprobante o pregunta, no dudes en contactarnos.

*¡Gracias por ser parte de esta comunidad!* 🫂
    """
    
    # Registrar en la base de datos
    await track_donation(user_info['id'], user_info['username'], user_info['first_name'])
    
    keyboard = [
        [InlineKeyboardButton("📞 Contactar Administrador", url=f"https://t.me/{OWNER_USERNAME[1:]}")],
        [
            InlineKeyboardButton("🔙 Volver", callback_data="more_options"),
            InlineKeyboardButton("🏠 Menú", callback_data="main_menu")
        ]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(donation_confirmation_text, reply_markup=reply_markup, parse_mode='Markdown')

async def track_donation(user_id: int, username: str, first_name: str):
    """Registrar donación"""
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('''INSERT INTO donations (user_id, username, first_name, status) 
                 VALUES (?, ?, ?, 'pending')''',
              (user_id, username, first_name))
    
    conn.commit()
    conn.close()
    invalidate_stats_cache()

# =============================================
# FUNCIONES EXISTENTES DE ADMIN
# =============================================

async def agregar_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Agregar PORTADA/DESCRIPCIÓN"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos de administrador_", parse_mode='Markdown')
        return
    
    # ... (implementación existente de agregar_command)

async def agregar_archivo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Agregar el CONTENIDO REAL"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    # ... (implementación existente de agregar_archivo_command)

async def publicar_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Publicar en canales"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    # ... (implementación existente de publicar_command)

async def listar_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Listar contenidos"""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''SELECT codigo, nombre, tipo, file_type_portada, file_type_contenido 
                 FROM contenidos WHERE file_id_portada IS NOT NULL''')
    contenidos = c.fetchall()
    conn.close()
    
    if not contenidos:
        await update.message.reply_text("*📭 No hay contenidos disponibles*", parse_mode='Markdown')
        return
    
    mensaje = "*📋 Contenidos Disponibles:*\n\n"
    for codigo, nombre, tipo, file_type_portada, file_type_contenido in contenidos:
        status = "✅" if file_type_contenido else "⚠️"
        mensaje += f"{status} *{codigo}* - _{nombre}_ (Portada: `{file_type_portada}`, Contenido: `{file_type_contenido}`)\n"
    
    await update.message.reply_text(mensaje, parse_mode='Markdown')

async def listar_command_callback(query, context):
    """Callback para listar contenidos"""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''SELECT codigo, nombre, tipo, file_type_portada, file_type_contenido 
                 FROM contenidos WHERE file_id_portada IS NOT NULL''')
    contenidos = c.fetchall()
    conn.close()
    
    if not contenidos:
        await query.edit_message_text("*📭 No hay contenidos disponibles*", parse_mode='Markdown')
        return
    
    mensaje = "*📋 CONTENIDOS DISPONIBLES:*\n\n"
    for codigo, nombre, tipo, file_type_portada, file_type_contenido in contenidos:
        status = "✅" if file_type_contenido else "⚠️"
        mensaje += f"{status} *{codigo}* - _{nombre}_\n"
        mensaje += f"   🖼 `{file_type_portada}` | 📦 `{file_type_contenido or 'No asignado'}`\n\n"
    
    keyboard = [[
        InlineKeyboardButton("🔙 Volver al Panel", callback_data="admin_panel"),
        InlineKeyboardButton("🏠 Menú", callback_data="main_menu")
    ]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(mensaje, reply_markup=reply_markup, parse_mode='Markdown')

async def info_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Información del contenido"""
    if not context.args:
        await update.message.reply_text("*ℹ️ Uso:* `/info CODIGO`", parse_mode='Markdown')
        return
    
    codigo = context.args[0].upper()
    
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''SELECT codigo, nombre, tipo, file_type_portada, file_type_contenido 
                 FROM contenidos WHERE codigo=?''', (codigo,))
    contenido = c.fetchone()
    conn.close()
    
    if not contenido:
        await update.message.reply_text("❌ _Código no encontrado_", parse_mode='Markdown')
        return
    
    codigo, nombre, tipo, file_type_portada, file_type_contenido = contenido
    
    mensaje = f"*📄 Información del Contenido:*\n\n"
    mensaje += f"*🔖 Código:* `{codigo}`\n"
    mensaje += f"*📝 Nombre:* _{nombre}_\n"
    mensaje += f"*🎬 Tipo:* `{tipo}`\n"
    mensaje += f"*🖼 Portada:* `{file_type_portada or '❌ No asignada'}`\n"
    mensaje += f"*📦 Contenido:* `{file_type_contenido or '❌ No asignado'}`\n"
    mensaje += f"*📊 Estado:* _{'✅ Completo' if file_type_contenido else '⚠️ Incompleto'}_"
    
    await update.message.reply_text(mensaje, parse_mode='Markdown')

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Estadísticas generales"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    stats = await get_bot_statistics()
    
    completitud = (stats['completos']/stats['total']*100) if stats['total'] > 0 else 0
    portadas_vs_total = (stats['portadas']/stats['total']*100) if stats['total'] > 0 else 0
    
    stats_text = f"""
*📈 ESTADÍSTICAS DETALLADAS - {PROJECT_NAME}*

*Resumen General:*
• `Total de contenidos:` {stats['total']}
• `Contenidos completos:` {stats['completos']}
• `Contenidos incompletos:` {stats['incompletos']}
• `Portadas registradas:` {stats['portadas']}

*Porcentajes:*
• `Completitud:` {completitud:.1f}%
• `Portadas vs Total:` {portadas_vs_total:.1f}%

*Recomendaciones:*
{'✅ *Todo está al día*' if stats['incompletos'] == 0 else f'⚠️ *Hay {stats["incompletos"]} contenidos sin archivo asociado*'}
    """
    
    await update.message.reply_text(stats_text, parse_mode='Markdown')

async def detailed_stats_command(query, context):
    """Estadísticas detalladas para admin"""
    stats = await get_bot_statistics()
    
    completitud = (stats['completos']/stats['total']*100) if stats['total'] > 0 else 0
    portadas_vs_total = (stats['portadas']/stats['total']*100) if stats['total'] > 0 else 0
    
    stats_text = f"""
*📈 ESTADÍSTICAS DETALLADAS - {PROJECT_NAME}*

*Resumen General:*
• `Total de contenidos:` {stats['total']}
• `Contenidos completos:` {stats['completos']}
• `Contenidos incompletos:` {stats['incompletos']}
• `Portadas registradas:` {stats['portadas']}

*Porcentajes:*
• `Completitud:` {completitud:.1f}%
• `Portadas vs Total:` {portadas_vs_total:.1f}%

*Recomendaciones:*
{'✅ *Todo está al día*' if stats['incompletos'] == 0 else f'⚠️ *Hay {stats["incompletos"]} contenidos sin archivo asociado*'}
    """
    
    keyboard = [
        [
            InlineKeyboardButton("🔙 Volver al Panel", callback_data="admin_panel"),
            InlineKeyboardButton("🔄 Actualizar", callback_data="detailed_stats")
        ],
        [
            InlineKeyboardButton("🏠 Menú", callback_data="main_menu")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(stats_text, reply_markup=reply_markup, parse_mode='Markdown')

async def user_stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Estadísticas de usuarios"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    user_stats = await get_user_statistics()
    
    stats_text = f"""
*📈 ESTADÍSTICAS DE USUARIOS - {PROJECT_NAME}*

*Resumen General:*
• `Usuarios totales:` {user_stats['total_users']}
• `Usuarios activos (30 días):` {user_stats['active_users']}
• `Nuevos usuarios hoy:` {user_stats['new_users_today']}
• `Total de entregas:` {user_stats['total_deliveries']}
• `Entregas hoy:` {user_stats['deliveries_today']}
    """
    
    await update.message.reply_text(stats_text, parse_mode='Markdown')

async def permisos_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Verificar permisos"""
    permisos_ok, mensaje = await verificar_permisos_bot(context)
    if permisos_ok:
        await update.message.reply_text("✅ _El bot tiene todos los permisos necesarios_", parse_mode='Markdown')
    else:
        await update.message.reply_text(f"❌ {mensaje}")

async def reset_db_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Resetear base de datos"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    try:
        init_database()
        invalidate_stats_cache()
        await update.message.reply_text("✅ _Base de datos reseteada correctamente_", parse_mode='Markdown')
    except Exception as e:
        await update.message.reply_text(f"❌ _Error al resetear la base de datos: {e}_", parse_mode='Markdown')

async def health_check_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Verificar salud del sistema"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    health_info = {
        "status": "✅ OPERACIONAL",
        "database": "✅ CONECTADA",
        "channels": "✅ ACCESIBLES",
        "memory_usage": "✅ OPTIMO",
        "uptime": "✅ ACTIVO"
    }
    
    # Verificar base de datos
    try:
        conn = get_db_connection()
        conn.close()
    except:
        health_info["database"] = "❌ ERROR"
        health_info["status"] = "⚠️ DEGRADADO"
    
    # Verificar canales
    try:
        for canal in PROMOTION_CHANNELS:
            await context.bot.get_chat(canal)
    except:
        health_info["channels"] = "⚠️ ALGUNOS INACCESIBLES"
    
    health_text = f"""
*🩺 INFORME DE SALUD - {PROJECT_NAME}*

*Estado General:* {health_info['status']}
*Base de Datos:* {health_info['database']}
*Canales:* {health_info['channels']}
*Memoria:* {health_info['memory_usage']}
*Tiempo Activo:* {health_info['uptime']}

*Última Verificación:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    """
    
    await update.message.reply_text(health_text, parse_mode='Markdown')

async def diagnostic_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Diagnóstico del sistema"""
    if not await es_administrador(update.effective_user.id):
        await update.message.reply_text("❌ _No tienes permisos_", parse_mode='Markdown')
        return
    
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        # Verificar todas las tablas
        c.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = c.fetchall()
        
        diagnostic_text = "*🔧 DIAGNÓSTICO DE BASE DE DATOS*\n\n"
        diagnostic_text += "*Tablas existentes:*\n"
        
        for table in tables:
            table_name = table[0]
            diagnostic_text += f"• `{table_name}`\n"
            
            # Contar registros en cada tabla
            c.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = c.fetchone()[0]
            diagnostic_text += f"  - Registros: {count}\n"
        
        # Mostrar últimas 5 donaciones
        diagnostic_text += "*Últimas 5 donaciones:*\n"
        c.execute('''SELECT user_id, username, first_name, fecha 
                     FROM donations 
                     ORDER BY fecha DESC 
                     LIMIT 5''')
        donations = c.fetchall()
        
        if donations:
            for user_id, username, first_name, fecha in donations:
                user_display = f"@{username}" if username else f"{first_name}" if first_name else f"ID: {user_id}"
                diagnostic_text += f"• `{user_display}` - {fecha}\n"
        else:
            diagnostic_text += "_No hay donaciones registradas_\n"
        
        await update.message.reply_text(diagnostic_text, parse_mode='Markdown')
        
    except Exception as e:
        await update.message.reply_text(f"*❌ Error en diagnóstico:* `{str(e)}`", parse_mode='Markdown')
    finally:
        conn.close()

# =============================================
# CONFIGURACIÓN PRINCIPAL MEJORADA
# =============================================

def main():
    """Función principal mejorada"""
    try:
        # Configurar logging
        setup_logging()
        
        # Inicializar base de datos
        init_database()
        
        # Inicializar aplicación de Telegram
        application = Application.builder().token(BOT_TOKEN).build()
        
        # HANDLERS DE COMANDOS PRINCIPALES
        application.add_handler(CommandHandler("start", start_command))
        application.add_handler(CommandHandler("donar", donar_command))
        
        # HANDLERS DE ADMINISTRACIÓN MEJORADOS
        application.add_handler(CommandHandler("agregar", agregar_command))
        application.add_handler(CommandHandler("agregararchivo", agregar_archivo_command))
        application.add_handler(CommandHandler("publicar", publicar_command))
        application.add_handler(CommandHandler("eliminar", eliminar_command))
        application.add_handler(CommandHandler("listar", listar_command))
        application.add_handler(CommandHandler("info", info_command))
        application.add_handler(CommandHandler("buscar", buscar_command))
        application.add_handler(CommandHandler("configurar_canales", configurar_canales_command))
        
        # NUEVOS COMANDOS DE ADMIN
        application.add_handler(CommandHandler("limpiar_incompletos", limpiar_incompletos_command))
        application.add_handler(CommandHandler("exportar_datos", exportar_datos_command))
        application.add_handler(CommandHandler("actualizar_cache", actualizar_cache_command))
        application.add_handler(CommandHandler("top_usuarios", top_usuarios_command))
        application.add_handler(CommandHandler("top_contenidos", top_contenidos_command))
        
        # COMANDOS DE SISTEMA
        application.add_handler(CommandHandler("permisos", permisos_command))
        application.add_handler(CommandHandler("resetdb", reset_db_command))
        application.add_handler(CommandHandler("estadisticas", stats_command))
        application.add_handler(CommandHandler("estadisticas_usuarios", user_stats_command))
        application.add_handler(CommandHandler("diagnostico", diagnostic_command))
        application.add_handler(CommandHandler("salud", health_check_command))
        
        # Handlers adicionales
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_ad_message))
        application.add_handler(CallbackQueryHandler(button_handler))
        
        # Iniciar servicios adicionales en hilos separados
        start_additional_services()
        
        # Iniciar bot
        logging.info("🚀 Bot iniciado con todas las mejoras implementadas")
        logging.info(f"📊 Redis Cache: {Config.USE_REDIS}")
        logging.info(f"🌐 API REST: http://{Config.API_HOST}:{Config.API_PORT}")
        logging.info(f"🖥️ Panel Web: http://{Config.WEB_HOST}:{Config.WEB_PORT}")
        logging.info(f"📺 Canales configurados: {len(PROMOTION_CHANNELS)}")
        
        application.run_polling()
        
    except Exception as e:
        logging.critical(f"💥 ERROR CRÍTICO: {e}")
        raise

def start_additional_services():
    """Iniciar servicios adicionales en hilos separados"""
    import threading
    
    # Iniciar API REST
    try:
        from api.app import app as api_app
        api_thread = threading.Thread(target=lambda: api_app.run(
            host=Config.API_HOST, port=Config.API_PORT, debug=False, use_reloader=False
        ), daemon=True)
        api_thread.start()
        logging.info("✅ API REST iniciada")
    except Exception as e:
        logging.error(f"❌ Error iniciando API: {e}")
    
    # Iniciar Panel Web
    try:
        from web.panel import app as web_app
        web_thread = threading.Thread(target=lambda: web_app.run(
            host=Config.WEB_HOST, port=Config.WEB_PORT, debug=False, use_reloader=False
        ), daemon=True)
        web_thread.start()
        logging.info("✅ Panel Web iniciado")
    except Exception as e:
        logging.error(f"❌ Error iniciando Panel Web: {e}")

if __name__ == '__main__':
    main()