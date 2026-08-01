#!/usr/bin/env bash
#
# Publish the latest changes to the live site.  Run as root on the VPS:
#
#     sudo bash /var/www/tibc/tibc-site/deploy/update.sh
#
# setup.sh installs the app WITHOUT a .git directory, so this fetches a fresh
# copy and syncs it over the top, carefully preserving anything that only
# exists on the server:
#     .env                 your secrets
#     instance/            the database (sermons, events, messages, giving)
#     static/uploads/      images added through the admin panel
#     venv/                the python environment
#
set -euo pipefail

SITE="/var/www/tibc/tibc-site"
REPO="https://github.com/Altclick-ICT/Truth-Baptist-Church-Website.git"

[[ $EUID -eq 0 ]] || { echo "Please run with sudo."; exit 1; }
[[ -d "$SITE" ]]  || { echo "No install found at $SITE - run setup.sh first."; exit 1; }

command -v rsync >/dev/null || { echo "==> installing rsync"; apt-get update -qq; apt-get install -y -qq rsync; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "==> 1/5  Fetching the latest version"
git clone --depth 1 "$REPO" "$TMP/repo" --quiet
[[ -d "$TMP/repo/tibc-site" ]] || { echo "Repo layout unexpected - aborting."; exit 1; }

echo "==> 2/5  Backing up the database"
STAMP="$(date +%F-%H%M)"
mkdir -p /var/backups/tibc
if [[ -f "$SITE/instance/tibc.db" ]]; then
  tar czf "/var/backups/tibc/pre-update-$STAMP.tar.gz" \
      -C "$SITE" instance static/uploads 2>/dev/null || true
  echo "    saved /var/backups/tibc/pre-update-$STAMP.tar.gz"
fi

echo "==> 3/5  Updating the code"
rsync -a --delete \
      --exclude='.env' \
      --exclude='instance/' \
      --exclude='venv/' \
      --exclude='static/uploads/' \
      "$TMP/repo/tibc-site/" "$SITE/"

# add any new images from the repo without removing admin-uploaded ones
rsync -a "$TMP/repo/tibc-site/static/uploads/" "$SITE/static/uploads/" 2>/dev/null || true

echo "==> 4/5  Dependencies and database"
"$SITE/venv/bin/pip" install -q -r "$SITE/requirements.txt"
cd "$SITE" && "$SITE/venv/bin/python" seed.py    # idempotent: only adds what's missing

chown -R tibc:www-data "$SITE"
find "$SITE/static/uploads" -type d -exec chmod 775 {} \; 2>/dev/null || true
chmod 775 "$SITE/instance" 2>/dev/null || true

echo "==> 5/5  Restarting"
systemctl restart tibc
sleep 2
if systemctl is-active --quiet tibc; then
  printf "\n\033[1;32mUpdated and running.\033[0m  https://tbcabuja.com\n"
else
  printf "\n\033[1;31mService did not come back up.\033[0m  Check: journalctl -u tibc -n 40\n"
  exit 1
fi
