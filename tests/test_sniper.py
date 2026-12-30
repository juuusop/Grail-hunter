"""Offline tests: fake Algolia responses, no network.  Run: python -m pytest tests -q"""
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sniper  # noqa: E402


def hit(oid, brand, title, eur, cond="Hyvä", size="M", lvl1="Takit"):
    return {"objectID": oid, "metadata": {"brand": brand, "type": title, "condition": cond, "size": size}, "title": title, "price_FI": {"amount": int(eur * 100), "currency": "EUR"},
            "condition": cond, "size": size, "categories": {"lvl0": "Miehet", "lvl1": lvl1},
            "images": [f"https://img.example/{oid}.jpg"]}


CATALOG = [
    hit("a1", "Rick Owens", "Rick Owens nahkatakki", 120, lvl1="Takit"),
    hit("a2", "Rick Owens DRKSHDW", "DRKSHDW t-paita", 60, lvl1="T-paidat"),
    hit("a3", "Guidi", "Guidi 788z saappaat", 180, lvl1="Kengät"),
    hit("a4", "Patagonia", "Patagonia fleece takki", 70),
    hit("a5", "Comme des Garçons Homme Plus", "CDG Homme Plus bleiseri AW04", 290),
    hit("a6", "Okänt märke", "Musta nahkatakki, Rick Owens tyylinen", 40),
    hit("a7", "Tuntematon", "Maison Margiela tabi saappaat", 60, lvl1="Kengät"),
    hit("a8", "Maison Margiela", "Margiela x H&M takki", 40),
    hit("a9", "Carol Christian Poell", "CCP housut", 500, lvl1="Housut"),
    hit("b1", "Laura Guidi", "Laura Guidi mekko", 6, lvl1="Mekot"),
    hit("b2", "Tabi International", "Tabi takki", 4),
]


class FakeSellpy:
    def __init__(self, market, state):
        self.market, self.state = market, state
        self.price_attr, self.index = "price_FI", "prod_marketItem_fi_saleStartedAt_desc"
        state["creds"] = {"app_id": "X", "key": "k", "index": self.index, "ts": 0}

    price = sniper.Sellpy.price

    def queries(self, reqs):
        out = []
        for r in reqs:
            q = sniper.norm(r.get("query", ""))
            ff = [v.split(":", 1)[1] for grp in r.get("facetFilters", []) for v in grp if v.startswith("metadata.brand:")]
            hs = [h for h in CATALOG if (not ff or h["metadata"]["brand"] in ff)
                  and (not q or q in sniper.norm(json.dumps(h, ensure_ascii=False)))]
            facets = {}
            for h in hs:
                b = h["metadata"]["brand"]
                facets[b] = facets.get(b, 0) + 1
            out.append({"hits": hs[: r.get("hitsPerPage", 20)] if r.get("hitsPerPage", 20) else [],
                        "nbHits": len(hs), "nbPages": 1, "facets": {"metadata.brand": facets}})
        return out


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[1]
    for f in ("brands.yaml", "config.yaml"):
        shutil.copy(root / f, tmp_path / f)
    monkeypatch.setattr(sniper, "ROOT", tmp_path)
    monkeypatch.setattr(sniper, "DATA", tmp_path / "data")
    monkeypatch.setattr(sniper, "STATE_FILE", tmp_path / "data/state.json")
    monkeypatch.setattr(sniper, "RESOLVED_FILE", tmp_path / "data/brands_resolved.json")
    monkeypatch.setattr(sniper, "FINDS_FILE", tmp_path / "data/finds.json")
    monkeypatch.setattr(sniper, "FINDS_MD", tmp_path / "FINDS.md")
    monkeypatch.setattr(sniper, "REPORT_MD", tmp_path / "data/BRAND_REPORT.md")
    monkeypatch.setattr(sniper, "Sellpy", FakeSellpy)
    monkeypatch.setattr(sniper.time, "sleep", lambda s: None)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    (tmp_path / "data").mkdir()
    return tmp_path


def test_matcher_longest_alias():
    m = sniper.BrandMatcher(sniper.load_brands())
    assert m.match("Comme des Garçons Homme Plus").name == "Comme des Garçons Homme Plus"
    assert m.match("COMME DES GARCONS").name == "Comme des Garçons"
    assert m.match("Rick Owens DRKSHDW").name == "Rick Owens"
    assert m.match("Arc'teryx Veilance").name == "Arc'teryx Veilance"
    assert m.match("Arcteryx").name == "Arc'teryx"
    assert m.match("Number (N)ine").name == "Number (N)ine"
    assert m.match("Julius_7").name == "Julius_7" and m.match("Julius") is None and m.match("Julius Zöllner") is None
    assert m.match("Loewe Verlag") is None and m.match("Chloe Ting") is None
    assert m.match("Okänt märke") is None


