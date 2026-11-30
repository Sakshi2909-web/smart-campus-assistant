import { useCallback, useEffect, useState } from 'react'
import { Pencil, Trash2, Plus, Upload, Loader2 } from 'lucide-react'
import { api } from '../api'
import { Spinner, ErrorBox, Empty, SampleTag, fmtDate } from '../components.jsx'
import ScrapingdogPanel from '../components/ScrapingdogPanel.jsx'

const sel = (opts) => ({ type: 'select', opts })
const CONFIG = {
  notices: { label: 'Notices', title: 'title', sub: (r) => `${r.category}${r.important_date ? ' · ' + fmtDate(r.important_date) : ''}`,
    fields: [['title', 'Title'], ['content', 'Content', 'textarea'], ['category', 'Category', sel(['examinations', 'holidays', 'events', 'academics', 'general'])], ['important_date', 'Important date', 'date']] },
  events: { label: 'Events', title: 'title', sub: (r) => `${r.kind} · ${fmtDate(r.event_date)} ${r.venue}`,
    fields: [['title', 'Title'], ['description', 'Description', 'textarea'], ['kind', 'Type', sel(['event', 'workshop', 'announcement'])], ['event_date', 'Date', 'date'], ['venue', 'Venue']] },
  academics: { label: 'Academics', title: 'title', sub: (r) => `${r.kind} · ${r.department} ${r.due_date ? '· ' + fmtDate(r.due_date) : ''}`,
    fields: [['title', 'Title'], ['details', 'Details', 'textarea'], ['kind', 'Type', sel(['exam', 'assignment', 'timetable', 'calendar'])], ['department', 'Department'], ['due_date', 'Date', 'date']] },
  services: { label: 'Campus services', title: 'name', sub: (r) => `${r.category} · ${r.timings} ${r.contact}`,
    fields: [['name', 'Name'], ['category', 'Category', sel(['library', 'department', 'faculty', 'facility', 'contact'])], ['details', 'Details', 'textarea'], ['timings', 'Timings'], ['contact', 'Contact']] },
}

function Crud({ path }) {
  const cfg = CONFIG[path]
  const [rows, setRows] = useState(null); const [form, setForm] = useState(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  const load = useCallback(() => api(`/${path}`).then(setRows).catch((e) => setErr(e.message)), [path])
  useEffect(() => { setRows(null); setForm(null); load() }, [load])
  const blank = () => Object.fromEntries(cfg.fields.map(([k, , t]) => [k, t?.opts ? t.opts[0] : '']))
  const save = async (e) => {
    e.preventDefault(); setBusy(true); setErr('')
    const body = Object.fromEntries(Object.entries(form).filter(([k]) => cfg.fields.some(([f]) => f === k)).map(([k, v]) => [k, v === '' && cfg.fields.find(([f]) => f === k)[2] === 'date' ? null : v]))
    try { await api(form.id ? `/${path}/${form.id}` : `/${path}`, { method: form.id ? 'PUT' : 'POST', body }); setForm(null); load() }
    catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  const del = async (r) => { if (confirm(`Delete "${r[cfg.title]}"?`)) { try { await api(`/${path}/${r.id}`, { method: 'DELETE' }); load() } catch (x) { setErr(x.message) } } }
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between"><h2 className="font-display text-xl font-bold">{cfg.label}</h2>
        <button className="btn" onClick={() => setForm(blank())}><Plus className="h-4 w-4" />Add</button></div>
      <ErrorBox msg={err} />
      {form && (
        <form onSubmit={save} className="card space-y-3">
          {cfg.fields.map(([k, l, t]) => (
            <label key={k} className="block text-sm font-semibold">{l}
              {t === 'textarea' ? <textarea className="input mt-1 font-normal" rows={3} value={form[k] ?? ''} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
                : t?.opts ? <select className="input mt-1 font-normal" value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })}>{t.opts.map((o) => <option key={o}>{o}</option>)}</select>
                : <input className="input mt-1 font-normal" type={t === 'date' ? 'date' : 'text'} required={k === cfg.title} value={form[k] ?? ''} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />}
            </label>))}
          <div className="flex gap-2"><button className="btn" disabled={busy}>{busy && <Loader2 className="h-4 w-4 animate-spin" />}Save</button><button type="button" className="btn-ghost" onClick={() => setForm(null)}>Cancel</button></div>
        </form>)}
      {!rows ? <Spinner /> : !rows.length ? <Empty>No entries yet. Add the first one.</Empty> : rows.map((r) => (
        <div key={r.id} className="card flex items-center justify-between gap-3 !py-3">
          <div className="min-w-0"><div className="flex flex-wrap items-center gap-2 truncate font-semibold">{r[cfg.title]}<SampleTag show={r.is_sample} /></div><div className="truncate text-xs text-slate-500">{cfg.sub(r)}</div></div>
          <div className="flex shrink-0 gap-1"><button className="btn-ghost !p-2" aria-label="Edit" onClick={() => setForm(r)}><Pencil className="h-4 w-4" /></button>
            <button className="btn-ghost !p-2 text-red-600" aria-label="Delete" onClick={() => del(r)}><Trash2 className="h-4 w-4" /></button></div>
        </div>))}
    </div>
  )
}

