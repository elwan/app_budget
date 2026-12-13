#!/usr/bin/env bash
set -e
DATE=$(date +%F)
BACKUP_DIR=/backups
mkdir -p "$BACKUP_DIR"
export PGPASSWORD=postgres
export PGHOST=db
# Test connection
echo "Testing DB connection..."
psql -U postgres -d budget_app -c "SELECT 1" || { echo "DB connection failed"; exit 1; }
# Dump database
pg_dump -U postgres -h "$PGHOST" -d budget_app -Fc -f "$BACKUP_DIR/budget_app_${DATE}.dump"
# Also plain SQL for readability
dumpfile="$BACKUP_DIR/budget_app_${DATE}.sql"
pg_dump -U postgres -h "$PGHOST" -d budget_app > "$dumpfile"
echo "Backup created: $dumpfile and $BACKUP_DIR/budget_app_${DATE}.dump"
# Retention: keep 7 daily backups
find "$BACKUP_DIR" -maxdepth 1 -type f -name 'budget_app_*.sql' -mtime +7 -delete
find "$BACKUP_DIR" -maxdepth 1 -type f -name 'budget_app_*.dump' -mtime +7 -delete
echo "Retention applied: backups older than 7 days removed"
