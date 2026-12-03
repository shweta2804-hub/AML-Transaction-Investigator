import { api, setToken, clearToken, getToken } from './api'

export interface User { user_id: string; email: string; role: string; is_active: boolean }

export async function login(email: string, password: string): Promise<void> {
  const r = await api<{ access_token: string }>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
  setToken(r.access_token)
}

export async function me(): Promise<User> {
  return api<User>('/auth/me')
}

export function logout() {
  clearToken()
}

export function isAuthed(): boolean {
  return !!getToken()
}