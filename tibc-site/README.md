# Truth Baptist Church Ministries — Website & Admin

A complete church website with a staff admin panel, built with Python + Flask.

- **Public site** — homepage with video hero, sermons, events, giving, contact
- **Admin panel** — add sermons and events, read messages, track giving (no coding needed)
- **Contact form** — saves to the database *and* emails the church
- **Online giving** — Paystack (cards + Nigerian bank transfer)

---

## 1. Hosting — what I recommend

**PythonAnywhere (Hacker plan, about $5/month) — best choice for this church.**

| Why | Detail |
|---|---|
| Built for Flask | No server admin, no Docker, no command-line deployment |
| Always on | The site never sleeps, unlike free tiers |
| Custom domain | Point `truthbaptistabuja.org` at it |
| Free HTTPS | Automatic SSL certificate |
| Storage included | Room for sermon audio uploads |

**Alternatives**

- **Render.com** — free tier available, but the site sleeps after 15 minutes idle (first visitor waits ~50 seconds). Fine for testing; upgrade to $7/month for production.
- **Nigerian shared hosting** (Whogohost, Qservers) — cheap and local, but most cPanel plans only support PHP well. Python support is limited. Not recommended for this build.

**A note on sermon storage:** uploading video eats disk space fast. Post sermons to your Facebook page or YouTube and paste the link into the admin panel instead — it costs nothing and streams better. Reserve file uploads for audio.

---

## 2. Install and run locally

```bash
cd tibc-site

python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env              # then edit .env — see section 3
python seed.py                    # creates the database + your admin login
python app.py
```

Open <http://127.0.0.1:5000> for the site and <http://127.0.0.1:5000/admin/login> for the admin panel.

Sign in with the `ADMIN_EMAIL` and `ADMIN_PASSWORD` you set in `.env`, then **change the password immediately** under *Change password*.

---

## 3. Configure `.env`

Copy `.env.example` to `.env` and fill in these values.

### Required

| Key | What to put |
|---|---|
| `SECRET_KEY` | A long random string. Generate one: `python -c "import secrets;print(secrets.token_hex(32))"` |
| `ADMIN_EMAIL` | The email you'll sign in with |
| `ADMIN_PASSWORD` | A strong starting password (change it after first login) |

### Contact form email

The form always saves messages to the admin panel. Filling this in also emails them to you.

```
MAIL_SERVER=smtp.mail.yahoo.com
MAIL_PORT=587
MAIL_USERNAME=truthbaptistabuja@yahoo.com
MAIL_PASSWORD=your-app-password
```

> **Important:** Yahoo will not accept your normal password here. Generate an
> **App Password** at <https://login.yahoo.com/account/security> → *Generate app password*,
> and paste that instead. Gmail works the same way.

### Online giving (Paystack)

1. Create a free account at <https://paystack.com> and complete business verification.
2. Copy your keys from *Settings → API Keys & Webhooks*.
3. Paste them into `.env`:

```
PAYSTACK_PUBLIC_KEY=pk_live_xxxxx
PAYSTACK_SECRET_KEY=sk_live_xxxxx
SITE_URL=https://yourdomain.org
```

Until real keys are added, the giving page shows bank-transfer details and the online button stays disabled — nothing breaks.

**Optional but recommended:** in the Paystack dashboard set your webhook URL to
`https://yourdomain.org/giving/webhook`. This confirms payments even if a donor
closes the browser before being redirected back.

**Remember to update your bank details** in `templates/giving.html` (search for `[Add your bank]`).

---

## 4. Pages on the site

| Page | Path | What's on it |
|---|---|---|
| Home | `/` | Video hero, service times + map, ministry cards, latest sermon, leadership |
| Our Ministries | `/ministries` | Sticky jump bar, then a full section per ministry with sub-ministry cards |
| Leadership & Beliefs | `/about` | Staff grid and what we believe |
| Sermons | `/sermons` | Archive with video/audio playback |
| Events | `/events` | Upcoming and recently held |
| Giving | `/giving` | Paystack checkout + bank transfer details |
| Contact | `/contact` | Enquiry, prayer request and visit form |

