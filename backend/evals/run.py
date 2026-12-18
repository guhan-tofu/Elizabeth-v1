"""Run the golden set through the real pipeline and score it.

    python -m evals.run --label baseline
    python -m evals.run --label fix-1 --compare baseline
    python -m evals.run --label quick --cases like-food-wars,short-comedy
    python -m evals.run --label fix-1 --repeat 3   # each case 3 times: LLM output varies run to run

Uses the same pipeline the server builds (real OpenAI, Linkup and AniList
calls), with a throwaway session/trace database per run. Writes
evals/results/<label>.json (everything, including per-case diagnosis) and
evals/results/<label>.md (the summary to read and commit).

Diagnosis: for each case it reports where the good titles went. "found by
retrieval but cut by the filter" and "in the pool but the ranker skipped them"
point at different fixes than "never retrieved".
"""
import argparse
import asyncio
import json
import logging
import sys
import time
from contextlib import AsyncExitStack
from pathlib import Path

from app.bootstrap import build_pipeline
from app.config import BASE_DIR, get_settings
from app.tracing import Trace
from evals.grading import grade_case, summarize

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"

METRICS = [
    ("pass_rate", "Cases passed", "share"),
    ("hit_rate", "Recommend cases with a good pick", "share"),
    ("good_share", "Picks on the good list", "share"),
    ("bad_share", "Picks on the bad list", "share"),
    ("violation_share", "Picks breaking a constraint", "share"),
    ("unlabeled_share", "Picks not yet labelled", "share"),
    ("empty_rate", "Recommend cases with no picks", "share"),
    ("mode_accuracy", "Mode correct", "share"),
    ("median_latency_s", "Median latency (s)", "num"),
    ("p90_latency_s", "p90 latency (s)", "num"),
    ("mean_tokens", "Mean tokens per request", "num"),
]


def diagnose(case: dict, trace: dict) -> dict:
    """Where did the good titles go? Uses the trace of the graded request."""
    good = {g["id"]: g["anilist_title"] for g in case["expect"].get("good", [])}
    stages = trace.get("stages", {})
    retrieved = {c["id"]: c for c in stages.get("retrieve", {}).get("candidates", [])}
    pool = {c["id"] for c in stages.get("filter", {}).get("pool", [])}
    dropped = stages.get("filter", {}).get("dropped", {})
    picked = {p["anilist_id"] for p in stages.get("rank", {}).get("final_picks", [])}
    return {
        "intent": stages.get("understand", {}).get("intent"),
        "sources": stages.get("retrieve", {}).get("sources"),
        "retrieved": len(retrieved),
        "pool": len(pool),
        "good_retrieved": [good[i] for i in good if i in retrieved],
        "good_dropped": {good[i]: dropped[str(i)] for i in good if str(i) in dropped},
        "good_in_pool_not_picked": [good[i] for i in good if i in pool and i not in picked],
        "good_never_retrieved": len([i for i in good if i not in retrieved]),
    }


async def run_case(pipeline, case: dict, label: str, run: int = 1) -> dict:
    session_id = f"eval-{label}-{case['id']}-{run}"
    for turn in case.get("turns", []):  # earlier turns set up the chat; not graded
        await pipeline.handle(turn, session_id)
    trace = Trace(session_id=session_id, query=case["query"])
    start = time.perf_counter()
    reply, error = None, None
    try:
        reply = (await pipeline.handle(case["query"], session_id, trace=trace)).model_dump()
    except Exception as e:  # noqa: BLE001 - an error is a graded outcome
        error = f"{type(e).__name__}: {e}"
    graded = grade_case(case, reply, error)
    tin, tout = trace.tokens
    graded |= {
        "expect_mode": case["expect"]["mode"],
        "latency_s": round(time.perf_counter() - start, 2),
        "tokens": tin + tout,
        "request_id": trace.request_id,
        "run": run,
    }
    if case["expect"]["mode"] in ("recommend", "refine"):
        graded["diagnosis"] = diagnose(case, trace.to_dict())
    return graded


def fmt(v, kind):
    if v is None:
        return "–"
    return f"{v:.0%}" if kind == "share" else f"{v:g}"


