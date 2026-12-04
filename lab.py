#!/usr/bin/env python3
"""Search and inspect the RSI registry.

    python3 lab.py stats
    python3 lab.py search ksr memory
    python3 lab.py show ksr34-open-ended-rsi-2026-12-03
    python3 lab.py list --tag poison --limit 20
"""
import argparse, json
from pathlib import Path

R = json.loads((Path(__file__).resolve().parent / "registry.json").read_text())


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("stats")
    s = sub.add_parser("search"); s.add_argument("terms", nargs="+"); s.add_argument("--limit", type=int, default=30)
    sh = sub.add_parser("show"); sh.add_argument("bundle")
    li = sub.add_parser("list"); li.add_argument("--tag"); li.add_argument("--limit", type=int, default=30)
    a = ap.parse_args()
    b = R["bundles"]
    if a.cmd == "stats":
        from collections import Counter
        c = Counter(t for x in b for t in x["tags"])
        print(f"{len(b)} sealed bundles, {sum(x['bytes'] for x in b)/1e9:.2f} GB")
        print("top tags:", ", ".join(f"{k} {v}" for k, v in c.most_common(15)))
        return
    if a.cmd == "search":
        hits = [x for x in b if all(t.lower() in (x["bundle"] + " " + " ".join(x["tags"])).lower() for t in a.terms)]
        for x in hits[:a.limit]:
            print(f"{x['bundle']:<58} {x['seal']}  {x['files']:4d} files  {x['bytes']/1e6:6.1f} MB")
        print(f"{len(hits)} matches")
        return
    if a.cmd == "show":
        x = next((y for y in b if y["bundle"] == a.bundle), None)
        if not x: raise SystemExit("not found")
        print(json.dumps(x, indent=1)); return
    if a.cmd == "list":
        xs = [x for x in b if not a.tag or a.tag in x["tags"]]
        for x in xs[:a.limit]: print(x["bundle"])
        print(f"{len(xs)} bundles")


if __name__ == "__main__":
    main()
