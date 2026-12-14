import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { score, VERDICTS } from '@/lib/format';
import Modal from './Modal';
import { ErrorAlert } from './States';
import { Bone, SkTable } from './Skeleton';

/** Export a target list: the preview gives the row count, columns and a sample; Download confirms. No msisdn is exported. */
export default function ExportDialog({ filters, sort, name = 'target_list', onClose, onDone }) {
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const clean = Object.fromEntries(Object.entries(filters || {}).filter(([, v]) => v !== '' && v != null));
    api.post('/exports/preview', { name, filters: clean, sort }).then(setPreview).catch(setError);
  }, [name, filters, sort]);

  const download = async () => {
    setBusy(true);
    try {
      const blob = await api.post('/exports/confirm', { token: preview.token });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = `${name}.csv`; a.click();
      URL.revokeObjectURL(url);
      onDone?.(preview.rows); onClose();
    } catch (e) { setError(e); }
    setBusy(false);
  };

  return (
    <Modal
      title="Export target list"
      onClose={onClose}
      footer={<>
        <button type="button" className="btn btn-outline-secondary" onClick={onClose}>Cancel</button>
        <button type="button" className="btn btn-primary" onClick={download} disabled={!preview || busy || !preview.rows}>Download CSV</button>
      </>}
    >
      <ErrorAlert error={error} />
      {!preview && !error && <div aria-busy="true" aria-label="Loading the preview"><Bone w="80%" h={12} /><Bone w="55%" h={12} style={{ margin: '9px 0 16px' }} /><SkTable rows={3} cols={[1, 1, 1]} two={false} /></div>}
      {preview && (
        <>
          <p><strong>{preview.rows.toLocaleString('en-US')}</strong> customers will be exported{preview.capped ? ` (the first ${preview.rows.toLocaleString('en-US')} by priority, out of ${preview.matching.toLocaleString('en-US')} matching: narrow the filters to get the rest)` : ''}. Customers are identified by reference only; no phone number or hash leaves the app. The export is logged.</p>
          <p className="caption mb-1">Filters: {Object.entries(preview.filters).filter(([, v]) => v !== '' && v != null).map(([k, v]) => `${k} = ${v}`).join(' · ') || 'none'}</p>
          <p className="caption">Columns: {preview.columns.join(', ')}</p>
          <table className="nv-table">
            <thead><tr><th>Customer</th><th>Zone</th><th className="num">Score</th><th>Verdict</th><th>Action</th></tr></thead>
            <tbody>{preview.sample.map((r) => <tr key={r.customer_ref}><td>{r.customer_ref}</td><td>{r.gouvernorat}</td><td className="num">{score(r.global)}</td><td>{VERDICTS[r.verdict]?.label || '—'}</td><td>{r.action}</td></tr>)}</tbody>
          </table>
        </>
      )}
    </Modal>
  );
}
