import { useEffect, useRef, useState } from 'react'
import { Send, Trash2, FileText, Globe, Loader2 } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth.jsx'
import { Spinner, ErrorBox } from '../components.jsx'

function Sources({ sources = [] }) {
  if (!sources.length) return null
  const college = sources.filter((s) => s.type === 'college'), web = sources.filter((s) => s.type === 'web')
  return (
    <div className="mt-3 space-y-2 border-t border-slate-200 pt-2 text-xs">
      {college.length > 0 && <div><div className="mb-1 font-semibold text-brand-700">From verified college records</div>
        <div className="flex flex-wrap gap-1.5">{college.map((s, i) => (
          s.url
            ? <a key={i} href={s.url} target="_blank" rel="noreferrer noopener" className="chip inline-flex items-center gap-1 bg-brand-100 text-brand-700 underline"><FileText className="h-3 w-3" />{s.title} · {s.ref}</a>
            : <span key={i} className="chip inline-flex items-center gap-1 bg-brand-100 text-brand-700"><FileText className="h-3 w-3" />{s.title} · {s.ref}</span>
        ))}</div></div>}
      {web.length > 0 && <div><div className="mb-1 font-semibold text-slate-700">From the web (not official college information)</div>
        <div className="flex flex-col gap-1">{web.map((s, i) => <a key={i} href={s.url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 text-brand-600 underline"><Globe className="h-3 w-3 shrink-0" />{s.title}</a>)}</div></div>}
    </div>
  )
}

export default function Chat() {
  const { lang } = useAuth()
  const [msgs, setMsgs] = useState(null); const [text, setText] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState('')
  const [status, setStatus] = useState(null); const end = useRef()
  useEffect(() => {
    api('/chat/history').then((h) => setMsgs(h.flatMap((m) => [{ role: 'user', text: m.question }, { role: 'bot', text: m.answer, sources: m.sources }]))).catch((e) => { setErr(e.message); setMsgs([]) })
    api('/chat/status').then(setStatus).catch(() => {})
  }, [])
  useEffect(() => end.current?.scrollIntoView({ behavior: 'smooth' }), [msgs, busy])
  const send = async (e) => {
    e.preventDefault(); const q = text.trim(); if (!q || busy) return
    setText(''); setErr(''); setBusy(true); setMsgs((m) => [...m, { role: 'user', text: q }])
    try {
      const r = await api('/chat', { method: 'POST', body: { message: q, language: lang } })
      setMsgs((m) => [...m, { role: 'bot', text: r.answer, sources: r.sources, note: r.web_note }])
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  const clear = async () => { await api('/chat/history', { method: 'DELETE' }); setMsgs([]) }
  if (!msgs) return <Spinner />
  const ph = lang === 'hi' ? 'अपना प्रश्न लिखें…' : 'Ask about exams, notices, library timings…'
  return (
    <div className="mx-auto flex h-[calc(100vh-7rem)] max-w-3xl flex-col lg:h-[calc(100vh-4rem)]">
      <div className="mb-3 flex items-center justify-between">
        <h1 className="font-display text-2xl font-extrabold">Campus assistant</h1>
        {msgs.length > 0 && <button onClick={clear} className="btn-ghost !py-1.5"><Trash2 className="h-4 w-4" />Clear history</button>}
      </div>
      {status && !status.gemini_configured && <ErrorBox msg="The AI key is not set on the server. Add GEMINI_API_KEY to backend/.env and restart." />}
      <div className="flex-1 space-y-4 overflow-y-auto rounded-2xl border border-slate-200 bg-white p-4">
        {!msgs.length && (
          <div className="space-y-4 py-12 text-center text-sm text-slate-500">
            <p>Ask a question. Answers come from official notices, PDFs, and admin-verified events, internships, and announcements.</p>
            <div className="flex flex-wrap justify-center gap-2">
              {[
                'Find upcoming college hackathons.',
                'Show recent placement opportunities.',
                'Find internships for Python developers.',
                'What are the latest college announcements?',
                'Show upcoming workshops.',
              ].map((sample) => (
                <button key={sample} type="button" onClick={() => setText(sample)} className="chip bg-brand-50 text-brand-700 ring-1 ring-brand-200 hover:bg-brand-100">
                  {sample}
                </button>
              ))}
            </div>
          </div>
        )}
        {msgs.map((m, i) => (
          <div key={i} className={m.role === 'user' ? 'flex justify-end' : 'flex'}>
            <div className={`max-w-[88%] whitespace-pre-wrap rounded-2xl px-4 py-2.5 text-sm ${m.role === 'user' ? 'rounded-br-sm bg-brand-600 text-white' : 'rounded-bl-sm bg-slate-100'}`}>
              {m.text}{m.role === 'bot' && <Sources sources={m.sources} />}
              {m.note && <div className="mt-2 text-xs text-slate-500">{m.note}</div>}
            </div>
          </div>))}
        {busy && <div className="flex items-center gap-2 text-sm text-slate-500"><Loader2 className="h-4 w-4 animate-spin" />Thinking…</div>}
        <div ref={end} />
      </div>
      <div className="mt-3"><ErrorBox msg={err} /></div>
      <form onSubmit={send} className="mt-3 flex gap-2">
        <input className="input" value={text} onChange={(e) => setText(e.target.value)} placeholder={ph} maxLength={1000} />
        <button className="btn" disabled={busy || !text.trim()} aria-label="Send"><Send className="h-4 w-4" /></button>
      </form>
    </div>
  )
}
