import { useCallback, useEffect, useState } from 'react'
import { ErrorAlert, Loading } from '../src/components/common/States'
import AppLayout from '../src/components/layout/AppLayout'
import { api } from '../src/lib/api'
import { fmtInt } from '../src/lib/format'

// Trust screen. Quality report, formulas, model cards and audit arrive in task F9;
// this first version shows what the backend serves, so the tunnel can be checked.
export default function Trust() {
  const [health, setHealth] = useState(null)
  const [error, setError] = useState(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      setHealth(await api.get('/health', { refresh: true }))
    } catch (e) {
      setError(e)
    }
  }, [])
  useEffect(() => { load() }, [load])

  return (
    <AppLayout title="Trust" breadcrumb={false}>
      <h1 className="nv-page-title">Trust</h1>
      <ErrorAlert error={error} onRetry={load} />
      {!health && !error ? <Loading /> : null}
      {health ? (
        <>
          <p>
            Status <strong>{health.status}</strong> · data mode <strong>{health.data_mode}</strong> · database{' '}
            <strong>{health.database.reachable ? 'reachable' : `unreachable (${health.database.note})`}</strong> · LLM{' '}
            <strong>{health.llm.configured ? health.llm.provider : 'not configured'}</strong>
          </p>
          {health.missing_tables.length ? (
            <div className="alert alert-warning">Tables not available yet: {health.missing_tables.join(', ')}</div>
          ) : null}
          <h2 className="nv-panel-title">Tables served</h2>
          <table className="table table-sm nv-table">
            <thead>
              <tr><th>Table</th><th className="nv-num">Rows</th><th>Updated (UTC)</th><th>Used by</th></tr>
            </thead>
            <tbody>
              {health.tables.map((t) => (
                <tr key={t.name}>
                  <td><code>{t.name}</code></td>
                  <td className="nv-num">{fmtInt(t.rows)}</td>
                  <td>{t.updated_at}</td>
                  <td>{t.used_by || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="nv-source">Source: GET /api/health · folder {health.tables_dir}</p>
        </>
      ) : null}
    </AppLayout>
  )
}
