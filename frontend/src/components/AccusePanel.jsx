export default function AccusePanel({ suspects, selectedSuspect, setSelectedSuspect, onSubmit, solveResult, solving, attemptCount, phaseLabel }) {
  return (
    <div className="accuse-panel">
      <div className="accuse-panel-header">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2" strokeLinecap="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>
        <span>{phaseLabel ? `Accuse \u2014 ${phaseLabel}` : 'Accuse a Suspect'}</span>
      </div>
      <div className="accuse-panel-body">
        <p className="accuse-prompt">{phaseLabel ? `Who do you think is responsible? (${phaseLabel})` : 'Ready to make an accusation? Select a suspect and lock in your answer.'}</p>
        <div className="accuse-suspects" role="group" aria-label="Select a suspect">
          {suspects.map((s, i) => (
            <button
              key={i}
              className={`accuse-suspect-btn ${selectedSuspect === s.name ? 'selected' : ''}`}
              onClick={() => setSelectedSuspect(s.name)}
              aria-pressed={selectedSuspect === s.name}
            >
              <span className="accuse-suspect-name">{s.name}</span>
              <span className="accuse-suspect-role">{s.role}</span>
            </button>
          ))}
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
          onClick={onSubmit}
          disabled={!selectedSuspect || solving}
        >
          {solving ? 'Checking...' : 'Lock In Accusation'}
        </button>
      </div>
    </div>
  )
}
