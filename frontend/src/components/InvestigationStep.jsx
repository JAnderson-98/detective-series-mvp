import { useState } from 'react'
import { api } from '../utils/api'
import { LightbulbIcon, SearchIcon } from './icons'
import SQLWorkbench from './SQLWorkbench'

export default function InvestigationStep({ step, stepNumber, totalSteps, onContinue, completed, caseId, playerId, onHintUsed }) {
  const [showHint, setShowHint] = useState(false)
  const [hint, setHint] = useState(null)
  const [hintConfirm, setHintConfirm] = useState(false)
  const [reveal, setReveal] = useState(null)
  const [queryRun, setQueryRun] = useState(false)

  const fetchHint = async () => {
    if (hint) { setShowHint(!showHint); return }
    if (!hintConfirm) { setHintConfirm(true); return }
    try {
      const data = await api(`/case/step/${step.step_id}/hint`, {
        method: 'POST',
        body: JSON.stringify({ case_id: caseId, player_id: playerId })
      })
      setHint(data.hint)
      setShowHint(true)
      setHintConfirm(false)
      if (onHintUsed) onHintUsed()
    } catch { /* ignore */ }
  }

  const markComplete = async () => {
    try {
      const param = caseId ? `?case_id=${caseId}` : ''
      const data = await api(`/case/step/${step.step_id}/reveal${param}`)
      setReveal(data.reveal)
    } catch { /* ignore */ }
  }

  return (
    <div className="step-content">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 16 }}>
        <div>
          <div style={{ fontSize: 11, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: 1, marginBottom: 4 }}>
            Step {stepNumber} of {totalSteps}
          </div>
          <h3 className="step-title">{step.title}</h3>
        </div>
        {!completed && !reveal && (
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            {hintConfirm && !hint && (
              <span style={{ fontSize: 11, color: 'var(--primary)', fontWeight: 600 }}>-50pts</span>
            )}
            <button className="btn btn-outline btn-small" onClick={fetchHint}>
              {hint ? (showHint ? 'Hide Hint' : 'Show Hint') : hintConfirm ? 'Confirm (-50pts)' : 'Reveal Hint (-50pts)'}
            </button>
            {hintConfirm && !hint && (
              <button className="btn btn-outline btn-small" onClick={() => setHintConfirm(false)} style={{ fontSize: 11 }}>Cancel</button>
            )}
          </div>
        )}
      </div>

      <p className="step-instruction">{step.instruction}</p>

      {showHint && hint && (
        <div className="hint-card">
          <h4><LightbulbIcon size={16} color="#92400e" /> Hint from the Chief</h4>
          <pre>{hint}</pre>
        </div>
      )}

      {!completed && !reveal && (
        <>
          <SQLWorkbench onQueryResult={() => setQueryRun(true)} />
          <div style={{ textAlign: 'right', marginTop: 8 }}>
            {!queryRun && (
              <span style={{ fontSize: 11, color: 'var(--text-muted)', marginRight: 12 }}>
                Run a query to unlock
              </span>
            )}
            <button className="btn btn-success" onClick={markComplete} disabled={!queryRun}
              style={!queryRun ? { opacity: 0.5, cursor: 'not-allowed' } : {}}>
              Evidence Analyzed — View Analysis
            </button>
          </div>
        </>
      )}

      {reveal && (
        <div className="reveal-card">
          <h4><SearchIcon size={16} color="#166534" /> Analysis Complete</h4>
          <p>{reveal}</p>
          <div style={{ textAlign: 'right', marginTop: 16 }}>
            <button className="btn btn-primary" onClick={onContinue}>
              {stepNumber < totalSteps ? 'Continue Investigation \u{2192}' : 'Review Evidence & Solve Case \u{2192}'}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
