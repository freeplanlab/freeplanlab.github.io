#!/usr/bin/env python3
"""Validate data/catalogue.json. Run: python3 data/validate.py"""
import json, sys, re, os
d = json.load(open(os.path.join(os.path.dirname(__file__), "catalogue.json")))
secs = {s["id"] for s in d["sections"]}
FP = {"verified", "free_no_ai", "none_listed", "unverified", "closed"}
CU = {"allowed", "not_allowed", "not_stated", "unverified"}
seen, err = set(), []
for t in d["tools"]:
    s = t.get("slug", "?")
    if s in seen: err.append(f"{s}: duplicate")
    seen.add(s)
    if not re.fullmatch(r"[a-z0-9-]+", s): err.append(f"{s}: bad slug")
    for k in ("name","vendor","official_url","section","summary","free_plan","commercial_use"):
        if k not in t: err.append(f"{s}: missing {k}")
    if t["section"] not in secs: err.append(f"{s}: unknown section")
    for x in t.get("also_in", []):
        if x not in secs: err.append(f"{s}: unknown also_in {x}")
    f = t["free_plan"]
    if f["status"] not in FP: err.append(f"{s}: bad free status")
    facts = f.get("facts") or []
    if f["status"] == "closed":
        # a closed tool has no page left to read: no read date, no source, no facts to carry
        if facts: err.append(f"{s}: closed with facts")
    else:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", f.get("read_date","")): err.append(f"{s}: read_date")
        if not f.get("source_url","").startswith("https://"): err.append(f"{s}: source_url")
        if f["status"] in ("verified","none_listed","free_no_ai") and not facts: err.append(f"{s}: no facts")
        if f["status"] == "unverified" and facts: err.append(f"{s}: unverified with facts")
        if re.search(r"[$€£]\s?\d", " ".join(facts)): err.append(f"{s}: price in facts")
    if t["commercial_use"]["status"] not in CU: err.append(f"{s}: bad commercial status")
print("tools:", len(d["tools"]), "errors:", len(err))
for e in err: print(" ", e)
sys.exit(1 if err else 0)
