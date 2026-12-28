"""Draw the saved labels on every image and build review/index.html.

Run again after changing labels:  python tools/build_review.py
"""

import html
import sys
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from validate_dataset import IMAGE_EXTENSIONS, SPLITS, list_files  # noqa: E402

DATASET, REVIEW = PROJECT / "dataset", PROJECT / "review"
COLORS = ["#ff00ff", "#00ff00", "#00ffff", "#ffff00", "#ff8000"]

STYLE = """
body { font-family: system-ui, sans-serif; margin: 24px; background: #f4f4f4; color: #222; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 16px; }
figure { margin: 0; padding: 10px; background: #fff; border: 1px solid #ccc; border-radius: 6px; }
img { width: 100%; height: 260px; object-fit: contain; background: #222; }
figcaption { margin-top: 6px; }
"""


def draw_labels(image_path, label_path, output_path):
    """Save a copy of the image with its numbered boxes. Returns the number of boxes."""
    with Image.open(image_path) as image:
        canvas = image.convert("RGB")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=28)
    lines = [line for line in label_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    for index, line in enumerate(lines):
        _, x, y, w, h = map(float, line.split())
        left, top = (x - w / 2) * canvas.width, (y - h / 2) * canvas.height
        right, bottom = (x + w / 2) * canvas.width, (y + h / 2) * canvas.height
        color = COLORS[index % len(COLORS)]
        draw.rectangle((left, top, right, bottom), outline=color, width=3)
        draw.text((left + 6, top + 3), str(index + 1), fill=color, font=font,
                  stroke_width=3, stroke_fill="black")
    canvas.save(output_path, quality=88)
    return len(lines)


def main():
    sections = []
    for split in SPLITS:
        cards = []
        previews = REVIEW / "images" / split  # one folder per split, so equal names cannot collide
        previews.mkdir(parents=True, exist_ok=True)
        for image_path in list_files(DATASET / "images" / split, IMAGE_EXTENSIONS):
            label_path = DATASET / "labels" / split / f"{image_path.stem}.txt"
            preview = f"{image_path.stem}.jpg"  # previews are always JPEG, whatever the source format
            boxes = draw_labels(image_path, label_path, previews / preview)
            link = f"images/{split}/{quote(preview)}"
            name = html.escape(image_path.stem)
            note = f"{boxes} box{'' if boxes == 1 else 'es'}" if boxes else "negative, no cylinders"
            cards.append(f'<figure><a href="{link}"><img src="{link}" alt="{name}"></a>'
                         f"<figcaption><b>{name}</b>: {note}</figcaption></figure>")
        sections.append(f"<h2>{split} ({len(cards)} images)</h2>\n<div class=\"grid\">\n"
                        + "\n".join(cards) + "\n</div>")
    page = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            f"<title>Label review</title>\n<style>{STYLE}</style>\n</head>\n<body>\n<h1>Label review</h1>\n"
            "<p>Click an image to see it at full size. Box numbers match the line numbers in the label file.</p>\n"
            + "\n".join(sections) + "\n</body>\n</html>\n")
    (REVIEW / "index.html").write_text(page, encoding="utf-8")
    print(f"Review page written to {REVIEW / 'index.html'}")


if __name__ == "__main__":
    main()
