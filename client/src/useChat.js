import { useRef, useState } from 'react';
import { sendFeedback, streamRecommendation } from './api';

// Conversation state: messages, the session ID and sending, kept apart from the UI.

export const GREETING = {
  sender: 'bot',
  text: "Tell me what you're in the mood for.",
};

const SESSION_KEY = 'elizabeth_session_id';

function loadSessionId() {
  const existing = localStorage.getItem(SESSION_KEY);
  if (existing) return existing;
  const id = crypto.randomUUID();
  localStorage.setItem(SESSION_KEY, id);
  return id;
}

export function useChat() {
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState([GREETING]);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState('');
  const [sessionId, setSessionId] = useState(loadSessionId);
  const inputRef = useRef(null);

  const sendMessage = async () => {
    const query = input.trim();
    if (!query || loading) return;

    setMessages((prev) => [...prev, { sender: 'user', text: query }]);
    setInput('');
    setLoading(true);
    setStatus('Thinking');

    try {
      // The boards animate their own dots, so drop the server's trailing ellipsis.
      const onStatus = (m) => setStatus(m.replace(/[.…]+$/, ''));
      const reply = await streamRecommendation(query, sessionId, onStatus);
      setMessages((prev) => [
        ...prev,
        {
          sender: 'bot', text: reply.message, recommendations: reply.recommendations ?? [],
          requestId: reply.meta?.request_id, query, votes: {},
        },
      ]);
    } catch (err) {
      setMessages((prev) => [...prev, { sender: 'bot', text: err.message, error: true }]);
    } finally {
      setLoading(false);
      setStatus('');
      inputRef.current?.focus();
    }
  };

  // Thumbs up / down / seen on one pick. Clicking the same verdict again undoes it.
  // The vote shows at once and is rolled back if the server doesn't take it.
  const vote = async (messageIndex, rec, verdict) => {
    const message = messages[messageIndex];
    const before = message.votes?.[rec.anilist_id];
    const next = before === verdict ? 'none' : verdict;
    const setVote = (v) => setMessages((prev) => prev.map((m, i) => (
      i === messageIndex ? { ...m, votes: { ...m.votes, [rec.anilist_id]: v } } : m
    )));
    setVote(next === 'none' ? undefined : next);
    try {
      await sendFeedback({ sessionId, rec, verdict: next, requestId: message.requestId, query: message.query });
    } catch {
      setVote(before);
    }
  };

  const startNewChat = () => {
    const id = crypto.randomUUID();
    localStorage.setItem(SESSION_KEY, id);
    setSessionId(id);
    setMessages([GREETING]);
    inputRef.current?.focus();
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  return { input, setInput, messages, loading, status, inputRef, sendMessage, startNewChat, handleKeyDown, vote };
}