def test_run_end_to_end(env):
    cfg = sniper.load_yaml("config.yaml")
    sniper.run(cfg)
    finds = {f["id"]: f for f in json.loads((env / "data/finds.json").read_text())}
    # Rick leather jacket at 120 €: value 320 * 2.0 * 0.9 * boosts → clear deal
    assert "a1" in finds and finds["a1"]["score"] >= 2
    assert "a3" in finds                       # Guidi 788z boots
    assert "a5" in finds and "HARVINAINEN" in finds["a5"]["label"] or finds["a5"]["score"] >= 2
    assert "a7" in finds and finds["a7"]["source"] == "haku"   # misattributed tabi
    assert "a6" not in finds                   # "-tyylinen" excluded
    assert "a8" not in finds                   # H&M collab excluded
    assert "a4" not in finds                   # Patagonia fleece at 70 € is not a deal
    assert "a9" in finds                       # CCP: rare brand, near value
    assert "b1" not in finds and "b2" not in finds   # hunt term only in brand name
    report = (env / "data/BRAND_REPORT.md").read_text()
    assert "Rick Owens" in report

    # second run: nothing new → no new finds; then a price drop → alert again
    n = len(json.loads((env / "data/finds.json").read_text()))
    sniper.run(cfg)
    assert len(json.loads((env / "data/finds.json").read_text())) == n
    CATALOG[0]["price_FI"]["amount"] = 9000
    st = json.loads((env / "data/state.json").read_text()); st["last_sweep"] = 0
    (env / "data/state.json").write_text(json.dumps(st))
    sniper.run(cfg)
    finds2 = json.loads((env / "data/finds.json").read_text())
    assert finds2[0]["id"] == "a1" and finds2[0]["old_price"] == 120
    assert "FINDS" not in "" and (env / "FINDS.md").read_text().count("a1") >= 1


def test_size_fits():
    rules = {"men-int": "L", "shoes-eu": [43, 45.5], "pants-inch": [35, 44]}
    assert sniper.size_fits("MEN-INT-XL", rules) and sniper.size_fits("MEN-INT-M/L", rules)
    assert not sniper.size_fits("MEN-INT-M", rules)
    assert sniper.size_fits("SHOES-EU-44.5", rules) and not sniper.size_fits("SHOES-EU-41", rules)
    assert not sniper.size_fits("PANTS-INCH-32", rules) and sniper.size_fits("PANTS-INCH-38", rules)
    assert sniper.size_fits("ONE SIZE", rules) and sniper.size_fits("-", rules) and sniper.size_fits("", rules)


def test_jp_category_mapping():
    import comps
    def it(*names):
        return {"categoryPath": [{"name": n} for n in names]}
    assert comps.jp_category(it("ファッション", "男性用", "レザージャケット")) == "nahkatakki"
    assert comps.jp_category(it("男性用", "Tシャツ、カットソー", "半袖")) == "t-paita"
    assert comps.jp_category(it("男性用", "長袖シャツ")) == "kauluspaita"
    assert comps.jp_category(it("男性用", "帽子", "ニット帽")) == "asuste"
    assert comps.jp_category(it("男性用", "スニーカー")) == "kengät"
    assert comps.jp_category(it("その他")) == "muu"
    items = [{"brandId": 1}] * 6 + [{"brandId": 2}] * 2
    assert len(comps.same_brand(items)) == 6


def test_title_size_finnish_shoes_and_small_tops():
    import markets_eu
    assert markets_eu.title_size("Maison Margiela tennarit koko 45") == "SHOES-EU-45"
    assert markets_eu.title_size("Puma Hussein Chalayan tunn jacka storlek XS 34") == "MEN-INT-XS"
    assert not sniper.size_fits(markets_eu.title_size("Nike Blazer Low Acronym str. 37"), {"shoes-eu": [43, 45]})


def test_brand_style_words_do_not_set_category():
    import yaml
    cfg = yaml.safe_load(open(Path(__file__).parent.parent / "config.yaml", encoding="utf-8"))
    hit = {"objectID": "x", "title": "Maxi-mekko", "metadata": {"type": "Maxi-mekko"},
           "brandClassification": {"aestheticTone": "rock", "styles": ["coat"]}}
    text = sniper.norm(" ".join(sniper.flatten_text(hit, skip=("images", "objectID", "brandClassification", "brandGroups"))))
    assert not any(sniper.has_word(text, w) for c in cfg["categories"] if c["name"] == "takki" for w in c["words"])


def test_brand_guide_merges_into_brands():
    brands = {b.name: b for b in sniper.load_brands()}
    ro = brands["Rick Owens"]
    assert ro.tier == "A" and ro.fake == 3
    assert ro.boost["kiss"] == 1.3          # from brand_guide.yaml
    assert ro.boost["drkshdw"] == 0.6       # brands.yaml still wins / kept
    assert all(b.tier in "SABCD" and b.tier for b in brands.values())


