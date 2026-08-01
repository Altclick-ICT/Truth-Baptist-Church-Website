# Deploying to your Hostinger VPS

Everything below is copy-and-paste. It takes about ten minutes.

---

## Before you start

You need two things:

1. **Your VPS IP address** — Hostinger panel → VPS → Overview
2. **Your domain pointing at that IP** — see step 1

---

## Step 1 — Point the domain at the VPS

In the Hostinger panel, open **Domains → your domain → DNS / Nameservers**, and set
two A records:

| Type | Name | Points to |
|---|---|---|
| A | `@` | your VPS IP |
| A | `www` | your VPS IP |

DNS usually updates within 30 minutes. You can check progress at
<https://dnschecker.org>. It's fine to continue while it propagates — only the
HTTPS certificate at the end needs the domain live.

---

## Step 2 — Connect to the VPS

Hostinger panel → **VPS → Browser terminal** is the simplest route, and avoids
setting up SSH keys.

Or from your own Terminal:

```bash
ssh root@YOUR_VPS_IP
```

---

## Step 3 — Run the installer

Paste this in, replacing the domain and email:

```bash
curl -sL https://raw.githubusercontent.com/Altclick-ICT/Truth-Baptist-Church-Website/main/tibc-site/deploy/setup.sh -o setup.sh
sudo bash setup.sh truthbaptistabuja.org office@truthbaptistabuja.org
```

That single command installs Python and nginx, fetches the site, creates the
database, starts the service, opens the firewall and issues a free HTTPS
certificate.

When it finishes it prints your admin address and a generated password.
**Write that password down, then change it after your first login.**

---

## Step 4 — Finish the configuration

Two things need your own credentials, so the installer leaves them blank:

```bash
sudo nano /var/www/tibc/tibc-site/.env
```

- `MAIL_PASSWORD` — a Yahoo **App Password**, so the contact form can email you.
  Generate one at <https://login.yahoo.com/account/security>. Your normal Yahoo
  password will not work.
- `PAYSTACK_PUBLIC_KEY` and `PAYSTACK_SECRET_KEY` — from
  <https://dashboard.paystack.com> → Settings → API Keys, to switch on online
  giving. Until these are set, the giving page shows bank transfer details only.

Save with `Ctrl+O`, `Enter`, then `Ctrl+X`, and restart:

```bash
sudo systemctl restart tibc
```

---

## Publishing changes later

Commit and push from your computer, then on the server:

```bash
sudo bash /var/www/tibc/tibc-site/deploy/update.sh
```

Content changes — sermons, events, ministries, leadership — are made in the
admin panel and need no deployment at all.

---

## Checking on it

```bash
systemctl status tibc          # is the site running?
journalctl -u tibc -n 50       # recent application log
tail -f /var/log/tibc/error.log
sudo nginx -t                  # is the web server config valid?
```

**Backups.** Everything of value is in two places: `instance/tibc.db` (the
database) and `static/uploads/` (photos and audio). Copy both somewhere safe on
a schedule:

```bash
sudo tar czf ~/tibc-backup-$(date +%F).tar.gz \
     -C /var/www/tibc/tibc-site instance static/uploads
```

---

## If something goes wrong

**Site shows nginx's default page** — the old default site is still enabled:
```bash
sudo rm /etc/nginx/sites-enabled/default && sudo systemctl reload nginx
```

**502 Bad Gateway** — the app isn't running:
```bash
sudo systemctl status tibc
sudo journalctl -u tibc -n 40
```

**Certificate step failed** — DNS wasn't ready. Once the domain resolves:
```bash
sudo certbot --nginx -d yourdomain.org -d www.yourdomain.org
```

**Images missing** — permissions:
```bash
sudo chown -R tibc:www-data /var/www/tibc/tibc-site
sudo systemctl restart tibc
```
