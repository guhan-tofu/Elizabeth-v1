# Elizabeth AI - Anime Recommendation Agent

![Elizabeth AI](client/public/Elizabeth_AI_in_Minimalist_Style-ai-brush-removebg-awqmls8c.png)

Elizabeth AI is a smart, conversational anime recommendation assistant that helps you discover anime you'll love based on your preferences — powered by large language models and enriched with the [AniList MCP Server](https://github.com/yuna0x0/anilist-mcp) and Linkup Websearch tool.

> Inspired by Elizabeth from *Gintama* — cryptic on the outside, deeply insightful on the inside.

---

## 💡 Features

- 🎯 **Refines recommendations** — based on your genre, tone, characters, or art-style preferences  
- 🔍 **Uses AniList MCP Server** — for accurate anime metadata, ratings, and tags
- 🧠 **Context-aware responses** — considers previous conversation history for better suggestions
- 🌐 **Web Search Support** – When AniList alone won’t cut it, Elizabeth taps into web results to stay up to date.
- ✨ **Customizable output format** — clear, ranked, and formatted anime suggestions

---

## 🛠️ Tech Stack

- **Frontend**: React.js  
- **Backend**: Flask (Python)  
- **AI Model**: OpenAI GPT-4o-mini (via OpenAI SDK)  
- **External API**: AniList GraphQL and Linkup Websearch
- **MCP Server**: [AniList MCP Server](https://github.com/yuna0x0/anilist-mcp)
- **Agent Framework**: OpenAI Agents SDK  

---


## Examples 

![Eg_1](client/public/ex1.png)
![Eg_2](client/public/ex4.png)

## 🚀 How to Run Locally

You need API keys for [OpenAI](https://platform.openai.com/api-keys) and [Linkup](https://app.linkup.so).

```bash
git clone https://github.com/guhan-tofu/Elizabeth-v1.git
cd Elizabeth-v1
cp flask-server/.env.example flask-server/.env   # then fill in your keys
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
cd flask-server
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py

# Frontend (http://localhost:5173), in a second terminal
cd client
npm install
npm run dev
```

### Configuration

All backend settings are in [`flask-server/config.py`](flask-server/config.py) and can be overridden with environment variables or `flask-server/.env`. See [`flask-server/.env.example`](flask-server/.env.example) (model, host, port, CORS origins, timeouts). The frontend reads `VITE_API_URL` (see [`client/.env.example`](client/.env.example)).
