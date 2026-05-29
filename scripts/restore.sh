#!/usr/bin/env bash
# restore.sh – loads a JSON dump created by backup.sh
set -euo pipefail

if [[ $# -lt 1 ]]; then
    echo "Usage: $0 <backup-file>"
    exit 1
fi

FILE="$1"
python manage.py loaddata "$FILE"
echo "Database restored from $FILE"