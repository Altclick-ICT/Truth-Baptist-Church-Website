import os
import smtplib
import ssl
import uuid
from email.message import EmailMessage

from flask import current_app
from werkzeug.utils import secure_filename


def allowed(filename, extensions):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in extensions


def save_upload(file_storage, subfolder, extensions):
    """Save an uploaded file under static/uploads/<subfolder>/ and return its
    relative path (e.g. 'sermons/abc123.mp3'), or None if nothing valid."""
    if not file_storage or not file_storage.filename:
        return None
    if not allowed(file_storage.filename, extensions):
        return None

    safe = secure_filename(file_storage.filename)
    ext = safe.rsplit('.', 1)[1].lower()
    unique = f"{uuid.uuid4().hex[:12]}.{ext}"

    folder = os.path.join(current_app.config['UPLOAD_FOLDER'], subfolder)
    os.makedirs(folder, exist_ok=True)
    file_storage.save(os.path.join(folder, unique))
    return f"{subfolder}/{unique}"


def delete_upload(relpath):
    if not relpath:
        return
    path = os.path.join(current_app.config['UPLOAD_FOLDER'], relpath)
    try:
        if os.path.isfile(path):
            os.remove(path)
    except OSError:
        pass


def send_email(subject, body, reply_to=None):
    """Send a plain-text notification. Returns (ok, error_message)."""
    cfg = current_app.config
    if not cfg.get('MAIL_USERNAME') or not cfg.get('MAIL_PASSWORD'):
        return False, 'Mail credentials are not configured (.env)'

    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = cfg['MAIL_SENDER']
    msg['To'] = cfg['MAIL_RECIPIENT']
    if reply_to:
        msg['Reply-To'] = reply_to
    msg.set_content(body)

    try:
        context = ssl.create_default_context()
        if cfg['MAIL_PORT'] == 465:
            with smtplib.SMTP_SSL(cfg['MAIL_SERVER'], cfg['MAIL_PORT'],
                                  context=context, timeout=20) as s:
                s.login(cfg['MAIL_USERNAME'], cfg['MAIL_PASSWORD'])
                s.send_message(msg)
        else:
            with smtplib.SMTP(cfg['MAIL_SERVER'], cfg['MAIL_PORT'], timeout=20) as s:
                if cfg.get('MAIL_USE_TLS', True):
                    s.starttls(context=context)
                s.login(cfg['MAIL_USERNAME'], cfg['MAIL_PASSWORD'])
                s.send_message(msg)
        return True, None
    except Exception as exc:          # noqa: BLE001 - surface any SMTP failure
        current_app.logger.warning('Email send failed: %s', exc)
        return False, str(exc)


def naira(kobo):
    return f"₦{kobo / 100:,.2f}"
