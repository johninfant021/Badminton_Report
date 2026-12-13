"""Page weight: player photos go out as their own files instead of base64 inside the pages.

externalize(html, root) writes every embedded raster photo (data:image/webp|jpeg|png;base64,...) to
<root>/img/<hash>.<ext> and puts the relative path in its place. The name is a hash of the bytes, so a browser
keeps the file in its cache until the photo itself changes, and the pages shrink by the photos' weight (base64
does not compress, so it was most of what a phone downloaded). SVG data URIs are small text and stay inline.
prune(root, pages) removes files in img/ that no page refers to any more (a replaced photo).
"""
import base64, hashlib, os, re

IMG_DIR = 'img'
_RX = re.compile(r'data:image/(webp|jpeg|png);base64,([A-Za-z0-9+/=]+)')


def externalize(html, root):
    os.makedirs(os.path.join(root, IMG_DIR), exist_ok=True)
    done = {}

    def one(m):
        key = m.group(0)
        if key not in done:
            ext = 'jpg' if m.group(1) == 'jpeg' else m.group(1)
            raw = base64.b64decode(m.group(2))
            name = f'{IMG_DIR}/{hashlib.sha1(raw).hexdigest()[:12]}.{ext}'
            path = os.path.join(root, name)
            if not os.path.exists(path):
                with open(path, 'wb') as f:
                    f.write(raw)
            done[key] = name
        return done[key]

    return _RX.sub(one, html)


def prune(root, pages):
    used = set()
    for p in pages:
        if os.path.exists(p):
            used.update(re.findall(IMG_DIR + r'/[0-9a-f]{12}\.(?:webp|jpg|png)', open(p, encoding='utf-8').read()))
    d = os.path.join(root, IMG_DIR)
    gone = 0
    for f in os.listdir(d) if os.path.isdir(d) else []:
        if re.fullmatch(r'[0-9a-f]{12}\.(?:webp|jpg|png)', f) and f'{IMG_DIR}/{f}' not in used:
            os.remove(os.path.join(d, f)); gone += 1
    return len(used), gone
