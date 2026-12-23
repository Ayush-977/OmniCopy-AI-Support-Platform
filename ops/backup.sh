#!/bin/sh
set -eu
umask 077
file="/backups/omni-$(date -u +%Y%m%dT%H%M%SZ).dump"
trap 'rm -f "$file.part"' EXIT
pg_dump -Fc --no-owner --no-acl -f "$file.part"
pg_restore -l "$file.part" >/dev/null
mv "$file.part" "$file"
find /backups -name 'omni-*.dump' -type f -mtime +14 -exec rm -f {} \;
