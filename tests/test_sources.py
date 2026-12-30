"""Offline tests: sites are read side by side, and the private Atlas gets its Sulle pictures as own files."""
import json
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "atlas"))
import markets as M  # noqa: E402
import wishlist as W  # noqa: E402


def test_market_sources_run_side_by_side_and_survive_a_broken_one():
    both = threading.Barrier(2, timeout=5)      # passes only if two sources are really open at the same time

    def slow(tag):
        both.wait()
        return [tag]

    def broken():
        raise RuntimeError("503")
    assert M.read_sources([("tori", lambda: slow("a")), ("huuto", broken), ("finn", lambda: slow("b"))]) == ["a", "b"]
    assert M.read_sources([]) == []


def test_wishlist_asks_each_site_once_per_query(monkeypatch):
    calls = []

    def fetch(src, q):
        calls.append((src, q))
        if src == "huuto":
            raise RuntimeError("down")
        return [M.Listing(source=src, id=f"{src}-{q}", title=f"{q} musta", price=10, url="", image="")]
    monkeypatch.setattr(W, "fetch", fetch)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    items = [{"name": "A", "queries": ["monitor arm", "näyttövarsi"]}, {"name": "B", "queries": ["Monitor arm"]}]
    out = W.search_all(items)
    assert len(calls) == len(set((s, W.S.norm(q)) for s, q in calls)) == 2 * len(W.ALL_SOURCES)
    ids = {L.id for L in out[W.key("A")]}
    assert "tori-monitor arm" in ids and "tori-näyttövarsi" in ids and not any(i.startswith("huuto") for i in ids)
    assert {L.id for L in out[W.key("B")]} == {i for i in ids if "monitor arm" in i}


def test_sulle_files_for_the_private_atlas(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    import build_sulle
    (tmp_path / "data").mkdir()
    items = [{"id": f"i{n}", "image": f"https://img.example/{n}.jpg", "price": n, "feats": ["merkki:X"], "ts": 1, "why": []} for n in range(18)]
    (tmp_path / "data/sulle.json").write_text(json.dumps({"generated": 5, "budget": 150, "sets": [], "stats": {"x": 1}, "items": items}), encoding="utf-8")
    out = tmp_path / "site"
    js = build_sulle.build(str(tmp_path), str(out), get=lambda u: None if u.endswith("/3.jpg") else Image.new("RGB", (480, 480), "red"))
    assert js == json.loads((out / "sulle.json").read_text(encoding="utf-8"))
    assert "im" not in js["items"][3] and js["items"][0]["im"] == [0, 0] and js["items"][17]["im"] == [1, 0]
    assert sorted(p.name for p in (out / "su").iterdir()) == ["s0.webp", "s1.webp"] and "stats" not in js
    assert not any(k in d for d in js["items"] for k in ("feats", "ts", "image", "_u"))


def test_a_silent_site_is_left_alone(monkeypatch):
    calls = []

    def get(url, **kw):
        calls.append(url)
        if "tradera" in url:
            raise M.requests.ReadTimeout("no answer")
        return type("R", (), {"raise_for_status": lambda self: None})()
    monkeypatch.setattr(M.requests, "get", get)
    monkeypatch.setattr(M, "_silent", {})
    for _ in range(6):
        with pytest.raises(Exception):
            M._get("https://www.tradera.com/search")
        M._get("https://www.tori.fi/search")
    assert sum("tradera" in u for u in calls) == 2 and sum("tori" in u for u in calls) == 6
