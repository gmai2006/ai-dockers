import React, { useEffect, useState } from 'react';

const DEFAULT_TYPES = JSON.stringify(
  [
    { code: 'POTHOLE', name: 'Pothole', description: 'A hole or crack in the road surface' },
    { code: 'GRAFFITI', name: 'Graffiti', description: 'Paint or tags on a wall, sign or bridge' },
    { code: 'STREETLIGHT', name: 'Streetlight out', description: 'A street lamp that is broken or dark' },
    { code: 'DUMPING', name: 'Illegal dumping', description: 'Furniture, trash or debris left on public land' },
    { code: 'TREE', name: 'Fallen tree or branch', description: 'A tree or limb blocking a street or sidewalk' },
  ],
  null,
  2
);

const box = { background: '#1e293b', borderRadius: 8, padding: 16, marginBottom: 16 };
const btn = { background: '#2563eb', color: 'white', border: 0, borderRadius: 6, padding: '8px 16px', cursor: 'pointer' };

export default function App() {
  const [health, setHealth] = useState(null);
  const [tab, setTab] = useState('suggest');
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState('');
  const [prompt, setPrompt] = useState('Describe this photo in two or three sentences. Mention any damage or hazard.');
  const [types, setTypes] = useState(DEFAULT_TYPES);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [elapsed, setElapsed] = useState(null);

  const checkHealth = () =>
    fetch('/api/health')
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => setHealth({ status: 'offline' }));

  useEffect(() => {
    checkHealth();
  }, []);

  const pick = (f) => {
    setFile(f);
    setResult(null);
    setPreview(f ? URL.createObjectURL(f) : '');
  };

  const run = async () => {
    if (!file) return setError('Choose a photo first.');
    setLoading(true);
    setError('');
    setResult(null);
    const t0 = performance.now();
    try {
      const fd = new FormData();
      fd.append('file', file);
      let url = '/api/v1/describe-image';
      if (tab === 'describe') fd.append('prompt', prompt);
      else {
        JSON.parse(types); // fail early on bad JSON
        fd.append('types', types);
        url = '/api/v1/suggest-type';
      }
      const r = await fetch(url, { method: 'POST', body: fd });
      const body = await r.json();
      if (!r.ok) throw new Error(body.detail || `HTTP ${r.status}`);
      setResult(body);
      setElapsed(((performance.now() - t0) / 1000).toFixed(1));
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: 960, margin: '0 auto', padding: 24 }}>
      <h1 style={{ marginBottom: 4 }}>Vision Gateway Tester</h1>
      <div style={{ marginBottom: 16, color: '#94a3b8' }}>
        Gateway: <b data-testid="health">{health ? health.status : 'checking...'}</b>
        {health && health.model && <> · model <code>{health.model}</code> {health.model_ready ? '(ready)' : '(not pulled yet)'}</>}
        {' '}
        <button style={{ ...btn, padding: '2px 8px', background: '#334155' }} onClick={checkHealth}>refresh</button>
      </div>

      <div style={{ marginBottom: 16 }}>
        {[
          ['suggest', '1. Suggest request type'],
          ['describe', '2. Describe image'],
        ].map(([id, label]) => (
          <button
            key={id}
            onClick={() => { setTab(id); setResult(null); setError(''); }}
            style={{ ...btn, marginRight: 8, background: tab === id ? '#2563eb' : '#334155' }}
          >
            {label}
          </button>
        ))}
      </div>

      <div style={box}>
        <input type="file" accept="image/*" onChange={(e) => pick(e.target.files[0] || null)} />
        {preview && <img src={preview} alt="selected" style={{ display: 'block', maxWidth: '100%', maxHeight: 320, marginTop: 12, borderRadius: 6 }} />}
      </div>

      <div style={box}>
        {tab === 'describe' ? (
          <>
            <label>Prompt</label>
            <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={3} style={{ width: '100%', marginTop: 6 }} />
          </>
        ) : (
          <>
            <label>Request types (JSON: code, name, description)</label>
            <textarea value={types} onChange={(e) => setTypes(e.target.value)} rows={12} style={{ width: '100%', marginTop: 6, fontFamily: 'monospace' }} />
          </>
        )}
        <div style={{ marginTop: 12 }}>
          <button style={btn} onClick={run} disabled={loading}>
            {loading ? 'Running (CPU: can take a minute)...' : 'Run'}
          </button>
        </div>
      </div>

      {error && <div style={{ ...box, background: '#7f1d1d' }}>{error}</div>}
      {result && (
        <div style={box}>
          <div style={{ color: '#94a3b8', marginBottom: 8 }}>
            {result.model} · {elapsed}s
          </div>
          {result.description && <p style={{ whiteSpace: 'pre-wrap' }}>{result.description}</p>}
          {result.suggestions && (
            <table style={{ borderCollapse: 'collapse' }}>
              <tbody>
                {result.suggestions.map((s) => (
                  <tr key={s.code}>
                    <td style={{ padding: '4px 16px 4px 0' }}><code>{s.code}</code></td>
                    <td>{Math.round(s.confidence * 100)}%</td>
                  </tr>
                ))}
                {result.suggestions.length === 0 && <tr><td>No suggestion</td></tr>}
              </tbody>
            </table>
          )}
          <details style={{ marginTop: 12 }}>
            <summary>Raw JSON</summary>
            <pre>{JSON.stringify(result, null, 2)}</pre>
          </details>
        </div>
      )}
    </div>
  );
}
