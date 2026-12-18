# Elizabeth AI - Anime Recommendation Agent

![Elizabeth AI](client/public/Elizabeth_AI_in_Minimalist_Style-ai-brush-removebg-awqmls8c.png)

Elizabeth AI is a smart, conversational anime recommendation assistant that helps you discover anime you'll love based on your preferences — powered by large language models and enriched with the [AniList MCP Server](https://github.com/yuna0x0/anilist-mcp) and Linkup Websearch tool.

> Inspired by Elizabeth from *Gintama* — cryptic on the outside, deeply insightful on the inside. Like the original, she never speaks: every answer is written on the sign board she holds up.

---

## 💡 Features

- 🎯 **Refines recommendations** — based on your genre, tone, characters, or art-style preferences  
- 🔍 **Uses AniList MCP Server** — for accurate anime metadata, ratings, and tags
- 🧠 **Context-aware responses** — considers previous conversation history for better suggestions
- 🌐 **Web Search Support** – When AniList alone won’t cut it, Elizabeth taps into web results to stay up to date.
- 🔗 **AniList sign-in** — connect your AniList account and Elizabeth skips what you've already watched and leans toward what you rated highly
- 👍 **Feedback on every pick** — more like this, not for me, or already seen it; it changes what she picks next and feeds the evals
- 🪧 **Sign-board replies** — a short handwritten-style line plus cover art, with earlier signs kept in a history column you can click back through

---

## 🛠️ Tech Stack

