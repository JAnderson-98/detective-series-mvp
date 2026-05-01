import { useState } from 'react'
import { DatabricksLogo } from './icons'

function HowToPlayModal({ onClose }) {
  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-labelledby="htp-title" onClick={onClose}>
      <div className="modal-content" onClick={e => e.stopPropagation()}>
        <div className="modal-header">
          <h2 id="htp-title">How to Play</h2>
          <button className="modal-close" onClick={onClose} aria-label="Close how to play">✕</button>
        </div>
        <div className="modal-body">
          <h3>Objective</h3>
          <p>Solve crimes across Lakeview City by investigating data clues, interviewing suspects, and making the correct accusation.</p>

          <h3>Investigation Steps</h3>
          <p>Each case has a series of steps. Work through them in order — each step may ask you to run a SQL query, use an AI/BI Dashboard, or consult Genie (your AI partner). Click <strong>Continue</strong> once you understand what the evidence reveals.</p>

          <h3>Making an Accusation</h3>
          <p>When you have gathered all the evidence, select the suspect you believe is guilty and click <strong>Lock In Accusation</strong>. Some cases have two phases — you'll be prompted to continue to Phase 2 after the first accusation is correct.</p>

          <h3>Scoring</h3>
          <ul>
            <li><strong>Max score:</strong> 1,000 points per case</li>
            <li><strong>Wrong guess penalty:</strong> −150 points each</li>
            <li><strong>Hint penalty:</strong> −50 points per hint used</li>
            <li><strong>Time:</strong> solve faster to preserve more of your score</li>
          </ul>

          <h3>Genie</h3>
          <p>Genie is your AI assistant — ask it questions about the data in natural language. It won't give away the answer, but it can help you understand what the data is showing.</p>

          <h3>Evidence Room</h3>
          <p>The Evidence Room shows all available data tables for the current case. Hover or press Enter on a table to see its schema.</p>
        </div>
      </div>
    </div>
  )
}

export default function Header({ view, setView, playerName }) {
  const [showHelp, setShowHelp] = useState(false)

  return (
    <>
      <header className="header">
        <div className="header-brand">
          <DatabricksLogo size={40} />
          <div>
            <div className="header-title">Databricks Detective Series</div>
            <div className="header-subtitle">Lakeview City Division</div>
          </div>
        </div>
        <div className="header-nav">
          <button className={`nav-btn ${view === 'map' ? 'active' : ''}`} onClick={() => setView('map')}>City Map</button>
          <button className={`nav-btn ${view === 'case' ? 'active' : ''}`} onClick={() => setView('case')}>Active Case</button>
          <button className={`nav-btn ${view === 'leaderboard' ? 'active' : ''}`} onClick={() => setView('leaderboard')}>Leaderboard</button>
          <button className="nav-btn nav-btn-help" onClick={() => setShowHelp(true)} aria-label="How to play — open game instructions">? Help</button>
          {playerName && <span style={{ fontSize: 13, opacity: 0.7, alignSelf: 'center', marginLeft: 8 }}>{playerName}</span>}
        </div>
      </header>
      {showHelp && <HowToPlayModal onClose={() => setShowHelp(false)} />}
    </>
  )
}
