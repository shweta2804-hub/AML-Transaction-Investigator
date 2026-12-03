const BASE = (import.meta as any).env?.VITE_API_BASE || '/api'

export function getToken(): string | null {
  return localStorage.getItem('aml_token')
}
export function setToken(t: string) {
  localStorage.setItem('aml_token', t)
}
export function clearToken() {
  localStorage.removeItem('aml_token')
}

export async function api<T = any>(path: string, opts: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json', ...(opts.headers as any) }
  const tok = getToken()
  if (tok) headers['Authorization'] = `Bearer ${tok}`
  const res = await fetch(`${BASE}${path}`, { ...opts, headers })
  if (!res.ok) {
    let detail = res.statusText
    try { const j = await res.json(); detail = j.detail || detail } catch {}
    throw new Error(detail)
  }
  return res.status === 204 ? ({} as T) : res.json()
}