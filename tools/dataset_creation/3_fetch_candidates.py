"""Download selected candidates (max 1280 px wide) and build numbered contact sheets.

Usage: fetch_candidates.py found.json out_dir id [id ...]
Re-running skips files already downloaded. Stops if the site rate-limits.
"""
import io
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

UA = {"User-Agent": "dataset-prototype-search/1.0 (python-urllib)"}
MAX_TOTAL = 40

found = {str(r["id"]): r for r in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))}
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
index_path = out / "candidates.json"
index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else []
have = {str(r["id"]) for r in index}

def download(url):
    """Fetch a file, waiting as long as the site asks (up to 10 s) on HTTP 429."""
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            wait = int(exc.headers.get("Retry-After") or 5)
            if exc.code != 429 or wait > 10 or attempt == 3:
                raise
            time.sleep(wait + 2 * (attempt + 1))


for pid in sys.argv[3:]:
    if pid in have:
        continue
    if len(index) >= MAX_TOTAL:
        print("STOP: reached the approved limit of", MAX_TOTAL)
        break
    rec = found[pid]
    try:
        data = download(rec["image_url"])
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            size, fmt = im.size, im.format
    except urllib.error.HTTPError as exc:
        print(f"!! {pid}: HTTP {exc.code} Retry-After={exc.headers.get('Retry-After')}")
        if exc.code == 429:
            break
        continue
    except Exception as exc:
        print(f"!! {pid}: {type(exc).__name__}: {exc}")
        continue
    if fmt != "JPEG":
        print(f"!! {pid}: unexpected format {fmt}")
        continue
    num = f"C{len(index) + 1:02d}"
    (out / f"{num}.jpg").write_bytes(data)
    index.append({"num": num, **rec, "saved_w": size[0], "saved_h": size[1]})
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    time.sleep(1.2)

CELL, PER = 520, 9
font = ImageFont.load_default(size=34)
for s in range(0, len(index), PER):
    sheet = Image.new("RGB", (CELL * 3, CELL * 3), "white")
    draw = ImageDraw.Draw(sheet)
    for i, rec in enumerate(index[s:s + PER]):
        x, y = (i % 3) * CELL, (i // 3) * CELL
        with Image.open(out / f"{rec['num']}.jpg") as im:
            sheet.paste(ImageOps.contain(im.convert("RGB"), (CELL - 8, CELL - 8)), (x + 4, y + 4))
        draw.rectangle((x + 4, y + 4, x + 76, y + 46), fill="black")
        draw.text((x + 10, y + 5), rec["num"], fill="yellow", font=font)
    sheet.save(out / f"sheet_{s // PER + 1}.jpg", quality=88)

for r in index:
    print(r["num"], r["id"], f"{r['saved_w']}x{r['saved_h']}", r["license"], "|", r["author"][:35], "|", r["title"][:60])
print("DOWNLOADED", len(index), "of", len(sys.argv) - 3)
