import { useCallback, useEffect, useState } from 'react'
import { Search } from 'lucide-react'
import { api } from '../api'
import { Spinner, ErrorBox, Empty, SampleTag, fmtDate } from '../components.jsx'

function ListPage({ title, path, cats, catKey = 'category', render, searchable = true }) {
  const [q, setQ] = useState(''); const [cat, setCat] = useState(''); const [items, setItems] = useState(null); const [err, setErr] = useState('')
  const load = useCallback(() => {
    const p = new URLSearchParams(); if (q) p.set('q', q); if (cat) p.set(catKey, cat)
    api(`/${path}?${p}`).then(setItems).catch((e) => setErr(e.message))
  }, [q, cat, path, catKey])
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t) }, [load])
  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <h1 className="font-display text-3xl font-extrabold">{title}</h1>
      {searchable && <div className="relative"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><input className="input !pl-9" placeholder={`Search ${title.toLowerCase()}`} value={q} onChange={(e) => setQ(e.target.value)} /></div>}
      <div className="flex flex-wrap gap-2">{['', ...cats].map((c) => (
        <button key={c} onClick={() => setCat(c)} className={`chip ${cat === c ? 'bg-brand-600 text-white' : 'bg-white text-slate-700 ring-1 ring-slate-300'}`}>{c || 'All'}</button>))}</div>
      <ErrorBox msg={err} />
      {!items && !err ? <Spinner /> : items?.length === 0 ? <Empty>Nothing here yet.</Empty> : <div className="space-y-3">{items?.map(render)}</div>}
    </div>
  )
}

const Row = ({ item, title, meta, body, badge }) => (
  <article key={item.id} className="card">
    <div className="flex flex-wrap items-center gap-2"><h2 className="font-display font-bold">{title}</h2>
      {badge && <span className="chip bg-brand-100 text-brand-700">{badge}</span>}<SampleTag show={item.is_sample} /></div>
    {meta && <div className="mt-1 text-xs font-semibold text-brand-700">{meta}</div>}
    {body && <p className="mt-2 text-sm text-slate-600">{body}</p>}
  </article>
)

export const Notices = () => <ListPage title="Notices" path="notices" cats={['examinations', 'holidays', 'events', 'academics', 'general']}
  render={(n) => <Row key={n.id} item={n} title={n.title} badge={n.category} meta={n.important_date && `Important date: ${fmtDate(n.important_date)}`} body={n.content} />} />
export const Events = () => <ListPage title="Events" path="events" cats={['event', 'workshop', 'announcement']} catKey="kind"
  render={(e) => <Row key={e.id} item={e} title={e.title} badge={e.kind} meta={[fmtDate(e.event_date), e.venue].filter(Boolean).join(' · ')} body={e.description} />} />
export const Academics = () => <ListPage title="Academics" path="academics" cats={['exam', 'assignment', 'timetable', 'calendar']} catKey="kind"
  render={(a) => <Row key={a.id} item={a} title={a.title} badge={a.kind} meta={[a.department, a.due_date && fmtDate(a.due_date)].filter(Boolean).join(' · ')} body={a.details} />} />
export const Services = () => <ListPage title="Campus" path="services" cats={['library', 'department', 'faculty', 'facility', 'contact']}
  render={(s) => <Row key={s.id} item={s} title={s.name} badge={s.category} meta={[s.timings, s.contact].filter(Boolean).join(' · ')} body={s.details} />} />