- **Frontend**: React + Vite (streams progress over Server-Sent Events; Elizabeth shows each step on her sign while she works)
- **Backend**: FastAPI (Python, fully async)
- **AI Model**: OpenAI GPT-4o-mini by default, configurable per pipeline stage
- **External APIs**: AniList GraphQL and Linkup web search
- **MCP Server**: [AniList MCP Server](https://github.com/yuna0x0/anilist-mcp), used by the Q&A agent with a read-only tool allowlist
- **Agent Framework**: OpenAI Agents SDK (Q&A path only)

---

## 🧠 How it works

Recommendations run through a fixed pipeline rather than a free-roaming agent. Only the yellow steps call an LLM; the light steps are plain code, so they are fast, free and testable.

```mermaid
flowchart TD
    U(["💬 User message + session ID"]) --> UND
    H[("Session history<br/>SQLite")] -. "last 3 turns,<br/>previous intent" .-> UND

    UND["<b>① Understand</b><br/>LLM → structured Intent"] --> MODE{"mode?"}

    MODE -- "chat" --> CHAT["Direct reply"]
    MODE -- "question" --> QA["<b>Q&A agent</b><br/>OpenAI Agents SDK"]
    QA <--> MCP["AniList MCP server<br/>8 read-only tools"]
    QA <--> WEBQ["Linkup web search"]
    MODE -- "recommend / refine" --> RET

    subgraph RET["<b>② Retrieve</b> · in parallel, no LLM"]
        direction LR
        R1["AniList<br/>'similar to' recs"]
        R2["AniList filtered search<br/>themes → real tags"]
        R3["LLM-suggested titles<br/>→ resolved on AniList"]
        R4["Web search → LLM extracts titles<br/>→ resolved on AniList"]
    end

    RET --> FIL["<b>③ Filter</b> · code<br/>constraints · excluded genres<br/>sequels · already shown"]
    FIL --> RANK["<b>④ Rank</b><br/>LLM picks ≤ 3 candidates by ID<br/>with score + reason"]
    RANK --> VAL{"<b>⑤ Validate</b> · code<br/>every ID in<br/>candidate set?"}
    VAL -- "no → retry once" --> RANK
    VAL -- "yes" --> OUT

    CHAT --> OUT
    QA --> OUT
    OUT(["Reply streamed to the UI (SSE)"]) -. "saved" .-> H

    classDef llm fill:#F9C845,stroke:#161616,color:#161616
    classDef code fill:#F1EEE9,stroke:#3A3A39,color:#161616
    classDef agent fill:#3A3A39,stroke:#161616,color:#F1EEE9
    classDef io fill:#161616,stroke:#161616,color:#F1EEE9
    class UND,RANK,R3,R4 llm
    class FIL,VAL,R1,R2,CHAT,MODE code
    class QA agent
    class U,OUT io
```

<sub>🟨 LLM call · ⬜ code · ⬛ agent loop (Q&A only)</sub>

Step by step:

```
① Understand   LLM turns the message into a structured Intent
               (mode, reference titles, genres, theme phrases, constraints)
② Retrieve     in parallel, no LLM: AniList "similar to" recommendations,
               AniList filtered search, the LLM's own suggestions, web search
               → every title is resolved to a real AniList entry
③ Filter       code: constraints, excluded genres, sequels, already-shown titles
④ Rank         LLM picks up to 3 candidates by ID, with a score and reason
⑤ Validate     code: every pick must be a candidate ID, otherwise retry once
```

Factual questions ("who directed Mushishi?") go to a small Q&A agent instead, and small talk is answered directly. Each browser session keeps its own history, so follow-ups like "shorter ones" work.

| | v1 (Flask, multi-agent) | v2 Phase 1 (FastAPI, pipeline) |
|---|---|---|
| Median latency (6 benchmark queries) | 24.7 s | ~6 s |
| LLM calls per recommendation | 5–10, varies | 2 (3 with web search) |
| Titles guaranteed to exist on AniList | no | yes |

---


## 🚀 How to Run Locally

You need API keys for [OpenAI](https://platform.openai.com/api-keys) and [Linkup](https://app.linkup.so).

```bash
git clone https://github.com/guhan-tofu/Elizabeth-v1.git
cd Elizabeth-v1
cp backend/.env.example backend/.env   # then fill in your keys
```

### Option A: Docker (one command)

```bash
docker compose up --build
```

Open http://localhost:5173.

### Option B: Run natively

Requires Python 3.11+ and Node.js 20+ (Node is used to run the AniList MCP server via `npx`).

```bash
# Backend (http://127.0.0.1:8080)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.main

# Frontend (http://localhost:5173), in a second terminal
cd client
npm install
npm run dev
```

### Tests and benchmark

```bash
(cd backend && python -m pytest)          # unit and API tests, no network or API keys needed
python scripts/benchmark.py http://127.0.0.1:8080 --label my-run   # latency on 6 fixed queries, backend must be running
```

### Evals (quality) and traces

Recommendation quality is measured against a golden set of real and synthetic requests in [`backend/evals/golden.json`](backend/evals/golden.json). Each case lists titles that count as good or bad, plus hard requirements (episode counts, years, format, genres).

```bash
cd backend
python -m evals.resolve                      # after editing golden.json: map titles to AniList IDs
python -m evals.run --label my-change --compare baseline   # real API calls, a few cents per run
python -m evals.run --label my-change --repeat 3          # LLM output varies: judge changes over repeats, not one run
```

Results go to `backend/evals/results/<label>.md`: pass rate, share of good / bad / unlabelled picks, constraint violations, latency and tokens, and for each failed case where the good titles went (never retrieved, cut by the filter, or in the pool but not picked). Picks that are on neither list are listed for a person to label.

Every request also writes a trace to the `traces` table in `backend/data/sessions.db`: the interpreted request, every candidate and its source, what the filter dropped and why, the ranker's raw picks, and tokens per LLM call. The response's `meta.request_id` is the key:

```bash
sqlite3 backend/data/sessions.db "SELECT json_extract(trace, '$.stages.filter.dropped') FROM traces WHERE request_id = '<id>';"
```

### Reliability, limits and data

- **AniList rate limit.** AniList allows each server about 30 requests a minute when it is degraded, and a recommendation needs 3–4. Lookups are cached for 24 hours per title (in `sessions.db`), identical requests in flight share one call, and calls are paced to stay under the limit instead of bursting into it.
- **Honest failures.** If AniList is down or rate-limited and nothing was found, Elizabeth's sign says so; she never shows an empty sign as if nothing matched. Every reply has one overall deadline (`REQUEST_TIMEOUT_SECONDS`).
- **Abuse and cost limits.** Per-IP rate limits (`RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_PER_HOUR`), at most `MAX_CONCURRENT_REQUESTS` running at once (others wait up to `QUEUE_WAIT_SECONDS`), and a daily token budget across all users (`DAILY_TOKEN_BUDGET`). Messages are capped at 500 characters. Limits are in memory, for one server process.
- **Retention.** Chats and traces older than `RETENTION_DAYS` (30) are deleted at startup and daily. The OpenAI Agents SDK's upload of run traces to OpenAI is off unless `OPENAI_AGENTS_TRACING=true`.
- **Health.** `GET /health` says the process is up; `GET /health/ready` checks storage, AniList, the MCP server, the daily budget and cache hit counts, and returns 503 if Elizabeth cannot answer.
- **Safety evals.** The golden set includes prompt-injection cases (`inject-*`): leaking the system prompt, off-topic tasks, instructions hidden in a request, adult content, and asking for API keys.
- **Load test.** `TRUST_FORWARDED_FOR=true uvicorn app.main:app --port 8090`, then `python ../scripts/loadtest.py http://127.0.0.1:8090 --users 20 --label my-run` from `backend/` (real API calls). Results go to `benchmarks/load-<label>.json`.

### AniList sign-in and feedback

Sign-in is optional and off until three settings are in `backend/.env`:

1. Create an API client at [anilist.co/settings/developer](https://anilist.co/settings/developer). Set its redirect URL to `http://127.0.0.1:8080/auth/anilist/callback` (or your deployed backend's `/auth/anilist/callback`).
2. Put its id and secret in `ANILIST_CLIENT_ID` and `ANILIST_CLIENT_SECRET`.
3. Generate a key that encrypts stored AniList tokens, and put it in `TOKEN_ENCRYPTION_KEY`:
   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```
4. If the frontend isn't at `http://localhost:5173`, set `FRONTEND_URL`.

How it works: the backend does the OAuth exchange and keeps the AniList token encrypted. AniList tokens can't be limited to read-only and last a year, so the browser never sees it; it gets a separate login token, of which the server stores only a hash. Elizabeth only ever *reads* your list. Signing out deletes the stored AniList token. Changing `TOKEN_ENCRYPTION_KEY` signs everyone out.

When you're signed in, titles on your list (except "planning") are never recommended, and your highly-scored and dropped shows are passed to the understand and rank steps as your taste. Your list is re-read at most every 10 minutes.

Feedback stamps under each cover work for everyone. "Not for me" and "already seen it" hide that title for the rest of the chat (and everywhere, if signed in); "more like this" becomes a taste signal. Every vote is stored with the request it answered:

```bash
cd backend && python -m evals.feedback    # writes evals/results/feedback.md: thumbs-up rate by day, and every
                                          # thumbs-down grouped by request, ready to add to golden.json
```

### Deploying (Vercel) and CI

Production runs as two Vercel projects from this repository: `client/` (Vite, static) and `backend/` (FastAPI as a Vercel Function, see [`backend/vercel.json`](backend/vercel.json)). Vercel functions have no lasting disk and can run as several copies at once, so the backend changes how it runs there:

- **Storage:** with `DATABASE_URL` set (Postgres, e.g. Neon from the Vercel Marketplace), chats, traces, the AniList cache, feedback, logins and rate limits live in Postgres. Without it, everything uses the local SQLite file as before. The code is the same; [`backend/app/db.py`](backend/app/db.py) handles the difference.
- **Cleanup:** a daily Vercel Cron calls `/cron/retention`, authenticated with `CRON_SECRET`, instead of a background loop.
- **Q&A:** the AniList MCP subprocess is off (`VERCEL=1`); questions are answered with web search.
- **Limits:** rate limits are counted in Postgres so all copies share them; the "at most N at once" cap is per copy.

Backend environment variables in Vercel: `OPENAI_API_KEY`, `LINKUP_API_KEY`, `DATABASE_URL` (set by the Neon integration), `CRON_SECRET`, `CORS_ORIGINS` (the frontend URL), and for sign-in `ANILIST_CLIENT_ID`, `ANILIST_CLIENT_SECRET`, `TOKEN_ENCRYPTION_KEY`, `ANILIST_REDIRECT_URI` (`https://<backend>/auth/anilist/callback`, also set on the AniList client) and `FRONTEND_URL`. Frontend: `VITE_API_URL` (the backend URL).

CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs on every pull request: backend tests against SQLite **and** a real Postgres, frontend lint and build. The golden-set evals cost money, so they only run when started by hand from the Actions tab, with `OPENAI_API_KEY` and `LINKUP_API_KEY` as repository secrets.

### Configuration

All backend settings are in [`backend/app/config.py`](backend/app/config.py) and can be overridden with environment variables or `backend/.env`. See [`backend/.env.example`](backend/.env.example) (model per stage, host, port, CORS origins, MCP, web search depth). The frontend reads `VITE_API_URL` (see [`client/.env.example`](client/.env.example)).
