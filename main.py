#!/usr/bin/env python3
"""It Wasn't Me (The Paw Is Still On The Keys).

One-frame picture: a big orange tabby caught sitting on a keyboard.
One paw is raised in denial, palm to the viewer, while the other paw
is still planted on the keys and the glowing monitor behind it shows
the gibberish it just typed -- including one incriminating MEOW.

Pure standard library. The scene is rasterised by hand on a
supersampled canvas (gradients, ellipses, polygons, capsules), box
downsampled to 1024x1024 for anti-aliasing, and encoded as PNG with
zlib + struct. Fully deterministic: no randomness, no wall clock,
no network. Two runs produce byte-identical files.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor while drawing
W = SIZE * SS
H = SIZE * SS

# ---------------------------------------------------------------- palette
INK = (43, 24, 32)          # warm dark outline
NAVY_TOP = (16, 24, 58)
NAVY_BOT = (24, 74, 92)
GLOW_WARM = (255, 190, 92)
DESK = (122, 72, 44)
DESK_DARK = (92, 50, 30)
CAT = (247, 145, 42)        # saturated orange tabby
CAT_LIGHT = (255, 178, 84)
CAT_DARK = (214, 104, 24)   # stripes / shading
CREAM = (255, 240, 214)
PINK = (255, 122, 148)
PINK_DARK = (232, 84, 116)
EYE_GREEN = (38, 184, 96)
SCREEN = (168, 236, 255)
SCREEN_DEEP = (52, 150, 214)
BEZEL = (30, 32, 48)
KEYBOARD = (38, 42, 66)
KEY = (238, 240, 248)
KEY_ALT = (196, 206, 232)
KEY_RED = (238, 64, 72)
KEY_TEAL = (36, 196, 188)
KEY_YELLOW = (255, 198, 48)
WHITE = (255, 255, 255)
BLACK = (18, 14, 20)


def blend(dst, src, alpha):
    return tuple(int(d + (s - d) * alpha) for d, s in zip(dst, src))


class Canvas:
    """Tiny RGB raster canvas with the shapes this scene needs."""

    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(color)

    def blend_at(self, x, y, color, alpha):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            for k in range(3):
                self.px[i + k] = int(self.px[i + k] + (color[k] - self.px[i + k]) * alpha)

    # -- filled shapes -------------------------------------------------
    def rect(self, x0, y0, x1, y1, color):
        x0, x1 = max(0, int(x0)), min(self.w, int(x1))
        y0, y1 = max(0, int(y0)), min(self.h, int(y1))
        row = bytes(color) * max(0, x1 - x0)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def rounded_rect(self, x0, y0, x1, y1, radius, color):
        r = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
        for y in range(max(0, int(y0)), min(self.h, int(y1))):
            cy = min(max(y, y0 + r), y1 - r)
            dy = y - cy
            inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0
            self.rect(x0 + inset, y, x1 - inset, y + 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for y in range(max(0, int(cy - ry)), min(self.h, int(cy + ry) + 1)):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            half = rx * math.sqrt(1 - t * t)
            self.rect(cx - half, y, cx + half, y + 1, color)

    def ellipse_alpha(self, cx, cy, rx, ry, color, alpha):
        for y in range(max(0, int(cy - ry)), min(self.h, int(cy + ry) + 1)):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            half = rx * math.sqrt(1 - t * t)
            for x in range(max(0, int(cx - half)), min(self.w, int(cx + half))):
                self.blend_at(x, y, color, alpha)

    def polygon(self, points, color):
        ys = [p[1] for p in points]
        for y in range(max(0, int(min(ys))), min(self.h, int(max(ys)) + 1)):
            nodes = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.rect(nodes[i], y, nodes[i + 1], y + 1, color)

    def capsule(self, x0, y0, x1, y1, radius, color):
        """Thick line segment: stamp filled circles along its length."""
        length = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(length / max(2.0, radius * 0.55)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                         radius, radius, color)

    def polyline(self, points, radius, color):
        for a, b in zip(points, points[1:]):
            self.capsule(a[0], a[1], b[0], b[1], radius, color)

    def outlined_ellipse(self, cx, cy, rx, ry, color, outline=INK, width=7):
        self.ellipse(cx, cy, rx + width, ry + width, outline)
        self.ellipse(cx, cy, rx, ry, color)

    def outlined_polygon(self, points, color, outline=INK, width=7):
        self.polygon(points, color)
        ring = points + [points[0]]
        self.polyline(ring, width, outline)

    def downsample(self):
        """Box-filter SS x SS blocks down to the final SIZE x SIZE."""
        out = bytearray(SIZE * SIZE * 3)
        area = SS * SS
        for y in range(SIZE):
            for x in range(SIZE):
                r = g = b = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * self.w + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        r += self.px[i]
                        g += self.px[i + 1]
                        b += self.px[i + 2]
                o = (y * SIZE + x) * 3
                out[o] = r // area
                out[o + 1] = g // area
                out[o + 2] = b // area
        return out


def s(value):
    """Scale a design coordinate (1024 space) to canvas space."""
    return value * SS


# ------------------------------------------------------------ bitmap font
# Minimal 5x7 glyphs for the gibberish on the monitor.
GLYPHS = {
    "a": ["     ", "     ", " ####", "    #", " ####", "#   #", " ####"],
    "s": ["     ", "     ", " ####", "#    ", " ### ", "    #", "#### "],
    "d": ["    #", "    #", " ####", "#   #", "#   #", "#   #", " ####"],
    "f": ["  ## ", " #   ", "#####", " #   ", " #   ", " #   ", " #   "],
    "g": ["     ", "     ", " ####", "#   #", " ####", "    #", " ### "],
    "h": ["#    ", "#    ", "#### ", "#   #", "#   #", "#   #", "#   #"],
    "j": ["    #", "     ", "   ##", "    #", "    #", "#   #", " ### "],
    "k": ["#    ", "#    ", "#  # ", "# #  ", "##   ", "# #  ", "#  # "],
    "l": ["##   ", " #   ", " #   ", " #   ", " #   ", " #   ", "###  "],
    "q": ["     ", "     ", " ####", "#   #", "#   #", " ####", "    #"],
    "w": ["     ", "     ", "#   #", "#   #", "# # #", "# # #", " # # "],
    "e": ["     ", "     ", " ### ", "#   #", "#####", "#    ", " ### "],
    "r": ["     ", "     ", "# ## ", "##  #", "#    ", "#    ", "#    "],
    "t": [" #   ", " #   ", "#####", " #   ", " #   ", " #  #", "  #  "],
    "y": ["     ", "     ", "#   #", "#   #", " ####", "    #", " ### "],
    "u": ["     ", "     ", "#   #", "#   #", "#   #", "#  ##", " ## #"],
    "i": ["  #  ", "     ", " ##  ", "  #  ", "  #  ", "  #  ", " ### "],
    "o": ["     ", "     ", " ### ", "#   #", "#   #", "#   #", " ### "],
    "p": ["     ", "     ", "#### ", "#   #", "#### ", "#    ", "#    "],
    "z": ["     ", "     ", "#####", "   # ", "  #  ", " #   ", "#####"],
    "x": ["     ", "     ", "#   #", " # # ", "  #  ", " # # ", "#   #"],
    "c": ["     ", "     ", " ####", "#    ", "#    ", "#    ", " ####"],
    "v": ["     ", "     ", "#   #", "#   #", "#   #", " # # ", "  #  "],
    "b": ["#    ", "#    ", "#### ", "#   #", "#   #", "#   #", "#### "],
    "n": ["     ", "     ", "#### ", "#   #", "#   #", "#   #", "#   #"],
    "m": ["     ", "     ", "## # ", "# # #", "# # #", "#   #", "#   #"],
    ";": ["     ", "  #  ", "     ", "     ", "  #  ", "  #  ", " #   "],
    ",": ["     ", "     ", "     ", "     ", "  #  ", "  #  ", " #   "],
    "!": ["  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "     ", "  #  "],
    "M": ["#   #", "## ##", "# # #", "#   #", "#   #", "#   #", "#   #"],
    "E": ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"],
    "O": [" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
    "W": ["#   #", "#   #", "#   #", "# # #", "# # #", "## ##", "#   #"],
    " ": ["     "] * 7,
}


def draw_text(canvas, text, x, y, scale, color):
    """Draw bitmap text; (x, y) and scale are in design coordinates."""
    cursor = x
    for ch in text:
        glyph = GLYPHS.get(ch, GLYPHS[" "])
        for row, line in enumerate(glyph):
            for col, cell in enumerate(line):
                if cell == "#":
                    canvas.rect(s(cursor + col * scale), s(y + row * scale),
                                s(cursor + (col + 1) * scale),
                                s(y + (row + 1) * scale), color)
        cursor += 6 * scale
    return cursor


# ------------------------------------------------------------------ scene
def draw_background(canvas):
    """Night-room gradient, warm spotlight halo, wooden desk."""
    for y in range(H):
        t = y / H
        color = blend(NAVY_TOP, NAVY_BOT, t)
        canvas.rect(0, y, W, y + 1, color)
    # warm halo behind the cat so the orange pops off the navy
    for i in range(28, 0, -1):
        t = i / 28
        ring = blend(blend(NAVY_TOP, NAVY_BOT, 0.42), GLOW_WARM,
                     0.34 * (1 - t) + 0.05)
        canvas.ellipse(s(420), s(430), s(190 + i * 13),
                       s(165 + i * 12), ring)
    # a few sleepy stars / dust motes in the dark corners
    for x, y, r in [(70, 90, 5), (150, 190, 4), (905, 70, 5), (960, 210, 4),
                    (60, 330, 4), (975, 420, 4), (250, 70, 4)]:
        canvas.ellipse(s(x), s(y), s(r), s(r), (255, 236, 180))
    # desk surface the keyboard sits on
    canvas.rect(0, s(918), W, H, DESK)
    canvas.rect(0, s(918), W, s(934), DESK_DARK)
    for x in range(0, 1024, 128):
        canvas.capsule(s(x), s(985), s(x + 70), s(985), s(3), DESK_DARK)


def draw_monitor(canvas):
    """Glowing monitor, upper right, full of fresh gibberish."""
    # stand + bezel
    canvas.polygon([(s(760), s(500)), (s(850), s(500)),
                    (s(880), s(620)), (s(730), s(620))], BEZEL)
    canvas.rounded_rect(s(558), s(34), s(992), s(512), s(34), INK)
    canvas.rounded_rect(s(566), s(42), s(984), s(504), s(28), BEZEL)
    # screen with a vertical cyan gradient
    for i in range(44):
        t = i / 44
        canvas.rect(s(590), s(66 + i * 10), s(960), s(76 + i * 10),
                    blend(SCREEN, SCREEN_DEEP, t * 0.75))
    # window title bar + traffic-light dots
    canvas.rect(s(590), s(66), s(960), s(108), (240, 250, 255))
    for i, color in enumerate([KEY_RED, KEY_YELLOW, EYE_GREEN]):
        canvas.ellipse(s(684 + i * 38), s(87), s(11), s(11), color)
    canvas.rounded_rect(s(806), s(78), s(940), s(96), s(9),
                        (190, 216, 235))
    # the crime scene: lines of paw-typed gibberish, big and legible
    lines = [
        ("asdfghjkl;;", (18, 52, 96)),
        ("qqwwertyui", (18, 52, 96)),
        ("zxcvbnm,,!", (18, 52, 96)),
        ("asdfMEOW;;", (196, 24, 52)),   # the incriminating line
        ("lkjhgfdsa", (18, 52, 96)),
    ]
    for i, (text, color) in enumerate(lines):
        draw_text(canvas, text, 690, 132 + i * 68, 3.9, color)
    # blinking-block cursor after the last line (frozen mid-blink)
    canvas.rect(s(690 + 9 * 23.4), s(132 + 4 * 68), s(690 + 9 * 23.4 + 20),
                s(132 + 4 * 68 + 30), (18, 52, 96))
    # screen glow spilling onto the room
    # a tiny paw print smudged on the screen corner: evidence
    px, py = 918, 452
    canvas.ellipse(s(px), s(py), s(17), s(14), (225, 246, 255))
    for dx, dy in [(-22, -16), (-8, -24), (8, -24), (22, -16)]:
        canvas.ellipse(s(px + dx), s(py + dy), s(7), s(9), (225, 246, 255))


def draw_keyboard(canvas):
    """Perspective keyboard filling the foreground, keys in rows."""
    # body: trapezoid widening toward the viewer
    body = [(s(88), s(742)), (s(936), s(742)), (s(1010), s(1006)),
            (s(14), s(1006))]
    canvas.outlined_polygon(body, KEYBOARD, width=s(6))
    canvas.polygon([(s(88), s(742)), (s(936), s(742)), (s(946), s(772)),
                    (s(78), s(772))], (58, 64, 94))
    rows = [  # (top y, key height, left x, right x, key count)
        (782, 40, 108, 916, 13),
        (832, 46, 92, 932, 13),
        (888, 52, 74, 950, 12),
        (950, 50, 56, 968, 11),
    ]
    accents = {(0, 12): KEY_RED, (1, 0): KEY_TEAL, (2, 11): KEY_YELLOW,
               (3, 0): KEY_TEAL, (0, 0): KEY_YELLOW}
    for r, (top, height, left, right, count) in enumerate(rows):
        gap = 8
        key_w = (right - left - gap * (count - 1)) / count
        for c in range(count):
            x = left + c * (key_w + gap)
            if r == 3 and c == 5:
                continue  # spacebar drawn below, spanning the middle
            color = accents.get((r, c), KEY if (r + c) % 3 else KEY_ALT)
            canvas.rounded_rect(s(x), s(top + 5), s(x + key_w),
                                s(top + height), s(9), (20, 22, 38))
            canvas.rounded_rect(s(x), s(top), s(x + key_w),
                                s(top + height - 5), s(9), color)
            # key legend dot, keeps keys reading as keys at thumbnail size
            canvas.ellipse(s(x + key_w / 2), s(top + height / 2 - 3),
                           s(5), s(5), (120, 130, 160))
    # long spacebar
    canvas.rounded_rect(s(330), s(955), s(700), s(995), s(12), (20, 22, 38))
    canvas.rounded_rect(s(330), s(950), s(700), s(990), s(12), KEY)
    # the three keys under the planted paw: pressed flat and glowing red
    for x, top, wdt, hgt in [(548, 838, 58, 40), (764, 838, 58, 40),
                              (586, 894, 62, 46), (724, 894, 62, 46)]:
        canvas.rounded_rect(s(x), s(top), s(x + wdt), s(top + hgt),
                            s(9), KEY_RED)
        canvas.ellipse(s(x + wdt / 2), s(top + hgt / 2), s(7), s(7), WHITE)


def draw_tail(canvas):
    """Striped tail curling up the right side, tip flicking."""
    path = [(s(620), s(790)), (s(790), s(780)), (s(905), s(712)),
            (s(938), s(612))]
    canvas.polyline(path, s(46), INK)
    canvas.polyline(path, s(38), CAT)
    for x, y in [(842, 748), (918, 668), (936, 640)]:
        canvas.capsule(s(x - 26), s(y - 14), s(x + 26), s(y + 14),
                       s(13), CAT_DARK)
    canvas.ellipse(s(938), s(612), s(40), s(40), CAT_LIGHT)


def draw_cat_body(canvas):
    """Sitting body: haunches spread on the keyboard, cream belly."""
    # haunches planted either side, sitting ON the keys
    canvas.outlined_ellipse(s(205), s(800), s(150), s(105), CAT, width=s(7))
    canvas.outlined_ellipse(s(615), s(800), s(150), s(105), CAT, width=s(7))
    # torso
    canvas.outlined_ellipse(s(408), s(645), s(248), s(258), CAT, width=s(7))
    canvas.ellipse(s(408), s(705), s(145), s(175), CREAM)
    # side stripes
    for x, y, dx in [(192, 585, 52), (182, 655, 58), (624, 585, -52),
                     (634, 655, -58)]:
        canvas.capsule(s(x), s(y), s(x + dx), s(y + 16), s(13), CAT_DARK)
    # hind feet poking out at the front of the keyboard
    for cx in (192, 648):
        canvas.outlined_ellipse(s(cx), s(905), s(78), s(44), CAT_LIGHT,
                                width=s(6))
        for dx in (-34, 0, 34):
            canvas.capsule(s(cx + dx), s(878), s(cx + dx), s(902),
                           s(5), CAT_DARK)


def draw_raised_paw(canvas):
    """Left paw raised, palm to viewer: the universal 'wasn't me'."""
    # arm reaching up from the shoulder
    canvas.capsule(s(272), s(630), s(152), s(512), s(58), INK)
    canvas.capsule(s(272), s(630), s(152), s(512), s(50), CAT)
    canvas.capsule(s(226), s(578), s(188), s(552), s(13), CAT_DARK)
    # palm facing the camera
    canvas.outlined_ellipse(s(135), s(455), s(82), s(92), CAT_LIGHT,
                            width=s(7))
    # toe beans on top of the palm
    for dx, dy in [(-52, -62), (-18, -78), (18, -78), (52, -62)]:
        canvas.outlined_ellipse(s(135 + dx), s(455 + dy), s(21), s(26),
                                CAT_LIGHT, width=s(5))
    # pink pads: big centre pad + four toe pads, unmistakably a paw
    canvas.ellipse(s(135), s(479), s(40), s(34), PINK)
    for dx, dy in [(-52, -58), (-18, -72), (18, -72), (52, -58)]:
        canvas.ellipse(s(135 + dx), s(455 + dy), s(13), s(16), PINK)
    # denial ticks flicking off the left of the raised paw
    for x, y in [(34, 392), (24, 452), (38, 512)]:
        canvas.capsule(s(x), s(y), s(x + 26), s(y - 6), s(6),
                       (255, 226, 150))


