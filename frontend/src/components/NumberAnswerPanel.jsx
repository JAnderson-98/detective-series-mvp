import { useState } from 'react'

export default function NumberAnswerPanel({ prompt, onSubmit, solveResult, solving, attemptCount, phaseLabel }) {
  const [numberAnswer, setNumberAnswer] = useState('')

  const handleSubmit = () => {
    const num = parseInt(numberAnswer, 10)
    if (isNaN(num)) return
    onSubmit(num)
  }

  return (
    <div className="accuse-panel">
      <div className="accuse-panel-header">
        <span>{'\u{1F4CA}'}</span>
        <span>{phaseLabel ? `Answer \u2014 ${phaseLabel}` : 'Submit Your Answer'}</span>
      </div>
      <div className="accuse-panel-body">
        <p className="accuse-prompt">{prompt || 'Enter your numeric answer based on the evidence.'}</p>
        <div style={{ margin: '16px 0' }}>
          <input
            type="number"
            className="player-input"
            value={numberAnswer}
            onChange={e => setNumberAnswer(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleSubmit()}
            placeholder="Enter a number..."
            style={{ width: '100%', textAlign: 'center', fontSize: 24 }}
          />
        </div>
        {solveResult && !solveResult.correct && (
          <div className="error-message" style={{ marginBottom: 8, fontSize: 12 }}>{solveResult.message}</div>
        )}
        {attemptCount > 0 && (
          <div className="accuse-penalty-warning">
            {attemptCount} wrong guess{attemptCount !== 1 ? 'es' : ''} ({attemptCount * 150}pt penalty)
          </div>
        )}
        <button
          className="btn btn-gold accuse-submit"
          onClick={handleSubmit}
          disabled={!numberAnswer || solving}
        >
          {solving ? 'Checking...' : 'Submit Answer'}
        </button>
      </div>
    </div>
  )
}
