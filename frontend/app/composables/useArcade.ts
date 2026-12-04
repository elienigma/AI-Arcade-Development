export type Player = { username: string, game_id: string }
let refreshPending: Promise<unknown> | undefined

export function useArcade() {
  const player = useState<Player | null>('player', () => null)

  async function api<T = any>(path: string, body?: object, retry = true): Promise<T> {
    const options = body === undefined ? {} : { method: 'POST', body: JSON.stringify(body),
      headers: { 'Content-Type': 'application/json' } }
    const response = await fetch('/api/' + path, options)
    const data = await response.json().catch(() => ({}))
    if (response.status === 401 && retry && !path.startsWith('auth/')) {
      refreshPending ||= api('auth/refresh', {}, false).finally(() => { refreshPending = undefined })
      try { await refreshPending } catch { player.value = null; throw new Error('Sign in to continue.') }
      return api(path, body, false)
    }
    if (!response.ok) {
      const wait = response.headers.get('Retry-After')
      throw new Error(wait ? `Try again in ${wait} seconds.` : data.detail || data.statusMessage || 'The arcade is unavailable.')
    }
    return data
  }

  async function loadPlayer() {
    try { player.value = await api<Player>('me') } catch { player.value = null }
    return player.value
  }
  return { player, api, loadPlayer }
}

export const arcadeGames = {
  mystery: { number: '01', title: 'Midnight Mansion', subtitle: 'The bell at Blackthorn Hall', icon: '⌖',
    details: 'Walk the rooms, question five suspects, and build your case.' },
  kitchen: { number: '02', title: 'Fridge Wars', subtitle: 'The Night Pantry', icon: '♨',
    details: 'Turn your leftovers into a dish that can win over the studio judges.' },
  quiz: { number: '03', title: 'Quiz Showdown', subtitle: 'The Lockbox Protocol', icon: '◈',
    details: 'Outscore three contestants before the round timer hits zero.' },
}
export type GameKey = keyof typeof arcadeGames
