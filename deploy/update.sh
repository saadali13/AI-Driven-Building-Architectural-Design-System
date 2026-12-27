#!/usr/bin/env bash
# Updates the live site to the newest commit on GitHub. Run on the server:  bash deploy/update.sh   (from the project folder)
# The website is built before anything is restarted: if the build fails, the running site is left as it is.
# If the new version does not answer, the previous one is started again.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "No .env here. See DEPLOY.md, step 5."; exit 1; }
[ -f deploy/.env.site ] || { echo "No deploy/.env.site here. See DEPLOY.md, step 5."; exit 1; }
DC="docker compose --env-file deploy/.env.site -f deploy/docker-compose.yml"
OLD=${OLD:-$(git rev-parse HEAD)}      # the version to go back to if the new one does not start

build_web() { docker run --rm -v "$PWD/frontend-v2":/w -w /w node:22 sh -c "npm ci --no-audit --no-fund && npm run build"; }
answers() {
  for _ in $(seq 1 30); do
    if $DC exec -T api python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/config/public', timeout=5)" 2>/dev/null; then return 0; fi
    sleep 4
  done
  return 1
}

git pull --ff-only
echo "Updating $OLD -> $(git rev-parse HEAD)"
$DC run --rm --no-deps -T web caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
build_web
$DC up -d --build
$DC up -d --force-recreate --no-deps web      # reads the new Caddyfile
if answers; then
  echo "The new version is running."
  $DC ps
  # the ready-made designs of the Templates page: built here when missing or changed (a few minutes, the site stays up)
  echo "Building the ready-made designs (only what is missing)..."
  $DC exec -T api python scripts/build_templates.py || echo "Some ready-made designs were not built; the site itself is fine. Run it again: $DC exec -T api python scripts/build_templates.py"
  docker image prune -f >/dev/null
else
  echo "The new version does not answer. Going back to $OLD."
  $DC logs --tail=40 api
  git checkout -q "$OLD"
  build_web
  $DC up -d --build
  $DC up -d --force-recreate --no-deps web
  echo "The old version is running again. Send the log above to the developer. (git checkout main before the next update.)"
  exit 1
fi
