import React, { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from './api'
import { login, me, User } from './auth'
import { Layout, RiskBadge, Loading, Empty, ErrorBox, useAsync } from './components'

export function Login() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [err, setErr] = useState('')
  const nav = useNavigate()
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr('')
    try { await login(email, password); nav('/') } catch (e: any) { setErr(e.message) }
  }
  return (
    <div className="login-wrap">
      <form className="card login" onSubmit={submit}>
        <h1>AML Transaction Investigator</h1>
        <p className="muted">Analyst sign in</p>
        <label>Email<input value={email} onChange={(e) => setEmail(e.target.value)} type="email" required /></label>
        <label>Password<input value={password} onChange={(e) => setPassword(e.target.value)} type="password" required /></label>
        {err && <ErrorBox msg={err} />}
        <button className="btn primary" type="submit">Sign in</button>
      </form>
    </div>
  )
}

export function Dashboard() {
  const { data, err, loading } = useAsync<any>(() => api('/dashboard'))
  return (
    <Layout>
      <h1>Dashboard</h1>
      {loading && <Loading />}
      {err && <ErrorBox msg={err} />}
      {data && (
        <>
          <div className="grid">
            <Stat title="Transactions" value={data.total_transactions.toLocaleString()} />
            <Stat title="With stored risk score" value={data.scored_transactions.toLocaleString()} />
            <Stat title="Score coverage" value={`${data.coverage_pct}%`} />
            <Stat title="Investigations" value={data.investigations_total} />
            <Stat title="Open" value={data.investigations_open} />
            <Stat title="Completed" value={data.investigations_completed} />
          </div>
          <p className="muted">{data.note}</p>
          <h2>Risk category distribution</h2>
          <table><thead><tr><th>Category</th><th>Count</th></tr></thead>
            <tbody>{data.category_distribution.map((c: any) => (
              <tr key={c.category}><td><RiskBadge category={c.category} /></td><td>{c.count.toLocaleString()}</td></tr>
            ))}</tbody></table>
          <h2>Recent investigations</h2>
          {data.recent_investigations.length === 0 ? <Empty msg="No investigations yet." /> : (
            <table><thead><tr><th>ID</th><th>Transaction</th><th>Status</th><th>Priority</th></tr></thead>
              <tbody>{data.recent_investigations.map((r: any) => (
                <tr key={r.investigation_id}><td><Link to={`/investigations/${r.investigation_id}/report`}>{r.investigation_id.slice(0, 8)}</Link></td>
                  <td>{r.txn_id}</td><td>{r.status}</td><td>{r.priority}</td></tr>
              ))}</tbody></table>
          )}
        </>
      )}
    </Layout>
  )
}

function Stat({ title, value }: { title: string; value: any }) {
  return <div className="stat"><div className="stat-value">{value}</div><div className="stat-title">{title}</div></div>
}

export function Explorer() {
  const [q, setQ] = useState('')
  const [page, setPage] = useState(0)
  const [data, setData] = useState<any>(null)
  const [err, setErr] = useState('')
  const [loading, setLoading] = useState(false)
  async function run(offset = 0) {
    setLoading(true); setErr('')
    try { setData(await api(`/transactions?limit=50&offset=${offset}`)) } catch (e: any) { setErr(e.message) }
    finally { setLoading(false) }
  }
  return (
    <Layout>
      <h1>Transaction Explorer</h1>
      <div className="toolbar">
        <input placeholder="Search transaction id…" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="btn primary" onClick={() => { setPage(0); run(0) }}>Search</button>
        <button className="btn" onClick={() => { setPage(0); run(0) }}>Recent</button>
      </div>
      {loading && <Loading />}
      {err && <ErrorBox msg={err} />}
      {!loading && !data && <Empty msg="Run a search to list transactions." />}
      {data && (
        <>
          <table><thead><tr><th>Transaction</th><th>Timestamp</th><th>Amount</th><th>Currency</th><th>Risk</th><th></th></tr></thead>
            <tbody>{data.items.map((t: any) => (
              <tr key={t.txn_id}>
                <td>{t.txn_id}</td><td>{new Date(t.timestamp).toLocaleString()}</td>
                <td>{t.amount_paid}</td><td>{t.payment_currency}</td>
                <td><RiskBadge category={t.category} /></td>
                <td><Link to={`/transactions/${t.txn_id}`}>View</Link></td>
              </tr>
            ))}</tbody></table>
          <div className="pager">
            <button className="btn" disabled={page === 0} onClick={() => { const p = page - 1; setPage(p); run(p * 50) }}>Prev</button>
            <span>Page {page + 1} · {data.total.toLocaleString()} total</span>
            <button className="btn" disabled={(page + 1) * 50 >= data.total} onClick={() => { const p = page + 1; setPage(p); run(p * 50) }}>Next</button>
          </div>
        </>
      )}
    </Layout>
  )
}

