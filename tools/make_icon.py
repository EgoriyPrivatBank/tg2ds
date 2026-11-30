"""Dev tool: generate app.ico (256, 128, 64, 48, 32, 16 px) without external assets.

Run once after changing the brand colours:
    .venv\\Scripts\\python tools\\make_icon.py
"""

import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BG = (15, 16, 32, 255)          # #0f1020, same as the moonlight theme
ACCENT = (244, 114, 182, 255)   # #f472b6
DOT = (45, 212, 191, 255)       # #2dd4bf


def render(size=256):
    scale = size / 256
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    radius = int(48 * scale)
    draw.rounded_rectangle([(0, 0), (size - 1, size - 1)], radius=radius, fill=BG)

    # paper plane: two triangles forming an arrow pointing up-right
    def point(x, y):
        return (x * scale, y * scale)

    draw.polygon([point(64, 150), point(196, 64), point(150, 186)], fill=ACCENT)
    draw.polygon([point(64, 150), point(126, 150), point(150, 186)], fill=(255, 255, 255, 70))
    draw.ellipse([point(168, 176), point(196, 204)], fill=DOT)
    return image


def main():
    out = os.path.join(ROOT, "app.ico")
    base = render(256)
    base.save(out, format="ICO", sizes=[(256, 256), (128, 128), (64, 64),
                                        (48, 48), (32, 32), (16, 16)])
    print("written", out)


if __name__ == "__main__":
    main()
