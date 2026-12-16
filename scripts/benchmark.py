"""Latency benchmark for the /recommend endpoint (works against v1 and v2).

Usage:
    python scripts/benchmark.py http://127.0.0.1:8080 --label v1
Writes results to benchmarks/<label>.json and prints median / p90 / max.
"""
import argparse
import json
import statistics
import time
import urllib.request
from pathlib import Path

QUERIES = [
    "anime like Cowboy Bebop",
    "best fantasy romance anime",
    "short comedy anime under 13 episodes",
    "anime with frogs that run a tea shop",
    "dark psychological thriller anime from the 2010s",
    "something cozy and slice of life to relax with",
]


def run(base_url: str, query: str, timeout: float) -> dict:
    body = json.dumps({"query": query}).encode()
    req = urllib.request.Request(
        f"{base_url}/recommend", data=body, headers={"Content-Type": "application/json"}
    )
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read())
        ok = True
    except Exception as e:  # noqa: BLE001 - we record any failure
        payload, ok = {"error": str(e)}, False
    return {"query": query, "ok": ok, "seconds": round(time.perf_counter() - start, 2), "response": payload}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("base_url")
    p.add_argument("--label", required=True)
    p.add_argument("--timeout", type=float, default=180)
    args = p.parse_args()

    results = []
    for q in QUERIES:
        r = run(args.base_url, q, args.timeout)
        print(f"{r['seconds']:6.1f}s  {'ok ' if r['ok'] else 'ERR'}  {q}", flush=True)
        results.append(r)

    times = sorted(r["seconds"] for r in results if r["ok"])
    summary = {
        "label": args.label,
        "n": len(results),
        "errors": sum(not r["ok"] for r in results),
        "median_s": statistics.median(times) if times else None,
        "p90_s": times[max(0, round(0.9 * len(times)) - 1)] if times else None,
        "max_s": max(times) if times else None,
    }
    print(json.dumps(summary, indent=2))
    out = Path(__file__).resolve().parent.parent / "benchmarks" / f"{args.label}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "results": results}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
