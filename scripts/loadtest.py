"""Load test: many users asking at once, against a running backend.

Each simulated user gets its own IP through X-Forwarded-For, so start the
server with TRUST_FORWARDED_FOR=true (only ever for a test like this).

Usage (from backend/, with its venv):
    python ../scripts/loadtest.py http://127.0.0.1:8090 --users 20 --label cold
Writes benchmarks/load-<label>.json and prints what each user saw.
Real API calls: roughly one recommendation's cost per user.
"""
import argparse
import asyncio
import json
import statistics
import time
from pathlib import Path

import httpx

# Several users ask the same popular things, as real traffic does.
QUERIES = [
    "something like food wars",
    "anime like Cowboy Bebop",
    "short comedy anime under 13 episodes",
    "something cozy and slice of life to relax with",
    "dark psychological thriller anime from the 2010s",
    "best fantasy romance anime",
    "a movie that will make me cry",
    "sports anime that isn't about volleyball",
]


async def one_user(http: httpx.AsyncClient, base: str, i: int, timeout: float) -> dict:
    query = QUERIES[i % len(QUERIES)]
    headers = {"X-Forwarded-For": f"10.0.0.{i + 1}"}
    start = time.perf_counter()
    statuses, outcome, detail = [], "no reply", ""
    try:
        async with http.stream("POST", f"{base}/recommend/stream", json={"query": query},
                               headers=headers, timeout=timeout) as r:
            if r.status_code != 200:
                body = json.loads(await r.aread())
                outcome, detail = f"http {r.status_code}", body.get("detail", "")
            else:
                async for line in r.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    event = json.loads(line[6:])
                    if event["type"] == "status":
                        statuses.append(event["message"])
                    elif event["type"] == "result":
                        reply = event["reply"]
                        outcome = "ok" if reply["recommendations"] else "empty sign"
                        detail = ", ".join(x["title"] for x in reply["recommendations"])
                    elif event["type"] == "error":
                        outcome, detail = "error sign", event["message"]
    except Exception as e:  # noqa: BLE001
        outcome, detail = "client error", f"{type(e).__name__}: {e}"
    return {"user": i, "query": query, "outcome": outcome, "detail": detail,
            "queued": any(s.startswith("Lots of people") for s in statuses),
            "seconds": round(time.perf_counter() - start, 2)}


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base_url")
    ap.add_argument("--users", type=int, default=20)
    ap.add_argument("--label", default="run")
    ap.add_argument("--timeout", type=float, default=150)
    a = ap.parse_args()

    async with httpx.AsyncClient() as http:
        results = await asyncio.gather(*(one_user(http, a.base_url, i, a.timeout) for i in range(a.users)))
        try:
            ready = (await http.get(f"{a.base_url}/health/ready", timeout=15)).json()
        except Exception as e:  # noqa: BLE001
            ready = {"checks": {"error": f"readiness check failed: {type(e).__name__}"}}

    for r in results:
        print(f"{r['seconds']:6.1f}s  {r['outcome']:<12} {'queued ' if r['queued'] else '       '}"
              f"{r['query'][:38]:<38}  {r['detail'][:70]}")
    times = sorted(r["seconds"] for r in results)
    counts = {o: sum(r["outcome"] == o for r in results) for o in dict.fromkeys(r["outcome"] for r in results)}
    summary = {"users": a.users, "outcomes": counts, "queued": sum(r["queued"] for r in results),
               "median_s": statistics.median(times), "max_s": times[-1],
               "ready": ready.get("checks")}
    print(json.dumps(summary, indent=1))
    out = Path(__file__).resolve().parent.parent / "benchmarks" / f"load-{a.label}.json"
    out.write_text(json.dumps({"summary": summary, "results": results}, indent=1) + "\n")
    print(f"Wrote {out}")


if __name__ == "__main__":
    asyncio.run(main())
