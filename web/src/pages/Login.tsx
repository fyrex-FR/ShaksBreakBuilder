import { useState } from 'react'
import { post } from '../api'
import { Button } from '../ui'

export default function Login({ onDone }: { onDone: () => void }) {
  const [pw, setPw] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  return (
    <div className="grid min-h-screen place-items-center p-6">
      <form className="w-full max-w-sm rounded-lg border border-line bg-surface p-6"
        onSubmit={async e => {
          e.preventDefault(); setBusy(true); setErr(null)
          try { await post('/login', { password: pw }); onDone() } catch (x) { setErr(x instanceof Error ? x.message : 'Connexion impossible') } finally { setBusy(false) }
        }}>
        <h1 className="display text-3xl font-semibold">Shaks Break Builder</h1>
        <p className="mt-1 text-[13px] text-ink-soft">Entre le mot de passe pour construire ton break.</p>
        <label className="mt-5 block text-[13px] font-bold" htmlFor="pw">Mot de passe</label>
        <input id="pw" type="password" autoFocus autoComplete="current-password" value={pw} onChange={e => setPw(e.target.value)}
          className="mt-1 h-10 w-full rounded border border-line px-3" />
        {err && <p role="alert" className="mt-2 text-[13px] font-bold text-danger">{err}</p>}
        <Button type="submit" variant="primary" className="mt-4 h-10 w-full" disabled={busy || !pw}>{busy ? 'Connexion…' : 'Se connecter'}</Button>
      </form>
    </div>
  )
}
