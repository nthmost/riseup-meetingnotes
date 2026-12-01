#!/bin/bash
# deploy/scheduled-fetch.sh — capture a meeting's raw pad into the archive,
# robustly, across the whole Wed→Mon window after a Tuesday meeting.
#
# Why this exists: the pad is reused weekly and a single scheduled fetch is a
# single point of failure — one unreachable morning (or an early pad reset)
# silently loses the week. This runs every day Wed–Mon, always targeting the
# most recent Tuesday meeting. Capture is idempotent, so:
#   • the first good grab wins and every later run is a quiet no-op
#     → nobody can keep padding the notes all week; the Wed version is frozen
#   • a failed/blank day costs nothing — a later day in the window retries
#     → a transient outage (what dropped 2026-11-24) no longer loses notes
# Blank/reset pads are NOT captured (pipeline.run --require-content, exit 2), so
# a blank grab can't masquerade as the meeting and block the real notes.
#
# Alerts (Discord, $DISCORD_WEBHOOK_URL) fire on a hard fetch failure any day,
# and on a still-missing meeting at the end of the window (Monday) — the signal
# that was missing when 2026-11-24 slipped through unnoticed for a week.
set -u

APP_DIR="${APP_DIR:-/opt/nbmeetingnotes}"
PYTHON="${PYTHON:-$APP_DIR/venv/bin/python3}"
MAX_ATTEMPTS="${MAX_ATTEMPTS:-5}"
RETRY_SLEEP="${RETRY_SLEEP:-300}"

cd "$APP_DIR" || { echo "cannot cd to $APP_DIR"; exit 1; }

# Day-of-week (UTC): 1=Mon .. 7=Sun. Target = most recent Tuesday (dow 2).
DOW="$(date -u +%u)"
if [ "$DOW" = "2" ]; then
  echo "today is Tuesday (meeting day) — skipping fetch until tomorrow"
  exit 0
fi
OFFSET=$(( (DOW - 2 + 7) % 7 ))
DATE="$(date -u -d "$OFFSET days ago" +%Y_%m_%d)"
IS_LAST_DAY=$([ "$DOW" = "1" ] && echo 1 || echo 0)   # Monday = last chance

alert() {
  local msg="$1"
  echo "ALERT: $msg"
  if [ -n "${DISCORD_WEBHOOK_URL:-}" ]; then
    local payload
    payload="$(python3 -c 'import json,sys; print(json.dumps({"content": sys.argv[1]}))' "$msg")"
    curl -fsS -m 15 -H 'Content-Type: application/json' -d "$payload" \
      "$DISCORD_WEBHOOK_URL" >/dev/null || echo "WARN: Discord alert POST failed"
  else
    echo "WARN: DISCORD_WEBHOOK_URL unset — alert not sent"
  fi
}

echo "scheduled-fetch: target meeting $DATE (dow=$DOW, last_day=$IS_LAST_DAY)"

attempt=1
while [ "$attempt" -le "$MAX_ATTEMPTS" ]; do
  "$PYTHON" -m pipeline.run --date "$DATE" --fetch-only --require-content
  rc=$?
  case "$rc" in
    0)
      echo "have notes for $DATE (captured or already present) — done"
      exit 0 ;;
    2)
      echo "pad for $DATE is still the blank/reset template — not capturing"
      if [ "$IS_LAST_DAY" = "1" ]; then
        alert "📝 nbarchive: meeting **$DATE** has no notes on the pad after the full Wed–Mon window. They may never have been posted — check pad.riseup.net/p/nbmeeting before it's reset for the next meeting."
      fi
      exit 0 ;;
    *)
      echo "fetch attempt $attempt/$MAX_ATTEMPTS for $DATE failed (rc=$rc)"
      if [ "$attempt" -lt "$MAX_ATTEMPTS" ]; then
        echo "retrying in ${RETRY_SLEEP}s"; sleep "$RETRY_SLEEP"
      fi ;;
  esac
  attempt=$((attempt + 1))
done

alert "⚠️ nbarchive: fetch for meeting **$DATE** FAILED after $MAX_ATTEMPTS attempts (network/pad error). Notes are likely still on the pad but uncaptured; the daily window will retry. If this persists through Monday the week is at risk."
exit 1
