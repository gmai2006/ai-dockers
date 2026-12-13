#!/bin/bash
# Creates Zammad's unprivileged role and its database (as in zammad-docker-compose).
# Runs only when the postgresql-data volume is empty.
set -o errexit -o pipefail

if [ "${ZAMMAD_DB_USER}" = "${POSTGRES_USER}" ]; then
  echo "POSTGRES_USER must differ from the superuser (postgres)" >&2
  exit 1
fi

echo "Creating the '${ZAMMAD_DB_USER}' role and the '${ZAMMAD_DB}' database"
psql --variable ON_ERROR_STOP=1 \
     --username "${POSTGRES_USER}" \
     --dbname "${POSTGRES_DB:-${POSTGRES_USER}}" \
     --variable role="${ZAMMAD_DB_USER}" \
     --variable pass="${ZAMMAD_DB_PASS}" \
     --variable db="${ZAMMAD_DB}" <<'EOSQL'
CREATE ROLE :"role" LOGIN PASSWORD :'pass';
CREATE DATABASE :"db" OWNER :"role";
EOSQL
