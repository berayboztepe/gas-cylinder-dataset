"""Search Wikimedia Commons for openly licensed JPEG photos (metadata only)."""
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

QUERIES = {
    "pos": [
        "gas cylinders scrap", "gas cylinder scrapyard", "abandoned gas cylinder",
        "old gas cylinders", "rusty gas cylinder", "discarded gas bottle",
        "propane cylinder", "propane tanks", "LPG cylinders", "gas cylinder street",
        "oxygen cylinder", "acetylene cylinder welding", "gas cylinders construction site",
        "gas bottles workshop", "discarded fire extinguisher", "old fire extinguisher",
        "fire extinguishers", "fire extinguisher industrial", "gas cylinder truck",
        "gas cylinders bicycle",
    ],
    "neg": [
        "scrap metal pile", "scrapyard metal", "construction debris pile",
        "bulky waste", "landfill waste pile", "rusty barrels dump", "scrap pipes pile",
    ],
}


def clean(value):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()


def search(query):
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}", "gsrnamespace": 6, "gsrlimit": 25,
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1280,
        "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|ImageDescription",
    }
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers=UA)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.load(resp)
            break
        except urllib.error.HTTPError as exc:
            wait = int(exc.headers.get("Retry-After") or 10)
            print(f".. {exc.code} on '{query}', Retry-After={wait}s", flush=True)
            if exc.code != 429 or wait > 30 or attempt == 2:
                raise
            time.sleep(wait + 1)
    if "error" in data:
        raise RuntimeError(data["error"].get("info", data["error"]))
    pages = data.get("query", {}).get("pages", {}).values()
    return sorted(pages, key=lambda p: p.get("index", 999))


found = {}
for kind, queries in QUERIES.items():
    for query in queries:
        try:
            pages = search(query)
        except Exception as exc:  # report and continue with other queries
            print(f"!! {query}: {exc}")
            continue
        for page in pages:
            info = (page.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata", {})
            lic = clean(meta.get("LicenseShortName", {}).get("value"))
            if info.get("mime") != "image/jpeg" or not OK_LICENSE.match(lic):
                continue
            if min(info["width"], info["height"]) < 600 or page["pageid"] in found:
                continue
            found[page["pageid"]] = {
                "id": page["pageid"], "kind": kind, "query": query,
                "title": page["title"][5:], "w": info["width"], "h": info["height"],
                "license": lic, "license_url": clean(meta.get("LicenseUrl", {}).get("value")),
                "author": clean(meta.get("Artist", {}).get("value")),
                "desc": clean(meta.get("ImageDescription", {}).get("value")),
                "page_url": info["descriptionurl"], "image_url": info.get("thumburl") or info["url"],
            }
        time.sleep(2)

out = Path(sys.argv[1])
out.write_text(json.dumps(list(found.values()), ensure_ascii=False, indent=1), encoding="utf-8")
last = None
for r in found.values():
    if r["query"] != last:
        last = r["query"]
        print(f"\n## [{r['kind']}] {last}")
    print(f"{r['id']} | {r['title'][:75]} | {r['w']}x{r['h']} | {r['license']} | {r['desc'][:70]}")
print("\nTOTAL", len(found))
