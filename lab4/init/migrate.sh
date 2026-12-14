#!/bin/sh
set -eu
: "${PGHOST:?}" "${PGPORT:?}" "${PGDATABASE:?}" "${PGUSER:?}" "${PGPASSWORD:?}"
: "${INIT_APP_USER:?}" "${INIT_APP_PASSWORD:?}"
export PGCONNECT_TIMEOUT=5
attempt=0
until pg_isready --host="$PGHOST" --port="$PGPORT" --username="$PGUSER" --dbname="$PGDATABASE"; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 90 ]; then
        echo 'PostgreSQL did not become ready within 180 seconds' >&2
        exit 1
    fi
    sleep 2
done
exec psql --no-password --set=ON_ERROR_STOP=1 --single-transaction \
    --file=/init/001_schema.sql
