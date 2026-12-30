#!/usr/bin/env python3
"""🎯 Sulle: the coolest pieces on Sellpy in jp's own size, for wearing (not for flipping).

The sniper asks "is this cheap for what it is?", and that is mostly mainstream brands at half price: 54 % of its
Sellpy alerts were C/D-tier basics and 12 % S/A-tier (30.12.2026). This module asks "how special is this piece?":
brand tier + hype, item type, unusual design words, demand (Sellpy's own ♥ count compared with the brand's other
items), how rare the brand is in this size, price and condition. Price only has to fit the budget.

  python sulle.py run    one pass → data/sulle.json, SULLE.md and 🎯 alerts to the finds issue.
                         The whole stock in jp's size is read once an hour; passes in between read only what was
                         listed or repriced since (a repriced item gets a new saleStartedAt).

Each alert is its own comment, so jp can answer it with 👍 or 👎: similar pieces (brand, item type, design words) then
gain or lose up to 10 points. Without reactions the points are neutral.

Weights, budget and word lists: config.yaml → sulle.
"""
from __future__ import annotations

import collections
import itertools
import math
import sys
import time
from datetime import datetime, timezone

import sniper as S

OUT = S.DATA / "sulle.json"
MD = S.ROOT / "SULLE.md"
FORMAT = 2   # raise when data/sulle.json changes shape: the next pass then rebuilds the whole list
SEGMENT = ["segment:men", "segment:unisex"]
WAIST = "metadata.measurement.waistInCm"
LEATHER = {"nahka", "aito nahka", "lampaannahka", "vuohennahka", "hevosennahka", "puhvelinnahka", "mokka", "mokkanahka",
           "shearling", "lampaanturkki"}


# ---------------------------------------------------------------- stock
def hype_of(guide: dict, brand: S.Brand) -> int:
    return int((guide.get(brand.name) or {}).get("hype") or 3)


def wanted_brands(su: dict, brands: list[S.Brand], guide: dict) -> list[S.Brand]:
    return [b for b in brands if b.tier in su["tiers"] and (b.tier != "C" or hype_of(guide, b) >= int(su.get("c_hype", 3)))]


def size_codes(sp, values: list[str], rules: dict) -> list[str]:
    """Sellpy's live size codes that fit jp (SHOES-EU-44.67, MEN-INT-L/XL...), so the size filter runs on their side."""
    codes: set[str] = set()
    for r in sp.queries([{"query": "", "hitsPerPage": 0, "facets": ["sizes"], "maxValuesPerFacet": 1000,
                          "facetFilters": [SEGMENT, [f"{S.BRAND_ATTR}:{v}" for v in values[i:i + S.CHUNK]]]}
                         for i in range(0, len(values), S.CHUNK)]):
        codes |= set((r.get("facets") or {}).get("sizes") or {})
    known = {c for c in codes if len(c.split("-", 2)) == 3 and "-".join(c.split("-", 2)[:2]).lower() in rules}
    return sorted(c for c in known if S.size_fits(c, rules))


def fetch(sp, values: list[str], codes: list[str], cfg: dict, since: int = 0) -> list[dict]:
    """In-budget men's/unisex items: label size fits, or the measured waist does (whatever the label says)."""
    su, rules = cfg["sulle"], cfg["settings"].get("sizes") or {}
    pa = f"{sp.price_attr}.amount"
    keep = ["objectID", "metadata", sp.price_attr, "categories", "images", "keywords", "style", "isReserved", "isForSale",
            "saleStartedAt", f"firstOfferedAt_{sp.market.upper()}", "favouriteCount", "segment"]
    lo, hi = int(float(su.get("min_price", 0)) * 100), int(float(su["budget"]) * 100) + 1
    recent = [f"saleStartedAt>={since * 1000}"] if since else []
    pending = []
    for i in range(0, len(values), S.CHUNK):
        vals = [f"{S.BRAND_ATTR}:{v}" for v in values[i:i + S.CHUNK]]
        if codes:
            pending.append(([SEGMENT, vals, [f"sizes:{c}" for c in codes]], recent, lo, hi))
        if rules.get("waist-cm"):
            a, b = rules["waist-cm"]
            pending.append(([SEGMENT, vals], recent + [f"{WAIST}>={a}", f"{WAIST}<={b}"], lo, hi))
    hits: dict[str, dict] = {}
    while pending:
        batch, pending = pending[:5], pending[5:]
        res = sp.queries([{"query": "", "hitsPerPage": 1000, "facetFilters": ff,
                           "numericFilters": nf + [f"{pa}>={a}", f"{pa}<{b}"], "attributesToRetrieve": keep,
                           "attributesToHighlight": [], "attributesToSnippet": []} for ff, nf, a, b in batch])
        for (ff, nf, a, b), r in zip(batch, res):
            if r.get("nbHits", 0) > 1000 and b - a > 50:   # a query returns at most 1000 hits: halve the price band
                mid = (a + b) // 2
                pending += [(ff, nf, a, mid), (ff, nf, mid, b)]
            else:
                hits.update({str(h["objectID"]): h for h in r.get("hits", [])})
        time.sleep(0.3)
    return list(hits.values())


