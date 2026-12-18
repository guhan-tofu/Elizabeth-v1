FROM python:3.11-slim

# Node is required for the Q&A agent's AniList MCP server (`npx anilist-mcp`).
COPY --from=node:20-bookworm-slim /usr/local/bin/node /usr/local/bin/node
COPY --from=node:20-bookworm-slim /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
 && npm install -g anilist-mcp \
 && npm cache clean --force

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

RUN useradd --create-home app && mkdir -p /app/data && chown app /app/data
USER app

ENV HOST=0.0.0.0 PORT=8080 PYTHONUNBUFFERED=1 SESSIONS_DB_PATH=/app/data/sessions.db
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')"
CMD ["sh", "-c", "uvicorn app.main:app --host $HOST --port $PORT"]
