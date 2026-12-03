#!/usr/bin/env bash
# Espera a que una dirección responda con éxito (código 2xx).
#   .github/scripts/esperar.sh http://127.0.0.1:8000/salud [segundos]
set -u
url="${1:?Falta la dirección}"
limite="${2:-120}"
for ((i = 0; i < limite; i++)); do
  if curl -fsS -o /dev/null "$url" 2>/dev/null; then
    echo "Responde: $url (tardó ${i} s)"
    exit 0
  fi
  sleep 1
done
echo "No respondió en ${limite} s: $url" >&2
exit 1