def draw_planted_paw(canvas):
    """Right paw still planted on the keys, toes spread, pressing."""
    # foreleg coming down from the chest onto the keyboard
    canvas.capsule(s(540), s(655), s(672), s(828), s(62), INK)
    canvas.capsule(s(540), s(655), s(672), s(828), s(54), CAT)
    canvas.capsule(s(580), s(730), s(622), s(716), s(13), CAT_DARK)
    # paw squashed flat over the red keys
    canvas.outlined_ellipse(s(680), s(862), s(96), s(62), CAT_LIGHT,
                            width=s(7))
    # spread toes gripping the key tops
    for dx, dy in [(-72, 26), (-28, 44), (22, 46), (68, 28)]:
        canvas.outlined_ellipse(s(680 + dx), s(862 + dy), s(27), s(24),
                                CAT_LIGHT, width=s(5))
        canvas.capsule(s(680 + dx), s(862 + dy - 12), s(680 + dx),
                       s(862 + dy + 8), s(4), CAT_DARK)
    # impact starbursts where the paw mashes the keys
    for cx, cy in [(566, 818), (796, 812)]:
        for a in range(0, 360, 60):
            rad = math.radians(a)
            canvas.capsule(s(cx + 14 * math.cos(rad)),
                           s(cy + 14 * math.sin(rad)),
                           s(cx + 34 * math.cos(rad)),
                           s(cy + 34 * math.sin(rad)), s(6), KEY_YELLOW)