export function TransactionDetails() {
  const { txnId } = useParams()
  const { data, err, loading } = useAsync<any>(() => api(`/transactions/${txnId}`), [txnId])
  return (
    <Layout>
      <h1>Transaction {txnId}</h1>
      {loading && <Loading />}{err && <ErrorBox msg={err} />}
      {data && <>
        <div className="grid">
          <Stat title="Amount paid" value={`${data.amount_paid} ${data.payment_currency}`} />
          <Stat title="Amount received" value={`${data.amount_received} ${data.receiving_currency}`} />
          <Stat title="Timestamp" value={new Date(data.timestamp).toLocaleString()} />
          <Stat title="Format" value={data.payment_format} />
        </div>
        <h2>Risk</h2>
        {data.has_risk_score ? <RiskPanel risk={data.risk} /> : <Empty msg="No stored risk score for this transaction (Phase 6 covers the test split only)." />}
        <h2>Accounts</h2>
        <div className="grid">
          <AccountCard title="Sender" acc={data.sender} />
          <AccountCard title="Receiver" acc={data.receiver} />
        </div>
        <Link className="btn primary" to={`/investigations/new/${txnId}`}>Investigate this transaction</Link>
      </>}
    </Layout>
  )
}

function RiskPanel({ risk }: { risk: any }) {
  return <div className="card">
    <p><RiskBadge category={risk.category} /> Hybrid score: <b>{risk.hybrid_score}</b> · main signal: {risk.main_signal} · model {risk.model_version}</p>
    <p className="muted">xgb={risk.xgb} · graph={risk.graph} · anom_norm={risk.anom_norm}</p>
  </div>
}
function AccountCard({ title, acc }: { title: string; acc: any }) {
  if (!acc) return <div className="card"><h3>{title}</h3><Empty /></div>
  return <div className="card"><h3>{title}</h3><p>{acc.account_id} · {acc.bank_name || 'bank ' + acc.bank_id}</p>
    <p className="muted">entity: {acc.entity_name || acc.entity_id || '—'}</p></div>
}

export function InvestigationWorkspace() {
  const { txnId } = useParams()
  const nav = useNavigate()
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  async function start() {
    setBusy(true); setErr('')
    try {
      const r = await api('/investigations', { method: 'POST', body: JSON.stringify({ txn_id: txnId }) })
      nav(`/investigations/${r.investigation_id}/report`)
    } catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }
  return <Layout><h1>Investigate {txnId}</h1>
    {err && <ErrorBox msg={err} />}
    <p>Start a Phase 8 multi-agent investigation for this transaction.</p>
    <button className="btn primary" disabled={busy} onClick={start}>{busy ? 'Starting…' : 'Start investigation'}</button>
  </Layout>
}

export function History() {
  const { data, err, loading } = useAsync<any>(() => api('/investigations'))
  return <Layout><h1>Investigation History</h1>
    {loading && <Loading />}{err && <ErrorBox msg={err} />}
    {data && (data.items.length === 0 ? <Empty msg="No investigations." /> : (
      <table><thead><tr><th>ID</th><th>Transaction</th><th>Status</th><th>Priority</th><th>Created</th><th></th></tr></thead>
        <tbody>{data.items.map((r: any) => (
          <tr key={r.investigation_id}><td>{r.investigation_id.slice(0, 8)}</td><td>{r.txn_id}</td>
            <td>{r.status}</td><td>{r.priority}</td><td>{new Date(r.created_at).toLocaleString()}</td>
            <td><Link to={`/investigations/${r.investigation_id}/report`}>Report</Link></td></tr>
        ))}</tbody></table>
    ))}
  </Layout>
}

export function Report() {
  const { id } = useParams()
  const { data, err, loading } = useAsync<any>(() => api(`/investigations/${id}/report`), [id])
  const rep = data?.report
  return <Layout><h1>Investigation Report</h1>
    {loading && <Loading />}{err && <ErrorBox msg={err} />}
    {data && <>
      <p>Investigation {data.investigation_id.slice(0, 8)} · status {data.status} · target {data.txn_id}</p>
      {!rep ? <Empty msg="Report not available (investigation may still be running or failed)." /> : (
        <div className="card report">
          <p><b>Conclusion:</b> {rep.conclusion}</p>
          <p className="muted">Generated by {rep.generated_by}. Decision support only — not proof of criminal activity.</p>
          <Section title="Observed facts" items={rep.observed_facts} />
          <Section title="Model signals" items={rep.model_signals} />
          <Section title="Network findings" items={rep.network_findings} />
          <Section title="Detected patterns" items={rep.detected_patterns} />
          <Section title="Hypotheses" items={rep.hypotheses} />
          <Section title="Limitations" items={rep.limitations} />
        </div>
      )}
    </>}
  </Layout>
}

function Section({ title, items }: { title: string; items: string[] }) {
  return <div><h3>{title}</h3>{items.length === 0 ? <Empty /> : <ul>{items.map((i, k) => <li key={k}>{i}</li>)}</ul>}</div>
}

export function Profile() {
  const { data, err, loading } = useAsync<User>(() => me())
  return <Layout><h1>Profile</h1>
    {loading && <Loading />}{err && <ErrorBox msg={err} />}
    {data && <div className="card"><p>Email: {data.email}</p><p>Role: {data.role}</p><p>Active: {String(data.is_active)}</p></div>}
  </Layout>
}