#!/usr/bin/env bash

# --- FUNCION PARA DEVOLVER RESPUESTAS Y GUARDAR EN CACHE ---
respond() {
    local status="$1"
    local body="$2"
    
    local response="Status: $status
Content-Type: text/plain; charset=UTF-8

$body"

    # Si hay clave de idempotencia, guardamos la respuesta completa en /var/tmp
    if [ -n "$CACHE_FILE" ]; then
        echo "$response" > "$CACHE_FILE"
    fi

    echo "$response"
    exit 0
}

# --- 1. ESQUEMA DE CLAVES DE IDEMPOTENCIA ---
IDEMKEY="$HTTP_IDEMPOTENCY_KEY"
CACHE_FILE=""

if [ -n "$IDEMKEY" ]; then
    # Limpiamos la clave para evitar vulnerabilidades de ruta
    IDEMKEY_CLEAN=$(echo "$IDEMKEY" | sed 's/[^a-zA-Z0-9_-]//g')
    CACHE_FILE="/var/tmp/idempotency_${IDEMKEY_CLEAN}.txt"
    
    # Si la clave ya fue procesada antes, devolvemos la respuesta guardada
    if [ -f "$CACHE_FILE" ]; then
        cat "$CACHE_FILE"
        exit 0
    fi
fi

# --- 2. EXTRAER Y VALIDAR PARAMETROS DE QUERY_STRING ---
OP=$(echo "$QUERY_STRING" | sed -n 's/.*op=\([^&]*\).*/\1/p')
A=$(echo "$QUERY_STRING" | sed -n 's/.*a=\([^&]*\).*/\1/p')
B=$(echo "$QUERY_STRING" | sed -n 's/.*b=\([^&]*\).*/\1/p')

# Validar presencia de parámetros
if [ -z "$OP" ] || [ -z "$A" ] || [ -z "$B" ]; then
    respond "400 Bad Request" "Error: Faltan parametros. Uso: ?op=[sum|resta|mul|div]&a=NUM&b=NUM"
fi

# Validar que A y B sean numeros (enteros o decimales, positivos o negativos)
if ! [[ "$A" =~ ^-?[0-9]+(\.[0-9]+)?$ ]] || ! [[ "$B" =~ ^-?[0-9]+(\.[0-9]+)?$ ]]; then
    respond "400 Bad Request" "Error: Los operandos 'a' y 'b' deben ser numeros validos."
fi

# --- 3. EJECUTAR OPERACION CON 'bc' ---
case "$OP" in
    sum|suma)
        RESULT=$(echo "scale=4; $A + $B" | bc -l)
        ;;
    res|resta|sub)
        RESULT=$(echo "scale=4; $A - $B" | bc -l)
        ;;
    mul|multiplicacion)
        RESULT=$(echo "scale=4; $A * $B" | bc -l)
        ;;
    div|division)
        # Validar division entre cero
        IF_ZERO=$(echo "$B == 0" | bc -l)
        if [ "$IF_ZERO" -eq 1 ]; then
            respond "400 Bad Request" "Error: Division por cero no permitida."
        fi
        RESULT=$(echo "scale=4; $A / $B" | bc -l)
        ;;
    *)
        respond "400 Bad Request" "Error: Operacion '$OP' no soportada. Usar: sum, resta, mul, div."
        ;;
esac

# Devolver resultado exitoso
respond "200 OK" "Resultado ($OP): $A $OP $B = $RESULT"
