#!/bin/sh
# Genera config.js con la URL de la suite y el correo de contacto (se ejecuta al iniciar nginx).
set -eu
limpiar() { printf '%s' "$1" | sed 's/[\\"<>]//g'; }
URL=$(limpiar "${SIGA_SUITE_URL:-http://localhost:8080/}")
CONTACTO=$(limpiar "${SIGA_CONTACTO_EMAIL:-}")
printf 'window.SIGA_WEB = { suiteUrl: "%s", contacto: "%s" };\n' "$URL" "$CONTACTO" > /usr/share/nginx/html/config.js
