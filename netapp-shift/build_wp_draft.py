#!/usr/bin/env python3
"""Prepare the NetApp Shift (VMware -> Hyper-V) post for WordPress:
  1. Upload each referenced local screenshot to the WP media library (cached so re-runs reuse).
  2. Emit a publish-ready markdown copy: YAML front matter + HTML comments stripped,
     an H1 injected from the front-matter title (publish.py uses the H1 as the WP title),
     local image paths rewritten to their uploaded media URLs.
Then run:  python scripts/publish.py netapp-shift/_build-wp-draft.md --no-images --tags "..."

Modeled on vvf-vcenter-upgrade/build_wp_draft.py — same flat layout (markdown and
images/ live in the SAME directory here, so refs are images/<name>.jpg), rather than
the Lifecycle post's images/<NN-folder>/<name>.jpg subfolder layout.

Cache keys are the relative ref path and every rewrite uses the URL the API actually
returned. WordPress silently de-duplicates colliding filenames by appending -1/-2, so
never reconstruct a media URL from a filename.
"""
import base64, json, os, re, sys
from pathlib import Path
import requests
from dotenv import load_dotenv

SRC = Path("netapp-shift/zero-to-vcap-netapp-shift-vmware-to-hyperv.md")
BUILD = Path("netapp-shift/_build-wp-draft.md")
CACHE = Path("netapp-shift/.wp-media-shift-map.json")
IMG_DIR = Path("netapp-shift")  # refs look like images/<name>.jpg, relative to netapp-shift/

load_dotenv("/Users/ajohnson/_github/zero-to-vcap/.env")
WP = os.getenv("WORDPRESS_URL", "").rstrip("/")
USER = os.getenv("WORDPRESS_USERNAME", "")
APP = os.getenv("WORDPRESS_APP_PASSWORD", "")
if not (WP and USER and APP):
    sys.exit("[error] WORDPRESS_URL / USERNAME / APP_PASSWORD missing in .env")

HEADERS = {
    "Authorization": "Basic " + base64.b64encode(f"{USER}:{APP}".encode()).decode(),
    "User-Agent": "zero-to-vcap-publisher/1.0",
}
CTYPE = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}

raw = SRC.read_text(encoding="utf-8")

# pull the title out of the YAML front matter, then strip the front matter
title = None
if raw.startswith("---"):
    fm_end = raw.find("\n---", 3)
    fm = raw[3:fm_end]
    m = re.search(r'^title:\s*"?(.*?)"?\s*$', fm, flags=re.MULTILINE)
    if m:
        title = m.group(1).strip()
    raw = raw[fm_end + 4:]
if not title:
    sys.exit("[error] could not read title from front matter")

# strip HTML comments (ground-truth notes + DRAFT NOTES block)
raw = re.sub(r"<!--.*?-->", "", raw, flags=re.DOTALL)

# publish.py uses the markdown H1 as the WP title; inject it
body = f"# {title}\n\n{raw.lstrip()}"

cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
imgs = list(dict.fromkeys(re.findall(r"images/[A-Za-z0-9._-]+\.(?:jpe?g|png)", body)))
print(f"{len(imgs)} unique images referenced; {len(cache)} already uploaded.")

missing = [r for r in imgs if not (IMG_DIR / r).exists()]
if missing:
    sys.exit(f"[error] referenced image(s) not on disk: {missing}")

media_url = f"{WP}/wp-json/wp/v2/media"
for i, rel in enumerate(imgs, 1):
    if rel in cache:
        continue
    p = IMG_DIR / rel
    fn = p.name
    ext = p.suffix.lower()
    data = p.read_bytes()
    h = {**HEADERS,
         "Content-Disposition": f'attachment; filename="{fn}"',
         "Content-Type": CTYPE.get(ext, "application/octet-stream")}
    r = requests.post(media_url, headers=h, data=data, timeout=180)
    r.raise_for_status()
    j = r.json()
    cache[rel] = {"id": j["id"], "url": j["source_url"]}
    CACHE.write_text(json.dumps(cache, indent=2))
    print(f"  [{i}/{len(imgs)}] uploaded {fn} -> {j['source_url']}")

# rewrite image paths -> uploaded URLs
out = body
for rel, info in cache.items():
    out = out.replace(f"]({rel})", f"]({info['url']})")
BUILD.write_text(out, encoding="utf-8")

leftover = re.findall(r"\]\(images/[^)]+\)", out)
if leftover:
    sys.exit(f"[error] {len(leftover)} image ref(s) not rewritten: {leftover[:5]}")

print(f"\nWrote {BUILD} (front matter stripped, H1 injected, {len(imgs)} image URLs rewritten).")
print("Next: python scripts/publish.py", BUILD, '--no-images --tags "..."')
