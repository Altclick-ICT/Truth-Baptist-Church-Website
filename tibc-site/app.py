import os
import uuid
from datetime import datetime, date, timedelta
from functools import wraps

import requests
from flask import (Flask, render_template, request, redirect, url_for, flash,
                   abort, jsonify)
from flask_login import (LoginManager, login_user, logout_user, login_required,
                         current_user)
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config
from models import (db, User, Sermon, Event, Ministry, MinistryItem,
                    StaffMember, Message, Donation, Registration)
from utils import save_upload, delete_upload, send_email, naira

login_manager = LoginManager()
login_manager.login_view = 'admin_login'
login_manager.login_message = 'Please sign in to access the admin area.'


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # running behind nginx: honour X-Forwarded-* so redirects and url_for()
    # produce correct https:// links
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    login_manager.init_app(app)

    # ---- template globals -------------------------------------------------
    def asset(path):
        """static URL with a cache-busting stamp, so CSS/JS changes are picked
        up straight away despite the long browser cache on /static/."""
        url = url_for('static', filename=path)
        try:
            full = os.path.join(app.static_folder, path)
            return f"{url}?v={int(os.path.getmtime(full))}"
        except OSError:
            return url

    @app.context_processor
    def inject_globals():
        return {
            'church': app.config['CHURCH'],
            'services': app.config['SERVICES'],
            'now': datetime.utcnow(),
            'paystack_public_key': app.config['PAYSTACK_PUBLIC_KEY'],
            'schedule': app.config['SCHEDULE'],
            'map_query': app.config['MAP_QUERY'],
            'naira': naira,
            'asset': asset,
            'nav_position': app.config.get('NAV_POSITION', 'top'),
            'site_url': app.config['SITE_URL'].rstrip('/'),
            'canonical_url': app.config['SITE_URL'].rstrip('/') + request.path,
        }

    @app.template_filter('nicedate')
    def nicedate(value):
        if not value:
            return ''
        return value.strftime('%d %B %Y')

    register_public_routes(app)
    register_admin_routes(app)

    @app.errorhandler(404)
    def not_found(e):
        return render_template('404.html'), 404

    @app.errorhandler(413)
    def too_large(e):
        flash('That file is too large. Maximum upload size is 200 MB.', 'error')
        return redirect(request.referrer or url_for('admin_dashboard'))

    return app


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# =========================================================================
#  PUBLIC SITE
# =========================================================================
def register_public_routes(app):

    @app.route('/')
    def index():
        featured = (Sermon.query.filter_by(published=True, featured=True)
                    .order_by(Sermon.preached_on.desc()).first())
        if featured is None:
            featured = (Sermon.query.filter_by(published=True)
                        .order_by(Sermon.preached_on.desc()).first())

        sermons = (Sermon.query.filter_by(published=True)
                   .order_by(Sermon.preached_on.is_(None).asc(),
                             Sermon.preached_on.desc(),
                             Sermon.id.asc()).limit(3).all())
        live = Event.query.filter(Event.published.is_(True)).all()
        today = date.today()
        upcoming_dated = sorted([e for e in live if e.starts_on and e.starts_on >= today],
                                key=lambda e: e.starts_on)
        annual_progs = sorted([e for e in live if e.kind == 'annual'],
                              key=lambda e: (e.typical_month or 13))
        events = (upcoming_dated + annual_progs)[:6]
        ministries = (Ministry.query.filter_by(published=True, show_on_home=True)
                      .order_by(Ministry.sort_order.asc()).all())
        staff = (StaffMember.query.filter_by(published=True)
                 .order_by(StaffMember.sort_order.asc()).all())
        return render_template('index.html', featured=featured, sermons=sermons,
                               events=events, ministries=ministries, staff=staff)

    @app.route('/ministries')
    def ministries():
        cats = (Ministry.query.filter_by(published=True)
                .order_by(Ministry.sort_order.asc()).all())
        return render_template('ministries.html', ministries=cats)

    @app.route('/about')
    def about():
        staff = (StaffMember.query.filter_by(published=True)
                 .order_by(StaffMember.sort_order.asc()).all())
        return render_template('about.html', staff=staff)

    @app.route('/sermons')
    def sermons():
        page = request.args.get('page', 1, type=int)
        # dated sermons first (newest first), then undated ones in series order
        q = (Sermon.query.filter_by(published=True)
             .order_by(Sermon.preached_on.is_(None).asc(),
                       Sermon.preached_on.desc(),
                       Sermon.id.asc()))
        pagination = q.paginate(page=page, per_page=9, error_out=False)
        return render_template('sermons.html', pagination=pagination,
                               sermons=pagination.items)

    @app.route('/sermons/<int:sermon_id>')
    def sermon_detail(sermon_id):
        sermon = db.session.get(Sermon, sermon_id)
        if sermon is None or not sermon.published:
            abort(404)
        more = (Sermon.query.filter(Sermon.published.is_(True),
                                    Sermon.id != sermon.id)
                .order_by(Sermon.preached_on.desc()).limit(3).all())
        return render_template('sermon_detail.html', sermon=sermon, more=more)

    @app.route('/events')
    def events():
        live = Event.query.filter(Event.published.is_(True)).all()
        today = date.today()

        dated = sorted([e for e in live
                        if e.kind == 'once' and e.starts_on and e.starts_on >= today],
                       key=lambda e: e.starts_on)
        weekly = sorted([e for e in live if e.kind == 'weekly'],
                        key=lambda e: (e.church_day_index, e.time_key))
        monthly = sorted([e for e in live if e.kind == 'monthly'],
                         key=lambda e: e.id)
        annual = sorted([e for e in live if e.kind == 'annual'],
                        key=lambda e: (e.typical_month or 13, e.title))
        past = sorted([e for e in live
                       if e.kind == 'once' and e.starts_on and e.starts_on < today],
                      key=lambda e: e.starts_on, reverse=True)[:6]

        return render_template('events.html', dated=dated, weekly=weekly,
                               monthly=monthly, annual=annual, past=past,
                               today=today)

    @app.route('/contact', methods=['GET', 'POST'])
    def contact():
        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            email = request.form.get('email', '').strip()
            phone = request.form.get('phone', '').strip()
            subject = request.form.get('subject', '').strip()
            body = request.form.get('body', '').strip()
            kind = request.form.get('kind', 'general')
            honeypot = request.form.get('website', '')   # spam trap

            if honeypot:
                return redirect(url_for('contact'))
            if not name or not email or not body:
                flash('Please fill in your name, email and message.', 'error')
                return redirect(url_for('contact'))

            msg = Message(name=name, email=email, phone=phone,
                          subject=subject or 'Website enquiry',
                          body=body, kind=kind)
            db.session.add(msg)
            db.session.commit()

            ok, _ = send_email(
                subject=f"[{app.config['CHURCH']['name']}] {kind.title()}: {msg.subject}",
                body=(f"Name: {name}\nEmail: {email}\nPhone: {phone or '-'}\n"
                      f"Type: {kind}\n\n{body}\n"),
                reply_to=email)
            if ok:
                msg.emailed = True
                db.session.commit()

            flash('Thank you! Your message has been received. '
                  'We will get back to you soon.', 'success')
            return redirect(url_for('contact'))

        return render_template('contact.html')

    # ---- SEO --------------------------------------------------------------
    @app.route('/robots.txt')
    def robots_txt():
        base = app.config['SITE_URL'].rstrip('/')
        body = ("User-agent: *\n"
                "Allow: /\n"
                "Disallow: /admin\n"
                "Disallow: /register/confirmation\n\n"
                f"Sitemap: {base}/sitemap.xml\n")
        from flask import Response
        return Response(body, mimetype='text/plain')

    @app.route('/sitemap.xml')
    def sitemap_xml():
        from flask import Response
        from xml.sax.saxutils import escape
        base = app.config['SITE_URL'].rstrip('/')
        today = date.today().isoformat()

        urls = [(url_for('index'), '1.0', 'weekly'),
                (url_for('ministries'), '0.9', 'monthly'),
                (url_for('about'), '0.7', 'monthly'),
                (url_for('sermons'), '0.9', 'weekly'),
                (url_for('events'), '0.8', 'weekly'),
                (url_for('register'), '0.8', 'monthly'),
                (url_for('giving'), '0.6', 'yearly'),
                (url_for('contact'), '0.7', 'yearly')]
        for s_ in Sermon.query.filter_by(published=True).all():
            urls.append((url_for('sermon_detail', sermon_id=s_.id), '0.6', 'monthly'))

        out = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for loc, prio, freq in urls:
            out.append(f'<url><loc>{escape(base + loc)}</loc>'
                       f'<lastmod>{today}</lastmod>'
                       f'<changefreq>{freq}</changefreq>'
                       f'<priority>{prio}</priority></url>')
        out.append('</urlset>')
        return Response('\n'.join(out), mimetype='application/xml')

    # ---- REGISTRATION -----------------------------------------------------
    def _open_events():
        return sorted(
            [e for e in Event.query.filter_by(published=True, registration_open=True).all()],
            key=lambda e: (e.typical_month or 13, e.title))

    @app.route('/register')
    def register():
        return render_template('register.html', events=_open_events())

    @app.route('/register/<int:event_id>', methods=['GET', 'POST'])
    def register_event(event_id):
        event = db.session.get(Event, event_id)
        if event is None or not event.published or not event.registration_open:
            abort(404)

        if request.method == 'POST':
            if request.form.get('website'):          # spam trap
                return redirect(url_for('register'))

            church = request.form.get('church_name', '').strip()
            pastor = request.form.get('pastor_name', '').strip()
            phone = request.form.get('phone', '').strip()
            email = request.form.get('email', '').strip()
            city = request.form.get('city', '').strip()
            notes = request.form.get('notes', '').strip()
            try:
                attendees = int(request.form.get('attendees', 0))
            except ValueError:
                attendees = 0

            if not church or not pastor or not phone:
                flash('Please give the church name, pastor and a phone number.', 'error')
                return render_template('register_event.html', event=event,
                                       form=request.form)
            if attendees < 1 or attendees > 500:
                flash('Please enter how many are attending (1 or more).', 'error')
                return render_template('register_event.html', event=event,
                                       form=request.form)

            reg = Registration(
                reference='REG-' + uuid.uuid4().hex[:10].upper(),
                event_id=event.id, church_name=church, pastor_name=pastor,
                phone=phone, email=email, city=city, attendees=attendees,
                notes=notes, fee_per_person=event.fee_per_person or 0)
            db.session.add(reg)
            db.session.commit()

            if email:
                send_email(
                    subject=f'[Registration] {event.title} — {church} ({attendees})',
                    body=(f'Church: {church}\nPastor: {pastor}\nPhone: {phone}\n'
                          f'Email: {email}\nCity: {city}\nAttending: {attendees}\n'
                          f'Fee: {reg.total_naira:,} naira\nRef: {reg.reference}\n\n'
                          f'{notes}\n'),
                    reply_to=email)

            return redirect(url_for('register_done', reference=reg.reference))

        return render_template('register_event.html', event=event, form={})

    @app.route('/register/confirmation/<reference>')
    def register_done(reference):
        reg = Registration.query.filter_by(reference=reference).first() or abort(404)
        return render_template('register_done.html', reg=reg, event=reg.event)

    @app.route('/register/<reference>/pay', methods=['POST'])
    def register_pay(reference):
        """Optional: send the group to Paystack to settle the fee online."""
        reg = Registration.query.filter_by(reference=reference).first() or abort(404)
        secret = app.config['PAYSTACK_SECRET_KEY']

        if not secret or 'xxxx' in secret.lower():
            flash('Online payment is not switched on yet. Your place is reserved — '
                  'you can pay at the venue.', 'error')
            return redirect(url_for('register_done', reference=reference))
        if reg.balance_naira <= 0:
            flash('This registration is already paid in full.', 'success')
            return redirect(url_for('register_done', reference=reference))

        email = (reg.email or '').strip() or app.config['CHURCH']['email']
        try:
            resp = requests.post(
                'https://api.paystack.co/transaction/initialize',
                headers={'Authorization': f'Bearer {secret}',
                         'Content-Type': 'application/json'},
                json={'email': email,
                      'amount': int(round(reg.balance_naira * 100)),
                      'reference': reg.reference + '-' + uuid.uuid4().hex[:6].upper(),
                      'callback_url': app.config['SITE_URL'].rstrip('/') +
                                      url_for('register_paid', reference=reg.reference),
                      'metadata': {'registration': reg.reference,
                                   'church': reg.church_name,
                                   'event': reg.event.title}},
                timeout=25)
            data = resp.json()
        except Exception as exc:                       # noqa: BLE001
            app.logger.error('Paystack init failed: %s', exc)
            flash('We could not reach the payment provider. Please try again, '
                  'or pay at the venue.', 'error')
            return redirect(url_for('register_done', reference=reference))

        if data.get('status') and data.get('data', {}).get('authorization_url'):
            return redirect(data['data']['authorization_url'])
        flash(data.get('message', 'Payment could not be started.'), 'error')
        return redirect(url_for('register_done', reference=reference))

    @app.route('/register/<reference>/paid')
    def register_paid(reference):
        reg = Registration.query.filter_by(reference=reference).first() or abort(404)
        ref = request.args.get('reference', '')
        secret = app.config['PAYSTACK_SECRET_KEY']
        try:
            resp = requests.get(f'https://api.paystack.co/transaction/verify/{ref}',
                                headers={'Authorization': f'Bearer {secret}'}, timeout=25)
            data = resp.json()
            if data.get('status') and data['data'].get('status') == 'success':
                reg.amount_paid_kobo = (reg.amount_paid_kobo or 0) + int(data['data']['amount'])
                reg.payment_ref = ref
                reg.paid_at = datetime.utcnow()
                reg.payment_method = 'paystack'
                db.session.commit()
                flash('Payment received — thank you. Your place is confirmed.', 'success')
            else:
                flash('We could not confirm that payment. Please contact us.', 'error')
        except Exception as exc:                       # noqa: BLE001
            app.logger.error('Paystack verify failed: %s', exc)
            flash('We could not confirm that payment. Please contact us.', 'error')
        return redirect(url_for('register_done', reference=reference))

    # ---- GIVING (Paystack) ------------------------------------------------
    @app.route('/giving')
    def giving():
        return render_template('giving.html')

    @app.route('/giving/start', methods=['POST'])
    def giving_start():
        """Create a Paystack transaction and redirect the donor to checkout."""
        email = request.form.get('email', '').strip()
        name = request.form.get('name', '').strip()
        fund = request.form.get('fund', 'General Offering')
        try:
            amount = float(request.form.get('amount', 0))
        except ValueError:
            amount = 0

        if not email or amount < 100:
            flash('Please enter a valid email and an amount of at least ₦100.', 'error')
            return redirect(url_for('giving'))

        secret = app.config['PAYSTACK_SECRET_KEY']
        if not secret or 'xxxx' in secret.lower():
            flash('Online giving is not configured yet. '
                  'Please use the bank transfer details below.', 'error')
            return redirect(url_for('giving'))

        reference = 'TBC-' + uuid.uuid4().hex[:16].upper()
        kobo = int(round(amount * 100))

        donation = Donation(reference=reference, name=name, email=email,
                            amount_kobo=kobo, fund=fund, status='pending')
        db.session.add(donation)
        db.session.commit()

        try:
            resp = requests.post(
                'https://api.paystack.co/transaction/initialize',
                headers={'Authorization': f'Bearer {secret}',
                         'Content-Type': 'application/json'},
                json={'email': email, 'amount': kobo, 'reference': reference,
                      'callback_url': app.config['SITE_URL'].rstrip('/') +
                                      url_for('giving_callback'),
                      'metadata': {'fund': fund, 'donor_name': name}},
                timeout=25)
            data = resp.json()
        except Exception as exc:      # noqa: BLE001
            app.logger.error('Paystack init failed: %s', exc)
            flash('We could not reach the payment provider. Please try again.', 'error')
            return redirect(url_for('giving'))

        if data.get('status') and data.get('data', {}).get('authorization_url'):
            return redirect(data['data']['authorization_url'])

        donation.status = 'failed'
        db.session.commit()
        flash(data.get('message', 'Payment could not be started.'), 'error')
        return redirect(url_for('giving'))

    @app.route('/giving/callback')
    def giving_callback():
        """Paystack redirects the donor back here; verify server-side."""
        reference = request.args.get('reference', '')
        donation = Donation.query.filter_by(reference=reference).first()
        if not donation:
            abort(404)

        secret = app.config['PAYSTACK_SECRET_KEY']
        verified = False
        try:
            resp = requests.get(
                f'https://api.paystack.co/transaction/verify/{reference}',
                headers={'Authorization': f'Bearer {secret}'}, timeout=25)
            data = resp.json()
            if data.get('status') and data['data'].get('status') == 'success':
                verified = True
        except Exception as exc:      # noqa: BLE001
            app.logger.error('Paystack verify failed: %s', exc)

        donation.status = 'success' if verified else 'failed'
        donation.verified_at = datetime.utcnow()
        db.session.commit()
        return render_template('giving_result.html', donation=donation,
                               success=verified)

    @app.route('/giving/webhook', methods=['POST'])
    def giving_webhook():
        """Optional: set this URL in your Paystack dashboard for reliability."""
        payload = request.get_json(silent=True) or {}
        if payload.get('event') == 'charge.success':
            ref = payload.get('data', {}).get('reference')
            d = Donation.query.filter_by(reference=ref).first()
            if d and d.status != 'success':
                d.status = 'success'
                d.verified_at = datetime.utcnow()
                db.session.commit()
        return jsonify({'status': 'ok'})


