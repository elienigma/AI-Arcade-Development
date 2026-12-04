const methods: Record<string, RegExp> = {
  GET: /^(health|me|leaderboard\/(mystery|kitchen|quiz)|games\/(mystery|kitchen|quiz)\/games\/[a-f0-9]{32})$/,
  POST: /^(auth\/(register|login|logout|logout-all|forgot|reset|refresh)|account\/(username|password|delete)|games\/(mystery|kitchen|quiz)\/games(\/[a-f0-9]{32}\/(ask|walk|search|consult|accuse|confirm|cook|answer))?)$/,
}

export default defineEventHandler(event => {
  const path = getRouterParam(event, 'path') || ''
  const method = getMethod(event)
  if (!methods[method]?.test(path)) throw createError({ statusCode: 404 })
  if (method === 'POST') {
    const known = process.env.WEB_URL?.replace(/\/$/, '')
    const origin = getRequestHeader(event, 'origin')
    if (!origin || ![known, 'http://localhost:3100', 'http://127.0.0.1:3100'].includes(origin)) {
      throw createError({ statusCode: 403, statusMessage: 'Use the Arcade page to submit a move.' })
    }
  }
  const gateway = process.env.GATEWAY_URL || 'http://127.0.0.1:8300'
  return proxyRequest(event, gateway + '/api/' + path, {
    headers: { 'x-request-id': crypto.randomUUID(),
      'x-arcade-internal': process.env.ARCADE_INTERNAL_SECRET || '',
      'x-arcade-ip': getRequestIP(event) || '' },
  })
})
