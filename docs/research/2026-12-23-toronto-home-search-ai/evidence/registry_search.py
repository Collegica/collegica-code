#!/usr/bin/env python3
"""Search the official MCP registry for each service and for real estate terms.

Prints every name for service-specific terms; for broad terms prints only
entries that mention Canada or Toronto. Standard library only.
"""
import datetime, json, re, urllib.parse, urllib.request

SERVICES = ["chimney", "houseme", "tepian", "propsmart", "dibz", "aily", "summitly",
            "valery", "wahi", "housesigma", "realtor", "houseful", "zolo", "zoocasa",
            "liv.rent", "rentals.ca", "zumper", "padmapper"]
BROAD = ["estate", "realty", "property", "housing", "mls", "rental", "toronto"]


def search(term):
    url = "https://registry.modelcontextprotocol.io/v0.1/servers?" + urllib.parse.urlencode(
        {"search": term, "limit": 100, "version": "latest"})
    out, cursor = [], None
    while True:
        u = url + ("&" + urllib.parse.urlencode({"cursor": cursor}) if cursor else "")
        with urllib.request.urlopen(u, timeout=60) as r:
            data = json.load(r)
        out += [s["server"] for s in data.get("servers", [])]
        cursor = data.get("metadata", {}).get("nextCursor")
        if not cursor:
            return out


print("#", datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
for term in SERVICES + BROAD:
    hits = search(term)
    print(f"\n== {term}: {len(hits)} latest entries")
    for s in hits:
        text = s["name"] + " " + s.get("description", "")
        if term in BROAD and not re.search(r"toronto|ontario|canad|realtor\.ca|rentals\.ca", text, re.I):
            continue
        urls = " ".join(r.get("url", "") for r in s.get("remotes", []))
        print(f"  {s['name']} | {s.get('description', '')} | {urls}")