# =========================================================================
#  ADMIN
# =========================================================================
def register_admin_routes(app):

    @app.route('/admin/login', methods=['GET', 'POST'])
    def admin_login():
        if current_user.is_authenticated:
            return redirect(url_for('admin_dashboard'))
        if request.method == 'POST':
            email = request.form.get('email', '').strip().lower()
            password = request.form.get('password', '')
            user = User.query.filter_by(email=email).first()
            if user and user.check_password(password):
                login_user(user, remember=bool(request.form.get('remember')))
                return redirect(request.args.get('next') or url_for('admin_dashboard'))
            flash('Incorrect email or password.', 'error')
        return render_template('admin/login.html')

    @app.route('/admin/logout')
    @login_required
    def admin_logout():
        logout_user()
        flash('You have been signed out.', 'success')
        return redirect(url_for('admin_login'))

    @app.route('/admin')
    @login_required
    def admin_dashboard():
        month_ago = datetime.utcnow() - timedelta(days=30)
        total = db.session.query(db.func.sum(Donation.amount_kobo)).filter(
            Donation.status == 'success', Donation.created_at >= month_ago).scalar() or 0
        stats = {
            'sermons': Sermon.query.count(),
            'events': Event.query.filter(
                db.or_(Event.starts_on >= date.today(),
                       Event.kind != 'once')).count(),
            'unread': Message.query.filter_by(is_read=False).count(),
            'registered': sum(r.attendees or 0 for r in Registration.query.all()),
            'given_30d': total,
        }
        recent_messages = (Message.query.order_by(Message.created_at.desc())
                           .limit(5).all())
        recent_donations = (Donation.query.filter_by(status='success')
                            .order_by(Donation.created_at.desc()).limit(5).all())
        return render_template('admin/dashboard.html', stats=stats,
                               recent_messages=recent_messages,
                               recent_donations=recent_donations)

    # ---- SERMONS ----------------------------------------------------------
    @app.route('/admin/sermons')
    @login_required
    def admin_sermons():
        items = Sermon.query.order_by(Sermon.preached_on.desc()).all()
        return render_template('admin/sermons.html', items=items)

    @app.route('/admin/sermons/new', methods=['GET', 'POST'])
    @app.route('/admin/sermons/<int:sermon_id>/edit', methods=['GET', 'POST'])
    @login_required
    def admin_sermon_form(sermon_id=None):
        sermon = db.session.get(Sermon, sermon_id) if sermon_id else None
        if sermon_id and sermon is None:
            abort(404)

        if request.method == 'POST':
            if sermon is None:
                sermon = Sermon()
                db.session.add(sermon)

            sermon.title = request.form.get('title', '').strip()
            sermon.preacher = request.form.get('preacher', '').strip()
            sermon.scripture = request.form.get('scripture', '').strip()
            sermon.series = request.form.get('series', '').strip()
            sermon.summary = request.form.get('summary', '').strip()
            sermon.video_url = request.form.get('video_url', '').strip()
            sermon.featured = bool(request.form.get('featured'))
            sermon.published = bool(request.form.get('published'))

            d = request.form.get('preached_on')
            sermon.preached_on = (datetime.strptime(d, '%Y-%m-%d').date()
                                  if d else date.today())

            if not sermon.title:
                flash('A sermon needs a title.', 'error')
                return render_template('admin/sermon_form.html', sermon=sermon)

            audio = save_upload(request.files.get('audio_file'), 'sermons',
                                app.config['ALLOWED_AUDIO'])
            if audio:
                delete_upload(sermon.audio_file)
                sermon.audio_file = audio

            video = save_upload(request.files.get('video_file'), 'sermons',
                                app.config['ALLOWED_VIDEO'])
            if video:
                delete_upload(sermon.video_file)
                sermon.video_file = video

            thumb = save_upload(request.files.get('thumbnail'), 'sermons',
                                app.config['ALLOWED_IMAGE'])
            if thumb:
                delete_upload(sermon.thumbnail)
                sermon.thumbnail = thumb

            if sermon.featured:      # only one featured sermon at a time
                db.session.flush()       # ensure a new sermon has an id first
                Sermon.query.filter(Sermon.id != sermon.id).update(
                    {'featured': False}, synchronize_session=False)

            db.session.commit()
            flash('Sermon saved.', 'success')
            return redirect(url_for('admin_sermons'))

        return render_template('admin/sermon_form.html', sermon=sermon)

    @app.route('/admin/sermons/<int:sermon_id>/delete', methods=['POST'])
    @login_required
    def admin_sermon_delete(sermon_id):
        sermon = db.session.get(Sermon, sermon_id) or abort(404)
        for f in (sermon.audio_file, sermon.video_file, sermon.thumbnail):
            delete_upload(f)
        db.session.delete(sermon)
        db.session.commit()
        flash('Sermon deleted.', 'success')
        return redirect(url_for('admin_sermons'))

    # ---- EVENTS -----------------------------------------------------------
    @app.route('/admin/events')
    @login_required
    def admin_events():
        items = sorted(Event.query.all(), key=lambda e: e.sort_key)
        return render_template('admin/events.html', items=items)

    @app.route('/admin/events/new', methods=['GET', 'POST'])
    @app.route('/admin/events/<int:event_id>/edit', methods=['GET', 'POST'])
    @login_required
    def admin_event_form(event_id=None):
        event = db.session.get(Event, event_id) if event_id else None
        if event_id and event is None:
            abort(404)

        if request.method == 'POST':
            if event is None:
                event = Event()
                db.session.add(event)

            event.title = request.form.get('title', '').strip()
            event.description = request.form.get('description', '').strip()
            event.start_time = request.form.get('start_time', '').strip()
            event.location = request.form.get('location', '').strip()
            event.kind = request.form.get('kind', 'once')
            event.registration_open = bool(request.form.get('registration_open'))
            event.registration_note = request.form.get('registration_note', '').strip()
            try:
                event.fee_per_person = max(0, int(request.form.get('fee_per_person') or 0))
            except ValueError:
                event.fee_per_person = 0
            event.date_note = request.form.get('date_note', '').strip()
            event.published = bool(request.form.get('published'))

            def _int(name, lo, hi):
                raw = request.form.get(name, '')
                if raw == '':
                    return None
                try:
                    v = int(raw)
                except ValueError:
                    return None
                return v if lo <= v <= hi else None

            event.weekday = _int('weekday', 0, 6)
            event.typical_month = _int('typical_month', 1, 12)

            d = request.form.get('starts_on')
            event.starts_on = (datetime.strptime(d, '%Y-%m-%d').date()
                               if d else None)
            if event.kind == 'once' and not event.starts_on:
                flash('A one-off event needs a date.', 'error')
                return render_template('admin/event_form.html', event=event)

            if not event.title:
                flash('An event needs a title.', 'error')
                return render_template('admin/event_form.html', event=event)

            img = save_upload(request.files.get('image'), 'events',
                              app.config['ALLOWED_IMAGE'])
            if img:
                delete_upload(event.image)
                event.image = img

            db.session.commit()
            flash('Event saved.', 'success')
            return redirect(url_for('admin_events'))

        return render_template('admin/event_form.html', event=event)

    @app.route('/admin/events/<int:event_id>/delete', methods=['POST'])
    @login_required
    def admin_event_delete(event_id):
        event = db.session.get(Event, event_id) or abort(404)
        delete_upload(event.image)
        db.session.delete(event)
        db.session.commit()
        flash('Event deleted.', 'success')
        return redirect(url_for('admin_events'))

    # ---- MESSAGES ---------------------------------------------------------
    @app.route('/admin/messages')
    @login_required
    def admin_messages():
        items = Message.query.order_by(Message.created_at.desc()).all()
        return render_template('admin/messages.html', items=items)

    @app.route('/admin/messages/<int:message_id>/read', methods=['POST'])
    @login_required
    def admin_message_read(message_id):
        m = db.session.get(Message, message_id) or abort(404)
        m.is_read = not m.is_read
        db.session.commit()
        return redirect(url_for('admin_messages'))

    @app.route('/admin/messages/<int:message_id>/delete', methods=['POST'])
    @login_required
    def admin_message_delete(message_id):
        m = db.session.get(Message, message_id) or abort(404)
        db.session.delete(m)
        db.session.commit()
        flash('Message deleted.', 'success')
        return redirect(url_for('admin_messages'))

    # ---- DONATIONS --------------------------------------------------------
    @app.route('/admin/donations')
    @login_required
    def admin_donations():
        items = Donation.query.order_by(Donation.created_at.desc()).all()
        total = sum(d.amount_kobo for d in items if d.status == 'success')
        return render_template('admin/donations.html', items=items, total=total)

    # ---- MINISTRIES -------------------------------------------------------
    @app.route('/admin/ministries')
    @login_required
    def admin_ministries():
        items = Ministry.query.order_by(Ministry.sort_order.asc()).all()
        return render_template('admin/ministries.html', items=items)

    @app.route('/admin/ministries/new', methods=['GET', 'POST'])
    @app.route('/admin/ministries/<int:ministry_id>/edit', methods=['GET', 'POST'])
    @login_required
    def admin_ministry_form(ministry_id=None):
        m = db.session.get(Ministry, ministry_id) if ministry_id else None
        if ministry_id and m is None:
            abort(404)

        if request.method == 'POST':
            if m is None:
                m = Ministry()
                db.session.add(m)

            m.name = request.form.get('name', '').strip()
            if not m.name:
                flash('A ministry needs a name.', 'error')
                return render_template('admin/ministry_form.html', ministry=m)

            m.short_label = request.form.get('short_label', '').strip()
            m.headline = request.form.get('headline', '').strip()
            m.description = request.form.get('description', '').strip()
            m.intro = request.form.get('intro', '').strip()
            m.scripture = request.form.get('scripture', '').strip()
            m.icon = request.form.get('icon', '📖').strip() or '📖'
            m.accent = request.form.get('accent', 'm1')
            m.contact_note = request.form.get('contact_note', '').strip()
            m.link_url = request.form.get('link_url', '').strip()
            m.link_label = request.form.get('link_label', '').strip()
            m.image_is_logo = bool(request.form.get('image_is_logo'))
            m.show_on_home = bool(request.form.get('show_on_home'))
            m.published = bool(request.form.get('published'))
            try:
                m.sort_order = int(request.form.get('sort_order') or 0)
            except ValueError:
                m.sort_order = 0

            slug = request.form.get('slug', '').strip() or Ministry.slugify(m.name)
            clash = Ministry.query.filter(Ministry.slug == slug,
                                          Ministry.id != (m.id or -1)).first()
            m.slug = f"{slug}-{uuid.uuid4().hex[:4]}" if clash else slug

            img = save_upload(request.files.get('image'), 'ministries',
                              app.config['ALLOWED_IMAGE'])
            if img:
                delete_upload(m.image)
                m.image = img

            db.session.commit()
            flash('Ministry saved.', 'success')
            return redirect(url_for('admin_ministry_form', ministry_id=m.id))

        return render_template('admin/ministry_form.html', ministry=m)

    @app.route('/admin/ministries/<int:ministry_id>/delete', methods=['POST'])
    @login_required
    def admin_ministry_delete(ministry_id):
        m = db.session.get(Ministry, ministry_id) or abort(404)
        delete_upload(m.image)
        db.session.delete(m)
        db.session.commit()
        flash('Ministry deleted.', 'success')
        return redirect(url_for('admin_ministries'))

    # ---- MINISTRY SUB-ITEMS ----------------------------------------------
    @app.route('/admin/ministries/<int:ministry_id>/items/add', methods=['POST'])
    @login_required
    def admin_item_add(ministry_id):
        m = db.session.get(Ministry, ministry_id) or abort(404)
        name = request.form.get('name', '').strip()
        if not name:
            flash('The sub-ministry needs a name.', 'error')
            return redirect(url_for('admin_ministry_form', ministry_id=m.id))

        try:
            order = int(request.form.get('sort_order') or len(m.items))
        except ValueError:
            order = len(m.items)

        db.session.add(MinistryItem(
            ministry_id=m.id, name=name,
            description=request.form.get('description', '').strip(),
            meeting_time=request.form.get('meeting_time', '').strip(),
            age_range=request.form.get('age_range', '').strip(),
            link_url=request.form.get('link_url', '').strip(),
            link_label=request.form.get('link_label', '').strip(),
            sort_order=order, published=True))
        db.session.commit()
        flash('Sub-ministry added.', 'success')
        return redirect(url_for('admin_ministry_form', ministry_id=m.id))

    @app.route('/admin/items/<int:item_id>/update', methods=['POST'])
    @login_required
    def admin_item_update(item_id):
        it = db.session.get(MinistryItem, item_id) or abort(404)
        it.name = request.form.get('name', '').strip() or it.name
        it.description = request.form.get('description', '').strip()
        it.meeting_time = request.form.get('meeting_time', '').strip()
        it.age_range = request.form.get('age_range', '').strip()
        it.published = bool(request.form.get('published'))
        try:
            it.sort_order = int(request.form.get('sort_order') or 0)
        except ValueError:
            pass
        db.session.commit()
        flash('Sub-ministry updated.', 'success')
        return redirect(url_for('admin_ministry_form', ministry_id=it.ministry_id))

    @app.route('/admin/items/<int:item_id>/delete', methods=['POST'])
    @login_required
    def admin_item_delete(item_id):
        it = db.session.get(MinistryItem, item_id) or abort(404)
        mid = it.ministry_id
        db.session.delete(it)
        db.session.commit()
        flash('Sub-ministry deleted.', 'success')
        return redirect(url_for('admin_ministry_form', ministry_id=mid))

    # ---- STAFF ------------------------------------------------------------
    @app.route('/admin/staff')
    @login_required
    def admin_staff():
        items = StaffMember.query.order_by(StaffMember.sort_order.asc()).all()
        return render_template('admin/staff.html', items=items)

    @app.route('/admin/staff/new', methods=['GET', 'POST'])
    @app.route('/admin/staff/<int:staff_id>/edit', methods=['GET', 'POST'])
    @login_required
    def admin_staff_form(staff_id=None):
        p = db.session.get(StaffMember, staff_id) if staff_id else None
        if staff_id and p is None:
            abort(404)

        if request.method == 'POST':
            if p is None:
                p = StaffMember()
                db.session.add(p)

            p.name = request.form.get('name', '').strip()
            if not p.name:
                flash('A staff member needs a name.', 'error')
                return render_template('admin/staff_form.html', person=p)

            p.role = request.form.get('role', '').strip()
            p.bio = request.form.get('bio', '').strip()
            p.email = request.form.get('email', '').strip()
            p.org = request.form.get('org', '').strip()
            p.newsletter_url = request.form.get('newsletter_url', '').strip()
            p.profile_url = request.form.get('profile_url', '').strip()
            p.published = bool(request.form.get('published'))
            try:
                p.sort_order = int(request.form.get('sort_order') or 0)
            except ValueError:
                p.sort_order = 0

            photo = save_upload(request.files.get('photo'), 'staff',
                                app.config['ALLOWED_IMAGE'])
            if photo:
                delete_upload(p.photo)
                p.photo = photo

            db.session.commit()
            flash('Staff member saved.', 'success')
            return redirect(url_for('admin_staff'))

        return render_template('admin/staff_form.html', person=p)

    @app.route('/admin/staff/<int:staff_id>/delete', methods=['POST'])
    @login_required
    def admin_staff_delete(staff_id):
        p = db.session.get(StaffMember, staff_id) or abort(404)
        delete_upload(p.photo)
        db.session.delete(p)
        db.session.commit()
        flash('Staff member deleted.', 'success')
        return redirect(url_for('admin_staff'))

    # ---- REGISTRATIONS ----------------------------------------------------
    @app.route('/admin/registrations')
    @login_required
    def admin_registrations():
        event_id = request.args.get('event', type=int)
        q = Registration.query
        if event_id:
            q = q.filter_by(event_id=event_id)
        items = q.order_by(Registration.created_at.desc()).all()
        events = [e for e in Event.query.all() if e.registrations]
        totals = {
            'groups': len(items),
            'people': sum(r.attendees or 0 for r in items),
            'due': sum(r.total_naira for r in items),
            'paid': sum(r.paid_naira for r in items),
        }
        return render_template('admin/registrations.html', items=items,
                               events=events, totals=totals, event_id=event_id)

    @app.route('/admin/registrations/<int:reg_id>/pay', methods=['POST'])
    @login_required
    def admin_registration_pay(reg_id):
        """Record a payment taken at the venue or by bank transfer."""
        reg = db.session.get(Registration, reg_id) or abort(404)
        raw = request.form.get('amount', '').strip()
        method = request.form.get('method', 'venue')
        try:
            amount = float(raw) if raw else reg.balance_naira
        except ValueError:
            flash('That amount was not a number.', 'error')
            return redirect(url_for('admin_registrations'))
        if amount <= 0:
            flash('Enter an amount greater than zero.', 'error')
            return redirect(url_for('admin_registrations'))

        reg.amount_paid_kobo = (reg.amount_paid_kobo or 0) + int(round(amount * 100))
        reg.paid_at = datetime.utcnow()
        reg.payment_method = method
        db.session.commit()
        flash(f'Recorded {naira(int(round(amount * 100)))} for {reg.church_name}.', 'success')
        return redirect(url_for('admin_registrations'))

    @app.route('/admin/registrations/<int:reg_id>/delete', methods=['POST'])
    @login_required
    def admin_registration_delete(reg_id):
        reg = db.session.get(Registration, reg_id) or abort(404)
        db.session.delete(reg)
        db.session.commit()
        flash('Registration removed.', 'success')
        return redirect(url_for('admin_registrations'))

    @app.route('/admin/registrations.csv')
    @login_required
    def admin_registrations_csv():
        """Download the door list as a spreadsheet."""
        import csv, io
        event_id = request.args.get('event', type=int)
        q = Registration.query
        if event_id:
            q = q.filter_by(event_id=event_id)
        rows = q.order_by(Registration.church_name.asc()).all()

        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(['Reference', 'Event', 'Church', 'Pastor', 'Phone', 'Email',
                    'Town/State', 'Attending', 'Fee each', 'Total', 'Paid',
                    'Balance', 'Status', 'Registered'])
        for r in rows:
            w.writerow([r.reference, r.event.title if r.event else '', r.church_name,
                        r.pastor_name, r.phone, r.email, r.city, r.attendees,
                        r.fee_per_person, r.total_naira, f'{r.paid_naira:.0f}',
                        f'{r.balance_naira:.0f}', r.status,
                        r.created_at.strftime('%Y-%m-%d %H:%M')])
        from flask import Response
        return Response(buf.getvalue(), mimetype='text/csv',
                        headers={'Content-Disposition':
                                 'attachment; filename=registrations.csv'})

    # ---- PASSWORD ---------------------------------------------------------
    @app.route('/admin/password', methods=['GET', 'POST'])
    @login_required
    def admin_password():
        if request.method == 'POST':
            old = request.form.get('current_password', '')
            new = request.form.get('new_password', '')
            confirm = request.form.get('confirm_password', '')
            if not current_user.check_password(old):
                flash('Your current password is incorrect.', 'error')
            elif len(new) < 8:
                flash('New password must be at least 8 characters.', 'error')
            elif new != confirm:
                flash('New passwords do not match.', 'error')
            else:
                current_user.set_password(new)
                db.session.commit()
                flash('Password updated.', 'success')
                return redirect(url_for('admin_dashboard'))
        return render_template('admin/password.html')


app = create_app()

if __name__ == '__main__':
    app.run(debug=True)
