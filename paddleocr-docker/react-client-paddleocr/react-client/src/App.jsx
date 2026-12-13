import React, { useState, useEffect, useRef } from 'react';

// PaddleOCR 3.x language codes (a new language downloads its model on first use)
const LANGS = [
  ['en', 'English'],
  ['ch', 'Chinese (Simplified) + English'],
  ['chinese_cht', 'Chinese (Traditional)'],
  ['japan', 'Japanese'],
  ['korean', 'Korean'],
  ['fr', 'French'],
  ['german', 'German'],
  ['es', 'Spanish'],
  ['it', 'Italian'],
  ['pt', 'Portuguese'],
  ['ru', 'Russian'],
  ['ar', 'Arabic'],
  ['hi', 'Hindi'],
  ['latin', 'Latin script (generic)'],
  ['cyrillic', 'Cyrillic script (generic)'],
];

const RESULT_TABS = [
  { id: 'text', label: 'Text' },
  { id: 'lines', label: 'Lines' },
  { id: 'json', label: 'Raw JSON' },
];

// Draws a small test document on a canvas, so the API can be tried without a file.
function makeSampleImage() {
  const c = document.createElement('canvas');
  c.width = 820;
  c.height = 360;
  const g = c.getContext('2d');
  g.fillStyle = '#fff';
  g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = '#111';
  g.font = 'bold 34px sans-serif';
  g.fillText('ACME CLOUD SERVICES', 30, 60);
  g.font = '26px sans-serif';
  g.fillText('Invoice #INV-2026-884', 30, 120);
  g.fillText('Date: November 23, 2026', 30, 165);
  g.fillText('CPU cluster hosting (annual)   $1,450.00', 30, 230);
  g.font = 'bold 28px sans-serif';
  g.fillText('Total due: $1,450.00 USD', 30, 300);
  return new Promise((resolve) =>
    c.toBlob((b) => resolve(new File([b], 'sample_invoice.png', { type: 'image/png' })), 'image/png')
  );
}

