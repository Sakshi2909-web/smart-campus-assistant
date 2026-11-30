import { Link } from 'react-router-dom'
import { MessageSquare, FileText, Bell, Globe } from 'lucide-react'

const feats = [
  [MessageSquare, 'Ask in Hindi or English', 'Type a question the way you would ask a friend and get an answer in your language.'],
  [FileText, 'Answers from real college documents', 'Replies cite the notice or PDF page they came from.'],
  [Bell, 'Notices, events and deadlines', 'Search the notice board and see what is due next.'],
  [Globe, 'Clear about web information', 'Anything from the internet is labelled and linked, never mixed with college facts.'],
]
export default function Landing() {
  return (
    <div className="min-h-screen bg-white">
      <header className="mx-auto flex max-w-6xl items-center justify-between p-5">
        <span className="font-display text-xl font-bold text-brand-700">Smart Campus</span>
        <div className="flex gap-2"><Link to="/login" className="btn-ghost">Log in</Link><Link to="/register" className="btn">Create account</Link></div>
      </header>
      <section className="mx-auto grid max-w-6xl items-center gap-10 px-5 py-14 lg:grid-cols-2">
        <div>
          <h1 className="font-display text-4xl font-extrabold leading-tight text-ink sm:text-5xl">Your college, one question away.</h1>
          <p className="mt-5 max-w-lg text-lg text-slate-600">Exam dates, notices, library timings and faculty contacts, answered from your college's own documents.</p>
          <div className="mt-8 flex flex-wrap gap-3"><Link to="/register" className="btn">Get started</Link><Link to="/admin-login" className="btn-ghost">Admin login</Link></div>
        </div>
        <div className="rounded-3xl bg-brand-900 p-6 text-sm text-white">
          <div className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-brand-500 px-4 py-2.5">परीक्षा कब शुरू होगी?</div>
          <div className="mt-3 max-w-[90%] rounded-2xl rounded-bl-sm bg-white px-4 py-3 text-ink">मध्य-सत्र परीक्षाएँ सूचना के अनुसार निर्धारित तिथि से शुरू होंगी।
            <div className="mt-2 inline-block rounded-full bg-brand-100 px-2.5 py-1 text-xs font-semibold text-brand-700">Source: Notice board</div></div>
          <p className="mt-4 text-xs text-brand-200">Illustrative preview</p>
        </div>
      </section>
      <section className="mx-auto grid max-w-6xl gap-4 px-5 pb-20 sm:grid-cols-2 lg:grid-cols-4">
        {feats.map(([I, h, p]) => <div key={h} className="card"><I className="h-5 w-5 text-brand-600" /><h3 className="mt-3 font-display font-bold">{h}</h3><p className="mt-1 text-sm text-slate-600">{p}</p></div>)}
      </section>
    </div>
  )
}
