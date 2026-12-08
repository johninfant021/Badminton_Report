<<<<<<< HEAD
"""A dark indoor-stadium backdrop for the champions pop-up, drawn with Pillow (no photo, no download).

Floodlight banks with bloom along the roof, light shafts, a soft out-of-focus crowd in the stands with
purple and cyan LED ribbons, and a glossy court floor in perspective. It is drawn once and kept in
build/stadium.webp; delete that file to draw it again. Seeded, so every build gives the same picture.
"""
import base64
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1600, 900
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'stadium.webp')


def _layer():
    return Image.new('RGB', (W, H), (0, 0, 0))


def _add(base, layer, k=1.0):
    return np.clip(base + np.asarray(layer, dtype=np.float32) * k, 0, 255)


def draw():
    rng = np.random.default_rng(11)
    y = np.linspace(0, 1, H)[:, None, None]
    top, mid, bot = np.array([5, 8, 20.]), np.array([12, 16, 38.]), np.array([3, 5, 11.])
    img = np.where(y < .45, top + (mid - top) * (y / .45), mid + (bot - mid) * ((y - .45) / .55)) * np.ones((1, W, 1))

    # haze: purple over the middle, blue at the sides
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    def blob(cx, cy, rx, ry, col, k):
        d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
        return np.exp(-d)[:, :, None] * np.array(col, np.float32)[None, None, :] * k
    img += blob(800, 240, 620, 280, (70, 40, 140), .32)
    img += blob(120, 420, 380, 360, (0, 70, 150), .3)
    img += blob(1480, 420, 380, 360, (0, 70, 150), .3)
    img += blob(800, 720, 700, 160, (0, 60, 60), .35)

    # crowd: out-of-focus heads and shirts in the stands, thicker towards the sides
    crowd = Image.new('RGB', (W, H), (0, 0, 0)); cd = ImageDraw.Draw(crowd)
    tones = [(120, 90, 70), (90, 70, 60), (60, 70, 110), (110, 40, 50), (40, 90, 110), (130, 120, 110), (80, 60, 120), (150, 130, 60)]
    for _ in range(16000):
        x = rng.uniform(0, W); yv = rng.uniform(.2, .64) * H
        side = abs(x - W / 2) / (W / 2)
        if rng.random() > .25 + .75 * side:
            continue
        r = rng.uniform(1.4, 3.6) * (1 + (yv / H - .2) * 1.2)
        c = tones[rng.integers(len(tones))]; k = rng.uniform(.2, .6)
        cd.ellipse([x - r, yv - r, x + r, yv + r], fill=tuple(int(v * k) for v in c))
    cb = np.asarray(crowd.filter(ImageFilter.GaussianBlur(2.6)), dtype=np.float32)
    fade = np.clip((yy / H - .2) / .07, 0, 1) * np.clip((.645 - yy / H) / .06, 0, 1) * (.35 + .65 * np.abs(xx - W / 2) / (W / 2))
    img += cb * (fade[:, :, None] * .75)

    # tier rails with LED ribbons, sloping towards the far end of the hall
    led = _layer(); ld = ImageDraw.Draw(led)
    for (yl, yr, col, w_) in ((.36, .41, (150, 80, 255), 5), (.50, .56, (0, 200, 255), 4), (.62, .66, (150, 80, 255), 4)):
        ld.line([(0, yr * H), (W * .3, yl * H)], fill=col, width=w_ - 2)
        ld.line([(W, yr * H), (W * .7, yl * H)], fill=col, width=w_ - 2)
    img = _add(img, led, .9)
    img = _add(img, led.filter(ImageFilter.GaussianBlur(10)), 1.5)
    img = _add(img, led.filter(ImageFilter.GaussianBlur(36)), 1.1)

    # roof: floodlight banks, their shafts of light, and bloom
    lights = _layer(); lg = ImageDraw.Draw(lights)
    shafts = Image.new('RGB', (W, H), (0, 0, 0)); sd = ImageDraw.Draw(shafts)
    banks = [(70, 40, 1.0), (250, 18, .8), (560, 10, .6), (1040, 10, .6), (1350, 18, .8), (1530, 40, 1.0)]
    for bx, by, k in banks:
        for i in range(3):
            for j in range(5):
                x0 = bx - 50 + j * 21; y0 = by + i * 16
                lg.rounded_rectangle([x0, y0, x0 + 13, y0 + 9], 2, fill=tuple(int(v * k) for v in (235, 242, 255)))
        tx = bx + (800 - bx) * .25
        sd.polygon([(bx - 40, by + 30), (bx + 40, by + 30), (tx + 260, H * .95), (tx - 260, H * .95)], fill=(int(40 * k), int(55 * k), int(95 * k)))
    img = _add(img, shafts.filter(ImageFilter.GaussianBlur(50)), .5)
    img = _add(img, lights, 1.0)
    img = _add(img, lights.filter(ImageFilter.GaussianBlur(6)), 1.3)
    img = _add(img, lights.filter(ImageFilter.GaussianBlur(24)), 1.0)
    img = _add(img, lights.filter(ImageFilter.GaussianBlur(90)), 1.0)

    # floor: glossy court in perspective, net across the middle, reflections of the lights
    floor = _layer(); fd = ImageDraw.Draw(floor)
    fy = .70 * H
    fd.rectangle([0, fy, W, H], fill=(8, 34, 36))
    floor = floor.filter(ImageFilter.GaussianBlur(30))
    img = _add(img * np.where(yy[:, :, None] > fy, .55, 1.0), floor, .9)
    lines = _layer(); cl = ImageDraw.Draw(lines)
    vx, vy = 800, .48 * H
    def P(u, v):   # u: -1..1 across the court, v: 0 (far) .. 1 (near) along it
        yv = fy + (H * 1.25 - fy) * v ** 1.6
        return vx + (u * 980) * (yv - vy) / (H - vy), yv
    for u in (-1, -.86, 0, .86, 1):
        a, b = P(u, 0), P(u, 1); cl.line([a, b], fill=(170, 190, 200), width=3)
    for v in (0, .18, .42, .7):
        cl.line([P(-1, v), P(1, v)], fill=(170, 190, 200), width=3)
    img = _add(img, lines.filter(ImageFilter.GaussianBlur(1.2)), .3)
    net = _layer(); nd = ImageDraw.Draw(net)
    nd.line([P(-1.1, .1), P(1.1, .1)], fill=(0, 200, 255), width=3)
    img = _add(img, net, .6); img = _add(img, net.filter(ImageFilter.GaussianBlur(10)), 1.4)
    refl = _layer(); rd = ImageDraw.Draw(refl)
    for bx, by, k in banks:
        rx = bx + (800 - bx) * .3
        rd.ellipse([rx - 30, fy + 20, rx + 30, H], fill=(int(60 * k), int(75 * k), int(110 * k)))
    img = _add(img, refl.filter(ImageFilter.GaussianBlur(26)), .8)

    # vignette, a touch of grain, a soft overall focus
    d = ((xx - W / 2) / (W * .62)) ** 2 + ((yy - H * .45) / (H * .75)) ** 2
    img *= np.clip(1.1 - d * .7, .25, 1)[:, :, None]
    img = _add(img, lights, .9)   # lamps stay bright after the vignette
    img = _add(img, lights.filter(ImageFilter.GaussianBlur(10)), .7)
    img += rng.normal(0, 2.2, img.shape)
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.6))
    out.save(OUT, 'WEBP', quality=68, method=6)
    return OUT


