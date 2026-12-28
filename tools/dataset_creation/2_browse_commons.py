"""Browse Wikimedia Commons categories (metadata only) and merge into found.json.

Usage: browse_commons.py found.json "pos:Category name" "neg:Category name" ...
One request per category, sequential, stops when the site asks for a long wait.
"""
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "dataset-prototype-search/1.0 (python-urllib)"}
OK_LICENSE = re.compile(r"^(cc0|public domain|pd|cc by(-sa)? \d)", re.I)


def clean(value):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()


def fetch(category):
    title = f"Category:{category}"
    params = {
        "action": "query", "format": "json",
        "generator": "categorymembers", "gcmtitle": title, "gcmtype": "file", "gcmlimit": 50,
        "list": "categorymembers", "cmtitle": title, "cmtype": "subcat", "cmlimit": 50,
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1280,
        "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|ImageDescription",
    }
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers=UA)
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.load(resp)
    if "error" in data:
        raise RuntimeError(data["error"].get("info", str(data["error"])))
    return data.get("query", {})


path = Path(sys.argv[1])
found = {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))}
for arg in sys.argv[2:]:
    kind, category = arg.split(":", 1)
    try:
        query = fetch(category)
    except urllib.error.HTTPError as exc:
        print(f"!! {category}: HTTP {exc.code}, Retry-After={exc.headers.get('Retry-After')}")
        if exc.code == 429:
            print("STOPPING: rate limited; remaining categories not checked")
            break
        continue
    except Exception as exc:
        print(f"!! {category}: {exc}")
        continue
    subcats = [c["title"][9:] for c in query.get("categorymembers", [])]
    print(f"\n## [{kind}] {category}  (subcategories: {'; '.join(subcats) or 'none'})")
    for page in query.get("pages", {}).values():
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = clean(meta.get("LicenseShortName", {}).get("value"))
        if info.get("mime") != "image/jpeg" or not OK_LICENSE.match(lic):
            continue
        if min(info["width"], info["height"]) < 600 or page["pageid"] in found:
            continue
        r = found[page["pageid"]] = {
            "id": page["pageid"], "kind": kind, "query": f"Category:{category}",
            "title": page["title"][5:], "w": info["width"], "h": info["height"],
            "license": lic, "license_url": clean(meta.get("LicenseUrl", {}).get("value")),
            "author": clean(meta.get("Artist", {}).get("value")),
            "desc": clean(meta.get("ImageDescription", {}).get("value")),
            "page_url": info["descriptionurl"], "image_url": info.get("thumburl") or info["url"],
        }
        print(f"{r['id']} | {r['title'][:75]} | {r['w']}x{r['h']} | {lic} | {r['desc'][:70]}")
    time.sleep(3)

path.write_text(json.dumps(list(found.values()), ensure_ascii=False, indent=1), encoding="utf-8")
print("\nTOTAL", len(found))
