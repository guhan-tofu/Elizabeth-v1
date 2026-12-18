"""Turn real users' thumbs up/down into a quality report and golden-set labels.

    python -m evals.feedback [--days 30] [--db data/sessions.db]

Writes evals/results/feedback.md:
- how often picks get a thumbs up, by day: the live quality number, next to the
  golden-set pass rate from evals.run;
- every thumbs-down with the request it answered, grouped by request, ready to
  copy into golden.json as a `bad` title (or as a new case);
- thumbs-up titles, which can become `good` titles.
"""
import argparse
import datetime as dt
import time
from collections import defaultdict
from pathlib import Path

from app.config import get_settings
from app.db import Database

OUT = Path(__file__).resolve().parent / "results" / "feedback.md"


def report(rows: list[tuple], days: int) -> str:
    """rows: (created_at, query, title, anilist_id, verdict, request_id)"""
    lines = [f"# Feedback from real users (last {days} days)", ""]
    if not rows:
        return "\n".join(lines + ["No feedback yet."]) + "\n"

    by_day: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for created, _, _, _, verdict, _ in rows:
        by_day[dt.datetime.fromtimestamp(created, dt.UTC).date().isoformat()][verdict] += 1
    lines += ["| Day | Up | Down | Seen it | Up share of up+down |", "|---|---|---|---|---|"]
    for day in sorted(by_day):
        d = by_day[day]
        voted = d["up"] + d["down"]
        share = f"{d['up'] / voted:.0%}" if voted else "n/a"
        lines.append(f"| {day} | {d['up']} | {d['down']} | {d['seen']} | {share} |")

    def grouped(verdict: str) -> dict[str, list[tuple]]:
        g: dict[str, list[tuple]] = defaultdict(list)
        for _, query, title, aid, v, rid in rows:
            if v == verdict:
                g[query or "(request not recorded)"].append((title, aid, rid))
        return g

    lines += ["", "## Thumbs down: candidate `bad` labels", "",
              "Each is a real pick a user rejected. Add the title to the `bad` list of the matching golden case, "
              "or add the request as a new case. The request id finds the full trace.", ""]
    for query, picks in sorted(grouped("down").items(), key=lambda kv: -len(kv[1])):
        lines.append(f"- **{query}**")
        lines += [f"  - {title} (AniList {aid}, request `{rid}`)" for title, aid, rid in picks]
    lines += ["", "## Thumbs up: candidate `good` labels", ""]
    for query, picks in sorted(grouped("up").items(), key=lambda kv: -len(kv[1])):
        lines.append(f"- **{query}**: " + "; ".join(title for title, _, _ in picks))
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--db", default=None, help="SQLite path or Postgres URL (default: the app's database)")
    a = ap.parse_args()
    db = Database(a.db or get_settings().database_target)
    with db.connect() as c:
        rows = c.execute(
            "SELECT created_at, query, title, anilist_id, verdict, request_id FROM feedback "
            "WHERE created_at >= ? ORDER BY created_at", (time.time() - a.days * 86400,)
        ).fetchall()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(report(rows, a.days))
    print(f"{len(rows)} votes. Wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