def draw_flying_keycap(canvas):
    """One keycap popped clean off by the paw, tumbling mid-air."""
    cx, cy = 812, 690
    canvas.polygon([(s(cx - 34), s(cy - 10)), (s(cx + 6), s(cy - 42)),
                    (s(cx + 40), s(cy - 4)), (s(cx), s(cy + 30))], INK)
    canvas.polygon([(s(cx - 28), s(cy - 10)), (s(cx + 6), s(cy - 36)),
                    (s(cx + 34), s(cy - 4)), (s(cx), s(cy + 24))], KEY_TEAL)
    draw_text(canvas, "m", cx - 13, cy - 24, 3.2, WHITE)
    # little motion ticks trailing it
    for dx, dy in [(-58, 18), (-48, 42), (-70, -6)]:
        canvas.capsule(s(cx + dx), s(cy + dy), s(cx + dx + 22),
                       s(cy + dy - 8), s(5), (255, 226, 150))


def draw_cat_head(canvas):
    """The denial face: huge wide eyes, raised brows, tiny o mouth."""
    cx, cy = 400, 392
    # ears, perked straight up in alarm
    for sign in (-1, 1):
        base_x = cx + sign * 205
        tip_x = cx + sign * 252
        canvas.outlined_polygon(
            [(s(base_x - sign * 88), s(cy - 150)), (s(tip_x), s(cy - 322)),
             (s(base_x + sign * 92), s(cy - 128))], CAT, width=s(7))
        canvas.polygon(
            [(s(base_x - sign * 38), s(cy - 168)), (s(tip_x - sign * 14),
             s(cy - 278)), (s(base_x + sign * 48), s(cy - 150))], PINK)
    # cheek fluff spikes
    for sign in (-1, 1):
        for i, dy in enumerate((-30, 42, 112)):
            canvas.polygon(
                [(s(cx + sign * 238), s(cy + dy)),
                 (s(cx + sign * (318 - i * 18)), s(cy + dy + 34)),
                 (s(cx + sign * 232), s(cy + dy + 66))], CAT)
    # head
    canvas.outlined_ellipse(s(cx), s(cy), s(252), s(226), CAT, width=s(8))
    # lighter forehead blaze + tabby stripes
    canvas.ellipse(s(cx), s(cy - 118), s(146), s(100), blend(CAT, CAT_LIGHT, 0.55))
    for dx, top, bot in [(-88, -212, -150), (0, -230, -158), (88, -212, -150)]:
        canvas.capsule(s(cx + dx), s(cy + top), s(cx + dx * 0.82),
                       s(cy + bot), s(14), CAT_DARK)
    for sign in (-1, 1):  # cheek stripes
        canvas.capsule(s(cx + sign * 248), s(cy + 30),
                       s(cx + sign * 196), s(cy + 46), s(12), CAT_DARK)
        canvas.capsule(s(cx + sign * 240), s(cy + 96),
                       s(cx + sign * 192), s(cy + 104), s(12), CAT_DARK)
    # cream muzzle
    canvas.ellipse(s(cx - 62), s(cy + 118), s(88), s(64), CREAM)
    canvas.ellipse(s(cx + 62), s(cy + 118), s(88), s(64), CREAM)
    canvas.ellipse(s(cx), s(cy + 150), s(72), s(52), CREAM)
    # blush: caught red-pawed
    canvas.ellipse(s(cx - 168), s(cy + 88), s(44), s(27), blend(CAT, PINK, 0.7))
    canvas.ellipse(s(cx + 168), s(cy + 88), s(44), s(27), blend(CAT, PINK, 0.7))
    # HUGE wide innocent eyes, pupils slid sideways toward the viewer
    for sign in (-1, 1):
        ex = cx + sign * 112
        ey = cy - 18
        canvas.outlined_ellipse(s(ex), s(ey), s(72), s(86), WHITE, width=s(6))
        canvas.ellipse(s(ex - 20), s(ey - 16), s(44), s(56), EYE_GREEN)
        canvas.ellipse(s(ex - 23), s(ey - 19), s(23), s(36), BLACK)
        canvas.ellipse(s(ex - 35), s(ey - 43), s(13), s(17), WHITE)
        canvas.ellipse(s(ex - 7), s(ey + 8), s(7), s(9), WHITE)
        # raised, pleading eyebrow arched high above the eye
        pts = []
        for a in range(205, 336, 10):
            rad = math.radians(a)
            pts.append((s(ex + 76 * math.cos(rad)),
                        s(ey - 58 + 40 * math.sin(rad))))
        canvas.polyline(pts, s(10), CAT_DARK)
    # nose: pink rounded triangle
    canvas.outlined_polygon(
        [(s(cx - 30), s(cy + 84)), (s(cx + 30), s(cy + 84)),
         (s(cx), s(cy + 118))], PINK_DARK, width=s(5))
    canvas.ellipse(s(cx - 10), s(cy + 92), s(9), s(6), (255, 178, 196))
    # tiny round "o" mouth of protest under the nose
    canvas.outlined_ellipse(s(cx), s(cy + 156), s(21), s(27),
                            (122, 36, 52), width=s(5))
    canvas.ellipse(s(cx), s(cy + 168), s(12), s(12), PINK)
    # whiskers, splayed wide in alarm
    for sign in (-1, 1):
        for dy, tilt in [(66, -26), (98, 2), (130, 30)]:
            canvas.capsule(s(cx + sign * 96), s(cy + dy),
                           s(cx + sign * 272), s(cy + dy + tilt),
                           s(5), WHITE)
    # sweat drops flying off: the guilt is showing
    for x, y, flip in [(96, 196, -1), (700, 548, 1)]:
        canvas.polygon([(s(x), s(y - 34)), (s(x + 17 * flip), s(y + 12)),
                        (s(x - 15 * flip), s(y + 12))], (120, 214, 255))
        canvas.ellipse(s(x), s(y + 12), s(16), s(15), (120, 214, 255))
        canvas.ellipse(s(x - 5), s(y + 6), s(5), s(7), WHITE)
    # surprise tick marks radiating from the head
    for x, y, dx, dy in [(128, 318, -34, -14), (150, 150, -24, -30),
                         (400, 84, 0, -34)]:
        canvas.capsule(s(x), s(y), s(x + dx), s(y + dy), s(7),
                       (255, 226, 150))


def draw_scene(canvas):
    draw_background(canvas)
    draw_monitor(canvas)
    draw_tail(canvas)
    draw_keyboard(canvas)
    draw_cat_body(canvas)
    draw_planted_paw(canvas)
    draw_flying_keycap(canvas)
    draw_cat_head(canvas)
    draw_raised_paw(canvas)


def encode_png(rgb, width, height):
    """Encode raw RGB bytes as a PNG (filter 0 rows, zlib IDAT)."""
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    canvas = Canvas(W, H)
    draw_scene(canvas)
    rgb = canvas.downsample()
    assert len(rgb) == SIZE * SIZE * 3
    png = encode_png(rgb, SIZE, SIZE)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(png) <= 1024 * 1024, f"PNG too large: {len(png)} bytes"
    out = os.environ.get("ENTRY_OUTPUT") or "/output/entry.png"
    folder = os.path.dirname(out)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(png)
    print(f"wrote {out}: {SIZE}x{SIZE} PNG, {len(png)} bytes")


if __name__ == "__main__":
    main()
