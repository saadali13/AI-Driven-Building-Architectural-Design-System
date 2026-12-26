#!/usr/bin/env bash
# Turns on emails on the live server. Run from the project folder:  bash deploy/setup_email.sh
# Asks for the Gmail address and its app password (not shown), writes them to .env, restarts the API, sends a test.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "No .env here. See deploy/DEPLOY.md, step 5."; exit 1; }
DC="docker compose --env-file deploy/.env.site -f deploy/docker-compose.yml"
read -rp "Gmail address that sends the emails: " MAIL
[[ "$MAIL" =~ ^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$ ]] || { echo "That is not an email address."; exit 1; }
read -rsp "App password (16 letters, nothing is shown while you type): " PASS; echo
PASS="${PASS//[[:space:]]/}"
[ "${#PASS}" -ge 8 ] || { echo "No password given. Nothing was changed."; exit 1; }
umask 077
TMP=$(mktemp .env.XXXXXX)
trap 'rm -f "$TMP"' EXIT
grep -vE '^[[:space:]]*ARCHAI_SMTP_(HOST|PORT|USER|PASSWORD|FROM)=' .env > "$TMP" || true
{ [ -z "$(tail -c1 "$TMP")" ] || echo
  echo "ARCHAI_SMTP_HOST=smtp.gmail.com"; echo "ARCHAI_SMTP_PORT=587"; echo "ARCHAI_SMTP_USER=$MAIL"
  echo "ARCHAI_SMTP_PASSWORD=$PASS"; echo "ARCHAI_SMTP_FROM=ArchiCraft <$MAIL>"; } >> "$TMP"
unset PASS
cat "$TMP" > .env
chmod 600 .env
echo "Saved in .env. Restarting the API ..."
$DC up -d --force-recreate --no-deps api
for _ in $(seq 1 30); do
  $DC exec -T api python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/config/public', timeout=5)" 2>/dev/null && break
  sleep 4
done
$DC exec -T -e MAIL="$MAIL" api python - <<'PY'
import os
from store import emails, web_auth
t, h = emails.layout("", "Email works", ["This is the test email from the live ArchiCraft site."], "Open ArchiCraft", emails.base_url(), why="Sent by deploy/setup_email.sh.")
print("Test email sent. Look in the inbox, and in Spam the first time." if web_auth._send_email(os.environ["MAIL"], "ArchiCraft test email", t, html=h) else "Not sent, see the line above.")
PY
