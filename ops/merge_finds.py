#!/usr/bin/env python3
"""Git merge driver for data/finds.json: keep the finds of both sides.

Sniper, markets and vision run side by side and each prepends to the same file. `git pull --rebase -X theirs` kept only
the last writer's list: 54 of 924 alerted Sellpy items were missing from it (30.12.2026).

.gitattributes: data/finds.json merge=finds
git config merge.finds.driver "python ops/merge_finds.py %O %A %B"
"""
import json
import sys

LIMIT = 1500   # same cap as sniper.run


def merge(ours: list[dict], theirs: list[dict]) -> list[dict]:
    got = {}
    for f in theirs + ours:
        got.setdefault((f.get("id"), f.get("ts")), f)
    return sorted(got.values(), key=lambda f: -(f.get("ts") or 0))[:LIMIT]


if __name__ == "__main__":
    _, _base, a, b = sys.argv[:4]
    lists = []
    for p in (a, b):
        with open(p, encoding="utf-8") as f:
            lists.append(json.load(f))
    with open(a, "w", encoding="utf-8", newline="\n") as f:
        json.dump(merge(*lists), f, ensure_ascii=False, indent=1)
