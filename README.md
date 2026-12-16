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

### Configuration

All backend settings are in [`backend/app/config.py`](backend/app/config.py) and can be overridden with environment variables or `backend/.env`. See [`backend/.env.example`](backend/.env.example) (model per stage, host, port, CORS origins, MCP, web search depth). The frontend reads `VITE_API_URL` (see [`client/.env.example`](client/.env.example)).
