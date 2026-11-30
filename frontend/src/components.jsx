import { useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { LayoutDashboard, MessageSquare, Compass, Bell, CalendarDays, GraduationCap, Building2, ShieldCheck, LogOut, Menu, X, Loader2, AlertCircle } from 'lucide-react'
import { useAuth } from './auth.jsx'

export function Spinner({ label = 'Loading…' }) {
  return <div className="flex items-center gap-2 py-10 text-sm text-slate-500" role="status"><Loader2 className="h-4 w-4 animate-spin" />{label}</div>
}
export const ErrorBox = ({ msg }) => msg ? <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700" role="alert"><AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />{msg}</div> : null
export const Empty = ({ children }) => <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500">{children}</div>
export const SampleTag = ({ show }) => show ? <span className="chip bg-amber-100 text-amber-800">Sample data</span> : null
export const fmtDate = (d) => d ? new Date(d + 'T00:00:00').toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : ''

export default function Layout({ children }) {
  const { user, logout, t, lang, setLang } = useAuth()
  const nav = useNavigate()
  const [open, setOpen] = useState(false)
  const items = user.role === 'admin'
    ? [['/admin', 'admin', ShieldCheck]]
    : [['/dashboard', 'dashboard', LayoutDashboard], ['/chat', 'chat', MessageSquare], ['/discover', 'discover', Compass], ['/notices', 'notices', Bell], ['/events', 'events', CalendarDays], ['/academics', 'academics', GraduationCap], ['/services', 'services', Building2]]
  const links = (
    <nav className="flex flex-1 flex-col gap-1">
      {items.map(([to, key, Icon]) => (
        <NavLink key={to} to={to} onClick={() => setOpen(false)}
          className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold ${isActive ? 'bg-white text-brand-700' : 'text-brand-100 hover:bg-white/10'}`}>
          <Icon className="h-4 w-4" />{t(key)}
        </NavLink>
      ))}
      {user.role === 'admin' && <>
        <NavLink to="/notices" className="rounded-xl px-3 py-2.5 text-sm font-semibold text-brand-100 hover:bg-white/10" onClick={() => setOpen(false)}>{t('notices')}</NavLink>
        <NavLink to="/events" className="rounded-xl px-3 py-2.5 text-sm font-semibold text-brand-100 hover:bg-white/10" onClick={() => setOpen(false)}>{t('events')}</NavLink></>}
    </nav>
  )
  const foot = (
    <div className="space-y-3 border-t border-white/15 pt-4">
      <div className="flex rounded-xl bg-white/10 p-1 text-xs font-semibold">
        {[['en', 'English'], ['hi', 'हिन्दी']].map(([k, l]) => (
          <button key={k} onClick={() => setLang(k)} className={`flex-1 rounded-lg py-1.5 ${lang === k ? 'bg-white text-brand-700' : 'text-brand-100'}`}>{l}</button>))}
      </div>
      <div className="px-1 text-xs text-brand-200">{user.name}<br />{user.email}</div>
      <button onClick={() => { logout(); nav('/') }} className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm text-brand-100 hover:bg-white/10"><LogOut className="h-4 w-4" />{t('logout')}</button>
    </div>
  )
  return (
    <div className="min-h-screen lg:flex">
      <aside className="hidden w-60 shrink-0 flex-col gap-6 bg-brand-900 p-4 lg:flex lg:sticky lg:top-0 lg:h-screen">
        <div className="px-2 pt-2 font-display text-lg font-bold text-white">Smart Campus</div>{links}{foot}
      </aside>
      <header className="flex items-center justify-between bg-brand-900 px-4 py-3 text-white lg:hidden">
        <span className="font-display font-bold">Smart Campus</span>
        <button onClick={() => setOpen(!open)} aria-label="Toggle menu">{open ? <X /> : <Menu />}</button>
      </header>
      {open && <div className="flex flex-col gap-4 bg-brand-900 p-4 lg:hidden">{links}{foot}</div>}
      <main className="min-w-0 flex-1 p-4 sm:p-8">{children}</main>
    </div>
  )
}
