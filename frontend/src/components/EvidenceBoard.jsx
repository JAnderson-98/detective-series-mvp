import { ClipboardIcon } from './icons'

export default function EvidenceBoard({ notes, setNotes }) {
  return (
    <div className="evidence-board">
      <div className="evidence-board-header">
        <span className="evidence-board-icon"><ClipboardIcon size={16} color="white" /></span>
        <span>Evidence Board</span>
      </div>
      <textarea
        className="evidence-board-textarea"
        value={notes}
        onChange={e => setNotes(e.target.value)}
        placeholder={"Jot down clues, observations, and theories as you investigate...\n\nExample:\n- Witness saw a Lime Green scooter, Turbo 2000 model\n- Suspect was heading to K-Means Karaoke\n- Check who owns that exact scooter model"}
      />
    </div>
  )
}
