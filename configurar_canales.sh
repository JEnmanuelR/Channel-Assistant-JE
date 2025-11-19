#!/bin/bash
echo "🔧 CONFIGURADOR DE CANALES - MediaCenter Bot"

if [ -z "$1" ]; then
    echo "Uso: ./configurar_canales.sh [agregar|eliminar|listar|reset] [ID_CANAL]"
    echo ""
    echo "Ejemplos:"
    echo "  ./configurar_canales.sh listar"
    echo "  ./configurar_canales.sh agregar -100123456789"
    echo "  ./configurar_canales.sh eliminar -100123456789"
    echo "  ./configurar_canales.sh reset"
    exit 1
fi

ACCION=$1
CANAL=$2

# Leer configuración actual
source .env
IFS=',' read -ra CANALES_ACTUALES <<< "$PROMOTION_CHANNELS"

case $ACCION in
    "listar")
        echo "📋 CANALES CONFIGURADOS:"
        for canal in "${CANALES_ACTUALES[@]}"; do
            echo "  • $canal"
        done
        echo ""
        echo "Total: ${#CANALES_ACTUALES[@]} canales"
        ;;
    
    "agregar")
        if [ -z "$CANAL" ]; then
            echo "❌ Debes especificar un ID de canal"
            exit 1
        fi
        
        # Verificar si ya existe
        for canal in "${CANALES_ACTUALES[@]}"; do
            if [ "$canal" == "$CANAL" ]; then
                echo "❌ El canal $CANAL ya está en la lista"
                exit 1
            fi
        done
        
        # Agregar canal
        NUEVA_LISTA="$PROMOTION_CHANNELS,$CANAL"
        sed -i "s/PROMOTION_CHANNELS=.*/PROMOTION_CHANNELS=$NUEVA_LISTA/" .env
        echo "✅ Canal $CANAL agregado exitosamente"
        ;;
    
    "eliminar")
        if [ -z "$CANAL" ]; then
            echo "❌ Debes especificar un ID de canal"
            exit 1
        fi
        
        # Construir nueva lista sin el canal
        NUEVA_LISTA=""
        for canal in "${CANALES_ACTUALES[@]}"; do
            if [ "$canal" != "$CANAL" ]; then
                if [ -z "$NUEVA_LISTA" ]; then
                    NUEVA_LISTA="$canal"
                else
                    NUEVA_LISTA="$NUEVA_LISTA,$canal"
                fi
            fi
        done
        
        if [ "$NUEVA_LISTA" == "$PROMOTION_CHANNELS" ]; then
            echo "❌ El canal $CANAL no está en la lista"
            exit 1
        fi
        
        sed -i "s/PROMOTION_CHANNELS=.*/PROMOTION_CHANNELS=$NUEVA_LISTA/" .env
        echo "✅ Canal $CANAL eliminado exitosamente"
        ;;
    
    "reset")
        CANALES_DEFECTO="-1002476599634,-1001727914420,-1001907052793,-1002235520425,-1002402528590,-1002846201814"
        sed -i "s/PROMOTION_CHANNELS=.*/PROMOTION_CHANNELS=$CANALES_DEFECTO/" .env
        echo "✅ Configuración restablecida a canales por defecto"
        ;;
    
    *)
        echo "❌ Acción no reconocida: $ACCION"
        echo "Usa: listar, agregar, eliminar o reset"
        exit 1
        ;;
esac

echo ""
echo "🔄 Reinicia el bot para aplicar los cambios: ./deploy.sh"