def test_deep_scan_brand_audit(env, monkeypatch):
    """scan.py deep tallies, per brand, how many listings it saw and why each was left out of the Atlas."""
    import scan
    monkeypatch.setattr(scan.S, "Sellpy", FakeSellpy)
    monkeypatch.setattr(scan, "thumb", lambda s, u: None)
    monkeypatch.setattr(FakeSellpy, "s", None, raising=False)
    monkeypatch.setattr(scan.time, "sleep", lambda s: None)
    CATALOG.append(hit("c1", "Patagonia", "Patagonia takki", 50, size="MEN-INT-S"))
    try:
        scan.deep(sniper.load_yaml("config.yaml"))
    finally:
        CATALOG.pop()
    au = json.loads((env / "data/brand_audit.json").read_text())["brands"]
    assert au["Rick Owens"]["n"] == 2 and au["Rick Owens"]["ok"] >= 1
    assert au["Patagonia"]["drop"].get("ei sun koko") == 1
    assert sum(au["Patagonia"]["drop"].values()) + au["Patagonia"]["ok"] == au["Patagonia"]["n"]


def test_rule_change_is_listed_but_not_notified(env, monkeypatch):
    """Old stock that passes only because our rules changed goes to the list without buzzing jp's phone."""
    sent = []
    monkeypatch.setattr(sniper.GitHubNotifier, "send", lambda self, header, finds: sent.append([f.id for f in finds]))
    cfg = sniper.load_yaml("config.yaml")
    sniper.run(cfg)
    now = sniper.now_ts()
    old, new = hit("d1", "Guidi", "Guidi saappaat", 90, lvl1="Kengät"), hit("d2", "Guidi", "Guidi saappaat", 90, lvl1="Kengät")
    cart = hit("d3", "Guidi", "Guidi saappaat", 90, lvl1="Kengät")
    old["saleStartedAt"], new["saleStartedAt"], cart["saleStartedAt"] = (now - 5 * 86400) * 1000, now * 1000, (now - 5 * 86400) * 1000
    cart["isReserved"] = True
    CATALOG.extend([old, new, cart])
    try:
        sniper.run(cfg)
        assert "d2" in sent[-1] and "d1" not in sent[-1] and "d3" not in sent[-1]
        assert {"d1", "d2"} <= {f["id"] for f in json.loads((env / "data/finds.json").read_text())}
        cart["isReserved"] = False                       # someone let it go: that is news
        sniper.run(cfg)
        assert sent[-1] == ["d3"]
    finally:
        del CATALOG[-3:]


def test_search_settings_are_read_from_the_current_bundle():
    pages = {"/search": '<script src="/market/cached/index.6nk.bundle.js"></script><link href="/market/cached/config.prod.BMR.bundle.js">',
             "config.prod": "algolia:{locales:{sv:{applicationId:`SVAPP`,searchKey:`" + "a" * 32 + "`},fi:{applicationId:`FIAPP`,searchKey:`"
                            + "b" * 32 + "`,marketItemIndexSaleStartDescending:`prod_fi_desc`}}}", "index.6nk": "no settings here"}

    class Web:
        def get(self, url, timeout=0):
            return type("R", (), {"text": next(v for k, v in pages.items() if k in url)})
    sp = sniper.Sellpy.__new__(sniper.Sellpy)
    sp.market, sp.s = "fi", Web()
    c = sp._scrape_creds()
    assert (c["app_id"], c["key"], c["index"]) == ("FIAPP", "b" * 32, "prod_fi_desc")


def test_a_dead_scanner_says_so_once(env, monkeypatch):
    notes = []
    monkeypatch.setattr(sniper.GitHubNotifier, "comment", lambda self, text: notes.append(text))
    monkeypatch.setattr(sniper.sys, "argv", ["sniper.py", "run"])

    def broken(cfg):
        raise RuntimeError("Algolia 403: invalid key")
    monkeypatch.setattr(sniper, "run", broken)
    for _ in range(sniper.FAIL_ALARM + 3):
        with pytest.raises(RuntimeError):
            sniper.main()
    assert len(notes) == 1 and "Algolia 403" in notes[0]
    monkeypatch.setattr(sniper, "run", lambda cfg: None)
    sniper.main()
    sniper.main()
    assert len(notes) == 2 and "toimii taas" in notes[1]


def test_only_good_tiers_reach_the_phone():
    cfg = sniper.load_yaml("config.yaml")
    brands = {b.name: b for b in sniper.load_brands()}

    def loud(brand, source="brändi"):
        f = sniper.Find(id="x", brand=brand, title="", price=1, value=1, score=1, label="", category="", condition="", size="",
                        link="", image="", reasons=[], source=source)
        return sniper.is_loud(f, brands, cfg)
    assert loud("Rick Owens") and loud("Acne Studios") and loud("Moncler · Tori", "tori")
    assert not loud("Tiger of Sweden") and not loud("The North Face")
    rare = next(b.name for b in brands.values() if b.rare and b.tier in ("C", "D"))
    assert loud(rare)                                            # a rare brand is never a basic
    assert not loud("New Balance (haku: made in usa new balance)", "haku") and loud("Zara (haku: tabi)", "haku")