def stadium_uri():
    if not os.path.exists(OUT):
        draw()
    with open(OUT, 'rb') as f:
        return 'data:image/webp;base64,' + base64.b64encode(f.read()).decode()


if __name__ == '__main__':
    print(draw(), os.path.getsize(OUT))
=======
"""A dark indoor-stadium backdrop for the champions pop-up, drawn with Pillow (no photo, no download).

Floodlight banks with bloom along the roof, light shafts, a soft out-of-focus crowd in the stands with
purple and cyan LED ribbons, and a glossy court floor in perspective. It is drawn once and kept in
build/stadium.webp; delete that file to draw it again. Seeded, so every build gives the same picture.
"""
import base64
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1600, 900
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'stadium.webp')


def _layer():
    return Image.new('RGB', (W, H), (0, 0, 0))


def _add(base, layer, k=1.0):
    return np.clip(base + np.asarray(layer, dtype=np.float32) * k, 0, 255)


def draw():
    rng = np.random.default_rng(11)
    y = np.linspace(0, 1, H)[:, None, None]
    top, mid, bot = np.array([5, 8, 20.]), np.array([12, 16, 38.]), np.array([3, 5, 11.])
    img = np.where(y < .45, top + (mid - top) * (y / .45), mid + (bot - mid) * ((y - .45) / .55)) * np.ones((1, W, 1))

    # haze: purple over the middle, blue at the sides
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    def blob(cx, cy, rx, ry, col, k):
        d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
        return np.exp(-d)[:, :, None] * np.array(col, np.float32)[None, None, :] * k
    img += blob(800, 240, 620, 280, (70, 40, 140), .32)
    img += blob(120, 420, 380, 360, (0, 70, 150), .3)
    img += blob(1480, 420, 380, 360, (0, 70, 150), .3)
    img += blob(800, 720, 700, 160, (0, 60, 60), .35)

    # crowd: out-of-focus heads and shirts in the stands, thicker towards the sides
    crowd = Image.new('RGB', (W, H), (0, 0, 0)); cd = ImageDraw.Draw(crowd)
    tones = [(120, 90, 70), (90, 70, 60), (60, 70, 110), (110, 40, 50), (40, 90, 110), (130, 120, 110), (80, 60, 120), (150, 130, 60)]
    for _ in range(16000):
        x = rng.uniform(0, W); yv = rng.uniform(.2, .64) * H
        side = abs(x - W / 2) / (W / 2)
        if rng.random() > .25 + .75 * side:
            continue
        r = rng.uniform(1.4, 3.6) * (1 + (yv / H - .2) * 1.2)
        c = tones[rng.integers(len(tones))]; k = rng.uniform(.2, .6)
        cd.ellipse([x - r, yv - r, x + r, yv + r], fill=tuple(int(v * k) for v in c))
    cb = np.asarray(crowd.filter(ImageFilter.GaussianBlur(2.6)), dtype=np.float32)
    fade = np.clip((yy / H - .2) / .07, 0, 1) * np.clip((.645 - yy / H) / .06, 0, 1) * (.35 + .65 * np.abs(xx - W / 2) / (W / 2))
    img += cb * (fade[:, :, None] * .75)

    # tier rails with LED ribbons, sloping towards the far end of the hall
    led = _layer(); ld = ImageDraw.Draw(led)
    for (yl, yr, col, w_) in ((.36, .41, (150, 80, 255), 5), (.50, .56, (0, 200, 255), 4), (.62, .66, (150, 80, 255), 4)):
        ld.line([(0, yr * H), (W * .3, yl * H)], fill=col, width=w_ - 2)
        ld.line([(W, yr * H), (W * .7, yl * H)], fill=col, width=w_ - 2)
    img = _add(img, led, .9)
    img = _add(img, led.filter(ImageFilter.GaussianBlur(10)), 1.5)
    img = _add(img, led.filter(ImageFilter.GaussianBlur(36)), 1.1)

    # roof: floodlight banks, their shafts of light, and bloom
    lights = _layer(); lg = ImageDraw.Draw(lights)
    shafts = Image.new('RGB', (W, H), (0, 0, 0)); sd = ImageDraw.Draw(shafts)
    banks = [(70, 40, 1.0), (250, 18, .8), (560, 10, .6), (1040, 10, .6), (1350, 18, .8), (1530, 40, 1.0)]
    for bx, by, k in banks:
        for i in range(3):
            for j in range(5):
                x0 = bx - 50 + j * 21; y0 = by + i * 16
                lg.rounded_rectangle([x0, y0, x0 + 13, y0 + 9], 2, fill=tuple(int(v * k) for v in (235, 242, 255)))
        tx = bx + (800 - bx) * .25
        sd.polygon([(bx - 40, by + 30), (bx + 40, by + 30), (tx + 260, H * .95), (tx - 260, H * .95)], fill=(int(40 * k), int(55 * k), int(95 * k)))
    img = _add(img, shafts.filter(ImageFilter.GaussianBlur(50)), .5)
    img = _add(img, lights, 1.0)
    img = _add(img, lights.filter(ImageFilter.GaussianBlur(6)), 1.3)
    img = _add(img, lights.filter(ImageFilter.GaussianBlur(24)), 1.0)
    img = _add(img, lights.filter(ImageFilter.GaussianBlur(90)), 1.0)

    # floor: glossy court in perspective, net across the middle, reflections of the lights
    floor = _layer(); fd = ImageDraw.Draw(floor)
    fy = .70 * H
    fd.rectangle([0, fy, W, H], fill=(8, 34, 36))
    floor = floor.filter(ImageFilter.GaussianBlur(30))
    img = _add(img * np.where(yy[:, :, None] > fy, .55, 1.0), floor, .9)
    lines = _layer(); cl = ImageDraw.Draw(lines)
    vx, vy = 800, .48 * H
    def P(u, v):   # u: -1..1 across the court, v: 0 (far) .. 1 (near) along it
        yv = fy + (H * 1.25 - fy) * v ** 1.6
        return vx + (u * 980) * (yv - vy) / (H - vy), yv
    for u in (-1, -.86, 0, .86, 1):
        a, b = P(u, 0), P(u, 1); cl.line([a, b], fill=(170, 190, 200), width=3)
    for v in (0, .18, .42, .7):
        cl.line([P(-1, v), P(1, v)], fill=(170, 190, 200), width=3)
    img = _add(img, lines.filter(ImageFilter.GaussianBlur(1.2)), .3)
    net = _layer(); nd = ImageDraw.Draw(net)
    nd.line([P(-1.1, .1), P(1.1, .1)], fill=(0, 200, 255), width=3)
    img = _add(img, net, .6); img = _add(img, net.filter(ImageFilter.GaussianBlur(10)), 1.4)
    refl = _layer(); rd = ImageDraw.Draw(refl)
    for bx, by, k in banks:
        rx = bx + (800 - bx) * .3
        rd.ellipse([rx - 30, fy + 20, rx + 30, H], fill=(int(60 * k), int(75 * k), int(110 * k)))
    img = _add(img, refl.filter(ImageFilter.GaussianBlur(26)), .8)

    # vignette, a touch of grain, a soft overall focus
    d = ((xx - W / 2) / (W * .62)) ** 2 + ((yy - H * .45) / (H * .75)) ** 2
    img *= np.clip(1.1 - d * .7, .25, 1)[:, :, None]
    img = _add(img, lights, .9)   # lamps stay bright after the vignette
    img = _add(img, lights.filter(ImageFilter.GaussianBlur(10)), .7)
    img += rng.normal(0, 2.2, img.shape)
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.6))
    out.save(OUT, 'WEBP', quality=68, method=6)
    return OUT


def stadium_uri():
    if not os.path.exists(OUT):
        draw()
    with open(OUT, 'rb') as f:
        return 'data:image/webp;base64,' + base64.b64encode(f.read()).decode()


if __name__ == '__main__':
    print(draw(), os.path.getsize(OUT))
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
