// Locally, Vite proxies /api -> FastAPI. In production (Vercel), set VITE_API_BASE_URL to your Render backend URL.
const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')
export const getToken = () => localStorage.getItem('token')

export async function api(path, { method = 'GET', body, form } = {}) {
  const headers = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  if (body) headers['Content-Type'] = 'application/json'
  let res
  try {
    res = await fetch(`${API_BASE}/api${path}`, { method, headers, body: form || (body ? JSON.stringify(body) : undefined) })
  } catch {
    throw new Error(
      API_BASE
        ? 'Cannot reach the backend server. Please wait a few seconds and try again.'
        : 'Cannot reach the server. Check that the backend is running on port 8000.'
    )
  }
  if (res.status === 204) return null
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    if (res.status === 401 && token) { localStorage.clear(); window.location.href = '/login' }
    const d = data.detail
    throw new Error(Array.isArray(d) ? d.map((e) => e.msg).join('; ') : d || `Request failed (${res.status})`)
  }
  return data
}
