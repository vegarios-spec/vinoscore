#!/usr/bin/env bash
# Comprueba que VinoScore completo responde: API, documentación, web y lotes de demostración.
#   .github/scripts/comprobar.sh http://127.0.0.1:8000
set -u
base="${1:?Falta la dirección base}"
base="${base%/}"
falla=0

for ruta in /salud /docs /lotes /; do
  codigo="$(curl -s -o /dev/null -w '%{http_code}' "$base$ruta")"
  echo "$codigo  GET $ruta"
  [ "$codigo" = "200" ] || falla=1
done

# La web compilada debe venir en la raíz.
if curl -fsS "$base/" | grep -q 'id="root"'; then
  echo "ok    la raíz entrega la web (id=\"root\")"
else
  echo "FALLA la raíz no entrega la web compilada"
  falla=1
fi

# Debe haber lotes de demostración (el arranque los siembra).
n="$(curl -fsS "$base/lotes" | python3 -c 'import json, sys; print(len(json.load(sys.stdin)))' 2>/dev/null || echo 0)"
echo "lotes devueltos por /lotes: $n"
if [ "$n" -lt 1 ]; then
  echo "FALLA no hay lotes de demostración"
  falla=1
fi

exit "$falla"
