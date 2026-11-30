import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  Check,
  Clock,
  ExternalLink,
  Globe,
  Loader2,
  Play,
  Plus,
  RefreshCw,
  Settings,
  Trash2,
  X,
} from 'lucide-react'
import { api } from '../api'
import { Empty, ErrorBox, Spinner } from '../components.jsx'

const fmtDt = (iso) => (iso ? new Date(iso).toLocaleString() : 'Never')

const STATUS_BADGE = {
  pending: 'bg-amber-100 text-amber-800',
  approved: 'bg-green-100 text-green-800',
  rejected: 'bg-red-100 text-red-700',
  success: 'bg-green-100 text-green-800',
  cached: 'bg-brand-100 text-brand-700',
  failed: 'bg-red-100 text-red-700',
  skipped: 'bg-slate-100 text-slate-700',
}

export default function ScrapingdogPanel() {
  const [subTab, setSubTab] = useState('moderate')
  const [status, setStatus] = useState(null)
  const [config, setConfig] = useState(null)
  const [sources, setSources] = useState([])
  const [kind, setKind] = useState('events')
  const [filterStatus, setFilterStatus] = useState('pending')
  const [q, setQ] = useState('')
  const [items, setItems] = useState(null)
  const [logs, setLogs] = useState(null)
  const [logFilter, setLogFilter] = useState('all')
  const [err, setErr] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)

  // New custom source form
  const [newSrc, setNewSrc] = useState({
    name: '',
    source_type: 'google_search',
    category: 'events',
    query_or_url: '',
    is_active: true,
  })

  // API Tester state
  const [testInput, setTestInput] = useState({
    google_search: '',
    google_news: '',
    google_jobs: 'Python Developer Internship',
    web_scrape: '',
  })
  const [scrapeOpts, setScrapeOpts] = useState({ dynamic: false, wait: 0 })
  const [testResults, setTestResults] = useState({})
  const [testingApi, setTestingApi] = useState('')

  const loadStatus = useCallback(async () => {
    try {
      const s = await api('/admin/scraping/status')
      setStatus(s)
    } catch (e) {
      setErr(e.message)
    }
  }, [])

  const loadConfigAndSources = useCallback(async () => {
    try {
      const [c, src] = await Promise.all([api('/admin/scraping/config'), api('/admin/scraping/sources')])
      setConfig(c)
      setSources(src)
    } catch (e) {
      setErr(e.message)
    }
  }, [])

  const loadItems = useCallback(async () => {
    try {
      const p = new URLSearchParams({ kind, status: filterStatus })
      if (q.trim()) p.set('q', q.trim())
      setItems(await api(`/admin/scraping/items?${p}`))
    } catch (e) {
      setErr(e.message)
    }
  }, [kind, filterStatus, q])

  const loadLogs = useCallback(async () => {
    try {
      const p = new URLSearchParams({ status: logFilter, limit: '100' })
      setLogs(await api(`/admin/scraping/logs?${p}`))
    } catch (e) {
      setErr(e.message)
    }
  }, [logFilter])

  useEffect(() => {
    loadStatus()
    loadConfigAndSources()
  }, [loadStatus, loadConfigAndSources])

  useEffect(() => {
    if (subTab === 'moderate') loadItems()
  }, [subTab, loadItems])

  useEffect(() => {
    if (subTab === 'logs') loadLogs()
  }, [subTab, loadLogs])

  const runPipeline = async () => {
    setBusy(true)
    setErr('')
    setMsg('')
    try {
      const r = await api('/admin/scraping/run', { method: 'POST', body: {} })
      setMsg(
        r.status === 'completed'
          ? `Pipeline complete: ${r.items_saved} new items saved, ${r.duplicates_skipped} duplicates skipped, ${r.failed_requests} failed.`
          : r.message || `Pipeline status: ${r.status}`
      )
      await Promise.all([loadStatus(), loadItems(), loadLogs()])
    } catch (e) {
      setErr(e.message)
    } finally {
      setBusy(false)
    }
  }

  const verifyItem = async (id, nextStatus) => {
    setErr('')
    try {
      await api(`/admin/scraping/items/${kind}/${id}/verify`, {
        method: 'POST',
        body: { status: nextStatus },
      })
      await Promise.all([loadItems(), loadStatus()])
    } catch (e) {
      setErr(e.message)
    }
  }

  const deleteItem = async (id) => {
    if (!confirm('Delete this scraped record?')) return
    setErr('')
    try {
      await api(`/admin/scraping/items/${kind}/${id}`, { method: 'DELETE' })
      await Promise.all([loadItems(), loadStatus()])
    } catch (e) {
      setErr(e.message)
    }
  }

  const saveConfig = async (e) => {
    e.preventDefault()
    setBusy(true)
    setErr('')
    setMsg('')
    try {
      const body = {
        college_name: config.college_name || '',
        official_website: config.official_website || '',
        departments: config.departments || '',
        search_keywords: config.search_keywords || '',
        country: config.country || 'in',
        google_domain: config.google_domain || 'google.co.in',
        scraping_interval_minutes: Number(config.scraping_interval_minutes) || 360,
        max_credits_per_run: Number(config.max_credits_per_run) || 30,
        daily_credit_limit: Number(config.daily_credit_limit) || 100,
        auto_scrape_enabled: Boolean(config.auto_scrape_enabled),
      }
      const updated = await api('/admin/scraping/config', { method: 'PUT', body })
      setConfig(updated)
      setSources(await api('/admin/scraping/sources'))
      setMsg('College scraping configuration saved and search queries updated.')
      loadStatus()
    } catch (e) {
      setErr(e.message)
    } finally {
      setBusy(false)
    }
  }

  const addSource = async (e) => {
    e.preventDefault()
    setErr('')
    try {
      await api('/admin/scraping/sources', { method: 'POST', body: newSrc })
      setNewSrc({ name: '', source_type: 'google_search', category: 'events', query_or_url: '', is_active: true })
      setSources(await api('/admin/scraping/sources'))
      loadStatus()
    } catch (e) {
      setErr(e.message)
    }
  }

  const toggleSource = async (s) => {
    setErr('')
    try {
      await api(`/admin/scraping/sources/${s.id}`, {
        method: 'PUT',
        body: {
          name: s.name,
          source_type: s.source_type,
          category: s.category,
          query_or_url: s.query_or_url,
          is_active: !s.is_active,
        },
      })
      setSources(await api('/admin/scraping/sources'))
    } catch (e) {
      setErr(e.message)
    }
  }

  const deleteSource = async (s) => {
    if (!confirm(`Remove source "${s.name}"?`)) return
    setErr('')
    try {
      await api(`/admin/scraping/sources/${s.id}`, { method: 'DELETE' })
      setSources(await api('/admin/scraping/sources'))
      loadStatus()
    } catch (e) {
      setErr(e.message)
    }
  }

  const runApiTest = async (apiType) => {
    setTestingApi(apiType)
    setErr('')
    try {
      const payload = { query_or_url: testInput[apiType] || '' }
      if (apiType === 'web_scrape') {
        payload.dynamic = Boolean(scrapeOpts.dynamic)
        payload.wait = scrapeOpts.dynamic ? Number(scrapeOpts.wait) || 0 : 0
      }
      const res = await api(`/admin/scraping/test/${apiType}`, {
        method: 'POST',
        body: payload,
      })
      setTestResults((prev) => ({ ...prev, [apiType]: res }))
      loadStatus()
    } catch (e) {
      setTestResults((prev) => ({ ...prev, [apiType]: { ok: false, error: e.message } }))
    } finally {
      setTestingApi('')
    }
  }

  const conn = status?.connection
  const acct = status?.account

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-display text-xl font-bold">Scrapingdog Data Pipeline</h2>
          <p className="text-xs text-slate-500">
            Official Scrapingdog Google Search, News, Jobs &amp; Web Scraping integration with admin verification.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button className="btn-ghost !py-2" onClick={() => { loadStatus(); if (subTab === 'moderate') loadItems(); if (subTab === 'logs') loadLogs() }}>
            <RefreshCw className="h-4 w-4" />Refresh
          </button>
          <button className="btn !py-2" onClick={runPipeline} disabled={busy}>
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            Run Pipeline Now
          </button>
        </div>
      </div>

      <ErrorBox msg={err} />
      {msg && <div className="rounded-xl border border-green-200 bg-green-50 p-3 text-sm text-green-800">{msg}</div>}

      {/* Status Cards */}
      {!status ? (
        <Spinner label="Loading Scrapingdog status…" />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="card !p-4">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>API Connection</span>
              <Activity className="h-4 w-4 text-brand-600" />
            </div>
            <div className="mt-2 flex items-center gap-2">
              <span
                className={`chip ${
                  conn?.available
                    ? 'bg-green-100 text-green-800'
                    : conn?.configured
                      ? 'bg-amber-100 text-amber-800'
                      : 'bg-slate-100 text-slate-700'
                }`}
              >
                {conn?.available ? 'Connected' : conn?.configured ? 'Paused / Cooldown' : 'Key Not Set'}
              </span>
            </div>
            {conn?.last_error && <p className="mt-1.5 truncate text-xs text-red-600" title={conn.last_error}>{conn.last_error}</p>}
          </div>

          <div className="card !p-4">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>Account API Credits</span>
              <Globe className="h-4 w-4 text-brand-600" />
            </div>
            {acct ? (
              <>
                <div className="mt-1 font-display text-2xl font-bold">
                  {acct.remaining_credits !== null && acct.remaining_credits !== undefined
                    ? Number(acct.remaining_credits).toLocaleString()
                    : 'N/A'}
                </div>
                <div className="text-xs text-slate-500">
                  {acct.pack ? `${acct.pack} (${acct.pack_type || 'plan'})` : 'Live from /account'}
                  {acct.request_used !== null && acct.request_used !== undefined && acct.request_limit
                    ? ` · ${Number(acct.request_used).toLocaleString()} / ${Number(acct.request_limit).toLocaleString()} used`
                    : ''}
                  {acct.validity_days !== undefined && acct.validity_days !== null ? ` · ${acct.validity_days}d left` : ''}
                </div>
              </>
            ) : (
              <>
                <div className="mt-1 text-sm font-semibold text-slate-700">Unavailable</div>
                <div className="mt-0.5 text-xs text-slate-500">
                  {status.account_error || 'Configure SCRAPINGDOG_API_KEY in backend/.env'}
                </div>
              </>
            )}
          </div>

          <div className="card !p-4">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>Last Successful Scrape</span>
              <Clock className="h-4 w-4 text-brand-600" />
            </div>
            <div className="mt-2 text-sm font-semibold text-slate-800">{fmtDt(status.last_successful_scrape)}</div>
            <div className="mt-1 text-xs text-slate-500">
              Scheduler: {status.scheduler?.auto_scrape_enabled ? `Every ${status.scheduler.interval_minutes}m` : 'Manual only'}
            </div>
          </div>

          <div className="card !p-4">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>Credits Today &amp; Failures</span>
              <AlertTriangle className="h-4 w-4 text-amber-600" />
            </div>
            <div className="mt-1 font-display text-2xl font-bold">
              {status.credits_used_today} <span className="text-sm font-normal text-slate-500">/ {status.daily_credit_limit}</span>
            </div>
            <div className="text-xs text-slate-500">
              Failed requests: <span className={status.failed_requests > 0 ? 'font-semibold text-red-600' : ''}>{status.failed_requests}</span>
            </div>
          </div>
        </div>
      )}

      {/* Sub-tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {[
          ['moderate', 'Discovered Items & Verification'],
          ['config', 'College Config & Sources'],
          ['test', 'Test Scrapingdog APIs'],
          ['logs', 'Scraping History & Failures'],
        ].map(([k, label]) => (
          <button
            key={k}
            onClick={() => setSubTab(k)}
            className={`chip !px-4 !py-1.5 ${
              subTab === k ? 'bg-brand-600 text-white' : 'bg-white text-slate-700 ring-1 ring-slate-300'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* 1. Moderation Queue */}
      {subTab === 'moderate' && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap gap-1.5">
              {[
                ['events', 'Events'],
                ['jobs', 'Jobs & Internships'],
                ['news', 'News'],
                ['notices', 'Notices & Calendars'],
              ].map(([k, l]) => {
                const c = status?.counts?.[k]
                return (
                  <button
                    key={k}
                    onClick={() => setKind(k)}
                    className={`chip ${kind === k ? 'bg-brand-600 text-white' : 'bg-white text-slate-700 ring-1 ring-slate-300'}`}
                  >
                    {l} {c ? `(${c.pending} pending · ${c.approved} approved)` : ''}
                  </button>
                )
              })}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select className="input !w-auto !py-1.5 text-xs" value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)}>
                <option value="pending">Pending review</option>
                <option value="approved">Approved</option>
                <option value="rejected">Rejected</option>
                <option value="all">All statuses</option>
              </select>
              <input
                className="input !w-48 !py-1.5 text-xs"
                placeholder="Search discovered…"
                value={q}
                onChange={(e) => setQ(e.target.value)}
              />
            </div>
          </div>

          {!items ? (
            <Spinner />
          ) : !items.length ? (
            <Empty>No {filterStatus === 'all' ? '' : filterStatus} {kind} found. Configure your college details and run the pipeline.</Empty>
          ) : (
            <div className="space-y-3">
              {items.map((item) => (
                <div key={item.id} className="card space-y-2 !p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-ink">{item.title}</span>
                        <span className={`chip ${STATUS_BADGE[item.verification_status] || 'bg-slate-100'}`}>
                          {item.verification_status}
                        </span>
                        <span className="chip bg-brand-50 text-brand-700">{item.category}</span>
                      </div>
                      <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-500">
                        {item.company_name && <span>Company: {item.company_name}</span>}
                        {item.location && <span>Location: {item.location}</span>}
                        {item.skills_matched && <span>Skills: {item.skills_matched}</span>}
                        <span>Source: {item.source_name || 'External'}</span>
                        {item.published_date && <span>Published: {item.published_date}</span>}
                        <span>Scraped: {fmtDt(item.scraped_date)}</span>
                      </div>
                    </div>

                    <div className="flex shrink-0 items-center gap-1.5">
                      {item.verification_status !== 'approved' && (
                        <button
                          onClick={() => verifyItem(item.id, 'approved')}
                          className="inline-flex items-center gap-1 rounded-lg bg-green-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-green-700"
                        >
                          <Check className="h-3.5 w-3.5" />Approve
                        </button>
                      )}
                      {item.verification_status !== 'rejected' && (
                        <button
                          onClick={() => verifyItem(item.id, 'rejected')}
                          className="inline-flex items-center gap-1 rounded-lg border border-red-300 bg-white px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50"
                        >
                          <X className="h-3.5 w-3.5" />Reject
                        </button>
                      )}
                      <button
                        onClick={() => deleteItem(item.id)}
                        className="btn-ghost !p-1.5 text-red-600"
                        aria-label="Delete"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                  {item.description && <p className="text-sm text-slate-600">{item.description}</p>}
                  {item.source_url && (
                    <a
                      href={item.apply_url || item.source_url}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="inline-flex items-center gap-1 text-xs font-semibold text-brand-600 underline"
                    >
                      <ExternalLink className="h-3.5 w-3.5" />
                      {item.apply_url ? 'View / Apply Link' : 'Open Source URL'}
                    </a>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* 2. College Config & Sources */}
      {subTab === 'config' && config && (
        <div className="space-y-5">
          <form onSubmit={saveConfig} className="card space-y-4">
            <div className="flex items-center gap-2 font-display text-base font-bold">
              <Settings className="h-4 w-4 text-brand-600" />
              College &amp; Scheduler Settings
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-sm font-semibold">
                College Name
                <input
                  className="input mt-1 font-normal"
                  placeholder="e.g., XYZ Institute of Technology"
                  value={config.college_name || ''}
                  onChange={(e) => setConfig({ ...config, college_name: e.target.value })}
                />
              </label>
              <label className="text-sm font-semibold">
                Official College Website
                <input
                  className="input mt-1 font-normal"
                  placeholder="https://example.edu.in"
                  value={config.official_website || ''}
                  onChange={(e) => setConfig({ ...config, official_website: e.target.value })}
                />
              </label>
              <label className="text-sm font-semibold">
                Departments (comma-separated)
                <input
                  className="input mt-1 font-normal"
                  value={config.departments || ''}
                  onChange={(e) => setConfig({ ...config, departments: e.target.value })}
                />
              </label>
              <label className="text-sm font-semibold">
                Search Keywords / Student Skills
                <input
                  className="input mt-1 font-normal"
                  value={config.search_keywords || ''}
                  onChange={(e) => setConfig({ ...config, search_keywords: e.target.value })}
                />
              </label>
              <label className="text-sm font-semibold">
                Country Code (ISO 2-letter)
                <input
                  className="input mt-1 font-normal"
                  value={config.country || 'in'}
                  onChange={(e) => setConfig({ ...config, country: e.target.value })}
                />
              </label>
              <label className="text-sm font-semibold">
                Google Domain
                <input
                  className="input mt-1 font-normal"
                  value={config.google_domain || 'google.co.in'}
                  onChange={(e) => setConfig({ ...config, google_domain: e.target.value })}
                />
              </label>
              <label className="text-sm font-semibold">
                Schedule Interval (minutes)
                <input
                  type="number"
                  min={15}
                  max={10080}
                  className="input mt-1 font-normal"
                  value={config.scraping_interval_minutes}
                  onChange={(e) => setConfig({ ...config, scraping_interval_minutes: e.target.value })}
                />
              </label>
              <div className="grid grid-cols-2 gap-2">
                <label className="text-sm font-semibold">
                  Max Credits / Run
                  <input
                    type="number"
                    min={1}
                    max={500}
                    className="input mt-1 font-normal"
                    value={config.max_credits_per_run}
                    onChange={(e) => setConfig({ ...config, max_credits_per_run: e.target.value })}
                  />
                </label>
                <label className="text-sm font-semibold">
                  Daily Credit Limit
                  <input
                    type="number"
                    min={5}
                    max={5000}
                    className="input mt-1 font-normal"
                    value={config.daily_credit_limit}
                    onChange={(e) => setConfig({ ...config, daily_credit_limit: e.target.value })}
                  />
                </label>
              </div>
            </div>
            <label className="flex items-center gap-2 text-sm font-semibold">
              <input
                type="checkbox"
                checked={Boolean(config.auto_scrape_enabled)}
                onChange={(e) => setConfig({ ...config, auto_scrape_enabled: e.target.checked })}
              />
              Enable automatic background APScheduler runs
            </label>
            <button className="btn" disabled={busy}>
              Save Config &amp; Generate College Queries
            </button>
          </form>

          {/* Custom / Generated Sources */}
          <div className="card space-y-4">
            <h3 className="font-display text-base font-bold">Configured Scraping Sources ({sources.length})</h3>
            <form onSubmit={addSource} className="grid gap-2 sm:grid-cols-5">
              <input
                className="input sm:col-span-1"
                placeholder="Label"
                required
                value={newSrc.name}
                onChange={(e) => setNewSrc({ ...newSrc, name: e.target.value })}
              />
              <select
                className="input"
                value={newSrc.source_type}
                onChange={(e) => setNewSrc({ ...newSrc, source_type: e.target.value })}
              >
                <option value="google_search">Google Search</option>
                <option value="google_news">Google News</option>
                <option value="google_jobs">Google Jobs</option>
                <option value="web_scrape">Web Scrape</option>
              </select>
              <select
                className="input"
                value={newSrc.category}
                onChange={(e) => setNewSrc({ ...newSrc, category: e.target.value })}
              >
                <option value="events">events</option>
                <option value="jobs">jobs</option>
                <option value="news">news</option>
                <option value="notices">notices</option>
              </select>
              <input
                className="input sm:col-span-2"
                placeholder="Search query or public URL"
                required
                value={newSrc.query_or_url}
                onChange={(e) => setNewSrc({ ...newSrc, query_or_url: e.target.value })}
              />
              <button className="btn sm:col-span-5 sm:w-fit">
                <Plus className="h-4 w-4" />Add Custom Source
              </button>
            </form>

            <div className="space-y-2">
              {sources.map((s) => (
                <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2 font-semibold">
                      <span>{s.name}</span>
                      <span className="chip bg-brand-50 text-brand-700">{s.source_type}</span>
                      <span className="chip bg-slate-100 text-slate-700">{s.category}</span>
                      {!s.is_active && <span className="chip bg-slate-200 text-slate-600">Paused</span>}
                    </div>
                    <div className="truncate text-xs text-slate-500">
                      {s.query_or_url} · Last: {s.last_status} ({fmtDt(s.last_scraped_at)})
                    </div>
                  </div>
                  <div className="flex gap-1">
                    <button onClick={() => toggleSource(s)} className="btn-ghost !px-3 !py-1 text-xs">
                      {s.is_active ? 'Pause' : 'Enable'}
                    </button>
                    <button onClick={() => deleteSource(s)} className="btn-ghost !p-1.5 text-red-600" aria-label="Delete">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 3. Individual API Tester */}
      {subTab === 'test' && (
        <div className="grid gap-4 sm:grid-cols-2">
          {[
            ['account', 'Account API (/account)', 'No query needed — checks live credits & concurrency', false],
            ['google_search', 'Google Search API (/google)', 'Search query (e.g., college hackathon)', true],
            ['google_news', 'Google News API (/google_news/v2)', 'News query (e.g., education placement India)', true],
            ['google_jobs', 'Google Jobs API (/google_jobs)', 'Job query (e.g., Python Developer Internship)', true],
            ['web_scrape', 'Web Scraping API (/scrape)', 'Public URL (or uses configured official website)', true],
          ].map(([key, title, ph, hasInput]) => {
            const res = testResults[key]
            return (
              <div key={key} className="card space-y-3">
                <div className="font-display text-base font-bold">{title}</div>
                {hasInput && (
                  <input
                    className="input"
                    placeholder={ph}
                    value={testInput[key] || ''}
                    onChange={(e) => setTestInput((p) => ({ ...p, [key]: e.target.value }))}
                  />
                )}
                {key === 'web_scrape' && (
                  <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600">
                    <label className="flex items-center gap-1.5 font-semibold">
                      <input
                        type="checkbox"
                        checked={scrapeOpts.dynamic}
                        onChange={(e) => setScrapeOpts((p) => ({ ...p, dynamic: e.target.checked }))}
                      />
                      JS Render (dynamic=true)
                    </label>
                    {scrapeOpts.dynamic && (
                      <label className="flex items-center gap-1.5">
                        Wait (ms):
                        <input
                          type="number"
                          min={0}
                          max={35000}
                          className="input !w-24 !py-1 text-xs"
                          value={scrapeOpts.wait}
                          onChange={(e) => setScrapeOpts((p) => ({ ...p, wait: e.target.value }))}
                        />
                      </label>
                    )}
                  </div>
                )}
                {!hasInput && <p className="text-xs text-slate-500">{ph}</p>}
                <button className="btn !py-2" disabled={testingApi === key} onClick={() => runApiTest(key)}>
                  {testingApi === key ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                  Test {key}
                </button>
                {res && (
                  <div className={`rounded-xl border p-3 text-xs ${res.ok ? 'border-green-200 bg-green-50' : 'border-red-200 bg-red-50'}`}>
                    <div className="font-semibold">
                      {res.ok ? `Working (HTTP ${res.http_status}, ${res.items_count} items, ${res.duration_ms}ms)` : `Failed: ${res.error}`}
                    </div>
                    {res.requires_credentials && <div className="mt-1 text-red-700">Requires valid SCRAPINGDOG_API_KEY credentials.</div>}
                    {res.requires_subscription && <div className="mt-1 text-amber-800">Requires Scrapingdog plan credits / active subscription.</div>}
                    {res.items_preview?.length > 0 && (
                      <ul className="mt-2 list-disc space-y-1 pl-4 text-slate-700">
                        {res.items_preview.slice(0, 3).map((it, idx) => (
                          <li key={idx} className="truncate">
                            {it.title || JSON.stringify(it)}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}

      {/* 4. Logs */}
      {subTab === 'logs' && (
        <div className="space-y-3">
          <div className="flex flex-wrap gap-2">
            {['all', 'success', 'cached', 'failed', 'skipped'].map((st) => (
              <button
                key={st}
                onClick={() => setLogFilter(st)}
                className={`chip ${logFilter === st ? 'bg-brand-600 text-white' : 'bg-white text-slate-700 ring-1 ring-slate-300'}`}
              >
                {st === 'all' ? 'All logs' : st}
              </button>
            ))}
          </div>
          {!logs ? (
            <Spinner />
          ) : !logs.length ? (
            <Empty>No scraping logs recorded yet.</Empty>
          ) : (
            <div className="space-y-2">
              {logs.map((l) => (
                <div key={l.id} className="card !py-3 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`chip ${STATUS_BADGE[l.status] || 'bg-slate-100'}`}>{l.status}</span>
                      <span className="font-semibold text-ink">{l.api_type}</span>
                      <span className="text-slate-500">{l.query_or_url}</span>
                    </div>
                    <span className="text-slate-400">{fmtDt(l.created_at)}</span>
                  </div>
                  <div className="mt-1 flex flex-wrap gap-3 text-slate-500">
                    <span>Found: {l.items_found}</span>
                    <span>Saved: {l.items_saved}</span>
                    <span>Dupes skipped: {l.duplicates_skipped}</span>
                    <span>Est. credits: {l.credits_estimated}</span>
                    <span>{l.duration_ms}ms</span>
                    {l.http_status && <span>HTTP {l.http_status}</span>}
                  </div>
                  {l.error_message && <div className="mt-1 text-red-600">{l.error_message}</div>}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