# ---------------------------------------------------------------- score
def piece(hit: dict) -> str:
    """Item type. The sniper's word-based category is too coarse here ("neuletakit" would make a hoodie a jacket)."""
    t = S.norm(S.first_str(S.dig(hit, "metadata.type")))
    cats = S.norm(" ".join(S.flatten_text(hit.get("categories") or {})))
    leather = any(S.norm(m) in LEATHER for m in S.flatten_text([S.dig(hit, "metadata.material")]))

    def has(*ws):
        return any(w in t for w in ws)
    if S.has_word(cats, "kengat"):
        return "sandaalit" if has("sandaal", "slip ins", "varvas") else "saappaat" if has("saapp", "nilkkur", "maihar", "boots") else "kengät"
    if has("laukku", "reppu", "kassi"):
        return "laukku"
    if has("huppari", "college"):
        return "huppari"
    if has("neule", "villapaita", "slipoveri", "poolopaita", "pullover"):
        return "neule"
    if has("bleiseri", "smokki") or t == "puku":
        return "bleiseri"
    if has("shorts"):
        return "shortsit"
    if has("housut", "farkut", "leggings"):
        return "nahkahousut" if leather else "housut"
    if has("liivi"):
        return "liivi"
    if has("t paita", "pikee", "toppi", "urheilupaita"):
        return "t-paita"
    if has("takki", "parka", "anorakki", "trenssi", "viitta") or "takit ja ulkoilutakit" in cats:
        return "nahkatakki" if leather else "takki"
    return "kauluspaita" if has("paita", "pusero") else "muu"


def normal_fav(age_days: float, price: float) -> float:
    """Usual log(1+♥) offset for an item this old and this expensive (27 550 men's items in jp's size, 30.12.2026)."""
    age = -0.4 if age_days < 22 else min(0.8, -0.4 + 0.33 * math.log2(age_days / 22))
    return age + 0.22 * math.log2(max(price, 5.0) / 22)


def age_days(hit: dict) -> float:
    ts = next((v for k, v in hit.items() if k.startswith("firstOfferedAt_") and v), None) or hit.get("saleStartedAt") or 0
    return max(0.5, (S.now_ts() - ts / 1000) / 86400) if ts else 30.0


def excess_fav(hit: dict, price: float) -> float:
    return math.log1p(hit.get("favouriteCount") or 0) - normal_fav(age_days(hit), price)


def brand_stats(rows: list[tuple]) -> dict:
    """{brand: [items in jp's size, usual ♥ level]}; the level leans on the overall mean when there are few items."""
    g = collections.defaultdict(list)
    for hit, f, _ in rows:
        g[f.brand].append(excess_fav(hit, f.price))
    return {b: [len(v), round((sum(v) + 1.35 * 4) / (len(v) + 4), 3)] for b, v in g.items()}


def learn(posted: dict) -> dict:
    """{feature: [likes, dislikes]} from the alerts jp has reacted to."""
    taste: dict[str, list[int]] = {}
    for p in posted.values():
        for x in p.get("f") or [] if p.get("v") else []:
            taste.setdefault(x, [0, 0])[0 if p["v"] > 0 else 1] += 1
    return taste