function Documents() {
  const [rows, setRows] = useState(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); const [ok, setOk] = useState('')
  const [f, setF] = useState({ title: '', category: 'general', create_notice: true, file: null })
  const load = useCallback(() => api('/documents').then(setRows).catch((e) => setErr(e.message)), [])
  useEffect(() => { load() }, [load])
  const upload = async (e) => {
    e.preventDefault(); if (!f.file) return; setBusy(true); setErr(''); setOk('')
    const fd = new FormData(); fd.append('file', f.file); fd.append('title', f.title); fd.append('category', f.category); fd.append('create_notice', f.create_notice)
    try { const r = await api('/documents', { method: 'POST', form: fd }); setOk(`Processed "${r.title}": ${r.pages} pages, ${r.chunks} searchable sections.`); setF({ ...f, title: '', file: null }); e.target.reset(); load() }
    catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  const del = async (d) => { if (confirm(`Delete "${d.title}" and remove it from chatbot answers?`)) { await api(`/documents/${d.id}`, { method: 'DELETE' }); load() } }
  return (
    <div className="space-y-4">
      <h2 className="font-display text-xl font-bold">PDF documents</h2>
      <form onSubmit={upload} className="card grid gap-3 sm:grid-cols-2">
        <input className="input" placeholder="Title (optional)" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
        <select className="input" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })}>{['general', 'examinations', 'holidays', 'events', 'academics'].map((c) => <option key={c}>{c}</option>)}</select>
        <input className="input sm:col-span-2" type="file" accept="application/pdf" required onChange={(e) => setF({ ...f, file: e.target.files[0] })} />
        <label className="flex items-center gap-2 text-sm sm:col-span-2"><input type="checkbox" checked={f.create_notice} onChange={(e) => setF({ ...f, create_notice: e.target.checked })} />Also publish as a notice on the notice board</label>
        <button className="btn sm:col-span-2" disabled={busy}>{busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}{busy ? 'Processing PDF…' : 'Upload and process'}</button>
      </form>
      <ErrorBox msg={err} />{ok && <div className="rounded-xl border border-green-200 bg-green-50 p-3 text-sm text-green-800">{ok}</div>}
      {!rows ? <Spinner /> : !rows.length ? <Empty>No documents uploaded. Upload a PDF so the assistant can answer from it.</Empty> : rows.map((d) => (
        <div key={d.id} className="card flex items-center justify-between !py-3"><div><div className="font-semibold">{d.title}</div><div className="text-xs text-slate-500">{d.category} · {d.pages} pages · {d.chunks} sections</div></div>
          <button className="btn-ghost !p-2 text-red-600" aria-label="Delete" onClick={() => del(d)}><Trash2 className="h-4 w-4" /></button></div>))}
    </div>
  )
}

function Students() {
  const [rows, setRows] = useState(null); const [err, setErr] = useState('')
  const load = useCallback(() => api('/admin/students').then(setRows).catch((e) => setErr(e.message)), [])
  useEffect(() => { load() }, [load])
  const del = async (s) => { if (confirm(`Delete account of ${s.name}? Their chat history is removed too.`)) { await api(`/admin/students/${s.id}`, { method: 'DELETE' }); load() } }
  return (
    <div className="space-y-3"><h2 className="font-display text-xl font-bold">Student accounts</h2><ErrorBox msg={err} />
      {!rows ? <Spinner /> : !rows.length ? <Empty>No students have registered yet.</Empty> : rows.map((s) => (
        <div key={s.id} className="card flex items-center justify-between !py-3"><div><div className="font-semibold">{s.name}</div><div className="text-xs text-slate-500">{s.email} · {s.department || 'No department'} · Year {s.year}</div></div>
          <button className="btn-ghost !p-2 text-red-600" aria-label="Delete" onClick={() => del(s)}><Trash2 className="h-4 w-4" /></button></div>))}
    </div>
  )
}

function Overview() {
  const [s, setS] = useState(null); const [err, setErr] = useState('')
  useEffect(() => { api('/admin/stats').then(setS).catch((e) => setErr(e.message)) }, [])
  if (err) return <ErrorBox msg={err} />
  if (!s) return <Spinner />
  return <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">{Object.entries(s).map(([k, v]) => <div key={k} className="card"><div className="font-display text-3xl font-bold">{v}</div><div className="text-sm capitalize text-slate-600">{k}</div></div>)}</div>
}

const TABS = [['overview', 'Overview'], ['notices', 'Notices'], ['events', 'Events'], ['academics', 'Academics'], ['services', 'Campus'], ['documents', 'Documents'], ['students', 'Students'], ['scraping', 'Scrapingdog']]
export default function Admin() {
  const [tab, setTab] = useState('overview')
  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <h1 className="font-display text-3xl font-extrabold">Admin panel</h1>
      <div className="flex flex-wrap gap-2">{TABS.map(([k, l]) => <button key={k} onClick={() => setTab(k)} className={`chip !px-4 !py-1.5 ${tab === k ? 'bg-brand-600 text-white' : 'bg-white text-slate-700 ring-1 ring-slate-300'}`}>{l}</button>)}</div>
      {tab === 'overview' ? <Overview /> : tab === 'documents' ? <Documents /> : tab === 'students' ? <Students /> : tab === 'scraping' ? <ScrapingdogPanel /> : <Crud key={tab} path={tab} />}
    </div>
  )
}
