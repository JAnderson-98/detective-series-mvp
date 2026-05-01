import { formatTime } from '../utils/helpers'
import { Confetti, BadgePlaceholder, DatabricksLogo } from './icons'

const BADGE_NAMES = {
  'spark-001': 'The Rookie',
  'impostor-002': 'Fraud Buster',
  'lurgy-003': 'The Diagnostician',
  'short-004': 'Trend Spotter',
  'defective-005': 'Supply Savior',
}

export default function VictoryScreen({ result, onClose }) {
  const wrongGuesses = Math.max(0, (result.attempts || 1) - 1)
  const badgeName = BADGE_NAMES[result.case_id] || 'Detective Badge'

  return (
    <div className="victory-overlay" onClick={onClose}>
      <Confetti />
      <div className="victory-card" onClick={e => e.stopPropagation()}>
        <div className="victory-stamp">CASE CLOSED</div>
        <h2 style={{ color: 'var(--secondary)', fontSize: 24, marginBottom: 8 }}>Outstanding Detective Work!</h2>

        {/* Badge earned */}
        <div className="victory-badge-section">
          <BadgePlaceholder size={100} label={badgeName} />
          <div className="victory-badge-label">Badge Earned: <strong>{badgeName}</strong></div>
        </div>

        {result.first_try && <div className="first-try-badge">Solved First Try!</div>}

        <div className="victory-stats">
          <div className="victory-stat">
            <div className="victory-stat-value">{result.score}</div>
            <div className="victory-stat-label">Points</div>
          </div>
          <div className="victory-stat">
            <div className="victory-stat-value">{formatTime(result.solve_time_seconds)}</div>
            <div className="victory-stat-label">Solve Time</div>
          </div>
          <div className="victory-stat">
            <div className="victory-stat-value">{result.attempts || 1}</div>
            <div className="victory-stat-label">Attempt{(result.attempts || 1) !== 1 ? 's' : ''}</div>
          </div>
        </div>

        {(wrongGuesses > 0 || result.hints_used > 0) && (
          <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 8 }}>
            {wrongGuesses > 0 && <span>-{wrongGuesses * 150}pts ({wrongGuesses} wrong guess{wrongGuesses !== 1 ? 'es' : ''})</span>}
            {wrongGuesses > 0 && result.hints_used > 0 && ' · '}
            {result.hints_used > 0 && <span>-{result.hints_used * 50}pts ({result.hints_used} hint{result.hints_used !== 1 ? 's' : ''})</span>}
          </div>
        )}

        <div className="victory-explanation">
          <strong>Case Summary:</strong> {result.explanation}
        </div>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6, marginBottom: 16, opacity: 0.6 }}>
          <DatabricksLogo size={16} color="var(--text-secondary)" />
          <span style={{ fontSize: 12, color: 'var(--text-secondary)', fontWeight: 500 }}>Powered by Databricks</span>
        </div>
        <div style={{ display: 'flex', gap: 12, justifyContent: 'center', flexWrap: 'wrap' }}>
          <button className="btn btn-primary btn-lg" onClick={onClose}>
            Return to Lakeview City
          </button>
          <button className="btn btn-outline btn-lg" onClick={() => {
            const text = encodeURIComponent(`I just solved a case in the Databricks Detective Series using SQL! Scored ${result.score} points${result.first_try ? ' on my first try' : ''}. Think you can beat my score? #DatabricksDetective #DataAISummit #SQL`)
            window.open(`https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent('https://www.databricks.com/data-ai-summit')}&summary=${text}`, '_blank', 'width=600,height=500')
          }} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/></svg>
            Share on LinkedIn
          </button>
        </div>
      </div>
    </div>
  )
}
