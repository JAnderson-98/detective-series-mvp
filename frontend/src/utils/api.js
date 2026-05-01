const API = '/api'

export function api(path, opts = {}) {
  return fetch(`${API}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
  }).then(r => {
    if (!r.ok) return r.json().then(e => Promise.reject(e))
    return r.json()
  })
}

export { API }
