#!/usr/bin/env bash
#
# One-shot server setup for the Truth Baptist Church website.
# Run as root on a fresh Ubuntu 22.04/24.04 Hostinger VPS:
#
#     bash setup.sh yourdomain.org you@email.com
#
set -euo pipefail

DOMAIN="${1:-}"
EMAIL="${2:-}"
REPO="https://github.com/Altclick-ICT/Truth-Baptist-Church-Website.git"
APPDIR="/var/www/tibc"
SITE="$APPDIR/tibc-site"

if [[ -z "$DOMAIN" || -z "$EMAIL" ]]; then
  echo "Usage: bash setup.sh yourdomain.org you@email.com"; exit 1
fi
if [[ $EUID -ne 0 ]]; then echo "Please run as root (sudo bash setup.sh ...)"; exit 1; fi

say(){ printf "\n\033[1;33m==> %s\033[0m\n" "$1"; }

say "1/8  Installing packages"
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip git nginx certbot \
                      python3-certbot-nginx ufw >/dev/null

say "2/8  Creating the service account"
id -u tibc &>/dev/null || adduser --system --group --home "$APPDIR" tibc
mkdir -p "$APPDIR" /var/log/tibc
chown -R tibc:www-data "$APPDIR" /var/log/tibc

say "3/8  Fetching the site"
if [[ -d "$SITE/.git" ]]; then
  git -C "$SITE" pull --ff-only
else
  rm -rf "$APPDIR/repo"
  git clone --depth 1 "$REPO" "$APPDIR/repo"
  # the app lives in the tibc-site subfolder of the repo
  rm -rf "$SITE"; mv "$APPDIR/repo/tibc-site" "$SITE"; rm -rf "$APPDIR/repo"
fi

say "4/8  Python environment"
python3 -m venv "$SITE/venv"
"$SITE/venv/bin/pip" install -q --upgrade pip
"$SITE/venv/bin/pip" install -q -r "$SITE/requirements.txt"

say "5/8  Configuration"
if [[ ! -f "$SITE/.env" ]]; then
  cp "$SITE/.env.example" "$SITE/.env"
  SECRET=$(python3 -c 'import secrets;print(secrets.token_hex(32))')
  ADMINPW=$(python3 -c 'import secrets;print(secrets.token_urlsafe(12))')
  sed -i "s|^SECRET_KEY=.*|SECRET_KEY=$SECRET|"          "$SITE/.env"
  sed -i "s|^ADMIN_PASSWORD=.*|ADMIN_PASSWORD=$ADMINPW|" "$SITE/.env"
  sed -i "s|^SITE_URL=.*|SITE_URL=https://$DOMAIN|"      "$SITE/.env"
  echo "$ADMINPW" > "$APPDIR/FIRST_ADMIN_PASSWORD.txt"
  chmod 600 "$APPDIR/FIRST_ADMIN_PASSWORD.txt"
  NEWPW=1
fi
chmod 600 "$SITE/.env"

say "6/8  Database and starter content"
cd "$SITE" && "$SITE/venv/bin/python" seed.py
mkdir -p "$SITE/instance" "$SITE/static/uploads"/{sermons,events,ministries,staff}
chown -R tibc:www-data "$SITE"
find "$SITE/static/uploads" -type d -exec chmod 775 {} \;
chmod 775 "$SITE/instance"

say "7/8  Web server"
install -m 644 "$SITE/deploy/tibc.service" /etc/systemd/system/tibc.service
sed "s/DOMAIN_NAME/$DOMAIN/g" "$SITE/deploy/nginx-site.conf" > /etc/nginx/sites-available/tibc
ln -sf /etc/nginx/sites-available/tibc /etc/nginx/sites-enabled/tibc
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl daemon-reload
systemctl enable --now tibc
systemctl restart tibc nginx

ufw allow OpenSSH >/dev/null 2>&1 || true
ufw allow 'Nginx Full' >/dev/null 2>&1 || true
ufw --force enable >/dev/null 2>&1 || true

say "8/8  HTTPS certificate"
certbot --nginx -d "$DOMAIN" -d "www.$DOMAIN" \
        --non-interactive --agree-tos -m "$EMAIL" --redirect || {
  echo "Certificate step failed - usually means DNS is not pointing here yet."
  echo "Once the domain resolves to this server, run:"
  echo "   certbot --nginx -d $DOMAIN -d www.$DOMAIN"
}

printf "\n\033[1;32mDone.\033[0m\n"
echo "Website:  https://$DOMAIN"
echo "Admin:    https://$DOMAIN/admin/login"
echo "Sign in:  $(grep '^ADMIN_EMAIL=' "$SITE/.env" | cut -d= -f2)"
if [[ "${NEWPW:-0}" == "1" ]]; then
  echo "Password: $(cat "$APPDIR/FIRST_ADMIN_PASSWORD.txt")   <- change it after first login"
fi
echo
echo "Still to configure in $SITE/.env :"
echo "  MAIL_PASSWORD    Yahoo App Password, so the contact form emails you"
echo "  PAYSTACK_*       keys, to switch on online giving"
echo "Then: systemctl restart tibc"
