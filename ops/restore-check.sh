#!/bin/sh
set -eu
# Run inside backup container. A fresh database avoids touching live tables.
test -s "$1"
db="restore_check_$(date +%s)_$$"
createdb "$db"
trap 'dropdb "$db"' EXIT
pg_restore --exit-on-error --no-owner --no-acl -d "$db" "$1"
psql -v ON_ERROR_STOP=1 -d "$db" -c "select version_num from alembic_version" -c "select count(*) from tickets"
