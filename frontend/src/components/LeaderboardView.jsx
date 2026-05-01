import { useState, useEffect } from 'react'
import { api } from '../utils/api'
import { formatTime } from '../utils/helpers'

export default function LeaderboardView() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [caseFilter, setCaseFilter] = useState('all')

  useEffect(() => {
    const param = caseFilter !== 'all' ? `?case_id=${caseFilter}` : ''
    api(`/leaderboard${param}`).then(d => { setData(d.leaderboard); setLoading(false) }).catch(() => setLoading(false))
  }, [caseFilter])

  const rankClass = (i) => i === 0 ? 'gold' : i === 1 ? 'silver' : i === 2 ? 'bronze' : ''

  const filteredData = data

  const renderStars = (player) => {
    const ftc = player.first_try_cases
    if (!ftc) return null
    const caseIds = ftc.split(',').filter(Boolean)
    return caseIds.map((cid, i) => (
      <span key={i} className="first-try-icon" title={`First-try: ${cid}`}>
        <svg width="12" height="12" viewBox="0 0 24 24" fill="#FFB800" stroke="none"><path d="M12 2l2.4 7.2L22 12l-7.6 2.8L12 22l-2.4-7.2L2 12l7.6-2.8L12 2z"/></svg>
      </span>
    ))
  }

  return (
    <div className="leaderboard">
      <div className="leaderboard-header">
        <div>
          <h2>Global Leaderboard</h2>
          <p>Top detectives across all of Lakeview City</p>
        </div>
        <select className="leaderboard-filter" value={caseFilter} onChange={e => setCaseFilter(e.target.value)}>
          <option value="all">All Cases</option>
          <option value="spark-001">The Missing Spark Trophy</option>
          <option value="impostor-002">The Impostor Account</option>
          <option value="lurgy-003">The Lakeview Lurgy</option>
          <option value="short-004">Short Changed</option>
          <option value="defective-005">The Defective Delivery</option>
        </select>
      </div>
      <div className="leaderboard-body">
        <div className="leaderboard-col-headers">
          <span className="lb-col-rank">#</span>
          <span className="lb-col-name">Detective</span>
          <span className="lb-col-cases">Cases</span>
          <span className="lb-col-hints">Hints</span>
          <span className="lb-col-time">Time</span>
          <span className="lb-col-points">Points</span>
        </div>
        {loading ? (
          <div className="loading"><div className="spinner" /> Loading leaderboard...</div>
        ) : filteredData && filteredData.length > 0 ? (
          filteredData.map((player, i) => (
            <div key={i} className="leaderboard-row">
              <div className={`leaderboard-rank ${rankClass(i)}`}>{i + 1}</div>
              <div className="leaderboard-name">
                {player.display_name}
                {renderStars(player)}
              </div>
              <div className="leaderboard-cases">{player.cases_solved || 0}</div>
              <div className="leaderboard-hints">{player.hints_used || 0}</div>
              <div className="leaderboard-time">{player.solve_time_seconds ? formatTime(player.solve_time_seconds) : '--:--'}</div>
              <div className="leaderboard-score">{player.total_score}</div>
            </div>
          ))
        ) : (
          <div className="leaderboard-empty">
            <div style={{ marginBottom: 16 }}><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="var(--text-muted)" strokeWidth="1.5" strokeLinecap="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg></div>
            <p>No detectives have solved a case yet. Be the first!</p>
          </div>
        )}
      </div>
    </div>
  )
}
