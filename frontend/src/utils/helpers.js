export function formatTime(seconds) {
  const s = parseInt(seconds) || 0
  if (s < 3600) {
    const m = Math.floor(s / 60)
    const sec = s % 60
    return `${m}:${sec.toString().padStart(2, '0')}`
  }
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = s % 60
  return `${h}:${m.toString().padStart(2, '0')}:${sec.toString().padStart(2, '0')}`
}

export function getPlayerId() {
  const key = 'detective_player_id'
  let id = localStorage.getItem(key)
  if (!id) { id = crypto.randomUUID(); localStorage.setItem(key, id) }
  return id
}

export function validateName(name) {
  name = name.trim()
  if (!name) return 'Name cannot be empty'
  if (name.length < 2) return 'Name must be at least 2 characters'
  if (name.length > 24) return 'Name must be 24 characters or less'
  if (!/^[\w\s\-.]+$/.test(name)) return 'Only letters, numbers, spaces, hyphens, and dots allowed'
  if (/(.)\1{4,}/.test(name)) return 'That name is not allowed'
  return null
}
