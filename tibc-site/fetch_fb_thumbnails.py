"""Fetch poster images for any sermon that links to a Facebook video.

Run:  python fetch_fb_thumbnails.py

For each published sermon whose video_url points at Facebook and which has no
thumbnail yet, this reads the post's own preview image, crops it to 16:9 and
saves it into static/uploads/sermons/. Re-run it whenever you add new
Facebook videos — it skips sermons that already have a thumbnail.
"""
import io
import os
import re
import ssl
import urllib.request

from PIL import Image

from app import create_app
from models import db, Sermon

ssl._create_default_https_context = ssl._create_unverified_context

HEADERS = {
    'User-Agent': ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                   'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 '
                   'Safari/537.36'),
    'Accept': ('text/html,application/xhtml+xml,application/xml;q=0.9,'
               'image/avif,image/webp,*/*;q=0.8'),
    'Accept-Language': 'en-US,en;q=0.9',
    'Sec-Fetch-Mode': 'navigate',
    'Sec-Fetch-Site': 'none',
    'Upgrade-Insecure-Requests': '1',
}

OUT_W, OUT_H = 640, 360          # 16:9, comfortably sharp on the cards
VERTICAL_BIAS = 0.35             # crop slightly above centre — faces sit high


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    return urllib.request.urlopen(req, timeout=timeout).read()


def poster_url(video_url):
    """Read og:image from a Facebook video/reel page."""
    vid = re.search(r'/videos/(?:[^/]+/)?(\d{8,})', video_url) or \
          re.search(r'/reel/(\d{8,})', video_url)
    if not vid:
        return None
    html = _get('https://www.facebook.com/reel/' + vid.group(1)).decode('utf-8', 'ignore')
    m = re.search(r'property="og:image" content="([^"]+)"', html)
    return m.group(1).replace('&amp;', '&') if m else None


def to_landscape(raw):
    """Centre-crop to 16:9 and resize."""
    im = Image.open(io.BytesIO(raw)).convert('RGB')
    target = OUT_W / OUT_H
    w, h = im.size
    if w / h > target:                       # too wide -> trim sides
        nw, nh = int(h * target), h
        box = ((w - nw) // 2, 0, (w - nw) // 2 + nw, nh)
    else:                                    # too tall -> trim top/bottom
        nw, nh = w, int(w / target)
        top = int((h - nh) * VERTICAL_BIAS)
        box = (0, top, nw, top + nh)
    return im.crop(box).resize((OUT_W, OUT_H), Image.LANCZOS)


def main():
    app = create_app()
    with app.app_context():
        folder = os.path.join(app.config['UPLOAD_FOLDER'], 'sermons')
        os.makedirs(folder, exist_ok=True)

        todo = [s for s in Sermon.query.all()
                if s.video_url and 'facebook.com' in s.video_url and not s.thumbnail]
        if not todo:
            print('Every Facebook sermon already has a thumbnail — nothing to do.')
            return

        done = failed = 0
        for s in todo:
            try:
                src = poster_url(s.video_url)
                if not src:
                    print(f'  ✗ {s.title[:44]:46} no preview image published')
                    failed += 1
                    continue
                img = to_landscape(_get(src))
                name = f'fb-{re.sub(r"[^a-z0-9]+", "-", s.title.lower()).strip("-")[:40]}.jpg'
                img.save(os.path.join(folder, name), 'JPEG', quality=84, optimize=True)
                s.thumbnail = f'sermons/{name}'
                kb = os.path.getsize(os.path.join(folder, name)) / 1024
                print(f'  ✓ {s.title[:44]:46} {kb:5.0f} KB')
                done += 1
            except Exception as exc:                       # noqa: BLE001
                print(f'  ✗ {s.title[:44]:46} {type(exc).__name__}')
                failed += 1

        db.session.commit()
        print(f'\n{done} thumbnail(s) saved' + (f', {failed} failed' if failed else ''))


if __name__ == '__main__':
    main()
