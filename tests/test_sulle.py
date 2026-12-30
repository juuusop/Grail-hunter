"""Offline tests: 🎯 Sulle (sulle.py) and the scanner rules it leans on.  Run: python -m pytest tests -q"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sniper as S  # noqa: E402
import sulle  # noqa: E402

DAY = 86400_000


def item(oid, brand, typ, eur, size="MEN-INT-L", cond="Hyvä", lvl="Vaatteet > Takit ja ulkoilutakit", kw=(), fav=0, days=30,
         flaws=(), **md):
    t = S.now_ts() * 1000 - days * DAY
    return {"objectID": oid, "segment": "men", "favouriteCount": fav, "keywords": list(kw), "style": [], "saleStartedAt": t,
            "firstOfferedAt_FI": t, "price_FI": {"amount": round(eur * 100)}, "isForSale": True, "isReserved": False,
            "images": [f"https://img.example/{oid}.jpg"], "categories": {"lvl0": ["Miehet"], "lvl2": [f"Miehet > {lvl}"]},
            "metadata": {"brand": brand, "type": typ, "size": size, "condition": cond,
                         "defects": [{"type": f, "location": "Edessä"} for f in flaws], **md}}


class Prices:
    price_attr, price = "price_FI", S.Sellpy.price


@pytest.fixture(scope="module")
def cfg():
    return S.load_yaml("config.yaml")


@pytest.fixture
def ev(cfg):
    return S.Evaluator(cfg, S.BrandMatcher(S.load_brands()), {}, "fi")


SHOES, PANTS = "Kengät > Tennarit", "Vaatteet > Housut ja farkut"


def test_flaw_is_a_warning_on_good_brands_and_a_veto_on_basics(ev):
    ok = ev.evaluate(item("a", "Raf Simons", "Lenkkarit", 42, "SHOES-EU-45", lvl=SHOES), Prices())
    holed = ev.evaluate(item("b", "Raf Simons", "Lenkkarit", 42, "SHOES-EU-45", lvl=SHOES, flaws=["Reikä"]), Prices())
    assert holed and holed.value < ok.value and "🩹 reikä (edessä)" in holed.reasons
    assert ev.evaluate(item("c", "Filippa K", "Takki", 11, flaws=["Pieni reikä"]), Prices()) is None and ev.drop == "vika"
    assert ev.evaluate(item("d", "Filippa K", "Takki", 11, flaws=["Vähän likainen"]), Prices())


def test_measured_waist_beats_the_label(cfg):
    rules = cfg["settings"]["sizes"]

    def size(label, cm=None, kw=()):
        md = {"measurement": {"waistInCm": cm}} if cm else {}
        return S.measured_size(item("p", "Prada", "Housut", 50, label, lvl=PANTS, kw=kw, **md), label)
    assert size("PANTS-INCH-34", 96) == "PANTS-INCH-34 (96 cm)" and S.size_fits(size("PANTS-INCH-34", 96), rules)
    assert not S.size_fits(size("PANTS-INCH-36", 90), rules) and S.size_fits(size("PANTS-INCH-36"), rules)
    assert S.size_fits(size("MEN-INT-M", 84, ["joustava vyötärö"]), rules) and not S.size_fits(size("MEN-INT-M", 84), rules)
    jacket = item("j", "Prada", "Takki", 50, "MEN-INT-S", measurement={"waistInCm": 100})
    assert S.measured_size(jacket, "MEN-INT-S") == "MEN-INT-S"   # only trousers are judged by the waist


def test_collabs_find_the_designer_at_collab_value(ev):
    m = ev.matcher
    assert m.match("Adidas x Raf Simons").name == "Raf Simons" and m.match("Nike X Acronym").name == "Acronym"
    assert m.match("Iittala x Issey Miyake") is None and m.match("Uniqlo x JW Anderson") is None
    f = ev.evaluate(item("n", "Nike X Acronym", "Lenkkarit", 20, "SHOES-EU-43", lvl=SHOES, kw=["blazer low"]), Prices())
    assert f.value <= 60          # Acronym's own jackets are worth 600 €, this sneaker is not
    f = ev.evaluate(item("o", "Converse x Off-White", "Lenkkarit", 15, "SHOES-EU-44", lvl=SHOES), Prices())
    assert "yhteistyö: converse ×0.3" in f.reasons
    f = ev.evaluate(item("q", "Nike x Off-White", "Lenkkarit", 60, "SHOES-EU-44", lvl=SHOES), Prices())
    assert f.value > 120 and not any(r.startswith("yhteistyö") for r in f.reasons)   # a model price beats the multiplier


def test_namesakes_and_style_words(ev):
    boots = item("u", "Undercover", "Nauhalliset saappaat", 60, "SHOES-EU-45", lvl="Kengät > Saappaat", countryOfOrigin="GB")
    assert ev.evaluate(boots, Prices()) is None and ev.drop == "nimitörmäys"
    assert ev.evaluate(item("v", "Undercover", "Takki", 60, countryOfOrigin="JP"), Prices())
    field = item("w", "Engineered Garments", "Takki", 40, kw=["military inspired"])
    assert ev.evaluate(field, Prices())
    ev.buy_source = "tori"        # in a private seller's free text "inspired" means a copy
    assert ev.evaluate(field, Prices()) is None


def rated(cfg, hits):
    guide, brands = S.load_guide(), S.load_brands()
    relaxed = {**cfg, "settings": {**cfg["settings"], "min_score": 0, "rare_min_score": 0, "tier_min_score": {}, "sellpy_median_factor": 1e9}}
    ev = S.Evaluator(relaxed, S.BrandMatcher(brands), {}, "fi")
    rows = [(h, f, ev.matcher.by_name[f.brand]) for h in hits for f in [ev.evaluate(h, Prices())]]
    stats = sulle.brand_stats(rows)
    return {f.id: sulle.rate(h, f, b, sulle.hype_of(guide, b), cfg["sulle"], stats) for h, f, b in rows}


def test_special_pieces_beat_plain_luxury(cfg):
    r = rated(cfg, [
        item("biker", "BLK DNM", "Biker takki", 90, fav=24, days=69, material=["Nahka"], kw=["asymmetrinen", "moottoripyörätakki"]),
        item("plain", "Moncler", "Neulepaita", 146, fav=18, days=69, lvl="Vaatteet > Villapaidat ja neuletakit", pattern="Yksivärinen"),
        item("fake", "Denim Tears", "Huppari", 30, fav=12, days=30, lvl="Vaatteet > Collegepaidat ja hupparit", kw=["oversize"]),
        item("fresh", "Needles", "Olohousut", 58, days=1, lvl=PANTS, kw=["velour"], countryOfOrigin="JP")])
    assert r["biker"][1] == "nahkatakki" and r["biker"][0] > r["plain"][0] + 10
    assert any("epäilyttävän halpa" in w for w in r["fake"][2]) and r["fake"][0] < 50
    assert r["fresh"][0] > r["plain"][0]         # a day-old listing is not punished for having no likes yet


def test_combos_fit_money_and_slots():
    def d(i, kind, price, cool, brand=None):
        return {"id": i, "kind": kind, "price": price, "cool": cool, "brand": brand or i}
    items = [d("j1", "nahkatakki", 90, 80), d("j2", "takki", 60, 60), d("p1", "housut", 58, 71), d("p2", "nahkahousut", 140, 90),
             d("s1", "kengät", 31, 77), d("t1", "neule", 19, 55), d("t2", "huppari", 32, 62), d("t3", "neule", 20, 61, "t2")]
    sets = sulle.combos(items, 144)
    assert sets and all(c["total"] <= 144 and len(c["items"]) >= 2 for c in sets)
    for c in sets:
        slots = [sulle.SLOT[x["kind"]] for x in c["items"]]
        assert slots.count("takki") <= 1 and slots.count("alaosa") <= 1 and slots.count("kengät") <= 1 and slots.count("yläosa") <= 2


def test_run_alerts_once_and_again_after_a_price_drop(tmp_path, monkeypatch, cfg):
    stock = [item("biker", "BLK DNM", "Biker takki", 90, fav=24, days=69, material=["Nahka"], kw=["asymmetrinen", "biker", "edgy"]),
             item("dull", "Moncler", "Neulepaita", 146, days=69, lvl="Vaatteet > Villapaidat ja neuletakit", pattern="Yksivärinen"),
             item("tote", "Rick Owens", "Kangaslaukku", 48, "NO SIZE", lvl="Asusteet > Laukut")]

    class Fake(Prices):
        market = "fi"

        def __init__(self, market, state):
            pass

        def queries(self, reqs):
            out = []
            for r in reqs:
                since = max([int(x.split(">=")[1]) for x in r.get("numericFilters", []) if x.startswith("saleStartedAt")] or [0])
                hs = [h for h in stock if h["saleStartedAt"] >= since]
                out.append({"hits": hs if r["hitsPerPage"] else [], "nbHits": len(hs), "facets": {"sizes": {"MEN-INT-L": 2, "MEN-INT-S": 9}}})
            return out
    posts = []
    monkeypatch.setattr(sulle, "OUT", tmp_path / "sulle.json")
    monkeypatch.setattr(sulle, "MD", tmp_path / "SULLE.md")
    monkeypatch.setattr(S, "RESOLVED_FILE", tmp_path / "resolved.json")
    monkeypatch.setattr(S, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(S, "Sellpy", Fake)
    monkeypatch.setattr(sulle.time, "sleep", lambda s: None)
    monkeypatch.setattr(sulle, "notify", lambda cfg, new: posts.append([d["id"] for d in new]) or
                        {f"c{len(posts)}": {"id": d["id"], "f": d["feats"], "ts": S.now_ts()} for d in new})
    S.save_json(S.RESOLVED_FILE, {"brands": {b: {"values": [b], "count": 10} for b in ("BLK DNM", "Moncler", "Rick Owens")}})

    js = sulle.run(cfg)
    assert posts == [["biker"]] and js["codes"] == ["MEN-INT-L"]
    assert [d["id"] for d in js["items"]] == ["biker", "dull"]        # tote bags are not pieces
    text = (tmp_path / "SULLE.md").read_text(encoding="utf-8")
    assert "BLK DNM" in text and "https://www.sellpy.fi/item/biker" in text

    sulle.run(cfg)                                                    # nothing changed → silence
    assert len(posts) == 1
    stock[0]["price_FI"]["amount"], stock[0]["saleStartedAt"] = 7900, S.now_ts() * 1000   # Sellpy cut the price 12 %
    js = sulle.run(cfg)
    assert posts[1:] == [["biker"]] and js["items"][0]["price"] == 79 and len(js["items"]) == 2
    assert set(js["posted"]) == {"c1", "c2"} and js["taste"] == {}       # no reactions yet: points stay neutral
    assert json.loads((tmp_path / "sulle.json").read_text(encoding="utf-8"))["sent"]["biker"][0] == 79


def test_reactions_teach_the_taste(cfg):
    velour = item("p", "Needles", "Olohousut", 58, fav=20, lvl=PANTS, kw=["velour"], countryOfOrigin="JP")
    biker = item("b", "BLK DNM", "Biker takki", 90, fav=20, material=["Nahka"], kw=["asymmetrinen"])
    guide, brands = S.load_guide(), {b.name: b for b in S.load_brands()}
    relaxed = {**cfg, "settings": {**cfg["settings"], "min_score": 0, "rare_min_score": 0, "tier_min_score": {}, "sellpy_median_factor": 1e9}}
    ev = S.Evaluator(relaxed, S.BrandMatcher(list(brands.values())), {}, "fi")

    def points(h, taste):
        f = ev.evaluate(h, Prices())
        return sulle.rate(h, f, brands[f.brand], sulle.hype_of(guide, brands[f.brand]), cfg["sulle"], {}, taste)
    base, _, _, feats = points(velour, {})
    assert "merkki:Needles" in feats and "tyyppi:housut" in feats and "sana:velour" in feats
    posted = {"1": {"id": "p", "f": feats, "v": 1}, "2": {"id": "x", "f": ["merkki:BLK DNM", "tyyppi:nahkatakki"], "v": -1},
              "3": {"id": "y", "f": feats}}                              # 3 has no reaction → teaches nothing
    taste = sulle.learn(posted)
    assert taste["merkki:Needles"] == [1, 0] and taste["merkki:BLK DNM"] == [0, 1]
    liked, disliked = points(velour, taste), points(biker, taste)
    assert base + 2 < liked[0] <= base + 10 and any(w.startswith("👍 sun makua") for w in liked[2])
    assert disliked[0] < points(biker, {})[0] and any(w.startswith("👎 ei sun makua") for w in disliked[2])
    many = sulle.learn({str(n): {"f": feats, "v": 1} for n in range(50)})
    assert points(velour, many)[0] <= min(100, base + 10)                # never more than ±10


def test_only_jps_reactions_count(monkeypatch):
    class R:
        def __init__(self, js):
            self.js, self.ok = js, True

        def json(self):
            return self.js

    class Web:
        headers = {}

        def get(self, url, params=None):
            if url.endswith("/reactions"):
                return R({"11": [{"content": "+1", "user": {"login": "JPjpjpjp485"}}, {"content": "-1", "user": {"login": "stranger"}}],
                          "12": [{"content": "-1", "user": {"login": "stranger"}}]}[url.split("/")[-2]])
            return R([{"id": 11, "reactions": {"total_count": 2}}, {"id": 12, "reactions": {"total_count": 1}},
                      {"id": 13, "reactions": {"total_count": 0}}])
    gh = S.GitHubNotifier("t", {"issue": 1})
    gh.token, gh.repo, gh.s = "x", "o/r", Web()
    assert gh.votes(60, {"jpjpjpjp485"}) == {"11": 1}


def test_alert_starts_with_what_the_phone_shows():
    d = {"raw_brand": "Needles", "type": "Olohousut", "model": "Track Pant", "price": 58.0, "size": "PANTS-INCH-36 (96 cm)", "condition": "Hyvä",
         "cool": 71.2, "link": "https://www.sellpy.fi/item/x", "image": "https://img.example/x.jpg", "why": ["taso B, hype 4/5"]}
    text = sulle.alert_md(d)
    assert text.startswith("### 🎯 Needles Track Pant · 58 € · W36 (96 cm)") and "👍" in text and "SULLE.md" in text and S.ATLAS in text
    assert [sulle.nice_size(x) for x in ("MEN-INT-L", "SHOES-EU-44", "MEN-EU_COLLAR-42", "-", "")] == ["L", "EU 44", "EU 42", "", ""]
