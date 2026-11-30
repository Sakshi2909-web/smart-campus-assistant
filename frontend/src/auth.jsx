import { createContext, useContext, useState } from 'react'
import { api } from './api'

const Ctx = createContext(null)
export const useAuth = () => useContext(Ctx)

const T = {
  en: { dashboard: 'Dashboard', chat: 'Assistant', discover: 'Opportunities', notices: 'Notices', events: 'Events', academics: 'Academics', services: 'Campus', admin: 'Admin panel', logout: 'Log out' },
  hi: { dashboard: 'डैशबोर्ड', chat: 'सहायक', discover: 'अवसर और समाचार', notices: 'सूचनाएँ', events: 'कार्यक्रम', academics: 'शैक्षणिक', services: 'कैंपस', admin: 'एडमिन पैनल', logout: 'लॉग आउट' },
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => JSON.parse(localStorage.getItem('user') || 'null'))
  const [lang, setLangState] = useState(localStorage.getItem('lang') || 'en')
  const save = ({ token, user }) => { localStorage.setItem('token', token); localStorage.setItem('user', JSON.stringify(user)); setUser(user) }
  const login = async (email, password, admin = false) => save(await api(admin ? '/auth/admin/login' : '/auth/login', { method: 'POST', body: { email, password } }))
  const register = async (b) => save(await api('/auth/register', { method: 'POST', body: b }))
  const logout = () => { localStorage.clear(); setUser(null) }
  const setLang = (l) => { localStorage.setItem('lang', l); setLangState(l) }
  return <Ctx.Provider value={{ user, login, register, logout, lang, setLang, t: (k) => T[lang][k] || k }}>{children}</Ctx.Provider>
}
