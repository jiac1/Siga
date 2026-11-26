#!/bin/sh
# Genera config.js con la URL pública de la suite (se ejecuta al iniciar nginx).
set -eu
URL=$(printf '%s' "${SIGA_SUITE_URL:-http://localhost:8080/}" | sed 's/[\\"]//g')
printf 'window.SIGA_WEB = { suiteUrl: "%s" };\n' "$URL" > /usr/share/nginx/html/config.js
