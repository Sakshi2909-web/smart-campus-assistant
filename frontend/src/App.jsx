import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth.jsx'
import Layout from './components.jsx'
import Landing from './pages/Landing.jsx'
import { Login, Register } from './pages/Auth.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Chat from './pages/Chat.jsx'
import { Notices, Events, Academics, Services } from './pages/Lists.jsx'
import Discover from './pages/Discover.jsx'
import Admin from './pages/Admin.jsx'

function Guard({ role, children }) {
  const { user } = useAuth()
  if (!user) return <Navigate to="/login" replace />
  if (role && user.role !== role) return <Navigate to={user.role === 'admin' ? '/admin' : '/dashboard'} replace />
  return <Layout>{children}</Layout>
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/admin-login" element={<Login admin />} />
      <Route path="/register" element={<Register />} />
      <Route path="/dashboard" element={<Guard role="student"><Dashboard /></Guard>} />
      <Route path="/chat" element={<Guard role="student"><Chat /></Guard>} />
      <Route path="/discover" element={<Guard role="student"><Discover /></Guard>} />
      <Route path="/notices" element={<Guard><Notices /></Guard>} />
      <Route path="/events" element={<Guard><Events /></Guard>} />
      <Route path="/academics" element={<Guard><Academics /></Guard>} />
      <Route path="/services" element={<Guard><Services /></Guard>} />
      <Route path="/admin" element={<Guard role="admin"><Admin /></Guard>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
