import re
from datetime import datetime, date
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, default='Administrator')
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)

    def __repr__(self):
        return f'<User {self.email}>'


class Sermon(db.Model):
    __tablename__ = 'sermons'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    preacher = db.Column(db.String(120), default='')
    scripture = db.Column(db.String(120), default='')
    series = db.Column(db.String(120), default='')
    summary = db.Column(db.Text, default='')
    preached_on = db.Column(db.Date, default=date.today, index=True)

    # Either an uploaded file or an external link (YouTube / Facebook)
    audio_file = db.Column(db.String(255))
    video_file = db.Column(db.String(255))
    video_url = db.Column(db.String(500))
    thumbnail = db.Column(db.String(255))

    featured = db.Column(db.Boolean, default=False, index=True)
    published = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def embed_url(self):
        """Convert a YouTube/Facebook watch link into an embeddable one."""
        u = (self.video_url or '').strip()
        if not u:
            return None
        if 'youtube.com/watch?v=' in u:
            return 'https://www.youtube.com/embed/' + u.split('watch?v=')[1].split('&')[0]
        if 'youtu.be/' in u:
            return 'https://www.youtube.com/embed/' + u.split('youtu.be/')[1].split('?')[0]
        if 'youtube.com/embed/' in u:
            return u
        if 'facebook.com' in u:
            return 'https://www.facebook.com/plugins/video.php?href=' + u
        return u

    def __repr__(self):
        return f'<Sermon {self.title}>'


WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday',
            'Friday', 'Saturday', 'Sunday']
MONTHS = ['', 'January', 'February', 'March', 'April', 'May', 'June', 'July',
          'August', 'September', 'October', 'November', 'December']


class Event(db.Model):
    """An event, which may be a one-off, a weekly/monthly regular, or an
    annual programme whose dates are not yet announced.
    """
    __tablename__ = 'events'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default='')

    # 'once' | 'weekly' | 'monthly' | 'annual'
    kind = db.Column(db.String(20), default='once', index=True)

    starts_on = db.Column(db.Date, nullable=True, index=True)   # dated events
    start_time = db.Column(db.String(40), default='')
    weekday = db.Column(db.Integer)          # 0=Mon .. 6=Sun, for weekly order
    typical_month = db.Column(db.Integer)    # 1-12, orders annual programmes
    date_note = db.Column(db.String(160), default='')  # "Dates to be announced"

    location = db.Column(db.String(200), default='')
    image = db.Column(db.String(255))
    featured = db.Column(db.Boolean, default=False, index=True)
    published = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # ---- registration ----
    registration_open = db.Column(db.Boolean, default=False, index=True)
    fee_per_person = db.Column(db.Integer, default=0)      # naira, 0 = free
    registration_note = db.Column(db.Text, default='')

    registrations = db.relationship('Registration', backref='event',
                                    cascade='all, delete-orphan', lazy='selectin')

    @property
    def fee_display(self):
        return f"₦{self.fee_per_person:,} per person" if self.fee_per_person else 'No fee'

    @property
    def weekday_name(self):
        if self.weekday is None:
            return ''
        return WEEKDAYS[self.weekday % 7]

    @property
    def month_name(self):
        if not self.typical_month:
            return ''
        return MONTHS[self.typical_month]

    @property
    def when(self):
        """Human-readable timing, whichever fields are set."""
        if self.kind == 'weekly' and self.weekday is not None:
            return f"{self.weekday_name}s" + (f", {self.start_time}" if self.start_time else '')
        if self.kind == 'monthly':
            return self.date_note or 'Monthly'
        if self.kind == 'annual':
            base = self.month_name or ''
            note = self.date_note or 'dates to be announced'
            return f"{base} — {note}" if base else note
        if self.starts_on:
            d = self.starts_on.strftime('%d %B %Y')
            return f"{d}, {self.start_time}" if self.start_time else d
        return self.date_note or ''

    @property
    def church_day_index(self):
        """Order the week the way a church reads it: Sunday first, Saturday last."""
        if self.weekday is None:
            return 9
        return (self.weekday + 1) % 7      # Sun->0, Mon->1, ... Sat->6

    @property
    def time_key(self):
        """Minutes past midnight, so 9:00 AM sorts before 10:00 AM."""
        t = (self.start_time or '').strip().upper()
        if not t:
            return 24 * 60 + 1             # untimed items sit at the end of the day
        m = re.match(r'^(\d{1,2})(?::(\d{2}))?\s*(AM|PM)?', t)
        if not m:
            return 24 * 60 + 1
        hour = int(m.group(1)) % 12
        minute = int(m.group(2) or 0)
        if m.group(3) == 'PM':
            hour += 12
        elif m.group(3) is None and int(m.group(1)) < 12:
            hour = int(m.group(1))         # 24-hour style input
        return hour * 60 + minute

    @property
    def sort_key(self):
        """Chronological ordering across all kinds."""
        if self.starts_on:
            return (0, self.starts_on.toordinal())
        if self.kind == 'weekly':
            return (1, self.church_day_index, self.time_key)
        if self.kind == 'monthly':
            return (2, self.typical_month or 13)
        return (3, self.typical_month or 13)

    def __repr__(self):
        return f'<Event {self.title}>'


