import { useState, useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import { api } from '../utils/api'
import { FolderIcon, FileIcon } from './icons'

function SchemaPopup({ table, anchorRect }) {
  const ref = useRef(null)
  const [style, setStyle] = useState({ position: 'fixed', opacity: 0, top: 0, left: 0 })

  useEffect(() => {
    if (!ref.current) return
    const el = ref.current
    const h = el.offsetHeight
    const w = el.offsetWidth
    const vh = window.innerHeight
    let top = anchorRect ? anchorRect.top : (vh - h) / 2
    let left = anchorRect ? Math.max(8, anchorRect.left - w - 12) : 8
    if (left < 8 && anchorRect) {
      left = anchorRect.right + 12
    }
    top = Math.max(8, Math.min(vh - h - 8, top))
    setStyle({ position: 'fixed', top, left, opacity: 1, width: w })
  }, [anchorRect])

  return createPortal(
    <div ref={ref} className="evidence-room-schema-popup" style={style}>
      <div className="schema-popup-title">{table.name}</div>
      <div className="schema-popup-cols">
        {table.columns.map((c, ci) => {
          const isFk = table.foreign_keys?.some(fk => fk.column === c.name)
          const isPk = table.primary_key === c.name
          return (
            <div key={ci} className="schema-popup-col">
              <span className="schema-col-name">
                {isPk && <span className="schema-key-icon" title="Primary Key"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="#FFC107" strokeWidth="2"><circle cx="8" cy="15" r="5"/><path d="M13 12l8-8m0 0v4m0-4h-4"/></svg></span>}
                {isFk && <span className="schema-key-icon" title="Foreign Key"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="#5C9BD4" strokeWidth="2"><path d="M10 13a5 5 0 007.54.54l3-3a5 5 0 00-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 00-7.54-.54l-3 3a5 5 0 007.07 7.07l1.71-1.71"/></svg></span>}
                {c.name}
              </span>
              <span className="schema-col-type">{c.type}</span>
            </div>
          )
        })}
      </div>
      {table.foreign_keys && table.foreign_keys.length > 0 && (
        <div className="schema-popup-fks">
          {table.foreign_keys.map((fk, fi) => (
            <div key={fi} className="schema-fk-line">
              {fk.column} → {fk.references}
            </div>
          ))}
        </div>
      )}
    </div>,
    document.body
  )
}

export default function EvidenceRoom({ caseId }) {
  const [tables, setTables] = useState(null)
  const [loading, setLoading] = useState(true)
  const [hoveredTable, setHoveredTable] = useState(null)
  const roomRef = useRef(null)
  const [roomRect, setRoomRect] = useState(null)

  useEffect(() => {
    if (caseId) {
      setLoading(true)
      api(`/evidence/${caseId}`).then(d => { setTables(d.tables); setLoading(false) }).catch(() => setLoading(false))
    }
  }, [caseId])

  if (loading) {
    return (
      <div className="evidence-room">
        <div className="evidence-room-header">
          <span className="evidence-room-icon"><FolderIcon size={18} color="white" /></span>
          <span>Evidence Room</span>
          <span className="evidence-room-count" style={{ opacity: 0.5 }}>Gathering evidence...</span>
        </div>
        <div className="evidence-room-grid">
          {[1, 2, 3, 4, 5, 6].map(i => (
            <div key={i} className="evidence-room-item shimmer-item">
              <div className="shimmer-icon" />
              <div className="evidence-room-table-info">
                <div className="shimmer-line" style={{ width: `${60 + (i * 10) % 40}%` }} />
                <div className="shimmer-line shimmer-line-short" style={{ width: `${40 + (i * 15) % 30}%` }} />
              </div>
            </div>
          ))}
        </div>
      </div>
    )
  }

  if (!tables || tables.length === 0) return null
  const hoveredData = tables.find(t => t.name === hoveredTable)

  const handleHover = (name) => {
    setHoveredTable(name)
    if (roomRef.current) {
      setRoomRect(roomRef.current.getBoundingClientRect())
    }
  }

  return (
    <div className="evidence-room" ref={roomRef}>
      <div className="evidence-room-header">
        <span className="evidence-room-icon"><FolderIcon size={18} color="white" /></span>
        <span>Evidence Room</span>
        <span className="evidence-room-count">{tables.length} data sources</span>
      </div>
      <div className="evidence-room-grid">
        {tables.map((t, i) => (
          <div
            key={i}
            className="evidence-room-item"
            role="button"
            tabIndex={0}
            aria-label={`${t.name} — ${t.row_count.toLocaleString()} rows. Press Enter or Space to view schema.`}
            onMouseEnter={() => handleHover(t.name)}
            onMouseLeave={() => setHoveredTable(null)}
            onFocus={() => handleHover(t.name)}
            onBlur={() => setHoveredTable(null)}
            onKeyDown={e => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault()
                setHoveredTable(prev => prev === t.name ? null : t.name)
                if (roomRef.current) setRoomRect(roomRef.current.getBoundingClientRect())
              }
              if (e.key === 'Escape') setHoveredTable(null)
            }}
          >
            <span className="evidence-room-table-icon"><FileIcon size={20} color="var(--detective-accent)" /></span>
            <div className="evidence-room-table-info">
              <div className="evidence-room-table-name">{t.name}</div>
              <div className="evidence-room-table-rows">{t.row_count.toLocaleString()} rows</div>
            </div>
          </div>
        ))}
      </div>
      {hoveredData && hoveredData.columns && hoveredData.columns.length > 0 && (
        <SchemaPopup table={hoveredData} anchorRect={roomRect} />
      )}
    </div>
  )
}