export default function App() {
  const [health, setHealth] = useState(null); // null = checking, false = offline, object = /health body
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [imgSize, setImgSize] = useState(null);
  const [lang, setLang] = useState('en');
  const [minScore, setMinScore] = useState(0);
  const [loading, setLoading] = useState(false);
  const [elapsed, setElapsed] = useState(null);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [resultTab, setResultTab] = useState('text');
  const [hovered, setHovered] = useState(null);
  const [copied, setCopied] = useState(false);
  const fileInput = useRef(null);

  const checkHealth = () => {
    setHealth(null);
    fetch('/api/health')
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then(setHealth)
      .catch(() => setHealth(false));
  };

  useEffect(checkHealth, []);

  useEffect(() => {
    if (!file) return undefined;
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const pickFile = (f) => {
    setFile(f);
    setImgSize(null);
    setResult(null);
    setError('');
    setElapsed(null);
  };

  const useSample = async () => {
    pickFile(await makeSampleImage());
    if (fileInput.current) fileInput.current.value = '';
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      setError('Please select an image first.');
      return;
    }
    setLoading(true);
    setError('');
    setResult(null);
    const t0 = performance.now();
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('lang', lang);
      fd.append('min_score', String(minScore));
      const res = await fetch('/api/ocr', { method: 'POST', body: fd });
      const text = await res.text();
      let data;
      try {
        data = JSON.parse(text);
      } catch {
        throw new Error(`HTTP ${res.status}: ${text.slice(0, 300)}`);
      }
      if (!res.ok) throw new Error(data.detail || JSON.stringify(data));
      setResult(data);
      setElapsed(((performance.now() - t0) / 1000).toFixed(2));
      checkHealth(); // refresh loaded languages
    } catch (err) {
      setError(err.message || 'Request failed');
    } finally {
      setLoading(false);
    }
  };

  const copyText = async () => {
    await navigator.clipboard.writeText(result?.text || '');
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const lines = result?.lines || [];
  const avgScore = lines.length ? lines.reduce((s, l) => s + l.score, 0) / lines.length : null;
  const online = health && health.status === 'ok';

  return (
    <div style={{ maxWidth: 1100, margin: '0 auto', padding: '24px 16px' }}>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>PaddleOCR — React Test Console</h1>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Proxying <code>/api/*</code> &rarr; <code>paddleocr:8000</code>
          </p>
        </div>
        <button
          onClick={checkHealth}
          title="Re-check /health"
          style={{
            padding: '6px 12px',
            borderRadius: 999,
            fontSize: 13,
            fontWeight: 600,
            border: 'none',
            cursor: 'pointer',
            background: online ? '#064e3b' : health === null ? '#334155' : '#7f1d1d',
            color: online ? '#6ee7b7' : health === null ? '#cbd5e1' : '#fca5a5',
          }}
        >
          PaddleOCR:{' '}
          {health === null
            ? 'checking...'
            : online
            ? `Online · ${health.device} · langs: ${(health.loaded_langs || []).join(', ') || '-'}`
            : 'Offline'}
        </button>
      </header>

      <form
        onSubmit={handleSubmit}
        style={{ background: '#1e293b', padding: 20, borderRadius: 10, border: '1px solid #334155' }}
      >
        <div style={{ marginBottom: 14 }}>
          <label style={labelStyle}>Upload Image (PNG / JPG / BMP / TIFF / WEBP, max 20 MB)</label>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
            <input
              ref={fileInput}
              type="file"
              accept="image/*"
              onChange={(e) => e.target.files?.[0] && pickFile(e.target.files[0])}
              style={{ color: '#e2e8f0' }}
            />
            <button type="button" onClick={useSample} style={secondaryButton}>
              Use sample invoice image
            </button>
            {file && <span style={{ fontSize: 13, color: '#94a3b8' }}>{file.name} ({(file.size / 1024).toFixed(0)} KB)</span>}
          </div>
        </div>

        <div style={{ display: 'flex', gap: 12, marginBottom: 14 }}>
          <div style={{ flex: 1 }}>
            <label style={labelStyle}>Language</label>
            <select value={lang} onChange={(e) => setLang(e.target.value)} style={inputStyle}>
              {LANGS.map(([code, name]) => (
                <option key={code} value={code}>
                  {code} — {name}
                </option>
              ))}
            </select>
          </div>
          <div style={{ width: 200 }}>
            <label style={labelStyle}>Min Confidence (0 – 1)</label>
            <input
              type="number"
              step="0.05"
              min="0"
              max="1"
              value={minScore}
              onChange={(e) => setMinScore(e.target.value)}
              style={inputStyle}
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={loading}
          style={{
            padding: '10px 18px',
            borderRadius: 6,
            border: 'none',
            background: loading ? '#475569' : '#10b981',
            color: '#fff',
            fontWeight: 600,
            cursor: loading ? 'not-allowed' : 'pointer',
          }}
        >
          {loading ? 'Running OCR...' : 'Extract Text'}
        </button>
        {loading && lang !== 'en' && (
          <span style={{ marginLeft: 12, fontSize: 13, color: '#94a3b8' }}>
            First use of a language downloads its model; this can take a minute.
          </span>
        )}
      </form>

      {error && (
        <div style={{ marginTop: 16, padding: 14, borderRadius: 8, background: '#7f1d1d', color: '#fecaca' }}>
          <strong>Error:</strong> {error}
        </div>
      )}

      {(previewUrl || result) && (
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) minmax(0,1fr)', gap: 16, marginTop: 16 }}>
          {/* Image with detected boxes */}
          <div style={panelStyle}>
            <div style={panelHeader}>
              <span>Image {result ? `· ${lines.length} boxes detected` : ''}</span>
              {imgSize && (
                <span>
                  {imgSize.w} × {imgSize.h}px
                </span>
              )}
            </div>
            {previewUrl && (
              <div style={{ position: 'relative', lineHeight: 0 }}>
                <img
                  src={previewUrl}
                  alt="uploaded"
                  onLoad={(e) => setImgSize({ w: e.target.naturalWidth, h: e.target.naturalHeight })}
                  style={{ width: '100%', borderRadius: 6, background: '#fff' }}
                />
                {result && imgSize && (
                  <svg
                    viewBox={`0 0 ${imgSize.w} ${imgSize.h}`}
                    preserveAspectRatio="none"
                    style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }}
                  >
                    {lines.map((l, i) => (
                      <polygon
                        key={i}
                        points={(l.box || []).map((p) => p.join(',')).join(' ')}
                        onMouseEnter={() => setHovered(i)}
                        onMouseLeave={() => setHovered(null)}
                        style={{
                          fill: hovered === i ? 'rgba(250,204,21,0.35)' : 'rgba(16,185,129,0.12)',
                          stroke: hovered === i ? '#facc15' : '#10b981',
                          strokeWidth: Math.max(2, imgSize.w / 400),
                          cursor: 'pointer',
                        }}
                      >
                        <title>
                          {l.text} ({l.score})
                        </title>
                      </polygon>
                    ))}
                  </svg>
                )}
              </div>
            )}
          </div>

          {/* Results */}
          <div style={panelStyle}>
            <div style={{ display: 'flex', gap: 6, marginBottom: 10, alignItems: 'center' }}>
              {RESULT_TABS.map((t) => (
                <button
                  key={t.id}
                  onClick={() => setResultTab(t.id)}
                  style={{
                    ...tabButton,
                    background: resultTab === t.id ? '#2563eb' : '#0f172a',
                    color: resultTab === t.id ? '#fff' : '#cbd5e1',
                  }}
                >
                  {t.label}
                </button>
              ))}
              <span style={{ marginLeft: 'auto', fontSize: 13, color: '#94a3b8' }}>
                {elapsed && `${elapsed}s`}
                {avgScore !== null && ` · avg conf ${(avgScore * 100).toFixed(1)}%`}
              </span>
            </div>

            {!result && <p style={{ color: '#64748b', fontSize: 14 }}>Run OCR to see results.</p>}

            {result && resultTab === 'text' && (
              <>
                <textarea readOnly rows={16} value={result.text} style={{ ...inputStyle, fontFamily: 'monospace' }} />
                <button type="button" onClick={copyText} style={{ ...secondaryButton, marginTop: 8 }}>
                  {copied ? 'Copied!' : 'Copy text'}
                </button>
              </>
            )}

            {result && resultTab === 'lines' && (
              <div style={{ maxHeight: 420, overflowY: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
                  <thead>
                    <tr style={{ color: '#94a3b8', textAlign: 'left' }}>
                      <th style={cell}>#</th>
                      <th style={cell}>Text</th>
                      <th style={{ ...cell, textAlign: 'right' }}>Confidence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {lines.map((l, i) => (
                      <tr
                        key={i}
                        onMouseEnter={() => setHovered(i)}
                        onMouseLeave={() => setHovered(null)}
                        style={{ background: hovered === i ? '#334155' : 'transparent' }}
                      >
                        <td style={{ ...cell, color: '#64748b' }}>{i + 1}</td>
                        <td style={cell}>{l.text}</td>
                        <td
                          style={{
                            ...cell,
                            textAlign: 'right',
                            color: l.score >= 0.9 ? '#6ee7b7' : l.score >= 0.7 ? '#fde68a' : '#fca5a5',
                          }}
                        >
                          {(l.score * 100).toFixed(1)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {result && resultTab === 'json' && (
              <pre style={{ margin: 0, maxHeight: 420, overflow: 'auto', fontSize: 12, color: '#a5f3fc' }}>
                {JSON.stringify(result, null, 2)}
              </pre>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

const labelStyle = { display: 'block', marginBottom: 6, fontSize: 13, color: '#94a3b8', fontWeight: 500 };
const inputStyle = {
  width: '100%',
  boxSizing: 'border-box',
  padding: '8px 10px',
  borderRadius: 6,
  border: '1px solid #475569',
  background: '#0f172a',
  color: '#f8fafc',
  fontSize: 14,
};
const panelStyle = { padding: 16, borderRadius: 8, background: '#1e293b', border: '1px solid #334155' };
const panelHeader = { display: 'flex', justifyContent: 'space-between', marginBottom: 8, fontSize: 13, color: '#94a3b8' };
const secondaryButton = {
  padding: '6px 12px',
  borderRadius: 6,
  border: '1px solid #475569',
  background: '#0f172a',
  color: '#cbd5e1',
  cursor: 'pointer',
  fontSize: 13,
};
const tabButton = { padding: '6px 12px', borderRadius: 6, border: '1px solid #334155', cursor: 'pointer', fontSize: 13 };
const cell = { padding: '6px 8px', borderBottom: '1px solid #334155' };
