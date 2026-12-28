"""Compare two OpenMHS conformance reports test by test. Usage: compare_reports.py PUBLISHED OURS"""
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3])
def rows(r):
    for key in ("tests", "results"):
        if isinstance(r.get(key), list): return {t.get("test_id") or t.get("id"): t for t in r[key]}
A, B = rows(a), rows(b)
key = next(k for k in ("outcome", "status", "verdict", "result") if k in next(iter(A.values())))
def tally(d):
    t = {}
    for x in d.values(): t[x[key]] = t.get(x[key], 0) + 1
    return t
print("published:", a.get("level_achieved"), tally(A), "| ours:", b.get("level_achieved"), tally(B))
diff = [k for k in sorted(set(A) | set(B)) if A.get(k, {}).get(key) != B.get(k, {}).get(key)]
print("verdicts that differ:", len(diff))
for k in diff: print("  ", k, A.get(k, {}).get(key), "->", B.get(k, {}).get(key), "| required:", B.get(k, {}).get("required"), "|", str(B.get(k, {}).get("detail") or B.get(k, {}).get("message"))[:240])
for k, t in B.items():
    if t[key] == "fail": print("  fails in ours:", k, "| required:", t.get("required"), "|", str(t.get("detail") or t.get("message"))[:240])
