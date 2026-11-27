"""Pixel-art aquarium for a profile README, drawn from GitHub activity.

The koi grows with all-time contributions, swims faster after an active day,
and gets company at 500 and 2000 contributions.
"""
import argparse, datetime, json, math, os, pathlib, random, urllib.request
from PIL import Image, ImageDraw

W, H, SCALE, N, MS = 320, 180, 3, 96, 90
HERE = pathlib.Path(__file__).parent
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
TAU = math.tau


def hexc(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def dith(x, y, t, n):
    """Pick an index 0..n-1 for t in 0..1 with ordered dithering."""
    v = max(0, min(.999, t)) * (n - 1)
    i = int(v)
    return min(n - 1, i + (1 if (v - i) * 16 > BAYER[y % 4][x % 4] + .5 else 0))


THEMES = {
    "1-planted": dict(water=["#2b8f9e", "#1f7488", "#175a72", "#10425a", "#0b2d42"],
                      gravel=["#0b0c10", "#17191f", "#272a33", "#454a57"],
                      leaf=["#0f3d2a", "#1e6b3c", "#37a04e", "#86d368"], leaf2=["#4a1230", "#8e1f4e", "#d63f6c", "#ff8fa8"],
                      rock=["#1c2229", "#343d47", "#55616d", "#8793a0"],
                      blooms=["#ff6fb0", "#ffd23f", "#b57bff", "#ff8a3d", "#f4f4ff"],
                      koi=("#f4f1ea", "#f05a23", "#23242c"), night=False, extra="wood"),
    "2-japanese": dict(water=["#63b9c4", "#3f95ad", "#2b7292", "#1d5276", "#133657"],
                       gravel=["#0a0a0c", "#19181c", "#2c2a2f", "#4d494e"],
                       leaf=["#123f33", "#1f6e4f", "#3aa66b", "#9adf8a"], leaf2=["#5a2010", "#a8431a", "#e8772b", "#ffb85c"],
                       rock=["#23262b", "#41474c", "#697177", "#a2abad"],
                       blooms=["#ff8fc0", "#ffffff", "#ff5470", "#ffc43d", "#d9a2ff"],
                       koi=("#f7f4ee", "#d9262e", "#1d1d24"), night=False, extra="lantern"),
    "3-night": dict(water=["#15305c", "#10244a", "#0b1a38", "#071128", "#040a1a"],
                    gravel=["#050508", "#0e0f16", "#1b1d29", "#34384c"],
                    leaf=["#0a2b35", "#10585c", "#18a393", "#7dfbd0"], leaf2=["#23104a", "#4b2393", "#8a4fe0", "#d6a2ff"],
                    rock=["#0f1424", "#1f2942", "#344366", "#5d71a0"],
                    blooms=["#ff5fd2", "#5ff2ff", "#fff27a", "#c79bff", "#ff8a8a"],
                    koi=("#ffe9a8", "#f5a623", "#7a3d0a"), night=True, extra="wood"),
}


class Canvas:
    def __init__(s):
        s.im = Image.new("RGB", (W, H))
        s.px = s.im.load()

    def put(s, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            s.px[x, y] = c

    def sprite(s, cells, outline=None):
        if outline:
            for (x, y) in cells:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if (x + dx, y + dy) not in cells:
                        s.put(x + dx, y + dy, outline)
        for (x, y), c in cells.items():
            s.put(x, y, c)


def blob(cx, cy, rx, ry, pal, seed=0, flat_bottom=False):
    cells = {}
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            a = math.atan2(y - cy, x - cx)
            wob = 1 + .09 * math.sin(3 * a + seed) + .06 * math.sin(5 * a + seed * 2)
            u, v = (x - cx) / (rx * wob), (y - cy) / (ry * wob)
            if u * u + v * v <= 1 and not (flat_bottom and y > cy + ry * .55):
                light = .55 - .5 * v - .28 * u + .08 * math.sin(x * .9 + seed) * math.sin(y * 1.1)
                cells[(x, y)] = pal[dith(x, y, light, len(pal))]
    return cells


def line_cells(cells, pts, width, colour_at):
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
        for k in range(steps + 1):
            t = k / steps
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            f = (i + t) / (len(pts) - 1)
            w = width(f)
            for dx in range(-int(w), int(w) + 1):
                cells[(int(round(x)) + dx, int(round(y)))] = colour_at(f, dx, w)


def grass(c, th, x, base, height, n, phase, pal, dim=0):
    rnd = random.Random(x * 7 + n)
    for _ in range(n):
        h, lean = height * rnd.uniform(.55, 1), rnd.uniform(-14, 14)
        x0, off = x + rnd.randint(-9, 9), rnd.random() * TAU
        pts = [(x0 + lean * f * f + 3.4 * f * math.sin(phase + off - f * 2.2), base - h * f) for f in [j / 9 for j in range(10)]]
        cells = {}
        shade = rnd.choice([1, 2, 2])
        line_cells(cells, pts, lambda f: 1.6 * (1 - f) + .2,
                   lambda f, dx, w: pal[3] if f > .86 else pal[max(0, shade - 1)] if dx < 0 else pal[shade])
        if dim:
            cells = {k: mix(v, hexc(th["water"][3]), dim) for k, v in cells.items()}
        c.sprite(cells, mix(pal[0], hexc(th["water"][4]), .5))


def broadleaf(c, th, x, base, stems, phase, pal):
    rnd = random.Random(x)
    for _ in range(stems):
        h, lean, off = rnd.uniform(22, 62), rnd.uniform(-22, 22), rnd.random() * TAU
        tip = (x + lean + 2.5 * math.sin(phase + off), base - h)
        stem = {}
        line_cells(stem, [(x, base), (x + lean * .35, base - h * .6), tip], lambda f: 0, lambda *a: pal[1])
        c.sprite(stem)
        rx, ry = rnd.uniform(5, 9), rnd.uniform(3, 5)
        leaf = {}
        for (px, py), col in blob(tip[0], tip[1], rx, ry, pal, off).items():
            leaf[(px, py)] = pal[3] if abs((py - tip[1]) - (px - tip[0]) * .12) < .6 else col
        c.sprite(leaf, pal[0])


def flower(c, x, y, colour, size, phase):
    col = hexc(colour)
    pal = [mix(col, (20, 10, 40), .45), mix(col, (20, 10, 40), .18), col, mix(col, (255, 255, 255), .55)]
    y += int(round(math.sin(phase)))
    for ang, ln in ((-155, .8), (-25, .8), (-130, 1), (-50, 1), (-108, 1.12), (-72, 1.12), (-90, 1.2)):
        a = math.radians(ang)
        L = size * ln
        mx, my = x + math.cos(a) * L * .5, y + math.sin(a) * L * .5
        petal = {}
        for py in range(int(y - L) - 2, y + 3):
            for px in range(int(x - L) - 2, int(x + L) + 3):
                u = (px - mx) * math.cos(a) + (py - my) * math.sin(a)
                v = -(px - mx) * math.sin(a) + (py - my) * math.cos(a)
                if (u / (L * .55)) ** 2 + (v / (size * .24)) ** 2 <= 1:
                    petal[(px, py)] = pal[dith(px, py, .35 + .65 * (u / L + .5), 4)]
        c.sprite(petal, pal[0])
    c.sprite(blob(x, y - 1, size * .28, size * .18, [hexc("#b86a00"), hexc("#f2a900"), hexc("#ffd84a"), hexc("#fff3a6")]))


def background(c, th, f):
    ph = TAU * f / N
    water = [hexc(x) for x in th["water"]]
    for y in range(H):
        for x in range(W):
            c.px[x, y] = water[dith(x, y, y / (H - 30), len(water))]
    for i, (x0, wid) in enumerate([(52, 13), (128, 8), (214, 17), (282, 7)]):  # light shafts
        sway = 5 * math.sin(ph + i * 1.7)
        for y in range(18, 140):
            left = int(x0 + sway * (y / 140) - y * .22)
            strength = (1 - y / 140) * (7 if not th["night"] else 5)
            for x in range(left, left + wid + y // 14):
                if 0 <= x < W and BAYER[y % 4][x % 4] < strength:
                    c.put(x, y, mix(c.px[x, y], (200, 240, 255), .2))
    deep = water[3]
    for cx, cy, rx, ry in [(40, 142, 46, 30), (250, 146, 60, 34), (310, 138, 30, 24), (150, 152, 34, 16)]:
        c.sprite({k: mix(v, deep, .68) for k, v in blob(cx, cy, rx, ry, [hexc(x) for x in th["rock"]], cx).items()})
    for x, h in [(20, 70), (98, 52), (190, 64), (232, 45), (300, 86)]:
        grass(c, th, x, 148, h, 7, ph, [hexc(v) for v in th["leaf"]], dim=.58)


def gravel(c, th):
    g = [hexc(x) for x in th["gravel"]]

    def top(x):
        return 146 + 4 * math.sin(x * .025 + 1) + 2 * math.sin(x * .081)

    for x in range(W):
        for y in range(int(top(x)), H):
            c.px[x, y] = g[1] if BAYER[y % 4][x % 4] < 7 else g[0]
    rnd = random.Random(11)
    for row in range(150, H + 3, 3):
        r = 1.2 + (row - 146) / 34 * 1.9
        x = rnd.uniform(-3, 3)
        while x < W + 3:
            yy = row + rnd.uniform(-1.5, 1.5)
            if yy > top(max(0, min(W - 1, int(x)))) + 1:
                pal = g
                if rnd.random() < .05:
                    bloom = hexc(rnd.choice(th["blooms"]))
                    pal = [g[0]] + [mix(bloom, g[1], t) for t in (.75, .6, .45)]
                c.sprite(blob(x, yy, r * rnd.uniform(.8, 1.3), r * .75, pal, x), g[0])
            x += r * 1.75


def decor(c, th):
    rock = [hexc(x) for x in th["rock"]]
    if th["extra"] == "wood":
        wood = [hexc(x) for x in ("#1e120c", "#3a2314", "#5c3a1f", "#8a5c30")]
        if th["night"]:
            wood = [mix(w, (20, 30, 80), .45) for w in wood]
        cells = {}
        for pts, wd in [([(188, 160), (206, 142), (222, 128), (236, 108), (252, 98)], 5), ([(214, 136), (204, 118), (190, 108)], 3),
                        ([(234, 112), (232, 92), (240, 80)], 2.4), ([(206, 142), (240, 146), (272, 156)], 4)]:
            line_cells(cells, pts, lambda t, wd=wd: wd * (1 - .75 * t) + .4,
                       lambda t, dx, w: wood[3] if dx <= -w + 1 else wood[2] if dx < 1 else wood[1])
        c.sprite(cells, wood[0])
    else:
        stone = [mix(r, (190, 190, 175), .22) for r in rock]

        def slab(x0, y0, x1, y1):
            cells = {}
            for x in range(x0, x1 + 1):
                for y in range(y0, y1 + 1):
                    light = .85 - (x - x0) / (x1 - x0 + 1) * .55 - (.25 if y == y1 else 0) + (.1 if y == y0 else 0)
                    cells[(x, y)] = stone[dith(x, y, light, 4)]
            c.sprite(cells, stone[0])

        slab(228, 150, 262, 156)
        slab(240, 126, 250, 149)
        slab(232, 120, 258, 125)
        slab(235, 102, 255, 119)
        for i in range(8):
            slab(226 + i * 2, 100 - i * 2, 264 - i * 2, 101 - i * 2)
        slab(243, 80, 247, 85)
        for y in range(106, 116):
            for x in range(241, 250):
                c.put(x, y, hexc("#ffcf5a") if x != 245 else stone[1])
    for cx, cy, rx, ry, s in [(58, 154, 26, 17, 1), (84, 160, 15, 10, 4), (36, 162, 14, 9, 7), (280, 158, 22, 14, 2), (160, 168, 13, 8, 5)]:
        c.sprite(blob(cx, cy, rx, ry, rock, s, True), mix(rock[0], (0, 0, 0), .5))


def surface(c, th, f):
    ph = TAU * f / N
    light = mix(hexc(th["water"][0]), (255, 255, 255), .6 if not th["night"] else .3)
    sky = mix(hexc(th["water"][0]), (255, 255, 255), .25 if not th["night"] else .05)
    for x in range(W):
        y = int(round(17 + 1.4 * math.sin(x * .11 + ph * 2) + .8 * math.sin(x * .047 - ph)))
        for yy in range(0, y):
            c.put(x, yy, sky if BAYER[yy % 4][x % 4] > 2 else light)
        c.put(x, y, light)
        if (x + f // 3) % 7 < 4:
            c.put(x, y + 2, mix(light, hexc(th["water"][0]), .6))
    leaf = [hexc(v) for v in th["leaf"]]
    for i, (x, rx) in enumerate([(30, 18), (63, 12), (262, 19), (298, 13)]):
        bob = int(round(math.sin(ph + i * 1.9)))
        root = {}
        line_cells(root, [(x, 20 + bob), (x + 3 * math.sin(ph + i), 38), (x - 4 + 5 * math.sin(ph + i + 1), 58 + i * 5)],
                   lambda t: 0, lambda *a: leaf[1])
        c.sprite(root)
        pad = {k: v for k, v in blob(x, 17 + bob, rx, 4, leaf, i).items() if not (k[0] > x + rx * .45 and k[1] < 17 + bob)}
        c.sprite(pad, leaf[0])
    for i, (x, s) in enumerate([(30, 10), (262, 11), (298, 7)]):
        flower(c, x - 4, 16 + int(round(math.sin(ph + i * 1.9))), th["blooms"][(0, 2, 3)[i]], s, ph + i)


def koi(c, th, f, theta, length, base_y):
    """Side view with a little depth: theta walks an oval, front half toward the viewer."""
    ph = TAU * f / N
    facing = 1 if math.cos(theta) >= 0 else -1
    squash = max(.34, abs(math.cos(theta)) ** .6)
    depth = math.cos(theta)
    L = length * (1 + .2 * depth)
    cx = 158 + 112 * math.sin(theta)
    cy = base_y + 14 * depth + 5 * math.sin(theta * 2)
    white, patch, dark = [hexc(x) for x in th["koi"]]
    haze = max(0, -depth) * .42
    far = hexc(th["water"][3])

    def tone(col, lvl):
        col = (mix(col, (14, 12, 46), .52), mix(col, (30, 24, 70), .24), col, mix(col, (255, 255, 255), .5))[lvl]
        return mix(col, far, haze)

    rnd = random.Random(5)
    spots = [(rnd.uniform(.06, .9), rnd.uniform(-1, .45), rnd.uniform(.07, .17), rnd.uniform(.35, .8), patch) for _ in range(6)]
    spots += [(rnd.uniform(.3, .8), rnd.uniform(-1, -.55), rnd.uniform(.022, .04), rnd.uniform(.13, .22), dark) for _ in range(5)]
    Hh = L * .19

    def bend(u):
        return L * .075 * (max(0, u) ** 1.7) * math.sin(ph * 6 - u * 4.2)

    keys = [(0, .14), (.03, .40), (.08, .62), (.17, .86), (.30, 1.0), (.45, .97), (.60, .78), (.74, .52), (.86, .31), (.94, .24), (1, .25)]

    def prof(u):
        for (u0, r0), (u1, r1) in zip(keys, keys[1:]):
            if u0 <= u <= u1:
                return Hh * (r0 + (r1 - r0) * (u - u0) / (u1 - u0))
        return 0

    def world(u, v):
        return (cx + facing * squash * (L * (.46 - u)), cy + bend(u) + v)

    def fin(points, col, lvl=2):
        poly = [world(u, v) for u, v in points]
        m = Image.new("1", (W, H), 0)
        ImageDraw.Draw(m).polygon(poly, fill=1)
        box = m.getbbox()
        if not box:
            return
        mp = m.load()
        cells = {}
        for y in range(box[1], box[3]):
            for x in range(box[0], box[2]):
                if mp[x, y]:
                    ray = (x * facing + y * 2) % 4 == 0
                    cells[(x, y)] = tone(col, 3 if ray else lvl if (x + y) % 2 else max(1, lvl - 1))
        c.sprite(cells, tone(col, 0))

    wag = math.sin(ph * 6 - 5.2) * Hh * .35
    tail = [(.94, -.22, 0), (1.01, -.55, .3), (1.09, -.98, .7), (1.18, -1.2, 1), (1.27, -1.18, 1.1), (1.22, -.86, 1), (1.16, -.45, .9),
            (1.13, 0, .8), (1.16, .45, .9), (1.21, .82, 1), (1.25, 1.1, 1.1), (1.16, 1.12, 1), (1.07, .88, .7), (1.0, .52, .3), (.94, .22, 0)]
    fin([(u, v * Hh + wag * w) for u, v, w in tail], white)
    fin([(.28, Hh * .5), (.36, Hh * 1.22), (.44, Hh * 1.38), (.45, Hh * .9)], white, 1)
    fin([(.27, -prof(.27) + 1), (.33, -prof(.33) - Hh * .45), (.40, -prof(.40) - Hh * .58), (.52, -prof(.52) - Hh * .46),
         (.64, -prof(.64) - Hh * .34), (.73, -prof(.73) - Hh * .10), (.72, -prof(.72) + 2), (.5, -prof(.5) + 2)], patch)
    fin([(.66, prof(.66) - 1), (.72, prof(.72) + Hh * .42), (.80, prof(.80) + Hh * .48), (.81, prof(.81) - 1)], white, 1)

    body = {}
    steps = int(L * squash * 2) + 4
    for i in range(steps + 1):
        u = i / steps
        r = prof(u)
        xw, yw = world(u, 0)
        x = int(round(xw))
        for y in range(int(round(yw - r)), int(round(yw + r)) + 1):
            v = (y - yw) / max(r, .1)
            col = white
            for su, sv, ru, rv, sc in spots:
                if ((u - su) / ru) ** 2 + ((v - sv) / rv) ** 2 <= 1 + .35 * math.sin(u * 40 + v * 7):
                    col = sc
            light = .66 - .30 * v - .42 * max(0, abs(v + .25) - .45) + (.30 if -.62 < v < -.38 and .1 < u < .8 else 0)
            lvl = dith(x, y, light, 4)
            gx, gy = int(u * L), int(round(y - yw))
            if .26 < u < .88 and abs(v) < .72 and gy % 3 == 0 and (gx + (gy // 3) * 2) % 4 == 0:
                lvl = max(0, lvl - 1)  # scales
            if abs(u - .23 - .035 * (1 - v * v)) < .012 and abs(v) < .75:
                lvl = max(0, lvl - 1)  # gill
            body[(x, y)] = tone(col, lvl)
    c.sprite(body, mix(hexc("#0c0a1e"), far, haze))

    flap = math.sin(ph * 4) * Hh * .22
    fin([(.23, Hh * .30), (.29, Hh * .92 + flap), (.37, Hh * 1.18 + flap), (.42, Hh * 1.02 + flap), (.37, Hh * .62), (.30, Hh * .28)], white)
    ex, ey = [int(round(v)) for v in world(.1, -Hh * .2)]
    for dx in range(-1, 2):
        for dy in range(-1, 2):
            c.put(ex + dx, ey + dy, mix(hexc("#ffd36b"), far, haze))
    for dx, dy in ((0, 0), (facing, 0), (0, 1), (facing, 1)):
        c.put(ex + dx, ey + dy, hexc("#0a0a14"))
    c.put(ex, ey, (255, 255, 255))
    for k in range(5):
        bx, by = world(-.005 - k * .008, Hh * .2 + k * 1.1 + math.sin(ph * 3 + k * .6) * .6)
        c.put(int(round(bx)), int(round(by)), tone(white, 1))
    mx, my = world(.012, Hh * .12)
    c.put(int(round(mx)), int(round(my)), tone(dark, 0))


def bubbles(c, th, f):
    rnd = random.Random(3)
    for i in range(20):
        x0 = rnd.choice([84, 172, 288]) + rnd.randint(-3, 3)
        start, r = rnd.random(), rnd.choice([1, 1, 1, 2])
        t = (f / N * 2 + start) % 1
        y, x = int(150 - t * 128), int(x0 + 3 * math.sin(t * 14 + i))
        light = mix(c.px[max(0, min(W - 1, x)), max(0, min(H - 1, y))], (255, 255, 255), .55)
        for dx, dy in ([(0, -r), (r, 0), (0, r), (-r, 0)] if r > 1 else [(0, 0), (1, 0)]):
            c.put(x + dx, y + dy, light)
        if r > 1:
            c.put(x - 1, y - 1, (255, 255, 255))
    if th["night"]:
        for i in range(34):
            x, y = rnd.randrange(8, W - 8), rnd.randrange(22, 140)
            b = math.sin(TAU * f / N * rnd.choice([1, 2, 3]) + rnd.random() * TAU)
            if b > .2:
                x += int(round(3 * math.sin(TAU * f / N + i)))
                col = hexc(th["blooms"][i % 3])
                c.put(x, y, col)
                if b > .8:
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        c.put(x + dx, y + dy, mix(col, c.px[x, y + 3], .55))


def frame(th, f, length=74, fish=1):
    c = Canvas()
    ph = TAU * f / N
    theta = ph - .35
    leaf = [hexc(v) for v in th["leaf"]]
    leaf2 = [hexc(v) for v in th["leaf2"]]
    # (angle on the loop, length, height); friends appear at milestones
    swimmers = [(theta, length, 82), (theta + 2.5, length * .55, 62), (theta + 4.4, length * .45, 104)][:fish]

    def swim(back):
        for angle, size, level in sorted(swimmers, key=lambda s: math.cos(s[0])):
            if (math.cos(angle) < 0) == back:
                koi(c, th, f, angle, size, level)

    background(c, th, f)
    swim(True)  # behind the plants and decor
    grass(c, th, 12, 158, 96, 11, ph, leaf)
    broadleaf(c, th, 112, 156, 8, ph, leaf2)
    grass(c, th, 200, 156, 54, 7, ph + 1, leaf)
    grass(c, th, 304, 160, 104, 12, ph + 2, leaf)
    gravel(c, th)
    decor(c, th)
    broadleaf(c, th, 46, 166, 5, ph + 2, leaf)
    broadleaf(c, th, 268, 168, 6, ph + 4, leaf2)
    for i, (x, y, s) in enumerate([(100, 158, 9), (118, 166, 7), (214, 164, 8), (66, 142, 7), (292, 146, 7)]):
        flower(c, x, y, th["blooms"][i % 5], s, ph + i * 1.3)
    swim(False)
    grass(c, th, 136, 184, 34, 6, ph + 3, leaf)
    grass(c, th, 244, 184, 30, 5, ph + 5, leaf)
    bubbles(c, th, f)
    surface(c, th, f)
    return c.im


def growth(total, yesterday):
    """Turn activity into what gets drawn."""
    length = round(min(92, 44 + 12 * math.log10(1 + total)))
    return dict(length=length, fish=1 + (total >= 500) + (total >= 2000), ms=80 if yesterday > 0 else 130)


def activity(login, token):
    """All-time contributions and yesterday's count (UTC), as the profile graph shows them."""
    def ask(query, variables):
        request = urllib.request.Request(
            "https://api.github.com/graphql", json.dumps({"query": query, "variables": variables}).encode(),
            {"Authorization": "bearer " + token, "User-Agent": "profile-aquarium"})
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.load(response)
        if body.get("errors"):
            raise SystemExit("GitHub API error: " + body["errors"][0]["message"])
        return body["data"]["user"]

    years = ask("query($l:String!){user(login:$l){contributionsCollection{contributionYears}}}", {"l": login})
    query = ("query($l:String!,$a:DateTime!,$b:DateTime!){user(login:$l){contributionsCollection(from:$a,to:$b)"
             "{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}")
    yesterday = (datetime.datetime.now(datetime.timezone.utc).date() - datetime.timedelta(days=1)).isoformat()
    total, last = 0, 0
    for year in years["contributionsCollection"]["contributionYears"]:
        data = ask(query, {"l": login, "a": f"{year}-01-01T00:00:00Z", "b": f"{year}-12-31T23:59:59Z"})
        calendar = data["contributionsCollection"]["contributionCalendar"]
        total += calendar["totalContributions"]
        for week in calendar["weeks"]:
            for day in week["contributionDays"]:
                if day["date"] == yesterday:
                    last = day["contributionCount"]
    return total, last


def render(theme, out, length, fish, ms):
    th = THEMES[theme]
    frames = [frame(th, f, length, fish) for f in range(N)]
    sheet = Image.new("RGB", (W, H * N))
    for i, im in enumerate(frames):
        sheet.paste(im, (0, i * H))
    pal = sheet.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    images = [im.quantize(palette=pal, dither=Image.Dither.NONE).resize((W * SCALE, H * SCALE), Image.NEAREST) for im in frames]
    out.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(out, save_all=True, append_images=images[1:], duration=ms, loop=0, disposal=1)
    return frames


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--theme", default="2-japanese", choices=sorted(THEMES))
    args.add_argument("--out", type=pathlib.Path, default=pathlib.Path("aquarium.gif"))
    args.add_argument("--login", help="read activity for this account (needs GH_TOKEN)")
    args.add_argument("--total", type=int, default=250)
    args.add_argument("--yesterday", type=int, default=1)
    options = args.parse_args()
    total, yesterday = options.total, options.yesterday
    if options.login:
        total, yesterday = activity(options.login, os.environ["GH_TOKEN"])
    state = growth(total, yesterday)
    print(f"contributions={total} yesterday={yesterday} -> {state}")
    render(options.theme, options.out, **state)
