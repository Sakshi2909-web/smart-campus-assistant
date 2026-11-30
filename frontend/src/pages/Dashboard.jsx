import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bell, Briefcase, CalendarDays, CheckCheck, ClipboardList, ExternalLink, MessageSquare } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth.jsx'
import { Spinner, ErrorBox, fmtDate, SampleTag } from '../components.jsx'

export default function Dashboard() {
  const { user } = useAuth()
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')

  const load = () => {
    Promise.all([
      api('/notices'),
      api('/events'),
      api('/academics?kind=assignment'),
      api('/discover/jobs').catch(() => []),
      api('/discover/events').catch(() => []),
      api('/discover/notifications').catch(() => ({ unread_count: 0, items: [] })),
    ])
      .then(([notices, events, work, verifiedJobs, verifiedEvents, notifications]) =>
        setD({ notices, events, work, verifiedJobs, verifiedEvents, notifications })
      )
      .catch((e) => setErr(e.message))
  }

  useEffect(() => {
    load()
  }, [])

  const markRead = async () => {
    try {
      await api('/discover/notifications/read', { method: 'POST', body: {} })
      load()
    } catch (e) {
      setErr(e.message)
    }
  }

  if (err) return <ErrorBox msg={err} />
  if (!d) return <Spinner />

  const today = new Date().toISOString().slice(0, 10)
  const upcoming = d.events.filter((e) => !e.event_date || e.event_date >= today)
  const stats = [
    [Bell, 'Notices', d.notices.length, '/notices'],
    [CalendarDays, 'Upcoming events', upcoming.length, '/events'],
    [ClipboardList, 'Assignments', d.work.length, '/academics'],
    [Briefcase, 'Verified opportunities', d.verifiedJobs.length + d.verifiedEvents.length, '/discover'],
  ]
  const notifs = d.notifications?.items || []
  const unread = d.notifications?.unread_count || 0

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="font-display text-3xl font-extrabold">Hello, {user.name.split(' ')[0]}</h1>
        <p className="text-slate-600">{[user.department, user.year && `Year ${user.year}`].filter(Boolean).join(' · ') || 'Welcome back'}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map(([I, l, n, to]) => (
          <Link key={l} to={to} className="card hover:border-brand-500">
            <I className="h-5 w-5 text-brand-600" />
            <div className="mt-3 font-display text-3xl font-bold">{n}</div>
            <div className="text-sm text-slate-600">{l}</div>
          </Link>
        ))}
      </div>

      <Link to="/chat" className="flex items-center gap-3 rounded-2xl bg-brand-600 p-5 font-semibold text-white hover:bg-brand-700">
        <MessageSquare />Ask the campus assistant a question
      </Link>

      {/* Verified Notifications */}
      <section className="card">
        <div className="mb-3 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Bell className="h-4 w-4 text-brand-600" />
            <h2 className="font-display font-bold">Campus Notifications</h2>
            {unread > 0 && <span className="chip bg-brand-600 text-white">{unread} new</span>}
          </div>
          {unread > 0 && (
            <button onClick={markRead} className="btn-ghost !px-3 !py-1 text-xs">
              <CheckCheck className="h-3.5 w-3.5" />Mark all read
            </button>
          )}
        </div>
        {notifs.length === 0 ? (
          <p className="text-sm text-slate-500">No new verified campus alerts yet.</p>
        ) : (
          <div className="divide-y">
            {notifs.slice(0, 5).map((n) => (
              <div key={n.id} className="flex items-start justify-between gap-3 py-2.5">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2 text-sm font-semibold">
                    {!n.is_read && <span className="h-2 w-2 rounded-full bg-brand-600" />}
                    <span>{n.title}</span>
                    <span className="chip bg-brand-50 text-brand-700">{n.category}</span>
                  </div>
                  <p className="mt-0.5 line-clamp-1 text-xs text-slate-500">{n.message}</p>
                </div>
                {n.source_url && (
                  <a href={n.source_url} target="_blank" rel="noreferrer noopener" className="shrink-0 text-xs font-semibold text-brand-600 underline">
                    Open
                  </a>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="card">
          <h2 className="mb-3 font-display font-bold">Latest notices</h2>
          {d.notices.slice(0, 4).map((n) => (
            <div key={n.id} className="border-t py-2.5 first:border-0">
              <div className="flex flex-wrap items-center gap-2 text-sm font-semibold">
                {n.title}
                <SampleTag show={n.is_sample} />
              </div>
              <div className="text-xs text-slate-500">
                {n.category}
                {n.important_date && ` · ${fmtDate(n.important_date)}`}
              </div>
            </div>
          ))}
          {!d.notices.length && <p className="text-sm text-slate-500">No notices yet.</p>}
        </section>

        <section className="card">
          <h2 className="mb-3 font-display font-bold">Coming up</h2>
          {upcoming.slice(0, 4).map((e) => (
            <div key={e.id} className="border-t py-2.5 first:border-0">
              <div className="flex flex-wrap items-center gap-2 text-sm font-semibold">
                {e.title}
                <SampleTag show={e.is_sample} />
              </div>
              <div className="text-xs text-slate-500">
                {fmtDate(e.event_date)} {e.venue && `· ${e.venue}`}
              </div>
            </div>
          ))}
          {!upcoming.length && <p className="text-sm text-slate-500">No upcoming events.</p>}
        </section>
      </div>

      {/* Verified Placements, Internships & Events */}
      {(d.verifiedJobs.length > 0 || d.verifiedEvents.length > 0) && (
        <section className="card">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-display font-bold">Verified Internships, Placements &amp; Hackathons</h2>
            <Link to="/discover" className="text-xs font-semibold text-brand-600 underline">View all</Link>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {[...d.verifiedJobs.slice(0, 2), ...d.verifiedEvents.slice(0, 2)].map((item, i) => (
              <div key={i} className="rounded-xl border border-slate-200 p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm font-semibold">{item.title}</span>
                  <span className="chip bg-green-100 text-green-800">{item.category}</span>
                </div>
                <div className="mt-1 text-xs text-slate-500">
                  {[item.company_name, item.location, item.source_name].filter(Boolean).join(' · ')}
                </div>
                {(item.apply_url || item.source_url) && (
                  <a
                    href={item.apply_url || item.source_url}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-brand-600 underline"
                  >
                    <ExternalLink className="h-3 w-3" />Source link
                  </a>
                )}
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