def features(brand: str, kind: str, words: list[str]) -> list[str]:
    return [f"merkki:{brand}", f"tyyppi:{kind}"] + [f"sana:{w}" for w in words[:6]]


def taste_points(feats: list[str], taste: dict) -> tuple[float, list[str]]:
    """−10…+10. One vote moves a feature by about a point, repeated votes by two."""
    def pull(x):
        up, down = taste.get(x) or (0, 0)
        return 3.0 * (up - down) / (up + down + 2)
    got = {x: pull(x) for x in feats if x in taste}
    words = sum(v for x, v in got.items() if x.startswith("sana:"))
    total = max(-5.0, min(5.0, words)) + sum(v for x, v in got.items() if not x.startswith("sana:"))
    names = [x.split(":", 1)[1] for x, v in sorted(got.items(), key=lambda kv: -abs(kv[1])) if v * total > 0]
    return max(-10.0, min(10.0, total)), names[:3]


def rate(hit: dict, f: S.Find, brand: S.Brand, hype: int, su: dict, stats: dict,
         taste: dict | None = None) -> tuple[float, str, list[str], list[str]]:
    """(0–100 points, item type, reasons in Finnish, features to learn from)"""
    md, why = hit.get("metadata") or {}, []
    kind = piece(hit)
    pts = float(su["tiers"][brand.tier]) + (hype - 3) * 3 + float((su.get("pieces") or {}).get(kind, 3))
    why.append(f"taso {brand.tier}, hype {hype}/5")

    text = S.norm(" ".join(S.flatten_text([{k: v for k, v in md.items() if k not in ("defects", "brand", "size")},
                                          hit.get("keywords"), hit.get("style")])))
    found, d = [], 0
    for p, words in (su.get("words") or {}).items():
        for w in words:
            if S.has_word(text, w):
                d += int(p)
                found.append(w)
    if md.get("countryOfOrigin") == "JP" and not any("japan" in w for w in found):
        d += 4
        found.append("Made in Japan")
    pts += min(d, 20)
    if found:
        why.append("erikoista: " + ", ".join(found[:5]))
    dull = [w for w in su.get("boring") or [] if S.has_word(text, w)]
    pts -= min(9, 3 * len(dull)) + (4 if not found and S.norm(S.first_str(md.get("pattern"))) == "yksivarinen" else 0)

    n, level = stats.get(brand.name) or [1, 1.35]
    z = max(-1.0, min(2.0, excess_fav(hit, f.price) - level))
    if age_days(hit) < 3:
        z = max(z, 0.0)   # nobody has had time to like it yet: that says nothing about the piece
    pts += 7 * z
    fav = hit.get("favouriteCount") or 0
    if fav >= 5 and z >= 0.4:
        why.append(f"kysytty: {fav} ♥, noin {math.exp(z):.1f}× merkin tavallinen taso")
    rare = 8 if n <= 3 else 6 if n <= 10 else 3 if n <= 30 else 0 if n <= 100 else -4 if n <= 300 else -8
    pts += rare
    if rare >= 6:
        why.append(f"harvinainen: {n} kpl sun koossa ja budjetissa koko Sellpyssä")

    ratio = f.value / f.price if f.price else 0
    pts += 7 if ratio >= 3 else 5 if ratio >= 2 else 2 if ratio >= 1.2 else 0 if ratio >= 0.7 else -6 if ratio >= 0.4 else -12
    if ratio >= 1.5:
        why.append(f"hinta {1 / ratio:.0%} arviosta (~{f.value} €)")
    elif ratio < 0.7:
        why.append(f"hintava: arvio vain ~{f.value} €")
    if brand.name in (su.get("fake_trap") or []) and ratio > 2:
        pts -= 15
        why.append("⚠️ epäilyttävän halpa paljon väärennetylle merkille, tarkista lappukuvat")

    pts += {"uusi": 3, "erittain hyva": 2, "hyvaksyttava": -4, "huono": -25}.get(S.norm(f.condition), 0)
    if md.get("sizeEstimated"):
        pts -= 2
        why.append("koko on Sellpyn arvio, katso lappu kuvista")
    note = next((r for r in f.reasons if r.startswith("🩹")), "")
    if note:
        pts -= min(6, 2 * (note.count(",") + 1))
        why.append(note)
    feats = features(brand.name, kind, found)
    liked, names = taste_points(feats, taste or {})
    pts += liked
    if abs(liked) >= 1:
        why.append(("👍 sun makua: " if liked > 0 else "👎 ei sun makua: ") + ", ".join(names))
    return round(max(0.0, min(100.0, pts)), 1), kind, why, feats


