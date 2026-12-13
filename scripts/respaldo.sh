#!/bin/sh
# Copia automática de Torres TDS: la base completa (pg_dump) y los documentos de los expedientes.
#
# Corre en el servicio «respaldo» de docker-compose. Al arrancar saca una copia si no hay una de hoy, y luego una
# cada día a la hora RESPALDO_HORA (hora local de Ecuador). Guarda las copias en /respaldos, que es la carpeta que se
# elige en el archivo .env (TORRES_TDS_RESPALDOS), y conserva solo las RESPALDO_CONSERVAR más recientes.
#
# Para restaurar una copia: ver docs/RESPALDOS.md.
set -eu

HORA="${RESPALDO_HORA:-20}"
CONSERVAR="${RESPALDO_CONSERVAR:-14}"
DESTINO=/respaldos
export PGPASSWORD="${POSTGRES_PASSWORD}"

copiar() {
  sello=$(date +%Y-%m-%d_%H%M)
  base="$DESTINO/torres_tds_$sello.dump"
  # Se escribe primero con otro nombre y se renombra al final: OneDrive nunca sube una copia a medias
  pg_dump -h db -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "$base.parcial"
  mv "$base.parcial" "$base"
  if [ -d /expedientes ] && [ -n "$(ls -A /expedientes 2>/dev/null)" ]; then
    tar czf "$DESTINO/expedientes_$sello.tar.gz.parcial" -C /expedientes .
    mv "$DESTINO/expedientes_$sello.tar.gz.parcial" "$DESTINO/expedientes_$sello.tar.gz"
  fi
  echo "$(date '+%F %T') copia lista: $(basename "$base") ($(du -h "$base" | cut -f1))"
  # Limpieza: quedan las CONSERVAR copias más nuevas de cada tipo
  for patron in 'torres_tds_*.dump' 'expedientes_*.tar.gz'; do
    ls -1t $DESTINO/$patron 2>/dev/null | tail -n +"$((CONSERVAR + 1))" | while read -r viejo; do rm -f "$viejo"; done
  done
}

mkdir -p "$DESTINO"
until pg_isready -h db -U "$POSTGRES_USER" -d "$POSTGRES_DB" -q; do sleep 3; done

hoy=$(date +%Y-%m-%d)
if ! ls "$DESTINO"/torres_tds_"$hoy"_*.dump >/dev/null 2>&1; then
  copiar || echo "$(date '+%F %T') ERROR: la copia de arranque falló"
fi

while true; do
  ahora=$(date +%s)
  objetivo=$(date -d "today $HORA:00" +%s)
  [ "$objetivo" -le "$ahora" ] && objetivo=$(date -d "tomorrow $HORA:00" +%s)
  sleep $((objetivo - ahora))
  copiar || echo "$(date '+%F %T') ERROR: la copia diaria falló; se reintenta mañana"
done
