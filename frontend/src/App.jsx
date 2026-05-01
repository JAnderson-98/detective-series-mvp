import { useState, useEffect } from 'react'
import { api, API } from './utils/api'
import { validateName, getPlayerId } from './utils/helpers'
import { DatabricksLogo } from './components/icons'
import Header from './components/Header'
import CityMap, { DetectiveAtBoard } from './components/CityMap'
import CaseView from './components/CaseView'
import VictoryScreen from './components/VictoryScreen'
import LeaderboardView from './components/LeaderboardView'

export default function App() {
  const [view, setView] = useState('welcome')
  const [playerName, setPlayerName] = useState('')
  const [nameError, setNameError] = useState(null)
  const [caseData, setCaseData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [setupDone, setSetupDone] = useState(false)
  const [victoryResult, setVictoryResult] = useState(null)
  const [solvedCases, setSolvedCases] = useState({})
  const [setupProgress, setSetupProgress] = useState(null)
  const [playerId, setPlayerId] = useState('')
  const [identityLoaded, setIdentityLoaded] = useState(false)

  // Fetch authenticated user identity from workspace
  useEffect(() => {
    api('/me').then(data => {
      setPlayerId(data.player_id || getPlayerId())
      if (data.reserved_name) {
        setPlayerName(data.reserved_name)
      }
      if (data.solved_cases) {
        setSolvedCases(data.solved_cases)
      }
    }).catch(() => {
      setPlayerId(getPlayerId())
    }).finally(() => {
      setIdentityLoaded(true)
    })
  }, [])

  const handleNameChange = (e) => {
    const val = e.target.value
    setPlayerName(val)
    // Always re-validate so errors update as the user types — don't clear on empty
    // (keeping the error visible avoids it vanishing before the user reads it)
    const err = val.trim() ? validateName(val) : null
    setNameError(err)
  }

  const startGame = async () => {
    const err = validateName(playerName)
    if (err) { setNameError(err); return }
    setLoading(true)
    try {
      const nameCheck = await api('/validate-name', {
        method: 'POST',
        body: JSON.stringify({ name: playerName.trim(), player_id: playerId })
      })
      if (!nameCheck.valid) {
        if (nameCheck.suggested) {
          setPlayerName(nameCheck.suggested)
        }
        setNameError(nameCheck.error || 'That name is not allowed')
        setLoading(false)
        return
      }
      if (nameCheck.name) setPlayerName(nameCheck.name)
      if (!setupDone) {
        setSetupProgress({ step: 0, total: 6, message: 'Connecting to Lakeview City PD...' })
        const response = await fetch(`${API}/setup`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
        })
        const reader = response.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''
        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })
          const lines = buffer.split('\n')
          buffer = lines.pop()
          for (const line of lines) {
            if (line.trim()) {
              try {
                const progress = JSON.parse(line)
                setSetupProgress(progress)
              } catch { /* skip bad lines */ }
            }
          }
        }
        setSetupDone(true)
      }
      setSetupProgress(null)
      setView('map')
    } catch (e) {
      console.error('Setup error:', e)
      setSetupProgress(null)
      setView('map')
    }
    setLoading(false)
  }

  const startCase = async (caseId) => {
    setLoading(true)
    try {
      const caseParam = caseId ? `?case_id=${caseId}` : ''
      const data = await api(`/case${caseParam}`)
      setCaseData(data)
      setView('case')
    } catch (e) {
      console.error('Error loading case:', e)
    }
    setLoading(false)
  }

  const handleSolved = (result) => {
    setVictoryResult(result)
    if (caseData?.case_id) {
      setSolvedCases(prev => ({
        ...prev,
        [caseData.case_id]: { firstTry: result.first_try }
      }))
    }
  }

  if (view === 'welcome') {
    return (
      <div className="app">
        <div className="welcome">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 12, marginBottom: 4 }}>
            <DatabricksLogo size={36} />
            <h1 style={{ marginBottom: 0 }}>Databricks Detective Series</h1>
          </div>
          <div style={{ marginBottom: 16, marginTop: 16 }}><DetectiveAtBoard /></div>
          <h2 className="welcome-subtitle">Welcome to Lakeview City, detective.</h2>
          <div className="player-input-section">
            <label htmlFor="detective-name" className="sr-only">Your detective name</label>
            <input
              id="detective-name"
              className="player-input"
              placeholder="Enter your detective name..."
              value={playerName}
              onChange={handleNameChange}
              onKeyDown={e => e.key === 'Enter' && startGame()}
              maxLength={24}
              aria-describedby={nameError ? "name-error-msg" : undefined}
              aria-invalid={!!nameError}
            />
            {nameError && <div id="name-error-msg" className="name-error" role="alert">{nameError}</div>}
          </div>
          {setupProgress ? (
            <div className="setup-progress" aria-live="polite" aria-label="Setup progress">
              <div className="setup-progress-bar" role="progressbar" aria-valuenow={setupProgress.step} aria-valuemin={0} aria-valuemax={setupProgress.total}>
                <div
                  className="setup-progress-fill"
                  style={{ width: `${(setupProgress.step / setupProgress.total) * 100}%` }}
                />
              </div>
              <div className="setup-progress-msg">
                {setupProgress.message}
              </div>
              <div className="setup-progress-step">
                Step {setupProgress.step} of {setupProgress.total} — Estimated time: ~2 minutes
              </div>
            </div>
          ) : (
            <button className="btn btn-primary btn-lg" onClick={startGame} disabled={loading || !identityLoaded || !playerName.trim() || !!nameError}>
              Begin Investigation
            </button>
          )}
          <p style={{ marginTop: 32, fontSize: 13, color: 'var(--text-muted)', maxWidth: 500, margin: '32px auto 0' }}>
            Solve cases across Lakeview City's themed neighbourhoods using SQL, AI/BI Dashboards, and your trusty partner Genie.
            Earn points, climb the leaderboard, and prove yourself as Chief Inspector.
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="app">
      <Header view={view} setView={setView} playerName={playerName} />

      {view === 'map' && (
        <CityMap onStartCase={startCase} solvedCases={solvedCases} />
      )}

      {view === 'case' && caseData && (
        <CaseView caseData={caseData} playerName={playerName} playerId={playerId} onSolved={handleSolved} />
      )}

      {view === 'leaderboard' && (
        <LeaderboardView />
      )}

      {victoryResult && (
        <VictoryScreen
          result={victoryResult}
          onClose={() => { setVictoryResult(null); setView('map') }}
        />
      )}
    </div>
  )
}
