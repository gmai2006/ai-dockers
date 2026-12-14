import React, { useState, useEffect, useRef } from 'react';

// GLM-OCR tasks. The prompt strings are sent by the gateway (see GET /v1/tasks).
const TASKS = [
  ['text', 'Text Recognition', 'Plain text / Markdown of the whole page'],
  ['table', 'Table Recognition', 'Tables as HTML or Markdown'],
  ['formula', 'Formula Recognition', 'Math formulas as LaTeX'],
  ['figure', 'Figure Recognition', 'Describe charts and figures'],
  ['extract', 'Information Extraction (JSON)', 'Fill in a JSON template from the document'],
];

// JSON templates for information extraction (values left empty; the model fills them in)
const SCHEMAS = {
  Invoice: {
    vendor: '',
    invoice_number: '',
    invoice_date: '',
    line_items: [{ description: '', quantity: '', unit_price: '', amount: '' }],
    subtotal: '',
    tax: '',
    total: '',
    currency: '',
  },
  'ID card (model card example)': {
    id_number: '',
    last_name: '',
    first_name: '',
    date_of_birth: '',
    address: { street: '', city: '', state: '', zip_code: '' },
    dates: { issue_date: '', expiration_date: '' },
    sex: '',
  },
  Receipt: { store_name: '', date: '', items: [{ name: '', price: '' }], total: '', payment_method: '' },
};

const RESULT_TABS = [
  { id: 'preview', label: 'Preview' },
  { id: 'text', label: 'Text' },
  { id: 'pages', label: 'Pages' },
  { id: 'json', label: 'Raw JSON' },
];

// Draws a test invoice with a table and a formula, so every task can be tried without a file.
function makeSampleImage() {
  const c = document.createElement('canvas');
  c.width = 900;
  c.height = 560;
  const g = c.getContext('2d');
  g.fillStyle = '#fff';
  g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = '#111';
  g.font = 'bold 34px sans-serif';
  g.fillText('ACME CLOUD SERVICES', 30, 60);
  g.font = '24px sans-serif';
  g.fillText('Invoice #INV-2026-884', 30, 110);
  g.fillText('Date: December 13, 2026', 30, 145);

  // table
  const x0 = 30, y0 = 180, colW = [400, 120, 160, 160], rowH = 44;
  const rows = [
    ['Description', 'Qty', 'Unit price', 'Amount'],
    ['GPU cluster hosting', '12', '$120.00', '$1,440.00'],
    ['OCR API calls (10k)', '3', '$25.00', '$75.00'],
    ['Support plan', '1', '$85.00', '$85.00'],
  ];
  g.strokeStyle = '#333';
  g.lineWidth = 2;
  rows.forEach((r, i) => {
    let x = x0;
    r.forEach((cell, j) => {
      g.strokeRect(x, y0 + i * rowH, colW[j], rowH);
      g.font = i === 0 ? 'bold 22px sans-serif' : '22px sans-serif';
      g.fillText(cell, x + 10, y0 + i * rowH + 30);
      x += colW[j];
    });
  });
  g.font = 'bold 26px sans-serif';
  g.fillText('Total due: $1,600.00 USD', 30, 410);
  g.font = 'italic 24px serif';
  g.fillText('Tax = 0.08 × Subtotal,   Total = Σ Amountᵢ + Tax', 30, 470);
  return new Promise((resolve) =>
    c.toBlob((b) => resolve(new File([b], 'sample_invoice.png', { type: 'image/png' })), 'image/png')
  );
}

const isPdf = (f) => f && (f.type === 'application/pdf' || f.name.toLowerCase().endsWith('.pdf'));
const looksLikeHtml = (s) => /<(table|tr|td|th|div|p|h\d)\b/i.test(s || '');

