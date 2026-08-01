#!/usr/bin/env bash
# Pull the latest changes and restart. Run as root:  bash update.sh
set -euo pipefail
SITE="/var/www/tibc/tibc-site"
git -C "$SITE" pull --ff-only
"$SITE/venv/bin/pip" install -q -r "$SITE/requirements.txt"
cd "$SITE" && "$SITE/venv/bin/python" seed.py     # safe: only adds what's missing
chown -R tibc:www-data "$SITE"
systemctl restart tibc
echo "Updated and restarted."
