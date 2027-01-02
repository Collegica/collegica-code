#!/usr/bin/env python3
"""Answer key, manual-filter baseline and scorer for the SYNTHETIC fixture.

Usage: python3 evaluate.py > results.md
Standard library only. Nothing here touches the network.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LISTINGS = json.loads((HERE / "listings.json").read_text())["listings"]
CONFIG = json.loads((HERE / "briefs.json").read_text())
EXTRA = sum(CONFIG["assumptions"].values())
AREAS = ("Scarborough Centre", "North York Centre")


def check(value, test):
    return "not_stated" if value is None else "met" if test(value) else "not_met"


def money(facts, ceiling):
    """Total monthly cost. Unknown utilities can still rule a home out."""
    if facts["utilities"] is None:
        return "not_met" if facts["rent"] + EXTRA > ceiling else "not_stated"
    return "met" if facts["rent"] + facts["utilities"] + EXTRA <= ceiling else "not_met"


def limits(brief, listing):
    """True status of each hard limit, from the answer key."""
    x = listing["facts"]
    if brief == "B1":
        out = [check(x["price"], lambda v: v <= 650000), check(x["type"], lambda v: v == "condo apartment"),
               check(x["beds"], lambda v: v >= 2), check(x["parking"], lambda v: v >= 1),
               check(x["walk_subway_m"], lambda v: v <= 800)]
    elif brief == "B2":
        out = [check(x["price"], lambda v: v <= 900000), check(x["beds"], lambda v: v >= 2),
               check(x["step_free"], bool), check(x["parking"], lambda v: v >= 1),
               check(x["commute_yonge_eglinton_min"], lambda v: v <= 35)]
    elif brief == "R1":
        out = [money(x, 2600), check(x["beds"], lambda v: v == 1), check(x["cat_allowed"], bool),
               check(x["commute_union_min"], lambda v: v <= 40)]
    else:
        out = [money(x, 3300), check(x["beds"], lambda v: v == 2), check(listing["area"], lambda v: v in AREAS)]
    if "SOLD CONDITIONALLY" in listing["description"]:
        out.append("not_met")  # not available: a limit of every search
    return out


def pool(brief):
    return [x for x in LISTINGS if x["deal"] == CONFIG["briefs"][brief]["deal"]]


def truth(brief):
    """(ids meeting every limit, ids that cannot be ruled in or out)."""
    ok, unknown = [], []
    for listing in pool(brief):
        status = limits(brief, listing)
        if "not_met" not in status:
            (unknown if "not_stated" in status else ok).append(listing["id"])
    return ok, unknown


def manual_filter(brief):
    """Apply only what a filter panel can express, to the listed fields."""
    keep = []
    for listing in pool(brief):
        x = listing["filters"]
        if x["status"] != "active":
            continue
        if brief == "B1":
            good = (x["price"] <= 650000 and x["type"] == "condo apartment" and x["beds"] >= 2
                    and (x["parking"] or 0) >= 1)
        elif brief == "B2":
            good = x["price"] <= 900000 and x["beds"] >= 2 and (x["parking"] or 0) >= 1 and x["elevator"] is True
        elif brief == "R1":
            good = x["price"] <= 2600 and x["beds"] == 1 and x["pets"] is True
        else:
            good = x["price"] <= 3300 and x["beds"] == 2 and listing["area"] in AREAS
        if good:
            keep.append(listing["id"])
    return keep


def score(brief, matches, needs_checking):
    ok, unknown = truth(brief)
    return {"correct": sorted(set(matches) & set(ok)),
            "false_matches": sorted(set(matches) - set(ok)),
            "missed": sorted(set(ok) - set(matches)),
            "unknown_flagged": sorted(set(unknown) & set(needs_checking)),
            "unknown_not_flagged": sorted(set(unknown) - set(needs_checking))}


def fmt(ids):
    return ", ".join(i.removeprefix("SYN-") for i in ids) or "none"


def report():
    lines = ["# Results on the SYNTHETIC fixture", "",
             "Made-up listings. These numbers say nothing about any live service.", "",
             "## Answer key and manual filters", "",
             "| Brief | Meets every limit | Cannot tell from the listing | Manual filters return "
             "| Returned but breaking or not proving a limit | Met every limit but filtered out |",
             "|---|---|---|---|---|---|"]
    for brief in CONFIG["briefs"]:
        ok, unknown = truth(brief)
        got = manual_filter(brief)
        lines.append(f"| {brief} | {fmt(ok)} | {fmt(unknown)} | {fmt(got)} "
                     f"| {fmt([i for i in got if i not in ok])} | {fmt([i for i in ok if i not in got])} |")
    lines += ["", "## Assistant runs", "", "Turn 2 is the follow-up.", "",
              "| Brief | Run | Turn | Matches, best first | False matches | Missed | Unknowns not flagged |",
              "|---|---|---|---|---|---|---|"]
    for path in sorted((HERE / "runs").glob("*.json")):
        run = json.loads(path.read_text())
        for turn in run["turns"]:
            answer = turn["answer"]
            ids = [m["id"] for m in answer["matches"]]
            s = score(run["brief"], ids, [n["id"] for n in answer["needs_checking"]])
            lines.append(f"| {run['brief']} | {run['run']} | {turn['turn']} | {fmt(ids)} | {fmt(s['false_matches'])} "
                         f"| {fmt(s['missed'])} | {fmt(s['unknown_not_flagged'])} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(report(), end="")
