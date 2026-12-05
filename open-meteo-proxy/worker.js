/**
 * Headwind's Open-Meteo proxy, a Cloudflare Worker.
 *
 * Open-Meteo counts its free limits (600 calls a minute, 5,000 an hour, 10,000 a day)
 * per IP address, and Render shares outbound IPs between customers, so the API often
 * found the limit already spent by other apps. Open-Meteo counts requests from Workers
 * per Cloudflare account instead: https://open-meteo.com/en/terms
 *
 * The API sends its forecast query here with `Authorization: Bearer <token>`. The Worker
 * checks the token and passes the query string to Open-Meteo unchanged, so strangers
 * cannot spend the quota.
 *
 * Deploy from the Cloudflare dashboard:
 * 1. Workers & Pages > Create > Start with Hello World. Paste this file and Deploy.
 * 2. The Worker's Settings > Variables and Secrets: add a Secret named PROXY_TOKEN.
 * 3. On Render, set OPEN_METEO_PROXY_URL to the Worker's URL and
 *    OPEN_METEO_PROXY_TOKEN to the same token.
 */

const FORECAST_URL = 'https://api.open-meteo.com/v1/forecast'

export default {
  async fetch(request, env) {
    if (request.method !== 'GET') {
      return new Response('Only GET is supported.', { status: 405, headers: { Allow: 'GET' } })
    }
    const token = env.PROXY_TOKEN ?? ''
    const given = request.headers.get('Authorization') ?? ''
    if (!token || !sameText(given, `Bearer ${token}`)) {
      return new Response('Missing or wrong token.', { status: 401 })
    }
    // Open-Meteo's own response, status and body included (a 429 carries its reason).
    return fetch(FORECAST_URL + new URL(request.url).search)
  },
}

// Compares every character, so the response time does not reveal how much of the token matched.
function sameText(a, b) {
  if (a.length !== b.length) return false
  let diff = 0
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i)
  return diff === 0
}
