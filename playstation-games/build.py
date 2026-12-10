#!/usr/bin/env python3
"""Sort games.json into play order, validate it, and embed it in the HTML page.

games.json is the single source of truth. Running this script:
  1. orders games by generation, then NA/PAL release date, then pulls strict
     same-generation story continuations up to sit right after their prequel;
  2. rewrites games.json with the `order` field;
  3. replaces the data block in playstation-exclusives-itinerary.html with the
     exact same JSON, so the page and the file can't drift apart.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JSON_PATH = ROOT / "games.json"
HTML_PATH = ROOT / "playstation-exclusives-itinerary.html"
GEN_OF = {"PS1": 5, "PS2": 6, "PS3": 7, "PS4": 8, "PS5": 9}
FIELDS = ["order", "title", "platform", "generation", "release_date", "release_region",
          "series", "continues_from", "launch_platforms", "sources"]
START, END = '<script id="games-data" type="application/json">', "</script>"


def play_order(games):
    by_title = {g["title"]: g for g in games}
    out = []
    for gen in sorted({g["generation"] for g in games}):
        rows = sorted((g for g in games if g["generation"] == gen), key=lambda g: (g["release_date"], g["title"]))
        # Same-generation continuations are placed after their prequel; everything else by date.
        follows = {}
        for g in rows:
            p = g["continues_from"]
            if p and by_title[p]["generation"] == gen:
                follows[p] = g

        def emit(g):
            out.append(g)
            if g["title"] in follows:
                emit(follows[g["title"]])

        for g in rows:
            p = g["continues_from"]
            if not (p and by_title[p]["generation"] == gen):
                emit(g)
    return out


def validate(games):
    today = date.today().isoformat()
    titles = [g["title"] for g in games]
    assert len(titles) == len(set(titles)), "duplicate titles"
    seen = set()
    for i, g in enumerate(games, 1):
        t = g["title"]
        assert list(g) == FIELDS, f"{t}: fields {list(g)}"
        assert g["order"] == i
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", g["release_date"]) and g["release_date"] <= today, t
        assert g["release_region"] in ("NA", "PAL"), t
        ps = [p for p in g["launch_platforms"] if p in GEN_OF]
        # PC same-day is allowed; a same-day PS Vita version (Sly 4) is still PlayStation-only.
        assert ps and set(g["launch_platforms"]) <= set(GEN_OF) | {"PC", "PS Vita"}, f"{t}: not PlayStation-exclusive at launch"
        assert g["generation"] == max(GEN_OF[p] for p in ps), f"{t}: dual launches go to the newer console"
        assert g["platform"] == " + ".join(ps), t
        assert g["sources"] and all(s.startswith("http") for s in g["sources"]), t
        if g["continues_from"]:
            assert g["continues_from"] in seen, f"{t}: prequel must come earlier"
        seen.add(t)
    gens = [g["generation"] for g in games]
    assert gens == sorted(gens), "generation order"


def main():
    games = json.loads(JSON_PATH.read_text())
    games = play_order(games)
    games = [{k: (i if k == "order" else g.get(k)) for k in FIELDS} for i, g in enumerate(games, 1)]
    validate(games)
    JSON_PATH.write_text(json.dumps(games, ensure_ascii=False, indent=2) + "\n")

    html = HTML_PATH.read_text()
    a = html.index(START) + len(START)
    b = html.index(END, a)
    blob = json.dumps(games, ensure_ascii=False).replace("</", "<\\/")
    HTML_PATH.write_text(html[:a] + blob + html[b:])
    print(len(games), "games", {n: sum(g["generation"] == n for g in games) for n in range(5, 10)})


if __name__ == "__main__":
    sys.exit(main())