## 5. Using the admin panel

| Task | Where |
|---|---|
| Post a sermon | Sermons → Add sermon. Paste a YouTube/Facebook link **or** upload audio. Tick *Feature on homepage* to make it the big card. |
| Post an event | Events → Add event. Upcoming events appear on the homepage ticker automatically. |
| Edit ministries | Ministries → Edit. Change the intro text, then add **sub-ministries** (Sunday School, Awana, etc.) at the bottom of the same page. |
| Add leadership | Leadership → Add person. Upload a square photo, or leave it blank to show their initials. |
| Read enquiries | Messages. Unread ones are flagged; reply straight from your email app. |
| Check giving | Giving. Shows every successful gift with donor, fund, and reference. |

**Ministries structure:** each ministry is a *category* (Children, Youth, Music…)
that holds any number of *sub-ministries*. On `/ministries` the category becomes a
full section with its own intro, and each sub-ministry becomes a card showing its
meeting time and age range. Categories with *Show on homepage* ticked also appear
as cards on the front page.

Only **one sermon** can be featured at a time — ticking a new one automatically un-features the old.

---

## 6. Deploying to PythonAnywhere

1. Sign up and open a **Bash console**.
2. Upload the `tibc-site` folder (or `git clone` your repository).
3. Install dependencies:
   ```bash
   cd tibc-site
   pip install --user -r requirements.txt
   ```
4. Create your `.env` (see section 3) and run `python seed.py`.
5. Go to the **Web** tab → *Add a new web app* → *Manual configuration* → *Python 3.10*.
6. Set **Source code** to `/home/YOURNAME/tibc-site`.
7. Edit the **WSGI configuration file** and replace its contents with:
   ```python
   import sys
   path = '/home/YOURNAME/tibc-site'
   if path not in sys.path:
       sys.path.insert(0, path)
   from wsgi import application
   ```
8. Under **Static files**, map URL `/static/` to `/home/YOURNAME/tibc-site/static/`.
9. Click **Reload**.

### Going live with your domain

In the Web tab add your custom domain, then create a CNAME record at your domain
registrar pointing to the address PythonAnywhere gives you. Enable **Force HTTPS**.

---

## 7. Security checklist before launch

- [ ] `SECRET_KEY` changed to a random value
- [ ] Admin password changed from the seed default
- [ ] `.env` is **never** committed to git (already in `.gitignore`)
- [ ] HTTPS forced on your host
- [ ] Paystack keys switched from `pk_test`/`sk_test` to `pk_live`/`sk_live`
- [ ] Bank details in `templates/giving.html` updated
- [ ] `MAP_QUERY` in `config.py` set to your street address (only a P.O. Box is public today, so the map currently centres on Abuja)
- [ ] Senior Pastor placeholder replaced under Leadership

---

## 8. Project layout

```
tibc-site/
├── app.py              # all routes (public + admin)
├── models.py           # database tables
├── config.py           # settings, church details, service times
├── utils.py            # file uploads + email sending
├── seed.py             # first-run setup
├── wsgi.py             # production entry point
├── templates/
│   ├── base.html       # shared layout, nav, footer
│   ├── index.html      # homepage
│   ├── sermons.html    sermon_detail.html
│   ├── events.html     contact.html
│   ├── giving.html     giving_result.html
│   └── admin/          # admin panel screens
└── static/
    ├── css/style.css   # all styling
    ├── video/hero.mp4  # homepage background video
    └── uploads/        # sermon audio + event images land here
```

**To change church details** (phone, address, service times) edit the `CHURCH`
and `SERVICES` sections in `config.py` — they update across every page at once.

---

## 9. Backups

Your data lives in one file: `instance/tibc.db`. Download it regularly, along with
the `static/uploads/` folder. On PythonAnywhere you can schedule a daily task to
copy it somewhere safe.