export default function App() {
  const [health, setHealth] = useState(null); // null = checking, false = offline, object = /health body
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [task, setTask] = useState('text');
  const [pages, setPages] = useState('');
  const [dpi, setDpi] = useState(200);
  const [schema, setSchema] = useState(JSON.stringify(SCHEMAS.Invoice, null, 2));
  const [loading, setLoading] = useState(false);
  const [elapsed, setElapsed] = useState(null);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [resultTab, setResultTab] = useState('preview');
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
      setError('Please select an image or PDF first.');
      return;
    }
    let endpoint = '/api/v1/ocr';
    const fd = new FormData();
    fd.append('file', file);
    fd.append('dpi', String(dpi));
    if (task === 'extract') {
      try {
        JSON.parse(schema);
      } catch (err) {
        setError(`The JSON template is not valid JSON: ${err.message}`);
        return;
      }
      endpoint = '/api/v1/extract';
      fd.append('schema', schema);
      fd.append('page', String(parseInt(pages, 10) || 1));
    } else {
      fd.append('task', task);
      if (pages.trim()) fd.append('pages', pages.trim());
    }

    setLoading(true);
    setError('');
    setResult(null);
    const t0 = performance.now();
    try {
      const res = await fetch(endpoint, { method: 'POST', body: fd });
      const text = await res.text();
      let data;
      try {
        data = JSON.parse(text);
      } catch {
        throw new Error(`HTTP ${res.status}: ${text.slice(0, 300)}`);
      }
      if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data));
      setResult({ ...data, _kind: task === 'extract' ? 'extract' : 'ocr' });
      setResultTab('preview');
      setElapsed(((performance.now() - t0) / 1000).toFixed(2));
      checkHealth(); // device is known once the model is loaded
    } catch (err) {
      setError(err.message || 'Request failed');
    } finally {
      setLoading(false);
    }
  };

  const outputText =
    result?._kind === 'extract'
      ? result.data
        ? JSON.stringify(result.data, null, 2)
        : result.raw
      : result?.text || '';

  const copyText = async () => {
    await navigator.clipboard.writeText(outputText);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const online = health && health.status === 'ok';
  const badge =
    health === null
      ? 'checking...'
      : health === false
      ? 'Offline'
      : health.ollama !== 'up'
      ? 'Gateway up · Ollama down'
      : !health.model_ready
      ? `Downloading ${health.model}...`
      : `Online · ${health.model}${health.device ? ` · ${health.device}` : ' · not loaded yet'}`;
  const pageRows = result?._kind === 'ocr' ? result.pages || [] : result ? [result] : [];

  return (
    <div style={{ maxWidth: 1200, margin: '0 auto', padding: '24px 16px' }}>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>GLM-OCR — React Test Console</h1>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Proxying <code>/api/*</code> &rarr; <code>gateway:8080</code> &rarr; Ollama <code>glm-ocr</code>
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
            background: online ? '#064e3b' : health === null ? '#334155' : health ? '#78350f' : '#7f1d1d',
            color: online ? '#6ee7b7' : health === null ? '#cbd5e1' : health ? '#fde68a' : '#fca5a5',
          }}
        >
          GLM-OCR: {badge}
        </button>
      </header>

      <form
        onSubmit={handleSubmit}
        style={{ background: '#1e293b', padding: 20, borderRadius: 10, border: '1px solid #334155' }}
      >
        <div style={{ marginBottom: 14 }}>
          <label style={labelStyle}>Upload image (PNG / JPG / WEBP / TIFF / BMP) or PDF, max 20 MB</label>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
            <input
              ref={fileInput}
              type="file"
              accept="image/*,application/pdf,.pdf"
              onChange={(e) => e.target.files?.[0] && pickFile(e.target.files[0])}
              style={{ color: '#e2e8f0' }}
            />
            <button type="button" onClick={useSample} style={secondaryButton}>
              Use sample invoice image
            </button>
            {file && (
              <span style={{ fontSize: 13, color: '#94a3b8' }}>
                {file.name} ({(file.size / 1024).toFixed(0)} KB)
              </span>
            )}
          </div>
        </div>

        <div style={{ display: 'flex', gap: 12, marginBottom: 14, flexWrap: 'wrap' }}>
          <div style={{ flex: 2, minWidth: 260 }}>
            <label style={labelStyle}>Task</label>
            <select value={task} onChange={(e) => setTask(e.target.value)} style={inputStyle}>
              {TASKS.map(([id, name, hint]) => (
                <option key={id} value={id}>
                  {name} — {hint}
                </option>
              ))}
            </select>
          </div>
          {isPdf(file) && (
            <>
              <div style={{ flex: 1, minWidth: 160 }}>
                <label style={labelStyle}>{task === 'extract' ? 'PDF page' : 'PDF pages (e.g. 1-3,5; empty = all)'}</label>
                <input
                  value={pages}
                  onChange={(e) => setPages(e.target.value)}
                  placeholder={task === 'extract' ? '1' : 'all (max 10)'}
                  style={inputStyle}
                />
              </div>
              <div style={{ width: 120 }}>
                <label style={labelStyle}>Render DPI</label>
                <input
                  type="number"
                  min="72"
                  max="400"
                  step="25"
                  value={dpi}
                  onChange={(e) => setDpi(e.target.value)}
                  style={inputStyle}
                />
              </div>
            </>
          )}
        </div>

        {task === 'extract' && (
          <div style={{ marginBottom: 14 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
              <label style={{ ...labelStyle, marginBottom: 0 }}>JSON template (leave values empty)</label>
              {Object.keys(SCHEMAS).map((name) => (
                <button
                  key={name}
                  type="button"
                  onClick={() => setSchema(JSON.stringify(SCHEMAS[name], null, 2))}
                  style={{ ...secondaryButton, padding: '3px 8px', fontSize: 12 }}
                >
                  {name}
                </button>
              ))}
            </div>
            <textarea
              rows={10}
              value={schema}
              onChange={(e) => setSchema(e.target.value)}
              style={{ ...inputStyle, fontFamily: 'monospace', fontSize: 13 }}
            />
          </div>
        )}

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
          {loading ? 'Running GLM-OCR...' : task === 'extract' ? 'Extract JSON' : 'Run OCR'}
        </button>
        {loading && (
          <span style={{ marginLeft: 12, fontSize: 13, color: '#94a3b8' }}>
            The first request loads the model; on CPU a page can take 10–60 s.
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
          <div style={panelStyle}>
            <div style={panelHeader}>
              <span>{isPdf(file) ? 'PDF' : 'Image'}</span>
              {file && <span>{file.name}</span>}
            </div>
            {previewUrl &&
              (isPdf(file) ? (
                <iframe title="pdf" src={previewUrl} style={{ width: '100%', height: 560, border: 0, borderRadius: 6 }} />
              ) : (
                <img src={previewUrl} alt="uploaded" style={{ width: '100%', borderRadius: 6, background: '#fff' }} />
              ))}
          </div>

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
              <span style={{ marginLeft: 'auto', fontSize: 13, color: '#94a3b8' }}>{elapsed && `${elapsed}s`}</span>
            </div>

            {!result && <p style={{ color: '#64748b', fontSize: 14 }}>Run OCR to see results.</p>}

            {result && resultTab === 'preview' && <Preview result={result} text={outputText} />}

            {result && resultTab === 'text' && (
              <>
                <textarea readOnly rows={18} value={outputText} style={{ ...inputStyle, fontFamily: 'monospace' }} />
                <button type="button" onClick={copyText} style={{ ...secondaryButton, marginTop: 8 }}>
                  {copied ? 'Copied!' : 'Copy'}
                </button>
              </>
            )}

            {result && resultTab === 'pages' && (
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
                <thead>
                  <tr style={{ color: '#94a3b8', textAlign: 'left' }}>
                    <th style={cell}>Page</th>
                    <th style={cell}>Image px</th>
                    <th style={cell}>Prompt tok</th>
                    <th style={cell}>Output tok</th>
                    <th style={{ ...cell, textAlign: 'right' }}>Time</th>
                  </tr>
                </thead>
                <tbody>
                  {pageRows.map((p) => (
                    <tr key={p.page}>
                      <td style={cell}>{p.page}</td>
                      <td style={cell}>{p.image_size ? p.image_size.join(' × ') : '-'}</td>
                      <td style={cell}>{p.prompt_tokens ?? '-'}</td>
                      <td style={cell}>{p.output_tokens ?? '-'}</td>
                      <td style={{ ...cell, textAlign: 'right' }}>{(p.elapsed_ms / 1000).toFixed(1)}s</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}

            {result && resultTab === 'json' && (
              <pre style={{ margin: 0, maxHeight: 520, overflow: 'auto', fontSize: 12, color: '#a5f3fc' }}>
                {JSON.stringify(result, (k, v) => (k === '_kind' ? undefined : v), 2)}
              </pre>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// Renders the model output: HTML tables in a sandboxed iframe (no scripts), JSON / text as monospace.
function Preview({ result, text }) {
  if (result._kind === 'extract') {
    return (
      <>
        <div style={{ fontSize: 13, marginBottom: 8, color: result.valid_json ? '#6ee7b7' : '#fca5a5' }}>
          {result.valid_json ? 'Valid JSON returned' : 'Model output is not valid JSON (raw text shown)'}
        </div>
        <pre style={preStyle}>{text}</pre>
      </>
    );
  }
  if (looksLikeHtml(text)) {
    const doc = `<!doctype html><html><head><style>
      body{font-family:system-ui,sans-serif;font-size:14px;color:#111;background:#fff;margin:12px}
      table{border-collapse:collapse;margin:8px 0}td,th{border:1px solid #999;padding:4px 8px}
    </style></head><body>${text}</body></html>`;
    return <iframe title="preview" sandbox="" srcDoc={doc} style={{ width: '100%', height: 520, border: 0, borderRadius: 6, background: '#fff' }} />;
  }
  return <pre style={preStyle}>{text || '(empty output)'}</pre>;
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
const preStyle = {
  margin: 0,
  maxHeight: 520,
  overflow: 'auto',
  whiteSpace: 'pre-wrap',
  fontSize: 13,
  padding: 12,
  borderRadius: 6,
  background: '#0f172a',
  color: '#e2e8f0',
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
