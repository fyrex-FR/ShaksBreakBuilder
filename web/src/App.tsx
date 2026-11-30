import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Navigate, Route, Routes } from 'react-router-dom'
import { api } from './api'
import Login from './pages/Login'
import Projects from './pages/Projects'
import Workspace from './pages/Workspace'

export default function App() {
  const qc = useQueryClient()
  const s = useQuery({ queryKey: ['session'], queryFn: () => api<{ auth_required: boolean; authenticated: boolean }>('/session') })
  if (s.isLoading) return <div className="p-8 text-ink-soft">Chargement…</div>
  if (s.data && !s.data.authenticated) return <Login onDone={() => { void qc.invalidateQueries() }} />
  return (
    <Routes>
      <Route path="/" element={<Projects />} />
      <Route path="/p/:id/:tab?" element={<Workspace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