# ---------------------------------------------------------------- sets for the whole budget
SLOT = {"nahkatakki": "takki", "takki": "takki", "bleiseri": "takki", "liivi": "yläosa", "neule": "yläosa", "huppari": "yläosa",
        "kauluspaita": "yläosa", "t-paita": "yläosa", "housut": "alaosa", "nahkahousut": "alaosa", "kengät": "kengät",
        "saappaat": "kengät", "sandaalit": "kengät"}


def combos(items: list[dict], money: float) -> list[dict]:
    """The best outfits that fit the money: 0–1 jacket, 0–2 tops, 0–1 trousers, 0–1 shoes.
    Best overall, then the best one built around a jacket, trousers and shoes."""
    by = collections.defaultdict(list)
    for d in items:
        slot = SLOT.get(d["kind"])
        if slot and d["price"] <= money and len(by[slot]) < 9:
            by[slot].append(d)
    tops = [()] + [(a,) for a in by["yläosa"]] + [c for c in itertools.combinations(by["yläosa"], 2) if c[0]["brand"] != c[1]["brand"]]
    one = {s: [()] + [(a,) for a in by[s]] for s in ("takki", "alaosa", "kengät")}
    sets = []
    for c in itertools.product(one["takki"], tops, one["alaosa"], one["kengät"]):
        got = [d for part in c for d in part]
        total = sum(d["price"] for d in got)
        if 2 <= len(got) and total <= money:
            sets.append((sum(max(0.0, d["cool"] - 45) for d in got), -total, got))
    sets.sort(key=lambda x: (-x[0], -x[1]))
    out, used = [], []
    for need in (None, "takki", "alaosa", "kengät"):
        for pts, neg, got in sets:
            ids = {d["id"] for d in got}
            if (need is None or any(SLOT[d["kind"]] == need for d in got)) and all(len(ids & u) <= 1 for u in used):
                used.append(ids)
                out.append({"total": round(-neg, 2), "items": got})
                break
    return out


# ---------------------------------------------------------------- output
def write_md(js: dict, cfg: dict):
    su, items = cfg["sulle"], js["items"]
    money = float(su["budget"]) - float(su.get("ship", 0))
    t = datetime.fromtimestamp(js["full_ts"], timezone.utc).strftime("%d.%m.%Y %H:%M")
    md = ["# 🎯 Sulle: kovimmat piecet sun koossa", "",
          f"Päivitetty {t} UTC. Sellpyn miesten ja unisex-tuotteet sun koossa, enintään {su['budget']:g} €. "
          "Pisteet mittaavat, kuinka erikoinen piece on (merkki, malli, kysyntä, harvinaisuus, kunto), ei jälleenmyyntikatetta. "
          "Katso aina lappukuvat ja mitat ennen ostoa. Painot: `config.yaml` → `sulle`.", ""]
    sets = combos(items, money)
    if sets:
        md += [f"## 💼 Paketit, jotka mahtuvat {su['budget']:g} euroon", ""]
        for c in sets:
            md.append(f"- **{c['total']:.0f} €** + toimitus: " + " · ".join(
                f"[{d['raw_brand']} {d['type'].lower()}]({d['link']}) {d['price']:.0f} €" for d in c["items"]))
        md.append("")
    md += ["## Lista", "", "| | Piece | Hinta | 🎯 | Miksi |", "|---|---|---|---|---|"]
    for d in items:
        md.append(f"| <a href=\"{d['link']}\"><img src=\"{d['image']}\" width=\"110\"></a> | **[{d['raw_brand']}]({d['link']})**<br>"
                  f"{d['type']}{' · ' + d['model'] if d.get('model') else ''}<br>{d['size']} · {d['condition']} | **{d['price']:.0f} €** | "
                  f"**{d['cool']:.0f}** | {'<br>'.join(w.replace('|', '/') for w in d['why'])} |")
    MD.write_text("\n".join(md) + "\n", encoding="utf-8")


