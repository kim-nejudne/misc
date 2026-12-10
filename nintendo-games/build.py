#!/usr/bin/env python3
"""Embed games.json into nintendo-exclusives-itinerary.html so the two can't drift apart.

Usage: python3 build.py   (edit games.json, then run this)
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
PAGE = HERE / "nintendo-exclusives-itinerary.html"
GEN_ORDER = ["Gen 3", "Gen 4", "Gen 5", "Gen 6", "Gen 7", "Gen 8", "Switch", "Switch 2"]
MARK = re.compile(r"/\*GAMES_JSON\*/.*?/\*END_GAMES_JSON\*/", re.S)


def check(games):
    titles = [g["title"] for g in games]
    assert len(set(titles)) == len(titles), "duplicate titles"
    assert [g["order"] for g in games] == list(range(1, len(games) + 1)), "order must be 1..N"
    gens = [GEN_ORDER.index(g["generation"]) for g in games]
    assert gens == sorted(gens), "games must be grouped by generation in chapter order"
    # outside same-generation continuation pairs, games follow release order within a generation
    same_gen_seq = lambda g: g["continues_from"] and games[titles.index(g["continues_from"])]["generation"] == g["generation"]
    for gen in GEN_ORDER:
        dates = [g["release_date"] for g in games if g["generation"] == gen and not same_gen_seq(g)]
        assert dates == sorted(dates), gen + ": out of date order"
    for i, g in enumerate(games):
        assert re.fullmatch(r"\d{4}-\d\d-\d\d", g["release_date"]), g["title"]
        assert g["release_region"] in ("NA", "PAL"), g["title"]
        assert g["release_date_precision"] in ("day", "month"), g["title"]
        assert g["how_to_play"], g["title"]
        kinds = {w["kind"] for w in g["how_to_play"]}
        assert kinds <= {"nso", "eshop", "emulator"}, g["title"]
        assert "emulator" not in kinds or kinds == {"emulator"}, g["title"] + ": emulator only when nothing official"
        assert g["sources"], g["title"] + ": no sources"
        pre = g["continues_from"]
        if pre:
            assert pre in titles, g["title"] + ": unknown prequel"
            if games[titles.index(pre)]["generation"] == g["generation"]:
                assert games[i - 1]["title"] == pre, g["title"] + ": same-generation continuation must follow its prequel"


def main():
    raw = (HERE / "games.json").read_text(encoding="utf-8")
    games = json.loads(raw)
    check(games)
    embedded = json.dumps(games, ensure_ascii=False, indent=2)
    assert "</" not in embedded
    html = PAGE.read_text(encoding="utf-8")
    assert len(MARK.findall(html)) == 1, "data marker not found exactly once"
    html = MARK.sub(lambda _: "/*GAMES_JSON*/" + embedded + "/*END_GAMES_JSON*/", html)
    PAGE.write_text(html, encoding="utf-8")
    # self-check: what the page embeds parses back to exactly games.json
    back = json.loads(MARK.search(html).group(0)[len("/*GAMES_JSON*/"):-len("/*END_GAMES_JSON*/")])
    assert back == games
    print(f"embedded {len(games)} games into {PAGE.name}")


if __name__ == "__main__":
    main()
