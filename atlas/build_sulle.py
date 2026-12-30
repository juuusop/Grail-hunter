"""🎯 Sulle list for the private Atlas: OUTDIR/sulle.json + OUTDIR/su/sN.webp (16 pictures of 480 px per sheet).

The Atlas is a private claude.ai artifact, and an artifact may only load its own files, so the pictures travel with it.
Refreshing the tab = publishing these ~5 files; index.html and the other pictures stay as they are.

Usage: python atlas/build_sulle.py REPO OUTDIR
"""
import io
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

PX, GRID = 480, 4


def picture(url):
    """Whole product on a white square, or None."""
    import requests
    from PIL import Image
    try:
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 grail-atlas"})
        r.raise_for_status()
        im = Image.open(io.BytesIO(r.content)).convert("RGB")
    except Exception:
        return None
    im.thumbnail((PX, PX), Image.LANCZOS)
    sq = Image.new("RGB", (PX, PX), "white")
    sq.paste(im, ((PX - im.width) // 2, (PX - im.height) // 2))
    return sq


def build(repo: str, outdir: str, get=picture) -> dict:
    from PIL import Image
    try:
        js = json.load(open(os.path.join(repo, "data/sulle.json"), encoding="utf-8"))
    except FileNotFoundError:
        js = {}
    items = [{k: v for k, v in d.items() if k not in ("feats", "ts", "image")} | {"_u": d.get("image")} for d in js.get("items") or []]
    sudir = os.path.join(outdir, "su")
    os.makedirs(sudir, exist_ok=True)
    for f in os.listdir(sudir):
        if re.fullmatch(r"s\d+\.webp", f):
            os.remove(os.path.join(sudir, f))
    with ThreadPoolExecutor(8) as pool:
        pics = list(pool.map(lambda d: get(d.pop("_u")), items))
    got, per = [(d, im) for d, im in zip(items, pics) if im is not None], GRID * GRID
    for k in range(0, len(got), per):
        sheet = Image.new("RGB", (PX * GRID, PX * GRID), "white")
        for n, (d, im) in enumerate(got[k:k + per]):
            sheet.paste(im, ((n % GRID) * PX, (n // GRID) * PX))
            d["im"] = [k // per, n]
        sheet.save(os.path.join(sudir, f"s{k // per}.webp"), "WEBP", quality=76, method=6)
    out = {**{k: js[k] for k in ("generated", "budget", "sets") if k in js}, "grid": GRID, "items": items}
    with open(os.path.join(outdir, "sulle.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    return out


if __name__ == "__main__":
    o = build(sys.argv[1], sys.argv[2])
    print(len(o["items"]), "pieces,", sum("im" in d for d in o["items"]), "pictures")
