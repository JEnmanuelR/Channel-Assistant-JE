#!/bin/bash
echo "🚀 INICIANDO DESPLIEGUE COMPLETO - MediaCenter Bot"

# Crear estructura de directorios
mkdir -p logs backups api web utils static/templates

# Verificar Redis
if redis-cli ping | grep -q "PONG"; then
    echo "✅ Redis está funcionando"
else
    echo "⚠️ Redis no está disponible, usando cache en memoria"
fi

# Backup de base de datos
if [ -f "contenidos.db" ]; then
    cp contenidos.db "backups/contenidos_$(date +%Y%m%d_%H%M%S).db"
    echo "✅ Backup de base de datos creado"
fi

# Instalar dependencias
echo "📦 Instalando dependencias..."
pip install -r requirements.txt

# Detener servicios previos
echo "🛑 Deteniendo servicios anteriores..."
pkill -f "python.*bot.py"
pkill -f "python.*api/app.py"
pkill -f "python.*web/panel.py"

# Iniciar servicios
echo "🔧 Iniciando servicios..."

# Bot principal
nohup python bot.py > logs/bot.log 2>&1 &

# Esperar un poco antes de iniciar los otros servicios
sleep 3

# API REST
nohup python api/app.py > logs/api.log 2>&1 &

# Panel Web  
nohup python web/panel.py > logs/web.log 2>&1 &

echo "✅ DESPLIEGUE COMPLETADO"
echo ""
echo "📊 SERVICIOS INICIADOS:"
echo "   🤖 Bot Telegram: http://localhost:8080"
echo "   🌐 API REST: http://localhost:5000/api/health"
echo "   🖥️ Panel Web: http://localhost:8080"
echo ""
echo "📝 MONITOREO:"
echo "   tail -f logs/bot.log"
echo "   tail -f logs/api.log" 
echo "   tail -f logs/web.log"