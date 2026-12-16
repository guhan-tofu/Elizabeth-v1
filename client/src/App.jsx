import { useEffect, useMemo, useState } from 'react';
import './App.css';
import { useChat } from './useChat';

// A single stage. Elizabeth (the original PNG) holds up one sign:
// the latest reply. A live HTML board is laid exactly over the sign painted in
// the PNG, so her own hand and pole hold whatever the board says.
// Earlier exchanges collect in a history column; clicking one raises that sign again.

const MASCOT = '/elizabeth-mascot.png';

function toTurns(messages) {
  const turns = [];
  let pendingUser = null;
  for (const m of messages) {
    if (m.sender === 'user') pendingUser = m.text;
    else {
      turns.push({ user: pendingUser, bot: m });
      pendingUser = null;
    }
  }
  return { turns, pendingUser };
}

function Cover({ rec }) {
  return (
    <a
      className="b-cover"
      href={rec.site_url ?? `https://anilist.co/anime/${rec.anilist_id}`}
      target="_blank"
      rel="noopener noreferrer"
    >
      <img
        src={rec.cover_image ?? ''}
        alt=""
        onError={(e) => { e.currentTarget.style.visibility = 'hidden'; }}
      />
      <span>{rec.title}</span>
    </a>
  );
}

function Board({ bot, busyText }) {
  if (busyText !== undefined) {
    return (
      <div className="b-board busy" role="status">
        <p className="b-sign-text">{busyText}</p>
      </div>
    );
  }
  const long = (bot.text ?? '').length > 70;
  return (
    <div className={`b-board${bot.error ? ' error' : ''}`}>
      {bot.text && <p className={`b-sign-text${long ? ' long' : ''}`}>{bot.text}</p>}
      {bot.recommendations?.length > 0 && (
        <div className="b-covers">
          {bot.recommendations.map((rec) => <Cover key={rec.anilist_id} rec={rec} />)}
        </div>
      )}
    </div>
  );
}

export default function App() {
  const { input, setInput, messages, loading, status, inputRef, sendMessage, startNewChat, handleKeyDown } = useChat();
  const { turns, pendingUser } = useMemo(() => toTurns(messages), [messages]);
  const [pinned, setPinned] = useState(null); // index of a past turn raised from history
  const [historyOpen, setHistoryOpen] = useState(false);

  // A new message always brings the stage back to the latest sign.
  useEffect(() => { setPinned(null); }, [messages.length]);

  const latest = turns.length - 1;
  const shownIndex = loading ? null : (pinned ?? latest);
  const shown = shownIndex === null ? null : turns[shownIndex];
  const asked = loading ? pendingUser : shown?.user;
  const past = turns.filter((t) => t.user); // the greeting has no question

  const raise = (i) => {
    setPinned(i === latest ? null : i);
    setHistoryOpen(false);
  };

  return (
    <div className="b-app">
      <header className="b-header">
        <span className="b-logo">Elizabeth AI</span>
        <nav className="b-header-actions">
          <button
            className="b-history-toggle"
            onClick={() => setHistoryOpen((v) => !v)}
            aria-expanded={historyOpen}
            aria-controls="b-history"
          >
            Earlier signs ({past.length})
          </button>
          <button className="b-button" onClick={startNewChat} disabled={loading}>New chat</button>
        </nav>
      </header>

      <div className="b-body">
        <aside id="b-history" className={`b-history${historyOpen ? ' open' : ''}`} aria-label="Earlier signs">
          {past.length === 0 ? (
            <p className="b-history-empty">Signs Elizabeth has held up will collect here.</p>
          ) : (
            <ol>
              {turns.map((t, i) => t.user && (
                <li key={i}>
                  <button
                    className={`b-history-item${i === shownIndex ? ' current' : ''}`}
                    onClick={() => raise(i)}
                    aria-current={i === shownIndex ? 'true' : undefined}
                  >
                    <span className="b-history-q">{t.user}</span>
                    <span className="b-history-a">{t.bot.text}</span>
                    {t.bot.recommendations?.length > 0 && (
                      <span className="b-history-thumbs" aria-hidden="true">
                        {t.bot.recommendations.map((r) => <img key={r.anilist_id} src={r.cover_image ?? ''} alt="" />)}
                      </span>
                    )}
                  </button>
                </li>
              ))}
            </ol>
          )}
        </aside>

        <main className="b-stage">
          <div className="b-scene">
            {asked && <p className="b-asked">{asked}</p>}
            {pinned !== null && (
              <button className="b-back" onClick={() => setPinned(null)}>Back to the latest sign</button>
            )}
            <div className="b-elizabeth">
              <div className="b-board-slot" key={loading ? 'busy' : shownIndex} aria-live="polite">
                {loading ? <Board busyText={status} /> : <Board bot={shown.bot} />}
              </div>
              <img className="b-mascot" src={MASCOT} alt="Elizabeth holding up a sign" />
            </div>
          </div>

          <div className="b-composer">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="A show you loved, a genre, a vibe…"
              aria-label="Message Elizabeth"
              disabled={loading}
              maxLength={500}
              rows={1}
            />
            <button className="b-send" onClick={sendMessage} disabled={loading || !input.trim()}>Send</button>
          </div>
        </main>
      </div>
    </div>
  );
}