def nice_size(code: str) -> str:
    """MEN-INT-L → L, SHOES-EU-44 → EU 44, PANTS-INCH-36 (96 cm) → W36 (96 cm)"""
    kind, _, rest = (code or "").partition("-")
    system, _, val = rest.partition("-")
    if not val:
        return "" if (code or "-") == "-" else code
    return f"W{val}" if kind == "PANTS" and system == "INCH" else val if system == "INT" else f"EU {val}" if system.startswith("EU") else f"{system} {val}"


def alert_md(d: dict) -> str:
    """One piece per comment: the phone shows the first line, and a reaction means exactly this piece."""
    name = " ".join(x for x in (d["raw_brand"], d.get("model") or d["type"]) if x)
    size = nice_size(d["size"])
    return (f"### 🎯 {name} · {d['price']:.0f} €{' · ' + size if size else ''}\n\n"
            f"<a href=\"{d['link']}\"><img src=\"{d['image']}\" width=\"260\"></a>\n\n"
            f"**[{d['raw_brand']} {d['type'].lower()}]({d['link']})** · {d['condition']} · **{d['cool']:.0f}/100**\n\n"
            + "\n".join(f"- {w}" for w in d["why"])
            + f"\n\n👍 tai 👎 tähän kommenttiin opettaa skannerille sun makua. [Kaikki kovimmat]({S.LISTS}SULLE.md) · [Atlas]({S.ATLAS}#sulle)")


def notify(cfg: dict, new: list[dict]) -> dict:
    """Posts the alerts → {comment id: what to learn from a reaction to it}"""
    gh = S.GitHubNotifier(cfg["settings"].get("notify_issue_title", "🦅 Löydöt"), S.load_json(S.STATE_FILE, {}))
    out = {}
    for d in new:
        cid = gh.comment(alert_md(d))
        if cid:
            out[str(cid)] = {"id": d["id"], "f": d["feats"], "ts": S.now_ts()}
        time.sleep(1)
    return out


def read_votes(cfg: dict, posted: dict) -> dict:
    """Updates each posted alert with jp's reaction; forgets unanswered alerts after 60 days, keeps the answers."""
    su = cfg["sulle"]
    users = {str(u).lower() for u in su.get("taste_users") or []}
    if posted and users:
        gh = S.GitHubNotifier(cfg["settings"].get("notify_issue_title", "🦅 Löydöt"), S.load_json(S.STATE_FILE, {}))
        try:
            votes = gh.votes(60, users) if gh.enabled else {}
        except Exception as e:   # learning is a bonus, never a reason to miss a piece
            S.log(f"sulle: reactions not read: {e!r}")
            votes = {}
        for cid, v in votes.items():
            if cid in posted:
                posted[cid]["v"] = v
    old = S.now_ts() - 60 * 86400
    return {c: p for c, p in posted.items() if p.get("v") or p.get("ts", 0) > old}


