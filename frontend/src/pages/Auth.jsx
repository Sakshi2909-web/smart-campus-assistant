import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import { useAuth } from '../auth.jsx'
import { ErrorBox } from '../components.jsx'

function Shell({ title, children, foot }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-brand-50 p-4">
      <div className="w-full max-w-md rounded-3xl bg-white p-8 shadow-sm">
        <Link to="/" className="font-display font-bold text-brand-700">Smart Campus</Link>
        <h1 className="mb-6 mt-2 font-display text-2xl font-extrabold">{title}</h1>
        {children}<p className="mt-5 text-sm text-slate-600">{foot}</p>
      </div>
    </div>
  )
}

export function Login({ admin = false }) {
  const { user, login } = useAuth(); const nav = useNavigate()
  const [f, setF] = useState({ email: '', password: '' }); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  if (user) return <Navigate to={user.role === 'admin' ? '/admin' : '/dashboard'} replace />
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr('')
    try { await login(f.email, f.password, admin); nav(admin ? '/admin' : '/dashboard') } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return (
    <Shell title={admin ? 'Admin log in' : 'Log in'} foot={admin ? <Link className="text-brand-600" to="/login">Student login</Link> : <>New here? <Link className="text-brand-600" to="/register">Create an account</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        <ErrorBox msg={err} />
        <input className="input" type="email" required placeholder="Email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
        <input className="input" type="password" required placeholder="Password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
        <button className="btn w-full" disabled={busy}>{busy && <Loader2 className="h-4 w-4 animate-spin" />}Log in</button>
      </form>
    </Shell>
  )
}

export function Register() {
  const { user, register } = useAuth(); const nav = useNavigate()
  const [f, setF] = useState({ name: '', email: '', password: '', roll_no: '', department: '', year: 1 }); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  if (user) return <Navigate to="/dashboard" replace />
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr('')
    try { await register({ ...f, year: Number(f.year) }); nav('/dashboard') } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return (
    <Shell title="Create your account" foot={<>Already registered? <Link className="text-brand-600" to="/login">Log in</Link></>}>
      <form onSubmit={submit} className="space-y-3">
        <ErrorBox msg={err} />
        <input className="input" required placeholder="Full name" value={f.name} onChange={set('name')} />
        <input className="input" type="email" required placeholder="Email" value={f.email} onChange={set('email')} />
        <input className="input" type="password" required minLength={8} placeholder="Password (8+ characters)" value={f.password} onChange={set('password')} />
        <div className="grid grid-cols-2 gap-3">
          <input className="input" placeholder="Roll number" value={f.roll_no} onChange={set('roll_no')} />
          <select className="input" value={f.year} onChange={set('year')}>{[1, 2, 3, 4].map((y) => <option key={y} value={y}>Year {y}</option>)}</select>
        </div>
        <input className="input" placeholder="Department (e.g. CSE)" value={f.department} onChange={set('department')} />
        <button className="btn w-full" disabled={busy}>{busy && <Loader2 className="h-4 w-4 animate-spin" />}Create account</button>
      </form>
    </Shell>
  )
}
