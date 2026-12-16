import React, { useEffect, useState } from 'react';

const box = { background: '#1e293b', borderRadius: 8, padding: 16, marginBottom: 16 };
const btn = { background: '#2563eb', color: 'white', border: 0, borderRadius: 6, padding: '8px 16px', cursor: 'pointer' };
const img = { maxWidth: '100%', maxHeight: 420, borderRadius: 6, display: 'block' };

export default function App() {
  const [health, setHealth] = useState(null);
  const [file, setFile] = useState(null);
  const [original, setOriginal] = useState('');
  const [blurred, setBlurred] = useState('');
  const [faces, setFaces] = useState(true);
  const [plates, setPlates] = useState(true);
  const [faceThreshold, setFaceThreshold] = useState(0.15);
  const [lpThreshold, setLpThreshold] = useState(0.15);
  const [format, setFormat] = useState('jpeg');
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const checkHealth = () =>
    fetch('/api/health')
      .then(async (r) => (r.ok ? r.json() : { status: `error ${r.status}` }))
      .then(setHealth)
      .catch(() => setHealth({ status: 'offline' }));

  useEffect(() => {
    checkHealth();
  }, []);

  const pick = (f) => {
    setFile(f);
    setBlurred('');
    setStats(null);
    setOriginal(f ? URL.createObjectURL(f) : '');
  };

  const run = async () => {
    if (!file) return setError('Choose a photo first.');
    setLoading(true);
    setError('');
    setBlurred('');
    setStats(null);
    const t0 = performance.now();
    try {
      const fd = new FormData();
      fd.append('file', file);
      const q = new URLSearchParams({
        blur_faces: faces,
        blur_plates: plates,
        face_threshold: faceThreshold,
        lp_threshold: lpThreshold,
        output_format: format,
      });
      const r = await fetch(`/api/api/v1/anonymize?${q}`, { method: 'POST', body: fd });
      if (!r.ok) {
        const body = await r.json().catch(() => ({}));
        throw new Error(body.detail ? JSON.stringify(body.detail) : `HTTP ${r.status}`);
      }
      setBlurred(URL.createObjectURL(await r.blob()));
      setStats({
        faces: r.headers.get('X-Faces-Blurred'),
        plates: r.headers.get('X-Plates-Blurred'),
        serverMs: r.headers.get('X-Processing-Time-Ms'),
        totalS: ((performance.now() - t0) / 1000).toFixed(2),
      });
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: 1100, margin: '0 auto', padding: 24 }}>
      <h1 style={{ marginBottom: 4 }}>Anonymizer Tester</h1>
      <div style={{ marginBottom: 16, color: '#94a3b8' }}>
        Service: <b data-testid="health">{health ? health.status : 'checking...'}</b>
        {health && health.loaded_models && <> · models <code>{health.loaded_models.join(', ')}</code></>}{' '}
        <button style={{ ...btn, padding: '2px 8px', background: '#334155' }} onClick={checkHealth}>refresh</button>
      </div>

      <div style={box}>
        <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => pick(e.target.files[0] || null)} />
        <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap', marginTop: 12, alignItems: 'center' }}>
          <label><input type="checkbox" checked={faces} onChange={(e) => setFaces(e.target.checked)} /> Blur faces</label>
          <label><input type="checkbox" checked={plates} onChange={(e) => setPlates(e.target.checked)} /> Blur plates</label>
          <label>
            Face threshold{' '}
            <input type="number" min="0" max="1" step="0.05" value={faceThreshold} onChange={(e) => setFaceThreshold(e.target.value)} style={{ width: 64 }} />
          </label>
          <label>
            Plate threshold{' '}
            <input type="number" min="0" max="1" step="0.05" value={lpThreshold} onChange={(e) => setLpThreshold(e.target.value)} style={{ width: 64 }} />
          </label>
          <label>
            Output{' '}
            <select value={format} onChange={(e) => setFormat(e.target.value)}>
              <option value="jpeg">JPEG</option>
              <option value="png">PNG</option>
            </select>
          </label>
          <button style={btn} onClick={run} disabled={loading}>{loading ? 'Blurring...' : 'Anonymize'}</button>
        </div>
      </div>

      {error && <div style={{ ...box, background: '#7f1d1d' }}>{error}</div>}
      {stats && (
        <div style={box} data-testid="stats">
          Faces blurred: <b>{stats.faces}</b> · Plates blurred: <b>{stats.plates}</b> · Server {stats.serverMs} ms ·
          Round trip {stats.totalS} s
        </div>
      )}

      {original && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
          <div style={box}>
            <div style={{ marginBottom: 8 }}>Original</div>
            <img src={original} alt="original" style={img} />
          </div>
          <div style={box}>
            <div style={{ marginBottom: 8 }}>Anonymized</div>
            {blurred ? (
              <>
                <img src={blurred} alt="anonymized" style={img} />
                <a href={blurred} download={`anonymized.${format === 'png' ? 'png' : 'jpg'}`} style={{ color: '#93c5fd' }}>Download</a>
              </>
            ) : (
              <span style={{ color: '#94a3b8' }}>Run "Anonymize"</span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
