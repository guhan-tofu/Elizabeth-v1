const API_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8080';
const TIMEOUT_MS = 120_000;
const LOGIN_KEY = 'elizabeth_login';

// ---------- AniList sign-in ----------
// The backend keeps the AniList token. The browser only holds our own login
// token, which arrives once in the URL fragment after sign-in.

export const loginUrl = `${API_URL}/auth/anilist/login`;

/** Call once on page load: picks up #login=… or #login_error=… and clears the address bar. */
export function takeLoginFromUrl() {
  const params = new URLSearchParams(window.location.hash.slice(1));
  const login = params.get('login');
  const error = params.get('login_error');
  if (login) localStorage.setItem(LOGIN_KEY, login);
  if (login || error) window.history.replaceState(null, '', window.location.pathname + window.location.search);
  return error;
}

function authHeaders() {
  const login = localStorage.getItem(LOGIN_KEY);
  return login ? { Authorization: `Bearer ${login}` } : {};
}

/** { login_enabled, user: {name, avatar, anilist_id} | null }. Never throws. */
export async function fetchMe() {
  try {
    const res = await fetch(`${API_URL}/auth/me`, { headers: authHeaders() });
    const me = await res.json();
    if (!me.user) localStorage.removeItem(LOGIN_KEY); // expired or signed out elsewhere
    return me;
  } catch {
    return { login_enabled: false, user: null };
  }
}

export async function logout() {
  try {
    await fetch(`${API_URL}/auth/logout`, { method: 'POST', headers: authHeaders() });
  } finally {
    localStorage.removeItem(LOGIN_KEY);
  }
}

/** verdict: 'up' | 'down' | 'seen' | 'none' (undo). Throws a user-safe Error on failure. */
export async function sendFeedback({ sessionId, rec, verdict, requestId, query }) {
  const res = await fetch(`${API_URL}/feedback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body: JSON.stringify({
      session_id: sessionId, anilist_id: rec.anilist_id, title: rec.title, verdict,
      request_id: requestId ?? null, query: query ?? null,
    }),
  });
  if (!res.ok) throw new Error("Couldn't save that. Try again.");
}

// ---------- recommendations ----------

/**
 * POST /recommend/stream and parse Server-Sent Events.
 * Calls onStatus(message) for progress updates; resolves with the final reply.
 * Throws an Error whose message is safe to show the user.
 */
export async function streamRecommendation(query, sessionId, onStatus) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);

  let res;
  try {
    res = await fetch(`${API_URL}/recommend/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify({ query, session_id: sessionId }),
      signal: controller.signal,
    });
  } catch (err) {
    clearTimeout(timer);
    throw new Error(
      err.name === 'AbortError'
        ? 'That took too long. Please try again.'
        : "I can't reach the server. Is the backend running?"
    );
  }

  if (!res.ok) {
    clearTimeout(timer);
    let detail = 'Something went wrong. Please try again.';
    try {
      const body = await res.json();
      if (typeof body.detail === 'string') detail = body.detail;
      else if (res.status === 422) detail = 'Please enter a message (up to 500 characters).';
    } catch { /* keep default */ }
    throw new Error(detail);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split('\n\n');
      buffer = events.pop();
      for (const raw of events) {
        const line = raw.split('\n').find((l) => l.startsWith('data: '));
        if (!line) continue;
        const event = JSON.parse(line.slice(6));
        if (event.type === 'status') onStatus(event.message);
        else if (event.type === 'result') return event.reply;
        else if (event.type === 'error') throw new Error(event.message);
      }
    }
  } catch (err) {
    if (err.name === 'AbortError') throw new Error('That took too long. Please try again.');
    throw err;
  } finally {
    clearTimeout(timer);
  }
  throw new Error('The connection closed before a reply arrived. Please try again.');
}