# ---------------------------------------------------------------- run
def run(cfg: dict) -> dict:
    su, st = cfg["sulle"], cfg["settings"]
    js, now = S.load_json(OUT, {}), S.now_ts()
    resolved = S.load_json(S.RESOLVED_FILE, None)
    if not resolved:
        S.log("sulle: no brand data yet (sniper.py discover makes it)")
        return js
    full = js.get("format") != FORMAT or js.get("brands_hash") != S.brands_hash() or now - js.get("full_ts", 0) >= float(su.get("every_minutes", 60)) * 60 - 120
    guide, brands = S.load_guide(), S.load_brands()
    matcher = S.BrandMatcher(brands)
    names = {b.name for b in wanted_brands(su, brands, guide)}
    values = [v for n, b in resolved["brands"].items() if n in names for v in b.get("values") or []]
    sp = S.Sellpy(st.get("market", "fi"), dict(S.load_json(S.STATE_FILE, {})))
    codes = size_codes(sp, values, st.get("sizes") or {}) if full or not js.get("codes") else js["codes"]
    hits = fetch(sp, values, codes, cfg, since=0 if full else js["full_ts"] - 600)

    # same exclusions, sizes, defects and value estimates as the sniper, but no price thresholds
    relaxed = {**cfg, "settings": {**st, "min_score": 0, "rare_min_score": 0, "tier_min_score": {}, "sellpy_median_factor": 1e9}}
    ev = S.Evaluator(relaxed, matcher, resolved, st.get("market", "fi"))
    skip = {S.norm(x) for x in su.get("skip_types") or []}
    rows = []
    for h in hits:
        if S.norm(S.first_str(S.dig(h, "metadata.type"))) in skip:
            continue
        f = ev.evaluate(h, sp)
        b = f and matcher.by_name.get(f.brand)
        if b and b.name in names and b.name not in ev.collisions:
            rows.append((h, f, b))
    stats = brand_stats(rows) if full else js.get("stats") or {}
    posted = read_votes(cfg, dict(js.get("posted") or {})) if full else dict(js.get("posted") or {})
    taste = learn(posted)
    scored = []
    for h, f, b in rows:
        cool, kind, why, feats = rate(h, f, b, hype_of(guide, b), su, stats, taste)
        scored.append({"id": f.id, "cool": cool, "kind": kind, "brand": f.brand, "raw_brand": S.first_str(S.dig(h, S.BRAND_ATTR)),
                       "type": S.first_str(S.dig(h, "metadata.type")) or kind, "model": S.first_str(S.dig(h, "metadata.model")),
                       "price": f.price, "value": f.value, "size": f.size, "condition": f.condition, "fav": h.get("favouriteCount") or 0,
                       "link": f.link, "image": f.image, "why": why, "feats": feats, "ts": now})
    if not full:
        got = {d["id"] for d in scored}
        scored += [d for d in js.get("items", []) if d["id"] not in got]
    scored.sort(key=lambda d: (-d["cool"], d["price"]))
    count, top = collections.Counter(), []
    for d in scored:
        count[d["brand"]] += 1
        if count[d["brand"]] <= int(su.get("per_brand", 4)):
            top.append(d)
    top = top[:int(su.get("list_size", 60))]

    # alert once per piece, again only after a clear price drop (≥ 10 %)
    first, sent = "sent" not in js, dict(js.get("sent") or {})
    good = [d for d in top if d["cool"] >= float(su.get("alert_score", 62))]
    new = [d for d in good if d["id"] not in sent or d["price"] <= sent[d["id"]][0] * 0.9]
    left = int(su.get("max_alerts_day", 12)) - sum(1 for _, ts in sent.values() if ts > now - 86400)
    post = new[:8] if first else new[:max(0, min(int(su.get("max_alerts", 5)), left))]
    if post:
        posted.update(notify(cfg, post) or {})
    for d in (good if first else post):   # the first list is a starting point, not a flood of old stock
        sent[d["id"]] = [d["price"], now if d in post else 0]
    if full or post:
        js = {"format": FORMAT, "generated": now, "full_ts": now if full else js["full_ts"], "brands_hash": S.brands_hash(), "codes": codes,
              "stats": stats, "sent": sent, "posted": posted, "taste": taste, "budget": su["budget"],
              "sets": [{"total": c["total"], "ids": [d["id"] for d in c["items"]]}
                       for c in combos(top, float(su["budget"]) - float(su.get("ship", 0)))], "items": top}
        S.save_json(OUT, js)
        write_md(js, cfg)
    S.log(f"sulle: {'full' if full else 'new only'}, {len(hits)} hits, {len(rows)} rated, {len(good)} ≥ alert score, {len(post)} posted")
    return js


if __name__ == "__main__":
    if (sys.argv[1] if len(sys.argv) > 1 else "run") != "run":
        print(__doc__)
        sys.exit(2)
    S.DATA.mkdir(exist_ok=True)
    run(S.load_yaml("config.yaml"))
