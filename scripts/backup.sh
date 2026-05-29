#!/usr/bin/env bash
# backup.sh – dumps the whole DB to a timestamped JSON file
set -euo pipefail

TS=$(date +"%Y%m%d_%H%M%S")
FILE="db_backup_${TS}.json"

# Exclude static auth tables (they never change)
python manage.py dumpdata --exclude auth.Permission --exclude contenttypes > "$FILE"

echo "Backup written to $FILE"