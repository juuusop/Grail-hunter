"""One-off: are these Sellpy items still for sale, and at what price?"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sniper as S
ids = sys.argv[1].split(",")
sp = S.Sellpy("fi", {})
res = sp.queries([{"query": "", "filters": f"objectID:{i}", "hitsPerPage": 1, "attributesToHighlight": []} for i in ids])
out = {}
for i, r in zip(ids, res):
    h = (r.get("hits") or [None])[0]
    if not h:
        out[i] = None
        continue
    out[i] = {"price": sp.price(h), "keys": sorted(h.keys())[:60],
              "status": {k: h.get(k) for k in h if any(w in k.lower() for w in ("avail", "status", "sold", "reserv", "state"))},
              "measure": {k: h.get(k) for k in h if any(w in k.lower() for w in ("measure", "size", "defect", "condition"))}}
print("RESULT_JSON " + json.dumps(out, ensure_ascii=False))
