import { useState } from 'react';
import { api } from '@/lib/api';
import Modal from './Modal';
import { ErrorAlert } from './States';

const OWNERS = ['Radio team', 'Commercial', 'Customer care', 'Marketing'];
const LABELS = { fix: 'Fix', customers_lifted: 'Customers lifted above 65', cost_tnd: 'Cost (assumption)', payback: 'Payback', label: 'Nature', preset: 'List', rows: 'Customers' };

/** Create an action in two steps: the preview shows exactly what will be stored, then Approve stores it. */
export default function ActionDialog({ kind, target, title: initialTitle, owner: initialOwner, detail, onClose, onDone }) {
  const [title, setTitle] = useState(initialTitle || '');
  const [owner, setOwner] = useState(initialOwner || OWNERS[0]);
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const doPreview = async () => {
    setBusy(true); setError(null);
    try { setPreview(await api.post('/actions/preview', { kind, target, title, owner, detail: detail || {} })); } catch (e) { setError(e); }
    setBusy(false);
  };
  const confirm = async () => {
    setBusy(true); setError(null);
    try { const row = await api.post('/actions/confirm', { token: preview.token }); onDone?.(row); onClose(); } catch (e) { setError(e); setPreview(null); }
    setBusy(false);
  };

  return (
    <Modal
      title={preview ? 'Check and approve' : 'Create action'}
      onClose={onClose}
      footer={preview ? (
        <>
          <button type="button" className="btn btn-outline-secondary" onClick={() => setPreview(null)} disabled={busy}>Back</button>
          <button type="button" className="btn btn-primary" onClick={confirm} disabled={busy}>Approve</button>
        </>
      ) : (
        <>
          <button type="button" className="btn btn-outline-secondary" onClick={onClose}>Cancel</button>
          <button type="button" className="btn btn-primary" onClick={doPreview} disabled={busy || !title.trim()}>Preview</button>
        </>
      )}
    >
      <ErrorAlert error={error} />
      {preview ? (
        <table className="table table-sm mb-0">
          <tbody>
            <tr><th>Target</th><td>{kind} · {target}</td></tr>
            <tr><th>Action</th><td>{preview.preview.title}</td></tr>
            <tr><th>Owner</th><td>{preview.preview.owner}</td></tr>
            <tr><th>Status</th><td>To validate</td></tr>
            {detail && Object.entries(detail).map(([k, v]) => <tr key={k}><th>{LABELS[k] || k.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase())}</th><td>{k.endsWith('_tnd') && typeof v === 'number' ? `${v.toLocaleString('en-US')} TND` : String(v)}</td></tr>)}
          </tbody>
        </table>
      ) : (
        <>
          <p className="caption">Target: {kind} · <strong>{target}</strong></p>
          <div className="mb-3">
            <label className="form-label" htmlFor="act-title">Action</label>
            <input id="act-title" className="form-control" value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div>
            <label className="form-label" htmlFor="act-owner">Owner</label>
            <select id="act-owner" className="form-select" value={owner} onChange={(e) => setOwner(e.target.value)}>
              {[...new Set([owner, ...OWNERS])].map((o) => <option key={o}>{o}</option>)}
            </select>
          </div>
        </>
      )}
    </Modal>
  );
}
