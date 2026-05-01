import { useState } from 'react'
import { api } from '../utils/api'

export default function SQLWorkbench({ onQueryResult }) {
  const [sql, setSql] = useState('')
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const runQuery = async () => {
    if (!sql.trim()) return
    setLoading(true)
    setError(null)
    try {
      const data = await api('/query', { method: 'POST', body: JSON.stringify({ sql }) })
      setResults(data)
      if (onQueryResult) onQueryResult(data)
    } catch (e) {
      setError(e.error || e.detail || 'Query failed')
      setResults(null)
    }
    setLoading(false)
  }

  const handleKeyDown = (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
      e.preventDefault()
      runQuery()
    }
  }

  return (
    <div className="sql-editor-container">
      <textarea
        className="sql-editor"
        value={sql}
        onChange={e => setSql(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="Write your SQL query here... (Cmd+Enter to run)"
      />
      <div className="sql-actions">
        <button className="btn btn-primary btn-small" onClick={runQuery} disabled={loading || !sql.trim()}>
          {loading ? 'Running...' : 'Run Query'}
        </button>
        <button className="btn btn-outline btn-small" onClick={() => { setSql(''); setResults(null); setError(null) }}>
          Clear
        </button>
        <span style={{ fontSize: 11, color: '#888', alignSelf: 'center', marginLeft: 'auto' }}>
          Cmd+Enter to execute
        </span>
      </div>
      {error && <div className="error-message">{error}</div>}
      {results && results.rows && results.rows.length > 0 && (
        <div className="results-container">
          <div className="results-header">
            <span>Query Results</span>
            <span>{results.rows.length} row{results.rows.length !== 1 ? 's' : ''}</span>
          </div>
          <div className="results-table-wrapper">
            <table className="results-table">
              <thead>
                <tr>{results.columns.map(c => <th key={c}>{c}</th>)}</tr>
              </thead>
              <tbody>
                {results.rows.map((row, i) => (
                  <tr key={i}>{results.columns.map(c => <td key={c}>{row[c]}</td>)}</tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {results && results.rows && results.rows.length === 0 && (
        <div style={{ padding: 16, color: 'var(--text-muted)', fontSize: 13, textAlign: 'center' }}>
          No results returned
        </div>
      )}
    </div>
  )
}
