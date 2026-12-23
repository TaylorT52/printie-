"""Pixel-art mail carrier for the Mini PiTFT (pure Pillow, no hardware)."""
from PIL import Image, ImageDraw, ImageFont

SIZE = 240
FONTS = ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",  # Pi
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf")      # Mac previews
BG = (236, 236, 232)
TEXT = (40, 40, 60)

PALETTE = {
    "K": (25, 25, 35),     # outline
    "B": (60, 120, 225),   # cap
    "b": (35, 75, 165),    # cap brim
    "Y": (250, 205, 40),   # badge / buckle
    "H": (125, 75, 35),    # hair
    "S": (245, 196, 150),  # skin
    "C": (240, 140, 140),  # cheeks
    "W": (255, 255, 255),  # eye white / envelope
    "E": (40, 40, 70),     # pupil
    "M": (190, 70, 70),    # mouth
    "U": (130, 180, 240),  # shirt
    "r": (150, 35, 35),    # satchel strap
    "R": (205, 55, 55),    # satchel / wax seal
    "P": (45, 55, 95),     # trousers
    "O": (95, 55, 30),     # shoes
}

BODY = [
    "....KKKKKKKK....",
    "...KBBBBBBBBK...",
    "..KBBBBYYBBBBK..",
    "..KBBBBYYBBBBK..",
    ".KbbbbbbbbbbbbK.",
    ".KHHHHHHHHHHHHK.",
    "KSKHHHHHHHHHHKSK",
    "KSSHSSSSSSSSHSSK",
    ".KSSWESSSSWESSK.",
    ".KSSWESSSSWESSK.",
    ".KSCSSSMMSSSCSK.",
    "..KSSSSSSSSSSK..",
    "...KUUrUUUUUUK..",
    "..KSKUUrUUUUKSK.",
    "..KSKUUUrUUUKSK.",
    "...KKURRRRUUKK..",
    "....KRRYRRUUK...",
    "....KPPPPPPPK...",
    "....KPPK.KPPK...",
    "...KOOOK.KOOOK..",
    "...KKKKK.KKKKK..",
]
BLINK = {8: ".KSSSSSSSSSSSSK.", 9: ".KSKKSSSSSSKKSK."}
ENVELOPE = [  # held up in front of the body when mail arrives
    "KKKKKKKKKK",
    "KKWWWWWWKK",
    "KWKWWWWKWK",
    "KWWKRRKWWK",
    "KWWWRRWWWK",
    "KKKKKKKKKK",
]
HANDS = [(2, 14), (13, 14)]
assert all(len(row) == 16 for row in BODY + list(BLINK.values()))


def _grid(blink=False, envelope=False):
    rows = [list(row) for row in BODY]
    if blink:
        for y, row in BLINK.items():
            rows[y] = list(row)
    if envelope:
        for y in range(12, 15):  # tuck the arms behind the envelope
            rows[y] = list("...KUUUUUUUUK...")
        for dy, line in enumerate(ENVELOPE):
            for dx, ch in enumerate(line):
                rows[12 + dy][3 + dx] = ch
        for x, y in HANDS:
            rows[y][x] = "S"
            rows[y][x + (-1 if x < 8 else 1)] = "K"
    return rows


def _paint(img, rows, scale, ox, oy):
    d = ImageDraw.Draw(img)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in PALETTE:
                d.rectangle((ox + x * scale, oy + y * scale, ox + (x + 1) * scale - 1, oy + (y + 1) * scale - 1), fill=PALETTE[ch])


def _font(size):
    for path in FONTS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default()


def idle(blink=False):
    img = Image.new("RGB", (SIZE, SIZE), BG)
    scale = 10
    _paint(img, _grid(blink=blink), scale, (SIZE - 16 * scale) // 2, (SIZE - len(BODY) * scale) // 2 + 6)
    return img


def mail(frame):
    img = Image.new("RGB", (SIZE, SIZE), BG)
    scale = 8
    hop = scale if frame % 2 else 0
    _paint(img, _grid(envelope=True), scale, (SIZE - 16 * scale) // 2, 6 + scale - hop)
    d = ImageDraw.Draw(img)
    font = _font(26)
    for i, line in enumerate(("You've got", "mail!")):
        w = d.textlength(line, font=font)
        d.text(((SIZE - w) / 2, 180 + i * 28), line, font=font, fill=TEXT)
    # sparkles that alternate with the hop
    for x, y in ((((30, 40), (205, 70)), ((45, 95), (195, 25)))[frame % 2]):
        d.rectangle((x - 2, y - 8, x + 2, y + 8), fill=PALETTE["Y"])
        d.rectangle((x - 8, y - 2, x + 8, y + 2), fill=PALETTE["Y"])
    return img
