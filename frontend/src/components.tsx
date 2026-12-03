import React, { useEffect, useState } from 'react'
import { Link, NavLink, Navigate } from 'react-router-dom'
import { isAuthed, logout } from './auth'

const nav = [
  ['/', 'Dashboard'],
  ['/transactions', 'Transaction Explorer'],
  ['/investigations', 'Investigation History'],
  ['/profile', 'Profile'],
]

export function Layout({ children }: { children: React.ReactNode }) {
  if (!isAuthed()) return <Navigate to="/login" replace />
  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">AML Investigator</div>
        <nav>
          {nav.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => (isActive ? 'link active' : 'link')}>
              {label}
            </NavLink>
          ))}
        </nav>
        <button className="btn ghost" onClick={() => { logout(); location.href = '/login' }}>Logout</button>
      </aside>
      <main className="content">{children}</main>
    </div>
  )
}

export function RiskBadge({ category }: { category?: string | null }) {
  const c = (category || 'None').toLowerCase()
  return <span className={`badge ${c}`}>{category || 'Unrated'}</span>
}

export function Loading() { return <div className="state">Loading…</div> }
export function Empty({ msg = 'No data.' }: { msg?: string }) { return <div className="state empty">{msg}</div> }
export function ErrorBox({ msg }: { msg: string }) { return <div className="state error">{msg}</div> }

export function useAsync<T>(fn: () => Promise<T>, deps: any[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [err, setErr] = useState('')
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    let alive = true
    setLoading(true); setErr('')
    fn().then((d) => alive && setData(d)).catch((e) => alive && setErr(String(e.message || e)))
      .finally(() => alive && setLoading(false))
    return () => { alive = false }
  }, deps)
  return { data, err, loading }
}