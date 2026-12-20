#!/usr/bin/env bash
# Setzt die TEST-Datenbank zurück und spielt die erfundenen Demodaten neu ein.
# Erwartet: DEMO_DB_URL (Standard: lokale Test-DB auf Port 5433). Niemals die echte DB angeben!
set -euo pipefail
DB="${DEMO_DB_URL:-postgresql://postgres@localhost:5433/tubdemo}"
case "$DB" in *supabase*|*pooler*) echo "Abbruch: echte Datenbank?" >&2; exit 1;; esac
psql "$DB" -q -c "TRUNCATE users, teams, events, tasks, parent_child, task_assignments, event_attendance, login_sessions, login_attempts RESTART IDENTITY CASCADE;"
python3 "$(dirname "$0")/seed.py" "$DB"
