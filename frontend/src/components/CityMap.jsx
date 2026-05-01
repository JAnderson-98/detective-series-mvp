import { TrophyIcon, BankIcon, HospitalIcon, ShoppingIcon, FactoryIcon } from './icons'

const DISTRICTS = [
  { id: 'spark-001', name: 'Lakeview Library', label: 'The Spark Trophy', Icon: TrophyIcon, color: '#D4874E', colorLight: '#FFF3E8', description: 'The Golden Spark Trophy has vanished from Lakeview Library. Investigate the residents, events, and scooter records to crack the case.' },
  { id: 'impostor-002', name: 'Delta Vaults Bank', label: 'The Impostor Account', Icon: BankIcon, color: '#5C9BD4', colorLight: '#EBF4FF', description: 'A fraudulent account has been opened at Delta Vaults. Trace the transactions, device logins, and fraud alerts to unmask the impostor.' },
  { id: 'lurgy-003', name: 'Photon General', label: 'The Lakeview Lurgy', Icon: HospitalIcon, color: '#00A972', colorLight: '#EDFFF7', description: 'A mysterious illness is sweeping through Lakeview City. Analyse patient records, symptom reports, and food vendors to find the source.' },
  { id: 'short-004', name: 'Marketplace Mall', label: 'Short Changed', Icon: ShoppingIcon, color: '#E8734A', colorLight: '#FFF0EB', description: 'Customers at Marketplace Mall are being short changed. Dig into supplier data, purchase orders, and delivery receipts to find who\'s skimming.' },
  { id: 'defective-005', name: 'Pipeline Plant', label: 'The Defective Delivery', Icon: FactoryIcon, color: '#8B5CF6', colorLight: '#F3EEFF', description: 'Defective products are rolling off the line at Pipeline Plant. Investigate component suppliers, production runs, and defect reports.' },
]

export default function CityMap({ onStartCase, solvedCases }) {
  const solvedCount = Object.keys(solvedCases).length

  return (
    <div className="city-map">
      <h2 style={{ fontSize: 32, color: 'var(--secondary)', marginBottom: 4 }}>Lakeview City</h2>
      <p style={{ color: 'var(--text-secondary)', fontSize: 14, marginBottom: 8 }}>
        Select a neighbourhood to begin your investigation
      </p>
      <div className="progress-bar" style={{ maxWidth: 300, margin: '0 auto 24px' }}>
        <div className="progress-fill" style={{ width: `${(solvedCount / DISTRICTS.length) * 100}%` }}></div>
      </div>
      <div className="map-featured-layout">
        {/* Featured case — Lakeview Library */}
        {(() => {
          const d = DISTRICTS[0]
          const solved = !!solvedCases[d.id]
          const firstTry = solved && solvedCases[d.id].firstTry
          return (
            <div
              key={d.id}
              className={`map-district map-district-featured active ${solved ? 'solved' : ''}`}
              onClick={() => onStartCase(d.id)}
              style={solved ? { borderColor: '#00A972', background: 'rgba(0, 169, 114, 0.08)' } : { borderColor: d.color, background: d.colorLight }}
            >
              {solved && (
                <div className="district-solved-badge">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke={firstTry ? '#FFB800' : '#00A972'} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <polyline points="20 6 9 17 4 12" />
                  </svg>
                </div>
              )}
              <div className="featured-badge">Start Here</div>
              <div className="map-district-icon">
                <d.Icon size={48} color={solved ? '#00A972' : d.color} />
              </div>
              <div className="map-district-name" style={{ fontSize: 18 }}>{d.name}</div>
              <div className="map-district-label">{d.label}</div>
              <p className="featured-description">{d.description}</p>
              {!solved && <div style={{ marginTop: 12, fontSize: 11, color: d.color, fontWeight: 600 }}>1 CASE AVAILABLE</div>}
              {solved && <div style={{ marginTop: 12, fontSize: 11, color: '#00A972', fontWeight: 600 }}>CASE CLOSED</div>}
            </div>
          )
        })()}
        {/* Remaining 4 cases in 2x2 grid */}
        <div className="map-grid-right">
          {DISTRICTS.slice(1).map(d => {
            const solved = !!solvedCases[d.id]
            const firstTry = solved && solvedCases[d.id].firstTry
            return (
              <div
                key={d.id}
                className={`map-district active ${solved ? 'solved' : ''}`}
                onClick={() => onStartCase(d.id)}
                style={solved ? { borderColor: '#00A972', background: 'rgba(0, 169, 114, 0.08)' } : { borderColor: d.color, background: d.colorLight }}
              >
                {solved && (
                  <div className="district-solved-badge">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke={firstTry ? '#FFB800' : '#00A972'} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                      <polyline points="20 6 9 17 4 12" />
                    </svg>
                  </div>
                )}
                <div className="map-district-icon">
                  <d.Icon size={36} color={solved ? '#00A972' : d.color} />
                </div>
                <div className="map-district-name">{d.name}</div>
                <div className="map-district-label">{d.label}</div>
                {!solved && <div style={{ marginTop: 8, fontSize: 11, color: d.color, fontWeight: 600 }}>1 CASE AVAILABLE</div>}
                {solved && <div style={{ marginTop: 8, fontSize: 11, color: '#00A972', fontWeight: 600 }}>CASE CLOSED</div>}
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}

// --- Neighbourhood Banner ---
const BANNER_IMAGES = {
  'spark-001': '/images/case_banner_spark.svg',
  'impostor-002': '/images/case_banner_impostor.svg',
  'lurgy-003': '/images/case_banner_lurgy.svg',
  'short-004': '/images/case_banner_short_changed.svg',
  'defective-005': '/images/case_banner_defective.svg',
}

export function NeighbourhoodBanner({ caseId }) {
  const district = DISTRICTS.find(d => d.id === caseId)
  if (!district) return null
  const src = BANNER_IMAGES[caseId]
  if (!src) return null

  return (
    <div className="case-banner">
      <img
        src={src}
        alt={`${district.name} skyline`}
        className="case-banner-image"
        draggable={false}
      />
    </div>
  )
}

export function getDistrict(caseId) {
  return DISTRICTS.find(d => d.id === caseId)
}

// --- Detective at Evidence Board (Welcome Screen) ---
export function DetectiveAtBoard() {
  return (
    <div className="detective-board-container">
      <img
        src="/images/evidence_board.jpg"
        alt="Detective at evidence board"
        className="detective-board-image"
        draggable={false}
      />
    </div>
  )
}
