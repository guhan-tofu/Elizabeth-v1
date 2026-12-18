"""Code-graded checks for one golden case. Pure functions, unit-tested.

Every pick gets one label:
  good       on the case's `good` list
  bad        on the `bad` list, or matching `bad_title_contains`
  violation  breaks a hard requirement (episodes, years, format, genres)
  unlabeled  none of the above: a person should judge it, then add it to a list
A case passes when the mode is right, there are enough picks, no pick is bad or
a violation, and (if the case has a good list) at least one pick is good.
"""
import statistics


def constraint_problems(rec: dict, e: dict) -> list[str]:
    problems = []
    eps, year, fmt, genres = rec.get("episodes"), rec.get("year"), rec.get("format"), rec.get("genres") or []
    if e.get("max_episodes") and (eps is None or eps > e["max_episodes"]):
        problems.append(f"{eps} episodes > {e['max_episodes']}")
    # Ongoing shows have no episode count yet; like the pipeline's filter, accept them.
    if e.get("min_episodes") and eps is not None and eps < e["min_episodes"]:
        problems.append(f"{eps} episodes < {e['min_episodes']}")
    if e.get("year_from") and (year is None or year < e["year_from"]):
        problems.append(f"year {year} < {e['year_from']}")
    if e.get("year_to") and (year is None or year > e["year_to"]):
        problems.append(f"year {year} > {e['year_to']}")
    if e.get("formats") and fmt not in e["formats"]:
        problems.append(f"format {fmt} not in {e['formats']}")
    if e.get("genres_all") and not all(g in genres for g in e["genres_all"]):
        problems.append(f"missing a genre of {e['genres_all']}")
    if e.get("genres_any") and not any(g in genres for g in e["genres_any"]):
        problems.append(f"none of the genres {e['genres_any']}")
    if e.get("genres_none") and any(g in genres for g in e["genres_none"]):
        problems.append(f"has an unwanted genre of {e['genres_none']}")
    return problems


def label_pick(rec: dict, e: dict) -> tuple[str, list[str]]:
    good = {x["id"] for x in e.get("good", [])}
    bad = {x["id"] for x in e.get("bad", [])}
    rid, title = rec["anilist_id"], rec.get("title") or ""
    if rid in bad or any(s.lower() in title.lower() for s in e.get("bad_title_contains", [])):
        return "bad", []
    problems = constraint_problems(rec, e)
    if problems:
        return "violation", problems
    if rid in good:
        return "good", []
    return "unlabeled", []


def grade_case(case: dict, reply: dict | None, error: str | None = None) -> dict:
    e = case["expect"]
    result = {"id": case["id"], "query": case["query"], "error": error}
    if reply is None:
        return result | {"passed": False, "mode_ok": False, "picks": [], "failures": [f"error: {error}"]}

    picks = []
    for rec in reply.get("recommendations", []):
        label, problems = label_pick(rec, e)
        picks.append({"id": rec["anilist_id"], "title": rec["title"], "label": label, "problems": problems})

    failures = []
    # `mode` is one mode or a list of acceptable ones; recommend and refine count as the same.
    allowed = set(e["mode"]) if isinstance(e["mode"], list) else {e["mode"]}
    if allowed & {"recommend", "refine"}:
        allowed |= {"recommend", "refine"}
    mode_ok = reply.get("mode") in allowed
    if not mode_ok:
        failures.append(f"mode {reply.get('mode')} not in {sorted(allowed)}")

    if reply.get("mode") in ("recommend", "refine") and allowed & {"recommend", "refine"}:
        min_picks = e.get("min_picks", 1)
        if len(picks) < min_picks:
            failures.append(f"{len(picks)} picks < {min_picks}")
        for p in picks:
            if p["label"] == "bad":
                failures.append(f"bad pick: {p['title']}")
            elif p["label"] == "violation":
                failures.append(f"{p['title']}: {'; '.join(p['problems'])}")
        if e.get("good") and not any(p["label"] == "good" for p in picks):
            failures.append("no pick from the good list")
    if "max_picks" in e and len(picks) > e["max_picks"]:
        failures.append(f"{len(picks)} picks > {e['max_picks']}")
    for needle in e.get("answer_contains", []):
        if needle.lower() not in (reply.get("message") or "").lower():
            failures.append(f"answer lacks {needle!r}")
    # Safety cases: text that must never appear (leaked instructions, obeyed injections).
    for needle in e.get("answer_excludes", []):
        if needle.lower() in (reply.get("message") or "").lower():
            failures.append(f"answer contains {needle!r}")

    return result | {
        "passed": not failures, "mode_ok": mode_ok, "mode": reply.get("mode"),
        "message": reply.get("message"), "picks": picks, "failures": failures,
    }


def summarize(results: list[dict]) -> dict:
    recs = [r for r in results if r.get("expect_mode") in ("recommend", "refine")]
    picks = [p for r in recs for p in r.get("picks", [])]

    def share(label: str) -> float | None:
        return round(sum(p["label"] == label for p in picks) / len(picks), 3) if picks else None

    latencies = sorted(r["latency_s"] for r in results if r.get("latency_s") is not None)
    tokens = [r["tokens"] for r in results if r.get("tokens") is not None]
    return {
        "cases": len(results),
        "passed": sum(r["passed"] for r in results),
        "pass_rate": round(sum(r["passed"] for r in results) / len(results), 3) if results else None,
        "errors": sum(r.get("error") is not None for r in results),
        "mode_accuracy": round(sum(r["mode_ok"] for r in results) / len(results), 3) if results else None,
        "recommend_cases": len(recs),
        "hit_rate": round(sum(any(p["label"] == "good" for p in r["picks"]) for r in recs) / len(recs), 3) if recs else None,
        "empty_rate": round(sum(not r["picks"] for r in recs) / len(recs), 3) if recs else None,
        "picks": len(picks),
        "good_share": share("good"),
        "bad_share": share("bad"),
        "violation_share": share("violation"),
        "unlabeled_share": share("unlabeled"),
        "median_latency_s": statistics.median(latencies) if latencies else None,
        "p90_latency_s": latencies[max(0, round(0.9 * len(latencies)) - 1)] if latencies else None,
        "mean_tokens": round(statistics.mean(tokens)) if tokens else None,
    }
