#!/usr/bin/env bash
# Run on the approved Ubuntu VPS only, against a fresh production MariaDB volume.
# Usage: deployment/restore_mariadb_backup.sh BACKUP.sql EXPECTED_SHA256
set -Eeuo pipefail
umask 077

if [[ $# -ne 2 || ! -f "$1" || ! "$2" =~ ^[0-9a-fA-F]{64}$ ]]; then
    echo 'Usage: restore_mariadb_backup.sh BACKUP.sql EXPECTED_SHA256' >&2
    exit 2
fi
backup=$(realpath -- "$1")
actual=$(sha256sum -- "$backup" | awk '{print $1}')
if [[ "${actual,,}" != "${2,,}" ]]; then
    echo 'Backup checksum mismatch; restoration aborted.' >&2
    exit 1
fi

repo_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd -- "$repo_root"
compose=(docker compose -f compose.production.yaml)

# The official image creates an empty database/user on first start. Never import
# into an existing operational schema, since the dump contains DROP TABLE DDL.
existing=$("${compose[@]}" exec -T mariadb sh -c '
    MYSQL_PWD="$(cat "$MARIADB_ROOT_PASSWORD_FILE")" mariadb --user=root \
      --batch --skip-column-names information_schema \
      -e "SELECT COUNT(*) FROM TABLES WHERE TABLE_SCHEMA = '\''hawkerflow'\''"')
if [[ "$existing" != '0' ]]; then
    echo 'Target database is not empty; restoration aborted without changes.' >&2
    exit 1
fi

"${compose[@]}" exec -T mariadb sh -c '
    MYSQL_PWD="$(cat "$MARIADB_ROOT_PASSWORD_FILE")" mariadb --user=root hawkerflow' < "$backup"

counts=$("${compose[@]}" exec -T mariadb sh -c '
    MYSQL_PWD="$(cat "$MARIADB_ROOT_PASSWORD_FILE")" mariadb --user=root \
      --batch --skip-column-names information_schema \
      -e "SELECT SUM(TABLE_TYPE = '\''BASE TABLE'\''), SUM(TABLE_TYPE = '\''VIEW'\'')
          FROM TABLES WHERE TABLE_SCHEMA = '\''hawkerflow'\''"')
if [[ "$counts" != $'14\t2' ]]; then
    echo 'Import completed but table/view counts differ; do not admit traffic.' >&2
    exit 1
fi
echo 'MariaDB backup imported into the empty production schema: 14 tables and 2 views.'