class Ministry(db.Model):
    """A ministry *category* (Children, Youth, Music, ...).

    Appears as a card on the homepage and as a full section on /ministries.
    Each category may hold any number of MinistryItem sub-ministries.
    """
    __tablename__ = 'ministries'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False)
    slug = db.Column(db.String(80), unique=True, index=True)
    short_label = db.Column(db.String(60), default='')    # for the jump bar
    headline = db.Column(db.String(240), default='')      # homepage card headline
    description = db.Column(db.Text, default='')          # homepage card blurb
    intro = db.Column(db.Text, default='')                # long intro on /ministries
    scripture = db.Column(db.String(200), default='')
    icon = db.Column(db.String(16), default='📖')
    accent = db.Column(db.String(16), default='m1')
    image = db.Column(db.String(255))
    image_is_logo = db.Column(db.Boolean, default=False)   # fit inside, don't crop
    contact_note = db.Column(db.String(300), default='')
    link_url = db.Column(db.String(500), default='')
    link_label = db.Column(db.String(80), default='')
    show_on_home = db.Column(db.Boolean, default=True, index=True)
    sort_order = db.Column(db.Integer, default=0, index=True)
    published = db.Column(db.Boolean, default=True, index=True)

    items = db.relationship('MinistryItem', backref='ministry',
                            cascade='all, delete-orphan',
                            order_by='MinistryItem.sort_order',
                            lazy='selectin')

    @staticmethod
    def slugify(text):
        out = ''.join(c.lower() if c.isalnum() else '-' for c in (text or ''))
        while '--' in out:
            out = out.replace('--', '-')
        return out.strip('-') or 'ministry'

    @property
    def live_items(self):
        return [i for i in self.items if i.published]

    def __repr__(self):
        return f'<Ministry {self.name}>'


class MinistryItem(db.Model):
    """A sub-ministry inside a category (e.g. 'Sunday School' under Children)."""
    __tablename__ = 'ministry_items'
    id = db.Column(db.Integer, primary_key=True)
    ministry_id = db.Column(db.Integer, db.ForeignKey('ministries.id'),
                            nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, default='')
    meeting_time = db.Column(db.String(160), default='')   # "Thursdays, 5:00 PM"
    age_range = db.Column(db.String(120), default='')      # "Ages 3 - Primary 6"
    link_url = db.Column(db.String(500), default='')
    link_label = db.Column(db.String(80), default='')
    sort_order = db.Column(db.Integer, default=0, index=True)
    published = db.Column(db.Boolean, default=True)

    def __repr__(self):
        return f'<MinistryItem {self.name}>'


