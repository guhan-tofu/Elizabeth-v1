"""Resolve the golden set's titles to AniList IDs.

    python -m evals.resolve

Reads evals/golden.json (written by people, titles only) and writes
evals/golden.resolved.json (titles plus AniList IDs), which the eval runner
uses. Prints every match so a person can check it, and flags matches whose
AniList titles do not resemble the title asked for.
"""
import difflib
import json
import re
import sys
import time
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
GOLDEN = HERE / "golden.json"
RESOLVED = HERE / "golden.resolved.json"
URL = "https://graphql.anilist.co"
BATCH = 10


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def similarity(asked: str, media: dict) -> float:
    names = [media["title"].get("english"), media["title"].get("romaji"), *(media.get("synonyms") or [])]
    return max((difflib.SequenceMatcher(None, norm(asked), norm(n)).ratio() for n in names if n), default=0.0)


def lookup(http: httpx.Client, titles: list[str]) -> dict[str, dict | None]:
    out: dict[str, dict | None] = {}
    for i in range(0, len(titles), BATCH):
        chunk = titles[i:i + BATCH]
        parts = [
            f"t{j}: Page(perPage: 1) {{ media(search: {json.dumps(t)}, type: ANIME, sort: SEARCH_MATCH) "
            "{ id title { english romaji } synonyms format startDate { year } } }"
            for j, t in enumerate(chunk)
        ]
        for attempt in range(4):
            r = http.post(URL, json={"query": "query {" + "\n".join(parts) + "}"})
            if r.status_code != 429:
                break
            time.sleep(int(r.headers.get("Retry-After", 5)))
        r.raise_for_status()
        data = r.json()["data"]
        for j, t in enumerate(chunk):
            media = (data.get(f"t{j}") or {}).get("media") or []
            out[t] = media[0] if media else None
    return out


def main() -> int:
    golden = json.loads(GOLDEN.read_text())
    pinned: dict[str, int] = golden.get("pinned", {})
    titles = sorted({t for c in golden["cases"] for k in ("good", "bad") for t in c["expect"].get(k, [])} - set(pinned))
    for c in golden["cases"]:
        e = c["expect"]
        both = set(e.get("good", [])) & set(e.get("bad", []))
        if both:
            print(f"ERROR {c['id']}: listed as both good and bad: {sorted(both)}")
            return 1

    with httpx.Client(timeout=30) as http:
        found = lookup(http, titles)

    suspicious = 0
    for t in titles:
        m = found[t]
        if m is None:
            print(f"  NOT FOUND  {t}")
            suspicious += 1
            continue
        name = m["title"].get("english") or m["title"].get("romaji")
        sim = similarity(t, m)
        flag = "CHECK" if sim < 0.75 else "ok   "
        suspicious += flag == "CHECK"
        print(f"  {flag} {t!r} -> {m['id']} {name!r} ({m['format']}, {(m.get('startDate') or {}).get('year')})")

    for t, i in sorted(pinned.items()):
        print(f"  pinned {t!r} -> {i}")

    def entry(t: str) -> dict | None:
        if t in pinned:
            return {"title": t, "id": pinned[t], "anilist_title": t}
        m = found[t]
        if m is None:
            return None
        return {"title": t, "id": m["id"], "anilist_title": m["title"].get("english") or m["title"].get("romaji")}

    resolved = {"about": golden["about"], "pinned": pinned, "cases": []}
    for c in golden["cases"]:
        e = dict(c["expect"])
        for k in ("good", "bad"):
            if k in e:
                e[k] = [x for x in (entry(t) for t in e[k]) if x]
        resolved["cases"].append({**c, "expect": e})
    RESOLVED.write_text(json.dumps(resolved, indent=2, ensure_ascii=False) + "\n")
    print(f"\n{len(titles)} titles, {suspicious} to check. Wrote {RESOLVED.relative_to(HERE.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
