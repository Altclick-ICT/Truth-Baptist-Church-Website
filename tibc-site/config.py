import os
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, '.env'))


def _bool(name, default=False):
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in ('1', 'true', 'yes', 'on')


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-only-insecure-key'

    SQLALCHEMY_DATABASE_URI = (
        os.environ.get('DATABASE_URL')
        or 'sqlite:///' + os.path.join(basedir, 'instance', 'tibc.db')
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Uploads
    UPLOAD_FOLDER = os.path.join(basedir, 'static', 'uploads')
    MAX_CONTENT_LENGTH = 200 * 1024 * 1024  # 200 MB
    ALLOWED_AUDIO = {'mp3', 'm4a', 'wav', 'aac', 'ogg'}
    ALLOWED_VIDEO = {'mp4', 'mov', 'webm', 'm4v'}
    ALLOWED_IMAGE = {'jpg', 'jpeg', 'png', 'webp', 'gif'}

    # Mail
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.mail.yahoo.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = _bool('MAIL_USE_TLS', True)
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_SENDER = os.environ.get('MAIL_SENDER') or os.environ.get('MAIL_USERNAME')
    MAIL_RECIPIENT = os.environ.get('MAIL_RECIPIENT') or 'truthbaptistabuja@yahoo.com'

    # Paystack
    PAYSTACK_PUBLIC_KEY = os.environ.get('PAYSTACK_PUBLIC_KEY', '')
    PAYSTACK_SECRET_KEY = os.environ.get('PAYSTACK_SECRET_KEY', '')
    SITE_URL = os.environ.get('SITE_URL', 'http://127.0.0.1:5000')

    # Church details (edit here, used across the site)
    CHURCH = {
        'name': 'Truth Baptist Church',
        'full_name': 'Truth Baptist Church Ministries',
        'city': 'Nyanya, Abuja, Nigeria',
        'address': 'Truth Baptist Church, Nyanya, Abuja, FCT',
        'postal': 'P.O. Box 11491, Abuja, Nigeria 900001',
        'phone': '0805 323 1487',
        'phone_intl': '+2348053231487',
        'email': 'truthbaptistabuja@yahoo.com',
        'facebook': 'https://www.facebook.com/Abuja.Impact.Ministries',
        'blog': 'https://missionaryholmes.blogspot.com/',
        'tagline': 'See what God can do through you.',
    }

    # Where the floating nav sits: 'top' or 'bottom'.
    NAV_POSITION = os.environ.get('NAV_POSITION', 'bottom')

    # Google Maps embed. Refine with the exact street once you have one.
    MAP_QUERY = os.environ.get('MAP_QUERY', 'Nyanya, Abuja, Nigeria')

    SERVICES = [
        {'day': 'Sunday',   'name': 'Sunday School',            'time': '9:00 AM'},
        {'day': 'Sunday',   'name': 'Sunday Morning Service',   'time': '10:00 AM'},
        {'day': 'Thursday', 'name': 'Awana',                    'time': '5:00 PM'},
        {'day': 'Thursday', 'name': 'Bible Study & Prayer Meeting', 'time': '6:30 PM'},
        {'day': 'Friday',   'name': 'Youth Meeting',            'time': '5:00 PM'},
        {'day': 'Saturday', 'name': 'Choir Practice',           'time': '9:00 AM'},
        {'day': 'Saturday', 'name': 'Soulwinning & Visitation', 'time': ''},
        {'day': '1st Sunday', 'name': "Lord's Supper",          'time': '5:00 PM'},
        {'day': '2nd Sunday', 'name': 'House Fellowship',       'time': '5:00 PM'},
    ]

    # Service schedule grouped by day, for the footer and homepage panels
    SCHEDULE = [
        ('Sundays', [
            ('Sunday School', '9:00 AM'),
            ('Morning Worship Service', '10:00 AM'),
            ("Lord's Supper (1st Sunday)", '5:00 PM'),
            ('House Fellowship (2nd Sunday)', '5:00 PM'),
        ]),
        ('Thursdays', [
            ('Awana', '5:00 PM'),
            ('Bible Study & Prayer Meeting', '6:30 PM'),
        ]),
        ('Fridays', [
            ('Youth Meeting', '5:00 PM'),
        ]),
        ('Saturdays', [
            ('Choir Practice', '9:00 AM'),
            ('Soulwinning & Visitation', ''),
        ]),
    ]
