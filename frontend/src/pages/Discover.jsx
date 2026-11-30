import { useCallback, useEffect, useState } from 'react'
import { Briefcase, CalendarDays, ExternalLink, FileText, Newspaper, Search } from 'lucide-react'
import { api } from '../api'
import { Empty, ErrorBox, Spinner } from '../components.jsx'

const TABS = [
  ['jobs', 'Jobs & Internships', Briefcase],
  ['events', 'Events & Hackathons', CalendarDays],
  ['notices', 'Notices & Calendars', FileText],
  ['news', 'Education News', Newspaper],
]

export default function Discover() {
  const [kind, setKind] = useState('jobs')
  const [q, setQ] = useState('')
  const [items, setItems] = useState(null)
  const [err, setErr] = useState('')

  const load = useCallback(() => {
    const p = new URLSearchParams()
    if (q.trim()) p.set('q', q.trim())
    api(`/discover/${kind}?${p}`).then(setItems).catch((e) => setErr(e.message))
  }, [kind, q])

  useEffect(() => {
    setItems(null)
    const t = setTimeout(load, 200)
    return () => clearTimeout(t)
  }, [load])

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div>
        <h1 className="font-display text-3xl font-extrabold">Verified Opportunities &amp; Feed</h1>
        <p className="text-sm text-slate-600">
          Admin-verified hackathons, workshops, internships, placements, notices, and education news.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {TABS.map(([k, label, Icon]) => (
          <button
            key={k}
            onClick={() => setKind(k)}
            className={`chip inline-flex items-center gap-1.5 !px-4 !py-1.5 ${
              kind === k ? 'bg-brand-600 text-white' : 'bg-white text-slate-700 ring-1 ring-slate-300'
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {label}
          </button>
        ))}
      </div>

      <div className="relative">
        <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
        <input
          className="input !pl-9"
          placeholder="Search verified items by title, skill (Python, Java, AI/ML), or company…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
      </div>

      <ErrorBox msg={err} />

      {!items && !err ? (
        <Spinner />
      ) : items?.length === 0 ? (
        <Empty>No verified {kind} published yet. Check back after admin verification.</Empty>
      ) : (
        <div className="space-y-3">
          {items?.map((item) => (
            <article key={item.id} className="card space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-display font-bold text-ink">{item.title}</h2>
                <span className="chip bg-brand-100 text-brand-700">{item.category}</span>
                <span className="chip bg-green-100 text-green-800">Verified</span>
              </div>
              <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs font-semibold text-slate-500">
                {item.company_name && <span className="text-brand-700">{item.company_name}</span>}
                {item.location && <span>{item.location}</span>}
                {item.job_type && <span>{item.job_type}</span>}
                {item.skills_matched && <span>Skills: {item.skills_matched}</span>}
                {item.source_name && <span>Source: {item.source_name}</span>}
                {item.published_date && <span>{item.published_date}</span>}
              </div>
              {item.description && <p className="text-sm text-slate-600">{item.description}</p>}
              {(item.apply_url || item.source_url) && (
                <a
                  href={item.apply_url || item.source_url}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="inline-flex items-center gap-1 text-xs font-semibold text-brand-600 underline"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  {item.apply_url ? 'Apply / View Opportunity' : 'View Official Source'}
                </a>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
