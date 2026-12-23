"""Pixel-art Clawd in a mail carrier outfit for the Mini PiTFT (pure Pillow, no hardware)."""
from PIL import Image, ImageDraw, ImageFont

SIZE = 240
FONTS = ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",  # Pi
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf")      # Mac previews
BG = (30, 30, 32)
TEXT = (232, 232, 228)

PALETTE = {
    "O": (215, 119, 87),   # Clawd orange
    "E": (25, 25, 25),     # eyes
    "B": (55, 105, 200),   # postal cap
    "D": (30, 60, 130),    # cap brim
    "Y": (250, 200, 50),   # cap badge / sparkles
    "r": (140, 40, 35),    # satchel strap
    "R": (200, 60, 50),    # satchel / wax seal
    "W": (238, 234, 222),  # envelope
    "G": (150, 148, 138),  # envelope lines
}

# 16 wide. Cap on top, Clawd's body, arms out on row 7, satchel on the right hip, four legs.
BODY = [
    ".....BBBBBB.....",
    "....BBBYYBBB....",
    "...DDDDDDDDDD...",
    "..OOOOOOOOOOOO..",
    "..OOEOOOOOOEOO..",
    "..OOEOOOOOOEOO..",
    "..OOOOOOOOOOOO..",
    "OOOOOOOOrOOOOOOO",
    "..OOOOOOOrOOOO..",
    "..OOOOOOOORRRR..",
    "..OOOOOOOORYRR..",
    "...O.O....O.O...",
    "...O.O....O.O...",
]
BLINK = {4: "..OOOOOOOOOOOO.."}
ENVELOPE = [
    "WWWWWWW",
    "WGWWWGW",
    "WWGRGWW",
    "WWWWWWW",
    "WWWWWWW",
]
assert all(len(row) == 16 for row in BODY + list(BLINK.values()))
assert all(len(row) == 7 for row in ENVELOPE)


def _body(blink=False):
    rows = [list(row) for row in BODY]
    for y, row in (BLINK.items() if blink else ()):
        rows[y] = list(row)
    return rows


def _mail_grid():
    """Right arm raised, holding an envelope up beside the cap."""
    width, top = 20, 4
    rows = [["."] * width for _ in range(top + len(BODY))]
    for y, row in enumerate(_body()):
        for x, ch in enumerate(row):
            rows[top + y][x] = ch
    rows[top + 7][14] = rows[top + 7][15] = "."      # lower the usual right arm...
    for y in range(top + 2, top + 8):                  # ...and raise it
        rows[y][14] = "O"
    for dy, line in enumerate(ENVELOPE):
        for dx, ch in enumerate(line):
            rows[dy + 1][11 + dx] = ch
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
    scale = 12
    _paint(img, _body(blink), scale, (SIZE - 16 * scale) // 2, (SIZE - len(BODY) * scale) // 2)
    return img


def mail(frame):
    img = Image.new("RGB", (SIZE, SIZE), BG)
    grid = _mail_grid()
    scale = 8
    hop = scale if frame % 2 else 0
    _paint(img, grid, scale, (SIZE - len(grid[0]) * scale) // 2 + scale, 18 + scale - hop)
    d = ImageDraw.Draw(img)
    font = _font(26)
    for i, line in enumerate(("You've got", "mail!")):
        w = d.textlength(line, font=font)
        d.text(((SIZE - w) / 2, 178 + i * 30), line, font=font, fill=TEXT)
    for x, y in ((((28, 50), (215, 30)), ((22, 125), (212, 110)))[frame % 2]):
        d.rectangle((x - 2, y - 7, x + 2, y + 7), fill=PALETTE["Y"])
        d.rectangle((x - 7, y - 2, x + 7, y + 2), fill=PALETTE["Y"])
    return img