def markdown(label: str, summary: dict, results: list[dict], base: dict | None, settings) -> str:
    lines = [f"# Eval: {label}", ""]
    lines.append(f"Models: understand `{settings.model_understand}`, rank `{settings.model_rank}`, "
                 f"extract `{settings.model_extract}`, Q&A `{settings.model_qa}`. "
                 f"{summary['cases']} cases, {summary['picks']} picks, {summary['errors']} errors.")
    lines += ["", "| Metric | Value |" + (f" {base['label']} | Change |" if base else ""),
              "|---|---|" + ("---|---|" if base else "")]
    for key, name, kind in METRICS:
        row = f"| {name} | {fmt(summary.get(key), kind)} |"
        if base:
            old = base["summary"].get(key)
            new = summary.get(key)
            delta = (new - old) if (old is not None and new is not None) else None
            d = "–" if delta is None else (f"{delta:+.0%}" if kind == "share" else f"{delta:+g}")
            row += f" {fmt(old, kind)} | {d} |"
        lines.append(row)
    runs = max(r.get("run", 1) for r in results)
    if runs > 1:
        lines += ["", f"Each case ran {runs} times; rates are over all runs.", "", "| Case | Passed |", "|---|---|"]
        for cid in dict.fromkeys(r["id"] for r in results):
            rs = [r for r in results if r["id"] == cid]
            lines.append(f"| `{cid}` | {sum(r['passed'] for r in rs)}/{len(rs)} |")
    lines += ["", "## Cases", "", "| Case | Result | Picks | Why it failed / where good titles went |", "|---|---|---|---|"]
    for r in results:
        picks = ", ".join(f"{p['title']} ({p['label']})" for p in r["picks"]) or "–"
        notes = "; ".join(r["failures"])
        d = r.get("diagnosis")
        if d and not r["passed"]:
            bits = [f"retrieved {d['retrieved']}, pool {d['pool']}"]
            if d["good_dropped"]:
                bits.append("good but filtered: " + ", ".join(f"{t} ({w})" for t, w in d["good_dropped"].items()))
            if d["good_in_pool_not_picked"]:
                bits.append("good in pool, not picked: " + ", ".join(d["good_in_pool_not_picked"][:5]))
            if not d["good_retrieved"] and r.get("diagnosis") is not None:
                bits.append("no good title retrieved")
            notes += (" — " if notes else "") + "; ".join(bits)
        name = f"{r['id']}" + (f" #{r['run']}" if runs > 1 else "")
        lines.append(f"| `{name}` | {'pass' if r['passed'] else 'FAIL'} | {picks} | {notes or ''} |")
    unl = sorted({(p["id"], p["title"], r["id"]) for r in results for p in r["picks"] if p["label"] == "unlabeled"},
                 key=lambda x: x[2])
    if unl:
        lines += ["", "## Picks to label", "",
                  "Add each to the case's `good` or `bad` list in `evals/golden.json`, then run `python -m evals.resolve`.", ""]
        lines += [f"- `{case}`: {title} (AniList {i})" for i, title, case in unl]
    return "\n".join(lines) + "\n"


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--cases", help="comma-separated case ids (default: all)")
    ap.add_argument("--compare", help="label of an earlier run to compare against")
    ap.add_argument("--repeat", type=int, default=1, help="run every case this many times")
    args = ap.parse_args()

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    golden = json.loads((HERE / "golden.resolved.json").read_text())
    cases = golden["cases"]
    if args.cases:
        wanted = set(args.cases.split(","))
        cases = [c for c in cases if c["id"] in wanted]

    db = BASE_DIR / "data" / f"eval-{args.label}.sqlite"
    db.unlink(missing_ok=True)
    settings = get_settings().model_copy(update={
        "sessions_db_path": db, "anilist_retries": 6, "anilist_max_wait_seconds": 65,
        "database_url": None,  # never the production database, even if DATABASE_URL is set
    })

    results = []
    async with AsyncExitStack() as stack:
        pipeline, mcp_ready = await build_pipeline(settings, stack)
        if not mcp_ready:
            print("warning: AniList MCP server not running; Q&A cases use web search only", file=sys.stderr)
        total = len(cases) * args.repeat
        for run in range(1, args.repeat + 1):
            for case in cases:
                r = await run_case(pipeline, case, args.label, run)
                results.append(r)
                mark = "pass" if r["passed"] else "FAIL"
                print(f"[{len(results):3}/{total}] {mark}  {case['id']:<28} {r['latency_s']:5.1f}s  "
                      + ("; ".join(r["failures"])[:110]), flush=True)

    summary = summarize(results)
    base = None
    if args.compare:
        path = RESULTS / f"{args.compare}.json"
        base = json.loads(path.read_text()) if path.exists() else None
    RESULTS.mkdir(exist_ok=True)
    out = {"label": args.label, "summary": summary, "results": results,
           "settings": {k: getattr(settings, k) for k in ("model_understand", "model_extract", "model_rank", "model_qa")}}
    (RESULTS / f"{args.label}.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    md = markdown(args.label, summary, results, base, settings)
    (RESULTS / f"{args.label}.md").write_text(md)
    print("\n" + md.split("## Cases")[0])
    print(f"Wrote evals/results/{args.label}.json and .md")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
