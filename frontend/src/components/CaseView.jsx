import { useState, useEffect, useRef } from 'react'
import { api } from '../utils/api'
import { UserIcon, ShieldIcon, SearchIcon, AlertIcon } from './icons'
import InvestigationStep from './InvestigationStep'
import EvidenceRoom from './EvidenceRoom'
import EvidenceBoard from './EvidenceBoard'
import GenieChat from './GenieChat'
import AccusePanel from './AccusePanel'
import NumberAnswerPanel from './NumberAnswerPanel'
import { NeighbourhoodBanner, getDistrict } from './CityMap'

export default function CaseView({ caseData, playerName, playerId, onSolved }) {
  const [currentPhase, setCurrentPhase] = useState(1)
  const [currentStep, setCurrentStep] = useState(1)
  const [completedSteps, setCompletedSteps] = useState(new Set())
  const [stepData, setStepData] = useState(null)
  const [solveResult, setSolveResult] = useState(null)
  const [selectedSuspect, setSelectedSuspect] = useState('')
  const [solving, setSolving] = useState(false)
  const [notes, setNotes] = useState('')
  const [attemptCount, setAttemptCount] = useState(0)
  const [phaseTransition, setPhaseTransition] = useState(null)
  const [hintsUsed, setHintsUsed] = useState(0)
  const [liveAnnouncement, setLiveAnnouncement] = useState('')
  const caseStartTime = useRef(Date.now())
  const totalSteps = currentPhase === 1 ? caseData.total_steps : (caseData.total_phase_2_steps || 0)
  const stepOffset = currentPhase === 1 ? 0 : caseData.total_steps
  const hasPhases = caseData.phases && caseData.phases.length > 1
  const currentPhaseData = caseData.phases?.find(p => p.phase_id === currentPhase)
  const phaseLabel = hasPhases ? currentPhaseData?.label : null
  const isNumberPhase = currentPhaseData?.phase_type === 'number'

  useEffect(() => {
    const caseParam = caseData.case_id ? `?case_id=${caseData.case_id}` : ''
    const stepId = currentPhase === 1 ? currentStep : caseData.total_steps + currentStep
    api(`/case/step/${stepId}${caseParam}`).then(setStepData).catch(() => {})
  }, [currentStep, currentPhase, caseData.case_id])

  const advanceToNext = () => {
    setCompletedSteps(prev => new Set([...prev, stepOffset + currentStep]))
    if (currentStep < totalSteps) {
      setLiveAnnouncement(`Step ${currentStep} complete. Moving to step ${currentStep + 1} of ${totalSteps}.`)
      setCurrentStep(currentStep + 1)
      setStepData(null)
    } else {
      setCompletedSteps(prev => new Set([...prev, stepOffset + currentStep]))
      setLiveAnnouncement('All investigation steps complete.')
    }
  }

  const startPhase2 = () => {
    setPhaseTransition(null)
    setCurrentPhase(2)
    setCurrentStep(1)
    setStepData(null)
    setSolveResult(null)
    setSelectedSuspect('')
    setAttemptCount(0)
  }

  const submitSolution = async () => {
    if (!selectedSuspect) return
    setSolving(true)
    const solveTimeSeconds = Math.round((Date.now() - caseStartTime.current) / 1000)
    const currentAttempt = attemptCount + 1
    try {
      const data = await api('/solve', {
        method: 'POST',
        body: JSON.stringify({
          suspect_name: selectedSuspect,
          player_name: playerName,
          player_id: playerId,
          solve_time_seconds: solveTimeSeconds,
          attempts: currentAttempt,
          phase: currentPhase,
          case_id: caseData.case_id,
        })
      })
      setSolveResult(data)
      if (data.correct) {
        if (data.case_complete) {
          setLiveAnnouncement('Correct! Case solved. ' + (data.message || ''))
          if (onSolved) onSolved(data)
        } else if (data.phase_complete && data.next_phase) {
          setLiveAnnouncement('Phase complete! ' + (data.message || ''))
          setPhaseTransition(data)
        } else {
          setLiveAnnouncement('Correct! ' + (data.message || ''))
        }
      } else {
        setLiveAnnouncement('Incorrect. ' + (data.message || 'Try again.'))
        setAttemptCount(currentAttempt)
      }
    } catch {
      setSolveResult({ correct: false, message: 'Error submitting solution. Try again.' })
    }
    setSolving(false)
  }

  const submitNumberAnswer = async (numberVal) => {
    setSolving(true)
    const solveTimeSeconds = Math.round((Date.now() - caseStartTime.current) / 1000)
    const currentAttempt = attemptCount + 1
    try {
      const data = await api('/solve-number', {
        method: 'POST',
        body: JSON.stringify({
          answer: numberVal,
          player_name: playerName,
          player_id: playerId,
          solve_time_seconds: solveTimeSeconds,
          attempts: currentAttempt,
          phase: currentPhase,
          case_id: caseData.case_id,
        })
      })
      setSolveResult(data)
      if (data.correct) {
        if (data.case_complete) {
          setLiveAnnouncement('Correct! Case solved. ' + (data.message || ''))
          if (onSolved) onSolved(data)
        } else {
          setLiveAnnouncement('Correct! ' + (data.message || ''))
        }
      } else {
        setLiveAnnouncement('Incorrect. ' + (data.message || 'Try again.'))
        setAttemptCount(currentAttempt)
      }
    } catch {
      setSolveResult({ correct: false, message: 'Error submitting answer. Try again.' })
    }
    setSolving(false)
  }

  return (
    <div className="case-layout">
      {/* Screen reader announcements for dynamic state changes */}
      <div aria-live="polite" aria-atomic="true" className="sr-only">{liveAnnouncement}</div>
      <div className="case-main">
        {/* Case File */}
        <div className="case-file">
          <NeighbourhoodBanner caseId={caseData.case_id} />
          <div className="case-file-header-text">
            <h2>{caseData.title}</h2>
            <div className="case-meta-tags">
              {(() => { const d = getDistrict(caseData.case_id); return d ? <span className="meta-tag" style={{ background: `${d.color}22`, color: d.color, borderColor: `${d.color}44` }}>{d.name}</span> : null })()}
              <span className="meta-tag">Season {caseData.season}</span>
              <span className="meta-tag">Episode {caseData.episode}</span>
              <span className="meta-tag">{caseData.difficulty}</span>
              {caseData.features_covered.map(f => {
                const brandName = { 'SQL Queries': 'Databricks SQL', 'Catalog Browsing': 'Unity Catalog', 'Genie / AI Assistant': 'AI/BI Genie' }[f] || f
                return <span key={f} className="meta-tag meta-tag-feature">{brandName}</span>
              })}
            </div>
          </div>
          <div className="case-briefing">
            <div className="briefing-headline">{caseData.briefing.headline}</div>
            <p className="briefing-narrative">{caseData.briefing.narrative}</p>
            <div className="chief-quote">
              <div className="chief-quote-label"><ShieldIcon size={14} color="var(--detective-accent)" /> Chief of Police</div>
              <p>{caseData.briefing.chief_says}</p>
            </div>
          </div>
        </div>

        {/* Suspects */}
        <div className="investigation-section">
          <div className="investigation-header">
            <h3>Persons of Interest</h3>
          </div>
          <div style={{ padding: 24 }}>
            <div className="suspects-grid">
              {caseData.suspects.map((s, i) => {
                const colors = ['#D4874E', '#5C9BD4', '#00A972', '#8B5CF6']
                const color = colors[i % colors.length]
                return (
                  <div key={i} className="flip-card">
                    <div className="flip-card-inner">
                      <div className="flip-card-front">
                        <div className="suspect-mascot"><UserIcon size={40} color={color} /></div>
                        <div className="suspect-name">{s.name}</div>
                        <div className="suspect-role">{s.role}</div>
                      </div>
                      <div className="flip-card-back">
                        <div className="suspect-name">{s.name}</div>
                        <div className="suspect-motive-label">Possible Motive</div>
                        <div className="suspect-motive">{s.motive}</div>
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        </div>

        <EvidenceRoom caseId={caseData.case_id} />

        {/* Investigation Steps */}
        <div className="investigation-section">
          <div className="investigation-header">
            <h3>{phaseLabel ? `Investigation \u2014 ${phaseLabel}` : 'Investigation'}</h3>
            <div className="step-indicator">
              {Array.from({ length: totalSteps }, (_, i) => (
                <div key={i} className={`step-dot ${completedSteps.has(stepOffset + i + 1) ? 'completed' : ''} ${currentStep === i + 1 ? 'active' : ''}`} />
              ))}
            </div>
          </div>
          <div className="progress-bar">
            <div className="progress-fill" style={{ width: `${(Math.min(completedSteps.size, totalSteps) / totalSteps) * 100}%` }} />
          </div>
          {stepData ? (
            <InvestigationStep
              key={`${currentPhase}-${currentStep}`}
              step={stepData}
              stepNumber={currentStep}
              totalSteps={totalSteps}
              onContinue={advanceToNext}
              completed={completedSteps.has(stepOffset + currentStep)}
              caseId={caseData.case_id}
              playerId={playerId}
              onHintUsed={() => setHintsUsed(h => h + 1)}
            />
          ) : (
            <div className="step-content" style={{ opacity: 0.4 }}>
              <div style={{ fontSize: 11, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: 1, marginBottom: 4 }}>
                Step {currentStep} of {totalSteps}
              </div>
              <div style={{ background: 'var(--bg-tertiary)', borderRadius: 4, height: 20, width: '60%', marginBottom: 12 }}></div>
              <div style={{ background: 'var(--bg-tertiary)', borderRadius: 4, height: 14, width: '90%', marginBottom: 8 }}></div>
              <div style={{ background: 'var(--bg-tertiary)', borderRadius: 4, height: 14, width: '75%', marginBottom: 16 }}></div>
              <div style={{ background: 'var(--bg-tertiary)', borderRadius: 6, height: 120, width: '100%' }}></div>
            </div>
          )}
        </div>

        {/* Phase transition */}
        {phaseTransition && (
          <div className="investigation-section">
            <div style={{ padding: 24 }}>
              <div className="reveal-card" style={{ borderLeft: '4px solid #FFC107' }}>
                <h4><SearchIcon size={16} /> {phaseTransition.message}</h4>
                <p style={{ margin: '12px 0' }}>{phaseTransition.explanation}</p>
                <p style={{ fontStyle: 'italic', color: 'var(--gold)' }}>{phaseTransition.transition_message}</p>
                <div style={{ textAlign: 'right', marginTop: 16 }}>
                  <button className="btn btn-primary" onClick={startPhase2}>
                    Continue to Phase 2: {caseData.phases?.[1]?.label || 'Next Phase'} {'\u{2192}'}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Sidebar */}
      <div className="case-sidebar">
        <GenieChat caseId={caseData?.case_id} />
        <EvidenceBoard notes={notes} setNotes={setNotes} />
        {!phaseTransition && !(solveResult?.correct && solveResult?.case_complete) && (
          isNumberPhase ? (
            <NumberAnswerPanel
              prompt={currentPhaseData?.prompt}
              onSubmit={submitNumberAnswer}
              solveResult={solveResult}
              solving={solving}
              attemptCount={attemptCount}
              phaseLabel={phaseLabel}
            />
          ) : (
            <AccusePanel
              suspects={caseData.suspects}
              selectedSuspect={selectedSuspect}
              setSelectedSuspect={setSelectedSuspect}
              onSubmit={submitSolution}
              solveResult={solveResult}
              solving={solving}
              attemptCount={attemptCount}
              phaseLabel={phaseLabel}
            />
          )
        )}
      </div>
    </div>
  )
}
