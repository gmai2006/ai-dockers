import React, { useEffect, useRef, useState } from 'react';

const API = '/api';

export default function App() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [sessionId, setSessionId] = useState(null);
  const [health, setHealth] = useState('checking...');
  const [busy, setBusy] = useState(false);
  const [recording, setRecording] = useState(false);
  const [speak, setSpeak] = useState(true);
  const [apiKey, setApiKey] = useState('');
  const [elapsed, setElapsed] = useState(null);
  const recorder = useRef(null);
  const bottom = useRef(null);

  const headers = (extra = {}) => (apiKey ? { 'X-API-Key': apiKey, ...extra } : extra);

  useEffect(() => {
    fetch(`${API}/health`).then((r) => r.json()).then((j) => setHealth(JSON.stringify(j))).catch(() => setHealth('unreachable'));
  }, []);
  useEffect(() => bottom.current?.scrollIntoView({ behavior: 'smooth' }), [messages]);

  const play = (b64, mime) => new Audio(`data:${mime};base64,${b64}`).play().catch(() => {});

  async function playText(text) {
    const r = await fetch(`${API}/v1/tts`, { method: 'POST', headers: headers({ 'Content-Type': 'application/json' }), body: JSON.stringify({ text }) });
    if (r.ok) new Audio(URL.createObjectURL(await r.blob())).play().catch(() => {});
  }

  // streamed text chat (SSE)
  async function send() {
    const text = input.trim();
    if (!text || busy) return;
    setInput('');
    setBusy(true);
    const t0 = performance.now();
    setMessages((m) => [...m, { role: 'user', text }, { role: 'assistant', text: '' }]);
    let reply = '';
    try {
      const r = await fetch(`${API}/v1/chat`, {
        method: 'POST',
        headers: headers({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ message: text, session_id: sessionId, stream: true }),
      });
      if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
      const reader = r.body.getReader();
      const dec = new TextDecoder();
      let buf = '';
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        const lines = buf.split('\n');
        buf = lines.pop();
        for (const line of lines) {
          if (!line.startsWith('data: ') || line.includes('[DONE]')) continue;
          const j = JSON.parse(line.slice(6));
          if (j.session_id) setSessionId(j.session_id);
          if (j.delta) {
            reply += j.delta;
            setMessages((m) => [...m.slice(0, -1), { role: 'assistant', text: reply }]);
          }
          if (j.error) throw new Error(j.error);
        }
      }
      setElapsed(((performance.now() - t0) / 1000).toFixed(1));
      if (speak && reply) playText(reply);
    } catch (e) {
      setMessages((m) => [...m.slice(0, -1), { role: 'error', text: String(e) }]);
    } finally {
      setBusy(false);
    }
  }

  // voice: record, send audio, show transcript + reply, play spoken reply
  async function toggleRecord() {
    if (recording) {
      recorder.current.stop();
      return;
    }
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const rec = new MediaRecorder(stream);
    const chunks = [];
    rec.ondataavailable = (e) => chunks.push(e.data);
    rec.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      setRecording(false);
      setBusy(true);
      const t0 = performance.now();
      const fd = new FormData();
      fd.append('file', new Blob(chunks, { type: rec.mimeType }), 'speech.webm');
      if (sessionId) fd.append('session_id', sessionId);
      try {
        const r = await fetch(`${API}/v1/chat/voice`, { method: 'POST', headers: headers(), body: fd });
        if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
        const j = await r.json();
        setSessionId(j.session_id);
        setMessages((m) => [...m, { role: 'user', text: j.transcript }, { role: 'assistant', text: j.reply }]);
        setElapsed(((performance.now() - t0) / 1000).toFixed(1));
        if (speak) play(j.audio_base64, j.audio_mime);
      } catch (e) {
        setMessages((m) => [...m, { role: 'error', text: String(e) }]);
      } finally {
        setBusy(false);
      }
    };
    rec.start();
    recorder.current = rec;
    setRecording(true);
  }

  function reset() {
    if (sessionId) fetch(`${API}/v1/sessions/${sessionId}`, { method: 'DELETE', headers: headers() });
    setSessionId(null);
    setMessages([]);
  }

  const bubble = (role) => ({
    alignSelf: role === 'user' ? 'flex-end' : 'flex-start',
    background: role === 'user' ? '#2563eb' : role === 'error' ? '#fee2e2' : '#e5e7eb',
    color: role === 'user' ? '#fff' : '#111',
    padding: '8px 12px', borderRadius: 12, maxWidth: '75%', whiteSpace: 'pre-wrap',
  });

  return (
    <div style={{ fontFamily: 'system-ui, sans-serif', maxWidth: 720, margin: '0 auto', padding: 16 }}>
      <h2>Loveland Chat Agent — test console</h2>
      <p style={{ fontSize: 12, color: '#555' }}>
        health: {health} {elapsed && `| last reply: ${elapsed}s`} {sessionId && `| session: ${sessionId.slice(0, 8)}`}
      </p>
      <div style={{ display: 'flex', gap: 12, marginBottom: 8, alignItems: 'center' }}>
        <label><input type="checkbox" checked={speak} onChange={(e) => setSpeak(e.target.checked)} /> speak replies</label>
        <input placeholder="X-API-Key (if set)" value={apiKey} onChange={(e) => setApiKey(e.target.value)} />
        <button onClick={reset}>New chat</button>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, minHeight: 320, border: '1px solid #ddd', borderRadius: 8, padding: 12 }}>
        {messages.length === 0 && <i style={{ color: '#888' }}>Try: “¿Cómo reporto un bache en mi calle?” or “When is trash pickup?”</i>}
        {messages.map((m, i) => <div key={i} style={bubble(m.role)}>{m.text || '…'}</div>)}
        <div ref={bottom} />
      </div>
      <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
        <input style={{ flex: 1, padding: 8 }} value={input} disabled={busy} placeholder="Escribe o type a message…"
               onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && send()} />
        <button onClick={send} disabled={busy}>Send</button>
        <button onClick={toggleRecord} disabled={busy && !recording}>{recording ? 'Stop' : '🎤 Talk'}</button>
      </div>
    </div>
  );
}
