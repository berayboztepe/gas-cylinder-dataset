"""Write YOLO labels from pixel boxes (x1, y1, x2, y2) and render check montages."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ds, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)

BOXES = {
    "pos_01": [(0, 400, 434, 552), (424, 404, 602, 526), (500, 333, 802, 455), (650, 428, 860, 502),
               (393, 522, 1005, 712), (1002, 570, 1130, 650), (1036, 443, 1126, 504),
               (1114, 432, 1280, 582), (1110, 588, 1280, 697)],
    "pos_02": [(451, 364, 570, 438)],
    "pos_03": [(260, 282, 918, 1515)],
    "pos_04": [(525, 420, 760, 546), (370, 505, 548, 692), (500, 546, 622, 790), (645, 540, 768, 780)],
    "pos_05": [(531, 201, 678, 469), (669, 285, 808, 567), (808, 286, 947, 548), (946, 272, 1088, 540),
               (1085, 256, 1228, 531), (676, 269, 789, 357), (791, 262, 897, 365), (915, 253, 1020, 365),
               (1040, 238, 1145, 348), (685, 565, 775, 626)],
    "pos_06": [(392, 137, 672, 1658), (682, 52, 918, 1700)],
    "pos_07": [(83, 372, 200, 560), (168, 343, 252, 530)],
    "pos_08": [(859, 491, 996, 708)],
    "pos_09": [(95, 200, 535, 826), (718, 185, 1152, 787)],
    "pos_10": [(312, 455, 1220, 1578), (243, 757, 660, 1278)],
    "pos_11": [(320, 35, 855, 1698)],
    "pos_12": [(270, 42, 465, 538)],
    "pos_13": [(355, 1048, 978, 1321)],
    "pos_14": [(638, 440, 912, 853), (910, 461, 1255, 853)],
    "pos_15": [(669, 1090, 905, 1226), (569, 1056, 745, 1128)],
    "pos_16": [(662, 270, 747, 888), (785, 300, 889, 895), (146, 587, 282, 924)],
    "pos_17": [(610, 428, 710, 780), (742, 420, 852, 741), (892, 411, 976, 670), (1024, 583, 1173, 688)],
    "pos_18": [(508, 183, 618, 728), (373, 716, 1098, 855)],
    "pos_19": [(500, 714, 601, 1094)],
    "pos_20": [(602, 380, 744, 490)],
}
COLORS = ["#ff00ff", "#00ff00", "#00ffff", "#ffff00", "#ff8000"]
font = ImageFont.load_default(size=26)

tiles, total = [], 0
for img in sorted(ds.glob("images/*/*.jpg")):
    split, name = img.parent.name, img.stem
    with Image.open(img) as im:
        rgb = im.convert("RGB")
    W, H = rgb.size
    boxes = BOXES.get(name, [])
    assert bool(boxes) == name.startswith("pos"), name
    lines = []
    for x1, y1, x2, y2 in boxes:
        assert 0 <= x1 < x2 <= W and 0 <= y1 < y2 <= H, (name, (x1, y1, x2, y2), (W, H))
        lines.append(f"0 {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}\n")
    (ds / "labels" / split / f"{name}.txt").write_text("".join(lines), encoding="utf-8")
    total += len(lines)
    if not boxes:
        continue
    # Draw from the saved file, not from BOXES, so the check covers the real labels.
    boxes = []
    for row in (ds / "labels" / split / f"{name}.txt").read_text(encoding="utf-8").splitlines():
        _, cx, cy, w, h = map(float, row.split())
        boxes.append(((cx - w / 2) * W, (cy - h / 2) * H, (cx + w / 2) * W, (cy + h / 2) * H))
    draw = ImageDraw.Draw(rgb)
    for i, box in enumerate(boxes):
        c = COLORS[i % len(COLORS)]
        draw.rectangle(box, outline=c, width=3)
        draw.text((box[0] + 6, box[1] + 4), str(i + 1), fill=c, font=font, stroke_width=3, stroke_fill="black")
    m = 60  # crop to the labeled area so edges are easy to judge
    area = (max(0, min(b[0] for b in boxes) - m), max(0, min(b[1] for b in boxes) - m),
            min(W, max(b[2] for b in boxes) + m), min(H, max(b[3] for b in boxes) + m))
    tiles.append((name, ImageOps.contain(rgb.crop(area), (780, 700), Image.LANCZOS)))

for s in range(0, len(tiles), 4):
    sheet = Image.new("RGB", (1580, 1480), "white")
    d = ImageDraw.Draw(sheet)
    for i, (name, tile) in enumerate(tiles[s:s + 4]):
        x, y = (i % 2) * 790, (i // 2) * 740
        sheet.paste(tile, (x, y + 34))
        d.text((x + 4, y + 2), name, fill="black", font=font)
    sheet.save(out / f"labels_{s // 4 + 1}.jpg", quality=92)
print("boxes", total, "label files", len(list(ds.glob("labels/*/*.txt"))))