class StaffMember(db.Model):
    """Pastors, missionaries and church workers shown on the homepage."""
    __tablename__ = 'staff'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    role = db.Column(db.String(160), default='')
    bio = db.Column(db.Text, default='')
    photo = db.Column(db.String(255))
    email = db.Column(db.String(160), default='')
    org = db.Column(db.String(120), default='')            # e.g. "FBMI Missionary"
    newsletter_url = db.Column(db.String(500), default='')  # prayer-letter feed
    profile_url = db.Column(db.String(500), default='')
    sort_order = db.Column(db.Integer, default=0, index=True)
    published = db.Column(db.Boolean, default=True, index=True)

    @property
    def initials(self):
        parts = [p for p in (self.name or '').replace('.', ' ').split() if p[:1].isalpha()]
        return ''.join(p[0].upper() for p in parts[:2]) or '?'

    def __repr__(self):
        return f'<StaffMember {self.name}>'


class Message(db.Model):
    """Contact form / prayer request submissions."""
    __tablename__ = 'messages'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False)
    email = db.Column(db.String(160), nullable=False)
    phone = db.Column(db.String(60), default='')
    subject = db.Column(db.String(200), default='')
    body = db.Column(db.Text, nullable=False)
    kind = db.Column(db.String(40), default='general')  # general | prayer | visit
    is_read = db.Column(db.Boolean, default=False, index=True)
    emailed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def __repr__(self):
        return f'<Message {self.name}>'


class Donation(db.Model):
    __tablename__ = 'donations'
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(120), unique=True, nullable=False, index=True)
    name = db.Column(db.String(140), default='')
    email = db.Column(db.String(160), nullable=False)
    amount_kobo = db.Column(db.Integer, nullable=False)   # Paystack works in kobo
    currency = db.Column(db.String(10), default='NGN')
    fund = db.Column(db.String(80), default='General Offering')
    status = db.Column(db.String(40), default='pending', index=True)  # pending|success|failed
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    verified_at = db.Column(db.DateTime)

    @property
    def amount(self):
        return self.amount_kobo / 100.0

    def __repr__(self):
        return f'<Donation {self.reference} {self.status}>'


class Registration(db.Model):
    """A church group registering for a conference or camp.

    One record per church, with the number attending. Payment is optional —
    a group may pay online now or settle at the venue, so the amount paid is
    tracked separately from the amount owed.
    """
    __tablename__ = 'registrations'
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(40), unique=True, nullable=False, index=True)
    event_id = db.Column(db.Integer, db.ForeignKey('events.id'),
                         nullable=False, index=True)

    church_name = db.Column(db.String(200), nullable=False)
    pastor_name = db.Column(db.String(160), nullable=False)
    phone = db.Column(db.String(60), nullable=False)
    email = db.Column(db.String(160), default='')
    city = db.Column(db.String(120), default='')
    attendees = db.Column(db.Integer, nullable=False, default=1)
    notes = db.Column(db.Text, default='')

    # fee is snapshotted so later price changes don't rewrite past records
    fee_per_person = db.Column(db.Integer, default=0)      # naira
    amount_paid_kobo = db.Column(db.Integer, default=0)
    payment_ref = db.Column(db.String(120))
    paid_at = db.Column(db.DateTime)
    payment_method = db.Column(db.String(30), default='')  # paystack | venue | transfer

    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    @property
    def total_naira(self):
        return (self.fee_per_person or 0) * (self.attendees or 0)

    @property
    def total_kobo(self):
        return self.total_naira * 100

    @property
    def paid_naira(self):
        return (self.amount_paid_kobo or 0) / 100

    @property
    def balance_naira(self):
        return max(self.total_naira - self.paid_naira, 0)

    @property
    def status(self):
        if self.total_naira == 0:
            return 'free'
        if self.amount_paid_kobo >= self.total_kobo and self.total_kobo > 0:
            return 'paid'
        if self.amount_paid_kobo > 0:
            return 'part-paid'
        return 'unpaid'

    def __repr__(self):
        return f'<Registration {self.reference} {self.church_name}>'
