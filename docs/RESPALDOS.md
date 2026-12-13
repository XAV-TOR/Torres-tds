# Copias de seguridad de Torres TDS

El servicio `respaldo` de `docker-compose.yml` saca una copia de la base completa (`torres_tds_FECHA.dump`) y de los
documentos de los expedientes (`expedientes_FECHA.tar.gz`):

- al arrancar, si todavía no hay una copia de hoy;
- y cada día a las 20:00 (hora de Ecuador), mientras la computadora esté encendida y Docker abierto.

Guarda las 14 más recientes y borra las más viejas.

## Elegir la carpeta (una sola vez en cada computadora)

En la carpeta del proyecto, crea un archivo llamado `.env` (copia `.env.example`). Git no lo sube a GitHub.
Pon la ruta donde quieres las copias:

PC Windows:

```
TORRES_TDS_RESPALDOS=C:/Users/xav_t/OneDrive - Torres Business & Law Firm/Torres-TDS/respaldo-base
```

Mac:

```
TORRES_TDS_RESPALDOS=/Users/xaviertorres/Library/CloudStorage/OneDrive-TorresBusiness&LawFirm/Torres-TDS/respaldo-base
```

Luego: `docker compose up -d`. Si no defines la ruta, las copias quedan en la carpeta `respaldos` del proyecto.

Para ver si funciona: `docker compose logs respaldo` debe mostrar «copia lista».

## Restaurar una copia (por ejemplo, para pasar la base de la Mac a la PC)

Reemplaza la base actual por la de la copia. En la carpeta del proyecto:

```
docker compose stop app
docker compose exec -T db pg_restore -U torres -d torres_tds --clean --if-exists --no-owner < "RUTA\torres_tds_FECHA.dump"
docker compose start app
```

Los documentos de expedientes, si la copia los trae:

```
docker compose exec -T app tar xzf - -C /expedientes < "RUTA\expedientes_FECHA.tar.gz"
```

## Ojo

- Las copias tienen datos de clientes. La carpeta elegida es decisión de Xavier (hoy, el OneDrive de la firma).
- Si la Mac y la PC escriben en la misma carpeta, cada una deja sus propias copias con su fecha y hora: al restaurar,
  revisa de qué computadora viene la que eliges.
