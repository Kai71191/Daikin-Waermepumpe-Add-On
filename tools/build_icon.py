"""Zeichnet das Symbol der Integration. Aufruf: python tools/build_icon.py"""

import math
from pathlib import Path

from PIL import Image, ImageDraw

TARGET = (
    Path(__file__).parent.parent
    / "custom_components"
    / "daikin_waermepumpe_addon"
    / "brand"
)
S = 4
BLUE, WHITE, ORANGE = (2, 119, 189, 255), (255, 255, 255, 255), (251, 140, 0, 255)


def main() -> None:
    """Außengerät mit Lüfter und einem Plus."""
    image = Image.new("RGBA", (512 * S, 512 * S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    scaled = lambda *v: tuple(x * S for x in v)
    for x in (92, 340):
        draw.rounded_rectangle(scaled(x, 400, x + 60, 448), 10 * S, fill=BLUE)
    draw.rounded_rectangle(scaled(32, 96, 460, 420), 44 * S, fill=BLUE)
    cx, cy, r = 200, 258, 118
    draw.ellipse(scaled(cx - r, cy - r, cx + r, cy + r), fill=WHITE)
    for k in range(3):
        # Flügel als Bogen zwischen Nabe und Rand
        a = math.radians(120 * k - 90)
        inner = [(cx + d * math.cos(a), cy + d * math.sin(a)) for d in (0, 98)]
        points = [inner[0]] + [
            (
                cx + 98 * math.cos(a + t * math.radians(62)),
                cy + 98 * math.sin(a + t * math.radians(62)),
            )
            for t in (i / 20 for i in range(21))
        ]
        mid = (
            cx + 52 * math.cos(a + math.radians(78)),
            cy + 52 * math.sin(a + math.radians(78)),
        )
        draw.polygon([scaled(*p) for p in [*points, mid]], fill=BLUE)
    draw.ellipse(
        scaled(cx - 24, cy - 24, cx + 24, cy + 24),
        fill=BLUE,
        outline=WHITE,
        width=8 * S,
    )
    for y in (168, 214, 260):
        draw.rounded_rectangle(scaled(352, y, 424, y + 18), 9 * S, fill=WHITE)
    draw.ellipse(scaled(322, 300, 502, 480), fill=(0, 0, 0, 0))
    draw.ellipse(scaled(334, 312, 490, 468), fill=ORANGE)
    draw.rounded_rectangle(scaled(364, 378, 460, 402), 12 * S, fill=WHITE)
    draw.rounded_rectangle(scaled(400, 342, 424, 438), 12 * S, fill=WHITE)
    TARGET.mkdir(exist_ok=True)
    for size, name in ((256, "icon.png"), (512, "icon@2x.png")):
        image.resize((size, size), Image.Resampling.LANCZOS).save(TARGET / name)


if __name__ == "__main__":
    main()
